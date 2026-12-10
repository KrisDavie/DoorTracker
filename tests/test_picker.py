"""Adding and removing supertiles by hand."""

import asyncio

from gui.Doors import mouse
from gui.Doors.rooms import DOORLESS_ROOMS, SUPERTILES, Node, door_vector
from gui.Doors.tracker import NO, YES
from gui.qt.pickers import EgPicker
from support import new_tracker, next_link, open_doors


def test_a_supertile_is_only_removed_once_that_is_confirmed():
    tracker = new_tracker(answers=[NO, YES])
    dungeon = tracker.maps["Turtle_Rock"]
    (first_room, *_) = dungeon.tiles
    dungeon.model.add_link(*next_link(dungeon.model))
    added = list(dungeon.tiles)[-1]
    assert dungeon.can_remove(added) and not dungeon.can_remove(first_room)
    asyncio.run(dungeon.ask_to_remove(added))
    assert added in dungeon.tiles
    asyncio.run(dungeon.ask_to_remove(added))
    assert added not in dungeon.tiles and not dungeon.model.door_links


def test_a_supertile_added_at_a_door_goes_out_from_it_if_the_door_is_not_linked(tracker):
    dungeon = tracker.maps["Turtle_Rock"]
    (tile, *_) = dungeon.tiles
    door, (dx, dy) = next((door, vector) for door in open_doors(dungeon.model, tile) if (vector := door_vector(door)))
    (x, y), place = dungeon.model.port(door), dungeon.place_beyond(door)
    assert place is not None and (place[0] - x) * dx + (place[1] - y) * dy > 0
    linked, other = next_link(dungeon.model)
    dungeon.model.add_link(linked, other)
    assert dungeon.place_beyond(linked) is None


def test_every_known_supertile_can_be_picked_and_drawn(window, app, monkeypatch):
    picker = EgPicker(window, window.assets, "Ice_Palace", unavailable=set())
    assert set(picker.buttons) == set(SUPERTILES)
    assert all(button.isEnabled() for button in picker.buttons.values())

    # A room with no doors, which no vanilla layout includes
    fairy = DOORLESS_ROOMS["Ice Fairy"].tile
    picker.buttons[fairy].click()
    assert picker.choice == fairy

    async def pick_tile(dungeon):
        return fairy

    page = window.pages["Ice_Palace"]
    monkeypatch.setattr(window, "pick_tile", pick_tile)
    window.run(mouse.add_tile(page.dungeon, 0.0, 0.0))
    app.processEvents()
    assert Node(*fairy) in page._rooms
    assert page._rooms[Node(*fairy)].title == "Ice Fairy"
