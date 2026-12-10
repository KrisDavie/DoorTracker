"""Camera calculations for both UIs: fitting a map in the view, and following the player."""

from gui.Doors.graph_model import THUMB, GraphModel
from gui.Doors.rooms import Node

# (x, y, zoom). (x, y) is the point at the centre of the view, in world coordinates. zoom is view pixels per world unit
Camera = tuple[float, float, float]
Bounds = tuple[float, float, float, float]  # (left, top, right, bottom), in world coordinates

MIN_ZOOM, MAX_ZOOM = 0.1, 8.0
FIT_PADDING = 70  # margin that fit() leaves around the map, in world units
FIT_ZOOM = 1.0  # the highest zoom fit() returns
# follow() treats a node as in view if its centre is at least this far inside every edge of the view, in world units
FOLLOW_MARGIN = THUMB / 2 + 20


def fit(bounds: Bounds, width: float, height: float) -> Camera:
    """The camera that shows all of bounds, plus FIT_PADDING on each side, in a view of width x height pixels."""
    left, top, right, bottom = bounds
    zoom = min(width / (right - left + FIT_PADDING * 2), height / (bottom - top + FIT_PADDING * 2), FIT_ZOOM)
    return (left + right) / 2, (top + bottom) / 2, max(zoom, MIN_ZOOM)


def follow(model: GraphModel, node: Node, camera: Camera, width: float, height: float) -> Camera | None:
    """A camera centred on node at the same zoom, or None if the node is already in view. width, height: the view's
    size in pixels."""
    x, y, zoom = camera
    node_x, node_y = model.pos[node]
    if abs(node_x - x) > width / 2 / zoom - FOLLOW_MARGIN or abs(node_y - y) > height / 2 / zoom - FOLLOW_MARGIN:
        return node_x, node_y, zoom
    return None
