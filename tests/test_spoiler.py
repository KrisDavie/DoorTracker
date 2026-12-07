"""A randomizer spoiler log opened in place of a tracker file."""

from PySide6.QtWidgets import QMessageBox

from data.doors_data import dungeon_lobbies
from gui.Doors import spoiler
from gui.Doors.rooms import DOORS
from support import new_model


def read(lines):
    found = spoiler.read(lines)
    assert found is not None
    return found


def test_a_spoiler_gives_links_entrances_and_door_types():
    seed, marks = read(
        [
            "Doors:",
            "",
            "Eastern Courtyard N <=> Eastern Darkness S (Eastern Palace)",
            "Eastern Courtyard EN <=> Eastern Big Key NE (Eastern Palace)",
            "Eastern Cannonball S <=> Eastern Courtyard Ledge S (Eastern Palace)",
            "Eastern Big Key EN <=> Eastern Compass Room SW (Eastern Palace)",
            "",
            "Dungeon Lobbies:",
            "",
            "Eastern: Eastern Darkness NE",
            "",
            "Door Types:",
            "",
            "Eastern Courtyard N (Eastern Palace) Big Key Door",
            "Eastern Courtyard EN (Eastern Palace) Big Key Door",
            "Eastern Cannonball S (Eastern Palace) Key Door",
            # A type the log gives the far side of a big key door is kept, wherever its line is
            "Eastern Big Key EN (Eastern Palace) Big Key Door",
            "Eastern Compass Room SW (Eastern Palace) Trap Door",
            "TR Hub NW <-> TR Hub NE (Turtle Rock) Bomb Door",
            "",
            "Locations:",
            "",
            "Eastern Palace - Big Chest: Bow",
        ]
    )
    assert marks == {
        "Eastern Courtyard N": "Big Key Door",
        "Eastern Darkness S": "Big Key Door",  # the far side of a big key door named on one side
        "Eastern Courtyard EN": "Big Key Door",
        "Eastern Big Key NE": "Big Key Door",
        "Eastern Cannonball S": "Key Door",
        "Eastern Big Key EN": "Big Key Door",
        "Eastern Compass Room SW": "Trap Door",
        "TR Hub NW": "Bomb Door",
        "TR Hub NE": "Bomb Door",
    }
    assert (seed.leads["Eastern Courtyard EN"], seed.leads["Eastern Big Key NE"]) == ("Eastern Big Key NE", "Eastern Courtyard EN")
    # A door the log does not list keeps its vanilla link, and an entrance its vanilla door
    assert seed.leads["Eastern Courtyard WN"] == "Eastern Hint Tile EN"
    assert seed.entrances["Eastern"] == "Eastern Darkness NE"
    assert seed.entrances["Desert Back"] == "Desert Back Lobby S"


def test_a_one_way_line_in_a_coupled_log_is_a_pair_whose_far_door_is_blocked():
    # Skull Pinball WS is entry-only, so the log writes its pair one way. Its vanilla partner is linked elsewhere
    seed, _marks = read(
        [
            "Doors:",
            "Skull Map Room SE => Skull Pinball WS (Skull Woods)",
            "Skull Compass Room ES <=> Skull Pinball NE (Skull Woods)",
        ]
    )
    links = seed.links(decoupled=False)
    assert ("Skull Map Room SE", "Skull Pinball WS") in links
    assert [link for link in links if "Skull Compass Room ES" in link] == [("Skull Compass Room ES", "Skull Pinball NE")]


def test_a_one_way_line_is_not_joined_back_when_its_far_door_leads_elsewhere():
    one_way = ["Eastern Courtyard N => Eastern Darkness S (Eastern Palace)"]
    # The far door has a line of its own
    seed, _marks = read(["Doors:", *one_way, "Eastern Darkness S => Eastern Big Key NE (Eastern Palace)"])
    assert seed.leads["Eastern Darkness S"] == "Eastern Big Key NE"
    # or the log says the seed's doors are decoupled, and the far door keeps its vanilla link
    seed, _marks = read(["Decouple Doors:               Yes", "Doors:", "Eastern Courtyard EN => Eastern Darkness S (Eastern Palace)"])
    assert seed.leads["Eastern Darkness S"] == "Eastern Courtyard N"


