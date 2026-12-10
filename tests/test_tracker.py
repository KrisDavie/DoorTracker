"""The tracking loop in sni_tracker.py, run against a fake SNI that plays back memory readings."""

import argparse
import asyncio

import grpc
from PySide6.QtCore import QPointF

import sni_tracker
from data.doors_data import dark_tiles, default_one_way_connections, door_coordinates, doors_data
from gui.Doors import link_sprite, seed_map
from gui.Doors.checks import DROPS
from gui.Doors.graph_model import THUMB
from gui.Doors.logic import BITS, COMPASSES, ITEMS_AT, MAPS, STARTING_ITEMS
from gui.Doors.rooms import INTERIOR_DOORS, SUPERTILES
from gui.Doors.tracker import DISCONNECT, NEW_MAP, OK
from support import VANILLA, a_rom, new_tracker, rom_reads

DUNGEON, TAB = "0c", "Palace_of_Darkness"
DARK_ROOM = (10, 11)


def door_facing(facing, avoid=None):
    """(supertile, door table entry) of a lit Palace of Darkness door facing this way, on layer 00."""
    for tile, entries in sorted(door_coordinates.items()):
        if tile in dark_tiles or tile == avoid:
            continue
        for entry in entries:
            name = entry["name"]
            if name.startswith("PoD") and name not in INTERIOR_DOORS and doors_data[name][1:3] == (facing, "00"):
                return tile, entry
    raise AssertionError(f"no {facing} door")


def reading(
    tile, x, y, lamp=True, transitioning=False, on_stairs=False, layer="00", indoors=True, seed="0102030405", falling=False, dungeon=DUNGEON
):
    """What the tracker reads from memory with the player at pixel (x, y) of a supertile.

    transitioning: passing through a door. on_stairs: going down the stairs inside a room.
    """

    def coordinate(supertile, pixel):
        half = 1 if pixel > 255 else 0
        return f"{pixel - half * 255:02x}{supertile * 2 + half:02x}"

    return {
        "race": "00",
        "seed_hash": seed,
        "gamemode": "07",
        "submodule": "10" if on_stairs else "02" if transitioning else "00",
        "indoors": "01" if indoors else "00",
        "link_y": coordinate(tile[1], y),
        "link_x": coordinate(tile[0], x),
        "falling": "02" if falling else "00",
        "mirror": "00",
        "transitioning": "01" if transitioning or on_stairs else "00",
        "layer": layer,
        "dead": "00",
        "dungeon": dungeon,
        "lampcone": "01" if lamp else "00",
        "torches": "00",
        "dungeon_room": f"{tile[1] * 16 + tile[0]:02x}",
    }


class Reply:
    def __init__(self, **fields):
        self.__dict__.update(fields)


class PlaybackOver(grpc.aio.AioRpcError):
    def __init__(self):
        pass


