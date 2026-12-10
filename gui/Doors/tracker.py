"""The tracker without its window: every dungeon's map, the settings, what has been collected, which seed and autosave
the map belongs to, and auto-tracking. The desktop window (DoorsTracker.py) and the web page (web/page.py) each show one.

What it needs shown or asked goes through a UI, and what it keeps between launches goes through a Storage.
"""

import argparse
import asyncio
import traceback
from collections.abc import Coroutine, Iterable, Mapping
from typing import Any, Protocol

import yaml

import sni_tracker
from data.doors_data import dungeon_lobbies, eg_tile_multiuse, mandatory_tiles
from data.doors_sprite_data import all_dungeon_lobbies
from data.worlds_data import dungeon_worlds
from gui.Doors import drawing, seed_settings, spoiler, view
from gui.Doors.checks import DROPS, Drop, checks
from gui.Doors.graph_model import THUMB, GraphModel, Link, TileState
from gui.Doors.items import Slot, clicked
from gui.Doors.layout import LINK_GAP
from gui.Doors.logic import (
    BIG_KEYS,
    COMPASSES,
    FIRST_HEARTS,
    HEARTS,
    MAPS,
    SWORDLESS,
    Progress,
    events_held,
    hearts_held,
    items_held,
    small_keys,
    with_hearts,
)
from gui.Doors.options import (
    COUNTED,
    DEFAULT_SETTINGS,
    LIGHT_LOST,
    LIGHT_OFF,
    LIGHT_READING,
    LIGHT_WAITING,
    MODEL_OPTIONS,
    OPTIONS,
    in_range,
    parse_settings,
    right_kind,
)
from gui.Doors.rooms import DOORS, INTERIOR_DOORS, WHOLE, Node, Tile, door_vector
from gui.Doors.seed_map import SeedMap
from gui.Doors.view import Camera

# The map is autosaved this long after its last change, in seconds
SAVE_DELAY = 1.0
# and once more this long after that if Simulate is on, as the rooms keep moving
DRIFT_SAVE_DELAY = 10.0
SETTINGS = "settings.yaml"
LATEST = "latest.txt"  # holds the name of the autosave written last
AUTOSAVES = "autosaves.txt"  # the autosaves' names, the most recently written first: see _keep_autosaves
# Answers to the questions asked
NEW_MAP, KEEP_MAP, USE_SAVED, DISCONNECT, CANCEL = "Start a new map", "Keep this map", "Use the saved map", "Disconnect", "Cancel"
FORCE, OK, YES, NO = "Force Auto-Tracking", "OK", "Yes", "No"
# What older versions saved among the items held, and is not one: a swordless seed, and a seed with the swamp's dam
# and palace where they were
OLD_ITEMS = {SWORDLESS, "swamp in place"}
# Older versions' names for a dungeon
OLD_DUNGEONS = {"Agahnims_Tower": "Castle_Tower"}
# Settings that change which blocks there are, or their shapes
BLOCK_OPTIONS = {"auto_join", "trim_rooms", "split_rooms"}
# Settings of the layout's forces
FORCE_OPTIONS = {"spacing", "dead_end_pull", "repulsion"}
# The other settings the models go by
MAP_OPTIONS = {"show_all_doors", "hide_single_route_tiles", *seed_settings.DEFAULTS}



class UI(Protocol):
    """What shows a Tracker. Each *_changed method says what to show again: the new values are in the Tracker."""

    # Returns the answer picked. Closing the dialog picks the last.
    # warning: the text is html, and the last answer is the default
    async def ask(self, title: str, text: str, *answers: str, warning: bool = False) -> str: ...

    def warn(self, title: str, text: str) -> None: ...

    # Each returns what was picked, or None if nothing was
    async def pick_icon(self, dungeon: "DungeonMap") -> str | None: ...  # to put on a door of this map

    async def pick_boss(self) -> str | None: ...

    async def pick_enemy(self) -> str | None: ...  # a kind of enemy

    async def pick_tile(self, dungeon: "DungeonMap") -> Tile | None: ...  # a supertile to add to this map

    async def menu(self, *entries: str) -> str | None: ...  # at the mouse

    def option_changed(self, name: str) -> None: ...  # a setting, or whether it can be set

    def autosave_changed(self) -> None: ...  # autosave_on

    def tracking_changed(self) -> None: ...  # tracking, light and status

    def devices_changed(self) -> None: ...  # devices and device

    def map_changed(self, dungeon: str) -> None: ...  # anything drawn on one map

    def map_replaced(self, dungeon: str) -> None: ...  # by another map, with its own camera

    def rooms_moved(self, dungeon: str) -> None: ...  # nothing else on the map changed

    def player_moved(self, dungeon: str) -> None: ...

    def held_changed(self) -> None: ...  # the items and small keys in progress

    def repaint_maps(self) -> None: ...  # what is collected, which drops are checks, or the player's picture

    def highlight_dungeon(self, dungeon: str | None) -> None: ...  # the one the player is in

    def select_dungeon(self, dungeon: str) -> None: ...  # put its map on screen, and call Tracker.show

    # Call Tracker.autosave_due after this many seconds, in place of any call already waiting
    def save_after(self, seconds: float) -> None: ...

    def cancel_save(self) -> None: ...

    def start_task(self, work: Coroutine[Any, Any, None]) -> asyncio.Task[None]: ...


class Storage(Protocol):
    """Named text files. read and write raise OSError on failure, and read ValueError for what is not text."""

    def exists(self, name: str) -> bool: ...

    def read(self, name: str) -> str: ...

    def write(self, name: str, text: str) -> None: ...

    def names(self) -> list[str]: ...  # of every file, the most recently written first if the storage knows

    def remove(self, name: str) -> None: ...  # raises OSError on failure

    def location(self, name: str) -> str: ...  # what to call the file in a message


