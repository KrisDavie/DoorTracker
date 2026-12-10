"""Autosave, and which map is loaded for a seed."""

import asyncio
import os

import pytest
import yaml
from PySide6.QtTest import QTest

from gui.Doors import tracker as tracker_module
from gui.files import FileStorage
from gui.Doors.logic import STARTING_ITEMS
from gui.Doors.tracker import CANCEL, DISCONNECT, DRIFT_SAVE_DELAY, KEEP_MAP, LATEST, NEW_MAP, SAVE_DELAY, USE_SAVED, autosave_name, is_autosave
from support import MemoryStorage, grow, new_tracker, positions

TAB = "Turtle_Rock"
SEED_A, SEED_B = "aaaaaaaaaa", "bbbbbbbbbb"


def launch(storage=None, answers=()):
    tracker = new_tracker(storage, answers)
    tracker.start_autosave()
    return tracker


def add_rooms(tracker, rooms):
    grow(tracker.maps[TAB].model, rooms)
    tracker.maps[TAB].changed()


def links(tracker):
    return [(x.door, x.linked_door) for x in tracker.maps[TAB].model.door_links]


def links_saved(storage, seed):
    return len(yaml.safe_load(storage[autosave_name(seed)])[TAB]["door_links"])


def see_seed(tracker, seed):
    return asyncio.run(tracker.seed_seen(seed))


def test_a_change_is_saved_and_the_next_window_gets_the_map_back(open_window, tmp_path, monkeypatch):
    monkeypatch.setattr(tracker_module, "SAVE_DELAY", 0)
    first = open_window(tmp_path)
    first.select_dungeon(TAB)
    first.tracker.start_autosave()
    see_seed(first.tracker, "0102030405")
    dungeon = first.tracker.maps[TAB]
    add_rooms(first.tracker, 3)
    dungeon.toggle_expanded(dungeon.model.nodes()[0])
    first.tracker.set_collected("Eastern Palace - Compass Chest", True)
    held = STARTING_ITEMS | {"Hammer", "Big Key (Turtle Rock)"}
    first.tracker.set_held(held, {"Turtle_Rock": 2})
    first.pages[TAB].view.set_camera(120, -40, 0.5)
    QTest.qWait(50)

    # The autosave file was written by the change itself: the window has not been closed
    saved = yaml.safe_load((tmp_path / "autosave-0102030405.yaml").read_text())
    assert len(saved[TAB]["door_links"]) == 3

    second = open_window(tmp_path)
    second.tracker.start_autosave()
    page = second.pages[TAB]
    assert second.tracker.seed_hash == "0102030405"
    assert second.tracker.progress == first.tracker.progress
    assert page.items_panel.counts["Turtle_Rock"].text() == "2"
    assert links(second.tracker) == links(first.tracker)
    assert page.model.kept_expanded == dungeon.model.kept_expanded
    assert positions(page.model) == {node: (round(x, 1), round(y, 1)) for node, (x, y) in positions(dungeon.model).items()}
    assert page.view.camera() == pytest.approx((120, -40, 0.5), abs=0.01)
    # A file from before what is held was saved
    second.tracker.load_data({})
    assert second.tracker.progress.items == STARTING_ITEMS
    assert page.items_panel.counts["Turtle_Rock"].text() == "0"


def test_the_rooms_are_saved_again_after_a_change_while_they_keep_moving():
    tracker = launch()
    add_rooms(tracker, 1)
    assert tracker.ui.save_delay == SAVE_DELAY
    tracker.autosave_due()
    assert tracker.ui.save_delay is None

    tracker.set_option("simulate", True)
    add_rooms(tracker, 1)
    tracker.autosave_due()
    assert tracker.ui.save_delay == DRIFT_SAVE_DELAY
    # The extra save happens once, not repeatedly
    tracker.autosave_due()
    assert tracker.ui.save_delay is None


