"""The tracker without its window: every dungeon's map, what has been collected, and which seed and autosave they
belong to. What it needs shown or asked goes through a UI, and what it keeps goes through a Storage.

Prototype: only the web page uses this. DoorsTracker.py still has its own copy of these decisions in MainWindow.
"""

import asyncio
from collections.abc import Mapping
from typing import Any, Protocol

import yaml

from data.doors_data import dungeon_lobbies
from data.worlds_data import dungeon_worlds
from gui.Doors import seed_settings, spoiler
from gui.Doors.checks import DROPS, checks
from gui.Doors.graph_model import GraphModel
from gui.Doors.logic import Progress, events_held, items_held, small_keys
from gui.Doors.rooms import INTERIOR_DOORS, Tile
from gui.Doors.seed_map import SeedMap

SAVE_DELAY = 1.0  # seconds from the last change to the autosave
LATEST = "latest.txt"  # holds the name of the autosave written last
NEW_MAP, KEEP_MAP, USE_SAVED, DISCONNECT, CANCEL = "Start a new map", "Keep this map", "Use the saved map", "Disconnect", "Cancel"
# The settings the models read, besides the seed's own
VIEW_SETTINGS = {"hide_single_route_tiles": False, "vanilla_drops": True, "trim_rooms": True, "split_rooms": True}


class UI(Protocol):
    async def ask(self, title: str, text: str, *answers: str) -> str: ...  # returns one of the answers

    def warn(self, title: str, text: str) -> None: ...

    def map_changed(self, dungeon: str) -> None: ...  # its rooms, links or colours

    def map_replaced(self, dungeon: str) -> None: ...  # with another map

    def player_moved(self, dungeon: str) -> None: ...

    def stop_tracking(self) -> None: ...


class Storage(Protocol):
    """Named text files. Both raise OSError on failure."""

    def read(self, name: str) -> str | None: ...  # None if there is no such file

    def write(self, name: str, text: str) -> None: ...


def autosave_name(seed_hash: str | None) -> str:
    return f"autosave-{seed_hash}.yaml" if seed_hash else "autosave.yaml"


class DungeonMap:
    """One dungeon's map. Has what sni_tracker.py needs from a dungeon's page."""

    def __init__(self, tracker: "Tracker", name: str):
        self.tracker = tracker
        self.name = name
        self.model = GraphModel(dungeon_worlds[name], tracker.settings, tracker.progress)
        self.selected_door: str | None = None  # first door of a link being made

    def changed(self) -> None:
        self.tracker.ui.map_changed(self.name)
        self.tracker.save_later()

    def replaced(self) -> None:
        self.select_door(None)
        self.tracker.ui.map_replaced(self.name)
        self.tracker.save_later()

    def select_door(self, door: str | None) -> None:
        self.selected_door = door
        self.model.linking = door is not None

    def click_door(self, door: str) -> None:
        """Pick the first door of a link, or link the picked one to this."""
        model, first = self.model, self.selected_door
        if door in INTERIOR_DOORS or door in model.lobby_door_names():
            return
        if first is None:
            if model.has_target(door) or model.unlinkable(door):
                return
            self.select_door(door)
        elif door == first:
            self.select_door(None)
        elif (model.has_target(door) and not model.decoupled()) or not model.can_link(first, door):
            return
        else:
            self.select_door(None)
            model.add_link(first, door)
        self.changed()

    # ------------------------------------------------- called by sni_tracker.py

    @property
    def tiles(self):
        return self.model.tiles

    def auto_add_tile(self, tile: Tile, was_lit: bool = False, player: tuple[float, float] | None = None) -> None:
        if self.model.add_tile(tile, has_been_lit=was_lit, player=player):
            self.changed()

    def auto_light_tile(self, tile: Tile) -> None:
        if self.model.light(tile):
            self.changed()

    def auto_draw_player(self, x: float, y: float, tile: Tile) -> None:
        known = set(self.model.nodes())
        node = self.model.move_player(tile, x, y)
        if node is not None and node not in known:
            self.model.update()
            self.changed()
        self.tracker.ui.player_moved(self.name)

    def clear_player(self) -> None:
        self.model.clear_player()
        self.tracker.ui.player_moved(self.name)

    def auto_add_door_link(self, door: str | None, linked_door: str | None) -> None:
        self.model.auto_add_door_link(door, linked_door)
        self._arrived(linked_door)

    def auto_add_lobby(self, door: str | None) -> None:
        self.model.auto_add_lobby(door)
        self._arrived(door)

    def _arrived(self, door: str | None) -> None:
        if door is not None:
            self.model.arrive(door)
        self.model.update()
        self.changed()

    def auto_dropped_in(self, tile: Tile, x: float, y: float) -> None:
        self.model.dropped_in(tile, x, y)
        self.changed()


