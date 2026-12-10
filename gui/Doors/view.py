"""Where a map's view is, for both UIs: fitting the map in it, and following the player from room to room."""

from gui.Doors.graph_model import THUMB, GraphModel
from gui.Doors.rooms import Node

Camera = tuple[float, float, float]  # the point of the map at the middle of the view, and the zoom
Bounds = tuple[float, float, float, float]  # left, top, right, bottom

MIN_ZOOM, MAX_ZOOM = 0.1, 8.0
FIT_PADDING = 70  # round the map, at a zoom of 1
FIT_ZOOM = 1.0  # the most Fit to window zooms in
FOLLOW_MARGIN = THUMB / 2 + 20  # a room the player goes into is in view if its middle is this far inside the edge


def fit(bounds: Bounds, width: float, height: float) -> Camera:
    """The camera that has all of a map's bounds in a view of this size."""
    left, top, right, bottom = bounds
    zoom = min(width / (right - left + FIT_PADDING * 2), height / (bottom - top + FIT_PADDING * 2), FIT_ZOOM)
    return (left + right) / 2, (top + bottom) / 2, max(zoom, MIN_ZOOM)


def follow(model: GraphModel, node: Node, camera: Camera, width: float, height: float) -> Camera | None:
    """The camera centred on a node, if it is not all in a view of this size; None if it is."""
    x, y, zoom = camera
    node_x, node_y = model.pos[node]
    if abs(node_x - x) > width / 2 / zoom - FOLLOW_MARGIN or abs(node_y - y) > height / 2 / zoom - FOLLOW_MARGIN:
        return node_x, node_y, zoom
    return None