def test_a_file_whose_items_cannot_be_read_leaves_the_map_its_seed(tracker):
    see_seed(tracker, SEED_A)
    with pytest.raises(ValueError):
        tracker.load_data({"seed_hash": SEED_B, "collected": ["Eastern Palace - Compass Chest"], "items": 5})
    assert (tracker.seed_hash, tracker.progress.collected) == (SEED_A, set())


def test_each_seed_keeps_its_own_map():
    tracker = launch()
    see_seed(tracker, SEED_A)
    add_rooms(tracker, 2)
    first_map = links(tracker)

    see_seed(tracker, SEED_B)
    assert links(tracker) == []
    add_rooms(tracker, 1)
    second_map = links(tracker)

    see_seed(tracker, SEED_A)
    assert links(tracker) == first_map
    see_seed(tracker, SEED_B)
    assert links(tracker) == second_map


@pytest.mark.parametrize("damage", ["not yaml", "cut short", "missing"])
def test_a_damaged_autosave_is_reported_and_left_alone(damage):
    storage, file = MemoryStorage(), autosave_name(None)
    first = launch(storage)
    add_rooms(first, 3)
    first.save_now()
    whole = storage[file]
    if damage == "missing":
        del storage[file]
    else:
        # Cut at the end of a line, which is still yaml
        storage[file] = "{{{{" if damage == "not yaml" else whole[: whole.index("\n", len(whole) // 2) + 1]
    left = storage.get(file)

    tracker = launch(storage)
    assert tracker.ui.warnings == ["Autosave not loaded"]
    # Off for this session only
    assert not tracker.autosave_on and tracker.settings["autosave"] is True

    # Nothing is saved over it, even on close
    add_rooms(tracker, 1)
    assert tracker.ui.save_delay is None and not tracker.save_now()
    assert storage.get(file) == left


def test_a_save_that_fails_is_reported_once_and_turns_autosave_off(window, monkeypatch):
    warnings = []
    monkeypatch.setattr(window, "warn", lambda title, text: warnings.append(title))

    def refuse(name, text):
        raise OSError("no space")

    monkeypatch.setattr(window.tracker.storage, "write", refuse)
    window.tracker.start_autosave()
    for _ in range(2):
        add_rooms(window.tracker, 1)
        window.tracker.autosave_due()
    assert warnings == ["Autosave failed"]
    assert not window.autosave_action.isChecked()


def test_a_seed_whose_autosave_is_damaged_gets_an_empty_map():
    storage = MemoryStorage()
    tracker = launch(storage)
    see_seed(tracker, SEED_A)
    add_rooms(tracker, 2)
    storage[autosave_name(SEED_B)] = "{{{{"

    see_seed(tracker, SEED_B)
    assert tracker.ui.warnings == ["Autosave not loaded"]
    assert links(tracker) == []
    tracker.save_now()
    assert storage[autosave_name(SEED_B)] == "{{{{"
    # The map that was on screen was put away first
    assert links_saved(storage, SEED_A) == 2


def test_a_latest_file_that_is_not_text_is_reported(open_window, tmp_path, monkeypatch):
    (tmp_path / LATEST).write_bytes(b"\x81\x8d\x8f")
    window, warnings = open_window(tmp_path), []
    monkeypatch.setattr(window, "warn", lambda title, text: warnings.append(title))
    window.tracker.start_autosave()
    assert warnings == ["Autosave not loaded"]
    assert not window.tracker.autosave_on


@pytest.mark.parametrize("answer", [USE_SAVED, KEEP_MAP, DISCONNECT])
def test_a_map_with_no_seed_only_replaces_a_seeds_saved_map_if_told_to(answer):
    storage = MemoryStorage()
    first = launch(storage)
    see_seed(first, SEED_A)
    add_rooms(first, 2)
    first.save_now()
    saved_map = links(first)

    # Another map with no seed, as after loading a file from an older version
    del storage[LATEST]
    tracker = launch(storage, [answer])
    tracker.set_setting("tracking", True)
    add_rooms(tracker, 1)
    loose_map = links(tracker)

    # False tells the auto-tracker to stop. The tracking setting is saved as off
    assert see_seed(tracker, SEED_A) is (answer != DISCONNECT)
    assert tracker.settings["tracking"] is (answer != DISCONNECT)
    assert tracker.ui.asked == ["Saved map found"]
    assert tracker.seed_hash == (None if answer == DISCONNECT else SEED_A)
    assert links(tracker) == (saved_map if answer == USE_SAVED else loose_map)
    if answer == USE_SAVED:
        # The map with no seed was put away, not lost
        assert links_saved(storage, None) == 1


def test_the_saved_map_is_not_opened_when_the_map_on_screen_cannot_be_put_away():
    storage = MemoryStorage()
    first = launch(storage)
    see_seed(first, SEED_A)
    add_rooms(first, 2)
    first.save_now()
    saved = storage[autosave_name(SEED_A)]

    del storage[LATEST]
    tracker = launch(storage, [USE_SAVED])
    tracker.set_setting("tracking", True)
    add_rooms(tracker, 1)
    loose_map = links(tracker)

    def refuse(name, text):
        raise OSError("no space")

    storage.write = refuse
    assert see_seed(tracker, SEED_A) is False
    assert "Saved map not opened" in tracker.ui.warnings
    assert (links(tracker), tracker.seed_hash, tracker.settings["tracking"]) == (loose_map, None, False)
    assert storage[autosave_name(SEED_A)] == saved


def test_only_the_seeds_saved_most_recently_keep_their_maps():
    storage = MemoryStorage()
    storage[autosave_name("0000000000")] = "from before the autosaves were listed"
    tracker = launch(storage)
    tracker.set_setting("autosaves_kept", 2)
    seed_c = "cccccccccc"
    for seed in (SEED_A, SEED_B, SEED_A, seed_c):
        see_seed(tracker, seed)
        add_rooms(tracker, 1)
        tracker.save_now()
    assert sorted(name for name in storage if is_autosave(name)) == [autosave_name(SEED_A), autosave_name(seed_c)]
    # A new launch reads the saved list of autosaves
    tracker = launch(storage)
    tracker.set_setting("autosaves_kept", 1)
    tracker.save_now()
    assert [name for name in storage if is_autosave(name)] == [autosave_name(seed_c)]


def test_autosaves_from_before_they_were_listed_are_kept_by_how_lately_each_file_was_written(tmp_path):
    for age, seed in enumerate(("1111111111", "3333333333", "2222222222")):
        file = tmp_path / autosave_name(seed)
        file.write_text("an older version's")
        os.utime(file, (1_000_000 - age, 1_000_000 - age))
    tracker = launch(FileStorage(tmp_path))
    tracker.set_setting("autosaves_kept", 2)
    see_seed(tracker, SEED_A)
    add_rooms(tracker, 1)
    tracker.save_now()
    assert sorted(path.name for path in tmp_path.glob("autosave*.yaml")) == [autosave_name("1111111111"), autosave_name(SEED_A)]


def test_new_clears_the_map_and_its_seed():
    storage = MemoryStorage()
    tracker = launch(storage)
    see_seed(tracker, SEED_A)
    add_rooms(tracker, 2)

    asyncio.run(tracker.new_map())
    assert (links(tracker), tracker.seed_hash, tracker.ui.asked) == ([], None, [])
    # The seed's map is still in its autosave
    assert links_saved(storage, SEED_A) == 2


@pytest.mark.parametrize("answer", [NEW_MAP, CANCEL])
def test_new_asks_first_when_the_map_would_be_lost(answer):
    # No seed: the new map would take this one's place in the autosave
    tracker = launch(answers=[answer, answer])
    add_rooms(tracker, 2)
    old_map = links(tracker)

    asyncio.run(tracker.new_map())
    assert tracker.ui.asked == ["Start a new map?"]
    assert links(tracker) == ([] if answer == NEW_MAP else old_map)
    # With nothing on the map there is nothing to ask about
    asyncio.run(tracker.new_map())
    assert len(tracker.ui.asked) == (1 if answer == NEW_MAP else 2)


def test_new_asks_first_when_only_items_or_checks_were_entered():
    tracker = new_tracker(answers=[NEW_MAP, NEW_MAP])
    tracker.set_collected("Eastern Palace - Compass Chest", True)
    asyncio.run(tracker.new_map())
    assert tracker.ui.asked == ["Start a new map?"] and tracker.progress.collected == set()
    tracker.set_held(STARTING_ITEMS | {"Hammer"}, {})
    asyncio.run(tracker.new_map())
    assert len(tracker.ui.asked) == 2 and tracker.progress.items == STARTING_ITEMS


@pytest.mark.parametrize("answer", [NEW_MAP, CANCEL])
def test_new_while_connected_warns_first(answer):
    tracker = launch(answers=[answer])
    see_seed(tracker, SEED_A)
    add_rooms(tracker, 2)
    old_map = links(tracker)
    tracker.connected = True

    asyncio.run(tracker.new_map())
    # The auto-tracker's next reading
    see_seed(tracker, SEED_A)
    assert tracker.ui.asked == ["Connected to a game"]
    assert tracker.seed_hash == SEED_A
    assert links(tracker) == ([] if answer == NEW_MAP else old_map)


@pytest.mark.parametrize("answer", [DISCONNECT, CANCEL])
def test_opening_a_map_for_another_seed_than_the_games_asks_first(answer):
    tracker = new_tracker(answers=[answer])
    tracker.set_setting("tracking", True)
    tracker.connected = True
    see_seed(tracker, SEED_A)
    files = {seed: yaml.dump({**tracker.tracker_data(), "seed_hash": seed}) for seed in (SEED_A, SEED_B)}
    add_rooms(tracker, 2)
    old_map = links(tracker)

    assert asyncio.run(tracker.open_text(files[SEED_B], "b.yaml")) is (answer == DISCONNECT)
    assert tracker.settings["tracking"] is (answer != DISCONNECT)
    assert tracker.ui.asked == ["Different seed"]
    assert (tracker.seed_hash, links(tracker)) == ((SEED_B, []) if answer == DISCONNECT else (SEED_A, old_map))
    # A map for the game's own seed is opened with no question
    assert asyncio.run(tracker.open_text(files[SEED_A], "a.yaml"))
    assert (tracker.seed_hash, links(tracker), len(tracker.ui.asked)) == (SEED_A, [], 1)


@pytest.mark.parametrize("answer", [NEW_MAP, KEEP_MAP, DISCONNECT])
def test_with_autosave_off_a_different_seed_asks_before_the_map_changes_seed(answer):
    tracker = new_tracker(answers=[answer])
    see_seed(tracker, SEED_A)
    add_rooms(tracker, 2)
    old_map = links(tracker)

    assert see_seed(tracker, SEED_B) is (answer != DISCONNECT)
    assert tracker.ui.asked == ["Different seed"]
    assert links(tracker) == ([] if answer == NEW_MAP else old_map)
    assert tracker.seed_hash == (SEED_A if answer == DISCONNECT else SEED_B)
    # Reading the same seed again does not ask the question again
    assert see_seed(tracker, tracker.seed_hash)


@pytest.mark.parametrize("change", ["a file is opened", "a new map is started", "the map is kept for another seed"])
def test_what_was_read_from_a_game_or_asked_of_it_is_not_carried_to_another(tracker, change):
    see_seed(tracker, SEED_A)
    tracker.set_held(frozenset({"Hammer"}), {})
    # The cheat, asked for and not yet done
    tracker.cheat_wanted = True

    if change == "a file is opened":
        tracker.load_data({"seed_hash": SEED_B})
    elif change == "a new map is started":
        tracker.ui.answers = [NEW_MAP]
        asyncio.run(tracker.new_map())
    else:
        tracker.ui.answers = [KEEP_MAP]
        see_seed(tracker, SEED_B)
    assert not tracker.cheat_wanted and not tracker.seed_map_wanted
    assert tracker.progress.items == STARTING_ITEMS
