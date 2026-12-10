"""The contents and layout of the door icon picker and the supertile picker. Both UIs build their dialogs from this."""

from dataclasses import dataclass
from functools import cache

from data.doors_sprite_data import CHICKEN, REACHABLE, dungeon_lobbies
from data.vanilla_data import vanilla_layout_optimized
from data.worlds_data import World
from gui.Doors.rooms import SUPERTILES, Tile

Place = tuple[int, int]  # (row, column)

# The icon names in each row of the door icon picker. "Slash Door" is not offered: Fighter Sword marks a slash door
ICON_ROWS = (
    ("Bomb Door", "Dash Door", "Trap Door", "Skull", "Checkmark", "Crossmark", "Peg Switch", "Blue Peg", "Orange Peg", "Drop"),
    ("Bow", "Blue Boomerang", "Red Boomerang", "Hookshot", "Bombs", "Mushroom", "Magic Powder", "Fire Rod", "Ice Rod", "Lamp"),
    ("Bombos", "Ether", "Quake", "Hammer", "Shovel", "Ocarina", "Bug Catching Net", "Book of Mudora", "Bottle", "Magic Mirror"),
    ("Cane of Somaria", "Cane of Byrna", "Cape", "Pegasus Boots", "Power Glove", "Titans Mitts", "Flippers", "Moon Pearl", "Key Door", "Big Key Door"),
    ("Fighter Sword", "Master Sword", "Tempered Sword", "Golden Sword", "Blue Shield", "Red Shield", "Mirror Shield", "Green Mail", "Blue Mail", "Red Mail"),
    ("Magic Upgrade (1/2)", "Magic Upgrade (1/4)"),
)
MOST_ENTRANCES = 4  # the most entrances any dungeon has. ways_in puts REACHABLE in this column, after the entrances


def ways_in(world: World) -> dict[str, int]:
    """The last row of the door icon picker, below ICON_ROWS, as icon name -> column. The entrances in
    dungeon_lobbies[world] take the columns from 0. REACHABLE is always in column MOST_ENTRANCES, and CHICKEN is in
    the last column."""
    entrances = {name: column for column, name in enumerate(dungeon_lobbies[world])}
    return {**entrances, REACHABLE: MOST_ENTRANCES, CHICKEN: len(ICON_ROWS[0]) - 1}


@dataclass(frozen=True)
class TilePage:
    """One tab of the supertile picker: a dungeon, or "Other Lobby Tiles"."""

    dungeon: str
    title: str
    # The supertiles of the dungeon's vanilla layout, each at its (row, column) in that layout
    layout: dict[Tile, Place]
    # The dungeon's supertiles that are in no vanilla layout. They are in a second grid, which has as many columns as
    # layout and is filled row by row. The pickers draw it below layout
    others: dict[Tile, Place]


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
