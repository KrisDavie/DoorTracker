"""Options kept between launches."""

import asyncio

import pytest
import yaml
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QMessageBox

import DoorsTracker
import sni_tracker
from gui.Doors import seed_settings
from gui.Doors.graph_model import DoorState
from gui.Doors.logic import ZELDA_DELIVERED
from gui.Doors.options import DEFAULT_SETTINGS, OPTIONS
from gui.Doors.rooms import DOORS
from gui.Doors.tracker import NEW_MAP
from support import MemoryStorage, grow, new_tracker

TAB = "Turtle_Rock"


@pytest.mark.parametrize(
    "text", ["split_rooms: [not closed", "", "split_rooms: false\nsimulate: sometimes\n", "spacing: .nan\n", "spacing: .inf\n", "window: zz\n"]
)
def test_a_settings_file_that_cannot_be_used_is_reported_and_the_defaults_used(open_window, tmp_path, monkeypatch, text):
    (tmp_path / "settings.yaml").write_text(text)
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))

    window = open_window(tmp_path, size=None)
    settings = window.tracker.settings
    assert settings == DEFAULT_SETTINGS | {"window": settings["window"]}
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


def test_a_slider_value_outside_its_range_is_brought_into_it():
    tracker = new_tracker(MemoryStorage({"settings.yaml": "spacing: 1.0e+300\ndead_end_pull: -7\n"}))
    assert (tracker.settings["spacing"], tracker.settings["dead_end_pull"]) == (200.0, 1.0)
    assert {(dungeon.model.spacing, dungeon.model.leaf_pull) for dungeon in tracker.maps.values()} == {(200.0, 1.0)}


def shown(option, control):
    """The setting's value a control shows."""
    if option.choices:
        return control.currentData()
    if option.slider:
        return control.value() / option.slider[2]
    return control.isChecked()


def test_every_control_of_the_panels_changes_its_setting_and_shows_one_changed_elsewhere(window):
    for name, option in OPTIONS.items():
        control, before = window.panels.controls[name], window.tracker.settings[name]
        assert shown(option, control) == before, name
        if option.choices:
            control.setCurrentIndex((control.currentIndex() + 1) % control.count())
        elif option.slider:
            low, high, _steps = option.slider
            control.setValue(high if control.value() == low else low)
        else:
            control.click()
        assert window.tracker.settings[name] == shown(option, control) != before, name
        window.tracker.set_option(name, before)
        assert shown(option, control) == before, name


def test_a_panels_tab_opens_it_and_closes_the_one_that_was_open(window):
    panels = window.panels

    def opened():
        return [name for name, body in panels.bodies.items() if not body.isHidden()]

    assert opened() == []
    for name, tab in panels.tabs.items():
        tab.click()
        assert opened() == [name]
    tab.click()
    assert opened() == []


def test_only_a_standard_seed_has_zelda_to_deliver(window):
    # The throne room's tapestry is closed in a standard seed until Zelda is delivered
    window.select_dungeon("Hyrule_Castle")
    page = window.current_page()
    model, behind = page.model, "Hyrule Castle Throne Room N"
    model.add_tile(DOORS[behind].tile, has_been_lit=True)
    model.add_lobby_door("Hyrule Castle Throne Room South Stairs", "Hyrule_Castle")
    model.update()
    # Her cell in the items panel, with what else has been done
    delivered = next(label for slot, label in page.items_panel.slots if slot.items == (ZELDA_DELIVERED,))

    tracker = window.tracker
    assert tracker.settings["mode"] == "open" and model.door_state(behind) is DoorState.OPEN and delivered.isHidden()
    tracker.set_option("mode", "standard")
    assert model.door_state(behind) is DoorState.BLOCKED and not delivered.isHidden()
    # That she has been is not a setting: it is kept as what is held is
    QTest.mouseClick(delivered, Qt.MouseButton.LeftButton)
    assert model.door_state(behind) is DoorState.OPEN and ZELDA_DELIVERED in tracker.tracker_data()["items"]
    QTest.mouseClick(delivered, Qt.MouseButton.RightButton)
    assert model.door_state(behind) is DoorState.BLOCKED
    tracker.set_option("mode", "inverted")
    assert model.door_state(behind) is DoorState.OPEN and delivered.isHidden()


