"""Options kept between launches."""

import asyncio

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

import DoorsTracker
import sni_tracker
from gui.Doors import seed_settings
from gui.Doors.graph_model import DoorState
from gui.Doors.logic import ZELDA_DELIVERED
from gui.Doors.rooms import DOORS
from gui.qt.settings_panel import LIGHT, LIGHT_GAP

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
    # They are over the map, not under it
    assert panels.isAncestorOf(window.childAt(at + QPoint(-5, 5)))
    for name, expected in (("Seed", ["Seed"]), ("View", ["View"]), ("View", [])):
        panels.tabs[name].click()
        app.processEvents()
        assert shown() == expected and corner() == at
    # The layout moves them with the map as it is resized: there is nothing to wait for
    central = window.centralWidget()
    central.resize(central.width() - 100, central.height())
    assert corner() == page.mapTo(window, page.rect().topRight()) != at


def test_only_a_standard_seed_has_zelda_to_deliver(window):
    # The throne room's tapestry is closed in a standard seed until Zelda is delivered
    window.select_dungeon("Hyrule_Castle")
    page = window.current_page()
    model, behind = page.model, "Hyrule Castle Throne Room N"
    model.add_tile(DOORS[behind].tile, has_been_lit=True)
    model.add_lobby_door("Hyrule Castle Throne Room South Stairs", "Hyrule_Castle")
    model.update()
    mode = window.panels.controls["mode"]
    # Her cell in the items panel, with what else has been done
    delivered = next(label for slot, label in page.items_panel.slots if slot.items == (ZELDA_DELIVERED,))

    assert mode.currentText() == "Open" and model.door_state(behind) is DoorState.OPEN and delivered.isHidden()
    mode.setCurrentIndex(mode.findText("Standard"))
    assert model.door_state(behind) is DoorState.BLOCKED and not delivered.isHidden()
    # That she has been is not a setting: it is kept as what is held is
    QTest.mouseClick(delivered, Qt.MouseButton.LeftButton)
    assert model.door_state(behind) is DoorState.OPEN and ZELDA_DELIVERED in window.tracker_data()["items"]
    QTest.mouseClick(delivered, Qt.MouseButton.RightButton)
    assert model.door_state(behind) is DoorState.BLOCKED
    mode.setCurrentIndex(mode.findText("Inverted"))
    assert model.door_state(behind) is DoorState.OPEN and delivered.isHidden()


def test_the_seeds_settings_are_kept_with_the_map_and_a_new_map_starts_with_them(window):
    controls = window.panels.controls
    mode, difficulty = controls["mode"], controls["item_functionality"]
    controls["swordless"].click()
    mode.setCurrentIndex(mode.findText("Standard"))
    difficulty.setCurrentIndex(difficulty.findText("Hard"))
    mine = {"swordless": True, "mode": "standard", "item_functionality": "hard"}
    saved = window.tracker_data()
    assert saved["seed"] == seed_settings.DEFAULTS | mine

    # A map saved with other settings brings them, and one from before they were saved leaves them as they are
    other = {name: {} for name in window.pages} | {"seed": seed_settings.DEFAULTS | {"enemy_shuffle": True}}
    window.load_data(other)
    assert not controls["swordless"].isChecked() and mode.currentText() == "Open" and controls["enemy_shuffle"].isChecked()
    window.load_data({name: {} for name in window.pages})
    assert controls["enemy_shuffle"].isChecked()
    window.load_data(saved)
    assert {name: window.settings[name] for name in mine} == mine
    assert controls["swordless"].isChecked() and mode.currentText() == "Standard" and difficulty.currentText() == "Hard"
    # A new map keeps them
    window.new_map()
    assert window.tracker_data()["seed"] == seed_settings.DEFAULTS | mine


def test_the_view_panels_buttons_fit_and_lay_out_the_tab_shown(window, monkeypatch):
    done = []
    page = window.current_page()
    monkeypatch.setattr(page, "fit_view", lambda: done.append("fit"))
    monkeypatch.setattr(page, "relayout", lambda: done.append("relayout"))
    for name in ("fit", "relayout"):
        window.panels.buttons[name].click()
    assert done == ["fit", "relayout"]


def test_the_tracking_panel_turns_tracking_on_and_off_and_its_tab_has_a_light_for_it(window, monkeypatch):
    started = []  # the device each run of the tracker was asked for

    async def probe(ui, args, forced_autotrack=False, device=None):
        started.append(device)
        await asyncio.Event().wait()

    monkeypatch.setattr(sni_tracker, "sni_probe", probe)
    panels = window.panels
    box, devices, refresh = panels.boxes["tracking"], panels.dropdowns["device"], panels.buttons["refresh_devices"]

    def light():
        tab = panels.tabs["Tracking"]
        return tab.icon().pixmap(tab.iconSize()).toImage().pixelColor(LIGHT_GAP + LIGHT // 2, LIGHT // 2).name()

    def runs():
        window._pump_asyncio()
        return started

    assert not box.isChecked() and light() == DoorsTracker.LIGHT_OFF and not refresh.isEnabled()
    box.click()
    assert runs() == [None] and box.isChecked() and light() == DoorsTracker.LIGHT_WAITING
    window.lost = True
    assert light() == DoorsTracker.LIGHT_LOST
    window.lost = False
    window.connected = True
    assert light() == DoorsTracker.LIGHT_READING

    # The Device dropdown lists what the tracker found and shows the one in use. Filling it picks nothing
    assert devices.currentText() == "" and not devices.isEnabled()
    window.set_devices(["fake://snes", "fake://other"], "fake://other")
    assert devices.currentText() == "fake://other" and devices.isEnabled() and runs() == [None]
    # Picking another starts again with it
    QTest.keyClick(devices, Qt.Key.Key_Up)
    assert runs() == [None, "fake://snes"] and light() == DoorsTracker.LIGHT_WAITING
    panels.buttons["reconnect"].click()
    assert len(runs()) == 3 and box.isChecked()
    # The refresh button has the tracker list them again
    refresh.click()
    assert window.devices_wanted

    # With tracking off there is no list to pick from or to refresh
    box.click()
    assert window.sni_task is None and not box.isChecked() and light() == DoorsTracker.LIGHT_OFF
    assert not devices.isEnabled() and not refresh.isEnabled()
    # Tracking that is started by something else ticks the box
    window.start_tracking()
    assert box.isChecked()
    window.stop_tracking()
    window._pump_asyncio()


def test_the_tracking_panel_has_the_reveal_options_and_the_cheat(window, monkeypatch):
    done = []
    monkeypatch.setattr(window, "_reveal_all", lambda: done.append("cheat"))
    window.panels.buttons["reveal_all"].click()
    assert done == ["cheat"]
    window.panels.controls["map_reveals"].click()
    assert window.settings["map_reveals"] and not window.settings["compass_reveals"]


def test_options_changed_in_one_window_are_set_in_the_next(open_window, tmp_path):
    file = tmp_path / "settings.yaml"
    first = open_window(file)
    first.select_dungeon(TAB)
    first.panels.open("View")
    first.panels.controls["follow_player"].click()
    first.panels.controls["auto_join"].click()
    first.panels.controls["spacing"].setValue(90)
    first.panels.controls["dead_end_pull"].setValue(15)
    repulsion = first.panels.controls["repulsion"]
    repulsion.setCurrentIndex(repulsion.findText("Circles"))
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
    assert {(model.auto_join, model.spacing, model.leaf_pull, model.repulsion) for model in models} == {(False, 90.0, 1.5, "circles")}
    assert controls["repulsion"].currentText() == "Circles"