def play(tracker, monkeypatch, steps, collected=(), equipment=None, rom=None, during_check_read=None, sprite=None, drop_checks=(), outside_first=True, before_reading=None):
    """Run the real tracking loop on the readings. Returns the map's state before each labelled reading, and at the end.

    steps: a list of (label or None, reading). A reading is what reading() returns.
    outside_first: add a first reading with the player outside the dungeon, so that the first room counts as entered.
        Without it the session starts with the player already inside.
    collected: (table, room, mask) flags set in the game's tables of collected checks.
    drop_checks: (table, room, mask) flags set in the ROM's tables of the pots and enemies that are checks.
    equipment: {save data address: byte} for the items held.
    rom: the ROM's data for the seed's layout, from support.a_rom.
    sprite: the ROM's player sprite data, keyed as in link_sprite.READS. Missing keys read as zeros.
    during_check_read: called while the tracker awaits its read of the collected checks.
    before_reading: called while the tracker awaits each reading of the player's position.
    """
    model = tracker.maps[TAB].model
    seen = {}
    if outside_first:
        steps = [(None, steps[0][1] | {"indoors": "00"}), *steps]
    tables = {name: bytearray(size) for name, (_, size) in sni_tracker.check_addresses.items()}
    for table, room, mask in collected:
        word = int.from_bytes(tables[table][room * 2 : room * 2 + 2], "little") | mask
        tables[table][room * 2 : room * 2 + 2] = word.to_bytes(2, "little")
    for address, value in (equipment or {}).items():
        tables["items"][address - ITEMS_AT] = value
    in_rom = {name: bytearray(size) for name, (_, size) in seed_map.DROP_CHECK_READS.items()}
    for table, room, mask in drop_checks:
        word = int.from_bytes(in_rom[table][room * 2 : room * 2 + 2], "little") | mask
        in_rom[table][room * 2 : room * 2 + 2] = word.to_bytes(2, "little")

    def state():
        return {
            "player": model.player and model.player.node.tile,
            "links": [(link.door, link.linked_door) for link in model.door_links],
            "entrances": [lobby.door for lobby in model.lobby_doors],
            "dark room lit": DARK_ROOM in model.tiles and model.tiles[DARK_ROOM].has_been_lit,
            "dark room hidden": model.is_hidden_dark(DARK_ROOM),
        }

    class Devices:
        def __init__(self, channel):
            pass

        async def ListDevices(self, request):
            return Reply(devices=[Reply(uri="fake://snes")])

    class Memory:
        def __init__(self, channel):
            self.served = 0

        async def MappingDetect(self, request):
            return Reply(memoryMapping=0)

        async def MultiRead(self, request):
            if request.requests[0].requestAddress == sni_tracker.check_addresses["room"][0]:
                if during_check_read is not None:
                    during_check_read()
                return Reply(responses=[Reply(data=bytes(tables[name])) for name in sni_tracker.check_addresses])
            for name, (address, size) in link_sprite.READS.items():
                if request.requests[0].requestAddress == address:
                    return Reply(responses=[Reply(data=(sprite or {}).get(name, bytes(size)))])
            for name, (address, size) in seed_map.DROP_CHECK_READS.items():
                if address <= request.requests[0].requestAddress < address + size:
                    return Reply(responses=[Reply(data=bytes(in_rom[name][piece.requestAddress - address :][: piece.size])) for piece in request.requests])
            if rom is not None:
                for name, (address, size) in rom_reads(rom).items():
                    if address <= request.requests[0].requestAddress < address + size:
                        pieces = [(piece.requestAddress - address, piece.size) for piece in request.requests]
                        return Reply(responses=[Reply(data=rom[name][at : at + length]) for at, length in pieces])
            if before_reading is not None:
                before_reading()
            if self.served == len(steps):
                seen["end"] = state()
                raise PlaybackOver()
            label, values = steps[self.served]
            if label is not None:
                seen[label] = state()
            self.served += 1
            return Reply(responses=[Reply(data=bytes.fromhex(values[name])) for name in sni_tracker.mem_addresses])

    monkeypatch.setattr(sni_tracker.sni, "DevicesStub", Devices)
    monkeypatch.setattr(sni_tracker.sni, "DeviceMemoryStub", Memory)

    async def session():
        try:
            await sni_tracker._sni_session(tracker, argparse.Namespace(debug=False), None, False, None)
        except PlaybackOver:
            pass

    asyncio.run(asyncio.wait_for(session(), 30))
    return seen


def test_walking_through_a_door_and_into_a_dark_room(window, app, monkeypatch):
    tracker = window.tracker
    first, north_door = door_facing("No")
    second, south_door = door_facing("So", avoid=first)
    at_first = (first, north_door["x"], north_door["y"])
    at_second = (second, south_door["x"], south_door["y"])
    in_dark = (DARK_ROOM, 250, 250)

    seen = play(
        tracker,
        monkeypatch,
        [
            ("start", reading(*at_first)),
            ("in the first room", reading(*at_first)),
            ("through the door", reading(*at_first, transitioning=True)),
            ("arriving", reading(*at_second)),
            ("arrived", reading(*at_second)),
            ("standing there", reading(*at_second)),
            ("leaving", reading(*at_second, transitioning=True)),
            ("entering the dark", reading(*in_dark, lamp=False)),
            ("in the dark", reading(*in_dark, lamp=False)),
            ("still in the dark", reading(*in_dark, lamp=False)),
            ("lamp lit", reading(*in_dark)),
            ("looking around", reading(*in_dark)),
        ],
        before_reading=app.processEvents,
    )

    link = (north_door["name"], south_door["name"])
    assert seen["through the door"]["player"] == first
    assert link not in seen["through the door"]["links"]
    assert seen["leaving"]["player"] == second
    assert link in seen["leaving"]["links"]
    # Dark with no lamp: on the map but hidden, and the player is not drawn
    assert seen["lamp lit"] == {**seen["lamp lit"], "player": None, "dark room lit": False, "dark room hidden": True}
    assert seen["end"] == {**seen["end"], "player": DARK_ROOM, "dark room lit": True, "dark room hidden": False}
    # The window switched to the dungeon's tab and drew the tracked rooms
    page = window.pages[TAB]
    assert window.current_page() is page and page._player.isVisible()
    assert set(page._rooms) == set(page.model.nodes()) and len(page._links) == len(page.model.edges())