def test_the_seeds_settings_are_kept_with_the_map_and_a_new_map_starts_with_them(window, monkeypatch):
    tracker = window.tracker

    def seed():
        return {name: tracker.settings[name] for name in seed_settings.DEFAULTS}

    changed = seed_settings.DEFAULTS | {"swordless": True, "mode": "standard", "item_functionality": "hard"}
    for name, value in changed.items():
        tracker.set_option(name, value)
    saved = tracker.tracker_data()
    assert saved["seed"] == changed

    # A map saved with other settings brings them, and one from before they were saved leaves them as they are
    other = seed_settings.DEFAULTS | {"enemy_shuffle": True}
    tracker.load_data({name: {} for name in tracker.maps} | {"seed": other})
    assert seed() == other
    tracker.load_data({name: {} for name in tracker.maps})
    assert seed() == other
    tracker.load_data(saved)
    assert seed() == changed
    # The Seed panel shows what a map brought
    assert window.panels.controls["mode"].currentData() == "standard"

    # A new map keeps them
    async def agree(*args, **more):
        return NEW_MAP

    monkeypatch.setattr(window, "ask", agree)
    tracker.set_collected("Turtle Rock - Compass Chest", True)
    window.new_map()
    assert tracker.progress.collected == set() and tracker.tracker_data()["seed"] == changed


def test_a_map_that_cannot_be_loaded_leaves_the_one_on_screen_and_its_settings(window, tmp_path, monkeypatch):
    tracker = window.tracker
    # A map with something of everything a file holds
    grow(tracker.maps[TAB].model, 3)
    tracker.seed_hash = "aaaaaaaaaa"
    tracker.set_collected("Turtle Rock - Compass Chest", True)
    tracker.set_held(frozenset({"Hammer"}), {"Turtle Rock": 1})
    map_before, settings_before = tracker.tracker_data(), dict(tracker.settings)

    def another(**parts):
        seed = seed_settings.DEFAULTS | {"swordless": True, "mode": "standard"}
        return {name: {} for name in tracker.maps} | {"seed_hash": "bbbbbbbbbb", "collected": [], "items": ["Bow"], "seed": seed} | parts

    # Its last tab cannot be read, after the others have been shown
    with pytest.raises(AttributeError):
        tracker.load_data(another(**{list(tracker.maps)[-1]: {"tiles": "garbage"}}))
    assert (tracker.tracker_data(), tracker.settings) == (map_before, settings_before)
    # One of its settings has a value the setting cannot have. Opened as a file, that is said
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    file = tmp_path / "bad.yaml"
    file.write_text(yaml.dump(another(seed={"pottery_mode": "some"})))
    assert window.load_file(str(file)) is False and len(warnings) == 1
    assert (tracker.tracker_data(), tracker.settings) == (map_before, settings_before)


def test_a_map_from_before_the_seeds_settings_were_saved_has_them_out_of_its_items(tracker):
    # Older versions kept a swordless seed, and a seed's swamp being where it was, among the items held
    held = {"items": ["Hammer", "swordless", "swamp in place"], "small_keys": {}}
    tracker.load_data({name: {} for name in tracker.maps} | held)
    assert tracker.tracker_data()["items"] == ["Hammer"] and tracker.settings["swordless"]