def autosave_name(seed_hash: str | None) -> str:
    """Each seed's map has its own file. A map not yet seen in a game has no seed."""
    return f"autosave-{seed_hash}.yaml" if seed_hash else "autosave.yaml"


def is_autosave(name: str) -> bool:
    return name == autosave_name(None) or (name.startswith("autosave-") and name.endswith(".yaml"))


class DungeonMap:
    """One dungeon's map, and what can be done to it: by the player, and by sni_tracker.py as it follows the game."""

    def __init__(self, tracker: "Tracker", name: str):
        self.tracker = tracker
        self.name = name
        self.model = GraphModel(dungeon_worlds[name], tracker.settings, tracker.progress)
        for option, attribute in MODEL_OPTIONS.items():
            setattr(self.model, attribute, tracker.settings[option])
        self.camera: Camera | None = None  # None until the UI has fitted the map in view
        self._followed: Node | None = None  # the node the player was last seen in, for follow_player
        self.selected_door: str | None = None  # first door of a link being made
        self._forces_stale = False  # a setting of the forces changed while another map was on screen

    def changed(self) -> None:
        self.tracker.ui.map_changed(self.name)
        self.tracker.save_later()

    def _replaced(self) -> None:
        self._select_door(None)
        self.tracker.ui.map_replaced(self.name)
        self.tracker.save_later()

    # -------------------------------------------------------------------- settings

    def option_changed(self, name: str) -> None:
        if name in MODEL_OPTIONS:
            setattr(self.model, MODEL_OPTIONS[name], self.tracker.settings[name])
        if name in FORCE_OPTIONS:
            # The other maps settle when they are next shown, not at every step of a slider
            self._forces_stale = True
            if self.tracker.shown == self.name:
                self.settle_if_stale()
        elif name in BLOCK_OPTIONS:
            self.relayout()
        elif name in MAP_OPTIONS:
            self.model.update()
            self.changed()

    def settle_if_stale(self) -> None:
        if self._forces_stale:
            self._forces_stale = False
            if not self.tracker.settings["simulate"]:
                self.model.settle(150)
            # What pushes the blocks apart changed, even if no room moved
            self._rooms_moved()

    # ----------------------------------------------------------------- saved state

    def save(self) -> dict[str, Any]:
        data = self.model.save()
        if self.camera is not None:
            x, y, zoom = self.camera
            data["camera"] = [round(x, 1), round(y, 1), round(zoom, 4)]
        return data

    def load(self, data: dict[str, Any]) -> None:
        had_positions = self.model.load(data)
        camera = data.get("camera")
        self.camera = (float(camera[0]), float(camera[1]), float(camera[2])) if camera and had_positions else None
        self._replaced()

    def clear(self) -> None:
        self.model.reset()
        self.camera = None
        self._replaced()

    def show_seed(self, links: list[tuple[str, str]], entrances: dict[str, str], marks: Mapping[str, str] | None = None) -> None:
        """Show the dungeon as the seed made it; see GraphModel.show_seed."""
        self.model.show_seed(links, entrances, marks)
        self.camera = None
        self._replaced()

    def reveal_bosses(self, bosses: dict[Tile, str]) -> None:
        self.model.reveal_bosses(bosses)
        self.changed()

    # ---------------------------------------------------------- done by the player

    def move_camera(self, x: float, y: float, zoom: float) -> None:
        """The UI moved its view of the map."""
        self.camera = (x, y, zoom)
        self.tracker.save_later()

    def follow_player(self, width: float, height: float) -> Camera | None:
        """For the UI's player_moved: where to move a view of this size, if the player has gone into another node that
        is not all in view and Follow player is on. Moves the camera there."""
        model = self.model
        node = model.player.node if model.player is not None else None
        if node == self._followed:
            return None
        self._followed = node
        if node is None or node not in model.pos or self.camera is None or not self.tracker.settings["follow_player"]:
            return None
        camera = view.follow(model, node, self.camera, width, height)
        if camera is not None:
            self.move_camera(*camera)
        return camera

    def relayout(self) -> None:
        if self.model.relayout():
            # There was nothing on the map to keep in view
            self.camera = None
            self._replaced()
        else:
            self.changed()

    def _rooms_moved(self) -> None:
        self.tracker.ui.rooms_moved(self.name)
        self.tracker.save_later()

    def drag(self, node: Node, dx: float, dy: float) -> None:
        self.model.drag(node, dx, dy)
        self._rooms_moved()

    def drop(self) -> None:
        """End a drag, if there is one."""
        if self.model.held:
            self.model.drop()
            self._rooms_moved()

    def _select_door(self, door: str | None) -> None:
        """Set the first door of a link being made, or None. While there is one the map shows every door."""
        self.selected_door = door
        self.model.linking = door is not None

    def cancel_link(self) -> None:
        if self.selected_door is not None:
            self._select_door(None)
            self.changed()

    def click_door(self, door: str) -> None:
        """Pick the first door of a link, or link the picked one to this."""
        model, first = self.model, self.selected_door
        if door in INTERIOR_DOORS or door in model.lobby_door_names():
            return
        if first is None:
            if model.has_target(door) or model.unlinkable(door):
                return
            self._select_door(door)
        elif door == first:
            self._select_door(None)
        elif (model.has_target(door) and not model.decoupled()) or not model.can_link(first, door):
            return
        else:
            self._select_door(None)
            model.add_link(first, door)
        self.changed()

    def remove_link(self, link: Link) -> None:
        self.model.remove_link(link)
        self.changed()

    def toggle_expanded(self, node: Node) -> None:
        self.model.toggle_expanded(node)
        self.changed()

    def toggle_pinned(self, node: Node) -> None:
        self.model.set_pinned(node, node not in self.model.fixed)
        self.changed()

    def unpin_all(self) -> None:
        self.model.unpin_all()
        self.changed()

    def entrances_taken(self) -> set[str]:
        """The dungeon entrances that are on a door already."""
        return {lobby.lobby for lobby in self.model.lobby_doors if lobby.lobby in all_dungeon_lobbies}

    def annotate(self, door: str, icon: str) -> None:
        self.model.annotate(door, icon, all_dungeon_lobbies)
        self.changed()

    def remove_annotation(self, door: str) -> None:
        self.model.remove_annotation(door)
        self.changed()

    def set_entrance_used(self, door: str, used: bool) -> None:
        self.model.set_entrance_used(door, used)
        self.changed()

    def set_boss(self, tile: Tile, boss: str | None) -> None:
        self.model.set_boss(tile, boss)
        self.changed()

    def set_enemy(self, room: str, number: int, kind: str | None) -> None:
        self.model.set_enemy(room, number, kind)
        self.changed()

    def unavailable_tiles(self) -> set[Tile]:
        """The supertiles that cannot be added: on this map already, or on as many maps as they can be."""
        used: dict[Tile, int] = {}
        for dungeon in self.tracker.maps.values():
            for tile in dungeon.tiles:
                used[tile] = used.get(tile, 0) + 1
        return {tile for tile, count in used.items() if count >= eg_tile_multiuse.get(tile, 1)} | set(self.tiles)

    def place_beyond(self, door: str) -> tuple[float, float] | None:
        """Where to add a supertile for a door to lead to. None if the door is linked already, or is an interior one."""
        if self.model.has_target(door) or door in INTERIOR_DOORS:
            return None
        x, y = self.model.port(door)
        dx, dy = door_vector(door) or (1, 0)
        reach = THUMB / 2 + LINK_GAP
        return x + dx * reach, y + dy * reach

    def add_tile(self, tile: Tile, x: float, y: float) -> None:
        # Added by hand: show it lit
        if self.model.add_tile(tile, has_been_lit=True, at=(x, y)):
            self.changed()

    def can_remove(self, tile: Tile) -> bool:
        """Whether the map can do without a supertile. The dungeon's own first rooms stay."""
        return tile not in mandatory_tiles[self.model.tab_world]

    async def ask_to_remove(self, tile: Tile) -> None:
        """Remove a supertile if the user confirms it."""
        question = f"Remove {WHOLE.title(Node(*tile))} and every link, lobby and annotation on it?"
        if await self.tracker.ui.ask("Remove supertile", question, YES, NO, warning=True) == YES:
            self.remove_tile(tile)

    def remove_tile(self, tile: Tile) -> None:
        if self.model.remove_tile(tile):
            selected = DOORS.get(self.selected_door) if self.selected_door else None
            if selected is not None and selected.tile == tile:
                self._select_door(None)
            self.changed()

    def counts(self, node: Node) -> list[drawing.Count]:
        """The counts of pots and enemies drawn on a node."""
        return drawing.counts(self.model, node, self.tracker.drops_left(node.tile)) if self.tracker.settings["show_checks"] else []

    # ------------------------------------------------- called by sni_tracker.py

    @property
    def tiles(self) -> dict[Tile, TileState]:
        return self.model.tiles

    def auto_add_tile(self, tile: Tile, was_lit: bool = False, player: tuple[float, float] | None = None) -> None:
        """Add a supertile the player entered. player=(x, y) within it."""
        if self.model.add_tile(tile, has_been_lit=was_lit, player=player):
            self.changed()

    def auto_light_tile(self, tile: Tile) -> None:
        """A dark supertile on the map has been seen lit."""
        if self.model.light(tile):
            self.changed()

    def auto_draw_player(self, x: float, y: float, tile: Tile) -> None:
        if tile not in self.tiles:
            return
        node = self.model.move_player(tile, x, y)
        if node is None:
            return  # part not known yet; see GraphModel.locate
        self._player_moved(node)

    def _player_moved(self, node: Node | None) -> None:
        """node: where the player is now, if that is known. It can be a part of a supertile not shown until now."""
        if node is not None and node not in self.model.pos:
            self.model.update()
            self.changed()
        self.tracker.ui.player_moved(self.name)

    def clear_player(self) -> None:
        if self.model.player is not None:
            self.model.clear_player()
            self.tracker.ui.player_moved(self.name)

    def auto_add_door_link(self, door: str | None, linked_door: str | None) -> None:
        added = self.model.auto_add_door_link(door, linked_door)
        self.arrived(linked_door, added)

    def auto_add_lobby(self, door: str | None) -> None:
        added = self.model.auto_add_lobby(door)
        self.arrived(door, added)

    def arrived(self, door: str | None, map_changed: bool = False) -> None:
        """The player came into a room by this door. map_changed: that has put something on the map."""
        used = len(self.model.used_entrances)
        if door is not None:
            self.model.arrive(door)
        # Coming in by a drop or the mirror route for the first time makes it a way in: its marker and the checks change
        if map_changed or len(self.model.used_entrances) != used:
            self.changed()
        self._player_moved(self.model.located)

    def auto_dropped_in(self, tile: Tile, x: float, y: float) -> None:
        """The player fell into the dungeon from outside and landed at (x, y) of a supertile."""
        used = len(self.model.used_entrances)
        self.model.dropped_in(tile, x, y)
        if len(self.model.used_entrances) != used:
            self.changed()