def test_the_stairs_inside_a_room_are_not_a_door_passed(tracker, monkeypatch):
    eastern = next(number for number, tab in sni_tracker.dungeon_ids.items() if tab == "Eastern_Palace")
    room = (9, 11)
    (door,) = [entry for entry in door_coordinates[room] if entry["name"] == "Eastern Cannonball N"]
    at_door = (room, door["x"], door["y"])
    # By the foot of the stairs down from that door, where the nearest door is one of the room's ledge
    below = (room, 352, 132)
    assert sni_tracker.find_closest_door(*below[1:], room, "01") == "Eastern Cannonball Ledge Key Door EN"

    play(
        tracker,
        monkeypatch,
        [
            ("start", reading(*at_door, dungeon=eastern)),
            ("in the room", reading(*at_door, dungeon=eastern)),
            ("on the stairs", reading(*below, on_stairs=True, dungeon=eastern)),
            ("off them", reading(*below, layer="01", dungeon=eastern)),
            ("standing there", reading(*below, layer="01", dungeon=eastern)),
        ],
    )

    model = tracker.maps["Eastern_Palace"].model
    assert model.player.node == model.real_rooms.node("Eastern Cannonball N")


def test_no_entrance_is_added_when_tracking_starts_with_the_player_in_a_dungeon(tracker, monkeypatch):
    tile, doors = supertile_with_doors_facing("So")
    here = reading(tile, doors["So"]["x"], doors["So"]["y"])
    # Read outside first, then at the door: the door is added as an entrance
    seen = play(tracker, monkeypatch, [("one", here), ("two", here)])
    assert seen["end"]["entrances"] == [doors["So"]["name"]]
    tracker._clear_map()
    # The session's first reading is at the door: the door the player came in by is unknown
    seen = play(tracker, monkeypatch, [("one", here), ("two", here)], outside_first=False)
    assert seen["end"]["entrances"] == [] and seen["end"]["player"] == tile


def test_a_failed_try_is_a_lost_connection_until_sni_answers(tracker, monkeypatch):
    lost = []  # whether the connection was lost, at the start of each try

    class Channel:
        async def close(self):
            pass

    async def session(ui, *rest):
        lost.append(ui.lost)
        if len(lost) == 1:
            raise OSError("no SNI")

    with monkeypatch.context() as patched:
        patched.setattr(sni_tracker.grpc.aio, "insecure_channel", lambda address: Channel())
        patched.setattr(sni_tracker, "_sni_session", session)
        patched.setattr(sni_tracker, "RETRY_SECONDS", 0)
        asyncio.run(sni_tracker.sni_probe(tracker, argparse.Namespace(port=0, debug=False)))
    assert lost == [False, True] and tracker.lost

    # A session's first answer from SNI ends it
    tile, door = door_facing("No")
    play(tracker, monkeypatch, [("reading", reading(tile, door["x"], door["y"]))])
    assert not tracker.lost


def test_a_device_that_has_gone_is_no_longer_listed(tracker, monkeypatch):
    tracker.set_devices(["fake://snes"])
    asked = []

    class Devices:
        def __init__(self, channel):
            pass

        async def ListDevices(self, request):
            asked.append(request)
            if len(asked) > 1:
                raise PlaybackOver()
            return Reply(devices=[])

    async def at_once(seconds):
        pass

    async def session():
        try:
            await sni_tracker._sni_session(tracker, argparse.Namespace(debug=False), None, False, None)
        except PlaybackOver:
            pass

    with monkeypatch.context() as patched:
        patched.setattr(sni_tracker.sni, "DevicesStub", Devices)
        patched.setattr(sni_tracker.asyncio, "sleep", at_once)
        asyncio.run(session())
    assert tracker.devices == []


