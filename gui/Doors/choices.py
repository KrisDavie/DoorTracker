"""What can be picked in the dialogs that put an icon on a door or add a supertile, and where each choice is in its
dialog. The desktop window and the web page both build their dialogs from this.
"""

from dataclasses import dataclass
from functools import cache

from data.doors_sprite_data import CHICKEN, REACHABLE, dungeon_lobbies
from data.vanilla_data import vanilla_layout_optimized
from data.worlds_data import World
from gui.Doors.rooms import SUPERTILES, Tile

Place = tuple[int, int]  # row and column

# The icons to put on a door, by row: the marks; the items, with the two keys; the equipment; the upgrades. The sheet's
# slash mark is not here: it is the first sword
ICON_ROWS = (
    ("Bomb Door", "Dash Door", "Trap Door", "Skull", "Checkmark", "Crossmark", "Peg Switch", "Blue Peg", "Orange Peg", "Drop"),
    ("Bow", "Blue Boomerang", "Red Boomerang", "Hookshot", "Bombs", "Mushroom", "Magic Powder", "Fire Rod", "Ice Rod", "Lamp"),
    ("Bombos", "Ether", "Quake", "Hammer", "Shovel", "Ocarina", "Bug Catching Net", "Book of Mudora", "Bottle", "Magic Mirror"),
    ("Cane of Somaria", "Cane of Byrna", "Cape", "Pegasus Boots", "Power Glove", "Titans Mitts", "Flippers", "Moon Pearl", "Key Door", "Big Key Door"),
    ("Fighter Sword", "Master Sword", "Tempered Sword", "Golden Sword", "Blue Shield", "Red Shield", "Mirror Shield", "Green Mail", "Blue Mail", "Red Mail"),
    ("Magic Upgrade (1/2)", "Magic Upgrade (1/4)"),
)
MOST_ENTRANCES = 4  # that a dungeon has


def ways_in(world: World) -> dict[str, int]:
    """The row of icons under ICON_ROWS, after a gap: icon -> its column. They are the dungeon's entrances and a place
    the player can get to, which is in the same column for every dungeon, and the chicken at the end."""
    entrances = {name: column for column, name in enumerate(dungeon_lobbies[world])}
    return {**entrances, REACHABLE: MOST_ENTRANCES, CHICKEN: len(ICON_ROWS[0]) - 1}


@dataclass(frozen=True)
class TilePage:
    """One dungeon's tab of the supertiles to add."""

    dungeon: str
    title: str
    layout: dict[Tile, Place]  # the original game's layout of the dungeon
    others: dict[Tile, Place]  # its supertiles that are not in that, in rows as wide, after a gap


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
