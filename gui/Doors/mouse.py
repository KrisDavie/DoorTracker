"""Mouse handling for a map, shared by both UIs. A UI does the hit test, builds a Hit, and calls these functions.
Pickers and menus are opened through Tracker.ui."""

from dataclasses import dataclass

from gui.Doors.graph_model import Edge
from gui.Doors.rooms import Node, Tile, entrance_only
from gui.Doors.tracker import DungeonMap

# Context menu entries
PIN, UNPIN, REMOVE = "Pin in place", "Unpin", "Remove supertile…"
FIT, RELAYOUT, UNPIN_ALL, ADD = "Fit to window", "Re-layout", "Unpin all", "Add supertile here…"


@dataclass(frozen=True)
class Hit:
    """The topmost thing under the mouse. One of node, door, icon and edge is set, or none of them over the background.
    check, boss, enemy and count are set along with node."""

    node: Node | None = None
    door: str | None = None  # a door dot
    icon: str | None = None  # the door that the icon is on
    edge: Edge | None = None
    check: str | None = None
    boss: Tile | None = None  # a boss room's tile
    enemy: tuple[str, int] | None = None  # a kill room enemy: (room, number)
    count: str | None = None  # Count.kind


def door_of(dungeon: DungeonMap, hit: Hit) -> str | None:
    """The door that a click on this hit acts on. An annotation icon counts as its door. An entrance icon does not."""
    if hit.icon is not None and hit.icon not in dungeon.model.lobby_door_names():
        return hit.icon
    return hit.door


def node_to_move(dungeon: DungeonMap, hit: Hit, room_under: Node | None) -> Node | None:
    """The node that a left drag moves and a Ctrl click pins. None if the drag should pan the view instead: on the
    background, or on a link between two blocks that is not over a room. room_under: the room under the mouse."""
    model = dungeon.model
    if hit.node is not None:
        return hit.node
    door = hit.door or hit.icon
    if door is not None:
        return model.rooms.node(door)
    if hit.edge is not None:
        if room_under is not None:
            return room_under  # a link over a room acts on that room
        # A joined link, or a link between two doors of one node, is inside one block
        if hit.edge.link in model.blocks.joined or model.rooms.node(hit.edge.a) == model.rooms.node(hit.edge.b):
            return model.rooms.node(hit.edge.a)
    return None


class Press:
    """A mouse button press on a map, from button down to button up."""

    def __init__(self, dungeon: DungeonMap, hit: Hit, room_under: Node | None):
        self.dungeon = dungeon  # the map the press started on. The release acts on it even if another map is shown by then
        self.hit = hit
        self.node = node_to_move(dungeon, hit, room_under)
        self.moved = False

    def drag(self, dx: float, dy: float) -> bool:
        """The mouse moved by (dx, dy) in map units with the left button down. Moves the pressed node. Returns False
        if there is none: the UI then pans the view."""
        self.moved = True
        if self.node is None or self.node not in self.dungeon.model.pos:
            return False
        self.dungeon.drag(self.node, dx, dy)
        return True

    async def release(self, clicked: bool) -> None:
        """clicked: the release ends a left click."""
        self.dungeon.drop()
        if clicked and not self.moved:
            await left_click(self.dungeon, self.hit)


async def left_click(dungeon: DungeonMap, hit: Hit) -> None:
    door = door_of(dungeon, hit)
    if hit.icon is not None and entrance_only(hit.icon):
        # A drop or mirror entrance: mark it as used. A right click unmarks it
        dungeon.set_entrance_used(hit.icon, True)
    elif door is not None:
        dungeon.click_door(door)
    elif hit.check is not None:
        dungeon.tracker.set_collected(hit.check, True)
    elif hit.boss is not None:
        boss = await dungeon.tracker.ui.pick_boss()
        if boss:
            dungeon.set_boss(hit.boss, boss)
    elif hit.enemy is not None:
        # Without enemy shuffle the enemies are vanilla, so there is nothing to pick
        if dungeon.model.enemy_shuffle:
            kind = await dungeon.tracker.ui.pick_enemy()
            if kind:
                dungeon.set_enemy(*hit.enemy, kind)
    elif hit == Hit():
        dungeon.cancel_link()


def ctrl_click(dungeon: DungeonMap, hit: Hit, room_under: Node | None) -> None:
    node = node_to_move(dungeon, hit, room_under)
    if node is not None:
        dungeon.toggle_pinned(node)


def middle_click(dungeon: DungeonMap, hit: Hit) -> None:
    if hit.node is not None:
        dungeon.toggle_expanded(hit.node)


async def right_click(dungeon: DungeonMap, hit: Hit, x: float, y: float) -> str | None:
    """Mostly undoes what a left click does. x, y: the map position, used by ADD.

    Returns FIT or RELAYOUT if the user picked it from the menu. The UI performs those, because it owns the view and
    shows a wait cursor during a relayout."""
    model, ui = dungeon.model, dungeon.tracker.ui
    if hit.check is not None:
        dungeon.tracker.set_collected(hit.check, False)
    elif hit.boss is not None:
        dungeon.set_boss(hit.boss, None)
    elif hit.enemy is not None:
        if model.enemy_shuffle:
            dungeon.set_enemy(*hit.enemy, None)
    elif hit.icon is not None and entrance_only(hit.icon):
        dungeon.set_entrance_used(hit.icon, False)
    elif hit.icon is not None:
        dungeon.remove_annotation(hit.icon)
    elif hit.door is not None:
        icon = await ui.pick_icon(dungeon)
        if icon:
            dungeon.annotate(hit.door, icon)
    elif hit.edge is not None:
        # Only links can be removed, not a supertile's fixed connections
        if hit.edge.link is not None:
            dungeon.remove_link(hit.edge.link)
    elif hit.node is not None:
        node = hit.node
        entries = [UNPIN if node in model.fixed else PIN, *([REMOVE] if dungeon.can_remove(node.tile) else [])]
        picked = await ui.menu(*entries)
        if picked in (PIN, UNPIN):
            dungeon.toggle_pinned(node)
        elif picked == REMOVE:
            await dungeon.ask_to_remove(node.tile)
    else:
        picked = await ui.menu(FIT, RELAYOUT, UNPIN_ALL, ADD)
        if picked == UNPIN_ALL:
            dungeon.unpin_all()
        elif picked == ADD:
            await add_tile(dungeon, x, y)
        elif picked in (FIT, RELAYOUT):
            return picked
    return None


async def double_click(dungeon: DungeonMap, hit: Hit, x: float, y: float) -> None:
    """Adds a supertile beyond a door, or at (x, y) if the background was clicked."""
    door = door_of(dungeon, hit)
    if door is not None:
        place = dungeon.place_beyond(door)
        if place is not None:
            dungeon.cancel_link()
            await add_tile(dungeon, *place)
    elif hit == Hit():
        await add_tile(dungeon, x, y)


async def add_tile(dungeon: DungeonMap, x: float, y: float) -> None:
    """Open the supertile picker and add the chosen tile at (x, y)."""
    tile = await dungeon.tracker.ui.pick_tile(dungeon)
    if tile is not None:
        dungeon.add_tile(tile, x, y)
