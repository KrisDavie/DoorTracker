"""The Python side of the web page: the tracker's UI and storage, and the maps as JSON for page.js to draw.

page.js calls the Tracker and its DungeonMaps itself. What is here is for what it cannot pass or be given as it is.
"""

import argparse
import asyncio
import dataclasses
import json
from collections.abc import Coroutine

import grpc_web
from js import localStorage
from js import page as js_page  # the functions page.js has for this
from pyodide.ffi import JsException

grpc_web.install()

from data.room_bounds import room_bounds  # noqa: E402
from gui.Doors import drawing, style  # noqa: E402
from gui.Doors.bosses import BOSSES  # noqa: E402
from gui.Doors.graph_model import CHECK_SIZE, ENEMY_SIZE, THUMB, Edge, GraphModel  # noqa: E402
from gui.Doors.kill_rooms import NA, PICKS  # noqa: E402
from gui.Doors.options import AI_DISCLOSURE, CREDITS, PANELS  # noqa: E402
from gui.Doors.rooms import DUNGEON_BACKGROUNDS, SUPERTILES, WHOLE, EdgeKind, Node, entrance_only, supertile  # noqa: E402
from gui.Doors.tracker import DungeonMap, Tracker  # noqa: E402

SNI_PORT = 8190  # SNI's gRPC-web port
COUNT_PICTURES = {"enemy": "icons/Skull.png", "pot": "icons/Pot.png"}


class BrowserStorage:
    """The autosaves and the settings, in the browser's local storage."""

    def exists(self, name: str) -> bool:
        # JavaScript's null is not None in Python, but it is false
        return bool(localStorage.getItem(name))

    def read(self, name: str) -> str:
        text = localStorage.getItem(name)
        if not text:
            raise FileNotFoundError(name)
        return text

    def write(self, name: str, text: str) -> None:
        try:
            localStorage.setItem(name, text)
        except JsException as error:
            raise OSError(str(error)) from error

    def location(self, name: str) -> str:
        return f"{name}, in the browser's storage"