def test_the_devices_are_listed_again_when_they_are_wanted(tracker, monkeypatch):
    told = []
    monkeypatch.setattr(tracker, "set_devices", lambda uris: told.append((uris, tracker.device)))
    tile, door = door_facing("No")

    def want():
        tracker.devices_wanted = True

    play(tracker, monkeypatch, [(f"reading {k}", reading(tile, door["x"], door["y"])) for k in range(3)], during_check_read=want)
    # Once when the session began, and once more for the asking
    assert told == [(["fake://snes"], "fake://snes")] * 2 and not tracker.devices_wanted


def test_tracking_stops_when_the_user_picks_to_disconnect(tracker, monkeypatch):
    tracker.seed_hash, tracker.ui.answers = "eeeeeeeeee", [DISCONNECT]
    tile, door = door_facing("No")
    steps = [(f"reading {k}", reading(tile, door["x"], door["y"])) for k in range(3)]
    seen = play(tracker, monkeypatch, steps, outside_first=False)

    # It stopped at the first reading, before putting the player on the map
    assert list(seen) == ["reading 0"]
    assert tracker.maps[TAB].model.player is None
    assert "disconnected" in tracker.status


def test_checks_the_game_has_flagged_are_collected(tracker, monkeypatch):
    tile, door = door_facing("No")
    in_game = reading(tile, door["x"], door["y"])
    flagged = {
        "Eastern Palace - Compass Chest": ("room", 0xA8, 0x10),
        "Eastern Palace - Boss": ("room", 0xC8, 0x800),
        "Eastern Palace - Prize": ("prize", 0, 0x2000),
        # A key under a pot and one dropped by an enemy are flagged in the randomizer's own tables
        "Eastern Palace - Dark Square Pot Key": ("pot", 0xBA, 0x8000 >> 4),
        "Eastern Palace - Dark Eyegore Key Drop": ("enemy", 0x99, 0x8000 >> 3),
        # or, as a fallback, by the room's "key taken" bit
        "Hyrule Castle - Key Rat Key Drop": ("room", 0x21, 0x400),
        # A pot emptied and an enemy's drop taken are collected too, under the names the randomizer gives them
        "Eastern Dark Pots Pot #6": ("pot", 0xBA, 0x8000 >> 5),
        "Eastern Darkness Enemy #3": ("enemy", 0x99, 0x8000 >> 2),
    }
    # A chest's neighbour bit belongs to no check, and marks nothing
    noise = [("room", 0xA8, 0x8000)]

    play(tracker, monkeypatch, [("one", in_game), ("two", in_game)], collected=list(flagged.values()) + noise)
    assert tracker.progress.collected == set(flagged)


def test_the_items_the_game_holds_are_read(tracker, monkeypatch):
    tile, door = door_facing("No")
    in_game = reading(tile, door["x"], door["y"])
    assert tracker.progress.items == STARTING_ITEMS

    # The hammer, and the mitts, which also lift what the glove lifts
    play(tracker, monkeypatch, [("one", in_game), ("two", in_game)], equipment={0x34B: 1, 0x354: 2})
    assert tracker.progress.items == {"Hammer", "Power Glove", "Titans Mitts"}
    # What the game shows of the seed's settings is not held: it sets them. Zelda still to deliver is a standard
    # seed
    assert (tracker.settings["mode"], tracker.settings["swordless"]) == ("standard", False)
    # and a sword byte of no swords a swordless one
    play(tracker, monkeypatch, [("one", in_game), ("two", in_game)], equipment={0x34B: 1, 0x354: 2, 0x359: 0xFF})
    assert tracker.settings["swordless"]


def test_the_floodgate_is_open_while_the_game_has_water_in_the_swamps_first_room(tracker, monkeypatch):
    tile, door = door_facing("No")
    steps = [("one", reading(tile, door["x"], door["y"])), ("two", reading(tile, door["x"], door["y"]))]
    model = tracker.maps[TAB].model
    play(tracker, monkeypatch, steps, collected=[("room", 0x28, 0x100)])
    assert "Open Floodgate" in model.progress.items
    play(tracker, monkeypatch, steps)
    assert "Open Floodgate" not in model.progress.items


