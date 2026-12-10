"""Camera calculations for both UIs: fitting a map in the view, and following the player."""

from gui.Doors.graph_model import THUMB, GraphModel
from gui.Doors.rooms import Node

Camera = tuple[float, float, float]  # (x, y, zoom): the map point at the centre of the view, and the zoom
Bounds = tuple[float, float, float, float]  # left, top, right, bottom

MIN_ZOOM, MAX_ZOOM = 0.1, 8.0
FIT_PADDING = 70  # margin around the map when fitting, in map units
FIT_ZOOM = 1.0  # the highest zoom fit() returns
FOLLOW_MARGIN = THUMB / 2 + 20  # a node is in view if its centre is at least this far inside the view's edge


def fit(bounds: Bounds, width: float, height: float) -> Camera:
    """The camera that fits bounds in a view of this size."""
    left, top, right, bottom = bounds
    zoom = min(width / (right - left + FIT_PADDING * 2), height / (bottom - top + FIT_PADDING * 2), FIT_ZOOM)
    return (left + right) / 2, (top + bottom) / 2, max(zoom, MIN_ZOOM)


def follow(model: GraphModel, node: Node, camera: Camera, width: float, height: float) -> Camera | None:
    """A camera centred on node, or None if the node is already in view."""
    x, y, zoom = camera
    node_x, node_y = model.pos[node]
    if abs(node_x - x) > width / 2 / zoom - FOLLOW_MARGIN or abs(node_y - y) > height / 2 / zoom - FOLLOW_MARGIN:
        return node_x, node_y, zoom
    return None
