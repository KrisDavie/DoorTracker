"""The Python side of the web page: turns the maps into JSON for page.js to draw, and passes on what is clicked."""

import argparse
import asyncio
import json
import time

import grpc_web
import yaml
from js import localStorage
from js import page as js_page  # the functions page.js has for this
from pyodide.ffi import JsException

grpc_web.install()

from data.doors_data import eg_tile_multiuse  # noqa: E402
from gui.Doors.graph_model import CHECK_SIZE, LOBBY_REACH, THUMB, Edge, GraphModel  # noqa: E402
from gui.Doors.rooms import DOORS, DUNGEON_BACKGROUNDS, SUPERTILES, WHOLE, EdgeKind, Node, door_direction, door_vector, supertile  # noqa: E402
from gui.Doors.tracker import Tracker  # noqa: E402
from gui.qt import style  # noqa: E402  no Qt in this one
from sni_tracker import sni_probe  # noqa: E402

SNI_PORT = 8190


class BrowserStorage:
    """The autosaves, in the browser's local storage."""

    def read(self, name: str) -> str | None:
        # JavaScript's null is not None in Python, but it is false
        return localStorage.getItem(name) or None

    def write(self, name: str, text: str) -> None:
        try:
            localStorage.setItem(name, text)
        except JsException as error:
            raise OSError(str(error)) from error


def one_way(model: GraphModel, edge: Edge) -> tuple[str, str] | None:
    """(from, to) for an edge that is only gone through one way. Copied from gui/qt/graph_page.py."""
    a, b = edge.a, edge.b
    if edge.kind in (EdgeKind.WARP, EdgeKind.HOLE, EdgeKind.DROP):
        if edge.both_ways:
            return None
    elif edge.kind is EdgeKind.INTERIOR:
        return None
    elif not model.decoupled() and (door_vector(a) is not None or "Stairs" in a or "Ladder" in a):
        return None
    backwards = not model.decoupled() and door_direction(a) == "Up" and door_direction(b) == "Dn"
    return (b, a) if backwards else (a, b)


