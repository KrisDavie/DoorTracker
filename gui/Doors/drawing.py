"""What is drawn over a map's rooms, worked out from its model: the lines between doors, the icons on doors, the counts
of pots and enemies, and the colours of checks, bosses and enemies. The desktop window and the web page both draw this.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from gui.Doors import style
from gui.Doors.checks import Drop
from gui.Doors.graph_model import CHECK_SIZE, LOBBY_REACH, BossSpot, Edge, EnemySpot, GraphModel
from gui.Doors.items import BIG_KEY_PICTURE, SMALL_KEY_PICTURE
from gui.Doors.kill_rooms import NA
from gui.Doors.rooms import DOORS, EdgeKind, Node, door_direction, door_vector

BOSS_SIZE = 12.0  # side of a boss room's boss
COUNT_SIZE = 6  # height of a room's counts of pots and enemies
KEY_PICTURES = {"enemy": SMALL_KEY_PICTURE, "big key": BIG_KEY_PICTURE}  # a dropped key's kind -> its picture in the items panel
COLLECTED_OPACITY = 0.35  # of the picture in a check's square, once it is collected

Vector = tuple[float, float]


@dataclass(frozen=True)
class Line:
    """A link, interior connection, drop or warp between two doors."""

    edge: Edge
    node_a: Node
    node_b: Node
    offset_a: Vector  # where the door is, from the middle of its node
    offset_b: Vector
    facing_a: Vector | None  # the way the line leaves the door, if the door faces one
    facing_b: Vector | None
    colour: str
    bowed: bool  # curves out sideways, as its two ends are in one block and it would be drawn straight
    one_way: tuple[str, str] | None  # see one_way()


@dataclass(frozen=True)
class DoorIcon:
    """An icon on a door: an annotation or an entrance."""

    door: str
    node: Node
    door_x: float  # relative to the node's centre, world units
    door_y: float
    x: float  # where the icon is: on the door, or out from it for an entrance
    y: float
    name_below: bool  # the entrance's name is under the icon, not over it
    picture: str  # the icon's name
    lobby: str | None  # which entrance it is


@dataclass(frozen=True)
class Count:
    """How many of a room's pots, or of its enemies, are checks still to be had."""

    kind: str  # "pot" or "enemy"
    x: float  # left and top, relative to the node's centre, world units
    y: float
    drops: list[Drop]  # what it counts


def one_way(model: GraphModel, edge: Edge) -> tuple[str, str] | None:
    """(from, to) for an edge that is only gone through one way; None for one gone through both ways."""
    a, b = edge.a, edge.b
    if edge.kind in (EdgeKind.WARP, EdgeKind.HOLE, EdgeKind.DROP):
        if edge.both_ways:
            return None
    elif edge.kind is EdgeKind.INTERIOR:
        return None
    elif not model.decoupled() and (door_vector(a) is not None or "Stairs" in a or "Ladder" in a):
        return None
    # A tracked drop can be stored either way round: it goes from the pit to the landing
    backwards = not model.decoupled() and door_direction(a) == "Up" and door_direction(b) == "Dn"
    return (b, a) if backwards else (a, b)


def lines(model: GraphModel) -> list[Line]:
    link_colours = dict(zip(model.door_links, style.link_colours(len(model.door_links))))
    found = []
    for edge in model.edges():
        node_a, node_b = model.rooms.node(edge.a), model.rooms.node(edge.b)
        joined = edge.link in model.blocks.joined
        if edge.kind is EdgeKind.WARP:
            colour = style.WARP_COLOUR
        elif edge.kind in (EdgeKind.DROP, EdgeKind.HOLE):
            colour = style.DROP_COLOUR
        elif joined:
            colour = style.JOINED_COLOUR
        elif edge.link is not None:
            colour = link_colours[edge.link]
        else:
            colour = style.INTERIOR_COLOUR
        found.append(
            Line(
                edge,
                node_a,
                node_b,
                model.port_offset(edge.a),
                model.port_offset(edge.b),
                None if model.is_hidden_dark(node_a.tile) else door_vector(edge.a),
                None if model.is_hidden_dark(node_b.tile) else door_vector(edge.b),
                colour,
                # Not across a joined doorway, where the two doors meet
                bowed=model.blocks.root.get(node_a) == model.blocks.root.get(node_b) and not joined and edge.kind is not EdgeKind.INTERIOR,
                one_way=one_way(model, edge),
            )
        )
    return found


def door_icons(model: GraphModel) -> list[DoorIcon]:
    lobbies = {lobby.door: lobby.lobby for lobby in model.lobby_doors}
    found = []
    for door, icon in model.special_doors.items():
        # A file can name doors this version does not know
        if door not in DOORS or model.rooms.node(door) not in model.pos:
            continue
        x, y = model.port_offset(door)
        lobby = lobbies.get(door)
        dx, dy = (0, 0) if lobby is None else model.lobby_direction(door)
        if lobby is not None:
            icon = "Drop" if "Drop" in lobby or "Drop" in door else lobby
        found.append(DoorIcon(door, model.rooms.node(door), x, y, x + dx * LOBBY_REACH, y + dy * LOBBY_REACH, dy >= 0, icon, lobby))
    return found


def counts(model: GraphModel, node: Node, drops_left: Sequence[Drop]) -> list[Count]:
    """A node's counts of its enemies and its pots.

    They are in the bottom left corner of the room's lowest piece, as a room is not always a rectangle, with the pots
    over the enemies: side by side they reach under a door in the wall.

    drops_left: those of the node's supertile that are checks still to be had.
    """
    on_node = model.drops_on(node, drops_left)
    if not on_node:
        return []
    left, _top, _right, bottom = max(model.pieces(node), key=lambda piece: (piece[3], -piece[0]))
    found: list[Count] = []
    for kind in ("enemy", "pot"):
        counted = [drop for drop in on_node if drop.kind == kind]
        if counted:
            found.append(Count(kind, left + 3, bottom - 3 - (COUNT_SIZE + 1) * len(found) - COUNT_SIZE, counted))
    return found


def check_style(model: GraphModel, check: str) -> style.CheckStyle:
    return style.CHECK_COLLECTED if check in model.progress.collected else style.CHECK_STYLES[model.check_state(check)]


def check_picture_height(kind: str) -> float:
    """The height of the picture in a check's square, for a check of this CheckSpot.kind: as big as fits inside the
    square's edge. A pot is on its stand, which hides the square behind it, so it is given more edge."""
    return CHECK_SIZE - 2 * (2.0 if kind == "pot" else 1.5)


def boss_plate(model: GraphModel, boss: BossSpot) -> tuple[str, str]:
    """The colours of what a boss is drawn on: (fill, edge). Red while the player's items do not beat it."""
    return (style.PLATE, style.OUTLINE) if model.can_beat_boss(boss.tile) else (style.PLATE_BLOCKED, style.BLOCKED)


def enemy_plate(model: GraphModel, enemy: EnemySpot) -> tuple[str, str]:
    """The colours of what one of a kill room's enemies is drawn on: (fill, edge)."""
    killed = enemy.number not in model.unkilled(enemy.room)
    fill = style.PLATE_NA if enemy.kind == NA else style.PLATE if killed else style.PLATE_BLOCKED
    return fill, style.OUTLINE if killed else style.BLOCKED