@pytest.fixture
def runs(window, monkeypatch):
    """The device each run of the auto-tracker was asked for. A run waits for ever, as one with no SNI to reach does."""
    asked = []

    async def wait():
        await asyncio.Event().wait()

    def probe(ui, args, forced_autotrack=False, device=None):
        asked.append(device)
        return wait()

    monkeypatch.setattr(sni_tracker, "sni_probe", probe)
    yield asked
    window.tracker.stop_tracking()
    window._pump_asyncio()  # the runs that were stopped end


def test_the_auto_tracking_box_turns_tracking_on_and_off_and_shows_whether_it_is_on(window, runs):
    box, tracker = window.panels.boxes["tracking"], window.tracker
    assert not box.isChecked()
    box.click()
    assert runs == [None] and tracker.tracking
    # The window title shows the tracking status
    assert window.windowTitle() == "Janker Door Tracker - Connecting to SNI..."
    box.click()
    assert not tracker.tracking
    # Tracking started or stopped by anything else shows in the box
    tracker.start_tracking()
    assert box.isChecked()
    tracker.stop_tracking()
    assert not box.isChecked()


def test_whether_tracking_is_on_is_kept_as_the_user_set_it(window, runs):
    box, tracker = window.panels.boxes["tracking"], window.tracker

    def kept():
        return new_tracker(tracker.storage).settings["tracking"]

    box.click()
    assert kept() is True
    # Stopped by the tracker, not the user: for example on a race ROM
    tracker.stop_tracking()
    assert kept() is True
    box.click()
    box.click()
    assert kept() is False
    # Started by the tracker, not the user: for example by Force Auto-Tracking
    tracker.start_tracking(forced=True)
    assert kept() is False
    window.panels.buttons["reconnect"].click()
    assert kept() is True


def test_the_device_list_shows_the_one_in_use_and_picking_another_tracks_that_one(window, runs):
    devices, refresh, tracker = window.panels.dropdowns["device"], window.panels.buttons["refresh_devices"], window.tracker
    # With tracking off there is no list to pick from or to refresh
    assert not devices.isEnabled() and not refresh.isEnabled()
    tracker.start_tracking()
    assert not devices.isEnabled() and refresh.isEnabled()
    # Filling the list picks nothing
    tracker.device = "fake://other"
    tracker.set_devices(["fake://snes", "fake://other"])
    assert devices.currentText() == "fake://other" and devices.isEnabled() and runs == [None]
    QTest.keyClick(devices, Qt.Key.Key_Up)
    assert runs == [None, "fake://snes"]
    # The pick is saved in the settings, and a reconnect uses it
    assert new_tracker(tracker.storage).settings["device"] == "fake://snes"
    window.panels.buttons["reconnect"].click()
    assert runs == [None, "fake://snes", "fake://snes"]
    # The refresh button has the tracker list them again
    refresh.click()
    assert tracker.devices_wanted
    tracker.stop_tracking()
    assert not devices.isEnabled() and not refresh.isEnabled()


def test_options_changed_in_one_window_are_set_in_the_next(open_window, tmp_path):
    changed = {
        "follow_player": True,
        "auto_join": False,
        "split_rooms": False,
        "spacing": 90.0,
        "dead_end_pull": 1.5,
        "repulsion": "circles",
        "pottery_mode": "nonempty",
    }
    first = open_window(tmp_path)
    first.select_dungeon(TAB)
    for name, value in changed.items():
        first.tracker.set_option(name, value)
    first.resize(first.width(), 600)
    first.close()

    second = open_window(tmp_path, size=None)
    # Only the height: the test screen is narrower than the window can be, and Qt fits a restored window to the screen
    assert second.height() == 600
    assert second.current_dungeon() == TAB
    assert {name: second.tracker.settings[name] for name in changed} == changed
    # Its panels show them, and they are the same in every tab
    assert {name: shown(OPTIONS[name], second.panels.controls[name]) for name in changed} == changed
    models = [page.model for page in second.pages.values()]
    assert {(model.auto_join, model.spacing, model.leaf_pull, model.repulsion) for model in models} == {(False, 90.0, 1.5, "circles")}