class Page:
    """The tracker's UI, and what sni_tracker.py needs from a window."""

    def __init__(self):
        self.tracker = Tracker(self, BrowserStorage())
        self.pages = self.tracker.maps
        self.shown = next(iter(self.pages))
        self.nodes: list[Node] = []  # the shown map's, in the order page.js has them
        self.edges: list[Edge] = []
        self.sni_task: asyncio.Task | None = None
        # For sni_tracker.py
        self.device: str | None = None
        self.devices_wanted = False
        self.lost = False
        self.seed_map_wanted = False

    @property
    def model(self) -> GraphModel:
        return self.pages[self.shown].model

    # ------------------------------------------------------------ the tracker's UI

    async def ask(self, title: str, text: str, *answers: str) -> str:
        return await js_page.ask(title, text, json.dumps(answers))

    def warn(self, title: str, text: str) -> None:
        js_page.warn(title, text)

    def map_changed(self, dungeon: str) -> None:
        if dungeon == self.shown:
            js_page.mapChanged()

    def map_replaced(self, dungeon: str) -> None:
        js_page.mapReplaced(dungeon)

    def player_moved(self, dungeon: str) -> None:
        if dungeon == self.shown:
            js_page.playerMoved()

    def stop_tracking(self) -> None:
        if self.sni_task is not None:
            self.sni_task.cancel()
            self.sni_task = None
        self.connected = False
        js_page.trackingEnded()
        self.set_title("Auto-tracking disabled")

    # ------------------------------------------------------------ for sni_tracker.py

    @property
    def connected(self) -> bool:
        return self.tracker.connected

    @connected.setter
    def connected(self, connected: bool) -> None:
        self.tracker.connected = connected

    def set_title(self, text: str) -> None:
        js_page.setStatus(text.removeprefix("Janker Door Tracker -"))

    def set_devices(self, uris: list[str], current: str | None) -> None: ...

    def race_rom_warning(self) -> None:
        self.warn("Race ROM detected", "Auto-tracking has been disabled.")

    async def seed_seen(self, seed_hash: str) -> bool:
        return await self.tracker.seed_seen(seed_hash)

    def checks_read(self, memory) -> None:
        self.tracker.checks_read(memory)

    def seed_map_read(self, seed) -> None: ...

    def player_sprite_read(self, heads) -> None: ...

    def drop_checks_read(self, tables) -> None: ...

    def highlight_dungeon(self, name: str | None) -> None:
        js_page.highlightDungeon(name or "")

    def select_dungeon(self, name: str) -> None:
        js_page.selectDungeon(name)

    # ------------------------------------------------------------ called by page.js

    def start(self) -> None:
        self.tracker.start_autosave()

    def toggle_tracking(self) -> bool:
        if self.sni_task is not None:
            self.stop_tracking()
            return False
        self.set_title("Connecting to SNI...")
        self.sni_task = asyncio.ensure_future(sni_probe(self, argparse.Namespace(port=SNI_PORT, debug=False)))
        self.sni_task.add_done_callback(self._tracking_ended)
        return True

    def _tracking_ended(self, task: asyncio.Task) -> None:
        if task is not self.sni_task:
            return  # stopped by hand
        self.sni_task = None
        js_page.trackingEnded()
        if not task.cancelled() and (error := task.exception()) is not None:
            self.set_title(f"Auto-tracking stopped: {error!r}")

    def dungeons(self) -> str:
        return json.dumps(list(self.pages))

    def show(self, dungeon: str) -> None:
        self.pages[self.shown].select_door(None)
        self.shown = dungeon

    def scene(self) -> str:
        """Everything drawn on the shown map, but for where the rooms are: see positions."""
        model = self.model
        self.nodes = [node for node in model.nodes() if node in model.pos]
        index = {node: n for n, node in enumerate(self.nodes)}
        rooms = [self._room(node) for node in self.nodes]
        lobbies = {lobby.door: lobby.lobby for lobby in model.lobby_doors}
        icons = []
        for door, icon in model.special_doors.items():
            if door not in DOORS or model.rooms.node(door) not in index:
                continue
            x, y = model.port_offset(door)
            lobby = lobbies.get(door)
            dx, dy = model.lobby_direction(door) if lobby else (0, 0)
            icons.append(
                {
                    "room": index[model.rooms.node(door)],
                    "from": [x, y],
                    "x": x + dx * LOBBY_REACH,
                    "y": y + dy * LOBBY_REACH,
                    "below": dy >= 0,
                    "picture": "Drop" if lobby and ("Drop" in lobby or "Drop" in door) else lobby or icon,
                    "lobby": lobby,
                    "assumed": bool(lobby) and model.assumed(door),
                }
            )
        colours = dict(zip(model.door_links, style.link_colours(len(model.door_links))))
        self.edges, links = [], []
        for edge in model.edges():
            a, b = model.rooms.node(edge.a), model.rooms.node(edge.b)
            if a not in index or b not in index:
                continue
            joined = edge.link in model.blocks.joined
            if edge.kind is EdgeKind.WARP:
                colour = style.WARP_COLOUR
            elif edge.kind in (EdgeKind.DROP, EdgeKind.HOLE):
                colour = style.DROP_COLOUR
            else:
                colour = "white" if joined else colours.get(edge.link, "#222")
            way = one_way(model, edge)
            self.edges.append(edge)
            links.append(
                {
                    "a": index[a],
                    "b": index[b],
                    "from": model.port_offset(edge.a),
                    "to": model.port_offset(edge.b),
                    "facingA": None if model.is_hidden_dark(a.tile) else door_vector(edge.a),
                    "facingB": None if model.is_hidden_dark(b.tile) else door_vector(edge.b),
                    "colour": colour,
                    "interior": edge.kind is EdgeKind.INTERIOR,
                    "dashed": edge.kind in (EdgeKind.WARP, EdgeKind.INTERIOR),
                    "bowed": model.blocks.root.get(a) == model.blocks.root.get(b) and not joined and edge.kind is not EdgeKind.INTERIOR,
                    "arrow": None if way is None else "a" if way == (edge.b, edge.a) else "b",
                    "name": f"{edge.a} - {edge.b}",
                    "tracked": edge.link is not None,
                }
            )
        background = DUNGEON_BACKGROUNDS.get(self.shown, style.BACKGROUND)
        return json.dumps({"rooms": rooms, "icons": icons, "links": links, "background": background, "thumb": THUMB, "checkSize": CHECK_SIZE})

    def _room(self, node: Node) -> dict:
        model = self.model
        checks = []
        for check in model.check_spots(node):
            collected = check.name in model.progress.collected
            look = style.CHECK_COLLECTED if collected else style.CHECK_STYLES[model.check_state(check.name)]
            checks.append({"name": check.name, "x": check.x, "y": check.y, "fill": look.fill, "edge": look.outline})
        doors = []
        for dot in model.door_dots(node):
            look = style.DOOR_STYLES[model.door_state(dot.door)]
            selected = dot.door == self.pages[self.shown].selected_door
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
        return {
            "tile": node.tile,
            "pieces": sorted(model.pieces(node), key=lambda piece: (piece[1], piece[0])),
            "colour": colour,
            "pale": style.lighten(colour, 0.7),
            "hidden": hidden,
            "compact": node in model.compact,
            "title": "Dark room" if hidden else model.rooms.title(node),
            "pinned": node in model.fixed,
            "checks": checks,
            "doors": doors,
        }

    def positions(self) -> str:
        """Where each of scene's rooms is, and the player: [x, y, the number of the room they are in]."""
        model, player = self.model, None
        if model.player is not None and model.player.node in self.nodes and model.player.node not in model.compact:
            x, y = model.pos[model.player.node]
            player = [x + (model.player.x / 512 - 0.5) * THUMB, y + (model.player.y / 512 - 0.5) * THUMB, self.nodes.index(model.player.node)]
        return json.dumps({"rooms": [model.pos[node] for node in self.nodes], "player": player})

    def bounds(self) -> str:
        return json.dumps(self.model.bounds())

    def settle(self, iterations: int) -> float:
        """Run the layout in place. Returns how long it took, in ms."""
        start = time.perf_counter()
        self.model.settle(iterations)
        return (time.perf_counter() - start) * 1000

    def relayout(self) -> float:
        """Lay the shown map out again. Returns how long it took, in ms."""
        start = time.perf_counter()
        self.model.relayout()
        took = (time.perf_counter() - start) * 1000
        self.pages[self.shown].changed()
        return took

    def drag(self, room: int, dx: float, dy: float) -> None:
        self.model.drag(self.nodes[room], dx, dy)

    def drop(self) -> None:
        self.model.drop()
        self.tracker.save_later()

    def toggle_pinned(self, room: int) -> None:
        node = self.nodes[room]
        self.model.set_pinned(node, node not in self.model.fixed)
        self.pages[self.shown].changed()

    def click_door(self, door: str) -> None:
        self.pages[self.shown].click_door(door)

    def cancel_link(self) -> None:
        self.pages[self.shown].select_door(None)
        self.pages[self.shown].changed()

    def click_check(self, check: str) -> None:
        self.tracker.toggle_collected(check)

    def remove_link(self, number: int) -> None:
        link = self.edges[number].link
        if link is not None:
            self.model.remove_link(link)
            self.pages[self.shown].changed()

    def toggle_join(self, number: int) -> None:
        link = self.edges[number].link
        if link is not None:
            error = self.model.toggle_join(link)
            if error:
                self.warn("Not joined", error)
            self.pages[self.shown].changed()

    def rooms_to_add(self) -> str:
        """The supertiles that can go on the shown map, this dungeon's own first."""
        used: dict[tuple[int, int], int] = {}
        for dungeon in self.pages.values():
            for tile in dungeon.tiles:
                used[tile] = used.get(tile, 0) + 1
        free = [tile for tile in SUPERTILES if tile not in self.model.tiles and used.get(tile, 0) < eg_tile_multiuse.get(tile, 1)]
        free.sort(key=lambda tile: (SUPERTILES[tile].dungeon != self.shown, SUPERTILES[tile].dungeon or "", tile))
        return json.dumps([{"tile": tile, "title": WHOLE.title(Node(*tile))} for tile in free])

    def add_room(self, column: int, row: int, x: float, y: float) -> None:
        self.model.add_tile((column, row), has_been_lit=True, at=(x, y))
        self.pages[self.shown].changed()

    async def new_map(self) -> None:
        await self.tracker.new_map()

    async def open_text(self, text: str) -> None:
        await self.tracker.open_text(text)

    def tracker_file(self) -> str:
        return yaml.dump(self.tracker.tracker_data())

    def save_now(self) -> None:
        self.tracker.save_now()
