"""Options kept between launches."""

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

import DoorsTracker
from gui.Doors.logic import STARTING_ITEMS, SWORDLESS, ZELDA_DELIVERED

TAB = "Turtle_Rock"


@pytest.mark.parametrize(
    "text", ["split_rooms: [not closed", "", "split_rooms: false\nsimulate: sometimes\n", "spacing: .nan\n", "spacing: .inf\n", "window: zz\n"]
)
def test_a_settings_file_that_cannot_be_used_is_reported_and_the_defaults_used(open_window, tmp_path, monkeypatch, text):
    file = tmp_path / "settings.yaml"
    file.write_text(text)
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))

    window = open_window(file, size=None)
    assert window.settings == DoorsTracker.DEFAULT_SETTINGS | {"window": window.settings["window"]}
    # Hex that is no window geometry is not an error: the window takes its usual size
    assert len(warnings) == (0 if text.startswith("window") else 1)
    assert window.height() == DoorsTracker.WINDOW_SIZES["medium"][1]


def test_the_help_menu_shows_the_ai_disclosure_and_the_credits(window, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "about", lambda parent, title, text: shown.append((title, text)))
    (help_menu,) = [action.menu() for action in window.menuBar().actions() if action.text() == "Help"]
    for action in help_menu.actions():
        action.trigger()
    assert shown == [("AI Disclosure", DoorsTracker.AI_DISCLOSURE), ("Credits", DoorsTracker.CREDITS)]


def test_a_slider_value_outside_its_range_is_brought_into_it(open_window, tmp_path):
    file = tmp_path / "settings.yaml"
    file.write_text("spacing: 1.0e+300\ndead_end_pull: -7\n")
    window = open_window(file)
    assert (window.settings["spacing"], window.settings["dead_end_pull"]) == (200.0, 1.0)
    assert {(page.model.spacing, page.model.leaf_pull) for page in window.pages.values()} == {(200.0, 1.0)}


def test_each_panel_is_opened_by_its_tab_at_the_top_right_corner_of_the_map(window, app):
    panels = window.panels

    def shown():
        return [name for name, body in panels.bodies.items() if body.isVisible()]

    def corner():
        return panels.mapTo(window, panels.rect().topRight())

    page = window.current_page()
    at = page.mapTo(window, page.rect().topRight())
    app.processEvents()
    assert shown() == [] and corner() == at
    for name, expected in (("Seed", ["Seed"]), ("View", ["View"]), ("View", [])):
        panels.tabs[name].click()
        assert shown() == expected and corner() == at
    window.resize(window.width() - 100, window.height())
    app.processEvents()
    assert corner() == page.mapTo(window, page.rect().topRight()) != at


def test_swordless_is_held_like_an_item_and_only_a_standard_seed_has_zelda_to_deliver(window):
    controls = window.panels.controls
    mode = controls["mode"]
    # Zelda's cell in the items panel, with what else has been done
    delivered = next(label for slot, label in window.current_page().items_panel.slots if slot.items == (ZELDA_DELIVERED,))

    def in_play():
        (items,) = {page.model.items for page in window.pages.values()}
        return items

    # In a seed that is not standard she counts as delivered, and has no cell
    assert mode.currentText() == "Open" and in_play() == STARTING_ITEMS and delivered.isHidden()
    controls["swordless"].click()
    mode.setCurrentIndex(mode.findText("Standard"))
    assert in_play() == STARTING_ITEMS - {ZELDA_DELIVERED} | {SWORDLESS} and not delivered.isHidden()
    # Both are kept with the map, as anything held is
    QTest.mouseClick(delivered, Qt.MouseButton.LeftButton)
    assert in_play() == STARTING_ITEMS | {SWORDLESS} == frozenset(window.tracker_data()["items"])
    # What is read from a game says, as for anything held
    window.set_held(STARTING_ITEMS - {ZELDA_DELIVERED}, {})
    assert not controls["swordless"].isChecked() and ZELDA_DELIVERED not in in_play()
    mode.setCurrentIndex(mode.findText("Inverted"))
    assert in_play() == STARTING_ITEMS and delivered.isHidden()


def test_the_view_panels_buttons_fit_and_lay_out_the_tab_shown(window, monkeypatch):
    done = []
    page = window.current_page()
    monkeypatch.setattr(page, "fit_view", lambda: done.append("fit"))
    monkeypatch.setattr(page, "relayout", lambda: done.append("relayout"))
    for name in ("fit", "relayout"):
        window.panels.buttons[name].click()
    assert done == ["fit", "relayout"]


def test_a_menu_option_shows_a_setting_changed_elsewhere(window):
    window.set_option("map_reveals", True)
    assert window.option_actions["map_reveals"].isChecked() and window.settings["map_reveals"]
    window.option_actions["map_reveals"].trigger()
    assert not window.settings["map_reveals"]


def test_options_changed_in_one_window_are_set_in_the_next(open_window, tmp_path):
    file = tmp_path / "settings.yaml"
    first = open_window(file)
    first.select_dungeon(TAB)
    first.panels.open("View")
    first.panels.controls["follow_player"].click()
    first.panels.controls["auto_join"].click()
    first.panels.controls["spacing"].setValue(90)
    first.panels.controls["dead_end_pull"].setValue(15)
    first.panels.open("Seed")
    pottery = first.panels.controls["pottery_mode"]
    pottery.setCurrentIndex(pottery.findText("Nonempty"))
    first.set_option("split_rooms", False)
    first.resize(first.width(), 600)
    first.close()

    second = open_window(file, size=None)
    # Only the height: the test screen is narrower than the window can be, and Qt fits a restored window to the screen
    assert second.height() == 600
    assert second.current_dungeon() == TAB
    assert second.settings["split_rooms"] is False
    controls = second.panels.controls
    assert controls["follow_player"].isChecked() and not controls["auto_join"].isChecked() and not controls["split_rooms"].isChecked()
    assert (controls["spacing"].value(), controls["dead_end_pull"].value()) == (90, 15)
    assert second.settings["pottery_mode"] == "nonempty" and controls["pottery_mode"].currentText() == "Nonempty"
    # The panels' settings are the same in every tab
    models = [page.model for page in second.pages.values()]
    assert {(model.auto_join, model.spacing, model.leaf_pull) for model in models} == {(False, 90.0, 1.5)}
