"""Which map the tracker shows for a seed, with no window: gui/Doors/tracker.py."""

import asyncio

import pytest

from gui.Doors.tracker import DISCONNECT, KEEP_MAP, NEW_MAP, USE_SAVED, Tracker, autosave_name

SEED_A, SEED_B = "aaaaaaaaaa", "bbbbbbbbbb"
ROOM_A, ROOM_B = (4, 12), (6, 12)


class FakeUI:
    """Gives the answers it was made with, in order."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.warnings = []

    async def ask(self, title, text, *answers):
        answer = self.answers.pop(0)
        assert answer in answers
        return answer

    def warn(self, title, text):
        self.warnings.append(title)

    def map_changed(self, dungeon): ...
    def map_replaced(self, dungeon): ...
    def player_moved(self, dungeon): ...
    def stop_tracking(self): ...


class FakeStorage(dict):
    def read(self, name):
        return self.get(name)

    def write(self, name, text):
        self[name] = text


def new_tracker(storage, *answers):
    ui = FakeUI(*answers)
    tracker = Tracker(ui, storage)
    tracker.start_autosave()
    assert not ui.warnings
    return tracker


def add_room(tracker, tile):
    tracker.maps["Turtle_Rock"].auto_add_tile(tile, was_lit=True)


def has_room(tracker, tile):
    return tile in tracker.maps["Turtle_Rock"].tiles


def test_each_seed_has_its_own_map():
    async def run():
        tracker = new_tracker(FakeStorage())
        add_room(tracker, ROOM_A)
        assert await tracker.seed_seen(SEED_A)
        assert has_room(tracker, ROOM_A)
        assert await tracker.seed_seen(SEED_B)
        assert not has_room(tracker, ROOM_A)
        add_room(tracker, ROOM_B)
        assert await tracker.seed_seen(SEED_A)
        assert has_room(tracker, ROOM_A) and not has_room(tracker, ROOM_B)

    asyncio.run(run())


@pytest.mark.parametrize("answer, tracking, room_shown, seed", [(USE_SAVED, True, ROOM_A, SEED_A), (KEEP_MAP, True, ROOM_B, SEED_A), (DISCONNECT, False, ROOM_B, None)])
def test_seed_that_already_has_a_saved_map(answer, tracking, room_shown, seed):
    async def run():
        storage = FakeStorage()
        first = new_tracker(storage)
        add_room(first, ROOM_A)
        await first.seed_seen(SEED_A)
        first.save_now()
        saved = storage[autosave_name(SEED_A)]

        del storage["latest.txt"]
        second = new_tracker(storage, answer)
        add_room(second, ROOM_B)
        assert await second.seed_seen(SEED_A) is tracking
        assert [tile for tile in (ROOM_A, ROOM_B) if has_room(second, tile)] == [room_shown]
        assert second.seed_hash == seed
        assert storage[autosave_name(SEED_A)] == saved  # nothing is written over before the save delay

    asyncio.run(run())


def test_new_map_while_connected_takes_the_games_seed():
    async def run():
        storage = FakeStorage()
        tracker = new_tracker(storage, NEW_MAP)
        add_room(tracker, ROOM_A)
        await tracker.seed_seen(SEED_A)
        tracker.connected = True
        await tracker.new_map()
        assert await tracker.seed_seen(SEED_A)  # asks nothing more: the fake has no answers left
        assert not has_room(tracker, ROOM_A)

    asyncio.run(run())


def test_map_comes_back_at_the_next_start():
    async def run():
        storage = FakeStorage()
        first = new_tracker(storage)
        add_room(first, ROOM_A)
        first.save_now()
        assert has_room(new_tracker(storage), ROOM_A)

    asyncio.run(run())


def test_file_that_cannot_be_opened_leaves_the_map():
    async def run():
        tracker = new_tracker(FakeStorage())
        add_room(tracker, ROOM_A)
        await tracker.open_text("Turtle_Rock: {tiles: {nonsense: true}}")
        assert tracker.ui.warnings == ["File not opened"]
        assert has_room(tracker, ROOM_A)

    asyncio.run(run())
