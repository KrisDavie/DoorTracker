"""The items panel: which items are in it and where, the pictures that show what is held, and what a click changes. How
it is drawn is up to the desktop window (gui/qt/items_panel.py) and the web page (web/items.js).
"""

from dataclasses import dataclass
from pathlib import Path

from gui.Doors.logic import BOTTLES, MAGIC_BARS, OPEN_FLOODGATE, SHINING_LIGHT, ZELDA_DELIVERED
from gui.Doors.randomizer import FOLDER

PICTURES = FOLDER / "data" / "itemgfx"  # the randomizer's own, 32 pixels high
# The tracker's own pictures, for what the randomizer has none of: name -> file. From CodeTracker (data/attic/LICENSE)
OWN_PICTURES = {name: Path(__file__).parent.parent.parent / "data" / "attic" / f"{name}.png" for name in ("attic", "attic-opened")}
# item -> its picture's name, where that is not the item's
PICTURE_NAMES = {
    "Blue Boomerang": "Boomerang",
    "Bombs": "Bomb",
    "Bug Catching Net": "Bug Net",
    "Cane of Somaria": "Somaria",
    "Cane of Byrna": "Byrna",
    "Cape": "Magic Cape",
    "Titans Mitts": "Titans Mitt",
    "Red Shield": "Fire Shield",
    "Magic Upgrade (1/2)": "Half Magic",
    "Magic Upgrade (1/4)": "Quarter Magic",
    **dict.fromkeys(BOTTLES, "Bottle"),
    OPEN_FLOODGATE: "Whirlpool",
    ZELDA_DELIVERED: "Zelda (Head)",
    SHINING_LIGHT: "attic-opened",
}
SMALL_KEY_PICTURE, BIG_KEY_PICTURE, HEART_PICTURE = "Small Key", "Big Key", "Heart Container"


@dataclass(frozen=True)
class Slot:
    """One place in the grid, and the items that can be in it."""

    items: tuple[str, ...]
    together: bool = False  # the items share it; otherwise each takes the place of the one before
    start: str | None = None  # picture of what the player has in it from the start
    empty: str | None = None  # picture greyed out while none of its items is held, where that is not its first item's
    counted: bool = False  # each item is one more of the same thing, up to four: how many are held is put on it


@dataclass(frozen=True)
class SlotContents:
    """What a slot shows."""

    pictures: list[str]  # names: one, or two for a slot with both of the items that share it
    lit: bool  # False: greyed out
    count: int  # the number to put on the picture; 0 for none
    tip: str


def one(item: str) -> Slot:
    return Slot((item,))


# The grid of items in the game's menu, and what the menu shows apart from it: abilities and equipment
MENU = [
    [one("Bow"), Slot(("Blue Boomerang", "Red Boomerang"), together=True), one("Hookshot"), one("Bombs"), Slot(("Mushroom", "Magic Powder"), together=True)],
    [one("Fire Rod"), one("Ice Rod"), one("Bombos"), one("Ether"), one("Quake")],
    [one("Lamp"), one("Hammer"), Slot(("Shovel", "Ocarina"), together=True), one("Bug Catching Net"), one("Book of Mudora")],
    [Slot(tuple(BOTTLES), counted=True), one("Cane of Somaria"), one("Cane of Byrna"), one("Cape"), one("Magic Mirror")],
]
ABILITIES = [one("Pegasus Boots"), Slot(("Power Glove", "Titans Mitts")), one("Flippers"), one("Moon Pearl")]
UPGRADES = [Slot(tuple(MAGIC_BARS))]
EQUIPMENT = [
    Slot(("Fighter Sword", "Master Sword", "Tempered Sword", "Golden Sword")),
    Slot(("Blue Shield", "Red Shield", "Mirror Shield")),
    Slot(("Blue Mail", "Red Mail"), start="Green Mail"),
]
SLOTS = [slot for row in (*MENU, ABILITIES, EQUIPMENT, UPGRADES) for slot in row]
# Not items: what has been done, under the upgrades
DONE = [one(OPEN_FLOODGATE), Slot((SHINING_LIGHT,), empty="attic"), one(ZELDA_DELIVERED)]
# Every slot and its (row, column) in the panel's grid. To the right of the menu's own are a column of abilities, one
# of equipment, and one of upgrades and what has been done
PLACES = [
    *((slot, (row, column)) for row, slots in enumerate(MENU) for column, slot in enumerate(slots)),
    *((slot, (row, len(MENU[0]) + place)) for place, slots in enumerate((ABILITIES, EQUIPMENT, [*UPGRADES, *DONE])) for row, slot in enumerate(slots)),
]
HEARTS_PLACE = (len(EQUIPMENT), len(MENU[0]) + 1)  # under the equipment: how many hearts
# A counted slot's items are one item, however many of it
ITEMS = [item for slot in SLOTS for item in (*([slot.start] if slot.start else []), *(slot.items[:1] if slot.counted else slot.items))]
# The tracker's name for a dungeon -> what the keys strip calls it, in the order of the tabs
SHORT_NAMES = {
    "Hyrule_Castle": "HC",
    "Eastern_Palace": "EP",
    "Desert_Palace": "DP",
    "Tower_of_Hera": "TH",
    "Castle_Tower": "AT",
    "Palace_of_Darkness": "PD",
    "Swamp_Palace": "SP",
    "Skull_Woods": "SW",
    "Thieves_Town": "TT",
    "Ice_Palace": "IP",
    "Misery_Mire": "MM",
    "Turtle_Rock": "TR",
    "Ganons_Tower": "GT",
}


def picture_file(name: str) -> Path:
    """The file of a picture: one of the tracker's own, or else one of the randomizer's item pictures."""
    return OWN_PICTURES.get(name) or PICTURES / f"{name}.gif"


def is_shown(slot: Slot, mode: str) -> bool:
    """Whether the panel has a slot in a seed of this mode. Only a standard seed has Zelda to deliver."""
    return mode == "standard" or ZELDA_DELIVERED not in slot.items


def slot_contents(slot: Slot, held: frozenset[str]) -> SlotContents:
    """What a slot shows for the items held: the last of its items that is held, or both of two that share it. With
    none held, the picture the slot starts with, or its empty picture, or else its first item's."""
    held_items = [item for item in slot.items if item in held]
    shown = held_items if slot.together else held_items[-1:]
    return SlotContents(
        pictures=[PICTURE_NAMES.get(item, item) for item in shown] or [slot.start or slot.empty or PICTURE_NAMES.get(slot.items[0], slot.items[0])],
        lit=bool(held_items or slot.start),
        count=len(held_items) if slot.counted else 0,
        tip=", ".join(shown) or slot.start or slot.items[0],
    )


def states(slot: Slot) -> list[frozenset[str]]:
    """What can be held of a slot's items, in the order that clicking goes through."""
    if slot.together:
        first, second = slot.items
        return [frozenset(), frozenset({first}), frozenset({second}), frozenset({first, second})]
    # A better sword is held along with the lesser ones, as the game's own count has it
    return [frozenset(slot.items[:count]) for count in range(len(slot.items) + 1)]


def clicked(slot: Slot, held: frozenset[str], step: int) -> frozenset[str]:
    """What is held after a click on a slot (step 1) or a right click (step -1)."""
    choices = states(slot)
    held_in_slot = held & frozenset(slot.items)
    now = choices.index(held_in_slot) if held_in_slot in choices else 0
    return (held - held_in_slot) | choices[(now + step) % len(choices)]
