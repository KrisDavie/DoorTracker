"""The pictures gui/Doors/pictures.py cuts for both UIs."""

from PIL import Image

from data.doors_sprite_data import REACHABLE
from gui.Doors import bosses, pictures
from gui.Doors.choices import ICON_ROWS
from gui.Doors.kill_rooms import PICKS
from gui.Doors.rooms import SUPERTILES


def test_every_icon_that_can_be_put_on_a_door_has_a_picture():
    for name in {name for row in ICON_ROWS for name in row} - {REACHABLE}:
        icon = pictures.icon(name)
        assert icon is not None and icon.size == (pictures.ICON, pictures.ICON), name
    assert pictures.icon(REACHABLE) is None


def test_every_boss_and_enemy_has_a_picture():
    assert {pictures.boss(name).size for name in bosses.BOSSES} == {(bosses.ICON, bosses.ICON)}
    for kind in PICKS:
        assert pictures.enemy(kind).width > 0


def test_a_trimmed_room_has_its_dead_rooms_painted_over():
    whole = Image.new("RGB", (16 * pictures.SUPERTILE, 16 * pictures.SUPERTILE), "white")
    tile = next(tile for tile in SUPERTILES if pictures.has_dead_rooms(tile))
    assert pictures.room(whole, tile).getcolors() == [(pictures.SUPERTILE**2, (255, 255, 255))]
    colours = pictures.room(whole, tile, trimmed=True).getcolors()
    assert colours is not None and len(colours) == 2
    plain = next(tile for tile in SUPERTILES if not pictures.has_dead_rooms(tile))
    assert pictures.room(whole, plain, trimmed=True).getcolors() == [(pictures.SUPERTILE**2, (255, 255, 255))]
