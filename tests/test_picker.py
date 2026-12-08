"""The Add supertile picker."""

from gui.Doors.rooms import DOORLESS_ROOMS, SUPERTILES, Node
from gui.qt.pickers import EgPicker


def test_every_known_supertile_can_be_picked_and_drawn(window, app):
    picker = EgPicker(window, window.assets, "Ice_Palace", unavailable=set())
    assert set(picker.buttons) == set(SUPERTILES)
    assert all(button.isEnabled() for button in picker.buttons.values())

    # A room with no doors, which no vanilla layout includes
    fairy = DOORLESS_ROOMS["Ice Fairy"].tile
    picker.buttons[fairy].click()
    assert picker.choice == fairy

    page = window.pages["Ice_Palace"]
    window.pick_eg_tile = lambda dungeon: fairy
    page.add_tile_from_picker(0.0, 0.0)
    app.processEvents()
    assert Node(*fairy) in page._rooms
    assert page._rooms[Node(*fairy)].title == "Ice Fairy"
