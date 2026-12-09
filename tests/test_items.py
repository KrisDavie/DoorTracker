"""The items panel, and the reading of small keys."""

from types import SimpleNamespace
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from gui.Doors import seed_settings
from gui.Doors.checks import checks
from gui.Doors.choices import ICON_ROWS
from gui.Doors.graph_model import CheckState
from gui.Doors.items import BIG_KEY_PICTURE, DONE, ITEMS, PICTURE_NAMES, PLACES, SHORT_NAMES, SLOTS, clicked, picture_file
from gui.Doors.logic import (
    BIG_KEYS,
    BOTTLES,
    COMPASSES,
    ITEMS_AT,
    ITEMS_LENGTH,
    MAGIC_BARS,
    MAPS,
    READABLE,
    STARTING_ITEMS,
    enough_magic,
    hearts_held,
    holds,
    items_held,
    small_keys,
)
from gui.qt.items_panel import CELL, picture, slot_picture

# After the tracker's own modules, which make the randomizer importable
from ALttPDoorRandomizer.BaseClasses import CollectionState  # noqa: E402


def test_every_item_read_has_a_place_and_a_picture():
    assert [slot for slot, _place in PLACES if slot not in DONE] == SLOTS
    placed = [item for slot in SLOTS for item in slot.items]
    # A dungeon's big key is in its column of keys; its map and compass are read and not shown
    assert sorted(placed) == sorted(READABLE - {*BIG_KEYS.values(), *MAPS.values(), *COMPASSES.values()})
    assert list(SHORT_NAMES) == list(BIG_KEYS)
    placed += [item for slot in DONE for item in slot.items]
    pictures = [PICTURE_NAMES.get(item, item) for item in placed] + [BIG_KEY_PICTURE]
    pictures += [name for slot in (*SLOTS, *DONE) for name in (slot.start, slot.empty) if name]
    for name in pictures:
        assert picture_file(name).exists(), name


def test_every_item_can_be_put_on_a_door():
    offered = [name for row in ICON_ROWS for name in row]
    assert set(ITEMS) <= set(offered)
    assert len(offered) == len(set(offered))


def test_small_keys_for_the_dungeon_the_player_is_in_are_counted_apart():
    save = bytearray(ITEMS_LENGTH)
    for address, value in {0x37C: 1, 0x37F: 2, 0x382: 5}.items():
        save[address - ITEMS_AT] = value

    save[0x36F - ITEMS_AT] = 0xFF  # outside
    keys = small_keys(bytes(save), 0xFF)
    assert (keys["Hyrule_Castle"], keys["Desert_Palace"], keys["Palace_of_Darkness"], keys["Ganons_Tower"]) == (1, 2, 5, 0)

    # In Palace of Darkness, dungeon 0x0C, with one of its keys used; then in the castle, which shares the sewers' keys
    save[0x36F - ITEMS_AT] = 4
    assert small_keys(bytes(save), 0x0C)["Palace_of_Darkness"] == 4
    assert small_keys(bytes(save), 0x0C)["Desert_Palace"] == 2
    assert small_keys(bytes(save), 0x02)["Hyrule_Castle"] == 4


def test_bottles_are_counted_and_the_magic_upgrade_read():
    save = bytearray(ITEMS_LENGTH)
    # Something in the first and the third bottle, and half magic
    for address, value in {0x35C: 2, 0x35E: 3, 0x37B: 1}.items():
        save[address - ITEMS_AT] = value
    held = items_held(bytes(save))
    assert held & set(BOTTLES) == {"Bottle", "2 Bottles"}
    assert held & set(MAGIC_BARS) == {"Magic Upgrade (1/2)"}


