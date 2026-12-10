"""The hover text for what is under the mouse on a map. Both UIs show it above the map."""

from collections import Counter

from gui.Doors.drawing import Count, one_way
from gui.Doors.graph_model import BossSpot, Edge, EnemySpot, GraphModel
from gui.Doors.rooms import EdgeKind, Node


def door_text(model: GraphModel, door: str) -> str:
    target = model.link_map().get(door)
    text = door + (f"  →  {target}" if target else "")
    if door in model.special_doors:
        text += f"   [{model.special_doors[door]}]"
    return text


def edge_text(model: GraphModel, edge: Edge) -> str:
    way = one_way(model, edge)
    text = f"{way[0]}  →  {way[1]}" if way else f"{edge.a}  ↔  {edge.b}"
    if edge.link is None and model.rooms.node(edge.a) != model.rooms.node(edge.b):
        if edge.kind in (EdgeKind.WARP, EdgeKind.HOLE):
            # For a warp or hole, edge.b is not a door name, so show the destination room's title instead
            text = f"{edge.a}  →  {model.rooms.title(model.rooms.node(edge.b))}"
        if edge.kind is EdgeKind.WARP:
            text += "   (warp)"
    return text


def node_text(model: GraphModel, node: Node) -> str:
    if model.is_hidden_dark(node.tile):
        return "Dark room"
    return f"{', '.join(model.rooms.regions(node)[:4]) or model.rooms.title(node)}   (EG {node.x},{node.y})"


def check_text(model: GraphModel, check: str) -> str:
    return check + ("   (collected)" if check in model.progress.collected else "")


def boss_text(boss: BossSpot) -> str:
    return f"Boss: {boss.boss or '?'}"


def enemy_text(enemy: EnemySpot) -> str:
    return f"{enemy.room}: {enemy.kind or '?'}"


def count_text(count: Count) -> str:
    """The names of the count's drops, comma separated. A name that occurs more than once is listed once, prefixed with
    the number of times it occurs."""
    named = Counter(drop.what for drop in count.drops)
    return ", ".join(name if number == 1 else f"{number} {name}" for name, number in named.items())


def icon_text(model: GraphModel, door: str) -> str:
    """The hover text of a door icon: the door's name and the icon's name. door: the door the icon is on."""
    return f"{door}: {model.special_doors.get(door, '')}"


def linking_text(door: str) -> str:
    """The text the UIs put before the hover text while a link is in progress. door: the link's first door."""
    return f"Linking {door} — click another door (Esc to cancel)"
