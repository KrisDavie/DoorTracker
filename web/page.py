"""The Python side of the web page: implements the tracker's UI and Storage, and serialises the maps to JSON for page.js.

page.js calls the Tracker and its DungeonMaps directly where it can. The methods here are for calls whose arguments or
results need converting.
"""

import argparse
import asyncio
import base64
import dataclasses
import json
from collections.abc import Coroutine, Iterable

import js
from js import page as js_page  # the functions page.js exposes to Python
from pyodide.ffi import JsException

# page.js imports preload.py before this module. preload.py installs grpc_web, which gui.Doors.tracker needs
from data.doors_sprite_data import REACHABLE
from gui.Doors import drawing, hover, items, mouse, style, view
from gui.Doors.bosses import BOSSES
from gui.Doors.choices import ICON_ROWS, tile_pages, ways_in
from gui.Doors.graph_model import CHECK_SIZE, ENEMY_SIZE, THUMB, CheckSpot, Edge, GraphModel
from gui.Doors.kill_rooms import NA, PICKS
from gui.Doors.mouse import Hit
from gui.Doors.logic import BIG_KEYS, hearts_held
from gui.Doors.options import AI_DISCLOSURE, CREDITS, PANELS, TRACKING_BUTTONS
from gui.Doors.rooms import DUNGEON_BACKGROUNDS, SUPERTILE, WHOLE, EdgeKind, Node, Tile, entrance_only
from gui.Doors.tracker import BLOCK_OPTIONS, DungeonMap, Tracker
from pictures import boss_path, enemy_path, icon_path, item_path, room_path

SNI_PORT = 8190  # SNI's gRPC-web port
LEFT_BUTTON, MIDDLE_BUTTON, RIGHT_BUTTON = 0, 1, 2  # MouseEvent.button values
PICTURE_PATHS = {"icon": icon_path, "item": item_path, "boss": boss_path, "enemy": enemy_path}  # Picture.kind -> the function that returns a picture's path


def picture_path(picture: drawing.Picture | None) -> str | None:
    """The path page.js loads a picture from. "" for no picture. None for REACHABLE, which has no picture file:
    page.js draws "?" instead."""
    if picture is None:
        return ""
    return None if picture.name == REACHABLE else PICTURE_PATHS[picture.kind](picture.name)


class BrowserStorage:
    """Storage in the browser's localStorage, or in memory if the browser blocks localStorage."""

    def __init__(self):
        try:
            self._storage = js.localStorage
            self._storage.getItem("")
            self.blocked = False
        except JsException:
            self._storage = None
            self.blocked = True
        self._kept: dict[str, str] = {}  # name -> text. Used instead of localStorage when it is blocked

    def exists(self, name: str) -> bool:
        return bool(self._get(name))

    def read(self, name: str) -> str:
        text = self._get(name)
        if not text:
            raise FileNotFoundError(name)
        return text

    def write(self, name: str, text: str) -> None:
        if self._storage is None:
            self._kept[name] = text
            return
        try:
            self._storage.setItem(name, text)
        except JsException as error:
            raise OSError(str(error)) from error

    def names(self) -> list[str]:
        if self._storage is None:
            return list(self._kept)
        return [self._storage.key(number) for number in range(self._storage.length)]

    def remove(self, name: str) -> None:
        if self._storage is None:
            self._kept.pop(name, None)
        else:
            self._storage.removeItem(name)

    def _get(self, name: str) -> str | None:
        if self._storage is None:
            return self._kept.get(name)
        # getItem returns JavaScript null for a missing key, which is falsy in Python but is not None
        return self._storage.getItem(name) or None

    def location(self, name: str) -> str:
        return f"{name}, in the browser's storage"


def icon_choice(name: str, row: int, column: int, taken: bool = False) -> dict:
    """A door icon choice, in the format menus.js's pickPicture takes."""
    # REACHABLE has no picture file, so its choice is the text "?"
    look = {"text": "?"} if name == REACHABLE else {"picture": icon_path(name)}
    return {"value": name, "title": name.replace("_", " "), "row": row, "column": column, "taken": taken, **look}


def tile_choices(places: Iterable[tuple[Tile, tuple[int, int]]]) -> list[dict]:
    return [
        {"value": tile, "title": WHOLE.title(Node(*tile)), "row": row, "column": column, "picture": room_path(tile)}
        for tile, (row, column) in places
    ]