def test_enough_magic_is_what_the_randomizer_says_in_every_item_functionality():
    class State:
        """As much of the randomizer's state as its can_extend_magic asks of one, with a potion shop got to."""

        def __init__(self, items, functionality):
            self.items = items
            self.world = SimpleNamespace(difficulty_adjustments={1: functionality})

        def has(self, item, player):
            return item in self.items

        def can_buy_unlimited(self, item, player):
            return True

        def bottle_count(self, player):
            return len(self.items & set(BOTTLES))

    the_randomizers: Any = CollectionState.can_extend_magic  # run on the stand-in for its state
    for functionality in ("normal", "hard", "expert"):
        facts = seed_settings.facts(seed_settings.DEFAULTS | {"item_functionality": functionality})
        for upgrades in ((), ("Magic Upgrade (1/2)",), ("Magic Upgrade (1/2)", "Magic Upgrade (1/4)")):
            for bottles in range(len(BOTTLES) + 1):
                items = frozenset({*upgrades, *BOTTLES[:bottles]})
                for needed in range(1, 170):
                    for full_refill in (False, True):
                        said = the_randomizers(State(items, functionality), 1, needed, full_refill)
                        assert holds(enough_magic(needed, full_refill), items | facts) == said, (functionality, items, needed, full_refill)
    assert enough_magic(8) is True
    # The biggest bar and four bottles hold 160
    assert enough_magic(161) is False


def test_the_bottles_cell_counts_them(app):
    bottles = next(slot for slot in SLOTS if slot.counted)
    held = clicked(bottles, clicked(bottles, frozenset(), 1), 1)
    assert held == {"Bottle", "2 Bottles"}
    # Each count has its own number on the bottle, from one up
    one, two = slot_picture(bottles, frozenset({"Bottle"})).toImage(), slot_picture(bottles, held).toImage()
    assert one != two and one != picture_in_cell("Bottle")
    assert clicked(bottles, held, -1) == {"Bottle"}


def test_a_cell_with_one_of_the_trackers_own_pictures_has_the_screens_pixels(app):
    # On a screen with two device pixels to each pixel of a cell
    attic = next(slot for slot in DONE if slot.empty)
    for held in (frozenset(), frozenset(attic.items)):
        cell = slot_picture(attic, held, 2.0)
        assert (cell.width(), cell.devicePixelRatio()) == (2 * CELL, 2.0)
    # One of the randomizer's pictures has a cell's pixels in its file, and so does its cell
    assert slot_picture(SLOTS[0], frozenset(), 2.0).width() == CELL


def test_the_panel_lights_what_is_held(window):
    page = window.pages["Eastern_Palace"]
    panel = page.items_panel
    shown = {slot.items[0]: label for slot, label in panel.slots}
    # In the bottom right corner of the map, with nothing lit before anything is read
    assert not panel.isHidden()
    assert panel.geometry().bottomRight() == page.view.rect().bottomRight()
    assert shown["Hammer"].pixmap().toImage() != picture_in_cell("Hammer")

    held = frozenset({"Hammer", "Fighter Sword", "Master Sword", "Big Key (Desert Palace)"})
    window.tracker.set_held(held, {"Desert_Palace": 2})
    assert shown["Fighter Sword"].toolTip() == "Master Sword"  # the better one
    assert shown["Hammer"].pixmap().toImage() == picture_in_cell("Hammer")
    assert shown["Hookshot"].pixmap().toImage() != picture_in_cell("Hookshot")  # greyed out
    assert panel.counts["Desert_Palace"].text() == "2" and panel.counts["Eastern_Palace"].text() == "0"
    assert panel.big_keys["Desert_Palace"].pixmap().toImage() == panel.big_key.toImage()
    assert panel.big_keys["Eastern_Palace"].pixmap().toImage() == panel.no_big_key.toImage()


def test_clicks_go_through_what_a_slot_can_hold_and_right_clicks_go_back():
    sword = next(slot for slot in SLOTS if "Master Sword" in slot.items)
    boomerang = next(slot for slot in SLOTS if "Red Boomerang" in slot.items)
    held = frozenset({"Hammer"})
    held = clicked(sword, clicked(sword, held, 1), 1)
    assert held == {"Hammer", "Fighter Sword", "Master Sword"}
    assert clicked(sword, held, -1) == {"Hammer", "Fighter Sword"}
    assert clicked(sword, frozenset(), -1) == set(sword.items)  # back from none is the best
    # The two boomerangs: none, blue, red, both
    seen = [frozenset()]
    for _ in range(4):
        seen.append(clicked(boomerang, seen[-1], 1))
    assert seen == [set(), {"Blue Boomerang"}, {"Red Boomerang"}, {"Blue Boomerang", "Red Boomerang"}, set()]