class Tracker:
    """Has what sni_tracker.py needs from a window: see TrackerUI there."""

    def __init__(self, ui: UI, storage: Storage, sni_args: argparse.Namespace, track_by_default: bool = True):
        """sni_args: the port SNI is on, and debug.
        track_by_default: whether auto-tracking is on until the user first sets it.
        """
        self.ui = ui
        self.storage = storage
        self.sni_args = sni_args
        self.settings: dict[str, Any] = DEFAULT_SETTINGS | {"tracking": track_by_default}  # shared with every map's model
        self._keep_settings = True  # False once they could not be written
        self._load_settings()
        # Read from the game, clicked, or loaded with the map. Kept in the tracker file
        self.progress = Progress()
        self.seed_hash: str | None = None  # of the game the map was made on, once known; kept in the tracker file

        self.autosave_on: bool = self.settings["autosave"]  # File -> Autosave, for this run
        self._autosave_started = False  # see start_autosave
        self._unsaved = False  # the map changed, and is saved at the next autosave_due
        self._latest: str | None = None  # the autosave the next launch loads, as LATEST says
        self._autosaves: list[str] | None = None  # as AUTOSAVES has them, once read
        self._adopt_seed = False  # the next seed read takes this map without a question: see new_map
        # Held while deciding which map to show. An answer is waited for, and the game's readings and the menu must
        # not start a second decision meanwhile
        self._deciding = asyncio.Lock()

        self._task: asyncio.Task[None] | None = None  # auto-tracking, while it is on
        self._race_question: asyncio.Task[None] | None = None
        self.status = ""  # what auto-tracking is doing
        self.devices: list[str] = []  # as SNI last listed them
        self.device: str | None = None  # the one last read from
        self.devices_wanted = False  # SNI is to be asked for the list again
        self._connected = False
        self._lost = False
        self.game_seed: str | None = None  # of the game being read, once it has been seen
        self.game_drops: dict[str, bytes] | None = None  # see drop_checks_read
        self._player_heads: list[bytes] = []  # see player_sprite_read
        self._player_dungeon: str | None = None
        self.cheat_wanted = False  # every dungeon is to be shown as the seed made it, and has not been yet

        self.shown: str | None = None  # the dungeon whose map is on screen; see show
        self.maps = {name: DungeonMap(self, name) for name in dungeon_worlds if name not in ("Overworld", "Underworld")}

    # -------------------------------------------------------------------- settings

    def _load_settings(self) -> None:
        try:
            if self.storage.exists(SETTINGS):
                self.settings.update(parse_settings(self.storage.read(SETTINGS)))
        except Exception as error:
            traceback.print_exc()
            self.ui.warn(
                "Settings not loaded",
                f"{self.storage.location(SETTINGS)}\n\n{error!r}\n\nThe default settings are used. The file is replaced the next "
                "time a setting changes, or when the tracker closes.",
            )
        # A saved slider value outside the slider's range is brought into it
        for name, option in OPTIONS.items():
            if option.slider:
                self.settings[name] = in_range(option, self.settings[name])

    def set_setting(self, name: str, value: Any) -> None:
        """Change a setting and keep it for the next launch."""
        self.settings[name] = value
        if self._keep_settings:
            try:
                self.storage.write(SETTINGS, yaml.dump(self.settings))
            except OSError as error:
                traceback.print_exc()
                # Said once: no more writes are tried this run
                self._keep_settings = False
                self.ui.warn("Settings not saved", f"{self.storage.location(SETTINGS)}\n\n{error!r}\n\nSettings changed from now on are not kept.")

    def set_option(self, name: str, value: bool | float | str) -> None:
        """Change a setting that is shown, in every map."""
        self.set_setting(name, value)
        self.ui.option_changed(name)
        for dungeon in self.maps.values():
            dungeon.option_changed(name)

    def show(self, dungeon: str) -> None:
        """This dungeon's map is now the one on screen."""
        if dungeon == self.shown:
            return
        if self.shown is not None:
            self.set_setting("tab", dungeon)
        self.shown = dungeon
        self.maps[dungeon].settle_if_stale()

    # ---------------------------------------------------------------- tracker data

    def tracker_data(self) -> dict[str, Any]:
        """Everything a tracker file holds."""
        data: dict[str, Any] = {name: dungeon.save() for name, dungeon in self.maps.items()}
        if self.seed_hash is not None:
            data["seed_hash"] = self.seed_hash
        data["collected"] = sorted(self.progress.collected)
        data["items"], data["small_keys"] = sorted(self.progress.items), dict(self.progress.small_keys)
        data["seed"] = {name: self.settings[name] for name in seed_settings.DEFAULTS}
        return data

    def tracker_file(self) -> str:
        return yaml.dump(self.tracker_data())

    def load_data(self, data: dict[str, Any]) -> None:
        """Show the map a tracker file holds. If any of it cannot be shown, the map that was on screen is put back
        and the error is raised."""
        before, adopt, cheat = self.tracker_data(), self._adopt_seed, self.cheat_wanted
        try:
            self._show_data(data)
        except Exception:
            self._show_data(before)
            self._adopt_seed, self.cheat_wanted = adopt, cheat
            raise

    def _show_data(self, data: dict[str, Any]) -> None:
        data = {OLD_DUNGEONS.get(name, name): value for name, value in data.items()}
        # A file from before these were saved has neither
        items, keys = data.get("items"), data.get("small_keys")
        if items is not None and not isinstance(items, list):
            raise ValueError(f"items: {items!r}")
        # The seed's settings the map was saved with. One the file does not have stays as it is, and so does one
        # this version does not know
        seed = data.get("seed", {})
        if not isinstance(seed, dict):
            raise ValueError(f"seed: {seed!r}")
        seed = {name: value for name, value in seed.items() if name in seed_settings.DEFAULTS}
        for name, value in seed.items():
            if not right_kind(name, value):
                raise ValueError(f"seed {name}: {value!r}")
        if items is not None and SWORDLESS in items:
            # A file from before the seed's settings were saved has two of them among the items held
            seed.setdefault("swordless", True)
        blank = Progress()

        self.seed_hash, self.progress.collected = data.get("seed_hash"), set(data.get("collected") or [])
        self.progress.items = blank.items if items is None else frozenset(items) - OLD_ITEMS
        self.progress.small_keys = blank.small_keys if items is None else dict(keys or {})
        self._adopt_seed = self.cheat_wanted = False
        for name, value in seed.items():
            if self.settings[name] != value:
                self.set_setting(name, value)
                self.ui.option_changed(name)
        for name, dungeon in self.maps.items():
            if name in data:
                dungeon.load(data[name])
            else:
                # Left as it was, but for going by the new items and settings
                dungeon.model.update()
                dungeon.changed()
        self.ui.held_changed()

    def _clear_map(self) -> None:
        self.progress.collected = set()
        self._forget_game()
        for dungeon in self.maps.values():
            dungeon.clear()

    def _forget_game(self) -> None:
        """The map on screen is another one now, or another game's. What was read from the game before, and what was
        asked of it, is not for this one."""
        self.cheat_wanted = False
        blank = Progress()
        if (self.progress.items, self.progress.small_keys) != (blank.items, blank.small_keys):
            self.set_held(blank.items, blank.small_keys)

    # -------------------------------------------------------------------- autosave

    def start_autosave(self, restore: bool = True) -> None:
        """Keep the map saved from here on. restore: first load the map the last run left.

        Nothing is saved before this is called, so a new tracker cannot save its empty map over a file.
        """
        if restore and self.autosave_on and self.storage.exists(LATEST):
            try:
                self._latest = self.storage.read(LATEST).strip()
            except (OSError, ValueError) as error:
                self._stop_autosave(
                    "Autosave not loaded",
                    f"{self.storage.location(LATEST)}\n\n{error!r}\n\nThe saved maps have been left as they are, and File -> Autosave has "
                    "been turned off.",
                )
            else:
                self._load_autosave(self._latest)
        self._autosave_started = True
        if not restore:
            self.save_later()

    @property
    def _autosaving(self) -> bool:
        return self._autosave_started and self.autosave_on

    def set_autosave(self, on: bool) -> None:
        self.autosave_on = on
        self.set_setting("autosave", on)
        self.ui.autosave_changed()
        if on:
            self.save_later()
        else:
            self._cancel_save()

    def _stop_autosave(self, title: str, text: str) -> None:
        """Turn autosave off after an exception, and say why. For this run only: the setting is kept."""
        traceback.print_exc()
        self.autosave_on = False
        self._cancel_save()
        self.ui.autosave_changed()
        self.ui.warn(title, text)

    def save_later(self) -> None:
        """The map changed. It is saved once the changes stop."""
        if self._autosaving:
            self._unsaved = True
            self.ui.save_after(SAVE_DELAY)

    def autosave_due(self) -> None:
        """The time given to UI.save_after has passed."""
        changed = self._unsaved
        if self.save_now() and changed and self.settings["simulate"]:
            self.ui.save_after(DRIFT_SAVE_DELAY)

    def _cancel_save(self) -> None:
        self._unsaved = False
        self.ui.cancel_save()

    def save_now(self) -> bool:
        """Save the map to its seed's file. False if it was not saved: autosave is off, or the write failed."""
        if not self._autosaving:
            return False
        self._cancel_save()
        name = autosave_name(self.seed_hash)
        try:
            # The end marker shows the file is whole when it is read back
            self.storage.write(name, yaml.dump(self.tracker_data(), explicit_end=True))
            if name != self._latest:
                self.storage.write(LATEST, name)
                self._latest = name
            self._keep_autosaves(name)
        except OSError as error:
            self._stop_autosave(
                "Autosave failed",
                f"{self.storage.location(name)}\n\n{error!r}\n\nFile -> Autosave has been turned off. Turn it on again to retry.",
            )
            return False
        return True

    def _keep_autosaves(self, saved: str) -> None:
        """An autosave was just written. Removes the oldest autosaves past the number the Seeds kept setting says."""
        listed = self._autosaves  # as AUTOSAVES has them
        if listed is None:
            listed = []
            if self.storage.exists(AUTOSAVES):
                try:
                    listed = self.storage.read(AUTOSAVES).split()
                except ValueError:
                    traceback.print_exc()  # written again below
            # Those written before the list was kept count as the oldest, in the storage's order
            autosaves = listed + [name for name in self.storage.names() if is_autosave(name) and name not in listed]
        else:
            autosaves = listed
        autosaves = [saved, *(name for name in autosaves if name != saved)]
        kept = autosaves[: int(self.settings["autosaves_kept"])]
        for name in autosaves[len(kept) :]:
            try:
                self.storage.remove(name)
            except OSError:
                traceback.print_exc()
                kept.append(name)  # tried again at the next save
        if kept != listed:
            self.storage.write(AUTOSAVES, "\n".join(kept))
        self._autosaves = kept

    def _load_autosave(self, name: str) -> bool:
        """Show the map an autosave holds. False if it could not be read: the file is then left alone."""
        try:
            text = self.storage.read(name)
            if not text.endswith("...\n"):
                raise ValueError("the file is cut short")
            data = yaml.safe_load(text)
            if not isinstance(data, dict):
                raise ValueError("not a tracker file")
            self.load_data(data)
        except Exception as error:
            # Saving now would overwrite the file that failed to load
            self._stop_autosave(
                "Autosave not loaded",
                f"{self.storage.location(name)}\n\n{error!r}\n\nThe file has been left as it is, and File -> Autosave has been turned off. "
                "Turning it on again will save over the file.",
            )
            return False
        return True

    # ----------------------------------------------------------- which map to show

    async def seed_seen(self, seed_hash: str) -> bool:
        """The auto-tracker is in a game with this hash. Each seed has its own autosave: a new seed swaps maps.

        Returns False if the user chose to disconnect and leave the map as it is: tracking must stop.

        The map on screen is only given another seed's hash once it has been swapped for that seed's map, or
        the user has said what to do with it. Otherwise one seed's map could be saved over another's.
        """
        async with self._deciding:
            self.game_seed = seed_hash
            if seed_hash == self.seed_hash:
                return True
            saved = autosave_name(seed_hash)
            if self.seed_hash is None:
                adopt, self._adopt_seed = self._adopt_seed, False
                # The map on screen has not been seen in a game. It is this seed's, unless this seed has a map already
                if self._autosaving and not adopt and self.storage.exists(saved):
                    answer = await self.ui.ask(
                        "Saved map found",
                        "This seed already has a saved map.\n\nKeeping the map on screen will save it over that one.\n"
                        "Disconnecting leaves both maps as they are.",
                        USE_SAVED,
                        KEEP_MAP,
                        DISCONNECT,
                    )
                    if answer == DISCONNECT:
                        return self._disconnect()
                    if answer == USE_SAVED and not self._swap_to(saved):
                        # Kept on screen, it would be saved over the saved map
                        self.ui.warn(
                            "Saved map not opened",
                            "The map on screen could not be put away in its autosave, so it has been left on screen and "
                            "auto-tracking has been turned off. Both maps are as they were.",
                        )
                        return self._disconnect()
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
                    return self._disconnect()
                if answer == NEW_MAP:
                    self._clear_map()
                else:
                    self._forget_game()  # the map is kept, for another game
            self.seed_hash = seed_hash
            self.save_later()
            return True

    def _disconnect(self) -> bool:
        """For seed_seen: auto-tracking is to stop, and stay off at the next launch. Returns False, as seed_seen does."""
        self.set_setting("tracking", False)
        return False

    def _swap_to(self, saved: str) -> bool:
        """Put the map on screen away in its autosave and show the saved one, or an empty map if there is none.

        False if the map on screen could not be put away, or autosave is off: it is then left on screen.
        """
        if not self.save_now():
            return False
        if not (self.storage.exists(saved) and self._load_autosave(saved)):
            self._clear_map()
        return True

    async def new_map(self) -> None:
        """File -> New: an empty map that belongs to no seed."""
        async with self._deciding:
            adopt = False
            if self.connected:
                answer = await self.ui.ask(
                    "Connected to a game",
                    "<h1>YOU ARE CONNECTED TO A GAME</h1>"
                    "<p style='font-size: 13pt'>The new map will be attached to that game's seed as soon as the tracker "
                    "next reads it, and will <b>REPLACE THE MAP SAVED FOR THAT SEED</b>.</p>"
                    "<p style='font-size: 13pt'>That map cannot be brought back.</p>",
                    NEW_MAP,
                    CANCEL,
                    warning=True,
                )
                if answer != NEW_MAP:
                    return
                # Chosen knowing that: the new map takes the game's seed without a second question
                adopt = True
            elif any(dungeon.model.edited for dungeon in self.maps.values()) or self.progress != Progress():
                # Not connected. A map with a seed stays in that seed's autosave; any other has nowhere to go
                if self.seed_hash is None or not self._autosaving:
                    answer = await self.ui.ask(
                        "Start a new map?",
                        "<p>The map on screen will be discarded.</p><p>"
                        + (
                            "It belongs to no seed, so the new map takes its place in the autosave."
                            if self.seed_hash is None
                            else "Autosave is off, so it is not saved anywhere."
                        )
                        + "</p>",
                        NEW_MAP,
                        CANCEL,
                        warning=True,
                    )
                    if answer != NEW_MAP:
                        return
            self._save_changes()
            self._clear_map()
            self.seed_hash, self._adopt_seed = None, adopt
            self.save_later()

    def _save_changes(self) -> None:
        """The map on screen is about to be replaced: its last changes go to its autosave first."""
        if self._unsaved:
            self.save_now()

    async def open_text(self, text: str, name: str) -> bool:
        """Open a tracker file or a spoiler log. Returns whether a map was loaded: False leaves the map as it was.

        name: what to call the file in a message.
        """
        async with self._deciding:
            try:
                data = yaml.safe_load(text)
            except yaml.YAMLError:
                data = None
            spoiled = None
            # A tracker file is a mapping with the tabs in it: tracker_data writes every one
            if not (isinstance(data, dict) and any(OLD_DUNGEONS.get(key, key) in self.maps for key in data)):
                # A spoiler log starts every tab empty, then shows the log's map
                spoiled = spoiler.read(text.splitlines())
                if spoiled is None:
                    self.ui.warn(
                        "File not opened",
                        f"{name}\n\nNeither a tracker file nor a spoiler log the tracker can read: it needs a Doors section and one player.",
                    )
                    return False
                data = {dungeon: {} for dungeon in self.maps}
            seed = data.get("seed_hash")
            if seed is not None and self.game_seed is not None and seed != self.game_seed:
                # Left to the auto-tracker, the map would be put away again at the next reading, for the game's own
                answer = await self.ui.ask(
                    "Different seed",
                    "This map is for a different seed from the game being tracked.\n\n"
                    "Disconnecting opens it and stops auto-tracking. Tracking -> Reconnect to SNI starts tracking again, "
                    "and brings back the game's own map.",
                    DISCONNECT,
                    CANCEL,
                )
                if answer != DISCONNECT:
                    return False
                self.set_tracking(False)
            self._save_changes()
            try:
                self.load_data(data)
            except Exception as error:
                traceback.print_exc()
                self.ui.warn("File not opened", f"{name}\n\n{error!r}\n\nThe map has been left as it was.")
                return False
            if spoiled is not None:
                self._show_rooms(self.maps.values(), *spoiled)
            return True

    # -------------------------------------------------------------------- progress

    def set_collected(self, check: str, collected: bool) -> None:
        """A check was clicked on the map to collect it, or right clicked to take that back."""
        if (check in self.progress.collected) != collected:
            self._set_collected(self.progress.collected ^ {check})

    def _set_collected(self, collected: set[str]) -> None:
        self.progress.collected = collected
        self.ui.repaint_maps()
        self.save_later()

    def set_held(self, items: frozenset[str], small_keys: dict[str, int]) -> None:
        """What the player holds: as read from the game, or as clicked in the items panel. It is saved with the map."""
        self.progress.items, self.progress.small_keys = items, dict(small_keys)
        for dungeon in self.maps.values():
            dungeon.model.held_changed()
        self.ui.held_changed()
        self.save_later()

    # Clicks in the items panel. step: 1 for a click, -1 for a right click

    def click_slot(self, slot: Slot, step: int) -> None:
        self.set_held(clicked(slot, self.progress.items, step), self.progress.small_keys)

    def click_hearts(self, step: int) -> None:
        hearts = min(len(HEARTS), max(FIRST_HEARTS, hearts_held(self.progress.items) + step))
        self.set_held(with_hearts(self.progress.items, hearts), self.progress.small_keys)

    def click_small_keys(self, dungeon: str, step: int) -> None:
        keys = max(0, self.progress.small_keys.get(dungeon, 0) + step)
        self.set_held(self.progress.items, self.progress.small_keys | {dungeon: keys})

    def click_big_key(self, dungeon: str, step: int) -> None:
        """Either click takes the key or gives it back."""
        self.set_held(self.progress.items ^ {BIG_KEYS[dungeon]}, self.progress.small_keys)

    def drops_left(self, tile: Tile) -> list[Drop]:
        """The pots, and the enemies, of a supertile that are checks and still to be had.

        Which ones are checks is as the game being read has it, in its own tables. With no game read, it goes by
        the Seed panel's Pottery and Enemy Drops.
        """
        tables = self.game_drops

        def is_check(drop: Drop) -> bool:
            if tables is None:
                return self.settings[COUNTED[drop.kind]] in drop.modes
            return bool(int.from_bytes(tables[drop.kind][drop.room * 2 : drop.room * 2 + 2], "little") & drop.mask)

        return [drop for drop in DROPS.get(tile, ()) if is_check(drop) and drop.name not in self.progress.collected]

    def can_set(self, option: str) -> bool:
        """Whether a setting does anything. Pottery and Enemy Drops do not while a game's own tables are used."""
        return self.game_drops is None or option not in COUNTED.values()

    def _set_game_drops(self, tables: dict[str, bytes] | None) -> None:
        if tables != self.game_drops:
            self.game_drops = tables
            for name in COUNTED.values():
                self.ui.option_changed(name)  # see can_set
            self.ui.repaint_maps()

    @property
    def player_head(self) -> bytes | None:
        """The picture to draw the player with, in the mail they wear, as link_sprite.decode gives it. None for a cross."""
        if not self._player_heads:
            return None
        items = self.progress.items
        return self._player_heads[2 if "Red Mail" in items else 1 if "Blue Mail" in items else 0]

    # --------------------------------------------------------------- auto-tracking

    @property
    def tracking(self) -> bool:
        """Auto-tracking is on."""
        return self._task is not None

    @property
    def light(self) -> str:
        """The colour of the light on the Tracking panel's tab."""
        if not self.tracking:
            return LIGHT_OFF
        if self.connected:
            return LIGHT_READING
        return LIGHT_LOST if self.lost else LIGHT_WAITING

    def set_tracking(self, on: bool) -> None:
        """The user turned auto-tracking on or off, or on again to reconnect. Kept for the next launch."""
        self.set_setting("tracking", on)
        if on:
            self.start_tracking()
        else:
            self.stop_tracking()

    def pick_device(self, device: str) -> None:
        """The user picked the device to read from. Kept for the next launch."""
        self.set_setting("device", device)
        self.start_tracking()

    def start_tracking(self, forced: bool = False, device: str | None = None) -> None:
        """Start auto-tracking, again if it is on.

        device: the one to read from, if SNI lists it. None for the one the user last picked.
        """
        self.stop_tracking()
        self.status = "Connecting to SNI..."
        device = device or self.settings["device"]
        self._task = self.ui.start_task(sni_tracker.sni_probe(self, self.sni_args, forced_autotrack=forced, device=device))
        self._task.add_done_callback(self._tracking_ended)
        self.lost = False

    def stop_tracking(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self._task = None
            self.status = "Auto-tracking disabled"
            self.connected = False

    def _tracking_ended(self, task: asyncio.Task[None]) -> None:
        if task is not self._task:
            return  # stopped by hand, or started again
        self._task = None
        if not task.cancelled() and (error := task.exception()) is not None:
            print(f"Auto-tracking stopped: {error!r}")
            self.status = "Auto-tracking stopped (is SNI running?)"
        self.ui.tracking_changed()

    async def press(self, button: str) -> None:
        """A button of the Tracking panel was pressed. The View panel's act on the map shown, and are the UI's."""
        if button == "reconnect":
            self.set_tracking(True)
        elif button == "refresh_devices":
            self.devices_wanted = True
        elif button == "reveal_all":
            await self.reveal_all()
        else:
            raise ValueError(f"no button {button!r}")

    async def reveal_all(self) -> None:
        """The cheat: every map gets its dungeon from the seed's own map; see seed_map_wanted."""
        if not self.connected:
            self.ui.warn("Reveal All Tiles", "SNI connection required to cheat.")
        elif await self.ui.ask("Reveal All Tiles", "This will spoil the dungeon layouts. Are you sure?", YES, NO, warning=True) == YES:
            self.cheat_wanted = True

    # ------------------------------------------------- called by sni_tracker.py

    @property
    def connected(self) -> bool:
        return self._connected

    @connected.setter
    def connected(self, connected: bool) -> None:
        self._connected = connected
        self.ui.tracking_changed()
        if not connected:
            self.game_seed = None  # the next game read need not be the same one
            self._set_game_drops(None)

    @property
    def lost(self) -> bool:
        return self._lost

    @lost.setter
    def lost(self, lost: bool) -> None:
        self._lost = lost
        self.ui.tracking_changed()

    def set_status(self, text: str) -> None:
        self.status = text
        self.ui.tracking_changed()

    def set_devices(self, uris: list[str]) -> None:
        self.devices = uris
        self.ui.devices_changed()

    def race_rom_warning(self) -> None:
        # In a task of its own: forcing starts auto-tracking again, and this is called by the run that is ending
        if self._race_question is None or self._race_question.done():
            self._race_question = self.ui.start_task(self._offer_to_force())

    async def _offer_to_force(self) -> None:
        answer = await self.ui.ask(
            "Warning - Race Rom Detected",
            "<p>A Race Rom has been detected, auto-tracking has been automatically disabled.</p>"
            "<p>When auto-tracking is enabled, this tracker does not abide by the current auto-tracking rules set by "
            "the racing council.<br>You can continue to use this tracker, but you will need to manually track layouts.</p>"
            "<p>If you would like to continue using auto-tracking, you can force it to be enabled by clicking the "
            "button below.</p>",
            FORCE,
            OK,
            warning=True,
        )
        if answer == FORCE:
            self.start_tracking(forced=True, device=self.device)

    def highlight_dungeon(self, name: str | None) -> None:
        # The auto-tracker says so on every reading in a dungeon
        if name != self._player_dungeon:
            self._player_dungeon = name
            self.ui.highlight_dungeon(name)

    def select_dungeon(self, name: str) -> None:
        self.ui.select_dungeon(name)

    def player_sprite_read(self, heads: list[bytes]) -> None:
        """The player's head in each mail's colours, from the game's ROM: see link_sprite.decode. It is kept until
        another is read: it is the game's, not the map's."""
        # A sprite can have nothing for a head, where it is drawn all in its body: the player stays a cross
        self._player_heads = heads if any(heads[0][3::4]) else []
        self.ui.repaint_maps()

    def drop_checks_read(self, tables: Mapping[str, bytes]) -> None:
        """The game's tables of which pots and which enemies the seed made checks of, from its ROM: by name in
        seed_map.DROP_CHECK_READS. They are kept for as long as that game is read."""
        self._set_game_drops(dict(tables))

    def checks_read(self, memory: Mapping[str, bytes]) -> None:
        """The game's tables of what has been collected and the items held, as the auto-tracker just read them."""

        def word(table: str, room: int) -> int:
            return int.from_bytes(memory[table][room * 2 : room * 2 + 2], "little")

        collected = {name for name, check in checks.items() if any(word(table, room) & mask for table, room, mask in check["flags"])}
        # A pot emptied or an enemy's drop taken is collected like any check
        collected |= {drop.name for drops in DROPS.values() for drop in drops if word(drop.kind, drop.room) & drop.mask}
        if collected != self.progress.collected:
            # This also puts back any check clicked on the map that the game does not agree with
            self._set_collected(collected)
        # What the game shows of the seed's settings takes the place of what the Seed panel had
        for name, value in seed_settings.read(memory["items"]).items():
            if self.settings[name] != value:
                self.set_option(name, value)
        items = items_held(memory["items"]) | events_held(memory["room"])
        held = items, small_keys(memory["items"], memory["dungeon"][0])
        if held != (self.progress.items, self.progress.small_keys):
            # This also puts back anything clicked in the items panel that the game does not agree with
            self.set_held(*held)

    def _holding(self, option: str, items: Mapping[str, str]) -> set[str]:
        """The dungeons whose map, or compass, is held, if the option that has it reveal anything is on.

        items: MAPS or COMPASSES.
        """
        return {dungeon for dungeon, item in items.items() if item in self.progress.items} if self.settings[option] else set()

    def _rooms_for(self) -> list[DungeonMap]:
        """The maps to give their dungeon's rooms from the seed's own map: every map for the cheat, and one whose
        dungeon's map is held, until it has them."""
        with_map = self._holding("map_reveals", MAPS)
        return [dungeon for name, dungeon in self.maps.items() if self.cheat_wanted or (name in with_map and not dungeon.model.revealed)]

    def _bosses_for(self) -> list[DungeonMap]:
        """The maps to give their boss rooms' bosses from the seed's own map: every map for the cheat, and one whose
        dungeon's compass is held, while it has a boss room that has not had its boss."""
        with_compass = self._holding("compass_reveals", COMPASSES)
        return [dungeon for name, dungeon in self.maps.items() if self.cheat_wanted or (name in with_compass and dungeon.model.bosses_to_reveal())]

    @property
    def seed_map_wanted(self) -> bool:
        """Whether any of the seed's own map is still to be shown. The auto-tracker looks at each reading: it has
        the map from the game's ROM, and hands it to seed_map_read."""
        return bool(self._rooms_for() or self._bosses_for())

    def seed_map_read(self, seed: SeedMap) -> None:
        """The seed's own map, from the auto-tracker, which saw it was wanted. It is used and not kept: the
        auto-tracker has it for as long as it is reading that game. Nothing of it is wanted after."""
        self._show_rooms(self._rooms_for(), seed)
        # After the rooms, which may have put a boss room on the map
        for dungeon in self._bosses_for():
            dungeon.reveal_bosses(seed.bosses)
        self.cheat_wanted = False

    def _show_rooms(self, maps: Iterable[DungeonMap], seed: SeedMap, marks: Mapping[str, str] | None = None) -> None:
        """Show each map's dungeon as the seed made it. marks: door -> door type, from a spoiler log."""
        links = seed.links(self.settings["decoupled_doors"])
        for dungeon in maps:
            entrances = {name: door for name, door in seed.entrances.items() if name in dungeon_lobbies[dungeon.model.tab_world]}
            dungeon.show_seed(links, entrances, marks)