def test_the_light_shines_once_the_game_marks_the_attics_floor_as_bombed(tracker, monkeypatch):
    tile, door = door_facing("No")
    steps = [("one", reading(tile, door["x"], door["y"])), ("two", reading(tile, door["x"], door["y"]))]
    # The attic is room 0x65, in whichever dungeon the seed has put it
    play(tracker, monkeypatch, steps, collected=[("room", 0x65, 0x100)])
    assert "Shining Light" in tracker.progress.items
    play(tracker, monkeypatch, steps)
    assert "Shining Light" not in tracker.progress.items


def test_items_are_read_with_the_menu_up_and_not_with_no_file_loaded(tracker, monkeypatch):
    tile, door = door_facing("No")
    # The game's mode for the file select, a byte that is no mode of the game's, and its mode for its menu and
    # text boxes
    for mode, read in (("01", False), ("55", False), ("0e", True)):
        paused = reading(tile, door["x"], door["y"]) | {"gamemode": mode}
        play(tracker, monkeypatch, [("one", paused), ("two", paused)], equipment={0x34B: 1})
        model = tracker.maps[TAB].model
        assert ("Hammer" in model.progress.items) is read, mode
        # The player is not followed in either
        assert model.player is None, mode


def test_the_player_is_drawn_with_the_head_of_the_games_own_sprite(window, app, monkeypatch):
    tracker = window.tracker
    tile, door = door_facing("No")
    here = reading(tile, door["x"], door["y"])
    told = []
    tell = tracker.player_sprite_read
    monkeypatch.setattr(tracker, "player_sprite_read", lambda heads: (told.append(heads), tell(heads)))

    # No game read, and then one whose sprite has nothing for a head: a cross
    assert window.player_head() is None
    play(tracker, monkeypatch, [("one", here), ("two", here), ("three", here)])
    assert window.player_head() is None
    # It is read once for a game
    assert len(told) == 1

    # A head of two pixels. Top left, in colour 1: the first bit of the first row's first bit plane, in the first
    # tile. Bottom right, in colour 8: the last bit of the last row's fourth bit plane, in the fourth tile
    top, bottom = bytearray(0x40), bytearray(0x40)
    top[0] = 0x80
    bottom[0x20 + 2 * 7 + 17] = 0x01
    # Colour 1 is red in the green mail, green in the blue, blue in the red. Colour 8 is white in the green mail
    palettes = bytearray(90)
    palettes[0:2], palettes[30:32], palettes[60:62] = b"\x1f\x00", b"\xe0\x03", b"\x00\x7c"
    palettes[14:16] = b"\xff\x7f"
    sprite = {"head top": bytes(top), "head bottom": bytes(bottom), "palettes": bytes(palettes)}
    play(tracker, monkeypatch, [("one", here), ("two", here)], sprite=sprite)

    def pixel(x, y):
        return window.player_head().toImage().pixelColor(x, y).getRgb()

    assert (pixel(0, 0), pixel(15, 15), pixel(1, 0)) == ((248, 0, 0, 255), (248, 248, 248, 255), (0, 0, 0, 0))
    # On the map it is around where the player is, a map unit to each of its pixels: this is its top left one
    page = window.pages[TAB]
    page.fit_view()
    app.processEvents()
    player = page.model.player
    x, y = page.model.pos[player.node]
    top_left = QPointF(x + (player.x / 512 - 0.5) * THUMB - 7.5, y + (player.y / 512 - 0.5) * THUMB - 7.5)
    assert page.view.grab().toImage().pixelColor(page.view.mapFromScene(top_left)).getRgb() == (248, 0, 0, 255)
    tracker.set_held(frozenset({"Blue Mail"}), {})
    assert pixel(0, 0) == (0, 248, 0, 255)
    tracker.set_held(frozenset({"Blue Mail", "Red Mail"}), {})
    assert pixel(0, 0) == (0, 0, 248, 255)


def test_falling_into_a_dungeon_by_a_drop_makes_the_drop_a_way_in(tracker, monkeypatch):
    castle = tracker.maps["Hyrule_Castle"].model
    assert castle.assumed("Sewer Drop")
    # The sewer drop's supertile, in the castle's dungeon, at about where the drop lands
    landing = dict(tile=(1, 1), x=400, y=290, dungeon="00")
    steps = [("falling", reading(**landing, falling=True))] + [(f"landed {k}", reading(**landing)) for k in range(3)]

    play(tracker, monkeypatch, steps)
    assert not castle.assumed("Sewer Drop")