def test_the_far_side_of_a_lone_big_key_door_inside_a_supertile_is_locked_too():
    _seed, marks = read(["Doors:", "Door Types:", "Eastern East Wing EN (Eastern Palace) Big Key Door"])
    assert marks == {"Eastern East Wing EN": "Big Key Door", "Eastern Pot Switch WN": "Big Key Door"}


def test_text_with_no_doors_section_and_a_multiworld_log_are_not_read():
    assert spoiler.read(["not a spoiler log"]) is None
    assert spoiler.read(["Door Types:", "Eastern Courtyard N (Eastern Palace) Big Key Door"]) is None
    assert spoiler.read(["Doors:", "Player 1: Eastern Courtyard N <=> Eastern Darkness S (Eastern Palace)"]) is None
    assert spoiler.read(["Doors:", "Dungeon Lobbies:", "Player 1: Eastern: Eastern Darkness NE"]) is None


def test_a_spoilers_map_is_shown_like_a_seeds_map_from_the_rom():
    seed, marks = read(
        [
            "Doors:",
            "Door Types:",
            "Eastern Courtyard N (Eastern Palace) Big Key Door",
            "TR Hub NW (Turtle Rock) Bomb Door",
        ]
    )
    model = new_model("Eastern_Palace")
    entrances = {name: door for name, door in seed.entrances.items() if name in dungeon_lobbies[model.tab_world]}
    model.show_seed(seed.links(decoupled=False), entrances, marks)
    # The vanilla dungeon is on the map, with the marks for its own doors and not another dungeon's
    assert DOORS["Eastern Courtyard N"].tile in model.tiles
    assert model.special_doors["Eastern Courtyard N"] == "Big Key Door"
    assert model.special_doors["Eastern Darkness S"] == "Big Key Door"
    assert "TR Hub NW" not in model.special_doors


def test_a_spoiler_says_which_of_the_original_trap_doors_the_seed_kept():
    seed, marks = read(["Doors:", "Door Types:", "TR Dodgers SE (Turtle Rock) Trap Door"])
    model = new_model("Turtle_Rock")
    # The log never names a boss room's trap door, so that one stays as the player has it: here, taken off
    model.remove_annotation("TR Boss SW")
    entrances = {name: door for name, door in seed.entrances.items() if name in dungeon_lobbies[model.tab_world]}
    model.show_seed(seed.links(decoupled=False), entrances, marks)
    assert {DOORS["TR Dodgers SE"].tile, DOORS["TR Pipe Ledge WS"].tile} <= set(model.tiles)
    # TR Pipe Ledge WS is a trap door in the original game too, and the log does not name it
    assert {door for door, icon in model.special_doors.items() if icon == "Trap Door"} == {"TR Dodgers SE"}


def test_opening_a_spoiler_log_shows_its_map_and_a_file_that_is_neither_changes_nothing(window, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: shown.append(args[1]))
    log = tmp_path / "spoiler.txt"
    log.write_text("Doors:\n\nEastern Courtyard N <=> Eastern Darkness S (Eastern Palace)\n\nDoor Types:\n\nEastern Courtyard N (Eastern Palace) Trap Door\n")
    assert window.load_file(str(log))
    model = window.pages["Eastern_Palace"].model
    assert shown == [] and DOORS["Eastern Courtyard N"].tile in model.tiles
    assert model.special_doors["Eastern Courtyard N"] == "Trap Door"

    window.progress.collected = {"Eastern Palace - Compass Chest"}
    before = (set(model.tiles), dict(model.special_doors), set(window.progress.collected))
    refused = {
        "broken.yaml": "Eastern_Palace:\n  door_links: [\n",
        "empty.yaml": "",
        "words.txt": "not a tracker file",
        # yaml reads these two as mappings, with no tab among their keys
        "other.yaml": "placements:\n  1: {}\n",
        "multiworld.txt": "Doors:\nPlayer 1: Eastern Courtyard N <=> Eastern Darkness S (Eastern Palace)\n",
    }
    for name, text in refused.items():
        (tmp_path / name).write_text(text)
        assert not window.load_file(str(tmp_path / name))
    assert shown == ["File not opened"] * len(refused)
    assert (set(model.tiles), dict(model.special_doors), set(window.progress.collected)) == before