class Page:
    """Shows a Tracker: this is its UI."""

    def __init__(self):
        self.nodes: list[Node] = []  # the shown map's, in the order page.js has them
        self.edges: list[Edge] = []
        self._save: asyncio.TimerHandle | None = None
        # A browser can ask the user before it lets a site reach SNI, so not on a first visit
        self.tracker = Tracker(self, BrowserStorage(), argparse.Namespace(port=SNI_PORT, debug=False), track_by_default=False)

    @property
    def map(self) -> DungeonMap:
        assert self.tracker.shown is not None
        return self.tracker.maps[self.tracker.shown]

    @property
    def model(self) -> GraphModel:
        return self.map.model

    # ------------------------------------------------------------ the tracker's UI

    async def ask(self, title: str, text: str, *answers: str, warning: bool = False) -> str:
        return await js_page.ask(title, text, json.dumps(answers), warning)

    def warn(self, title: str, text: str) -> None:
        js_page.warn(title, text)

    def option_changed(self, name: str) -> None:
        js_page.showOption(name, json.dumps(self.tracker.settings[name]), self.tracker.can_set(name))

    def autosave_changed(self) -> None:
        js_page.showAutosave(self.tracker.autosave_on)

    def tracking_changed(self) -> None:
        js_page.showTracking(self.tracker.tracking, self.tracker.light, self.tracker.status or "Auto-tracking disabled")

    def devices_changed(self) -> None:
        js_page.showDevices(json.dumps(self.tracker.devices), self.tracker.device or "")

    def map_changed(self, dungeon: str) -> None:
        if dungeon == self.tracker.shown:
            js_page.mapChanged()

    def map_replaced(self, dungeon: str) -> None:
        js_page.mapReplaced(dungeon, json.dumps(self.tracker.maps[dungeon].camera))

    def rooms_moved(self, dungeon: str) -> None:
        if dungeon == self.tracker.shown:
            js_page.roomsMoved()

    def player_moved(self, dungeon: str) -> None:
        self.rooms_moved(dungeon)  # the player is in positions too

    def held_changed(self) -> None:
        js_page.mapChanged()

    def repaint_maps(self) -> None:
        js_page.mapChanged()

    def highlight_dungeon(self, dungeon: str | None) -> None:
        js_page.highlightDungeon(dungeon or "")

    def select_dungeon(self, dungeon: str) -> None:
        js_page.selectDungeon(dungeon)

    def save_after(self, seconds: float) -> None:
        self.cancel_save()
        self._save = asyncio.get_event_loop().call_later(seconds, self.tracker.autosave_due)

    def cancel_save(self) -> None:
        if self._save is not None:
            self._save.cancel()
            self._save = None

    def start_task(self, work: Coroutine) -> asyncio.Task:
        return asyncio.ensure_future(work)

    # ------------------------------------------------------------ starting

    def contents(self) -> str:
        """What the page builds its tabs, panels, pickers and Help menu from."""
        panels = {
            name: [[[heading, [{"kind": type(row).__name__, **dataclasses.asdict(row)} for row in rows]] for heading, rows in column] for column in columns]
            for name, columns in PANELS.items()
        }
        return json.dumps(
            {
                "dungeons": list(self.tracker.maps),
                "panels": panels,
                "settings": self.tracker.settings,
                "bosses": BOSSES,
                "enemies": PICKS,
                "notAnEnemy": NA,
                "about": {"AI Disclosure": AI_DISCLOSURE, "Credits": CREDITS},
            }
        )

    def start(self) -> None:
        """The page has its panels and its first map."""
        self.autosave_changed()
        self.devices_changed()
        self.tracking_changed()
        self.tracker.start_autosave()
        if self.tracker.settings["tracking"]:
            self.tracker.start_tracking()

    # ------------------------------------------------------------ the shown map

    def scene(self) -> str:
        """Everything drawn on the map, but for where the rooms are: see positions."""
        model = self.model
        self.nodes = [node for node in model.nodes() if node in model.pos]
        numbers = {node: number for number, node in enumerate(self.nodes)}
        icons = [
            {
                "door": icon.door,
                "entranceOnly": entrance_only(icon.door),
                "room": numbers[icon.node],
                "from": [icon.door_x, icon.door_y],
                "x": icon.x,
                "y": icon.y,
                "below": icon.name_below,
                "picture": icon.picture,
                "lobby": icon.lobby,
                "assumed": bool(icon.lobby) and model.assumed(icon.door),
            }
            for icon in drawing.door_icons(model)
        ]
        lines = drawing.lines(model)
        self.edges = [line.edge for line in lines]
        links = [
            {
                "a": numbers[line.node_a],
                "b": numbers[line.node_b],
                "from": line.offset_a,
                "to": line.offset_b,
                "facingA": line.facing_a,
                "facingB": line.facing_b,
                "colour": line.colour,
                "interior": line.edge.kind is EdgeKind.INTERIOR,
                "dashed": line.edge.kind in (EdgeKind.WARP, EdgeKind.INTERIOR),
                "bowed": line.bowed,
                "arrow": None if line.one_way is None else "a" if line.one_way == (line.edge.b, line.edge.a) else "b",
                "name": f"{line.edge.a} - {line.edge.b}",
                "tracked": line.edge.link is not None,
            }
            for line in lines
        ]
        return json.dumps(
            {
                "rooms": [self._room(node) for node in self.nodes],
                "icons": icons,
                "links": links,
                "background": DUNGEON_BACKGROUNDS.get(self.map.name, style.BACKGROUND),
                "thumb": THUMB,
                "checkSize": CHECK_SIZE,
                "countSize": drawing.COUNT_SIZE,
            }
        )

    def _room(self, node: Node) -> dict:
        model, settings = self.model, self.tracker.settings
        checks = []
        for check in model.check_spots(node) if settings["show_checks"] else []:
            look = drawing.check_style(model, check.name)
            checks.append({"name": check.name, "x": check.x, "y": check.y, "fill": look.fill, "edge": look.outline})
        doors = []
        for dot in model.door_dots(node):
            look = style.DOOR_STYLES[model.door_state(dot.door)]
            selected = dot.door == self.map.selected_door
            doors.append(
                {
                    "name": dot.door,
                    "x": dot.x,
                    "y": dot.y,
                    "fill": style.DOOR_SELECTED if selected else look.fill,
                    "edge": style.OUTLINE if selected else look.edge,
                    "radius": style.DOOR_RADIUS * look.scale,
                    "outline": look.outline,
                }
            )
        colour = style.dungeon_colour(supertile(node.tile).dungeon)
        hidden = model.is_hidden_dark(node.tile)
        trimmed = settings["trim_rooms"] and room_bounds.get(node.tile, {}).get("dead")
        return {
            "picture": f"{node.x}_{node.y}{'_trimmed' if trimmed else ''}",
            "pieces": sorted(model.pieces(node), key=lambda piece: (piece[1], piece[0])),
            "colour": colour,
            "pale": style.lighten(colour, 0.7),
            "hidden": hidden,
            "compact": node in model.compact,
            "title": "Dark room" if hidden else model.rooms.title(node),
            "pinned": node in model.fixed,
            "checks": checks,
            "doors": doors,
            "plates": self._plates(node),
            "counts": [{"count": len(count.drops), "picture": COUNT_PICTURES[count.kind], "x": count.x, "y": count.y} for count in self.map.counts(node)],
        }

    def _plates(self, node: Node) -> list[dict]:
        """The room's boss and its kill room's enemies. picture: None for one not known, "" for none."""
        model, plates = self.model, []
        for boss in model.boss_spots(node):
            fill, edge = drawing.boss_plate(model, boss)
            plates.append(
                {
                    "boss": boss.tile,
                    "name": boss.boss or "Boss",
                    "x": boss.x,
                    "y": boss.y,
                    "size": drawing.BOSS_SIZE,
                    "fill": fill,
                    "edge": edge,
                    "picture": f"bosses/{boss.boss}.png" if boss.boss else None,
                }
            )
        for enemy in model.enemy_spots(node):
            fill, edge = drawing.enemy_plate(model, enemy)
            plates.append(
                {
                    "enemy": [enemy.room, enemy.number],
                    "name": enemy.kind or "Enemy",
                    "x": enemy.x,
                    "y": enemy.y,
                    "size": ENEMY_SIZE,
                    "fill": fill,
                    "edge": edge,
                    "picture": f"enemies/{enemy.picture}.png" if enemy.picture else None if enemy.kind is None else "",
                }
            )
        return plates

    def positions(self) -> str:
        """Where each of scene's rooms is, the player as [x, y, the number of the room they are in], and what pushes
        the blocks apart if that is shown."""
        model, player = self.model, None
        if model.player is not None and model.player.node in self.nodes and model.player.node not in model.compact:
            x, y = model.pos[model.player.node]
            player = [x + (model.player.x / 512 - 0.5) * THUMB, y + (model.player.y / 512 - 0.5) * THUMB, self.nodes.index(model.player.node)]
        pushes = [dataclasses.asdict(shape) for shape in model.repulsion_shapes()] if self.tracker.settings["show_repulsion"] else []
        return json.dumps({"rooms": [model.pos[node] for node in self.nodes], "player": player, "pushes": pushes})

    def bounds(self) -> str:
        return json.dumps(self.model.bounds())

    def can_pick_enemies(self) -> bool:
        return self.model.enemy_shuffle

    def rooms_to_add(self) -> str:
        """The supertiles that can go on the map, this dungeon's own first."""
        tiles = sorted(
            SUPERTILES.keys() - self.map.unavailable_tiles(),
            key=lambda tile: (SUPERTILES[tile].dungeon != self.map.name, SUPERTILES[tile].dungeon or "", tile),
        )
        return json.dumps([{"tile": tile, "title": WHOLE.title(Node(*tile))} for tile in tiles])

    # Rooms and links are known to page.js by their numbers in scene, and a supertile is two numbers

    def drag(self, room: int, dx: float, dy: float) -> None:
        self.map.drag(self.nodes[room], dx, dy)

    def toggle_pinned(self, room: int) -> None:
        self.map.toggle_pinned(self.nodes[room])

    def remove_link(self, number: int) -> None:
        link = self.edges[number].link
        if link is not None:
            self.map.remove_link(link)

    def toggle_join(self, number: int) -> str | None:
        link = self.edges[number].link
        return None if link is None else self.map.toggle_join(link)

    def set_boss(self, column: int, row: int, boss: str | None = None) -> None:
        self.map.set_boss((column, row), boss)

    def add_tile(self, column: int, row: int, x: float, y: float) -> None:
        self.map.add_tile((column, row), x, y)
