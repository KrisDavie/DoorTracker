"""A randomizer spoiler log opened in place of a tracker file."""

from data.doors_data import dungeon_lobbies
from gui.Doors import spoiler
from gui.Doors.rooms import DOORS
from support import new_model


def test_a_spoiler_gives_links_entrances_and_door_types():
    seed, marks = spoiler.read(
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


def test_a_spoilers_map_is_shown_like_a_seeds_map_from_the_rom():
    seed, marks = spoiler.read(["Door Types:", "Eastern Courtyard N (Eastern Palace) Big Key Door", "TR Hub NW (Turtle Rock) Bomb Door"])
    model = new_model("Eastern_Palace")
    entrances = {name: door for name, door in seed.entrances.items() if name in dungeon_lobbies[model.tab_world]}
    model.show_seed(seed.links(decoupled=False), entrances, marks)
    # The vanilla dungeon is on the map, with the marks for its own doors and not another dungeon's
    assert DOORS["Eastern Courtyard N"].tile in model.tiles
    assert model.special_doors["Eastern Courtyard N"] == "Big Key Door"
    assert model.special_doors["Eastern Darkness S"] == "Big Key Door"
    assert "TR Hub NW" not in model.special_doors