class Page:
    """The web page. Implements gui/Doors/tracker.py's UI."""

    def __init__(self):
        self.nodes: list[Node] = []  # the shown map's nodes, in the order of scene()'s rooms
        self.lines: list[drawing.Line] = []  # the shown map's lines, in the order of scene()'s links
        self.edges: list[Edge] = []
        self._save: asyncio.TimerHandle | None = None
        self._press: mouse.Press | None = None
        storage = BrowserStorage()
        if storage.blocked:
            self.warn("Storage blocked", "This browser does not let the page keep anything, so maps and settings are lost when it is closed.")
        # Tracking is off by default: connecting to SNI can make the browser show a permission prompt
        self.tracker = Tracker(self, storage, argparse.Namespace(port=SNI_PORT, debug=False), track_by_default=False)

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

    # The JavaScript pickers return null for no pick, which is falsy in Python but is not None. Hence "or None"

    async def pick_icon(self, dungeon: DungeonMap) -> str | None:
        return await js_page.pickIcon(self._ways_in(dungeon)) or None

    async def pick_boss(self) -> str | None:
        return await js_page.pickBoss() or None

    async def pick_enemy(self) -> str | None:
        return await js_page.pickEnemy() or None

    async def pick_tile(self, dungeon: DungeonMap) -> Tile | None:
        picked = await js_page.pickTile(dungeon.name, json.dumps(list(dungeon.unavailable_tiles())))
        if not picked:
            return None
        column, row = json.loads(picked)
        return column, row

    async def menu(self, *entries: str) -> str | None:
        return await js_page.showMenu(json.dumps(entries)) or None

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
        self.rooms_moved(dungeon)  # page.js then calls positions() again, which includes the player's position
        canvas = js.document.getElementById("map")
        camera = self.tracker.maps[dungeon].follow_player(canvas.clientWidth, canvas.clientHeight)
        if camera is not None:
            js_page.cameraMoved(dungeon, *camera)

    def held_changed(self) -> None:
        js_page.heldChanged()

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
        """The static data that page.js builds its tabs, panels, pickers and Help menu from, as JSON."""
        panels = {
            name: [[[heading, [{"kind": type(row).__name__, **dataclasses.asdict(row)} for row in rows]] for heading, rows in column] for column in columns]
            for name, columns in PANELS.items()
        }
        return json.dumps(
            {
                "dungeons": list(self.tracker.maps),
                "panels": panels,
                "settings": self.tracker.settings,
                "slowOptions": list(BLOCK_OPTIONS),
                "trackingButtons": TRACKING_BUTTONS,
                "zoom": [view.MIN_ZOOM, view.MAX_ZOOM],
                "items": {"places": [place for _slot, place in items.PLACES], "heartsPlace": items.HEARTS_PLACE, "dungeons": items.SHORT_NAMES},
                # Boss and enemy choices, in the format menus.js's pickPicture takes
                "bosses": [{"value": name, "title": name, "picture": boss_path(name)} for name in BOSSES],
                "enemies": [
                    *({"value": kind, "title": kind, "picture": enemy_path(kind)} for kind in PICKS),
                    {"value": NA, "title": NA, "text": NA},
                ],
                "icons": [icon_choice(name, row, column) for row, names in enumerate(ICON_ROWS) for column, name in enumerate(names)],
                "tilePages": [
                    {"dungeon": page.dungeon, "title": page.title, "groups": [tile_choices(page.layout.items()), tile_choices(page.others.items())]}
                    for page in tile_pages()
                ],
                "about": {"AI Disclosure": AI_DISCLOSURE, "Credits": CREDITS},
            }
        )

    def start(self) -> None:
        """Called by page.js after it has built the page and shown the first map."""
        self.autosave_changed()
        self.devices_changed()
        self.tracking_changed()
        self.tracker.start_autosave()
        if self.tracker.settings["tracking"]:
            self.tracker.start_tracking()

    # ------------------------------------------------------------ the items panel

    def held(self) -> str:
        """The items panel's state, as JSON. slots is in the order of contents()'s places."""
        progress, mode = self.tracker.progress, self.tracker.settings["mode"]
        slots = []
        for slot, _place in items.PLACES:
            contents = items.slot_contents(slot, progress.items)
            slots.append(
                {
                    "pictures": [item_path(name) for name in contents.pictures],
                    "lit": contents.lit,
                    "count": contents.count,
                    "tip": contents.tip,
                    "hidden": not items.is_shown(slot, mode),
                }
            )
        return json.dumps(
            {
                "slots": slots,
                "hearts": hearts_held(progress.items),
                "smallKeys": {dungeon: progress.small_keys.get(dungeon, 0) for dungeon in items.SHORT_NAMES},
                "bigKeys": {dungeon: BIG_KEYS[dungeon] in progress.items for dungeon in items.SHORT_NAMES},
            }
        )

    def click_slot(self, number: int, step: int) -> None:
        self.tracker.click_slot(items.PLACES[number][0], step)

    # ------------------------------------------------------------ the shown map

    def scene(self) -> str:
        """As JSON: everything page.js needs to draw the shown map, except the positions, which positions() returns.
        Also sets self.nodes, self.lines and self.edges, which positions() and _hit() index into."""
        model, first_door, head = self.model, self.map.selected_door, self.tracker.player_head
        self.nodes = drawing.drawn_nodes(model)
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
                # None: page.js draws "?"
                "picture": None if icon.picture == REACHABLE else icon_path(icon.picture),
                "lobby": icon.lobby,
                "assumed": bool(icon.lobby) and model.assumed(icon.door),
                "text": hover.icon_text(model, icon.door),
            }
            for icon in drawing.door_icons(model)
        ]
        self.lines = drawing.lines(model)
        self.edges = [line.edge for line in self.lines]
        # The links' paths are in positions()
        links = [
            {
                "a": numbers[line.node_a],
                "b": numbers[line.node_b],
                "colour": line.colour,
                "interior": line.edge.kind is EdgeKind.INTERIOR,
                "dashed": line.edge.kind in (EdgeKind.WARP, EdgeKind.INTERIOR),
                "text": hover.edge_text(model, line.edge),
            }
            for line in self.lines
        ]
        linking = None
        if first_door is not None and model.rooms.node(first_door) in numbers:
            linking = {"room": numbers[model.rooms.node(first_door)], "from": model.port_offset(first_door), "text": hover.linking_text(first_door)}
        return json.dumps(
            {
                "rooms": [self._room(node) for node in self.nodes],
                "icons": icons,
                "links": links,
                "linking": linking,  # where the first door of a link in progress is. None if no link is in progress
                "playerHead": None if head is None else base64.b64encode(head).decode(),
                "background": DUNGEON_BACKGROUNDS.get(self.map.name, style.BACKGROUND),
                "fadedLink": style.EDGE_FADED,
                "linkingColour": style.DOOR_SELECTED,
                "thumb": THUMB,
                "supertile": SUPERTILE,
                "doorRadius": style.DOOR_RADIUS,
                "checkSize": CHECK_SIZE,
                "countSize": drawing.COUNT_SIZE,
            }
        )

    def _room(self, node: Node) -> dict:
        model, settings = self.model, self.tracker.settings
        doors = [
            {
                "name": dot.door,
                "x": dot.x,
                "y": dot.y,
                **dataclasses.asdict(drawing.door_look(model, dot.door, dot.door == self.map.selected_door)),
                "text": hover.door_text(model, dot.door),
            }
            for dot in model.door_dots(node)
        ]
        look = drawing.room_look(model, node)
        return {
            "picture": room_path(node.tile, look.trimmed),
            "pieces": sorted(model.pieces(node), key=lambda piece: (piece[1], piece[0])),
            "colour": look.colour,
            "pale": look.pale,
            "hidden": look.hidden,
            "compact": node in model.compact,
            "title": look.title,
            "text": hover.node_text(model, node),
            "pinned": node in model.fixed,
            "keptExpanded": node in model.kept_expanded,
            "checks": [self._check(check) for check in model.check_spots(node)] if settings["show_checks"] else [],
            "doors": doors,
            "plates": self._plates(node),
            "counts": [
                {
                    "count": len(count.drops),
                    "picture": picture_path(drawing.COUNT_PICTURES[count.kind]),
                    "x": count.x,
                    "y": count.y,
                    "text": hover.count_text(count),
                }
                for count in self.map.counts(node)
            ],
        }

    def _check(self, check: CheckSpot) -> dict:
        look = drawing.check_style(self.model, check.name)
        return {
            "name": check.name,
            "x": check.x,
            "y": check.y,
            "fill": look.fill,
            "edge": look.outline,
            "picture": picture_path(drawing.check_picture(check.kind)),
            "pictureHeight": drawing.check_picture_height(check.kind),
            "pictureOpacity": drawing.COLLECTED_OPACITY if check.name in self.tracker.progress.collected else 1,
            "text": hover.check_text(self.model, check.name),
        }

    def _plates(self, node: Node) -> list[dict]:
        """The plates on a node: its bosses and its kill room enemies."""
        model, plates = self.model, []
        for boss in model.boss_spots(node):
            fill, edge = drawing.boss_plate(model, boss)
            plates.append(
                {
                    "boss": boss.tile,
                    "text": hover.boss_text(boss),
                    "x": boss.x,
                    "y": boss.y,
                    "size": drawing.BOSS_SIZE,
                    "fill": fill,
                    "edge": edge,
                    "picture": picture_path(drawing.boss_picture(boss)),
                    "unpicked": not boss.boss,
                }
            )
        for enemy in model.enemy_spots(node):
            fill, edge = drawing.enemy_plate(model, enemy)
            plates.append(
                {
                    "enemy": [enemy.room, enemy.number],
                    "text": hover.enemy_text(enemy),
                    "x": enemy.x,
                    "y": enemy.y,
                    "size": ENEMY_SIZE,
                    "fill": fill,
                    "edge": edge,
                    "picture": picture_path(drawing.enemy_picture(enemy)),
                }
            )
        return plates

    def positions(self) -> str:
        """As JSON: the position of each of scene()'s rooms, the link paths, the player as [x, y, room number], and the
        repulsion shapes if show_repulsion is on."""
        model, player = self.model, None
        marker = drawing.player_at(model, self.nodes)
        if marker is not None:
            assert model.player is not None
            player = [*marker, self.nodes.index(model.player.node)]
        pushes = [dataclasses.asdict(shape) for shape in model.repulsion_shapes()] if self.tracker.settings["show_repulsion"] else []
        links = [dataclasses.asdict(drawing.curve(line, model.pos)) for line in self.lines]
        return json.dumps({"rooms": [model.pos[node] for node in self.nodes], "player": player, "pushes": pushes, "links": links})

    def fit(self, width: float, height: float) -> str:
        """As JSON: the camera that fits the shown map in a view of width x height pixels."""
        return json.dumps(view.fit(self.model.bounds(), width, height))

    def _ways_in(self, dungeon: DungeonMap) -> str:
        """As JSON: the icon picker's last row for a dungeon, which is the choices from choices.ways_in. An entrance
        that is already on the map is marked taken."""
        taken = dungeon.entrances_taken()
        return json.dumps([icon_choice(name, 0, column, name in taken) for name, column in ways_in(dungeon.model.tab_world).items()])

    # ------------------------------------------------------------ the mouse, on the shown map
    # gui/Doors/mouse.py decides what each click does. page.js passes the result of its hitAt as JSON: at most one of
    # icon, door, link, boss, enemy and check, plus room if the mouse is over a room. room and link are indexes into
    # scene()'s rooms and links, so they are only valid until the next scene() call

    def _hit(self, found_json: str) -> tuple[Hit, Node | None]:
        """Convert a hit from page.js, given as JSON, to a Hit and the node of the room under the mouse, or None."""
        found = json.loads(found_json)
        node = self.nodes[found["room"]] if "room" in found else None
        if "icon" in found:
            return Hit(icon=found["icon"]), node
        if "door" in found:
            return Hit(door=found["door"]), node
        if "link" in found:
            return Hit(edge=self.edges[found["link"]]), node
        if "boss" in found:
            return Hit(node=node, boss=(found["boss"][0], found["boss"][1])), node
        if "enemy" in found:
            return Hit(node=node, enemy=(found["enemy"][0], found["enemy"][1])), node
        if "check" in found:
            return Hit(node=node, check=found["check"]), node
        return Hit(node=node), node

    def press(self, found: str) -> None:
        """Called by page.js on pointerdown. found: page.js's hit, as JSON. release() acts on the map that was shown
        when the button went down."""
        hit, room_under = self._hit(found)
        self._press = mouse.Press(self.map, hit, room_under)

    def drag(self, dx: float, dy: float) -> bool:
        """Called by page.js when the mouse moves by (dx, dy) world units with the left button down. Returns False if
        page.js should pan the view."""
        return self._press is not None and self._press.drag(dx, dy)

    async def release(self, clicked: int | None, x: float, y: float) -> str | None:
        """Called by page.js on pointerup.

        clicked: the MouseEvent.button of the click. None if the press was a drag, or if a different button ended it.
        x, y: the mouse position in world coordinates.

        Returns mouse.FIT or mouse.RELAYOUT if the user picked that menu entry, for page.js to perform."""
        press, self._press = self._press, None
        if press is None:
            return None
        await press.release(clicked == LEFT_BUTTON)
        if clicked == MIDDLE_BUTTON:
            mouse.middle_click(press.dungeon, press.hit)
        elif clicked == RIGHT_BUTTON:
            return await mouse.right_click(press.dungeon, press.hit, x, y)
        return None

    def ctrl_click(self, found: str) -> None:
        mouse.ctrl_click(self.map, *self._hit(found))

    async def double_click(self, found: str, x: float, y: float) -> None:
        await mouse.double_click(self.map, self._hit(found)[0], x, y)
