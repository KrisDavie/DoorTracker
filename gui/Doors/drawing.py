"""What is drawn on top of a map's rooms, computed from its GraphModel: lines, door icons, counts, and the colours and
pictures of checks, bosses and enemies. Shared by both UIs.
"""

import math
from collections.abc import Container, Mapping, Sequence
from dataclasses import dataclass

from data.doors_sprite_data import POT, REACHABLE
from gui.Doors import style
from gui.Doors.checks import Drop
from gui.Doors.graph_model import CHECK_SIZE, LOBBY_REACH, THUMB, BossSpot, Edge, EnemySpot, GraphModel
from gui.Doors.items import BIG_KEY_PICTURE, SMALL_KEY_PICTURE
from gui.Doors.kill_rooms import NA
from gui.Doors.rooms import DOORS, SUPERTILE, EdgeKind, Node, door_direction, door_vector, has_dead_rooms, supertile

BOSS_SIZE = 12.0  # side of a boss's plate
COUNT_SIZE = 6  # height of a count's picture and number
COLLECTED_OPACITY = 0.35  # opacity of a collected check's picture

Vector = tuple[float, float]


@dataclass(frozen=True)
class Picture:
    """Identifies a picture. The desktop loads it with Assets.pixmap_of, the web page with picture_path."""

    kind: str  # "icon", "item" (an items panel picture), "boss" or "enemy"
    name: str


SKULL_ICON, POT_ICON = Picture("icon", "Skull"), Picture("icon", POT)
KEY_PICTURES = {"enemy": Picture("item", SMALL_KEY_PICTURE), "big key": Picture("item", BIG_KEY_PICTURE)}  # CheckSpot.kind -> picture
COUNT_PICTURES = {"enemy": SKULL_ICON, "pot": POT_ICON}  # Count.kind -> picture


@dataclass(frozen=True)
class Line:
    """A link, interior connection, drop or warp between two doors."""

    edge: Edge
    node_a: Node
    node_b: Node
    offset_a: Vector  # the door's position relative to its node's centre
    offset_b: Vector
    facing_a: Vector | None  # the direction the door faces, or None if it has none
    facing_b: Vector | None
    colour: str
    bowed: bool  # drawn curved to one side. Set for a link between two rooms of one block
    one_way: tuple[str, str] | None  # see one_way()


@dataclass(frozen=True)
class DoorIcon:
    """An icon on a door: an annotation or an entrance."""

    door: str
    node: Node
    door_x: float  # relative to the node's centre, world units
    door_y: float
    x: float  # the icon's position: the door's, or offset outwards from it for an entrance
    y: float
    name_below: bool  # draw the entrance's name below the icon instead of above it
    picture: str  # the icon's name
    lobby: str | None  # the entrance's name, if it is an entrance


@dataclass(frozen=True)
class Count:
    """The number of a room's pots, or of its enemies, that are uncollected checks."""

    kind: str  # "pot" or "enemy"
    x: float  # left and top, relative to the node's centre, world units
    y: float
    drops: list[Drop]  # the drops counted


def one_way(model: GraphModel, edge: Edge) -> tuple[str, str] | None:
    """(from, to) for an edge that can only be traversed one way. None for a two-way edge."""
    a, b = edge.a, edge.b
    if edge.kind in (EdgeKind.WARP, EdgeKind.HOLE, EdgeKind.DROP):
        if edge.both_ways:
            return None
    elif edge.kind is EdgeKind.INTERIOR:
        return None
    elif not model.decoupled() and (door_vector(a) is not None or "Stairs" in a or "Ladder" in a):
        return None
    # An auto-tracked drop can be stored in either order. It goes from its Dn door to its Up door
    backwards = not model.decoupled() and door_direction(a) == "Up" and door_direction(b) == "Dn"
    return (b, a) if backwards else (a, b)


def drawn_nodes(model: GraphModel) -> list[Node]:
    """The map's nodes that have a position. model.pos alone can also contain parts of a split supertile that are no
    longer on the map."""
    return [node for node in model.nodes() if node in model.pos]


