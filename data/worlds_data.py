from enum import Enum
from pathlib import Path

import data.new_location_data as location_data


class World(Enum):
    LightWorld = 0
    DarkWorld = 1
    UnderWorld = 2
    HyruleCastle = 3
    EasternPalace = 4
    DesertPalace = 5
    TowerOfHera = 6
    CastleTower = 7
    PalaceOfDarkness = 8
    SwampPalace = 9
    SkullWoods = 10
    ThievesTown = 11
    IcePalace = 12
    MiseryMire = 13
    TurtleRock = 14
    GanonsTower = 15
    OverWorld = 16


dungeon_worlds = {
    "Overworld": World.OverWorld,
    "Underworld": World.UnderWorld,
    "Hyrule_Castle": World.HyruleCastle,
    "Eastern_Palace": World.EasternPalace,
    "Desert_Palace": World.DesertPalace,
    "Tower_of_Hera": World.TowerOfHera,
    "Castle_Tower": World.CastleTower,
    "Palace_of_Darkness": World.PalaceOfDarkness,
    "Swamp_Palace": World.SwampPalace,
    "Skull_Woods": World.SkullWoods,
    "Thieves_Town": World.ThievesTown,
    "Ice_Palace": World.IcePalace,
    "Misery_Mire": World.MiseryMire,
    "Turtle_Rock": World.TurtleRock,
    "Ganons_Tower": World.GanonsTower,
}

MAPS_DIR = Path(__file__).parent / "maps"


worlds_data = {
    World.LightWorld: {
        "entrances": location_data.lightworld_coordinates,
        "locations": location_data.lightworld_items,
        "map_file": MAPS_DIR / "lightworld512.png",
        "map_image": None,
        "canvas_image": None,
    },
    World.DarkWorld: {
        "entrances": location_data.darkworld_coordinates,
        "locations": location_data.darkworld_items,
        "map_file": MAPS_DIR / "darkworld512.png",
        "map_image": None,
        "canvas_image": None,
    },
    World.OverWorld: {
        "entrances": {**location_data.lightworld_coordinates, **location_data.darkworld_coordinates},
        "locations": {
            **{
                k: {"x": v["x"] / 2, "y": v["y"] / 2, "loc_type": v["loc_type"]}
                for k, v in location_data.lightworld_items.items()
            },
            **{
                k: {"x": (v["x"] / 2) + 256, "y": v["y"] / 2, "loc_type": v["loc_type"]}
                for k, v in location_data.darkworld_items.items()
            },
        },
        "map_file": MAPS_DIR / "overworld.png",
    },
    World.UnderWorld: {
        "locations": location_data.underworld_items,
        "locations_bak": location_data.underworld_items,
        # "map_file": MAPS_DIR / "Underworld_Items_Trimmed_512.png",
        "map_file": None,
        "supertile_locs": [k for k, v in location_data.underworld_categories.items() if "Underworld" in v],
        "map_image": None,
        "canvas_image": None,
    },
}