def test_leaving_a_dungeon_before_a_position_is_read_adds_no_entrance(tracker, monkeypatch):
    tile, doors = supertile_with_doors_facing("So")
    at_door = (tile, doors["So"]["x"], doors["So"]["y"])
    inside, outside = reading(*at_door), reading(*at_door, indoors=False)
    # Back in, and out again while still in the doorway: no position is read on this visit
    in_the_doorway = reading(*at_door, transitioning=True)

    seen = play(
        tracker,
        monkeypatch,
        [("in", inside), ("in still", inside), ("out", outside), ("back in", in_the_doorway), ("out again", outside), ("outside", outside)],
    )
    assert seen["end"]["entrances"] == seen["back in"]["entrances"] == [doors["So"]["name"]]


def test_loading_another_seed_mid_dungeon_adds_nothing_from_the_old_game(tracker, monkeypatch):
    # The connection survives a change of ROM, so the tracker still remembers the old game's room
    tracker.ui.answers = [NEW_MAP]
    first, north_door = door_facing("No")
    second, south_door = door_facing("So", avoid=first)
    old_game = reading(first, north_door["x"], north_door["y"], seed="aaaaaaaaaa")
    new_game = reading(second, south_door["x"], south_door["y"], seed="bbbbbbbbbb")

    seen = play(tracker, monkeypatch, [(f"old {k}", old_game) for k in range(3)] + [(f"new {k}", new_game) for k in range(3)])
    assert tracker.seed_hash == "bbbbbbbbbb"
    assert (seen["end"]["links"], seen["end"]["entrances"]) == ([], [])


def test_a_map_opened_while_the_tracker_waits_for_a_read_gets_nothing_from_that_reading(tracker, monkeypatch):
    # The user opens another seed's map during the first reading, then says to leave it as it is
    tracker.ui.answers = [DISCONNECT]
    tile, door = door_facing("No")
    in_game = reading(tile, door["x"], door["y"])
    emptied = DROPS[(12, 8)][0]

    play(
        tracker,
        monkeypatch,
        [("one", in_game), ("two", in_game)],
        collected=[(emptied.kind, emptied.room, emptied.mask)],
        equipment={0x34B: 1},
        during_check_read=lambda: tracker.load_data({"seed_hash": "eeeeeeeeee"}),
    )
    assert tracker.seed_hash == "eeeeeeeeee"
    model = tracker.maps[TAB].model
    assert tile not in model.tiles and model.player is None and tracker.progress.collected == set() and model.progress.items == STARTING_ITEMS


def supertile_with_doors_facing(*facings):
    """(supertile, door table entry by facing) of a lit Palace of Darkness supertile with a door facing each way."""
    for tile, entries in sorted(door_coordinates.items()):
        doors = {}
        for entry in entries:
            name = entry["name"]
            if name.startswith("PoD") and name not in INTERIOR_DOORS and doors_data[name][2] == "00":
                doors.setdefault(doors_data[name][1], entry)
        if tile not in dark_tiles and all(facing in doors for facing in facings):
            return tile, doors
    raise AssertionError(f"no supertile with doors facing {facings}")


def test_leaving_a_dungeon_makes_the_door_left_by_an_entrance(tracker, monkeypatch):
    # Come in by a north door, which is not an entrance, and leave by a south door
    tile, doors = supertile_with_doors_facing("No", "So")
    at_north = (tile, doors["No"]["x"], doors["No"]["y"])
    at_south = (tile, doors["So"]["x"], doors["So"]["y"])

    seen = play(
        tracker,
        monkeypatch,
        [
            ("came in", reading(*at_north)),
            ("walked across", reading(*at_south)),
            ("at the south door", reading(*at_south)),
            ("outside", reading(*at_south, indoors=False)),
            ("still outside", reading(*at_south, indoors=False)),
        ],
    )

    assert doors["So"]["name"] not in seen["outside"]["entrances"]
    assert doors["So"]["name"] in seen["end"]["entrances"]


