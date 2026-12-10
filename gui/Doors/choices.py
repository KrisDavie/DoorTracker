"""The contents and layout of the door icon picker and the supertile picker. Both UIs build their dialogs from this."""

from dataclasses import dataclass
from functools import cache

from data.doors_sprite_data import CHICKEN, REACHABLE, dungeon_lobbies
from data.vanilla_data import vanilla_layout_optimized
from data.worlds_data import World
from gui.Doors.rooms import SUPERTILES, Tile

Place = tuple[int, int]  # (row, column)

# The door icon picker's rows. "Slash Door" is left out: Fighter Sword is used for it
ICON_ROWS = (
    ("Bomb Door", "Dash Door", "Trap Door", "Skull", "Checkmark", "Crossmark", "Peg Switch", "Blue Peg", "Orange Peg", "Drop"),
    ("Bow", "Blue Boomerang", "Red Boomerang", "Hookshot", "Bombs", "Mushroom", "Magic Powder", "Fire Rod", "Ice Rod", "Lamp"),
    ("Bombos", "Ether", "Quake", "Hammer", "Shovel", "Ocarina", "Bug Catching Net", "Book of Mudora", "Bottle", "Magic Mirror"),
    ("Cane of Somaria", "Cane of Byrna", "Cape", "Pegasus Boots", "Power Glove", "Titans Mitts", "Flippers", "Moon Pearl", "Key Door", "Big Key Door"),
    ("Fighter Sword", "Master Sword", "Tempered Sword", "Golden Sword", "Blue Shield", "Red Shield", "Mirror Shield", "Green Mail", "Blue Mail", "Red Mail"),
    ("Magic Upgrade (1/2)", "Magic Upgrade (1/4)"),
)
MOST_ENTRANCES = 4  # the most entrances any dungeon has


def ways_in(world: World) -> dict[str, int]:
    """The picker's last row, shown below ICON_ROWS: icon -> column. The dungeon's entrances come first, then REACHABLE
    in column MOST_ENTRANCES for every dungeon, and CHICKEN in the last column."""
    entrances = {name: column for column, name in enumerate(dungeon_lobbies[world])}
    return {**entrances, REACHABLE: MOST_ENTRANCES, CHICKEN: len(ICON_ROWS[0]) - 1}


@dataclass(frozen=True)
class TilePage:
    """One dungeon's tab in the supertile picker."""

    dungeon: str
    title: str
    layout: dict[Tile, Place]  # the dungeon's vanilla layout
    others: dict[Tile, Place]  # the dungeon's other supertiles, in rows of the layout's width. Shown below the layout


@cache
def tile_pages() -> list[TilePage]:
    in_layouts = {tile for layout in vanilla_layout_optimized.values() for tile in layout["tiles"]}
    pages = []
    for dungeon, layout in vanilla_layout_optimized.items():
        if not layout["tiles"]:
            continue
        columns, rows = zip(*(placement["map_tile"] for placement in layout["tiles"].values()))
        left, top, width = min(columns), min(rows), max(columns) - min(columns) + 1
        others = [tile for tile in sorted(SUPERTILES) if tile not in in_layouts and SUPERTILES[tile].dungeon == dungeon]
        pages.append(
            TilePage(
                dungeon,
                "Other Lobby Tiles" if dungeon == "Lobbyable_Tiles" else dungeon.replace("_", " "),
                {tile: (placement["map_tile"][1] - top, placement["map_tile"][0] - left) for tile, placement in layout["tiles"].items()},
                {tile: divmod(place, width) for place, tile in enumerate(others)},
            )
        )
    return pages
