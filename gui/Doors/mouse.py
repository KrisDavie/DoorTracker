"""What the mouse does to a map. Each UI finds what is under the mouse, as a Hit, and passes it here. What a click has
the user pick (a boss, an icon, a supertile, a menu's entry) is asked for through the Tracker's UI."""

from dataclasses import dataclass

from gui.Doors.graph_model import Edge
from gui.Doors.rooms import Node, Tile, entrance_only
from gui.Doors.tracker import DungeonMap

# The entries of the right click menus
PIN, UNPIN, REMOVE = "Pin in place", "Unpin", "Remove supertile…"
FIT, RELAYOUT, UNPIN_ALL, ADD = "Fit to window", "Re-layout", "Unpin all", "Add supertile here…"


@dataclass(frozen=True)
class Hit:
    """What is under the mouse: what is drawn on top there. One of the first four is set, or none over the background."""

    node: Node | None = None  # a room
    door: str | None = None  # a door dot
    icon: str | None = None  # an icon, by the door it is on
    edge: Edge | None = None  # a line between doors
    check: str | None = None  # a check's square, with the node it is on
    boss: Tile | None = None  # a boss room's boss, with the node it is on
    enemy: tuple[str, int] | None = None  # one of a kill room's enemies: (room, its number), with the node it is on
    count: str | None = None  # a room's count of "pot" or of "enemy", with the node it is on


def door_of(dungeon: DungeonMap, hit: Hit) -> str | None:
    """The door that a click on this is a click on. An annotation covers its door; an entrance's icon does not."""
    if hit.icon is not None and hit.icon not in dungeon.model.lobby_door_names():
        return hit.icon
    return hit.door


def node_to_move(dungeon: DungeonMap, hit: Hit, room_under: Node | None) -> Node | None:
    """The node a left press on this drags, and a Ctrl click pins. None for the background, or for a link in open
    space that leads out of its block: dragging those moves the view. room_under: the room under the mouse."""
    model = dungeon.model
    if hit.node is not None:
        return hit.node
    door = hit.door or hit.icon
    if door is not None:
        return model.rooms.node(door)
    if hit.edge is not None:
        if room_under is not None:
            return room_under  # a link over a room acts on that room
        # A joined link, or one with both ends on one node, does not leave its block
        if hit.edge.link in model.blocks.joined or model.rooms.node(hit.edge.a) == model.rooms.node(hit.edge.b):
            return model.rooms.node(hit.edge.a)
    return None


class Press:
    """A mouse button held down on a map, until it is let go."""

    def __init__(self, dungeon: DungeonMap, hit: Hit, room_under: Node | None):
        self.dungeon = dungeon  # the one it went down on, which stays the one acted on if another is shown meanwhile
        self.hit = hit
        self.node = node_to_move(dungeon, hit, room_under)
        self.moved = False

    def drag(self, dx: float, dy: float) -> bool:
        """The left button was moved this far across the map. Moves what it went down on, and False if that is the
        view, for the UI to move."""
        self.moved = True
        if self.node is None or self.node not in self.dungeon.model.pos:
            return False
        self.dungeon.drag(self.node, dx, dy)
        return True

    async def release(self, clicked: bool) -> None:
        """clicked: the left button was let go, not having been moved."""
        self.dungeon.drop()
        if clicked and not self.moved:
            await left_click(self.dungeon, self.hit)


async def left_click(dungeon: DungeonMap, hit: Hit) -> None:
    door = door_of(dungeon, hit)
    if hit.icon is not None and entrance_only(hit.icon):
        # A drop or the mirror route: the player can use it. A right click takes that back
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
        # In any seed without enemies shuffled, the enemy there is the original game's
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
    """Mostly takes back what a click does. x, y: where on the map, for a supertile added there. Returns FIT or
    RELAYOUT if that was picked from the menu, for the UI to do: it has the view, and it shows that relaying out
    takes a while."""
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
        # Only the player's links can be taken away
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
    """Adds a supertile beyond a door, or where the background was clicked. x, y: where on the map."""
    door = door_of(dungeon, hit)
    if door is not None:
        place = dungeon.place_beyond(door)
        if place is not None:
            dungeon.cancel_link()
            await add_tile(dungeon, *place)
    elif hit == Hit():
        await add_tile(dungeon, x, y)


async def add_tile(dungeon: DungeonMap, x: float, y: float) -> None:
    """Add a supertile the user picks, at this point of the map."""
    tile = await dungeon.tracker.ui.pick_tile(dungeon)
    if tile is not None:
        dungeon.add_tile(tile, x, y)