def test_clicking_in_the_panel_sets_what_is_held_in_every_tab(window, app):
    page, other = window.pages["Eastern_Palace"], window.pages["Thieves_Town"]
    panel = page.items_panel
    shown = {slot.items[0]: label for slot, label in panel.slots}
    left, right = Qt.MouseButton.LeftButton, Qt.MouseButton.RightButton

    # A chest in the other tab that takes the hammer and that dungeon's big key
    chest = "Thieves' Town - Big Chest"
    other.model.add_tile(checks[chest]["tile"], has_been_lit=True)
    assert other.model.check_state(chest) is CheckState.UNROUTED_BLOCKED

    QTest.mouseClick(shown["Hammer"], left)
    QTest.mouseClick(panel.counts["Desert_Palace"], left)
    QTest.mouseClick(panel.counts["Desert_Palace"], left)
    QTest.mouseClick(panel.counts["Swamp_Palace"], right)  # not below none
    QTest.mouseClick(panel.big_keys["Thieves_Town"], left)
    assert window.tracker.progress.items == STARTING_ITEMS | {"Hammer", "Big Key (Thieves Town)"}
    assert other.model.check_state(chest) is CheckState.UNROUTED
    assert other.items_panel.counts["Desert_Palace"].text() == "2"
    assert other.items_panel.counts["Swamp_Palace"].text() == "0"

    QTest.mouseClick(shown["Hammer"], right)
    assert window.tracker.progress.items == STARTING_ITEMS | {"Big Key (Thieves Town)"}
    assert other.model.check_state(chest) is CheckState.UNROUTED_BLOCKED

    # Not an item, and it has a cell all the same
    QTest.mouseClick(shown["Open Floodgate"], left)
    assert window.tracker.progress.items == STARTING_ITEMS | {"Big Key (Thieves Town)", "Open Floodgate"}
    QTest.mouseClick(shown["Open Floodgate"], right)
    assert window.tracker.progress.items == STARTING_ITEMS | {"Big Key (Thieves Town)"}

    # Hearts go up from the three the game starts with, and not back below them
    QTest.mouseClick(panel.hearts, left)
    assert hearts_held(window.tracker.progress.items) == 4 and other.items_panel.hearts.toolTip() == "4 hearts"
    QTest.mouseClick(panel.hearts, right)
    QTest.mouseClick(panel.hearts, right)
    assert hearts_held(window.tracker.progress.items) == 3


def picture_in_cell(name):
    """An item's picture as its slot shows it when held: centred in the cell."""
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QPainter, QPixmap

    cell = QPixmap(CELL, CELL)
    cell.fill(Qt.GlobalColor.transparent)
    painter = QPainter(cell)
    whole = picture(name)
    painter.drawPixmap((CELL - whole.width()) // 2, 0, whole)
    painter.end()
    return cell.toImage()


def test_the_tab_closes_the_panel_in_every_tab_and_it_stays_in_its_corner(window):
    window.tracker.set_held(frozenset({"Hammer"}), {})
    page, other = window.pages["Eastern_Palace"], window.pages["Desert_Palace"]
    assert not page.items_panel.body.isHidden()

    page.items_panel.tab.click()
    assert page.items_panel.body.isHidden() and other.items_panel.body.isHidden()
    assert window.tracker.settings["show_items"] is False
    # Only the tab is left, still in the corner
    assert not page.items_panel.isHidden()
    assert page.items_panel.geometry().bottomRight() == page.view.rect().bottomRight()

    page.items_panel.tab.click()
    assert not page.items_panel.body.isHidden()
    assert page.items_panel.geometry().bottomRight() == page.view.rect().bottomRight()
