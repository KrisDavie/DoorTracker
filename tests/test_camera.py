"""Where a map's view goes: Fit to window, and Follow player. Both UIs use gui/Doors/view.py for these."""

from gui.Doors import view
from gui.Doors.graph_model import Player
from support import new_tracker


def test_fit_centres_the_map_and_zooms_in_no_further_than_full_size():
    assert view.fit((0, 0, 100, 200), 1000, 1000) == (50, 100, view.FIT_ZOOM)
    x, y, zoom = view.fit((0, 0, 2000, 1000), 500, 500)
    assert (x, y) == (1000, 500)
    assert 2000 * zoom < 500


def test_the_view_follows_the_player_into_a_room_that_is_not_in_it():
    tracker = new_tracker()
    tracker.set_option("follow_player", True)
    dungeon = tracker.maps["Hyrule_Castle"]
    node = next(iter(dungeon.model.pos))
    x, y = dungeon.model.pos[node]
    dungeon.move_camera(x + 2000, y, 1.0)

    dungeon.model.player = Player(node, 256, 256)
    assert dungeon.follow_player(800, 600) == (x, y, 1.0)
    assert dungeon.camera == (x, y, 1.0)
    # Not again while the player stays in that room, wherever the view is moved to
    dungeon.move_camera(x + 2000, y, 1.0)
    assert dungeon.follow_player(800, 600) is None


def test_the_view_stays_where_it_is_with_follow_player_off():
    tracker = new_tracker()
    tracker.set_option("follow_player", False)
    dungeon = tracker.maps["Hyrule_Castle"]
    node = next(iter(dungeon.model.pos))
    x, y = dungeon.model.pos[node]
    dungeon.move_camera(x + 2000, y, 1.0)
    dungeon.model.player = Player(node, 256, 256)
    assert dungeon.follow_player(800, 600) is None
    assert dungeon.camera == (x + 2000, y, 1.0)
