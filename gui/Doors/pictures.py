"""Crops the pictures drawn on the maps out of their source files. The desktop crops each one on first use. web/build.py
crops them all at build time: the web page has no PIL, so it does not import this module.
"""

import functools
from pathlib import Path

from PIL import Image, ImageDraw

from data.doors_sprite_data import CHICKEN, ITEM_SHEET_PATH, POT, POT_PATH, all_icons
from data.room_bounds import room_bounds
from gui.Doors import bosses, items, kill_rooms
from gui.Doors.rooms import SUPERTILE, Tile, has_dead_rooms

ICON = 16  # side of a door icon, in pixels


@functools.cache
def _read(path: Path) -> Image.Image:
    """A picture file as RGBA. The result is cached, so callers must not modify it."""
    with Image.open(path) as picture:
        return picture.convert("RGBA")


def room(whole: Image.Image, tile: Tile, trimmed: bool = False) -> Image.Image:
    """A supertile's picture, cropped from whole, the EG map picture. trimmed: paint over the supertile's dead rooms
    with its background colour."""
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
    """A 16x16 icon: a door icon, an item, CHICKEN or POT. None if the name has no picture. REACHABLE has none: the UIs
    draw it as "?"."""
    if name == POT:
        return _read(POT_PATH).copy()
    if name in items.ITEMS or name == CHICKEN:
        # Item pictures are twice the game's size. Halve them and put them on a black square, to match the icons
        # cropped from the icon sheet below
        whole = item(items.PICTURE_NAMES.get(name, name))
        half = whole.resize((whole.width // 2, whole.height // 2), Image.Resampling.NEAREST)
        picture = Image.new("RGBA", (ICON, ICON), "black")
        picture.alpha_composite(half, ((ICON - half.width) // 2, (ICON - half.height) // 2))
        return picture
    if name in all_icons:
        row, column = all_icons[name]
        return _read(ITEM_SHEET_PATH).crop((column * ICON, row * ICON, (column + 1) * ICON, (row + 1) * ICON))
    return None


def boss(name: str) -> Image.Image:
    place = bosses.BOSSES.index(name)
    return _read(bosses.SHEET_PATH).crop((place * bosses.ICON, 0, (place + 1) * bosses.ICON, bosses.ICON))


def enemy(kind: str) -> Image.Image:
    """kind: one of kill_rooms.PICKS."""
    return _read(kill_rooms.PICTURES / f"{kind}.png").copy()