def test_winning_a_boss_fight_adds_no_entrance(tracker, monkeypatch):
    # When the fight in a boss's room is won the game puts the player outside. They passed no door, so the door they
    # stood nearest is not an entrance
    tile, doors = supertile_with_doors_facing("So")
    at_door = reading(tile, doors["So"]["x"], doors["So"]["y"])
    in_room = [(None, at_door)] * 3
    fight_won = [(None, at_door | {"gamemode": "13"})] * 2
    outside = [(None, at_door | {"gamemode": "09", "indoors": "00"})] * 2

    # Tracking starts with the player in the room, so the door is not already known as the way in
    seen = play(tracker, monkeypatch, in_room + fight_won + outside, outside_first=False)
    assert seen["end"]["entrances"] == []
    # The same readings without the fight won are the player walking out by the door
    seen = play(tracker, monkeypatch, in_room + outside, outside_first=False)
    assert seen["end"]["entrances"] == [doors["So"]["name"]]


def test_the_cheat_reads_the_seeds_map_out_of_the_rom(tracker, monkeypatch):
    tile, door = door_facing("No")
    here = (tile, door["x"], door["y"])
    # As the menu leaves it once the tracker is connected
    tracker.cheat_wanted = True
    play(tracker, monkeypatch, [("in a room", reading(*here)), ("still there", reading(*here))], rom=a_rom(VANILLA, default_one_way_connections))

    assert not tracker.seed_map_wanted and not tracker.cheat_wanted
    assert tracker.maps["Eastern_Palace"].model.bosses == {(8, 12): "Armos Knights"}
    # The ROM has the doors as in the original game: a tab the player has not been in has its dungeon's rooms
    assert set(tracker.maps["Eastern_Palace"].model.tiles) == {tile for tile, record in SUPERTILES.items() if record.dungeon == "Eastern_Palace"}
    assert ("Eastern Cannonball S", "Eastern Lobby Bridge N") in [(link.door, link.linked_door) for link in tracker.maps["Eastern_Palace"].model.door_links]


def test_a_race_seed_gets_its_own_map_and_nothing_more_is_read_of_it(tracker, monkeypatch):
    def read():
        raise AssertionError("read past the first reading")

    async def read_rom(*args):
        read()

    monkeypatch.setattr(tracker, "race_rom_warning", lambda: None)
    monkeypatch.setattr(sni_tracker, "read_rom", read_rom)
    tracker.cheat_wanted = True  # set before the race ROM was detected
    tile, door = door_facing("No")
    race = {**reading(tile, door["x"], door["y"]), "race": "01"}

    play(tracker, monkeypatch, [("one", race), ("two", race)], during_check_read=read)
    assert tracker.seed_hash == race["seed_hash"]
    assert tile not in tracker.maps[TAB].model.tiles


def test_the_race_rom_warning_is_not_shown_again_while_it_is_up():
    tracker = new_tracker(answers=[OK])

    async def warn_twice():
        tracker.race_rom_warning()
        tracker.race_rom_warning()
        await tracker._race_question

    asyncio.run(warn_twice())
    assert tracker.ui.asked == ["Warning - Race Rom Detected"]


def test_a_rooms_pots_are_counted_down_as_they_are_emptied(window, monkeypatch):
    tracker = window.tracker
    tile, door = door_facing("No")
    here = (tile, door["x"], door["y"])
    room = (12, 8)
    # Not its pot over a switch, which no value of Pottery makes a check
    pots = [drop for drop in DROPS[room] if drop.kind == "pot" and drop.modes]
    # With no game read, the pots that are checks go by the Seed panel's Pottery. The enemies are not counted: that
    # takes Enemy Drops
    assert tracker.drops_left(room) == []
    tracker.set_option("pottery_mode", "dungeon")
    assert tracker.drops_left(room) == pots
    # The game's own table says which pots the seed made checks of: here two of the room's, as Reduced can
    chosen = [pots[0], pots[2]]
    play(
        tracker,
        monkeypatch,
        [("in a room", reading(*here)), ("still there", reading(*here))],
        collected=[("pot", pots[0].room, pots[0].mask)],
        drop_checks=[("pot", pot.room, pot.mask) for pot in chosen],
    )
    assert tracker.drops_left(room) == [pots[2]]
    # Pottery is not what the counts go by now, and cannot be set
    assert not window.panels.controls["pottery_mode"].isEnabled()
    # A pot emptied is collected like any check, so it is kept with the map and gone with it
    assert pots[0].name in tracker.tracker_data()["collected"]
    tracker._clear_map()
    assert tracker.drops_left(room) == chosen
    # Once the game is no longer read, it goes by Pottery again
    tracker.connected = False
    assert tracker.drops_left(room) == pots and window.panels.controls["pottery_mode"].isEnabled()


