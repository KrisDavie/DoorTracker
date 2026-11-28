from typing import List, Tuple, Dict, TypedDict

from data.worlds_data import World
from gui.Doors.randomizer import doors_and_portals, dungeon_regions

# The randomizer's tables of what leads where. Each is a list of (door or passage, the door or region it leads to).
# After gui.Doors.randomizer, which makes the randomizer importable
from ALttPDoorRandomizer.DoorShuffle import (  # noqa: E402, F401
    default_door_connections,
    default_one_way_connections,
    dungeon_warps,
    falldown_pits,
    interior_doors,
    ladders,
    logical_connections,
    open_edges,
    spiral_staircases,
    straight_staircases,
)


class DoorEntry(TypedDict):
    """Where a door is in its supertile's 512x512 picture."""

    x: int
    y: int
    name: str


def add_manual_drop(source, source_eg_tile, dest_eg_tile, dest_region=None):
    if dest_region is None:
        dest_region = dict(falldown_pits)[source]
    dest = f"{dest_region} Drop Entrance"
    doors_data[source] = (source_eg_tile, "Dn", "00")
    doors_data[dest] = (dest_eg_tile, "Up", "00")
    doors_to_regions[dest] = dest_region
    regions_to_doors[dest_region].append(dest)

    if source not in [x["name"] for x in door_coordinates[(source_eg_tile % 16, source_eg_tile // 16)]]:
        print(f"WARNING: {source} not in door_coordinates")
    if dest not in [x["name"] for x in door_coordinates[(dest_eg_tile % 16, dest_eg_tile // 16)]]:
        print(f"WARNING: {dest} not in door_coordinates")


# Logical passage -> the physical door it exits through. These are the randomizer's dependent doors and their
# controllers (controller_door in Doors.py): five in Ice Palace's push block room, one in Mire's falling bridge room
out_by_door = {passage.name: door.name for door in doors_and_portals()[0] for passage in door.dependents}

# Doors only the tracker has, where a drop into a dungeon from outside lands: region -> door
DROP_ENTRANCES = {
    "Sewers Rat Path": "Sewer Drop",
    "Skull Pot Circle": "Skull Drop Entrance Top",
    "Skull Pinball": "Skull Drop Entrance Right",
    "Skull Left Drop": "Skull Drop Entrance Left",
    "Skull Back Drop": "Skull Drop Entrance Back",
}


def _read_regions() -> dict[str, list[str]]:
    """Each of the randomizer's dungeon regions' ways out, and the tracker's own doors."""
    regions = {region.name: [way.name for way in region.exits] for region in dungeon_regions()}
    ways = [way for names in regions.values() for way in names]
    assert len(ways) == len(set(ways))  # exit names are unique across regions
    for region, door in DROP_ENTRANCES.items():
        regions[region].append(door)
    return regions


regions_to_doors = _read_regions()

dark_tiles = {
    (0, 12),
    (0, 13),
    (1, 2),
    (1, 4),
    (2, 2),
    (2, 3),
    (2, 4),
    (2, 9),
    (3, 9),
    (5, 11),
    (9, 1),
    (9, 9),
    (10, 6),
    (10, 11),
    (11, 0),
}
door_coordinates: Dict[Tuple[int, int], List[DoorEntry]] = {}

door_coordinates.update(
    {
        (1, 6): [
            {
                "x": 57,
                "y": 263,
                "name": "Hyrule Castle Lobby W",
            },
            {
                "x": 453,
                "y": 264,
                "name": "Hyrule Castle Lobby E",
            },
            {
                "x": 33,
                "y": 138,
                "name": "Hyrule Castle Lobby WN",
            },
            {
                "x": 255,
                "y": 453,
                "name": "Hyrule Castle Lobby S",
            },
            {
                "x": 256,
                "y": 50,
                "name": "Hyrule Castle Lobby North Stairs",
            },
        ],
        (0, 6): [
            {
                "x": 454,
                "y": 264,
                "name": "Hyrule Castle West Lobby E",
            },
            {
                "x": 383,
                "y": 73,
                "name": "Hyrule Castle West Lobby N",
            },
            {
                "x": 477,
                "y": 136,
                "name": "Hyrule Castle West Lobby EN",
            },
            {
                "x": 383,
                "y": 478,
                "name": "Hyrule Castle West Lobby S",
            },
        ],
        (2, 6): [
            {
                "x": 58,
                "y": 264,
                "name": "Hyrule Castle East Lobby W",
            },
            {
                "x": 256,
                "y": 50,
                "name": "Hyrule Castle East Lobby N",
            },
            {
                "x": 127,
                "y": 74,
                "name": "Hyrule Castle East Lobby NW",
            },
            {
                "x": 127,
                "y": 478,
                "name": "Hyrule Castle East Lobby S",
            },
        ],
        (2, 5): [
            {
                "x": 57,
                "y": 136,
                "name": "Hyrule Castle East Hall W",
            },
            {
                "x": 257,
                "y": 478,
                "name": "Hyrule Castle East Hall S",
            },
            {
                "x": 127,
                "y": 454,
                "name": "Hyrule Castle East Hall SW",
            },
        ],
        (0, 5): [
            {
                "x": 454,
                "y": 136,
                "name": "Hyrule Castle West Hall E",
            },
            {
                "x": 383,
                "y": 454,
                "name": "Hyrule Castle West Hall S",
            },
        ],
        (1, 0): [
            {
                "x": 56,
                "y": 136,
                "name": "Hyrule Castle Back Hall W",
            },
            {
                "x": 454,
                "y": 136,
                "name": "Hyrule Castle Back Hall E",
            },
            {
                "x": 255,
                "y": 96,
                "name": "Hyrule Castle Back Hall Down Stairs",
            },
        ],
        (1, 5): [
            {
                "x": 256,
                "y": 51,
                "name": "Hyrule Castle Throne Room N",
            },
            {
                "x": 255,
                "y": 455,
                "name": "Hyrule Castle Throne Room South Stairs",
            },
        ],
        (2, 7): [
            {
                "x": 256,
                "y": 72,
                "name": "Hyrule Dungeon Map Room Up Stairs",
            },
            {
                "x": 255,
                "y": 223,
                "name": "Hyrule Dungeon Map Room Key Door S",
            },
            {
                "x": 255,
                "y": 306,
                "name": "Hyrule Dungeon North Abyss Key Door N",
            },
            {
                "x": 176,
                "y": 511,
                "name": "Hyrule Dungeon North Abyss South Edge",
            },
            {
                "x": 54,
                "y": 510,
                "name": "Hyrule Dungeon North Abyss Catwalk Edge",
            },
        ],
        (2, 8): [
            {
                "x": 176,
                "y": 2,
                "name": "Hyrule Dungeon South Abyss North Edge",
            },
            {
                "x": 2,
                "y": 404,
                "name": "Hyrule Dungeon South Abyss West Edge",
            },
            {
                "x": 53,
                "y": 2,
                "name": "Hyrule Dungeon South Abyss Catwalk North Edge",
            },
            {
                "x": 1,
                "y": 120,
                "name": "Hyrule Dungeon South Abyss Catwalk West Edge",
            },
        ],
        (1, 8): [
            {
                "x": 510,
                "y": 118,
                "name": "Hyrule Dungeon Guardroom Catwalk Edge",
            },
            {
                "x": 510,
                "y": 404,
                "name": "Hyrule Dungeon Guardroom Abyss Edge",
            },
            {
                "x": 128,
                "y": 74,
                "name": "Hyrule Dungeon Guardroom N",
            },
        ],
        (1, 7): [
            {
                "x": 127,
                "y": 451,
                "name": "Hyrule Dungeon Armory S",
            },
            {
                "x": 194,
                "y": 392,
                "name": "Hyrule Dungeon Armory ES",
            },
            {
                "x": 317,
                "y": 393,
                "name": "Hyrule Dungeon Armory Boomerang WS",
            },
            {
                "x": 128,
                "y": 306,
                "name": "Hyrule Dungeon Armory Interior Key Door N",
            },
            {
                "x": 127,
                "y": 221,
                "name": "Hyrule Dungeon Armory Interior Key Door S",
            },
            {
                "x": 168,
                "y": 74,
                "name": "Hyrule Dungeon Armory Down Stairs",
            },
        ],
        (0, 7): [
            {
                "x": 168,
                "y": 49,
                "name": "Hyrule Dungeon Staircase Up Stairs",
            },
            {
                "x": 88,
                "y": 49,
                "name": "Hyrule Dungeon Staircase Down Stairs",
            },
        ],
        (0, 8): [
            {
                "x": 89,
                "y": 48,
                "name": "Hyrule Dungeon Cellblock Up Stairs",
            }
        ],
        (1, 4): [
            {
                "x": 256,
                "y": 479,
                "name": "Sewers Behind Tapestry S",
            },
            {
                "x": 432,
                "y": 50,
                "name": "Sewers Behind Tapestry Down Stairs",
            },
        ],
        (2, 4): [
            {
                "x": 432,
                "y": 48,
                "name": "Sewers Rope Room Up Stairs",
            },
            {
                "x": 255,
                "y": 49,
                "name": "Sewers Rope Room North Stairs",
            },
        ],
        (2, 3): [
            {
                "x": 256,
                "y": 480,
                "name": "Sewers Dark Cross South Stairs",
            },
            {
                "x": 255,
                "y": 49,
                "name": "Sewers Dark Cross Key Door N",
            },
        ],
        (2, 2): [
            {
                "x": 255,
                "y": 479,
                "name": "Sewers Water S",
            },
            {"x": 33, "y": 392, "name": "Sewers Water W"},
        ],
        (1, 2): [
            {
                "x": 255,
                "y": 204,
                "name": "Sewers Key Rat S",
            },
            {
                "x": 384,
                "y": 51,
                "name": "Sewers Key Rat NE",
            },
            {
                "x": 255,
                "y": 302,
                "name": "Sewers Dark Aquabats N",
            },
            {
                "x": 477,
                "y": 392,
                "name": "Sewers Dark Aquabats ES",
            },
        ],
        (1, 1): [
            {
                "x": 383,
                "y": 478,
                "name": "Sewers Secret Room Key Door S",
            },
            {
                "x": 291,
                "y": 393,
                "name": "Sewers Rat Path WS",
            },
            {
                "x": 289,
                "y": 137,
                "name": "Sewers Rat Path WN",
            },
            {"x": 402, "y": 286, "name": "Sewer Drop"},
            {
                "x": 222,
                "y": 395,
                "name": "Sewers Secret Room ES",
            },
            {
                "x": 221,
                "y": 136,
                "name": "Sewers Secret Room EN",
            },
            {
                "x": 383,
                "y": 49,
                "name": "Sewers Secret Room Up Stairs",
            },
        ],
        (2, 0): [
            {
                "x": 383,
                "y": 75,
                "name": "Sewers Pull Switch Down Stairs",
            },
            {
                "x": 253,
                "y": 195,
                "name": "Sewers Yet More Rats S",
            },
            {
                "x": 256,
                "y": 327,
                "name": "Sewers Pull Switch N",
            },
            {
                "x": 256,
                "y": 455,
                "name": "Sewers Pull Switch S",
            },
        ],
        (2, 1): [
            {"x": 255, "y": 74, "name": "Sanctuary N"},
            {
                "x": 256,
                "y": 204,
                "name": "Sanctuary Mirror Route",
            },
            {"x": 256, "y": 454, "name": "Sanctuary S"},
        ],
        (9, 12): [
            {
                "x": 255,
                "y": 483,
                "name": "Eastern Lobby S",
            },
            {
                "x": 256,
                "y": 304,
                "name": "Eastern Lobby N",
            },
            {
                "x": 256,
                "y": 224,
                "name": "Eastern Lobby Bridge S",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Eastern Lobby NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Eastern Lobby Left Ledge SW",
            },
            {
                "x": 384,
                "y": 306,
                "name": "Eastern Lobby NE",
            },
            {
                "x": 383,
                "y": 223,
                "name": "Eastern Lobby Right Ledge SE",
            },
            {
                "x": 256,
                "y": 50,
                "name": "Eastern Lobby Bridge N",
            },
        ],
        (9, 11): [
            {
                "x": 255,
                "y": 479,
                "name": "Eastern Cannonball S",
            },
            {
                "x": 255,
                "y": 49,
                "name": "Eastern Cannonball N",
            },
            {
                "x": 33,
                "y": 136,
                "name": "Eastern Cannonball Ledge WN",
            },
            {
                "x": 477,
                "y": 135,
                "name": "Eastern Cannonball Ledge Key Door EN",
            },
        ],
        (9, 10): [
            {
                "x": 256,
                "y": 478,
                "name": "Eastern Courtyard Ledge S",
            },
            {
                "x": 31,
                "y": 263,
                "name": "Eastern Courtyard Ledge W",
            },
            {
                "x": 478,
                "y": 264,
                "name": "Eastern Courtyard Ledge E",
            },
            {
                "x": 57,
                "y": 136,
                "name": "Eastern Courtyard WN",
            },
            {
                "x": 454,
                "y": 136,
                "name": "Eastern Courtyard EN",
            },
            {
                "x": 255,
                "y": 51,
                "name": "Eastern Courtyard N",
            },
        ],
        (10, 10): [
            {
                "x": 33,
                "y": 266,
                "name": "Eastern East Wing W",
            },
            {
                "x": 221,
                "y": 137,
                "name": "Eastern East Wing EN",
            },
            {
                "x": 290,
                "y": 136,
                "name": "Eastern Pot Switch WN",
            },
            {
                "x": 222,
                "y": 392,
                "name": "Eastern East Wing ES",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Eastern Map Balcony WS",
            },
            {
                "x": 383,
                "y": 223,
                "name": "Eastern Pot Switch SE",
            },
            {
                "x": 384,
                "y": 304,
                "name": "Eastern Map Room NE",
            },
            {
                "x": 57,
                "y": 137,
                "name": "Eastern Map Valley WN",
            },
            {
                "x": 127,
                "y": 479,
                "name": "Eastern Map Valley SW",
            },
        ],
        (8, 10): [
            {
                "x": 477,
                "y": 265,
                "name": "Eastern West Wing E",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Eastern West Wing WS",
            },
            {
                "x": 220,
                "y": 394,
                "name": "Eastern Stalfos Spawn ES",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Eastern Stalfos Spawn NW",
            },
            {
                "x": 128,
                "y": 224,
                "name": "Eastern Compass Room SW",
            },
            {
                "x": 193,
                "y": 137,
                "name": "Eastern Compass Room EN",
            },
            {
                "x": 313,
                "y": 136,
                "name": "Eastern Hint Tile WN",
            },
            {
                "x": 454,
                "y": 135,
                "name": "Eastern Hint Tile EN",
            },
            {
                "x": 384,
                "y": 477,
                "name": "Eastern Hint Tile Blocked Path SE",
            },
        ],
        (10, 11): [
            {
                "x": 127,
                "y": 50,
                "name": "Eastern Dark Square NW",
            },
            {
                "x": 35,
                "y": 136,
                "name": "Eastern Dark Square Key Door WN",
            },
            {
                "x": 220,
                "y": 137,
                "name": "Eastern Dark Square EN",
            },
            {
                "x": 291,
                "y": 136,
                "name": "Eastern Dark Pots WN",
            },
        ],
        (8, 11): [
            {
                "x": 479,
                "y": 135,
                "name": "Eastern Big Key EN",
            },
            {
                "x": 383,
                "y": 51,
                "name": "Eastern Big Key NE",
            },
        ],
        (9, 9): [
            {
                "x": 255,
                "y": 479,
                "name": "Eastern Darkness S",
            },
            {
                "x": 385,
                "y": 306,
                "name": "Eastern Darkness NE",
            },
            {
                "x": 384,
                "y": 223,
                "name": "Eastern Rupees SE",
            },
            {
                "x": 128,
                "y": 304,
                "name": "Eastern Darkness Up Stairs",
            },
        ],
        (10, 13): [
            {
                "x": 127,
                "y": 305,
                "name": "Eastern Attic Start Down Stairs",
            },
            {
                "x": 32,
                "y": 392,
                "name": "Eastern Attic Start WS",
            },
        ],
        (9, 13): [
            {
                "x": 478,
                "y": 392,
                "name": "Eastern False Switches ES",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Eastern False Switches WS",
            },
            {
                "x": 221,
                "y": 394,
                "name": "Eastern Cannonball Hell ES",
            },
            {
                "x": 33,
                "y": 392,
                "name": "Eastern Cannonball Hell WS",
            },
        ],
        (8, 13): [
            {
                "x": 479,
                "y": 393,
                "name": "Eastern Single Eyegore ES",
            },
            {
                "x": 383,
                "y": 305,
                "name": "Eastern Single Eyegore NE",
            },
            {
                "x": 383,
                "y": 222,
                "name": "Eastern Duo Eyegores SE",
            },
            {
                "x": 383,
                "y": 48,
                "name": "Eastern Duo Eyegores NE",
            },
        ],
        (8, 12): [
            {
                "x": 384,
                "y": 479,
                "name": "Eastern Boss SE",
            }
        ],
        (4, 8): [
            {
                "x": 255,
                "y": 479,
                "name": "Desert Main Lobby S",
            },
            {
                "x": 64,
                "y": 2,
                "name": "Desert Main Lobby NW Edge",
            },
            {
                "x": 254,
                "y": 3,
                "name": "Desert Main Lobby N Edge",
            },
            {
                "x": 448,
                "y": 2,
                "name": "Desert Main Lobby NE Edge",
            },
            {
                "x": 510,
                "y": 144,
                "name": "Desert Main Lobby E Edge",
            },
        ],
        (4, 7): [
            {
                "x": 255,
                "y": 509,
                "name": "Desert Dead End Edge",
            },
            {
                "x": 447,
                "y": 508,
                "name": "Desert North Hall SE Edge",
            },
            {
                "x": 62,
                "y": 509,
                "name": "Desert North Hall SW Edge",
            },
            {
                "x": 2,
                "y": 336,
                "name": "Desert North Hall W Edge",
            },
            {
                "x": 511,
                "y": 337,
                "name": "Desert North Hall E Edge",
            },
            {
                "x": 127,
                "y": 305,
                "name": "Desert North Hall NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Desert Map SW",
            },
            {
                "x": 383,
                "y": 305,
                "name": "Desert North Hall NE",
            },
            {
                "x": 384,
                "y": 222,
                "name": "Desert Map SE",
            },
        ],
        (5, 8): [
            {
                "x": 2,
                "y": 177,
                "name": "Desert East Wing W Edge",
            },
            {
                "x": 129,
                "y": 2,
                "name": "Desert East Wing N Edge",
            },
            {
                "x": 384,
                "y": 481,
                "name": "Desert East Lobby S",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Desert East Lobby WS",
            },
            {
                "x": 222,
                "y": 393,
                "name": "Desert East Wing ES",
            },
            {
                "x": 222,
                "y": 135,
                "name": "Desert East Wing Key Door EN",
            },
            {
                "x": 290,
                "y": 136,
                "name": "Desert Compass Key Door WN",
            },
            {
                "x": 383,
                "y": 50,
                "name": "Desert Compass NE",
            },
        ],
        (5, 7): [
            {
                "x": 384,
                "y": 479,
                "name": "Desert Cannonball S",
            },
            {
                "x": 128,
                "y": 510,
                "name": "Desert Arrow Pot Corner S Edge",
            },
            {
                "x": 2,
                "y": 337,
                "name": "Desert Arrow Pot Corner W Edge",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Desert Arrow Pot Corner NW",
            },
            {
                "x": 127,
                "y": 223,
                "name": "Desert Trap Room SW",
            },
        ],
        (3, 7): [
            {
                "x": 449,
                "y": 510,
                "name": "Desert Sandworm Corner S Edge",
            },
            {
                "x": 511,
                "y": 336,
                "name": "Desert Sandworm Corner E Edge",
            },
            {
                "x": 383,
                "y": 305,
                "name": "Desert Sandworm Corner NE",
            },
            {
                "x": 383,
                "y": 222,
                "name": "Desert Bonk Torch SE",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Desert Sandworm Corner WS",
            },
            {
                "x": 223,
                "y": 392,
                "name": "Desert Circle of Pots ES",
            },
            {
                "x": 127,
                "y": 304,
                "name": "Desert Circle of Pots NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Desert Big Chest SW",
            },
        ],
        (3, 8): [
            {
                "x": 449,
                "y": 3,
                "name": "Desert West Wing N Edge",
            },
            {
                "x": 289,
                "y": 392,
                "name": "Desert West Wing WS",
            },
            {
                "x": 127,
                "y": 483,
                "name": "Desert West S",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Desert West Lobby ES",
            },
            {
                "x": 127,
                "y": 304,
                "name": "Desert West Lobby NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Desert Fairy Fountain SW",
            },
        ],
        (3, 6): [
            {
                "x": 127,
                "y": 481,
                "name": "Desert Back Lobby S",
            },
            {
                "x": 127,
                "y": 304,
                "name": "Desert Back Lobby NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Desert Tiles 1 SW",
            },
            {
                "x": 128,
                "y": 50,
                "name": "Desert Tiles 1 Up Stairs",
            },
        ],
        (3, 5): [
            {
                "x": 127,
                "y": 48,
                "name": "Desert Bridge Down Stairs",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Desert Bridge SW",
            },
            {
                "x": 128,
                "y": 304,
                "name": "Desert Four Statues NW",
            },
            {
                "x": 223,
                "y": 392,
                "name": "Desert Four Statues ES",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Desert Beamos Hall WS",
            },
            {
                "x": 383,
                "y": 50,
                "name": "Desert Beamos Hall NE",
            },
        ],
        (3, 4): [
            {
                "x": 383,
                "y": 479,
                "name": "Desert Tiles 2 SE",
            },
            {
                "x": 383,
                "y": 306,
                "name": "Desert Tiles 2 NE",
            },
            {
                "x": 384,
                "y": 222,
                "name": "Desert Wall Slide SE",
            },
            {
                "x": 77,
                "y": 49,
                "name": "Desert Wall Slide NW",
            },
        ],
        (3, 3): [
            {
                "x": 127,
                "y": 479,
                "name": "Desert Boss SW",
            }
        ],
        (7, 7): [
            {"x": 255, "y": 454, "name": "Hera Lobby S"},
            {
                "x": 143,
                "y": 345,
                "name": "Hera Lobby Down Stairs",
            },
            {
                "x": 127,
                "y": 74,
                "name": "Hera Lobby Key Stairs",
            },
            {
                "x": 367,
                "y": 344,
                "name": "Hera Lobby Up Stairs",
            },
        ],
        (7, 8): [
            {
                "x": 143,
                "y": 320,
                "name": "Hera Basement Cage Up Stairs",
            },
            {
                "x": 128,
                "y": 48,
                "name": "Hera Tile Room Up Stairs",
            },
            {
                "x": 223,
                "y": 137,
                "name": "Hera Tile Room EN",
            },
            {
                "x": 289,
                "y": 137,
                "name": "Hera Tridorm WN",
            },
            {
                "x": 384,
                "y": 222,
                "name": "Hera Tridorm SE",
            },
            {
                "x": 383,
                "y": 305,
                "name": "Hera Torches NE",
            },
        ],
        (1, 3): [
            {
                "x": 367,
                "y": 321,
                "name": "Hera Beetles Down Stairs",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Hera Beetles WS",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Hera Startile Corner ES",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Hera Startile Corner NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Hera Startile Wide SW",
            },
            {
                "x": 447,
                "y": 129,
                "name": "Hera Startile Wide Up Stairs",
            },
        ],
        (7, 2): [
            {
                "x": 446,
                "y": 129,
                "name": "Hera 4F Down Stairs",
            },
            {
                "x": 63,
                "y": 129,
                "name": "Hera 4F Up Stairs",
            },
        ],
        (7, 1): [
            {
                "x": 63,
                "y": 129,
                "name": "Hera 5F Down Stairs",
            },
            {
                "x": 431,
                "y": 129,
                "name": "Hera 5F Up Stairs",
            },
        ],
        (7, 0): [
            {
                "x": 431,
                "y": 129,
                "name": "Hera Boss Down Stairs",
            }
        ],
        (0, 14): [
            {
                "x": 127,
                "y": 482,
                "name": "Tower Lobby S",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Tower Lobby NW",
            },
            {
                "x": 128,
                "y": 224,
                "name": "Tower Gold Knights SW",
            },
            {
                "x": 223,
                "y": 135,
                "name": "Tower Gold Knights EN",
            },
            {
                "x": 289,
                "y": 136,
                "name": "Tower Room 03 WN",
            },
            {
                "x": 383,
                "y": 50,
                "name": "Tower Room 03 Up Stairs",
            },
        ],
        (0, 13): [
            {
                "x": 383,
                "y": 50,
                "name": "Tower Lone Statue Down Stairs",
            },
            {
                "x": 290,
                "y": 136,
                "name": "Tower Lone Statue WN",
            },
            {
                "x": 219,
                "y": 136,
                "name": "Tower Dark Maze EN",
            },
            {
                "x": 222,
                "y": 392,
                "name": "Tower Dark Maze ES",
            },
            {
                "x": 289,
                "y": 392,
                "name": "Tower Dark Chargers WS",
            },
            {
                "x": 416,
                "y": 306,
                "name": "Tower Dark Chargers Up Stairs",
            },
        ],
        (0, 12): [
            {
                "x": 415,
                "y": 307,
                "name": "Tower Dual Statues Down Stairs",
            },
            {
                "x": 290,
                "y": 393,
                "name": "Tower Dual Statues WS",
            },
            {
                "x": 219,
                "y": 393,
                "name": "Tower Dark Pits ES",
            },
            {
                "x": 220,
                "y": 137,
                "name": "Tower Dark Pits EN",
            },
            {
                "x": 288,
                "y": 136,
                "name": "Tower Dark Archers WN",
            },
            {
                "x": 384,
                "y": 50,
                "name": "Tower Dark Archers Up Stairs",
            },
        ],
        (0, 11): [
            {
                "x": 383,
                "y": 49,
                "name": "Tower Red Spears Down Stairs",
            },
            {
                "x": 287,
                "y": 136,
                "name": "Tower Red Spears WN",
            },
            {
                "x": 221,
                "y": 136,
                "name": "Tower Red Guards EN",
            },
            {
                "x": 127,
                "y": 224,
                "name": "Tower Red Guards SW",
            },
            {
                "x": 128,
                "y": 304,
                "name": "Tower Circle of Pots NW",
            },
            {
                "x": 222,
                "y": 392,
                "name": "Tower Circle of Pots ES",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Tower Pacifist Run WS",
            },
            {
                "x": 415,
                "y": 305,
                "name": "Tower Pacifist Run Up Stairs",
            },
        ],
        (0, 4): [
            {
                "x": 415,
                "y": 329,
                "name": "Tower Push Statue Down Stairs",
            },
            {
                "x": 313,
                "y": 392,
                "name": "Tower Push Statue WS",
            },
            {
                "x": 193,
                "y": 394,
                "name": "Tower Catwalk ES",
            },
            {
                "x": 128,
                "y": 48,
                "name": "Tower Catwalk North Stairs",
            },
        ],
        (0, 3): [
            {
                "x": 127,
                "y": 480,
                "name": "Tower Antechamber South Stairs",
            },
            {
                "x": 129,
                "y": 306,
                "name": "Tower Antechamber NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Tower Altar SW",
            },
            {
                "x": 127,
                "y": 50,
                "name": "Tower Altar NW",
            },
        ],
        (0, 2): [
            {
                "x": 128,
                "y": 480,
                "name": "Tower Agahnim 1 SW",
            }
        ],
        (10, 4): [
            {"x": 256, "y": 480, "name": "PoD Lobby S"},
            {"x": 255, "y": 306, "name": "PoD Lobby N"},
            {"x": 127, "y": 305, "name": "PoD Lobby NW"},
            {"x": 384, "y": 304, "name": "PoD Lobby NE"},
            {
                "x": 127,
                "y": 223,
                "name": "PoD Left Cage SW",
            },
            {
                "x": 255,
                "y": 220,
                "name": "PoD Middle Cage S",
            },
            {
                "x": 384,
                "y": 221,
                "name": "PoD Middle Cage SE",
            },
            {
                "x": 127,
                "y": 49,
                "name": "PoD Left Cage Down Stairs",
            },
            {
                "x": 383,
                "y": 50,
                "name": "PoD Middle Cage Down Stairs",
            },
            {
                "x": 255,
                "y": 50,
                "name": "PoD Middle Cage N",
            },
        ],
        (9, 0): [
            {
                "x": 128,
                "y": 49,
                "name": "PoD Shooter Room Up Stairs",
            },
            {
                "x": 384,
                "y": 49,
                "name": "PoD Warp Room Up Stairs",
            },
        ],
        (10, 3): [
            {
                "x": 256,
                "y": 478,
                "name": "PoD Pit Room S",
            },
            {
                "x": 127,
                "y": 49,
                "name": "PoD Pit Room NW",
            },
            {
                "x": 383,
                "y": 50,
                "name": "PoD Pit Room NE",
            },
            {
                "x": 255,
                "y": 50,
                "name": "PoD Big Key Landing Down Stairs",
            },
            {
                "x": 130,
                "y": 202,
                "name": "PoD Pit Room Bomb Hole",
            },
            {
                "x": 385,
                "y": 226,
                "name": "PoD Pit Room Freefall",
            },
        ],
        (10, 0): [
            {
                "x": 255,
                "y": 50,
                "name": "PoD Basement Ledge Up Stairs",
            },
            {
                "x": 130,
                "y": 202,
                "name": "PoD Basement Ledge Drop Entrance",
            },
            {
                "x": 385,
                "y": 226,
                "name": "PoD Stalfos Basement Drop Entrance",
            },
        ],
        (10, 2): [
            {
                "x": 127,
                "y": 479,
                "name": "PoD Arena Main SW",
            },
            {
                "x": 384,
                "y": 478,
                "name": "PoD Arena Bridge SE",
            },
            {
                "x": 127,
                "y": 50,
                "name": "PoD Arena Main NW",
            },
            {
                "x": 384,
                "y": 49,
                "name": "PoD Arena Main NE",
            },
            {
                "x": 455,
                "y": 264,
                "name": "PoD Arena Crystals E",
            },
            {
                "x": 474,
                "y": 392,
                "name": "PoD Arena Ledge ES",
            },
        ],
        (11, 2): [
            {
                "x": 57,
                "y": 265,
                "name": "PoD Sexy Statue W",
            },
            {
                "x": 127,
                "y": 48,
                "name": "PoD Sexy Statue NW",
            },
            {
                "x": 38,
                "y": 392,
                "name": "PoD Map Balcony WS",
            },
            {
                "x": 128,
                "y": 479,
                "name": "PoD Map Balcony South Stairs",
            },
            {
                "x": 223,
                "y": 392,
                "name": "PoD Map Balcony ES",
            },
            {
                "x": 289,
                "y": 392,
                "name": "PoD Fairy Pool WS",
            },
        ],
        (11, 3): [
            {
                "x": 127,
                "y": 48,
                "name": "PoD Conveyor North Stairs",
            },
            {
                "x": 127,
                "y": 480,
                "name": "PoD Conveyor SW",
            },
        ],
        (11, 4): [
            {
                "x": 127,
                "y": 48,
                "name": "PoD Mimics 1 NW",
            },
            {
                "x": 128,
                "y": 219,
                "name": "PoD Mimics 1 SW",
            },
            {
                "x": 127,
                "y": 305,
                "name": "PoD Jelly Hall NW",
            },
            {
                "x": 384,
                "y": 307,
                "name": "PoD Jelly Hall NE",
            },
            {
                "x": 384,
                "y": 221,
                "name": "PoD Warp Hint SE",
            },
        ],
        (10, 1): [
            {
                "x": 127,
                "y": 478,
                "name": "PoD Falling Bridge SW",
            },
            {
                "x": 34,
                "y": 136,
                "name": "PoD Falling Bridge WN",
            },
            {
                "x": 222,
                "y": 136,
                "name": "PoD Falling Bridge EN",
            },
            {
                "x": 37,
                "y": 264,
                "name": "PoD Big Chest Balcony W",
            },
            {
                "x": 289,
                "y": 135,
                "name": "PoD Compass Room WN",
            },
            {
                "x": 383,
                "y": 221,
                "name": "PoD Compass Room SE",
            },
            {
                "x": 384,
                "y": 306,
                "name": "PoD Harmless Hellway NE",
            },
            {
                "x": 383,
                "y": 478,
                "name": "PoD Harmless Hellway SE",
            },
            {
                "x": 335,
                "y": 50,
                "name": "PoD Compass Room W Down Stairs",
            },
            {
                "x": 430,
                "y": 51,
                "name": "PoD Compass Room E Down Stairs",
            },
        ],
        (9, 1): [
            {
                "x": 477,
                "y": 136,
                "name": "PoD Dark Maze EN",
            },
            {
                "x": 474,
                "y": 264,
                "name": "PoD Dark Maze E",
            },
        ],
        (10, 6): [
            {
                "x": 335,
                "y": 51,
                "name": "PoD Dark Basement W Up Stairs",
            },
            {
                "x": 432,
                "y": 49,
                "name": "PoD Dark Basement E Up Stairs",
            },
            {
                "x": 383,
                "y": 51,
                "name": "PoD Dark Alley NE",
            },
        ],
        (11, 1): [
            {
                "x": 127,
                "y": 477,
                "name": "PoD Mimics 2 SW",
            },
            {
                "x": 128,
                "y": 304,
                "name": "PoD Mimics 2 NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "PoD Bow Statue SW",
            },
            {
                "x": 394,
                "y": 93,
                "name": "PoD Bow Statue Down Ladder",
            },
        ],
        (11, 0): [
            {
                "x": 408,
                "y": 106,
                "name": "PoD Dark Pegs Up Ladder",
            },
            {
                "x": 289,
                "y": 135,
                "name": "PoD Dark Pegs WN",
            },
            {
                "x": 127,
                "y": 222,
                "name": "PoD Lonely Turtle SW",
            },
            {
                "x": 220,
                "y": 135,
                "name": "PoD Lonely Turtle EN",
            },
            {
                "x": 223,
                "y": 392,
                "name": "PoD Turtle Party ES",
            },
            {
                "x": 127,
                "y": 304,
                "name": "PoD Turtle Party NW",
            },
            {
                "x": 289,
                "y": 391,
                "name": "PoD Callback WS",
            },
        ],
        (10, 5): [{"x": 383, "y": 479, "name": "PoD Boss SE"}],
        (8, 2): [
            {
                "x": 256,
                "y": 479,
                "name": "Swamp Lobby S",
            },
            {
                "x": 127,
                "y": 50,
                "name": "Swamp Entrance Down Stairs",
            },
        ],
        (8, 3): [
            {
                "x": 127,
                "y": 49,
                "name": "Swamp Pot Row Up Stairs",
            },
            {
                "x": 36,
                "y": 136,
                "name": "Swamp Pot Row WN",
            },
            {
                "x": 35,
                "y": 391,
                "name": "Swamp Pot Row WS",
            },
        ],
        (7, 3): [
            {
                "x": 476,
                "y": 137,
                "name": "Swamp Map Ledge EN",
            },
            {
                "x": 477,
                "y": 392,
                "name": "Swamp Trench 1 Approach ES",
            },
            {
                "x": 254,
                "y": 325,
                "name": "Swamp Trench 1 Nexus N",
            },
            {
                "x": 255,
                "y": 198,
                "name": "Swamp Trench 1 Alcove S",
            },
            {
                "x": 128,
                "y": 306,
                "name": "Swamp Trench 1 Key Ledge NW",
            },
            {
                "x": 33,
                "y": 392,
                "name": "Swamp Trench 1 Departure WS",
            },
            {
                "x": 127,
                "y": 221,
                "name": "Swamp Hammer Switch SW",
            },
            {
                "x": 36,
                "y": 135,
                "name": "Swamp Hammer Switch WN",
            },
        ],
        (6, 3): [
            {"x": 478, "y": 392, "name": "Swamp Hub ES"},
            {"x": 255, "y": 454, "name": "Swamp Hub S"},
            {"x": 33, "y": 392, "name": "Swamp Hub WS"},
            {"x": 35, "y": 135, "name": "Swamp Hub WN"},
            {
                "x": 474,
                "y": 136,
                "name": "Swamp Hub Dead Ledge EN",
            },
            {
                "x": 255,
                "y": 50,
                "name": "Swamp Hub North Ledge N",
            },
        ],
        (6, 4): [
            {
                "x": 256,
                "y": 72,
                "name": "Swamp Donut Top N",
            },
            {
                "x": 383,
                "y": 199,
                "name": "Swamp Donut Top SE",
            },
            {
                "x": 384,
                "y": 329,
                "name": "Swamp Donut Bottom NE",
            },
            {
                "x": 127,
                "y": 328,
                "name": "Swamp Donut Bottom NW",
            },
            {
                "x": 127,
                "y": 198,
                "name": "Swamp Compass Donut SW",
            },
        ],
        (5, 3): [
            {
                "x": 477,
                "y": 136,
                "name": "Swamp Crystal Switch EN",
            },
            {
                "x": 383,
                "y": 221,
                "name": "Swamp Crystal Switch SE",
            },
            {
                "x": 382,
                "y": 303,
                "name": "Swamp Shortcut NE",
            },
            {
                "x": 480,
                "y": 392,
                "name": "Swamp Trench 2 Pots ES",
            },
            {
                "x": 256,
                "y": 327,
                "name": "Swamp Trench 2 Blocks N",
            },
            {
                "x": 256,
                "y": 200,
                "name": "Swamp Trench 2 Alcove S",
            },
            {
                "x": 32,
                "y": 391,
                "name": "Swamp Trench 2 Departure WS",
            },
            {
                "x": 34,
                "y": 135,
                "name": "Swamp Big Key Ledge WN",
            },
        ],
        (4, 3): [
            {
                "x": 477,
                "y": 392,
                "name": "Swamp West Shallows ES",
            },
            {
                "x": 128,
                "y": 304,
                "name": "Swamp West Block Path Up Stairs",
            },
            {
                "x": 478,
                "y": 136,
                "name": "Swamp Barrier EN",
            },
            {
                "x": 136,
                "y": 136,
                "name": "Swamp West Ledge Drop Entrance",
            },
            {
                "x": 348,
                "y": 136,
                "name": "Swamp Barrier Ledge Drop Entrance",
            },
        ],
        (4, 5): [
            {
                "x": 126,
                "y": 305,
                "name": "Swamp Attic Down Stairs",
            },
            {
                "x": 136,
                "y": 136,
                "name": "Swamp Attic Left Pit",
            },
            {
                "x": 348,
                "y": 136,
                "name": "Swamp Attic Right Pit",
            },
        ],
        (6, 2): [
            {
                "x": 256,
                "y": 478,
                "name": "Swamp Push Statue S",
            },
            {
                "x": 127,
                "y": 304,
                "name": "Swamp Push Statue NW",
            },
            {
                "x": 383,
                "y": 304,
                "name": "Swamp Push Statue NE",
            },
            {
                "x": 447,
                "y": 304,
                "name": "Swamp Push Statue Down Stairs",
            },
            {
                "x": 128,
                "y": 223,
                "name": "Swamp Shooters SW",
            },
            {
                "x": 222,
                "y": 136,
                "name": "Swamp Shooters EN",
            },
            {
                "x": 290,
                "y": 135,
                "name": "Swamp Left Elbow WN",
            },
            {
                "x": 319,
                "y": 48,
                "name": "Swamp Left Elbow Down Stairs",
            },
            {
                "x": 383,
                "y": 223,
                "name": "Swamp Right Elbow SE",
            },
            {
                "x": 430,
                "y": 48,
                "name": "Swamp Right Elbow Down Stairs",
            },
        ],
        (6, 7): [
            {
                "x": 319,
                "y": 48,
                "name": "Swamp Drain Left Up Stairs",
            },
            {
                "x": 309,
                "y": 135,
                "name": "Swamp Drain WN",
            },
            {
                "x": 432,
                "y": 48,
                "name": "Swamp Drain Right Up Stairs",
            },
            {
                "x": 447,
                "y": 305,
                "name": "Swamp Flooded Room Up Stairs",
            },
            {
                "x": 311,
                "y": 391,
                "name": "Swamp Flooded Room WS",
            },
            {
                "x": 128,
                "y": 70,
                "name": "Swamp Basement Shallows NW",
            },
            {
                "x": 199,
                "y": 136,
                "name": "Swamp Basement Shallows EN",
            },
            {
                "x": 198,
                "y": 391,
                "name": "Swamp Basement Shallows ES",
            },
        ],
        (6, 6): [
            {
                "x": 127,
                "y": 454,
                "name": "Swamp Waterfall Room SW",
            },
            {
                "x": 127,
                "y": 328,
                "name": "Swamp Waterfall Room NW",
            },
            {
                "x": 384,
                "y": 330,
                "name": "Swamp Waterfall Room NE",
            },
            {
                "x": 127,
                "y": 193,
                "name": "Swamp Refill SW",
            },
            {
                "x": 383,
                "y": 197,
                "name": "Swamp Behind Waterfall SE",
            },
            {
                "x": 384,
                "y": 49,
                "name": "Swamp Behind Waterfall Up Stairs",
            },
        ],
        (6, 1): [
            {
                "x": 383,
                "y": 48,
                "name": "Swamp C Down Stairs",
            },
            {"x": 383, "y": 222, "name": "Swamp C SE"},
            {
                "x": 384,
                "y": 305,
                "name": "Swamp Waterway NE",
            },
            {
                "x": 257,
                "y": 309,
                "name": "Swamp Waterway N",
            },
            {
                "x": 127,
                "y": 307,
                "name": "Swamp Waterway NW",
            },
            {"x": 256, "y": 221, "name": "Swamp I S"},
            {"x": 127, "y": 222, "name": "Swamp T SW"},
            {"x": 127, "y": 49, "name": "Swamp T NW"},
        ],
        (6, 0): [{"x": 127, "y": 479, "name": "Swamp Boss SW"}],
        (8, 5): [
            {
                "x": 127,
                "y": 480,
                "name": "Skull 1 Lobby S",
            },
            {
                "x": 33,
                "y": 391,
                "name": "Skull 1 Lobby WS",
            },
            {
                "x": 221,
                "y": 391,
                "name": "Skull 1 Lobby ES",
            },
            {
                "x": 289,
                "y": 391,
                "name": "Skull Map Room WS",
            },
            {
                "x": 383,
                "y": 478,
                "name": "Skull Map Room SE",
            },
            {
                "x": 291,
                "y": 135,
                "name": "Skull Pot Circle WN",
            },
            {
                "x": 410,
                "y": 118,
                "name": "Skull Drop Entrance Top",
            },
            {
                "x": 219,
                "y": 135,
                "name": "Skull Pull Switch EN",
            },
            {
                "x": 128,
                "y": 250,
                "name": "Skull Pull Switch S",
            },
            {
                "x": 127,
                "y": 264,
                "name": "Skull Big Chest N",
            },
        ],
        (8, 6): [
            {
                "x": 383,
                "y": 50,
                "name": "Skull Pinball NE",
            },
            {
                "x": 31,
                "y": 392,
                "name": "Skull Pinball WS",
            },
            {
                "x": 218,
                "y": 286,
                "name": "Skull Drop Entrance Right",
            },
        ],
        (7, 6): [
            {
                "x": 383,
                "y": 49,
                "name": "Skull Compass Room NE",
            },
            {
                "x": 477,
                "y": 392,
                "name": "Skull Compass Room ES",
            },
            {
                "x": 221,
                "y": 391,
                "name": "Skull Left Drop ES",
            },
            {
                "x": 127,
                "y": 124,
                "name": "Skull Drop Entrance Left",
            },
            {
                "x": 289,
                "y": 392,
                "name": "Skull Compass Room WS",
            },
        ],
        (7, 5): [
            {
                "x": 478,
                "y": 392,
                "name": "Skull Pot Prison ES",
            },
            {
                "x": 383,
                "y": 479,
                "name": "Skull Pot Prison SE",
            },
            {
                "x": 128,
                "y": 479,
                "name": "Skull 2 East Lobby SW",
            },
            {
                "x": 33,
                "y": 392,
                "name": "Skull 2 East Lobby WS",
            },
            {
                "x": 127,
                "y": 304,
                "name": "Skull 2 East Lobby NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Skull Big Key SW",
            },
            {
                "x": 221,
                "y": 137,
                "name": "Skull Big Key EN",
            },
            {
                "x": 291,
                "y": 136,
                "name": "Skull Lone Pot WN",
            },
        ],
        (6, 5): [
            {
                "x": 477,
                "y": 393,
                "name": "Skull Small Hall ES",
            },
            {
                "x": 290,
                "y": 392,
                "name": "Skull Small Hall WS",
            },
            {
                "x": 378,
                "y": 156,
                "name": "Skull Drop Entrance Back",
            },
            {
                "x": 128,
                "y": 480,
                "name": "Skull 2 West Lobby S",
            },
            {
                "x": 222,
                "y": 392,
                "name": "Skull 2 West Lobby ES",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Skull 2 West Lobby NW",
            },
            {
                "x": 128,
                "y": 221,
                "name": "Skull X Room SW",
            },
        ],
        (9, 5): [
            {
                "x": 127,
                "y": 477,
                "name": "Skull 3 Lobby SW",
            },
            {
                "x": 127,
                "y": 49,
                "name": "Skull 3 Lobby NW",
            },
            {
                "x": 193,
                "y": 136,
                "name": "Skull 3 Lobby EN",
            },
            {
                "x": 313,
                "y": 136,
                "name": "Skull East Bridge WN",
            },
            {
                "x": 314,
                "y": 393,
                "name": "Skull East Bridge WS",
            },
            {
                "x": 194,
                "y": 392,
                "name": "Skull West Bridge Nook ES",
            },
        ],
        (9, 4): [
            {
                "x": 127,
                "y": 478,
                "name": "Skull Star Pits SW",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Skull Star Pits ES",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Skull Torch Room WS",
            },
            {
                "x": 287,
                "y": 135,
                "name": "Skull Torch Room WN",
            },
            {
                "x": 221,
                "y": 136,
                "name": "Skull Vines EN",
            },
            {
                "x": 127,
                "y": 53,
                "name": "Skull Vines NW",
            },
        ],
        (9, 3): [
            {
                "x": 127,
                "y": 479,
                "name": "Skull Spike Corner SW",
            },
            {
                "x": 221,
                "y": 391,
                "name": "Skull Spike Corner ES",
            },
            {
                "x": 289,
                "y": 391,
                "name": "Skull Final Drop WS",
            },
            {
                "x": 390,
                "y": 384,
                "name": "Skull Final Drop Hole",
            },
        ],
        (9, 2): [
            {
                "x": 345,
                "y": 400,
                "name": "Skull Boss Drop Entrance",
            },
        ],
        (11, 13): [
            {
                "x": 255,
                "y": 479,
                "name": "Thieves Lobby S",
            },
            {
                "x": 256,
                "y": 62,
                "name": "Thieves Lobby N Edge",
            },
            {
                "x": 390,
                "y": 60,
                "name": "Thieves Lobby NE Edge",
            },
            {
                "x": 480,
                "y": 265,
                "name": "Thieves Lobby E",
            },
            {
                "x": 467,
                "y": 365,
                "name": "Thieves Big Chest Nook ES Edge",
            },
        ],
        (11, 12): [
            {
                "x": 258,
                "y": 467,
                "name": "Thieves Ambush S Edge",
            },
            {
                "x": 390,
                "y": 469,
                "name": "Thieves Ambush SE Edge",
            },
            {
                "x": 470,
                "y": 357,
                "name": "Thieves Ambush ES Edge",
            },
            {
                "x": 469,
                "y": 167,
                "name": "Thieves Ambush EN Edge",
            },
            {
                "x": 475,
                "y": 265,
                "name": "Thieves Ambush E",
            },
        ],
        (12, 12): [
            {
                "x": 42,
                "y": 160,
                "name": "Thieves BK Corner WN Edge",
            },
            {
                "x": 40,
                "y": 364,
                "name": "Thieves BK Corner WS Edge",
            },
            {
                "x": 256,
                "y": 470,
                "name": "Thieves BK Corner S Edge",
            },
            {
                "x": 117,
                "y": 470,
                "name": "Thieves BK Corner SW Edge",
            },
            {
                "x": 35,
                "y": 264,
                "name": "Thieves Rail Ledge W",
            },
            {
                "x": 128,
                "y": 51,
                "name": "Thieves Rail Ledge NW",
            },
            {
                "x": 383,
                "y": 51,
                "name": "Thieves BK Corner NE",
            },
        ],
        (12, 13): [
            {
                "x": 125,
                "y": 62,
                "name": "Thieves Compass Room NW Edge",
            },
            {
                "x": 256,
                "y": 62,
                "name": "Thieves Compass Room N Edge",
            },
            {
                "x": 41,
                "y": 365,
                "name": "Thieves Compass Room WS Edge",
            },
            {
                "x": 34,
                "y": 265,
                "name": "Thieves Compass Room W",
            },
        ],
        (12, 11): [
            {
                "x": 382,
                "y": 478,
                "name": "Thieves Hallway SE",
            },
            {
                "x": 384,
                "y": 48,
                "name": "Thieves Hallway NE",
            },
            {
                "x": 34,
                "y": 391,
                "name": "Thieves Pot Alcove Mid WS",
            },
            {
                "x": 128,
                "y": 476,
                "name": "Thieves Pot Alcove Bottom SW",
            },
            {
                "x": 34,
                "y": 136,
                "name": "Thieves Conveyor Maze WN",
            },
            {
                "x": 292,
                "y": 393,
                "name": "Thieves Hallway WS",
            },
            {
                "x": 220,
                "y": 390,
                "name": "Thieves Pot Alcove Mid ES",
            },
            {
                "x": 128,
                "y": 222,
                "name": "Thieves Conveyor Maze SW",
            },
            {
                "x": 128,
                "y": 303,
                "name": "Thieves Pot Alcove Top NW",
            },
            {
                "x": 222,
                "y": 136,
                "name": "Thieves Conveyor Maze EN",
            },
            {
                "x": 292,
                "y": 135,
                "name": "Thieves Hallway WN",
            },
            {
                "x": 128,
                "y": 50,
                "name": "Thieves Conveyor Maze Down Stairs",
            },
        ],
        (12, 10): [
            {
                "x": 382,
                "y": 480,
                "name": "Thieves Boss SE",
            }
        ],
        (11, 11): [
            {
                "x": 479,
                "y": 393,
                "name": "Thieves Spike Track ES",
            },
            {
                "x": 128,
                "y": 49,
                "name": "Thieves Hellway NW",
            },
            {
                "x": 479,
                "y": 136,
                "name": "Thieves Triple Bypass EN",
            },
            {
                "x": 289,
                "y": 392,
                "name": "Thieves Spike Track WS",
            },
            {
                "x": 224,
                "y": 392,
                "name": "Thieves Hellway Crystal ES",
            },
            {
                "x": 382,
                "y": 305,
                "name": "Thieves Spike Track NE",
            },
            {
                "x": 384,
                "y": 224,
                "name": "Thieves Triple Bypass SE",
            },
            {
                "x": 221,
                "y": 136,
                "name": "Thieves Hellway Crystal EN",
            },
            {
                "x": 290,
                "y": 136,
                "name": "Thieves Triple Bypass WN",
            },
        ],
        (11, 10): [
            {
                "x": 127,
                "y": 478,
                "name": "Thieves Spike Switch SW",
            },
            {
                "x": 127,
                "y": 306,
                "name": "Thieves Spike Switch Up Stairs",
            },
        ],
        (4, 6): [
            {
                "x": 127,
                "y": 306,
                "name": "Thieves Attic Down Stairs",
            },
            {
                "x": 223,
                "y": 393,
                "name": "Thieves Attic ES",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Thieves Cricket Hall Left WS",
            },
            {
                "x": 510,
                "y": 396,
                "name": "Thieves Cricket Hall Left Edge",
            },
        ],
        (5, 6): [
            {
                "x": 2,
                "y": 392,
                "name": "Thieves Cricket Hall Right Edge",
            },
            {
                "x": 226,
                "y": 392,
                "name": "Thieves Cricket Hall Right ES",
            },
            {
                "x": 287,
                "y": 392,
                "name": "Thieves Attic Window WS",
            },
        ],
        (5, 4): [
            {
                "x": 127,
                "y": 48,
                "name": "Thieves Basement Block Up Stairs",
            },
            {
                "x": 32,
                "y": 136,
                "name": "Thieves Basement Block WN",
            },
            {
                "x": 33,
                "y": 392,
                "name": "Thieves Lonely Zazak WS",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Thieves Blocked Entry SW",
            },
            {
                "x": 128,
                "y": 304,
                "name": "Thieves Lonely Zazak NW",
            },
            {
                "x": 222,
                "y": 391,
                "name": "Thieves Lonely Zazak ES",
            },
            {
                "x": 288,
                "y": 394,
                "name": "Thieves Blind's Cell WS",
            },
        ],
        (4, 4): [
            {
                "x": 479,
                "y": 137,
                "name": "Thieves Conveyor Bridge EN",
            },
            {
                "x": 478,
                "y": 394,
                "name": "Thieves Conveyor Bridge ES",
            },
            {
                "x": 289,
                "y": 392,
                "name": "Thieves Conveyor Bridge WS",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Thieves Big Chest Room ES",
            },
            {
                "x": 289,
                "y": 137,
                "name": "Thieves Conveyor Block WN",
            },
            {
                "x": 223,
                "y": 136,
                "name": "Thieves Trap EN",
            },
        ],
        (14, 0): [
            {"x": 384, "y": 479, "name": "Ice Lobby SE"},
            {"x": 288, "y": 392, "name": "Ice Lobby WS"},
            {
                "x": 225,
                "y": 393,
                "name": "Ice Jelly Key ES",
            },
            {
                "x": 128,
                "y": 305,
                "name": "Ice Jelly Key Down Stairs",
            },
        ],
        (14, 1): [
            {
                "x": 128,
                "y": 303,
                "name": "Ice Floor Switch Up Stairs",
            },
            {
                "x": 224,
                "y": 392,
                "name": "Ice Floor Switch ES",
            },
            {
                "x": 287,
                "y": 392,
                "name": "Ice Cross Left WS",
            },
            {
                "x": 384,
                "y": 304,
                "name": "Ice Cross Top NE",
            },
            {
                "x": 384,
                "y": 222,
                "name": "Ice Bomb Drop SE",
            },
            {
                "x": 384,
                "y": 122,
                "name": "Ice Bomb Drop Hole",
            },
            {
                "x": 384,
                "y": 479,
                "name": "Ice Cross Bottom SE",
            },
            {
                "x": 479,
                "y": 392,
                "name": "Ice Cross Right ES",
            },
        ],
        (14, 2): [
            {
                "x": 384,
                "y": 48,
                "name": "Ice Compass Room NE",
            }
        ],
        (15, 1): [
            {
                "x": 30,
                "y": 391,
                "name": "Ice Pengator Switch WS",
            },
            {
                "x": 224,
                "y": 391,
                "name": "Ice Pengator Switch ES",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Ice Dead End WS",
            },
            {
                "x": 359,
                "y": 344,
                "name": "Ice Big Key Down Ladder",
            },
        ],
        (14, 3): [
            {
                "x": 384,
                "y": 222,
                "name": "Ice Stalfos Hint SE",
            },
            {
                "x": 384,
                "y": 122,
                "name": "Ice Stalfos Hint Drop Entrance",
            },
            {
                "x": 384,
                "y": 305,
                "name": "Ice Conveyor NE",
            },
            {
                "x": 127,
                "y": 478,
                "name": "Ice Conveyor SW",
            },
        ],
        (14, 4): [
            {
                "x": 127,
                "y": 50,
                "name": "Ice Bomb Jump NW",
            },
            {
                "x": 223,
                "y": 136,
                "name": "Ice Bomb Jump EN",
            },
            {
                "x": 287,
                "y": 135,
                "name": "Ice Narrow Corridor WN",
            },
            {
                "x": 447,
                "y": 113,
                "name": "Ice Narrow Corridor Down Stairs",
            },
        ],
        (14, 6): [
            {
                "x": 447,
                "y": 113,
                "name": "Ice Pengator Trap Up Stairs",
            },
            {
                "x": 382,
                "y": 48,
                "name": "Ice Pengator Trap NE",
            },
        ],
        (14, 5): [
            {
                "x": 384,
                "y": 480,
                "name": "Ice Spike Cross SE",
            },
            {
                "x": 479,
                "y": 392,
                "name": "Ice Spike Cross ES",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Ice Spike Cross WS",
            },
            {
                "x": 225,
                "y": 391,
                "name": "Ice Firebar ES",
            },
            {
                "x": 70,
                "y": 423,
                "name": "Ice Firebar Down Ladder",
            },
            {
                "x": 384,
                "y": 305,
                "name": "Ice Spike Cross NE",
            },
            {
                "x": 383,
                "y": 219,
                "name": "Ice Falling Square SE",
            },
            {
                "x": 440,
                "y": 120,
                "name": "Ice Falling Square Hole",
            },
        ],
        (15, 5): [
            {
                "x": 33,
                "y": 392,
                "name": "Ice Spike Room WS",
            },
            {
                "x": 72,
                "y": 304,
                "name": "Ice Spike Room Down Stairs",
            },
            {
                "x": 184,
                "y": 304,
                "name": "Ice Spike Room Up Stairs",
            },
        ],
        (15, 3): [
            {
                "x": 183,
                "y": 304,
                "name": "Ice Hammer Block Down Stairs",
            },
            {
                "x": 223,
                "y": 393,
                "name": "Ice Hammer Block ES",
            },
            {
                "x": 287,
                "y": 393,
                "name": "Ice Tongue Pull WS",
            },
            {
                "x": 360,
                "y": 349,
                "name": "Ice Tongue Pull Up Ladder",
            },
        ],
        (14, 7): [
            {
                "x": 72,
                "y": 427,
                "name": "Ice Freezors Up Ladder",
            },
            {
                "x": 225,
                "y": 391,
                "name": "Ice Freezors Ledge ES",
            },
            {
                "x": 288,
                "y": 393,
                "name": "Ice Tall Hint WS",
            },
            {
                "x": 479,
                "y": 136,
                "name": "Ice Tall Hint EN",
            },
            {
                "x": 384,
                "y": 477,
                "name": "Ice Tall Hint SE",
            },
            {
                "x": 186,
                "y": 390,
                "name": "Ice Freezors Hole",
            },
            {
                "x": 440,
                "y": 120,
                "name": "Ice Tall Hint Drop Entrance",
            },
        ],
        (15, 7): [
            {
                "x": 31,
                "y": 136,
                "name": "Ice Hookshot Ledge WN",
            },
            {
                "x": 128,
                "y": 224,
                "name": "Ice Hookshot Balcony SW",
            },
            {
                "x": 127,
                "y": 304,
                "name": "Ice Spikeball NW",
            },
            {
                "x": 72,
                "y": 305,
                "name": "Ice Spikeball Up Stairs",
            },
        ],
        (14, 8): [
            {
                "x": 384,
                "y": 49,
                "name": "Ice Lonely Freezor NE",
            },
            {
                "x": 335,
                "y": 49,
                "name": "Ice Lonely Freezor Down Stairs",
            },
        ],
        (14, 10): [
            {"x": 478, "y": 137, "name": "Iced T EN"},
            {
                "x": 335,
                "y": 48,
                "name": "Iced T Up Stairs",
            },
        ],
        (15, 10): [
            {
                "x": 33,
                "y": 136,
                "name": "Ice Catwalk WN",
            },
            {
                "x": 127,
                "y": 49,
                "name": "Ice Catwalk NW",
            },
        ],
        (15, 9): [
            {
                "x": 127,
                "y": 480,
                "name": "Ice Many Pots SW",
            },
            {
                "x": 32,
                "y": 392,
                "name": "Ice Many Pots WS",
            },
        ],
        (14, 9): [
            {
                "x": 478,
                "y": 392,
                "name": "Ice Crystal Right ES",
            },
            {
                "x": 288,
                "y": 392,
                "name": "Ice Crystal Left WS",
            },
            {
                "x": 221,
                "y": 393,
                "name": "Ice Big Chest View ES",
            },
            {
                "x": 384,
                "y": 307,
                "name": "Ice Crystal Right NE",
            },
            {
                "x": 383,
                "y": 224,
                "name": "Ice Backwards Room SE",
            },
            {
                "x": 385,
                "y": 49,
                "name": "Ice Backwards Room Down Stairs",
            },
            {
                "x": 186,
                "y": 390,
                "name": "Ice Big Chest View Drop Entrance",
            },
            {
                "x": 380,
                "y": 380,
                "name": "Ice Crystal Block Hole",
            },
        ],
        (14, 11): [
            {
                "x": 383,
                "y": 49,
                "name": "Ice Anti-Fairy Up Stairs",
            },
            {
                "x": 384,
                "y": 222,
                "name": "Ice Anti-Fairy SE",
            },
            {
                "x": 384,
                "y": 304,
                "name": "Ice Switch Room NE",
            },
            {
                "x": 478,
                "y": 392,
                "name": "Ice Switch Room ES",
            },
            {
                "x": 383,
                "y": 479,
                "name": "Ice Switch Room SE",
            },
            {
                "x": 380,
                "y": 380,
                "name": "Ice Switch Room Drop Entrance",
            },
        ],
        (14, 13): [
            {
                "x": 324,
                "y": 198,
                "name": "Ice Boss Drop Entrance",
            }
        ],
        (15, 11): [{"x": 34, "y": 391, "name": "Ice Refill WS"}],
        (14, 12): [
            {
                "x": 384,
                "y": 48,
                "name": "Ice Antechamber NE",
            },
            {
                "x": 324,
                "y": 198,
                "name": "Ice Antechamber Hole",
            },
        ],
        (8, 9): [
            {"x": 127, "y": 482, "name": "Mire Lobby S"},
            {
                "x": 398,
                "y": 305,
                "name": "Mire Post-Gap Down Stairs",
            },
        ],
        (2, 13): [
            {
                "x": 398,
                "y": 304,
                "name": "Mire 2 Up Stairs",
            },
            {"x": 384, "y": 49, "name": "Mire 2 NE"},
        ],
        (2, 12): [
            {"x": 384, "y": 480, "name": "Mire Hub SE"},
            {"x": 478, "y": 392, "name": "Mire Hub ES"},
            {"x": 480, "y": 264, "name": "Mire Hub E"},
            {"x": 382, "y": 49, "name": "Mire Hub NE"},
            {"x": 34, "y": 136, "name": "Mire Hub WN"},
            {"x": 35, "y": 392, "name": "Mire Hub WS"},
            {
                "x": 477,
                "y": 136,
                "name": "Mire Hub Right EN",
            },
            {
                "x": 127,
                "y": 49,
                "name": "Mire Hub Top NW",
            },
        ],
        (3, 12): [
            {
                "x": 33,
                "y": 393,
                "name": "Mire Lone Shooter WS",
            },
            {
                "x": 221,
                "y": 393,
                "name": "Mire Lone Shooter ES",
            },
            {
                "x": 292,
                "y": 391,
                "name": "Mire Falling Bridge WS",
            },
            {
                "x": 289,
                "y": 264,
                "name": "Mire Falling Bridge W",
            },
            {
                "x": 221,
                "y": 264,
                "name": "Mire Failure Bridge E",
            },
            {
                "x": 35,
                "y": 264,
                "name": "Mire Failure Bridge W",
            },
            {
                "x": 290,
                "y": 136,
                "name": "Mire Falling Bridge WN",
            },
            {
                "x": 221,
                "y": 135,
                "name": "Mire Map Spike Side EN",
            },
            {
                "x": 35,
                "y": 136,
                "name": "Mire Map Spot WN",
            },
            {
                "x": 127,
                "y": 49,
                "name": "Mire Crystal Dead End NW",
            },
        ],
        (2, 11): [
            {
                "x": 383,
                "y": 479,
                "name": "Mire Hidden Shooters SE",
            },
            {
                "x": 479,
                "y": 392,
                "name": "Mire Hidden Shooters ES",
            },
            {
                "x": 289,
                "y": 392,
                "name": "Mire Hidden Shooters WS",
            },
            {
                "x": 221,
                "y": 393,
                "name": "Mire Cross ES",
            },
            {
                "x": 382,
                "y": 305,
                "name": "Mire Hidden Shooters NE",
            },
            {
                "x": 383,
                "y": 222,
                "name": "Mire Minibridge SE",
            },
            {
                "x": 127,
                "y": 478,
                "name": "Mire Cross SW",
            },
            {
                "x": 383,
                "y": 50,
                "name": "Mire Minibridge NE",
            },
            {
                "x": 453,
                "y": 136,
                "name": "Mire BK Door Room EN",
            },
            {
                "x": 256,
                "y": 51,
                "name": "Mire BK Door Room N",
            },
        ],
        (3, 11): [
            {
                "x": 33,
                "y": 393,
                "name": "Mire Spikes WS",
            },
            {
                "x": 128,
                "y": 479,
                "name": "Mire Spikes SW",
            },
            {
                "x": 127,
                "y": 308,
                "name": "Mire Spikes NW",
            },
            {
                "x": 128,
                "y": 222,
                "name": "Mire Ledgehop SW",
            },
            {
                "x": 57,
                "y": 137,
                "name": "Mire Ledgehop WN",
            },
            {
                "x": 127,
                "y": 49,
                "name": "Mire Ledgehop NW",
            },
        ],
        (3, 10): [
            {
                "x": 127,
                "y": 478,
                "name": "Mire Bent Bridge SW",
            },
            {
                "x": 41,
                "y": 263,
                "name": "Mire Bent Bridge W",
            },
        ],
        (2, 10): [
            {
                "x": 477,
                "y": 264,
                "name": "Mire Over Bridge E",
            },
            {
                "x": 33,
                "y": 264,
                "name": "Mire Over Bridge W",
            },
            {
                "x": 384,
                "y": 480,
                "name": "Mire Right Bridge SE",
            },
            {
                "x": 255,
                "y": 480,
                "name": "Mire Left Bridge S",
            },
            {
                "x": 255,
                "y": 72,
                "name": "Mire Left Bridge Down Stairs",
            },
        ],
        (1, 10): [
            {
                "x": 477,
                "y": 264,
                "name": "Mire Fishbone E",
            },
            {
                "x": 383,
                "y": 478,
                "name": "Mire Fishbone SE",
            },
        ],
        (1, 11): [
            {
                "x": 384,
                "y": 50,
                "name": "Mire Spike Barrier NE",
            },
            {
                "x": 383,
                "y": 480,
                "name": "Mire Spike Barrier SE",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Mire Spike Barrier ES",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Mire Square Rail WS",
            },
            {
                "x": 127,
                "y": 307,
                "name": "Mire Square Rail NW",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Mire Lone Warp SW",
            },
        ],
        (1, 12): [
            {
                "x": 477,
                "y": 137,
                "name": "Mire Wizzrobe Bypass EN",
            },
            {
                "x": 384,
                "y": 50,
                "name": "Mire Wizzrobe Bypass NE",
            },
            {
                "x": 477,
                "y": 391,
                "name": "Mire Conveyor Crystal ES",
            },
            {
                "x": 383,
                "y": 479,
                "name": "Mire Conveyor Crystal SE",
            },
            {
                "x": 292,
                "y": 391,
                "name": "Mire Conveyor Crystal WS",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Mire Tile Room ES",
            },
            {
                "x": 127,
                "y": 479,
                "name": "Mire Tile Room SW",
            },
            {
                "x": 126,
                "y": 304,
                "name": "Mire Tile Room NW",
            },
            {
                "x": 128,
                "y": 222,
                "name": "Mire Compass Room SW",
            },
            {
                "x": 223,
                "y": 136,
                "name": "Mire Compass Room EN",
            },
            {
                "x": 291,
                "y": 136,
                "name": "Mire Wizzrobe Bypass WN",
            },
        ],
        (1, 13): [
            {
                "x": 383,
                "y": 49,
                "name": "Mire Neglected Room NE",
            },
            {
                "x": 127,
                "y": 50,
                "name": "Mire Conveyor Barrier NW",
            },
            {
                "x": 175,
                "y": 49,
                "name": "Mire Conveyor Barrier Up Stairs",
            },
            {
                "x": 383,
                "y": 221,
                "name": "Mire Neglected Room SE",
            },
            {
                "x": 384,
                "y": 305,
                "name": "Mire Chest View NE",
            },
            {
                "x": 290,
                "y": 392,
                "name": "Mire BK Chest Ledge WS",
            },
            {
                "x": 222,
                "y": 391,
                "name": "Mire Warping Pool ES",
            },
            {
                "x": 168,
                "y": 433,
                "name": "Mire Warping Pool Drop Entrance",
            },
            {
                "x": 78,
                "y": 78,
                "name": "Mire Conveyor Barrier Drop Entrance",
            },
            {
                "x": 369,
                "y": 393,
                "name": "Mire BK Chest Ledge Drop Entrance",
            },
        ],
        (7, 9): [
            {
                "x": 175,
                "y": 49,
                "name": "Mire Torches Top Down Stairs",
            },
            {
                "x": 127,
                "y": 222,
                "name": "Mire Torches Top SW",
            },
            {
                "x": 127,
                "y": 305,
                "name": "Mire Torches Bottom NW",
            },
            {
                "x": 223,
                "y": 391,
                "name": "Mire Torches Bottom ES",
            },
            {
                "x": 168,
                "y": 433,
                "name": "Mire Torches Bottom Holes",
            },
            {
                "x": 78,
                "y": 78,
                "name": "Mire Torches Top Holes",
            },
            {
                "x": 369,
                "y": 393,
                "name": "Mire Attic Hint Hole",
            },
            {
                "x": 289,
                "y": 393,
                "name": "Mire Attic Hint WS",
            },
        ],
        (3, 9): [
            {
                "x": 255,
                "y": 49,
                "name": "Mire Dark Shooters Up Stairs",
            },
            {
                "x": 128,
                "y": 223,
                "name": "Mire Dark Shooters SW",
            },
            {
                "x": 127,
                "y": 305,
                "name": "Mire Block X NW",
            },
            {
                "x": 383,
                "y": 221,
                "name": "Mire Dark Shooters SE",
            },
            {
                "x": 383,
                "y": 308,
                "name": "Mire Key Rupees NE",
            },
            {
                "x": 32,
                "y": 393,
                "name": "Mire Block X WS",
            },
        ],
        (2, 9): [
            {
                "x": 478,
                "y": 392,
                "name": "Mire Tall Dark and Roomy ES",
            },
            {
                "x": 291,
                "y": 135,
                "name": "Mire Tall Dark and Roomy WN",
            },
            {
                "x": 221,
                "y": 136,
                "name": "Mire Shooter Rupees EN",
            },
            {
                "x": 290,
                "y": 393,
                "name": "Mire Tall Dark and Roomy WS",
            },
            {
                "x": 221,
                "y": 392,
                "name": "Mire Crystal Right ES",
            },
            {
                "x": 129,
                "y": 306,
                "name": "Mire Crystal Mid NW",
            },
            {
                "x": 129,
                "y": 223,
                "name": "Mire Crystal Top SW",
            },
            {
                "x": 33,
                "y": 394,
                "name": "Mire Crystal Left WS",
            },
        ],
        (1, 9): [
            {
                "x": 478,
                "y": 393,
                "name": "Mire Falling Foes ES",
            },
            {
                "x": 384,
                "y": 176,
                "name": "Mire Falling Foes Up Stairs",
            },
        ],
        (0, 10): [
            {
                "x": 384,
                "y": 177,
                "name": "Mire Firesnake Skip Down Stairs",
            },
            {
                "x": 128,
                "y": 51,
                "name": "Mire Antechamber NW",
            },
        ],
        (0, 9): [{"x": 127, "y": 480, "name": "Mire Boss SW"}],
        (6, 13): [
            {
                "x": 383,
                "y": 481,
                "name": "TR Main Lobby SE",
            },
            {
                "x": 383,
                "y": 52,
                "name": "TR Lobby Ledge NE",
            },
            {
                "x": 126,
                "y": 54,
                "name": "TR Compass Room NW",
            },
        ],
        (6, 12): [
            {"x": 127, "y": 481, "name": "TR Hub SW"},
            {"x": 383, "y": 481, "name": "TR Hub SE"},
            {"x": 478, "y": 393, "name": "TR Hub ES"},
            {"x": 478, "y": 138, "name": "TR Hub EN"},
            {"x": 127, "y": 51, "name": "TR Hub NW"},
            {"x": 382, "y": 51, "name": "TR Hub NE"},
        ],
        (7, 12): [
            {
                "x": 36,
                "y": 392,
                "name": "TR Torches Ledge WS",
            },
            {"x": 35, "y": 138, "name": "TR Torches WN"},
            {"x": 127, "y": 51, "name": "TR Torches NW"},
        ],
        (7, 11): [
            {
                "x": 127,
                "y": 481,
                "name": "TR Roller Room SW",
            }
        ],
        (6, 11): [
            {
                "x": 127,
                "y": 478,
                "name": "TR Pokey 1 SW",
            },
            {
                "x": 382,
                "y": 479,
                "name": "TR Tile Room SE",
            },
            {
                "x": 383,
                "y": 307,
                "name": "TR Tile Room NE",
            },
            {"x": 384, "y": 220, "name": "TR Refill SE"},
            {
                "x": 128,
                "y": 306,
                "name": "TR Pokey 1 NW",
            },
            {
                "x": 127,
                "y": 223,
                "name": "TR Chain Chomps SW",
            },
            {
                "x": 127,
                "y": 52,
                "name": "TR Chain Chomps Down Stairs",
            },
        ],
        (5, 1): [
            {
                "x": 126,
                "y": 49,
                "name": "TR Pipe Pit Up Stairs",
            },
            {
                "x": 35,
                "y": 137,
                "name": "TR Pipe Pit WN",
            },
            {
                "x": 34,
                "y": 392,
                "name": "TR Pipe Ledge WS",
            },
        ],
        (4, 1): [
            {
                "x": 478,
                "y": 137,
                "name": "TR Lava Dual Pipes EN",
            },
            {
                "x": 35,
                "y": 136,
                "name": "TR Lava Dual Pipes WN",
            },
            {
                "x": 127,
                "y": 480,
                "name": "TR Lava Dual Pipes SW",
            },
            {
                "x": 35,
                "y": 393,
                "name": "TR Lava Island WS",
            },
            {
                "x": 478,
                "y": 393,
                "name": "TR Lava Island ES",
            },
            {
                "x": 383,
                "y": 479,
                "name": "TR Lava Escape SE",
            },
            {
                "x": 128,
                "y": 48,
                "name": "TR Lava Escape NW",
            },
        ],
        (3, 1): [
            {
                "x": 476,
                "y": 138,
                "name": "TR Pokey 2 EN",
            },
            {
                "x": 476,
                "y": 393,
                "name": "TR Pokey 2 ES",
            },
        ],
        (4, 2): [
            {
                "x": 127,
                "y": 49,
                "name": "TR Twin Pokeys NW",
            },
            {
                "x": 127,
                "y": 223,
                "name": "TR Twin Pokeys SW",
            },
            {
                "x": 126,
                "y": 303,
                "name": "TR Hallway NW",
            },
            {"x": 34, "y": 393, "name": "TR Hallway WS"},
            {
                "x": 221,
                "y": 138,
                "name": "TR Twin Pokeys EN",
            },
            {
                "x": 291,
                "y": 136,
                "name": "TR Dodgers WN",
            },
            {
                "x": 224,
                "y": 394,
                "name": "TR Hallway ES",
            },
            {
                "x": 290,
                "y": 392,
                "name": "TR Big View WS",
            },
            {
                "x": 382,
                "y": 478,
                "name": "TR Big Chest Entrance SE",
            },
            {
                "x": 383,
                "y": 303,
                "name": "TR Big Chest NE",
            },
            {
                "x": 383,
                "y": 225,
                "name": "TR Dodgers SE",
            },
            {"x": 382, "y": 52, "name": "TR Dodgers NE"},
        ],
        (3, 2): [
            {
                "x": 383,
                "y": 479,
                "name": "TR Lazy Eyes SE",
            },
            {
                "x": 478,
                "y": 391,
                "name": "TR Lazy Eyes ES",
            },
        ],
        (4, 0): [
            {
                "x": 127,
                "y": 480,
                "name": "TR Dash Room SW",
            },
            {
                "x": 226,
                "y": 392,
                "name": "TR Dash Room ES",
            },
            {
                "x": 288,
                "y": 395,
                "name": "TR Tongue Pull WS",
            },
            {
                "x": 383,
                "y": 306,
                "name": "TR Tongue Pull NE",
            },
            {"x": 383, "y": 225, "name": "TR Rupees SE"},
            {
                "x": 126,
                "y": 305,
                "name": "TR Dash Room NW",
            },
            {
                "x": 126,
                "y": 224,
                "name": "TR Crystaroller SW",
            },
            {
                "x": 127,
                "y": 51,
                "name": "TR Crystaroller Down Stairs",
            },
        ],
        (5, 11): [
            {
                "x": 127,
                "y": 49,
                "name": "TR Dark Ride Up Stairs",
            },
            {
                "x": 127,
                "y": 478,
                "name": "TR Dark Ride SW",
            },
        ],
        (5, 12): [
            {
                "x": 127,
                "y": 48,
                "name": "TR Dash Bridge NW",
            },
            {
                "x": 128,
                "y": 481,
                "name": "TR Dash Bridge SW",
            },
            {
                "x": 33,
                "y": 392,
                "name": "TR Dash Bridge WS",
            },
        ],
        (5, 13): [
            {
                "x": 127,
                "y": 48,
                "name": "TR Eye Bridge NW",
            },
            {
                "x": 127,
                "y": 480,
                "name": "TR Eye Bridge SW",
            },
        ],
        (4, 12): [
            {
                "x": 478,
                "y": 393,
                "name": "TR Crystal Maze ES",
            },
            {
                "x": 256,
                "y": 49,
                "name": "TR Crystal Maze North Stairs",
            },
        ],
        (4, 11): [
            {
                "x": 255,
                "y": 480,
                "name": "TR Final Abyss South Stairs",
            },
            {
                "x": 128,
                "y": 50,
                "name": "TR Final Abyss NW",
            },
        ],
        (4, 10): [{"x": 127, "y": 479, "name": "TR Boss SW"}],
        (12, 0): [
            {"x": 255, "y": 479, "name": "GT Lobby S"},
            {
                "x": 127,
                "y": 72,
                "name": "GT Lobby Left Down Stairs",
            },
            {
                "x": 256,
                "y": 47,
                "name": "GT Lobby Up Stairs",
            },
            {
                "x": 382,
                "y": 72,
                "name": "GT Lobby Right Down Stairs",
            },
        ],
        (12, 8): [
            {
                "x": 127,
                "y": 46,
                "name": "GT Torch Up Stairs",
            },
            {"x": 33, "y": 137, "name": "GT Torch WN"},
            {
                "x": 383,
                "y": 48,
                "name": "GT Hope Room Up Stairs",
            },
            {
                "x": 477,
                "y": 137,
                "name": "GT Hope Room EN",
            },
            {"x": 222, "y": 136, "name": "GT Torch EN"},
            {
                "x": 289,
                "y": 135,
                "name": "GT Hope Room WN",
            },
            {"x": 127, "y": 222, "name": "GT Torch SW"},
            {
                "x": 127,
                "y": 305,
                "name": "GT Big Chest NW",
            },
            {
                "x": 64,
                "y": 305,
                "name": "GT Blocked Stairs Down Stairs",
            },
            {
                "x": 127,
                "y": 478,
                "name": "GT Big Chest SW",
            },
            {
                "x": 383,
                "y": 479,
                "name": "GT Bob's Room SE",
            },
            {
                "x": 384,
                "y": 392,
                "name": "GT Bob's Room Hole",
            },
        ],
        (13, 8): [
            {
                "x": 33,
                "y": 137,
                "name": "GT Tile Room WN",
            },
            {
                "x": 221,
                "y": 136,
                "name": "GT Tile Room EN",
            },
            {
                "x": 290,
                "y": 136,
                "name": "GT Speed Torch WN",
            },
            {
                "x": 384,
                "y": 49,
                "name": "GT Speed Torch NE",
            },
            {
                "x": 289,
                "y": 391,
                "name": "GT Speed Torch WS",
            },
            {
                "x": 222,
                "y": 392,
                "name": "GT Pots n Blocks ES",
            },
            {
                "x": 383,
                "y": 478,
                "name": "GT Speed Torch SE",
            },
        ],
        (13, 9): [
            {
                "x": 383,
                "y": 49,
                "name": "GT Crystal Conveyor NE",
            },
            {
                "x": 289,
                "y": 137,
                "name": "GT Crystal Conveyor WN",
            },
            {
                "x": 223,
                "y": 136,
                "name": "GT Compass Room EN",
            },
            {
                "x": 32,
                "y": 392,
                "name": "GT Invisible Bridges WS",
            },
        ],
        (12, 9): [
            {
                "x": 478,
                "y": 392,
                "name": "GT Invisible Catwalk ES",
            },
            {
                "x": 34,
                "y": 392,
                "name": "GT Invisible Catwalk WS",
            },
            {
                "x": 128,
                "y": 49,
                "name": "GT Invisible Catwalk NW",
            },
            {
                "x": 383,
                "y": 49,
                "name": "GT Invisible Catwalk NE",
            },
        ],
        (11, 8): [
            {
                "x": 478,
                "y": 137,
                "name": "GT Conveyor Cross EN",
            },
            {
                "x": 290,
                "y": 135,
                "name": "GT Conveyor Cross WN",
            },
            {
                "x": 221,
                "y": 136,
                "name": "GT Hookshot EN",
            },
            {
                "x": 127,
                "y": 50,
                "name": "GT Hookshot NW",
            },
            {
                "x": 219,
                "y": 392,
                "name": "GT Hookshot ES",
            },
            {
                "x": 289,
                "y": 391,
                "name": "GT Map Room WS",
            },
            {
                "x": 127,
                "y": 478,
                "name": "GT Hookshot SW",
            },
        ],
        (11, 9): [
            {
                "x": 127,
                "y": 50,
                "name": "GT Double Switch NW",
            },
            {
                "x": 222,
                "y": 135,
                "name": "GT Double Switch EN",
            },
            {
                "x": 289,
                "y": 136,
                "name": "GT Spike Crystals WN",
            },
            {
                "x": 477,
                "y": 393,
                "name": "GT Warp Maze (Pits) ES",
            },
        ],
        (13, 7): [
            {
                "x": 128,
                "y": 222,
                "name": "GT Firesnake Room SW",
            },
            {
                "x": 127,
                "y": 306,
                "name": "GT Warp Maze (Rails) NW",
            },
            {
                "x": 36,
                "y": 392,
                "name": "GT Warp Maze (Rails) WS",
            },
            {
                "x": 383,
                "y": 480,
                "name": "GT Petting Zoo SE",
            },
        ],
        (11, 7): [
            {
                "x": 478,
                "y": 136,
                "name": "GT Conveyor Star Pits EN",
            },
            {
                "x": 479,
                "y": 393,
                "name": "GT Hidden Star ES",
            },
            {
                "x": 128,
                "y": 480,
                "name": "GT DMs Room SW",
            },
        ],
        (12, 7): [
            {
                "x": 34,
                "y": 136,
                "name": "GT Falling Bridge WN",
            },
            {
                "x": 34,
                "y": 392,
                "name": "GT Falling Bridge WS",
            },
            {
                "x": 481,
                "y": 394,
                "name": "GT Randomizer Room ES",
            },
        ],
        (12, 1): [
            {
                "x": 384,
                "y": 304,
                "name": "GT Ice Armos NE",
            },
            {
                "x": 383,
                "y": 223,
                "name": "GT Big Key Room SE",
            },
            {
                "x": 288,
                "y": 391,
                "name": "GT Ice Armos WS",
            },
            {
                "x": 448,
                "y": 448,
                "name": "GT Ice Armos Drop Entrance",
            },
            {
                "x": 223,
                "y": 392,
                "name": "GT Four Torches ES",
            },
            {
                "x": 128,
                "y": 304,
                "name": "GT Four Torches NW",
            },
            {
                "x": 127,
                "y": 223,
                "name": "GT Fairy Abyss SW",
            },
            {
                "x": 64,
                "y": 303,
                "name": "GT Four Torches Up Stairs",
            },
        ],
        (11, 6): [
            {
                "x": 255,
                "y": 50,
                "name": "GT Crystal Paths Down Stairs",
            },
            {
                "x": 127,
                "y": 224,
                "name": "GT Crystal Paths SW",
            },
            {
                "x": 128,
                "y": 304,
                "name": "GT Mimics 1 NW",
            },
            {
                "x": 223,
                "y": 392,
                "name": "GT Mimics 1 ES",
            },
            {
                "x": 287,
                "y": 392,
                "name": "GT Mimics 2 WS",
            },
            {
                "x": 383,
                "y": 304,
                "name": "GT Mimics 2 NE",
            },
            {
                "x": 383,
                "y": 223,
                "name": "GT Dash Hall SE",
            },
            {
                "x": 384,
                "y": 49,
                "name": "GT Dash Hall NE",
            },
        ],
        (11, 5): [
            {
                "x": 384,
                "y": 478,
                "name": "GT Hidden Spikes SE",
            },
            {
                "x": 479,
                "y": 136,
                "name": "GT Hidden Spikes EN",
            },
        ],
        (12, 5): [
            {
                "x": 33,
                "y": 136,
                "name": "GT Cannonball Bridge WN",
            },
            {
                "x": 384,
                "y": 223,
                "name": "GT Cannonball Bridge SE",
            },
            {
                "x": 385,
                "y": 303,
                "name": "GT Refill NE",
            },
            {
                "x": 384,
                "y": 48,
                "name": "GT Cannonball Bridge Up Stairs",
            },
        ],
        (13, 5): [
            {
                "x": 383,
                "y": 47,
                "name": "GT Gauntlet 1 Down Stairs",
            },
            {
                "x": 289,
                "y": 136,
                "name": "GT Gauntlet 1 WN",
            },
            {
                "x": 224,
                "y": 135,
                "name": "GT Gauntlet 2 EN",
            },
            {
                "x": 127,
                "y": 224,
                "name": "GT Gauntlet 2 SW",
            },
            {
                "x": 127,
                "y": 305,
                "name": "GT Gauntlet 3 NW",
            },
            {
                "x": 127,
                "y": 481,
                "name": "GT Gauntlet 3 SW",
            },
        ],
        (13, 6): [
            {
                "x": 127,
                "y": 48,
                "name": "GT Gauntlet 4 NW",
            },
            {
                "x": 127,
                "y": 224,
                "name": "GT Gauntlet 4 SW",
            },
            {
                "x": 127,
                "y": 304,
                "name": "GT Gauntlet 5 NW",
            },
            {
                "x": 32,
                "y": 392,
                "name": "GT Gauntlet 5 WS",
            },
        ],
        (12, 6): [
            {
                "x": 480,
                "y": 392,
                "name": "GT Beam Dash ES",
            },
            {
                "x": 289,
                "y": 393,
                "name": "GT Beam Dash WS",
            },
            {
                "x": 224,
                "y": 392,
                "name": "GT Lanmolas 2 ES",
            },
            {
                "x": 127,
                "y": 304,
                "name": "GT Lanmolas 2 NW",
            },
            {
                "x": 128,
                "y": 223,
                "name": "GT Quad Pot SW",
            },
            {
                "x": 128,
                "y": 47,
                "name": "GT Quad Pot Up Stairs",
            },
        ],
        (5, 10): [
            {
                "x": 128,
                "y": 49,
                "name": "GT Wizzrobes 1 Down Stairs",
            },
            {
                "x": 127,
                "y": 223,
                "name": "GT Wizzrobes 1 SW",
            },
            {
                "x": 127,
                "y": 304,
                "name": "GT Dashing Bridge NW",
            },
            {
                "x": 383,
                "y": 304,
                "name": "GT Dashing Bridge NE",
            },
            {
                "x": 383,
                "y": 223,
                "name": "GT Wizzrobes 2 SE",
            },
            {
                "x": 384,
                "y": 48,
                "name": "GT Wizzrobes 2 NE",
            },
        ],
        (5, 9): [
            {
                "x": 383,
                "y": 481,
                "name": "GT Conveyor Bridge SE",
            },
            {
                "x": 479,
                "y": 136,
                "name": "GT Conveyor Bridge EN",
            },
        ],
        (6, 9): [
            {
                "x": 33,
                "y": 136,
                "name": "GT Torch Cross WN",
            },
            {
                "x": 223,
                "y": 394,
                "name": "GT Torch Cross ES",
            },
            {
                "x": 289,
                "y": 392,
                "name": "GT Staredown WS",
            },
            {
                "x": 384,
                "y": 421,
                "name": "GT Staredown Up Ladder",
            },
            {
                "x": 420,
                "y": 365,
                "name": "GT Staredown Drop Entrance",
            },
        ],
        (13, 3): [
            {
                "x": 384,
                "y": 417,
                "name": "GT Falling Torches Down Ladder",
            },
            {
                "x": 420,
                "y": 365,
                "name": "GT Falling Torches Hole",
            },
            {
                "x": 383,
                "y": 305,
                "name": "GT Falling Torches NE",
            },
            {
                "x": 384,
                "y": 223,
                "name": "GT Mini Helmasaur Room SE",
            },
            {
                "x": 291,
                "y": 137,
                "name": "GT Mini Helmasaur Room WN",
            },
            {
                "x": 221,
                "y": 135,
                "name": "GT Bomb Conveyor EN",
            },
            {
                "x": 128,
                "y": 226,
                "name": "GT Bomb Conveyor SW",
            },
            {
                "x": 128,
                "y": 304,
                "name": "GT Crystal Circles NW",
            },
            {
                "x": 127,
                "y": 478,
                "name": "GT Crystal Circles SW",
            },
        ],
        (13, 4): [
            {
                "x": 128,
                "y": 50,
                "name": "GT Left Moldorm Ledge NW",
            },
            {
                "x": 256,
                "y": 323,
                "name": "GT Moldorm Hole",
            },
            {
                "x": 34,
                "y": 393,
                "name": "GT Validation WS",
            },
            {
                "x": 384,
                "y": 49,
                "name": "GT Right Moldorm Ledge Down Stairs",
            },
        ],
        (6, 10): [
            {
                "x": 384,
                "y": 47,
                "name": "GT Moldorm Pit Up Stairs",
            },
            {
                "x": 256,
                "y": 323,
                "name": "GT Moldorm Pit Drop Entrance",
            },
        ],
        (12, 4): [
            {
                "x": 480,
                "y": 392,
                "name": "GT Frozen Over ES",
            },
            {
                "x": 384,
                "y": 47,
                "name": "GT Frozen Over Up Stairs",
            },
        ],
        (13, 1): [
            {
                "x": 383,
                "y": 49,
                "name": "GT Brightly Lit Hall Down Stairs",
            },
            {
                "x": 127,
                "y": 50,
                "name": "GT Brightly Lit Hall NW",
            },
        ],
        (13, 0): [
            {
                "x": 127,
                "y": 478,
                "name": "GT Agahnim 2 SW",
            }
        ],
    }
)

dungeon_lobbies = {
    World.CastleTower: ["Agahnims Tower"],
    World.DesertPalace: ["Desert South", "Desert East", "Desert West", "Desert Back"],
    World.EasternPalace: ["Eastern"],
    World.GanonsTower: ["Ganons Tower"],
    World.TowerOfHera: ["Hera"],
    World.HyruleCastle: [
        "Hyrule Castle South",
        "Hyrule Castle East",
        "Hyrule Castle West",
        "Sanctuary",
        "Sewer Drop",
    ],
    World.IcePalace: ["Ice"],
    World.MiseryMire: ["Mire"],
    World.PalaceOfDarkness: ["Palace of Darkness"],
    # World.Sanctuary: ['Sanctuary'],
    World.SkullWoods: [
        "Skull 1",
        "Skull 2 East",
        "Skull 2 West",
        "Skull 3",
        "Skull Drop Entrance Left",
        "Skull Drop Entrance Right",
        "Skull Drop Entrance Top",
        "Skull Drop Entrance Back",
    ],
    World.SwampPalace: ["Swamp"],
    World.ThievesTown: ["Thieves Town"],
    World.TurtleRock: [
        "Turtle Rock Main",
        "Turtle Rock Lazy Eyes",
        "Turtle Rock Chest",
        "Turtle Rock Eye Bridge",
    ],
}


# Boss tiles are locked to their dungeons.
# SW drop tiles are locked to their dungeon.
mandatory_tiles: dict[World, list[tuple[int, int]]] = {
    World.CastleTower: [(0, 2)],
    World.DesertPalace: [(3, 3)],
    World.EasternPalace: [(8, 12)],
    World.GanonsTower: [(13, 0)],
    World.TowerOfHera: [
        (7, 0),
    ],
    World.HyruleCastle: [(1, 1)],
    World.IcePalace: [(14, 13)],
    World.MiseryMire: [(0, 9)],
    World.PalaceOfDarkness: [(10, 5)],
    World.SkullWoods: [(9, 2), (8, 6), (7, 6), (8, 5), (6, 5)],
    World.SwampPalace: [(6, 0)],
    World.ThievesTown: [(12, 10)],
    World.TurtleRock: [(4, 10)],
}


#  First make a list of each EG tile and 1 use
eg_tile_multiuse = {tile: 1 for tile in door_coordinates.keys()}

# Override EG tiles that are used more than once - i.e. have multiple, isolated paths
# Tuple -> (Column, Row): Uses
eg_tile_multiuse_override: Dict[Tuple[int, int], int] = {
    (9, 0): 2,  # PoD shooter
    (4, 1): 3,  # TR pipes
    (10, 1): 2,  # PoD Hammerjump
    (10, 2): 2,  # PoD Area
    (5, 3): 2,  # Swamp right side chest
    (6, 3): 2,  # Swamp isolated pots
    (7, 3): 2,  # Swamp map chest
    (15, 4): 2,  # Ice refill & faries
    (7, 5): 2,  # Skull pot prison
    (10, 6): 2,  # PoD boss catwalk
    (4, 7): 2,  # Desert lobby upper
    (5, 7): 2,  # Desert right side chest
    (11, 7): 3,  # GT Stalfos + right side
    (12, 7): 2,  # GT rando room + falling bridge
    (13, 7): 2,  # GT right side portal room
    (2, 8): 2,  # HC guards + catwalk
    (7, 8): 2,  # Hera basement cage
    (12, 8): 2,  # GT Bobs room
    (11, 9): 2,  # GT Left side portals
    (13, 9): 2,  # GT invisible bridge
    (2, 10): 2,  # Mire left right bridge
    (9, 10): 2,  # Eastern Big Chest Overlook
    (10, 10): 2,  # Eastern Compass Chest
    (2, 11): 2,  # Mire BK door overlook
    (6, 11): 2,  # TR trap room
    (9, 11): 2,  # Eastern cannonball room
    (12, 11): 2,  # Thieves pots
    (15, 11): 2,  # Ice pots 2?
    (7, 12): 2,  # TR fire puzzle overlook
    (1, 13): 2,  # Mire BK chest overlook
    (6, 13): 2,  # TR entrance
    (11, 13): 2,  # TT BK chest
}

eg_tile_multiuse.update(eg_tile_multiuse_override)


# Doors data - From aerinon/ALttPDoorRandomizer
doors_data = {
    "Hyrule Castle Lobby W": (97, "We", "00"),
    "Hyrule Castle Lobby E": (97, "Ea", "00"),
    "Hyrule Castle Lobby WN": (97, "We", "00"),
    "Hyrule Castle Lobby S": (97, "So", "00"),
    "Hyrule Castle Lobby North Stairs": (97, "No", "00"),
    "Hyrule Castle West Lobby E": (96, "Ea", "01"),
    "Hyrule Castle West Lobby N": (96, "No", "01"),
    "Hyrule Castle West Lobby EN": (96, "Ea", "00"),
    "Hyrule Castle West Lobby S": (96, "So", "00"),
    "Hyrule Castle East Lobby W": (98, "We", "01"),
    "Hyrule Castle East Lobby N": (98, "No", "00"),
    "Hyrule Castle East Lobby NW": (98, "No", "01"),
    "Hyrule Castle East Lobby S": (98, "So", "00"),
    "Hyrule Castle East Hall W": (82, "We", "01"),
    "Hyrule Castle East Hall S": (82, "So", "00"),
    "Hyrule Castle East Hall SW": (82, "So", "01"),
    "Hyrule Castle West Hall E": (80, "Ea", "01"),
    "Hyrule Castle West Hall S": (80, "So", "01"),
    "Hyrule Castle Back Hall W": (1, "We", "01"),
    "Hyrule Castle Back Hall E": (1, "Ea", "01"),
    "Hyrule Castle Back Hall Down Stairs": (1, "Dn", "01"),
    "Hyrule Castle Throne Room N": (81, "No", "00"),
    "Hyrule Castle Throne Room South Stairs": (81, "So", "01"),
    "Hyrule Dungeon Map Room Up Stairs": (114, "Up", "00"),
    "Hyrule Dungeon Map Room Key Door S": (114, "So", "00"),
    "Hyrule Dungeon North Abyss Key Door N": (114, "No", "00"),
    "Hyrule Dungeon North Abyss South Edge": (114, "So", "01"),
    "Hyrule Dungeon North Abyss Catwalk Edge": (114, "So", "00"),
    "Hyrule Dungeon South Abyss North Edge": (130, "No", "01"),
    "Hyrule Dungeon South Abyss West Edge": (130, "We", "01"),
    "Hyrule Dungeon South Abyss Catwalk North Edge": (130, "No", "00"),
    "Hyrule Dungeon South Abyss Catwalk West Edge": (130, "We", "00"),
    "Hyrule Dungeon Guardroom Catwalk Edge": (129, "Ea", "00"),
    "Hyrule Dungeon Guardroom Abyss Edge": (129, "Ea", "01"),
    "Hyrule Dungeon Guardroom N": (129, "No", "01"),
    "Hyrule Dungeon Armory S": (113, "So", "01"),
    "Hyrule Dungeon Armory ES": (113, "Ea", "01"),
    "Hyrule Dungeon Armory Boomerang WS": (113, "We", "01"),
    "Hyrule Dungeon Armory Interior Key Door N": (113, "No", "00"),
    "Hyrule Dungeon Armory Interior Key Door S": (113, "So", "00"),
    "Hyrule Dungeon Armory Down Stairs": (113, "Dn", "01"),
    "Hyrule Dungeon Staircase Up Stairs": (112, "Up", "00"),
    "Hyrule Dungeon Staircase Down Stairs": (112, "Dn", "00"),
    "Hyrule Dungeon Cellblock Up Stairs": (128, "Up", "00"),
    "Sewers Behind Tapestry S": (65, "So", "00"),
    "Sewers Behind Tapestry Down Stairs": (65, "Dn", "00"),
    "Sewers Rope Room Up Stairs": (66, "Up", "00"),
    "Sewers Rope Room North Stairs": (66, "No", "00"),
    "Sewers Dark Cross South Stairs": (50, "So", "00"),
    "Sewers Dark Cross Key Door N": (50, "No", "00"),
    "Sewers Water S": (34, "So", "00"),
    "Sewers Water W": (34, "We", "00"),
    "Sewers Dark Aquabats ES": (33, "Ea", "00"),
    "Sewers Dark Aquabats N": (33, "No", "00"),
    "Sewers Key Rat S": (33, "So", "00"),
    "Sewers Key Rat NE": (33, "No", "00"),
    "Sewers Secret Room Key Door S": (17, "So", "00"),
    "Sewers Rat Path WS": (17, "We", "00"),
    "Sewers Rat Path WN": (17, "We", "00"),
    "Sewers Secret Room ES": (17, "Ea", "00"),
    "Sewers Secret Room EN": (17, "Ea", "00"),
    "Sewers Secret Room Up Stairs": (17, "Up", "00"),
    "Sewers Pull Switch Down Stairs": (2, "Dn", "01"),
    "Sewers Yet More Rats S": (2, "So", "01"),
    "Sewers Pull Switch N": (2, "No", "01"),
    "Sewers Pull Switch S": (2, "So", "01"),
    "Sanctuary N": (18, "No", "00"),
    "Sanctuary S": (18, "So", "00"),
    "Eastern Lobby S": (201, "So", "00"),
    "Eastern Lobby N": (201, "No", "00"),
    "Eastern Lobby Bridge S": (201, "So", "00"),
    "Eastern Lobby NW": (201, "No", "00"),
    "Eastern Lobby Left Ledge SW": (201, "So", "00"),
    "Eastern Lobby NE": (201, "No", "00"),
    "Eastern Lobby Right Ledge SE": (201, "So", "00"),
    "Eastern Lobby Bridge N": (201, "No", "00"),
    "Eastern Cannonball S": (185, "So", "00"),
    "Eastern Cannonball N": (185, "No", "00"),
    "Eastern Cannonball Ledge WN": (185, "We", "00"),
    "Eastern Cannonball Ledge Key Door EN": (185, "Ea", "00"),
    "Eastern Courtyard Ledge S": (169, "So", "00"),
    "Eastern Courtyard Ledge W": (169, "We", "00"),
    "Eastern Courtyard Ledge E": (169, "Ea", "00"),
    "Eastern East Wing W": (170, "We", "00"),
    "Eastern East Wing EN": (170, "Ea", "00"),
    "Eastern Pot Switch WN": (170, "We", "00"),
    "Eastern East Wing ES": (170, "Ea", "00"),
    "Eastern Map Balcony WS": (170, "We", "00"),
    "Eastern Pot Switch SE": (170, "So", "00"),
    "Eastern Map Room NE": (170, "No", "00"),
    "Eastern West Wing E": (168, "Ea", "00"),
    "Eastern West Wing WS": (168, "We", "00"),
    "Eastern Stalfos Spawn ES": (168, "Ea", "00"),
    "Eastern Stalfos Spawn NW": (168, "No", "00"),
    "Eastern Compass Room SW": (168, "So", "00"),
    "Eastern Compass Room EN": (168, "Ea", "00"),
    "Eastern Hint Tile WN": (168, "We", "00"),
    "Eastern Hint Tile EN": (168, "Ea", "01"),
    "Eastern Hint Tile Blocked Path SE": (168, "So", "00"),
    "Eastern Courtyard WN": (169, "We", "01"),
    "Eastern Courtyard EN": (169, "Ea", "01"),
    "Eastern Courtyard N": (169, "No", "00"),
    "Eastern Map Valley WN": (170, "We", "01"),
    "Eastern Map Valley SW": (170, "So", "00"),
    "Eastern Dark Square NW": (186, "No", "00"),
    "Eastern Dark Square Key Door WN": (186, "We", "00"),
    "Eastern Dark Square EN": (186, "Ea", "00"),
    "Eastern Dark Pots WN": (186, "We", "00"),
    "Eastern Big Key EN": (184, "Ea", "00"),
    "Eastern Big Key NE": (184, "No", "00"),
    "Eastern Darkness S": (153, "So", "00"),
    "Eastern Darkness NE": (153, "No", "00"),
    "Eastern Rupees SE": (153, "So", "00"),
    "Eastern Darkness Up Stairs": (153, "Up", "00"),
    "Eastern Attic Start Down Stairs": (218, "Dn", "00"),
    "Eastern Attic Start WS": (218, "We", "00"),
    "Eastern False Switches ES": (217, "Ea", "00"),
    "Eastern False Switches WS": (217, "We", "00"),
    "Eastern Cannonball Hell ES": (217, "Ea", "00"),
    "Eastern Cannonball Hell WS": (217, "We", "00"),
    "Eastern Single Eyegore ES": (216, "Ea", "00"),
    "Eastern Single Eyegore NE": (216, "No", "00"),
    "Eastern Duo Eyegores SE": (216, "So", "00"),
    "Eastern Duo Eyegores NE": (216, "No", "00"),
    "Eastern Boss SE": (200, "So", "00"),
    "Desert Main Lobby S": (132, "So", "00"),
    "Desert Main Lobby NW Edge": (132, "No", "00"),
    "Desert Main Lobby N Edge": (132, "No", "00"),
    "Desert Main Lobby NE Edge": (132, "No", "00"),
    "Desert Main Lobby E Edge": (132, "Ea", "00"),
    "Desert Dead End Edge": (116, "So", "00"),
    "Desert East Wing W Edge": (133, "We", "00"),
    "Desert East Wing N Edge": (133, "No", "00"),
    "Desert East Lobby S": (133, "So", "00"),
    "Desert East Lobby WS": (133, "We", "00"),
    "Desert East Wing ES": (133, "Ea", "00"),
    "Desert East Wing Key Door EN": (133, "Ea", "00"),
    "Desert Compass Key Door WN": (133, "We", "00"),
    "Desert Compass NE": (133, "No", "00"),
    "Desert Cannonball S": (117, "So", "00"),
    "Desert Arrow Pot Corner S Edge": (117, "So", "00"),
    "Desert Arrow Pot Corner W Edge": (117, "We", "00"),
    "Desert Arrow Pot Corner NW": (117, "No", "00"),
    "Desert Trap Room SW": (117, "So", "00"),
    "Desert North Hall SE Edge": (116, "So", "00"),
    "Desert North Hall SW Edge": (116, "So", "00"),
    "Desert North Hall W Edge": (116, "We", "00"),
    "Desert North Hall E Edge": (116, "Ea", "00"),
    "Desert North Hall NW": (116, "No", "00"),
    "Desert Map SW": (116, "So", "00"),
    "Desert North Hall NE": (116, "No", "00"),
    "Desert Map SE": (116, "So", "00"),
    "Desert Sandworm Corner S Edge": (115, "So", "00"),
    "Desert Sandworm Corner E Edge": (115, "Ea", "00"),
    "Desert Sandworm Corner NE": (115, "No", "00"),
    "Desert Bonk Torch SE": (115, "So", "00"),
    "Desert Sandworm Corner WS": (115, "We", "00"),
    "Desert Circle of Pots ES": (115, "Ea", "00"),
    "Desert Circle of Pots NW": (115, "No", "00"),
    "Desert Big Chest SW": (115, "So", "00"),
    "Desert West Wing N Edge": (131, "No", "00"),
    "Desert West Wing WS": (131, "We", "00"),
    "Desert West S": (131, "So", "00"),
    "Desert West Lobby ES": (131, "Ea", "00"),
    "Desert West Lobby NW": (131, "No", "00"),
    "Desert Fairy Fountain SW": (131, "So", "00"),
    "Desert Back Lobby S": (99, "So", "00"),
    "Desert Back Lobby NW": (99, "No", "00"),
    "Desert Tiles 1 SW": (99, "So", "00"),
    "Desert Tiles 1 Up Stairs": (99, "Up", "00"),
    "Desert Bridge Down Stairs": (83, "Dn", "00"),
    "Desert Bridge SW": (83, "So", "00"),
    "Desert Four Statues NW": (83, "No", "00"),
    "Desert Four Statues ES": (83, "Ea", "00"),
    "Desert Beamos Hall WS": (83, "We", "00"),
    "Desert Beamos Hall NE": (83, "No", "00"),
    "Desert Tiles 2 SE": (67, "So", "00"),
    "Desert Tiles 2 NE": (67, "No", "00"),
    "Desert Wall Slide SE": (67, "So", "00"),
    "Desert Wall Slide NW": (67, "No", "00"),
    "Desert Boss SW": (51, "So", "00"),
    "Hera Lobby S": (119, "So", "01"),
    "Hera Lobby Down Stairs": (119, "Dn", "01"),
    "Hera Lobby Key Stairs": (119, "Dn", "01"),
    "Hera Lobby Up Stairs": (119, "Up", "01"),
    "Hera Basement Cage Up Stairs": (135, "Up", "00"),
    "Hera Tile Room Up Stairs": (135, "Up", "00"),
    "Hera Tile Room EN": (135, "Ea", "00"),
    "Hera Tridorm WN": (135, "We", "00"),
    "Hera Tridorm SE": (135, "So", "00"),
    "Hera Torches NE": (135, "No", "00"),
    "Hera Beetles Down Stairs": (49, "Dn", "00"),
    "Hera Beetles WS": (49, "We", "00"),
    "Hera Startile Corner ES": (49, "Ea", "00"),
    "Hera Startile Corner NW": (49, "No", "00"),
    "Hera Startile Wide SW": (49, "So", "00"),
    "Hera Startile Wide Up Stairs": (49, "Up", "00"),
    "Hera 4F Down Stairs": (39, "Dn", "00"),
    "Hera 4F Up Stairs": (39, "Up", "00"),
    "Hera 5F Down Stairs": (23, "Dn", "00"),
    "Hera 5F Up Stairs": (23, "Up", "00"),
    "Hera Boss Down Stairs": (7, "Dn", "00"),
    "Tower Lobby S": (224, "So", "00"),
    "Tower Lobby NW": (224, "No", "00"),
    "Tower Gold Knights SW": (224, "So", "00"),
    "Tower Gold Knights EN": (224, "Ea", "00"),
    "Tower Room 03 WN": (224, "We", "00"),
    "Tower Room 03 Up Stairs": (224, "Up", "00"),
    "Tower Lone Statue Down Stairs": (208, "Dn", "00"),
    "Tower Lone Statue WN": (208, "We", "00"),
    "Tower Dark Maze EN": (208, "Ea", "00"),
    "Tower Dark Maze ES": (208, "Ea", "00"),
    "Tower Dark Chargers WS": (208, "We", "00"),
    "Tower Dark Chargers Up Stairs": (208, "Up", "00"),
    "Tower Dual Statues Down Stairs": (192, "Dn", "00"),
    "Tower Dual Statues WS": (192, "We", "00"),
    "Tower Dark Pits ES": (192, "Ea", "00"),
    "Tower Dark Pits EN": (192, "Ea", "00"),
    "Tower Dark Archers WN": (192, "We", "00"),
    "Tower Dark Archers Up Stairs": (192, "Up", "00"),
    "Tower Red Spears Down Stairs": (176, "Dn", "00"),
    "Tower Red Spears WN": (176, "We", "00"),
    "Tower Red Guards EN": (176, "Ea", "00"),
    "Tower Red Guards SW": (176, "So", "00"),
    "Tower Circle of Pots NW": (176, "No", "00"),
    "Tower Circle of Pots ES": (176, "Ea", "00"),
    "Tower Pacifist Run WS": (176, "We", "00"),
    "Tower Pacifist Run Up Stairs": (176, "Up", "00"),
    "Tower Push Statue Down Stairs": (64, "Dn", "01"),
    "Tower Push Statue WS": (64, "We", "01"),
    "Tower Catwalk ES": (64, "Ea", "01"),
    "Tower Catwalk North Stairs": (64, "No", "00"),
    "Tower Antechamber South Stairs": (48, "So", "00"),
    "Tower Antechamber NW": (48, "No", "00"),
    "Tower Altar SW": (48, "So", "00"),
    "Tower Altar NW": (48, "No", "00"),
    "Tower Agahnim 1 SW": (32, "So", "00"),
    "PoD Lobby S": (74, "So", "00"),
    "PoD Lobby N": (74, "No", "00"),
    "PoD Lobby NW": (74, "No", "00"),
    "PoD Lobby NE": (74, "No", "00"),
    "PoD Left Cage SW": (74, "So", "00"),
    "PoD Middle Cage S": (74, "So", "00"),
    "PoD Middle Cage SE": (74, "So", "00"),
    "PoD Left Cage Down Stairs": (74, "Dn", "00"),
    "PoD Middle Cage Down Stairs": (74, "Dn", "00"),
    "PoD Middle Cage N": (74, "No", "00"),
    "PoD Shooter Room Up Stairs": (9, "Up", "00"),
    "PoD Warp Room Up Stairs": (9, "Up", "00"),
    "PoD Pit Room S": (58, "So", "00"),
    "PoD Pit Room NW": (58, "No", "00"),
    "PoD Pit Room NE": (58, "No", "00"),
    "PoD Big Key Landing Down Stairs": (58, "Dn", "00"),
    "PoD Basement Ledge Up Stairs": (10, "Up", "00"),
    "PoD Arena Main SW": (42, "So", "00"),
    "PoD Arena Bridge SE": (42, "So", "00"),
    "PoD Arena Main NW": (42, "No", "00"),
    "PoD Arena Main NE": (42, "No", "00"),
    "PoD Arena Crystals E": (42, "Ea", "00"),
    "PoD Arena Ledge ES": (42, "Ea", "00"),
    "PoD Sexy Statue W": (43, "We", "00"),
    "PoD Sexy Statue NW": (43, "No", "00"),
    "PoD Map Balcony WS": (43, "We", "00"),
    "PoD Map Balcony South Stairs": (43, "So", "00"),
    "PoD Map Balcony ES": (43, "Ea", "00"),
    "PoD Fairy Pool WS": (43, "We", "00"),
    "PoD Conveyor North Stairs": (59, "No", "00"),
    "PoD Conveyor SW": (59, "So", "00"),
    "PoD Mimics 1 NW": (75, "No", "00"),
    "PoD Mimics 1 SW": (75, "So", "00"),
    "PoD Jelly Hall NW": (75, "No", "00"),
    "PoD Jelly Hall NE": (75, "No", "00"),
    "PoD Warp Hint SE": (75, "So", "00"),
    "PoD Falling Bridge SW": (26, "So", "00"),
    "PoD Falling Bridge WN": (26, "We", "00"),
    "PoD Falling Bridge EN": (26, "Ea", "00"),
    "PoD Big Chest Balcony W": (26, "We", "00"),
    "PoD Dark Maze EN": (25, "Ea", "00"),
    "PoD Dark Maze E": (25, "Ea", "00"),
    "PoD Compass Room WN": (26, "We", "00"),
    "PoD Compass Room SE": (26, "So", "00"),
    "PoD Harmless Hellway NE": (26, "No", "00"),
    "PoD Harmless Hellway SE": (26, "So", "00"),
    "PoD Compass Room W Down Stairs": (26, "Dn", "00"),
    "PoD Compass Room E Down Stairs": (26, "Dn", "00"),
    "PoD Dark Basement W Up Stairs": (106, "Up", "00"),
    "PoD Dark Basement E Up Stairs": (106, "Up", "00"),
    "PoD Dark Alley NE": (106, "No", "00"),
    "PoD Mimics 2 SW": (27, "So", "00"),
    "PoD Mimics 2 NW": (27, "No", "00"),
    "PoD Bow Statue SW": (27, "So", "00"),
    "PoD Bow Statue Down Ladder": (27, "So", "00"),
    "PoD Dark Pegs Up Ladder": (11, "No", "00"),
    "PoD Dark Pegs WN": (11, "We", "00"),
    "PoD Lonely Turtle SW": (11, "So", "00"),
    "PoD Lonely Turtle EN": (11, "Ea", "00"),
    "PoD Turtle Party ES": (11, "Ea", "00"),
    "PoD Turtle Party NW": (11, "No", "00"),
    "PoD Callback WS": (11, "We", "00"),
    "PoD Boss SE": (90, "So", "00"),
    "Swamp Lobby S": (40, "So", "00"),
    "Swamp Entrance Down Stairs": (40, "Dn", "00"),
    "Swamp Pot Row Up Stairs": (56, "Up", "00"),
    "Swamp Pot Row WN": (56, "We", "00"),
    "Swamp Pot Row WS": (56, "We", "00"),
    "Swamp Map Ledge EN": (55, "Ea", "00"),
    "Swamp Trench 1 Approach ES": (55, "Ea", "00"),
    "Swamp Trench 1 Nexus N": (55, "No", "01"),
    "Swamp Trench 1 Alcove S": (55, "So", "01"),
    "Swamp Trench 1 Key Ledge NW": (55, "No", "00"),
    "Swamp Trench 1 Departure WS": (55, "We", "00"),
    "Swamp Hammer Switch SW": (55, "So", "00"),
    "Swamp Hammer Switch WN": (55, "We", "00"),
    "Swamp Hub ES": (54, "Ea", "00"),
    "Swamp Hub S": (54, "So", "00"),
    "Swamp Hub WS": (54, "We", "00"),
    "Swamp Hub WN": (54, "We", "00"),
    "Swamp Hub Dead Ledge EN": (54, "Ea", "00"),
    "Swamp Hub North Ledge N": (54, "No", "00"),
    "Swamp Donut Top N": (70, "No", "00"),
    "Swamp Donut Top SE": (70, "So", "00"),
    "Swamp Donut Bottom NE": (70, "No", "00"),
    "Swamp Donut Bottom NW": (70, "No", "00"),
    "Swamp Compass Donut SW": (70, "So", "00"),
    "Swamp Crystal Switch EN": (53, "Ea", "00"),
    "Swamp Crystal Switch SE": (53, "So", "00"),
    "Swamp Shortcut NE": (53, "No", "00"),
    "Swamp Trench 2 Pots ES": (53, "Ea", "00"),
    "Swamp Trench 2 Blocks N": (53, "No", "01"),
    "Swamp Trench 2 Alcove S": (53, "So", "01"),
    "Swamp Trench 2 Departure WS": (53, "We", "00"),
    "Swamp Big Key Ledge WN": (53, "We", "00"),
    "Swamp West Shallows ES": (52, "Ea", "00"),
    "Swamp West Block Path Up Stairs": (52, "Up", "00"),
    "Swamp Barrier EN": (52, "Ea", "00"),
    "Swamp Attic Down Stairs": (84, "Dn", "00"),
    "Swamp Push Statue S": (38, "So", "00"),
    "Swamp Push Statue NW": (38, "No", "00"),
    "Swamp Push Statue NE": (38, "No", "00"),
    "Swamp Push Statue Down Stairs": (38, "Dn", "00"),
    "Swamp Shooters SW": (38, "So", "00"),
    "Swamp Shooters EN": (38, "Ea", "00"),
    "Swamp Left Elbow WN": (38, "We", "00"),
    "Swamp Left Elbow Down Stairs": (38, "Dn", "00"),
    "Swamp Right Elbow SE": (38, "So", "00"),
    "Swamp Right Elbow Down Stairs": (38, "Dn", "00"),
    "Swamp Drain Left Up Stairs": (118, "Up", "00"),
    "Swamp Drain WN": (118, "We", "01"),
    "Swamp Drain Right Up Stairs": (118, "Up", "00"),
    "Swamp Flooded Room Up Stairs": (118, "Up", "00"),
    "Swamp Flooded Room WS": (118, "We", "01"),
    "Swamp Basement Shallows NW": (118, "No", "00"),
    "Swamp Basement Shallows EN": (118, "Ea", "00"),
    "Swamp Basement Shallows ES": (118, "Ea", "00"),
    "Swamp Waterfall Room SW": (102, "So", "01"),
    "Swamp Waterfall Room NW": (102, "No", "01"),
    "Swamp Waterfall Room NE": (102, "No", "01"),
    "Swamp Refill SW": (102, "So", "01"),
    "Swamp Behind Waterfall SE": (102, "So", "01"),
    "Swamp Behind Waterfall Up Stairs": (102, "Up", "00"),
    "Swamp C Down Stairs": (22, "Dn", "00"),
    "Swamp C SE": (22, "So", "00"),
    "Swamp Waterway NE": (22, "No", "00"),
    "Swamp Waterway N": (22, "No", "00"),
    "Swamp Waterway NW": (22, "No", "00"),
    "Swamp I S": (22, "So", "00"),
    "Swamp T SW": (22, "So", "00"),
    "Swamp T NW": (22, "No", "00"),
    "Swamp Boss SW": (6, "So", "00"),
    "Skull 1 Lobby S": (88, "So", "00"),
    "Skull 1 Lobby WS": (88, "We", "00"),
    "Skull 1 Lobby ES": (88, "Ea", "00"),
    "Skull Map Room WS": (88, "We", "00"),
    "Skull Map Room SE": (88, "So", "00"),
    "Skull Pot Circle WN": (88, "We", "00"),
    "Skull Pull Switch EN": (88, "Ea", "00"),
    "Skull Pull Switch S": (88, "So", "00"),
    "Skull Big Chest N": (88, "No", "00"),
    "Skull Pinball NE": (104, "No", "00"),
    "Skull Pinball WS": (104, "We", "00"),
    "Skull Compass Room NE": (103, "No", "00"),
    "Skull Compass Room ES": (103, "Ea", "00"),
    "Skull Left Drop ES": (103, "Ea", "00"),
    "Skull Compass Room WS": (103, "We", "00"),
    "Skull Pot Prison ES": (87, "Ea", "00"),
    "Skull Pot Prison SE": (87, "So", "00"),
    "Skull 2 East Lobby SW": (87, "So", "00"),
    "Skull 2 East Lobby WS": (87, "We", "00"),
    "Skull 2 East Lobby NW": (87, "No", "00"),
    "Skull Big Key SW": (87, "So", "00"),
    "Skull Big Key EN": (87, "Ea", "00"),
    "Skull Lone Pot WN": (87, "We", "00"),
    "Skull Small Hall ES": (86, "Ea", "00"),
    "Skull Small Hall WS": (86, "We", "00"),
    "Skull 2 West Lobby S": (86, "So", "00"),
    "Skull 2 West Lobby ES": (86, "Ea", "00"),
    "Skull 2 West Lobby NW": (86, "No", "00"),
    "Skull X Room SW": (86, "So", "00"),
    "Skull 3 Lobby SW": (89, "So", "00"),
    "Skull 3 Lobby NW": (89, "No", "00"),
    "Skull 3 Lobby EN": (89, "Ea", "00"),
    "Skull East Bridge WN": (89, "We", "00"),
    "Skull East Bridge WS": (89, "We", "00"),
    "Skull West Bridge Nook ES": (89, "Ea", "00"),
    "Skull Star Pits SW": (73, "So", "00"),
    "Skull Star Pits ES": (73, "Ea", "00"),
    "Skull Torch Room WS": (73, "We", "00"),
    "Skull Torch Room WN": (73, "We", "00"),
    "Skull Vines EN": (73, "Ea", "00"),
    "Skull Vines NW": (73, "No", "00"),
    "Skull Spike Corner SW": (57, "So", "00"),
    "Skull Spike Corner ES": (57, "Ea", "00"),
    "Skull Final Drop WS": (57, "We", "00"),
    "Thieves Lobby S": (219, "So", "00"),
    "Thieves Lobby N Edge": (219, "No", "01"),
    "Thieves Lobby NE Edge": (219, "No", "01"),
    "Thieves Lobby E": (219, "Ea", "00"),
    "Thieves Big Chest Nook ES Edge": (219, "Ea", "01"),
    "Thieves Ambush S Edge": (203, "So", "01"),
    "Thieves Ambush SE Edge": (203, "So", "01"),
    "Thieves Ambush ES Edge": (203, "Ea", "01"),
    "Thieves Ambush EN Edge": (203, "Ea", "01"),
    "Thieves Ambush E": (203, "Ea", "00"),
    "Thieves BK Corner WN Edge": (204, "We", "01"),
    "Thieves BK Corner WS Edge": (204, "We", "01"),
    "Thieves BK Corner S Edge": (204, "So", "01"),
    "Thieves BK Corner SW Edge": (204, "So", "01"),
    "Thieves Rail Ledge W": (204, "We", "00"),
    "Thieves Rail Ledge NW": (204, "No", "00"),
    "Thieves BK Corner NE": (204, "No", "00"),
    "Thieves Compass Room NW Edge": (220, "No", "01"),
    "Thieves Compass Room N Edge": (220, "No", "01"),
    "Thieves Compass Room WS Edge": (220, "We", "01"),
    "Thieves Compass Room W": (220, "We", "00"),
    "Thieves Hallway SE": (188, "So", "00"),
    "Thieves Hallway NE": (188, "No", "00"),
    "Thieves Pot Alcove Mid WS": (188, "We", "00"),
    "Thieves Pot Alcove Bottom SW": (188, "So", "00"),
    "Thieves Conveyor Maze WN": (188, "We", "00"),
    "Thieves Hallway WS": (188, "We", "00"),
    "Thieves Pot Alcove Mid ES": (188, "Ea", "00"),
    "Thieves Conveyor Maze SW": (188, "So", "00"),
    "Thieves Pot Alcove Top NW": (188, "No", "00"),
    "Thieves Conveyor Maze EN": (188, "Ea", "00"),
    "Thieves Hallway WN": (188, "We", "00"),
    "Thieves Conveyor Maze Down Stairs": (188, "Dn", "00"),
    "Thieves Boss SE": (172, "So", "00"),
    "Thieves Spike Track ES": (187, "Ea", "00"),
    "Thieves Hellway NW": (187, "No", "00"),
    "Thieves Triple Bypass EN": (187, "Ea", "00"),
    "Thieves Spike Track WS": (187, "We", "00"),
    "Thieves Hellway Crystal ES": (187, "Ea", "00"),
    "Thieves Spike Track NE": (187, "No", "00"),
    "Thieves Triple Bypass SE": (187, "So", "00"),
    "Thieves Hellway Crystal EN": (187, "Ea", "00"),
    "Thieves Triple Bypass WN": (187, "We", "00"),
    "Thieves Spike Switch SW": (171, "So", "00"),
    "Thieves Spike Switch Up Stairs": (171, "Up", "00"),
    "Thieves Attic Down Stairs": (100, "Dn", "00"),
    "Thieves Attic ES": (100, "Ea", "00"),
    "Thieves Cricket Hall Left WS": (100, "We", "00"),
    "Thieves Cricket Hall Left Edge": (100, "Ea", "00"),
    "Thieves Cricket Hall Right Edge": (101, "We", "00"),
    "Thieves Cricket Hall Right ES": (101, "Ea", "00"),
    "Thieves Attic Window WS": (101, "We", "00"),
    "Thieves Basement Block Up Stairs": (69, "Up", "00"),
    "Thieves Basement Block WN": (69, "We", "00"),
    "Thieves Lonely Zazak WS": (69, "We", "00"),
    "Thieves Blocked Entry SW": (69, "So", "00"),
    "Thieves Lonely Zazak NW": (69, "No", "00"),
    "Thieves Lonely Zazak ES": (69, "Ea", "00"),
    "Thieves Blind's Cell WS": (69, "We", "00"),
    "Thieves Conveyor Bridge EN": (68, "Ea", "00"),
    "Thieves Conveyor Bridge ES": (68, "Ea", "00"),
    "Thieves Conveyor Bridge WS": (68, "We", "00"),
    "Thieves Big Chest Room ES": (68, "Ea", "00"),
    "Thieves Conveyor Block WN": (68, "We", "00"),
    "Thieves Trap EN": (68, "Ea", "00"),
    "Ice Lobby SE": (14, "So", "00"),
    "Ice Lobby WS": (14, "We", "00"),
    "Ice Jelly Key ES": (14, "Ea", "00"),
    "Ice Jelly Key Down Stairs": (14, "Dn", "00"),
    "Ice Floor Switch Up Stairs": (30, "Up", "00"),
    "Ice Floor Switch ES": (30, "Ea", "00"),
    "Ice Cross Left WS": (30, "We", "00"),
    "Ice Cross Top NE": (30, "No", "00"),
    "Ice Bomb Drop SE": (30, "So", "00"),
    "Ice Cross Bottom SE": (30, "So", "00"),
    "Ice Cross Right ES": (30, "Ea", "00"),
    "Ice Compass Room NE": (46, "No", "00"),
    "Ice Pengator Switch WS": (31, "We", "00"),
    "Ice Pengator Switch ES": (31, "Ea", "00"),
    "Ice Dead End WS": (31, "We", "00"),
    "Ice Big Key Down Ladder": (31, "So", "00"),
    "Ice Stalfos Hint SE": (62, "So", "00"),
    "Ice Conveyor NE": (62, "No", "00"),
    "Ice Conveyor SW": (62, "So", "00"),
    "Ice Bomb Jump NW": (78, "No", "00"),
    "Ice Bomb Jump EN": (78, "Ea", "00"),
    "Ice Narrow Corridor WN": (78, "We", "00"),
    "Ice Narrow Corridor Down Stairs": (78, "Dn", "00"),
    "Ice Pengator Trap Up Stairs": (110, "Up", "00"),
    "Ice Pengator Trap NE": (110, "No", "00"),
    "Ice Spike Cross SE": (94, "So", "00"),
    "Ice Spike Cross ES": (94, "Ea", "00"),
    "Ice Spike Cross WS": (94, "We", "00"),
    "Ice Firebar ES": (94, "Ea", "00"),
    "Ice Firebar Down Ladder": (94, "So", "00"),
    "Ice Spike Cross NE": (94, "No", "00"),
    "Ice Falling Square SE": (94, "So", "00"),
    "Ice Spike Room WS": (95, "We", "00"),
    "Ice Spike Room Down Stairs": (95, "Dn", "00"),
    "Ice Spike Room Up Stairs": (95, "Up", "00"),
    "Ice Hammer Block Down Stairs": (63, "Dn", "00"),
    "Ice Hammer Block ES": (63, "Ea", "00"),
    "Ice Tongue Pull WS": (63, "We", "00"),
    "Ice Tongue Pull Up Ladder": (63, "No", "00"),
    "Ice Freezors Up Ladder": (126, "No", "00"),
    "Ice Freezors Ledge ES": (126, "Ea", "00"),
    "Ice Tall Hint WS": (126, "We", "00"),
    "Ice Tall Hint EN": (126, "Ea", "00"),
    "Ice Tall Hint SE": (126, "So", "00"),
    "Ice Hookshot Ledge WN": (127, "We", "00"),
    "Ice Hookshot Balcony SW": (127, "So", "00"),
    "Ice Spikeball NW": (127, "No", "00"),
    "Ice Spikeball Up Stairs": (127, "Up", "00"),
    "Ice Lonely Freezor NE": (142, "No", "00"),
    "Ice Lonely Freezor Down Stairs": (142, "Dn", "00"),
    "Iced T EN": (174, "Ea", "00"),
    "Iced T Up Stairs": (174, "Up", "00"),
    "Ice Catwalk WN": (175, "We", "00"),
    "Ice Catwalk NW": (175, "No", "00"),
    "Ice Many Pots SW": (159, "So", "00"),
    "Ice Many Pots WS": (159, "We", "00"),
    "Ice Crystal Right ES": (158, "Ea", "00"),
    "Ice Crystal Left WS": (158, "We", "00"),
    "Ice Big Chest View ES": (158, "Ea", "00"),
    "Ice Crystal Right NE": (158, "No", "00"),
    "Ice Backwards Room SE": (158, "So", "00"),
    "Ice Backwards Room Down Stairs": (158, "Dn", "00"),
    "Ice Anti-Fairy Up Stairs": (190, "Up", "00"),
    "Ice Anti-Fairy SE": (190, "So", "00"),
    "Ice Switch Room NE": (190, "No", "00"),
    "Ice Switch Room ES": (190, "Ea", "00"),
    "Ice Switch Room SE": (190, "So", "00"),
    "Ice Refill WS": (191, "We", "00"),
    "Ice Antechamber NE": (206, "No", "00"),
    "Mire Lobby S": (152, "So", "00"),
    "Mire Post-Gap Down Stairs": (152, "Dn", "00"),
    "Mire 2 Up Stairs": (210, "Up", "00"),
    "Mire 2 NE": (210, "No", "00"),
    "Mire Hub SE": (194, "So", "00"),
    "Mire Hub ES": (194, "Ea", "00"),
    "Mire Hub E": (194, "Ea", "00"),
    "Mire Hub NE": (194, "No", "00"),
    "Mire Hub WN": (194, "We", "00"),
    "Mire Hub WS": (194, "We", "00"),
    "Mire Hub Right EN": (194, "Ea", "00"),
    "Mire Hub Top NW": (194, "No", "00"),
    "Mire Lone Shooter WS": (195, "We", "00"),
    "Mire Lone Shooter ES": (195, "Ea", "00"),
    "Mire Falling Bridge WS": (195, "We", "00"),
    "Mire Falling Bridge W": (195, "We", "00"),
    "Mire Failure Bridge E": (195, "Ea", "00"),
    "Mire Failure Bridge W": (195, "We", "00"),
    "Mire Falling Bridge WN": (195, "We", "00"),
    "Mire Map Spike Side EN": (195, "Ea", "00"),
    "Mire Map Spot WN": (195, "We", "00"),
    "Mire Crystal Dead End NW": (195, "No", "00"),
    "Mire Hidden Shooters SE": (178, "So", "00"),
    "Mire Hidden Shooters ES": (178, "Ea", "00"),
    "Mire Hidden Shooters WS": (178, "We", "00"),
    "Mire Cross ES": (178, "Ea", "00"),
    "Mire Hidden Shooters NE": (178, "No", "00"),
    "Mire Minibridge SE": (178, "So", "00"),
    "Mire Cross SW": (178, "So", "00"),
    "Mire Minibridge NE": (178, "No", "00"),
    "Mire BK Door Room EN": (178, "Ea", "01"),
    "Mire BK Door Room N": (178, "No", "00"),
    "Mire Spikes WS": (179, "We", "00"),
    "Mire Spikes SW": (179, "So", "00"),
    "Mire Spikes NW": (179, "No", "00"),
    "Mire Ledgehop SW": (179, "So", "00"),
    "Mire Ledgehop WN": (179, "We", "01"),
    "Mire Ledgehop NW": (179, "No", "00"),
    "Mire Bent Bridge SW": (163, "So", "00"),
    "Mire Bent Bridge W": (163, "We", "00"),
    "Mire Over Bridge E": (162, "Ea", "00"),
    "Mire Over Bridge W": (162, "We", "00"),
    "Mire Right Bridge SE": (162, "So", "00"),
    "Mire Left Bridge S": (162, "So", "00"),
    "Mire Left Bridge Down Stairs": (162, "Dn", "01"),
    "Mire Fishbone E": (161, "Ea", "00"),
    "Mire Fishbone SE": (161, "So", "00"),
    "Mire Spike Barrier NE": (177, "No", "00"),
    "Mire Spike Barrier SE": (177, "So", "00"),
    "Mire Spike Barrier ES": (177, "Ea", "00"),
    "Mire Square Rail WS": (177, "We", "00"),
    "Mire Square Rail NW": (177, "No", "00"),
    "Mire Lone Warp SW": (177, "So", "00"),
    "Mire Wizzrobe Bypass EN": (193, "Ea", "00"),
    "Mire Wizzrobe Bypass NE": (193, "No", "00"),
    "Mire Conveyor Crystal ES": (193, "Ea", "00"),
    "Mire Conveyor Crystal SE": (193, "So", "00"),
    "Mire Conveyor Crystal WS": (193, "We", "00"),
    "Mire Tile Room ES": (193, "Ea", "00"),
    "Mire Tile Room SW": (193, "So", "00"),
    "Mire Tile Room NW": (193, "No", "00"),
    "Mire Compass Room SW": (193, "So", "00"),
    "Mire Compass Room EN": (193, "Ea", "00"),
    "Mire Wizzrobe Bypass WN": (193, "We", "00"),
    "Mire Neglected Room NE": (209, "No", "00"),
    "Mire Conveyor Barrier NW": (209, "No", "00"),
    "Mire Conveyor Barrier Up Stairs": (209, "Up", "00"),
    "Mire Neglected Room SE": (209, "So", "00"),
    "Mire Chest View NE": (209, "No", "00"),
    "Mire BK Chest Ledge WS": (209, "We", "00"),
    "Mire Warping Pool ES": (209, "Ea", "00"),
    "Mire Torches Top Down Stairs": (151, "Dn", "00"),
    "Mire Torches Top SW": (151, "So", "00"),
    "Mire Torches Bottom NW": (151, "No", "00"),
    "Mire Torches Bottom ES": (151, "Ea", "00"),
    "Mire Attic Hint WS": (151, "We", "00"),
    "Mire Dark Shooters Up Stairs": (147, "Up", "00"),
    "Mire Dark Shooters SW": (147, "So", "00"),
    "Mire Block X NW": (147, "No", "00"),
    "Mire Dark Shooters SE": (147, "So", "00"),
    "Mire Key Rupees NE": (147, "No", "00"),
    "Mire Block X WS": (147, "We", "00"),
    "Mire Tall Dark and Roomy ES": (146, "Ea", "00"),
    "Mire Tall Dark and Roomy WN": (146, "We", "00"),
    "Mire Shooter Rupees EN": (146, "Ea", "00"),
    "Mire Tall Dark and Roomy WS": (146, "We", "00"),
    "Mire Crystal Right ES": (146, "Ea", "00"),
    "Mire Crystal Mid NW": (146, "No", "00"),
    "Mire Crystal Top SW": (146, "So", "00"),
    "Mire Crystal Left WS": (146, "We", "00"),
    "Mire Falling Foes ES": (145, "Ea", "00"),
    "Mire Falling Foes Up Stairs": (145, "Up", "00"),
    "Mire Firesnake Skip Down Stairs": (160, "Dn", "00"),
    "Mire Antechamber NW": (160, "No", "00"),
    "Mire Boss SW": (144, "So", "00"),
    "TR Main Lobby SE": (214, "So", "00"),
    "TR Lobby Ledge NE": (214, "No", "00"),
    "TR Compass Room NW": (214, "No", "00"),
    "TR Hub SW": (198, "So", "00"),
    "TR Hub SE": (198, "So", "00"),
    "TR Hub ES": (198, "Ea", "00"),
    "TR Hub EN": (198, "Ea", "00"),
    "TR Hub NW": (198, "No", "00"),
    "TR Hub NE": (198, "No", "00"),
    "TR Torches Ledge WS": (199, "We", "00"),
    "TR Torches WN": (199, "We", "00"),
    "TR Torches NW": (199, "No", "00"),
    "TR Roller Room SW": (183, "So", "00"),
    "TR Pokey 1 SW": (182, "So", "00"),
    "TR Tile Room SE": (182, "So", "00"),
    "TR Tile Room NE": (182, "No", "00"),
    "TR Refill SE": (182, "So", "00"),
    "TR Pokey 1 NW": (182, "No", "00"),
    "TR Chain Chomps SW": (182, "So", "00"),
    "TR Chain Chomps Down Stairs": (182, "Dn", "00"),
    "TR Pipe Pit Up Stairs": (21, "Up", "00"),
    "TR Pipe Pit WN": (21, "We", "00"),
    "TR Pipe Ledge WS": (21, "We", "00"),
    "TR Lava Dual Pipes EN": (20, "Ea", "00"),
    "TR Lava Dual Pipes WN": (20, "We", "00"),
    "TR Lava Dual Pipes SW": (20, "So", "00"),
    "TR Lava Island WS": (20, "We", "00"),
    "TR Lava Island ES": (20, "Ea", "00"),
    "TR Lava Escape SE": (20, "So", "00"),
    "TR Lava Escape NW": (20, "No", "00"),
    "TR Pokey 2 EN": (19, "Ea", "00"),
    "TR Pokey 2 ES": (19, "Ea", "00"),
    "TR Twin Pokeys NW": (36, "No", "00"),
    "TR Twin Pokeys SW": (36, "So", "00"),
    "TR Hallway NW": (36, "No", "00"),
    "TR Hallway WS": (36, "We", "00"),
    "TR Twin Pokeys EN": (36, "Ea", "00"),
    "TR Dodgers WN": (36, "We", "00"),
    "TR Hallway ES": (36, "Ea", "00"),
    "TR Big View WS": (36, "We", "00"),
    "TR Big Chest Entrance SE": (36, "So", "00"),
    "TR Big Chest NE": (36, "No", "00"),
    "TR Dodgers SE": (36, "So", "00"),
    "TR Dodgers NE": (36, "No", "00"),
    "TR Lazy Eyes SE": (35, "So", "00"),
    "TR Lazy Eyes ES": (35, "Ea", "00"),
    "TR Dash Room SW": (4, "So", "00"),
    "TR Dash Room ES": (4, "Ea", "00"),
    "TR Tongue Pull WS": (4, "We", "00"),
    "TR Tongue Pull NE": (4, "No", "00"),
    "TR Rupees SE": (4, "So", "00"),
    "TR Dash Room NW": (4, "No", "00"),
    "TR Crystaroller SW": (4, "So", "00"),
    "TR Crystaroller Down Stairs": (4, "Dn", "00"),
    "TR Dark Ride Up Stairs": (181, "Up", "00"),
    "TR Dark Ride SW": (181, "So", "00"),
    "TR Dash Bridge NW": (197, "No", "00"),
    "TR Dash Bridge SW": (197, "So", "00"),
    "TR Dash Bridge WS": (197, "We", "00"),
    "TR Eye Bridge NW": (213, "No", "00"),
    "TR Eye Bridge SW": (213, "So", "00"),
    "TR Crystal Maze ES": (196, "Ea", "00"),
    "TR Crystal Maze North Stairs": (196, "No", "00"),
    "TR Final Abyss South Stairs": (180, "So", "00"),
    "TR Final Abyss NW": (180, "No", "00"),
    "TR Boss SW": (164, "So", "00"),
    "GT Lobby S": (12, "So", "00"),
    "GT Lobby Left Down Stairs": (12, "Dn", "01"),
    "GT Lobby Up Stairs": (12, "Up", "00"),
    "GT Lobby Right Down Stairs": (12, "Dn", "01"),
    "GT Torch Up Stairs": (140, "Up", "00"),
    "GT Torch WN": (140, "We", "00"),
    "GT Hope Room Up Stairs": (140, "Up", "00"),
    "GT Hope Room EN": (140, "Ea", "00"),
    "GT Torch EN": (140, "Ea", "00"),
    "GT Hope Room WN": (140, "We", "00"),
    "GT Torch SW": (140, "So", "00"),
    "GT Big Chest NW": (140, "No", "00"),
    "GT Blocked Stairs Down Stairs": (140, "Dn", "00"),
    "GT Big Chest SW": (140, "So", "00"),
    "GT Bob's Room SE": (140, "So", "00"),
    "GT Tile Room WN": (141, "We", "00"),
    "GT Tile Room EN": (141, "Ea", "00"),
    "GT Speed Torch WN": (141, "We", "00"),
    "GT Speed Torch NE": (141, "No", "00"),
    "GT Speed Torch WS": (141, "We", "00"),
    "GT Pots n Blocks ES": (141, "Ea", "00"),
    "GT Speed Torch SE": (141, "So", "00"),
    "GT Crystal Conveyor NE": (157, "No", "00"),
    "GT Crystal Conveyor WN": (157, "We", "00"),
    "GT Compass Room EN": (157, "Ea", "00"),
    "GT Invisible Bridges WS": (157, "We", "00"),
    "GT Invisible Catwalk ES": (156, "Ea", "00"),
    "GT Invisible Catwalk WS": (156, "We", "00"),
    "GT Invisible Catwalk NW": (156, "No", "00"),
    "GT Invisible Catwalk NE": (156, "No", "00"),
    "GT Conveyor Cross EN": (139, "Ea", "00"),
    "GT Conveyor Cross WN": (139, "We", "00"),
    "GT Hookshot EN": (139, "Ea", "00"),
    "GT Hookshot NW": (139, "No", "00"),
    "GT Hookshot ES": (139, "Ea", "00"),
    "GT Map Room WS": (139, "We", "00"),
    "GT Hookshot SW": (139, "So", "00"),
    "GT Double Switch NW": (155, "No", "00"),
    "GT Double Switch EN": (155, "Ea", "00"),
    "GT Spike Crystals WN": (155, "We", "00"),
    "GT Warp Maze (Pits) ES": (155, "Ea", "00"),
    "GT Firesnake Room SW": (125, "So", "00"),
    "GT Warp Maze (Rails) NW": (125, "No", "00"),
    "GT Warp Maze (Rails) WS": (125, "We", "00"),
    "GT Petting Zoo SE": (125, "So", "00"),
    "GT Conveyor Star Pits EN": (123, "Ea", "00"),
    "GT Hidden Star ES": (123, "Ea", "00"),
    "GT DMs Room SW": (123, "So", "00"),
    "GT Falling Bridge WN": (124, "We", "00"),
    "GT Falling Bridge WS": (124, "We", "00"),
    "GT Randomizer Room ES": (124, "Ea", "00"),
    "GT Ice Armos NE": (28, "No", "00"),
    "GT Big Key Room SE": (28, "So", "00"),
    "GT Ice Armos WS": (28, "We", "00"),
    "GT Four Torches ES": (28, "Ea", "00"),
    "GT Four Torches NW": (28, "No", "00"),
    "GT Fairy Abyss SW": (28, "So", "00"),
    "GT Four Torches Up Stairs": (28, "Up", "00"),
    "GT Crystal Paths Down Stairs": (107, "Dn", "00"),
    "GT Crystal Paths SW": (107, "So", "00"),
    "GT Mimics 1 NW": (107, "No", "00"),
    "GT Mimics 1 ES": (107, "Ea", "00"),
    "GT Mimics 2 WS": (107, "We", "00"),
    "GT Mimics 2 NE": (107, "No", "00"),
    "GT Dash Hall SE": (107, "So", "00"),
    "GT Dash Hall NE": (107, "No", "00"),
    "GT Hidden Spikes SE": (91, "So", "00"),
    "GT Hidden Spikes EN": (91, "Ea", "00"),
    "GT Cannonball Bridge WN": (92, "We", "00"),
    "GT Cannonball Bridge SE": (92, "So", "00"),
    "GT Refill NE": (92, "No", "00"),
    "GT Cannonball Bridge Up Stairs": (92, "Up", "00"),
    "GT Gauntlet 1 Down Stairs": (93, "Dn", "00"),
    "GT Gauntlet 1 WN": (93, "We", "00"),
    "GT Gauntlet 2 EN": (93, "Ea", "00"),
    "GT Gauntlet 2 SW": (93, "So", "00"),
    "GT Gauntlet 3 NW": (93, "No", "00"),
    "GT Gauntlet 3 SW": (93, "So", "00"),
    "GT Gauntlet 4 NW": (109, "No", "00"),
    "GT Gauntlet 4 SW": (109, "So", "00"),
    "GT Gauntlet 5 NW": (109, "No", "00"),
    "GT Gauntlet 5 WS": (109, "We", "00"),
    "GT Beam Dash ES": (108, "Ea", "00"),
    "GT Beam Dash WS": (108, "We", "00"),
    "GT Lanmolas 2 ES": (108, "Ea", "00"),
    "GT Lanmolas 2 NW": (108, "No", "00"),
    "GT Quad Pot SW": (108, "So", "00"),
    "GT Quad Pot Up Stairs": (108, "Up", "00"),
    "GT Wizzrobes 1 Down Stairs": (165, "Dn", "00"),
    "GT Wizzrobes 1 SW": (165, "So", "00"),
    "GT Dashing Bridge NW": (165, "No", "00"),
    "GT Dashing Bridge NE": (165, "No", "00"),
    "GT Wizzrobes 2 SE": (165, "So", "00"),
    "GT Wizzrobes 2 NE": (165, "No", "00"),
    "GT Conveyor Bridge SE": (149, "So", "00"),
    "GT Conveyor Bridge EN": (149, "Ea", "00"),
    "GT Torch Cross WN": (150, "We", "00"),
    "GT Torch Cross ES": (150, "Ea", "00"),
    "GT Staredown WS": (150, "We", "00"),
    "GT Staredown Up Ladder": (150, "No", "00"),
    "GT Falling Torches Down Ladder": (61, "So", "00"),
    "GT Falling Torches NE": (61, "No", "00"),
    "GT Mini Helmasaur Room SE": (61, "So", "00"),
    "GT Mini Helmasaur Room WN": (61, "We", "00"),
    "GT Bomb Conveyor EN": (61, "Ea", "00"),
    "GT Bomb Conveyor SW": (61, "So", "00"),
    "GT Crystal Circles NW": (61, "No", "00"),
    "GT Crystal Circles SW": (61, "So", "00"),
    "GT Left Moldorm Ledge NW": (77, "No", "00"),
    "GT Validation WS": (77, "We", "00"),
    "GT Right Moldorm Ledge Down Stairs": (77, "Dn", "00"),
    "GT Moldorm Pit Up Stairs": (166, "Up", "00"),
    "GT Frozen Over ES": (76, "Ea", "00"),
    "GT Frozen Over Up Stairs": (76, "Up", "00"),
    "GT Brightly Lit Hall Down Stairs": (29, "Dn", "00"),
    "GT Brightly Lit Hall NW": (29, "No", "00"),
    "GT Agahnim 2 SW": (13, "So", "00"),
}

doors_data["Sewer Drop"] = (17, "Up", "00")
doors_data["Sanctuary Mirror Route"] = (18, "Up", "00")
doors_data["Skull Drop Entrance Top"] = (88, "Up", "00")
doors_data["Skull Drop Entrance Right"] = (104, "Up", "00")
doors_data["Skull Drop Entrance Left"] = (103, "Up", "00")
doors_data["Skull Drop Entrance Back"] = (86, "Up", "00")

dungeon_abv_to_name = {
    'Hyrule': 'Hyrule_Castle',
    'Sewers': 'Hyrule_Castle',
    'Eastern': 'Eastern_Palace',
    'Desert': 'Desert_Palace',
    'Hera': 'Tower_of_Hera',
    'Tower': 'Castle_Tower',
    'PoD': 'Palace_of_Darkness',
    'Swamp': 'Swamp_Palace',
    'Thieves': 'Thieves_Town',
    'Skull': 'Skull_Woods',
    'Ice': 'Ice_Palace',
    'Iced': 'Ice_Palace', # Iced T 
    'Mire': 'Misery_Mire',
    'TR': 'Turtle_Rock',
    'GT': 'Ganons_Tower',
}

# Inverse of regions_to_doors: exit name -> its region. "Sewer Drop" is in two regions: it is a randomizer exit of
# the region "Sewer Drop" and a tracker door in "Sewers Rat Path". The tracker door's region is used, so entering
# by that door starts the player in Sewers Rat Path
doors_to_regions: dict[str, str] = {door: region for region, doors in regions_to_doors.items() for door in doors}
doors_to_regions |= {door: region for region, door in DROP_ENTRANCES.items()}


# To add a manual entry, like a drop, it has to be added in all three structure
add_manual_drop("Ice Bomb Drop Hole", 0x1E, 0x3E)
add_manual_drop("Ice Crystal Block Hole", 0x9E, 0xBE)
add_manual_drop("Ice Falling Square Hole", 0x5E, 0x7E)
add_manual_drop("Ice Freezors Hole", 0x7E, 0x9E)
add_manual_drop("Ice Antechamber Hole", 0xCE, 0xDE)
add_manual_drop("PoD Pit Room Bomb Hole", 0x3A, 0x0A)
add_manual_drop("PoD Pit Room Freefall", 0x3A, 0x0A)
add_manual_drop("Swamp Attic Left Pit", 0x54, 0x34)
add_manual_drop("Swamp Attic Right Pit", 0x54, 0x34)
add_manual_drop("Skull Final Drop Hole", 0x39, 0x29)
add_manual_drop("Mire Torches Bottom Holes", 0x97, 0xD1)
add_manual_drop("Mire Torches Top Holes", 0x97, 0xD1)
add_manual_drop("Mire Attic Hint Hole", 0x97, 0xD1)
add_manual_drop("GT Bob's Room Hole", 0x8C, 0x1C)
add_manual_drop("GT Falling Torches Hole", 0x3D, 0x96)
add_manual_drop("GT Moldorm Hole", 0x4D, 0xA6)

# These are tiles which only have single paths through them and can be ignored when mapping
complex_tiles = {
    (7, 5): {
        "paths": [{"Skull Pot Prison ES", "Skull Pot Prison SE"}, {"Skull 2 East Lobby SW", "Skull 2 East Lobby WS"}],
    },
    (4, 1): {
        "paths": [{"TR Lava Escape SE", "TR Lava Escape NW"}, {"TR Lava Island WS", "TR Lava Island ES"}],
    },
    (10, 6): {
        "paths": [{"PoD Dark Basement E Up Stairs", "PoD Dark Basement W Up Stairs"}],
    },
    (5, 7): {
        "paths": [{"Desert Arrow Pot Corner W Edge", "Desert Arrow Pot Corner S Edge"}],
    },
    (2, 8): {
        "paths": [
            {"Hyrule Dungeon South Abyss North Edge", "Hyrule Dungeon South Abyss West Edge"},
            {"Hyrule Dungeon South Abyss Catwalk North Edge", "Hyrule Dungeon South Abyss Catwalk West Edge"},
        ],
    },
    (2, 10): {
        "paths": [{"Mire Over Bridge E", "Mire Over Bridge W"}],
    },
    (10, 10): {
        "paths": [{"Eastern Map Valley WN", "Eastern Map Valley SW"}],
    },
    (2, 11): {
        "paths": [{"Mire BK Door Room N", "Mire BK Door Room EN"}],
    },
    (9, 11): {
        "paths": [
            {"Eastern Canonball Ledge Key Door EN", "Eastern Canonball Ledge Key Door WN"},
            {"Eastern Canonball S", "Eastern Canonball N"},
        ],
    },
    (3, 12): {
        "paths": [{"Mire Failure Bridge W", "Mire Failure Bridge E"}],
    },
    (6, 13): {
        "paths": [{"TR Main Lobby SE", "TR Lobby Ledge NE"}],
    },
}

simple_tiles = {
    (2, 0),
    (4, 0),
    (11, 0),
    (15, 0),
    (16, 1),
    (14, 1),
    (12, 1),  # Ice armos
    (13, 1),
    (9, 1),
    (6, 1),
    (3, 1),
    (1, 2),
    (2, 2),
    (3, 2),
    (8, 2),  # Swamp lobby
    (15, 3),  # Ice H room
    (14, 3),  # Ice stalfos drop
    (11, 3),
    (9, 3),  # Moth drop
    (2, 3),
    (0, 3),
    (0, 4),
    (1, 4),
    (2, 4),
    (3, 4),
    (4, 4),  # TT big chest
    (9, 4),  # SW Torches
    (11, 4),
    (12, 4),
    (14, 4),
    (13, 5),
    (12, 5),
    (11, 5),
    (9, 5),
    (3, 5),
    (1, 5),
    (0, 5),
    (3, 6),
    (4, 6),
    (6, 6),
    (11, 6),
    (12, 6),
    (13, 6),
    (14, 6),
    (15, 7),
    (3, 7),
    (1, 7),
    (0, 7),
    (3, 8),
    (14, 8),
    (15, 9),
    (9, 9),
    (8, 9),
    (5, 9),
    (3, 9),
    (2, 9),
    (1, 9),
    (0, 10),
    (1, 10),
    (3, 10),
    (5, 10),
    (11, 10),
    (14, 10),
    (15, 10),
    (10, 11),
    (8, 11),
    (5, 11),
    (4, 11),
    (0, 11),
    (0, 12),
    (4, 12),
    (7, 12),
    (9, 12),
    (10, 13),
    (9, 13),
    (8, 13),
    (5, 13),
    (2, 13),
    (0, 13),
    (0, 14),
}
