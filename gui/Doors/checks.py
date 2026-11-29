"""The dungeon checks the tracker shows: where each is drawn, and the memory flag it sets when collected.

Built when the tracker starts. The flags come from the door randomizer's own tables (gui/Doors/randomizer.py).
So does where a key pot or key drop is drawn; chests, bosses and prizes are placed by data/new_location_data.py.

flags: (table, room, mask). The check is collected when any of them is set. Tables:
  "room"   the room's word of save data
  "pot"    the room's word of the randomizer's pot table
  "enemy"  the room's word of the randomizer's enemy drop table
  "prize"  the dungeon prizes word; room is unused

Chests, bosses and prizes set a bit in the room's save data. A key in a pot or dropped by an enemy sets a bit in
the randomizer's own pot or enemy table, numbered by the pot's or enemy's place in the room; the room's "key taken"
bit is listed for those as well, in case a version of the rom sets that instead.
"""

from types import SimpleNamespace
from typing import NamedTuple, TypedDict

from data.new_location_data import underworld_items
from gui.Doors.randomizer import dungeon_regions
from gui.Doors.rooms import SUPERTILES, room_of, tile_of

# After gui.Doors.randomizer, which makes these importable
from ALttPDoorRandomizer import PotShuffle  # noqa: E402
from ALttPDoorRandomizer.BaseClasses import PotFlags, PotItem, RegionType  # noqa: E402
from ALttPDoorRandomizer.MultiClient import location_table_boss, location_table_uw  # noqa: E402
from ALttPDoorRandomizer.Regions import valid_pot_location  # noqa: E402
from ALttPDoorRandomizer.source.dungeon.EnemyList import SpriteType, enemy_names, init_enemy_stats, valid_drop_location  # noqa: E402
from ALttPDoorRandomizer.source.rom.DataTables import get_uw_enemy_table  # noqa: E402

KINDS = ("chest", "prize")  # what is placed by data/new_location_data.py
# The keys dropped that are big keys: the rest are small
BIG_KEY_DROPS = {name for name, data in PotShuffle.key_drop_data.items() if str(data[3]).startswith("Big Key")}


class Check(TypedDict):
    tile: tuple[int, int]  # supertile
    x: int  # position in the supertile, 0..512
    y: int
    flags: list[tuple[str, int, int]]


def pot_place(pot) -> tuple[int, int]:
    """Where a pot is in its supertile, 0..512. The randomizer counts its place in half tiles across and two tiles
    down, with the odd row kept in x's top bit; a pot is two tiles wide."""
    return (pot.x & 0x7F) * 4 + 8, (pot.y * 2 + (pot.x >> 7)) * 8 + 8


def sprite_place(sprite) -> tuple[int, int]:
    """Where one of the randomizer's sprites stands in its supertile, 0..512: the middle of its tile."""
    return sprite.tile_x * 16 + 8, sprite.tile_y * 16 + 8


def key_drops() -> dict[str, Check]:
    """The keys in pots and dropped by enemies: where the randomizer has the pot or enemy, and the bit it sets,
    worked out as the randomizer's client does."""
    enemies = get_uw_enemy_table().room_map
    found: dict[str, Check] = {}
    for name, data in PotShuffle.key_drop_data.items():
        where = data[1]
        if isinstance(where, int):
            # A pot: its room
            room = where
            (index,) = [k for k, pot in enumerate(PotShuffle.vanilla_pots[room]) if pot.item == PotItem.Key]
            x, y = pot_place(PotShuffle.vanilla_pots[room][index])
            flag = ("pot", room, 0x8000 >> index)
        else:
            # An enemy: (address, room, its place in the room's list)
            assert isinstance(where, tuple)
            _, room, index = where
            x, y = sprite_place(enemies[room][index])
            # Overlords are in the enemy list but have no bit
            index -= sum(1 for sprite in enemies[room][:index] if sprite.sub_type == 0x07)
            flag = ("enemy", room, 0x8000 >> index)
        found[name] = {"tile": tile_of(room), "x": x, "y": y, "flags": [flag]}
    return found


# The randomizer's values for its Pottery setting, each with its name for it, and for Enemy Drops. Reduced and
# Clustered make checks of some of the dungeon pots, picked for each seed: they go by the value for every one
POTTERY = (
    ("none", "None"),
    ("keys", "Keys"),
    ("cave", "Cave"),
    ("cavekeys", "Cave+Keys"),
    ("dungeon", "Dungeon, Reduced, Clustered"),
    ("nonempty", "Nonempty"),
    ("lottery", "Lottery"),
)
ENEMY_DROPS = (("none", "None"), ("keys", "Keys"), ("underworld", "Underworld"))