def test_a_pot_over_a_switch_is_counted_only_when_the_games_table_has_it(tracker):
    # No value of Pottery makes it a check: that takes pots being shuffled as well
    tile, switch = next((tile, drop) for tile, drops in DROPS.items() for drop in drops if drop.kind == "pot" and not drop.modes)
    tracker.set_option("pottery_mode", "lottery")
    assert switch not in tracker.drops_left(tile)
    tables = {name: bytearray(size) for name, (_, size) in seed_map.DROP_CHECK_READS.items()}
    tables["pot"][switch.room * 2 : switch.room * 2 + 2] = switch.mask.to_bytes(2, "little")
    tracker.drop_checks_read(tables)
    assert tracker.drops_left(tile) == [switch]


def test_a_compass_alone_puts_the_seeds_boss_in_a_boss_room_already_on_the_map(tracker, monkeypatch):
    tracker.set_option("compass_reveals", True)
    tile, door = door_facing("No")
    here = (tile, door["x"], door["y"])
    eastern = tracker.maps["Eastern_Palace"].model
    boss_room = (8, 12)
    eastern.add_tile(boss_room, has_been_lit=True)
    eastern.set_boss(boss_room, "Mothula")  # the player's guess, and wrong
    mapped = set(eastern.tiles)
    compasses_at, compass = BITS[COMPASSES["Eastern_Palace"]]
    given, give = [], tracker.seed_map_read
    monkeypatch.setattr(tracker, "seed_map_read", lambda seed: given.append(seed) or give(seed))
    # Long enough for what is held to be read three times
    steps = [(f"reading {k}", reading(*here)) for k in range(25)]
    play(tracker, monkeypatch, steps, equipment={compasses_at: compass}, rom=a_rom(VANILLA, default_one_way_connections))

    assert eastern.bosses == {boss_room: "Armos Knights"}
    # The rooms are as the player mapped them: that takes the map
    assert set(eastern.tiles) == mapped and not eastern.revealed
    # The seed's map was handed over once: the room has had its boss
    assert len(given) == 1 and not tracker.seed_map_wanted
    # A boss room that comes onto the map later has not: here one of Ganon's Tower's, as a seed can join them
    eastern.add_tile((12, 1), has_been_lit=True)
    assert tracker.seed_map_wanted
    # Not with the box unticked
    tracker.set_option("compass_reveals", False)
    assert not tracker.seed_map_wanted


def test_a_dungeons_map_reveals_its_rooms_and_its_compass_its_boss(tracker, monkeypatch):
    def rooms_of(dungeon):
        return {tile for tile, record in SUPERTILES.items() if record.dungeon == dungeon}

    tracker.set_option("map_reveals", True)
    tracker.set_option("compass_reveals", True)
    tile, door = door_facing("No")
    here = (tile, door["x"], door["y"])
    # The player holds Eastern Palace's map and compass, and Desert Palace's map alone
    (maps_at, eastern_map), (also_maps_at, desert_map) = BITS[MAPS["Eastern_Palace"]], BITS[MAPS["Desert_Palace"]]
    compasses_at, eastern_compass = BITS[COMPASSES["Eastern_Palace"]]
    assert maps_at == also_maps_at
    held = {maps_at: eastern_map | desert_map, compasses_at: eastern_compass}
    play(tracker, monkeypatch, [("in a room", reading(*here)), ("still there", reading(*here))], equipment=held, rom=a_rom(VANILLA, default_one_way_connections))

    eastern, desert, hera = (tracker.maps[name].model for name in ("Eastern_Palace", "Desert_Palace", "Tower_of_Hera"))
    assert set(eastern.tiles) == rooms_of("Eastern_Palace") and eastern.bosses == {(8, 12): "Armos Knights"}
    # A map alone does not say which boss is where
    assert set(desert.tiles) == rooms_of("Desert_Palace") and desert.bosses == {}
    # And a dungeon with neither is as the player has mapped it
    assert set(hera.tiles) < rooms_of("Tower_of_Hera") and not hera.revealed
