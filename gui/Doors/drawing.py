"""Computes what the UIs draw for a map from its GraphModel: the lines between doors, the door icons, the pot and enemy
counts, and the colours and pictures of rooms, doors, checks, bosses and enemies. The desktop and the web page both
draw from these functions.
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

BOSS_SIZE = 12.0  # side length of the square plate a boss is drawn on, in world units
COUNT_SIZE = 6  # height of a Count's picture and of its number, in world units
COLLECTED_OPACITY = 0.35  # opacity of a collected check's picture

Vector = tuple[float, float]


@dataclass(frozen=True)
class Picture:
    """Identifies a picture. The desktop loads it with Assets.pixmap_of (gui/qt/graph_page.py). The web page gets its
    file's path from picture_path (web/page.py)."""

    kind: str  # "icon", "item" (an items panel picture), "boss" or "enemy"
    name: str  # the name of the icon, items panel picture, boss or enemy picture


SKULL_ICON, POT_ICON = Picture("icon", "Skull"), Picture("icon", POT)
KEY_PICTURES = {"enemy": Picture("item", SMALL_KEY_PICTURE), "big key": Picture("item", BIG_KEY_PICTURE)}  # CheckSpot.kind -> picture
COUNT_PICTURES = {"enemy": SKULL_ICON, "pot": POT_ICON}  # Count.kind -> picture


@dataclass(frozen=True)
class Line:
    """A line drawn for an edge, from edge.a to edge.b: a link, an interior connection, a drop or a warp."""

    edge: Edge
    node_a: Node  # the node that edge.a is in
    node_b: Node
    offset_a: Vector  # edge.a's position relative to node_a's centre, in world units
    offset_b: Vector
    # Unit vector of the direction edge.a faces. None if it has no direction (see door_vector), or if its room is a
    # hidden dark room
    facing_a: Vector | None
    facing_b: Vector | None
    colour: str
    # True: curve() bends the line to one side. Set if both nodes are in the same block (model.blocks) and the edge is
    # neither a joined link nor an interior connection
    bowed: bool
    one_way: tuple[str, str] | None  # the result of one_way(model, edge)


@dataclass(frozen=True)
class DoorIcon:
    """An icon on a door, from model.special_doors: an annotation the user put on the door, or the marker of a dungeon
    entrance."""

    door: str
    node: Node
    door_x: float  # (door_x, door_y): the door's position relative to the node's centre, in world units
    door_y: float
    # (x, y): the icon's centre, relative to the node's centre. An annotation is at the door. An entrance is LOBBY_REACH
    # away from the door, in the direction model.lobby_direction(door)
    x: float
    y: float
    name_below: bool  # True: draw the entrance's name below the icon. False: above it
    picture: str  # icon name, as pictures.icon takes it
    lobby: str | None  # the entrance's name. None for an annotation


@dataclass(frozen=True)
class Count:
    """A number drawn on a room: how many of its pots, or of its enemies, are uncollected checks. The number is
    len(drops)."""

    kind: str  # "pot" or "enemy"
    x: float  # (x, y): the count's top left corner relative to the node's centre, in world units
    y: float
    drops: list[Drop]


def one_way(model: GraphModel, edge: Edge) -> tuple[str, str] | None:
    """(from door, to door) for an edge that can only be traversed in one direction. None for a two-way edge."""
    a, b = edge.a, edge.b
    if edge.kind in (EdgeKind.WARP, EdgeKind.HOLE, EdgeKind.DROP):
        if edge.both_ways:
            return None
    elif edge.kind is EdgeKind.INTERIOR:
        return None
    elif not model.decoupled() and (door_vector(a) is not None or "Stairs" in a or "Ladder" in a):
        return None
    # The auto-tracker can store a drop's two doors in either order. The player travels from the Dn door to the Up
    # door, so swap them if a is the Up door
    backwards = not model.decoupled() and door_direction(a) == "Up" and door_direction(b) == "Dn"
    return (b, a) if backwards else (a, b)


def drawn_nodes(model: GraphModel) -> list[Node]:
    """The map's nodes that have a position. Use this instead of the keys of model.pos, which can also include parts of
    a split supertile that are no longer on the map."""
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
                # A joined link is not bowed: its two rooms are adjacent, so its doors are at most JOIN_GAP apart
                bowed=model.blocks.root.get(node_a) == model.blocks.root.get(node_b) and not joined and edge.kind is not EdgeKind.INTERIOR,
                one_way=one_way(model, edge),
            )
        )
    return found