def lines(model: GraphModel) -> list[Line]:
    link_colours = dict(zip(model.door_links, style.link_colours(len(model.door_links))))
    found = []
    for edge in model.edges(known=set(drawn_nodes(model))):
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
                # Not a joined link: its two doors touch
                bowed=model.blocks.root.get(node_a) == model.blocks.root.get(node_b) and not joined and edge.kind is not EdgeKind.INTERIOR,
                one_way=one_way(model, edge),
            )
        )
    return found


LINK_REACH = 60.0  # maximum distance from a door to its control point
LOOP_REACH = 30.0  # minimum distance, for a line between two doors of one node
BOW = 0.3  # sideways offset of a bowed line's control points, as a fraction of its length


@dataclass(frozen=True)
class Curve:
    """The path of a Line: straight with no control points, quadratic with one, cubic with two."""

    start: Vector
    controls: tuple[Vector, ...]
    end: Vector
    arrow: tuple[Vector, Vector] | None  # for a one-way line: (the arrow's tip, a point the arrow points away from)


def curve(line: Line, pos: Mapping[Node, Sequence[float]]) -> Curve:
    """The path of a line, given the nodes' positions. Each door that has a facing gets a control point in that direction."""
    ax, ay = pos[line.node_a][0] + line.offset_a[0], pos[line.node_a][1] + line.offset_a[1]
    bx, by = pos[line.node_b][0] + line.offset_b[0], pos[line.node_b][1] + line.offset_b[1]
    length = math.hypot(bx - ax, by - ay)
    reach = min(LINK_REACH, length / 2.2)
    if line.node_a == line.node_b:
        reach = max(reach, LOOP_REACH)
    first = None if line.facing_a is None else (ax + line.facing_a[0] * reach, ay + line.facing_a[1] * reach)
    second = None if line.facing_b is None else (bx + line.facing_b[0] * reach, by + line.facing_b[1] * reach)
    if first is not None and second is not None and line.bowed and length > 1:
        # Move both control points to the same side, whichever end the line starts from
        side_x, side_y = -(by - ay) / length, (bx - ax) / length
        if side_y < 0 or (side_y == 0 and side_x < 0):
            side_x, side_y = -side_x, -side_y
        bow = length * BOW
        first = (first[0] + side_x * bow, first[1] + side_y * bow)
        second = (second[0] + side_x * bow, second[1] + side_y * bow)
    controls = tuple(point for point in (first, second) if point is not None)
    arrow = None
    if line.one_way is not None:
        # At the tip, the curve's tangent points at the nearest control point
        if line.one_way == (line.edge.b, line.edge.a):
            arrow = ((ax, ay), controls[0] if controls else (bx, by))
        else:
            arrow = ((bx, by), controls[-1] if controls else (ax, ay))
    return Curve((ax, ay), controls, (bx, by), arrow)


def door_icons(model: GraphModel) -> list[DoorIcon]:
    lobbies = {lobby.door: lobby.lobby for lobby in model.lobby_doors}
    drawn = set(drawn_nodes(model))
    found = []
    for door, icon in model.special_doors.items():
        # A file can contain doors that this version does not have
        if door not in DOORS or model.rooms.node(door) not in drawn:
            continue
        x, y = model.port_offset(door)
        lobby = lobbies.get(door)
        dx, dy = (0, 0) if lobby is None else model.lobby_direction(door)
        if lobby is not None:
            icon = "Drop" if "Drop" in lobby or "Drop" in door else lobby
        found.append(DoorIcon(door, model.rooms.node(door), x, y, x + dx * LOBBY_REACH, y + dy * LOBBY_REACH, dy >= 0, icon, lobby))
    return found