class Tracker:
    def __init__(self, ui: UI, storage: Storage):
        self.ui = ui
        self.storage = storage
        self.settings: dict[str, Any] = {**seed_settings.DEFAULTS, **VIEW_SETTINGS}
        self.progress = Progress()
        self.seed_hash: str | None = None  # of the game the map was made on, once known
        self.game_seed: str | None = None  # of the game being read
        self.connected = False  # reading a game
        self.autosave_on = False  # see start_autosave
        self._adopt_seed = False  # the next seed read takes this map without a question: see new_map
        self._latest: str | None = None
        self._save_timer: asyncio.TimerHandle | None = None
        # Held while deciding which map to show. An answer is waited for, and the game's readings and the menu must
        # not start a second decision meanwhile
        self._deciding = asyncio.Lock()
        self.maps = {name: DungeonMap(self, name) for name in dungeon_worlds if name not in ("Overworld", "Underworld")}

    # ---------------------------------------------------------------- tracker data

    def tracker_data(self) -> dict[str, Any]:
        """Everything a tracker file holds."""
        data: dict[str, Any] = {name: dungeon.model.save() for name, dungeon in self.maps.items()}
        if self.seed_hash is not None:
            data["seed_hash"] = self.seed_hash
        data["collected"] = sorted(self.progress.collected)
        data["items"], data["small_keys"] = sorted(self.progress.items), dict(self.progress.small_keys)
        data["seed"] = {name: self.settings[name] for name in seed_settings.DEFAULTS}
        return data

    def load_data(self, data: dict[str, Any]) -> None:
        """Show the map a tracker file holds. If it cannot be shown, the map before it is put back and the error is
        raised."""
        before, adopt = self.tracker_data(), self._adopt_seed
        try:
            self._show_data(data)
        except Exception:
            self._show_data(before)
            self._adopt_seed = adopt
            raise

    def _show_data(self, data: dict[str, Any]) -> None:
        seed = {name: value for name, value in (data.get("seed") or {}).items() if name in seed_settings.DEFAULTS}
        for name, value in seed.items():
            if type(value) is not type(seed_settings.DEFAULTS[name]):
                raise ValueError(f"seed {name}: {value!r}")
        self.settings.update(seed)
        self.seed_hash = data.get("seed_hash")
        self._adopt_seed = False
        self.progress.collected = set(data.get("collected") or [])
        blank = Progress()
        self.progress.items = frozenset(data["items"]) if "items" in data else blank.items
        self.progress.small_keys = dict(data.get("small_keys") or blank.small_keys)
        for name, dungeon in self.maps.items():
            if name in data:
                dungeon.model.load(data[name])
            # A map the file leaves out still goes by the new items and settings
            dungeon.model.update()
            dungeon.replaced()

    def _clear(self) -> None:
        blank = Progress()
        self.progress.collected, self.progress.items, self.progress.small_keys = set(), blank.items, blank.small_keys
        for dungeon in self.maps.values():
            dungeon.model.reset()
            dungeon.replaced()

    # -------------------------------------------------------------------- autosave

    def start_autosave(self) -> None:
        """Load the map the last run left, and keep the map saved from here on."""
        self.autosave_on = True
        self._latest = self.storage.read(LATEST)
        if self._latest is not None:
            self._load_autosave(self._latest)

    def save_later(self) -> None:
        """The map changed. It is saved once the changes stop."""
        if self.autosave_on:
            self._cancel_save()
            self._save_timer = asyncio.get_running_loop().call_later(SAVE_DELAY, self.save_now)

    def _cancel_save(self) -> None:
        if self._save_timer is not None:
            self._save_timer.cancel()
            self._save_timer = None

    def save_now(self) -> bool:
        """Save the map to its seed's file. False if it was not saved."""
        if not self.autosave_on:
            return False
        self._cancel_save()
        name = autosave_name(self.seed_hash)
        try:
            self.storage.write(name, yaml.dump(self.tracker_data(), explicit_end=True))
            if name != self._latest:
                self.storage.write(LATEST, name)
                self._latest = name
        except OSError as error:
            self.autosave_on = False
            self.ui.warn("Autosave failed", f"{name}\n\n{error}\n\nAutosave has been turned off.")
            return False
        return True

    def _load_autosave(self, name: str) -> bool:
        """Show the map an autosave holds. False if there is none, or it could not be read."""
        try:
            text = self.storage.read(name)
            if text is None:
                return False
            if not text.endswith("...\n"):
                raise ValueError("the file is cut short")
            self.load_data(yaml.safe_load(text))
        except Exception as error:
            # Saving now would overwrite the file that failed to load
            self.autosave_on = False
            self._cancel_save()
            self.ui.warn("Autosave not loaded", f"{name}\n\n{error!r}\n\nThe file has been left as it is, and autosave has been turned off.")
            return False
        return True

    # ----------------------------------------------------------- which map to show

    async def seed_seen(self, seed_hash: str) -> bool:
        """A game with this seed is being read: show its map. False if the user chose to stop tracking instead."""
        async with self._deciding:
            self.game_seed = seed_hash
            if seed_hash == self.seed_hash:
                return True
            saved = autosave_name(seed_hash)
            if self.seed_hash is None:
                # The map has not been seen in a game. It is this seed's, unless this seed has a map already
                adopt, self._adopt_seed = self._adopt_seed, False
                if self.autosave_on and not adopt and self.storage.read(saved) is not None:
                    answer = await self.ui.ask(
                        "Saved map found",
                        "This seed already has a saved map.\n\nKeeping the map on screen will save it over that one.\n"
                        "Disconnecting leaves both maps as they are.",
                        USE_SAVED,
                        KEEP_MAP,
                        DISCONNECT,
                    )
                    if answer == DISCONNECT:
                        return False
                    if answer == USE_SAVED:
                        self._swap_to(saved)
            elif not self._swap_to(saved):
                answer = await self.ui.ask(
                    "Different seed",
                    "The game is a different seed from this map, and the map could not be put away in its autosave.\n\n"
                    "Keeping it will add the new seed's rooms to it.\nDisconnecting leaves it as it is.",
                    NEW_MAP,
                    KEEP_MAP,
                    DISCONNECT,
                )
                if answer == DISCONNECT:
                    return False
                if answer == NEW_MAP:
                    self._clear()
            self.seed_hash = seed_hash
            self.save_later()
            return True

    def _swap_to(self, saved: str) -> bool:
        """Put the map away in its autosave and show the saved one, or an empty map. False if it could not be put
        away: it is then left on screen."""
        if not self.save_now():
            return False
        if not self._load_autosave(saved):
            self._clear()
        return True

    async def new_map(self) -> None:
        """Start an empty map that belongs to no seed."""
        async with self._deciding:
            adopt = False
            if self.connected:
                text = (
                    "You are connected to a game. The new map will be attached to that game's seed, and will replace "
                    "the map saved for that seed. That map cannot be brought back."
                )
                if await self.ui.ask("Connected to a game", text, NEW_MAP, CANCEL) != NEW_MAP:
                    return
                adopt = True
            elif (self.seed_hash is None or not self.autosave_on) and self._has_content():
                if await self.ui.ask("Start a new map?", "The map on screen will be discarded.", NEW_MAP, CANCEL) != NEW_MAP:
                    return
            if self._save_timer is not None:
                self.save_now()
            self._clear()
            self.seed_hash, self._adopt_seed = None, adopt
            self.save_later()

    def _has_content(self) -> bool:
        return any(dungeon.model.edited for dungeon in self.maps.values()) or self.progress != Progress()

    async def open_text(self, text: str) -> None:
        """Open a tracker file or a spoiler log."""
        async with self._deciding:
            spoiled = None
            try:
                data = yaml.safe_load(text)
            except yaml.YAMLError:
                data = None
            if not (isinstance(data, dict) and any(name in data for name in self.maps)):
                spoiled = spoiler.read(text.splitlines())
                if spoiled is None:
                    self.ui.warn("File not opened", "Neither a tracker file nor a spoiler log the tracker can read.")
                    return
                data = {name: {} for name in self.maps}
            seed = data.get("seed_hash")
            if self.connected and seed is not None and seed != self.game_seed:
                text = "This map is for a different seed from the game being tracked.\n\nDisconnecting opens it and stops auto-tracking."
                if await self.ui.ask("Different seed", text, DISCONNECT, CANCEL) != DISCONNECT:
                    return
                self.ui.stop_tracking()
            if self._save_timer is not None:
                self.save_now()
            try:
                self.load_data(data)
            except Exception as error:
                self.ui.warn("File not opened", f"{error!r}\n\nThe map has been left as it was.")
                return
            if spoiled is not None:
                self._show_seed(*spoiled)

    def _show_seed(self, seed: SeedMap, marks: Mapping[str, str] | None = None) -> None:
        links = seed.links(self.settings["decoupled_doors"])
        for dungeon in self.maps.values():
            entrances = {name: door for name, door in seed.entrances.items() if name in dungeon_lobbies[dungeon.model.tab_world]}
            dungeon.model.show_seed(links, entrances, marks)
            dungeon.replaced()

    # -------------------------------------------------------------------- progress

    def toggle_collected(self, check: str) -> None:
        self._set_progress(self.progress.collected ^ {check}, self.progress.items, self.progress.small_keys)

    def checks_read(self, memory: Mapping[str, bytes]) -> None:
        """The game's tables of what has been collected and the items held."""

        def word(table: str, room: int) -> int:
            return int.from_bytes(memory[table][room * 2 : room * 2 + 2], "little")

        collected = {name for name, check in checks.items() if any(word(table, room) & mask for table, room, mask in check["flags"])}
        collected |= {drop.name for drops in DROPS.values() for drop in drops if word(drop.kind, drop.room) & drop.mask}
        read = seed_settings.read(memory["items"])
        settings_changed = any(self.settings[name] != value for name, value in read.items())
        self.settings.update(read)
        items = items_held(memory["items"]) | events_held(memory["room"])
        keys = small_keys(memory["items"], memory["dungeon"][0])
        if settings_changed or (collected, items, keys) != (self.progress.collected, self.progress.items, self.progress.small_keys):
            self._set_progress(collected, items, keys)

    def _set_progress(self, collected: set[str], items: frozenset[str], keys: dict[str, int]) -> None:
        self.progress.collected, self.progress.items, self.progress.small_keys = collected, items, keys
        for dungeon in self.maps.values():
            dungeon.model.held_changed()
            dungeon.changed()
