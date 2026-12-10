"""The pictures drawn on the maps, cut from the files they are in. The desktop window cuts each one when it is first
drawn, and web/build.py cuts them all into the web page's files. Not imported by the web page itself, which has no PIL.
"""

import functools
from pathlib import Path

from PIL import Image, ImageDraw

from data.doors_sprite_data import CHICKEN, ITEM_SHEET_PATH, POT_PATH, all_icons
from data.room_bounds import room_bounds
from gui.Doors import bosses, items, kill_rooms
from gui.Doors.rooms import Tile

SUPERTILE = 512  # side of a supertile in the whole map's picture
ICON = 16  # side of an icon on a door


@functools.cache
def _read(path: Path) -> Image.Image:
    """A picture file, read once. Not to be drawn on: it is shared."""
    with Image.open(path) as picture:
        return picture.convert("RGBA")


def has_dead_rooms(tile: Tile) -> bool:
    """Whether a supertile has rooms that Trim Rooms paints over."""
    return bool(room_bounds.get(tile, {}).get("dead"))


def room(whole: Image.Image, tile: Tile, trimmed: bool = False) -> Image.Image:
    """A supertile's picture, cut from the picture of the whole map. trimmed: with its dead rooms painted over."""
    x, y = tile
    picture = whole.crop((x * SUPERTILE, y * SUPERTILE, (x + 1) * SUPERTILE, (y + 1) * SUPERTILE)).convert("RGB")
    if trimmed and has_dead_rooms(tile):
        bounds = room_bounds[tile]
        draw = ImageDraw.Draw(picture)
        for left, top, right, bottom in bounds["dead"]:
            draw.rectangle((left - 2, top - 2, right + 1, bottom + 1), fill=tuple(bounds["background"]))
    return picture


def item(name: str) -> Image.Image:
    """A picture in the items panel, by its name in items.py."""
    return _read(items.picture_file(name))


def icon(name: str) -> Image.Image | None:
    """An icon that can be put on a door. None for one with no picture, such as REACHABLE: a question mark, drawn by
    each UI as text."""
    if name in items.ITEMS or name == CHICKEN:
        # At half size, the size the game draws it, on black, like the sheet's icons
        whole = item(items.PICTURE_NAMES.get(name, name))
        half = whole.resize((whole.width // 2, whole.height // 2), Image.Resampling.NEAREST)
        picture = Image.new("RGBA", (ICON, ICON), "black")
        picture.alpha_composite(half, ((ICON - half.width) // 2, (ICON - half.height) // 2))
        return picture
    if name in all_icons:
        row, column = all_icons[name]
        return _read(ITEM_SHEET_PATH).crop((column * ICON, row * ICON, (column + 1) * ICON, (row + 1) * ICON))
    return None


def pot() -> Image.Image:
    """A pot on its stand, drawn in a check's square for a key in a pot, and beside a room's count of its pots."""
    return _read(POT_PATH).copy()


def boss(name: str) -> Image.Image:
    place = bosses.BOSSES.index(name)
    return _read(bosses.SHEET_PATH).crop((place * bosses.ICON, 0, (place + 1) * bosses.ICON, bosses.ICON))


def enemy(kind: str) -> Image.Image:
    """The picture of a kind of enemy, one of kill_rooms.PICKS."""
    return _read(kill_rooms.PICTURES / f"{kind}.png").copy()