def counts(model: GraphModel, node: Node, drops_left: Sequence[Drop]) -> list[Count]:
    """The counts to draw on a node, for its enemies and its pots.

    They are stacked in the bottom left corner of the room's lowest piece, pots above enemies. Side by side they
    would extend under a door in the bottom wall.

    drops_left: the uncollected drop checks of the node's supertile.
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


@dataclass(frozen=True)
class DoorLook:
    fill: str
    edge: str
    radius: float
    outline: float  # the edge's width


def door_look(model: GraphModel, door: str, selected: bool) -> DoorLook:
    """How to draw a door's dot. selected: it is the first door of a link in progress."""
    if selected:
        return DoorLook(style.DOOR_SELECTED, style.OUTLINE, style.DOOR_RADIUS + 1, 2)
    look = style.DOOR_STYLES[model.door_state(door)]
    return DoorLook(look.fill, look.edge, style.DOOR_RADIUS * look.scale, look.outline)


@dataclass(frozen=True)
class RoomLook:
    title: str
    hidden: bool  # an unlit dark room: drawn blank, with no title
    colour: str  # the dungeon's colour, for the border
    pale: str  # a lighter colour, for the background around the picture
    trimmed: bool  # use the picture with dead rooms painted over (Trim Rooms)


def room_look(model: GraphModel, node: Node) -> RoomLook:
    hidden = model.is_hidden_dark(node.tile)
    colour = style.dungeon_colour(supertile(node.tile).dungeon)
    trimmed = bool(model.settings.get("trim_rooms")) and has_dead_rooms(node.tile)
    return RoomLook("Dark room" if hidden else model.rooms.title(node), hidden, colour, style.lighten(colour, 0.7), trimmed)


def player_at(model: GraphModel, drawn: Container[Node]) -> Vector | None:
    """The player marker's position on the map. None if there is no player, or the player's node is not drawn or is
    compact."""
    player = model.player
    if player is None or player.node not in drawn or player.node not in model.pos or player.node in model.compact:
        return None
    x, y = model.pos[player.node]
    return x + (player.x / SUPERTILE - 0.5) * THUMB, y + (player.y / SUPERTILE - 0.5) * THUMB


def check_style(model: GraphModel, check: str) -> style.CheckStyle:
    return style.CHECK_COLLECTED if check in model.progress.collected else style.CHECK_STYLES[model.check_state(check)]


def check_picture_height(kind: str) -> float:
    """The height of the picture in a check's square, by CheckSpot.kind. A pot's picture is opaque, so it gets a wider
    margin to leave the square's edge visible."""
    return CHECK_SIZE - 2 * (2.0 if kind == "pot" else 1.5)


def check_picture(kind: str) -> Picture | None:
    """The picture in a check's square, by CheckSpot.kind: a pot for a pot key, a key for a dropped key, otherwise None."""
    return POT_ICON if kind == "pot" else KEY_PICTURES.get(kind)


def boss_picture(boss: BossSpot) -> Picture:
    """The boss's picture, or a skull while no boss is set. The UIs draw a "?" on the skull's corner."""
    return Picture("boss", boss.boss) if boss.boss else SKULL_ICON


def enemy_picture(enemy: EnemySpot) -> Picture | None:
    """A kill room enemy's picture. While its kind is not set, Picture("icon", REACHABLE), which the UIs draw as "?".
    None if its kind has no picture (N/A)."""
    if enemy.picture:
        return Picture("enemy", enemy.picture)
    return Picture("icon", REACHABLE) if enemy.kind is None else None


def boss_plate(model: GraphModel, boss: BossSpot) -> tuple[str, str]:
    """(fill, edge) colours of a boss's plate. Red while the player's items cannot beat the boss."""
    return (style.PLATE, style.OUTLINE) if model.can_beat_boss(boss.tile) else (style.PLATE_BLOCKED, style.BLOCKED)


def enemy_plate(model: GraphModel, enemy: EnemySpot) -> tuple[str, str]:
    """(fill, edge) colours of a kill room enemy's plate."""
    killed = enemy.number not in model.unkilled(enemy.room)
    fill = style.PLATE_NA if enemy.kind == NA else style.PLATE if killed else style.PLATE_BLOCKED
    return fill, style.OUTLINE if killed else style.BLOCKED
