"""The Python side of the web page: the tracker's UI and storage, and the maps as JSON for page.js to draw.

page.js calls the Tracker and its DungeonMaps itself. What is here is for what it cannot pass or be given as it is.
"""

import argparse
import asyncio
import base64
import dataclasses
import json
from collections.abc import Coroutine, Iterable

import js
from js import page as js_page  # the functions page.js has for this
from pyodide.ffi import JsException

# page.js has imported preload.py, which the tracker cannot be imported without
from data.doors_sprite_data import REACHABLE
from gui.Doors import drawing, hover, items, mouse, style, view
from gui.Doors.bosses import BOSSES
from gui.Doors.choices import ICON_ROWS, tile_pages, ways_in
from gui.Doors.graph_model import CHECK_SIZE, ENEMY_SIZE, THUMB, CheckSpot, Edge, GraphModel
from gui.Doors.kill_rooms import NA, PICKS
from gui.Doors.mouse import Hit
from gui.Doors.logic import BIG_KEYS, hearts_held
from gui.Doors.options import AI_DISCLOSURE, CREDITS, PANELS, TRACKING_BUTTONS
from gui.Doors.rooms import DUNGEON_BACKGROUNDS, WHOLE, EdgeKind, Node, Tile, entrance_only
from gui.Doors.tracker import BLOCK_OPTIONS, DungeonMap, Tracker
from pictures import boss_path, enemy_path, icon_path, item_path, room_path

SNI_PORT = 8190  # SNI's gRPC-web port
LEFT_BUTTON, MIDDLE_BUTTON, RIGHT_BUTTON = 0, 1, 2  # as a browser numbers them
COUNT_PICTURES = {"enemy": icon_path("Skull"), "pot": icon_path("Pot")}


class BrowserStorage:
    """The autosaves and the settings, in the browser's local storage, or only in memory where the browser blocks it."""

    def __init__(self):
        try:
            self._storage = js.localStorage
            self._storage.getItem("")
            self.blocked = False
        except JsException:
            self._storage = None
            self.blocked = True
        self._kept: dict[str, str] = {}  # when blocked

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
        # JavaScript's null is not None in Python, but it is false
        return self._storage.getItem(name) or None

    def location(self, name: str) -> str:
        return f"{name}, in the browser's storage"


def icon_choice(name: str, row: int, column: int, taken: bool = False) -> dict:
    """An icon to put on a door, as menus.js's pickPicture takes it."""
    # Reachable is a question mark, which there is no picture of
    look = {"text": "?"} if name == REACHABLE else {"picture": icon_path(name)}
    return {"value": name, "title": name.replace("_", " "), "row": row, "column": column, "taken": taken, **look}


def tile_choices(places: Iterable[tuple[Tile, tuple[int, int]]]) -> list[dict]:
    return [
        {"value": tile, "title": WHOLE.title(Node(*tile)), "row": row, "column": column, "picture": room_path(tile)}
        for tile, (row, column) in places
    ]