LINK_REACH = 60.0  # maximum distance from a door to its control point, in world units
LOOP_REACH = 30.0  # minimum distance from a door to its control point, for a line between two doors of the same node
BOW = 0.3  # how far a bowed line's control points are moved sideways, as a fraction of the distance between its doors


@dataclass(frozen=True)
class Curve:
    """The path of a Line in world coordinates: a straight line with no control points, a quadratic Bézier curve with
    one, a cubic Bézier curve with two."""

    start: Vector
    controls: tuple[Vector, ...]
    end: Vector
    # (tip, tail) for a one-way line: the arrowhead is at tip and points away from tail. None for a two-way line
    arrow: tuple[Vector, Vector] | None


def curve(line: Line, pos: Mapping[Node, Sequence[float]]) -> Curve:
    """The path of a line. pos: node -> (x, y) of its centre. Each door that has a facing gets a control point, placed
    in the direction the door faces."""
    ax, ay = pos[line.node_a][0] + line.offset_a[0], pos[line.node_a][1] + line.offset_a[1]
    bx, by = pos[line.node_b][0] + line.offset_b[0], pos[line.node_b][1] + line.offset_b[1]
    length = math.hypot(bx - ax, by - ay)
    reach = min(LINK_REACH, length / 2.2)
    if line.node_a == line.node_b:
        reach = max(reach, LOOP_REACH)
    first = None if line.facing_a is None else (ax + line.facing_a[0] * reach, ay + line.facing_a[1] * reach)
    second = None if line.facing_b is None else (bx + line.facing_b[0] * reach, by + line.facing_b[1] * reach)
    if first is not None and second is not None and line.bowed and length > 1:
        # Move both control points along the perpendicular of the line from a to b. The perpendicular's sign is
        # normalised, so that the curve bends to the same side whichever door is a
        side_x, side_y = -(by - ay) / length, (bx - ax) / length
        if side_y < 0 or (side_y == 0 and side_x < 0):
            side_x, side_y = -side_x, -side_y
        bow = length * BOW
        first = (first[0] + side_x * bow, first[1] + side_y * bow)
        second = (second[0] + side_x * bow, second[1] + side_y * bow)
    controls = tuple(point for point in (first, second) if point is not None)
    arrow = None
    if line.one_way is not None:
        # A Bézier curve's tangent at an end point passes through the control point next to it, so that control
        # point is the arrow's tail. A straight line's tail is its other end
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
        # Skip a door that is not in DOORS: a tracker file from another version can contain one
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
    """The counts to draw on a node: one for its enemies and one for its pots, each only if the node has any.

    The counts are stacked vertically in the bottom left corner of the node's lowest piece, pots above enemies. They
    are not placed in a horizontal row because a row would overlap a door dot on the bottom wall.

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
    fill: str  # colour of the dot
    edge: str  # colour of the dot's outline
    radius: float
    outline: float  # width of the dot's outline


def door_look(model: GraphModel, door: str, selected: bool) -> DoorLook:
    """How to draw a door's dot. selected: the door is the first door of a link in progress."""
    if selected:
        return DoorLook(style.DOOR_SELECTED, style.OUTLINE, style.DOOR_RADIUS + 1, 2)
    look = style.DOOR_STYLES[model.door_state(door)]
    return DoorLook(look.fill, look.edge, style.DOOR_RADIUS * look.scale, look.outline)


@dataclass(frozen=True)
class RoomLook:
    title: str
    hidden: bool  # True for a dark room that has not been lit. It is drawn without its picture, and its title is "Dark room"
    colour: str  # the dungeon's colour, used for the room's border
    pale: str  # colour lightened, used for the background around the picture
    trimmed: bool  # True: draw the picture that has the supertile's dead rooms painted over (the Trim Rooms setting)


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
    """The height of the picture drawn in a check's square, in world units. kind: CheckSpot.kind. The picture is
    smaller than the square, so that the square's fill colour shows around it. A pot's picture is opaque, so it gets
    a wider margin."""
    return CHECK_SIZE - 2 * (2.0 if kind == "pot" else 1.5)


def check_picture(kind: str) -> Picture | None:
    """The picture in a check's square, by CheckSpot.kind: a pot for "pot", a small key for "enemy", a big key for
    "big key". None for any other kind."""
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
    """(fill, edge) colours of a kill room enemy's plate. Red while the enemy is in model.unkilled(enemy.room). An
    enemy set to N/A has the PLATE_NA fill."""
    killed = enemy.number not in model.unkilled(enemy.room)
    fill = style.PLATE_NA if enemy.kind == NA else style.PLATE if killed else style.PLATE_BLOCKED
    return fill, style.OUTLINE if killed else style.BLOCKED
