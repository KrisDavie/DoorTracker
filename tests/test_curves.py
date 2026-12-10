"""Where the lines between doors are drawn: drawing.curve, which both UIs draw."""

from gui.Doors import drawing
from gui.Doors.graph_model import Edge
from gui.Doors.rooms import EdgeKind, Node

A, B = Node(1, 1, 0), Node(2, 1, 0)
POS = {A: [0.0, 0.0], B: [400.0, 0.0]}


def line(facing_a=None, facing_b=None, bowed=False, one_way=None):
    edge = Edge("a", "b", EdgeKind.LINK)
    return drawing.Line(edge, A, B, (10.0, 0.0), (-10.0, 0.0), facing_a, facing_b, "#fff", bowed, one_way)


def test_a_line_goes_out_from_each_door_that_faces_a_way():
    assert drawing.curve(line(), POS).controls == ()
    assert drawing.curve(line(facing_a=(1.0, 0.0)), POS).controls == ((10.0 + drawing.LINK_REACH, 0.0),)
    both = drawing.curve(line(facing_a=(0.0, 1.0), facing_b=(0.0, 1.0)), POS)
    assert both.start == (10.0, 0.0) and both.end == (390.0, 0.0)
    assert [y for _x, y in both.controls] == [drawing.LINK_REACH, drawing.LINK_REACH]


def test_a_bowed_line_bends_to_the_same_side_whichever_way_round_it_is():
    forwards = drawing.curve(line(facing_a=(1.0, 0.0), facing_b=(-1.0, 0.0), bowed=True), POS)
    backwards = drawing.curve(line(facing_a=(1.0, 0.0), facing_b=(-1.0, 0.0), bowed=True), {A: POS[B], B: POS[A]})
    assert all(y > 0 for _x, y in forwards.controls) and all(y > 0 for _x, y in backwards.controls)


def test_a_one_way_lines_arrow_is_at_the_door_it_goes_to_and_points_along_the_curve():
    curve = drawing.curve(line(facing_b=(0.0, 1.0), one_way=("a", "b")), POS)
    assert curve.arrow == (curve.end, curve.controls[-1])
    curve = drawing.curve(line(one_way=("b", "a")), POS)
    assert curve.arrow == (curve.start, curve.end)
    assert drawing.curve(line(), POS).arrow is None