class Page:
    """Shows a Tracker: this is its UI."""

    def __init__(self):
        self.nodes: list[Node] = []  # the shown map's, in the order page.js has them
        self.lines: list[drawing.Line] = []  # the shown map's, in the order page.js has them
        self.edges: list[Edge] = []
        self._save: asyncio.TimerHandle | None = None
        self._press: mouse.Press | None = None
        storage = BrowserStorage()
        if storage.blocked:
            self.warn("Storage blocked", "This browser does not let the page keep anything, so maps and settings are lost when it is closed.")
        # A browser can ask the user before it lets a site reach SNI, so not on a first visit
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

    # These are given JavaScript's null when nothing is picked, which is not None, so "or None"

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
        self.rooms_moved(dungeon)  # the player is in positions too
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
                "slowOptions": list(BLOCK_OPTIONS),
                "trackingButtons": TRACKING_BUTTONS,
                "zoom": [view.MIN_ZOOM, view.MAX_ZOOM],
                "items": {"places": [place for _slot, place in items.PLACES], "heartsPlace": items.HEARTS_PLACE, "dungeons": items.SHORT_NAMES},
                # What the boss and enemy pickers have, as menus.js's pickPicture takes it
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
        """The page has its panels and its first map."""
        self.autosave_changed()
        self.devices_changed()
        self.tracking_changed()
        self.tracker.start_autosave()
        if self.tracker.settings["tracking"]:
            self.tracker.start_tracking()

    # ------------------------------------------------------------ the items panel

    def held(self) -> str:
        """What the items panel shows. slots: in the order of contents' places."""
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
        """Everything drawn on the map, but for where the rooms are: see positions."""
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
                # None for a question mark
                "picture": None if icon.picture == REACHABLE else icon_path(icon.picture),
                "lobby": icon.lobby,
                "assumed": bool(icon.lobby) and model.assumed(icon.door),
                "text": hover.icon_text(model, icon.door),
            }
            for icon in drawing.door_icons(model)
        ]
        self.lines = drawing.lines(model)
        self.edges = [line.edge for line in self.lines]
        # Where each is drawn is in positions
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
                "linking": linking,  # the first door of a link being made
                "playerHead": None if head is None else base64.b64encode(head).decode(),
                "background": DUNGEON_BACKGROUNDS.get(self.map.name, style.BACKGROUND),
                "fadedLink": style.EDGE_FADED,
                "linkingColour": style.DOOR_SELECTED,
                "thumb": THUMB,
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
                {"count": len(count.drops), "picture": COUNT_PICTURES[count.kind], "x": count.x, "y": count.y, "text": hover.count_text(count)}
                for count in self.map.counts(node)
            ],
        }

    def _check(self, check: CheckSpot) -> dict:
        look = drawing.check_style(self.model, check.name)
        picture = icon_path("Pot") if check.kind == "pot" else item_path(drawing.KEY_PICTURES[check.kind]) if check.kind in drawing.KEY_PICTURES else None
        return {
            "name": check.name,
            "x": check.x,
            "y": check.y,
            "fill": look.fill,
            "edge": look.outline,
            "picture": picture,
            "pictureHeight": drawing.check_picture_height(check.kind),
            "pictureOpacity": drawing.COLLECTED_OPACITY if check.name in self.tracker.progress.collected else 1,
            "text": hover.check_text(self.model, check.name),
        }

    def _plates(self, node: Node) -> list[dict]:
        """The room's boss and its kill room's enemies. picture: None for one not known, "" for none."""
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
                    "picture": boss_path(boss.boss) if boss.boss else None,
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
                    "picture": enemy_path(enemy.picture) if enemy.picture else None if enemy.kind is None else "",
                }
            )
        return plates

    def positions(self) -> str:
        """Where each of scene's rooms is, the player as [x, y, the number of the room they are in], and what pushes
        the blocks apart if that is shown."""
        model, player = self.model, None
        marker = drawing.player_at(model, self.nodes)
        if marker is not None:
            assert model.player is not None
            player = [*marker, self.nodes.index(model.player.node)]
        pushes = [dataclasses.asdict(shape) for shape in model.repulsion_shapes()] if self.tracker.settings["show_repulsion"] else []
        links = [dataclasses.asdict(drawing.curve(line, model.pos)) for line in self.lines]
        return json.dumps({"rooms": [model.pos[node] for node in self.nodes], "player": player, "pushes": pushes, "links": links})

    def fit(self, width: float, height: float) -> str:
        """The camera that has all of the shown map in a view of this size."""
        return json.dumps(view.fit(self.model.bounds(), width, height))

    def _ways_in(self, dungeon: DungeonMap) -> str:
        """The icons under the others that can be put on a door: the dungeon's entrances among them."""
        taken = dungeon.entrances_taken()
        return json.dumps([icon_choice(name, 0, column, name in taken) for name, column in ways_in(dungeon.model.tab_world).items()])

    # ------------------------------------------------------------ the mouse, on the shown map
    # What each click does is decided in gui/Doors/mouse.py. page.js passes what hitAt found under the mouse, as JSON:
    # at most one of icon, door, link, boss, enemy and check, and the number of the room it is on, if any. Rooms and
    # links are by their numbers in scene, which are only good until the map next changes

    def _hit(self, found_json: str) -> tuple[Hit, Node | None]:
        """What was found, and the room under it."""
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
        """A button went down on what was found. What it does is done when it is let go, on the map it went down on."""
        hit, room_under = self._hit(found)
        self._press = mouse.Press(self.map, hit, room_under)

    def drag(self, dx: float, dy: float) -> bool:
        """The left button was moved this far across the map. False if it is the view that should move."""
        return self._press is not None and self._press.drag(dx, dy)

    async def release(self, clicked: int | None, x: float, y: float) -> str | None:
        """clicked: the button, if this ends a click of it; None if the press was dragged, or ended by another
        button. x, y: where on the map. Returns mouse.FIT or mouse.RELAYOUT, for page.js to do."""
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