class Drop(NamedTuple):
    """A pot, or an enemy, that some seeds make a check of. It is collected like a check, by its name, but is
    counted on its room and not drawn."""

    name: str  # as the randomizer's client names the check
    kind: str  # "pot" or "enemy": the table its bit is in, as in a check's flags
    room: int
    mask: int
    x: int  # in the supertile, 0..512
    y: int
    what: str  # what it is, as the randomizer names it: an enemy's kind, or "Pot" or "Large Block"
    modes: frozenset[str]  # the values of Pottery, or of Enemy Drops, that make it a check


def drops() -> dict[tuple[int, int], list[Drop]]:
    """The pots and the enemies that a value of Pottery or of Enemy Drops makes checks of: by supertile. Not the
    ones with a key, which are checks of their own. Each has its name and its bit as the randomizer's client works
    them out, in init_lookups."""
    found: dict[tuple[int, int], list[Drop]] = {}

    def add(name: str, kind: str, room: int, place: int, x: int, y: int, what: str, modes: frozenset[str]) -> None:
        tile = tile_of(room)
        if tile in SUPERTILES and modes:
            found.setdefault(tile, []).append(Drop(name, kind, room, 0x8000 >> place, x, y, what, modes))

    in_dungeons = {region.name for region in dungeon_regions()}

    def region(name: str, _player: int) -> SimpleNamespace:
        return SimpleNamespace(type=RegionType.Dungeon if name in in_dungeons else RegionType.Cave)

    # The randomizer's own test of a pot, asked of a seed with each value of Pottery
    seeds = {value: SimpleNamespace(pottery={1: value}, get_region=region) for value, _label in POTTERY}
    for room, pots in PotShuffle.vanilla_pots.items():
        for place, pot in enumerate(pots):
            # As create_pot_location in Regions.py has it. A pot over a switch is a check only with pots shuffled
            # too, which is not known here: it is left out, so a room's count can reach none
            if pot.item not in (PotItem.Key, PotItem.Hole, PotItem.Switch):
                what = "Large Block" if pot.flags & PotFlags.Block else "Pot"
                name = f"{pot.room} {what if what == 'Large Block' else f'Pot #{place + 1}'}"
                modes = frozenset(value for value, seed in seeds.items() if valid_pot_location(pot, set(), seed, 1))
                add(name, "pot", room, place, *pot_place(pot), what, modes)
    # And of an enemy, asked of a seed with every enemy's drop shuffled
    seed = SimpleNamespace(dropshuffle={1: "underworld"}, data_tables={1: SimpleNamespace(enemy_stats=init_enemy_stats())})
    for room, sprites in get_uw_enemy_table().room_map.items():
        place = 0
        for index, sprite in enumerate(sprites):
            # Overlords are in the list but have no bit
            if sprite.sub_type != SpriteType.Overlord:
                if valid_drop_location(sprite, index, seed, 1):
                    name = f"{sprite.region} Enemy #{index + 1}"
                    add(name, "enemy", room, place, *sprite_place(sprite), enemy_names[sprite.kind], frozenset({"underworld"}))
                place += 1
    return found


def read() -> dict[str, Check]:
    # From the randomizer's client: check -> (room, mask in the room's save data), and dungeon prize -> mask in
    # the prizes word
    in_rooms, prizes = location_table_uw, location_table_boss
    found = key_drops()
    for name, check in found.items():
        if name in in_rooms:
            check["flags"].append(("room", *in_rooms[name]))
    for tile, spots in sorted(underworld_items.items()):
        room = room_of(tile)
        for name, spot in spots.items():
            if spot["loc_type"] not in KINDS:
                continue
            flags: list[tuple[str, int, int]] = []
            if name in in_rooms:
                assert in_rooms[name][0] == room, f"{name}: drawn in room {room:#x}, flagged in {in_rooms[name][0]:#x}"
                flags.append(("room", room, in_rooms[name][1]))
            if name in prizes:
                flags.append(("prize", 0, prizes[name]))
            if flags:
                found[name] = {"tile": tile, "x": int(spot["x"]), "y": int(spot["y"]), "flags": flags}
    return {name: check for name, check in found.items() if check["tile"] in SUPERTILES}


checks = read()
DROPS = drops()
