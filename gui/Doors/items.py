"""The contents of the items panel: its slots and their positions, the picture for each state, and what a click changes.
Drawn by gui/qt/items_panel.py and web/items.js.
"""

from dataclasses import dataclass
from pathlib import Path

from gui.Doors.logic import BOTTLES, MAGIC_BARS, OPEN_FLOODGATE, SHINING_LIGHT, ZELDA_DELIVERED
from gui.Doors.randomizer import FOLDER

PICTURES = FOLDER / "data" / "itemgfx"  # the randomizer's item pictures, 32 pixels high
# Pictures the randomizer does not have: name -> file. From CodeTracker (data/attic/LICENSE)
OWN_PICTURES = {name: Path(__file__).parent.parent.parent / "data" / "attic" / f"{name}.png" for name in ("attic", "attic-opened")}
# item -> picture name, for the items whose picture is not named after the item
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
    """One cell of the panel, and the items it can show."""

    items: tuple[str, ...]
    # True: the slot has two independent items, and either or both can be held.
    # False: items is an upgrade chain, in which holding one item means holding all the items before it
    together: bool = False
    # An item that the player has from the start and that is not in items (Green Mail). Its picture is shown lit while
    # none of items is held
    start: str | None = None
    # Picture shown greyed out while none of items is held. None: the first item's picture is used
    empty: str | None = None
    # True: items are interchangeable copies of one item (the bottles). The slot shows one picture, with the number held
    # drawn on it
    counted: bool = False


@dataclass(frozen=True)
class SlotContents:
    pictures: list[str]  # picture names: two if both items of a together slot are held, otherwise one
    lit: bool  # False: the pictures are drawn greyed out
    count: int  # number drawn on the picture. 0 for no number
    tip: str


def one(item: str) -> Slot:
    return Slot((item,))


# MENU holds the slots of the item grid in the game's menu, one list per row. ABILITIES, UPGRADES and EQUIPMENT hold the
# slots of the menu's other sections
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
# Slots for events the player has triggered, which are tracked like items. Not in SLOTS. Drawn below UPGRADES, in the
# same column
DONE = [one(OPEN_FLOODGATE), Slot((SHINING_LIGHT,), empty="attic"), one(ZELDA_DELIVERED)]
# (slot, (row, column)) for every slot in SLOTS and DONE. MENU's rows are on the left. To their right are three columns:
# ABILITIES, then EQUIPMENT, then UPGRADES followed by DONE
PLACES = [
    *((slot, (row, column)) for row, slots in enumerate(MENU) for column, slot in enumerate(slots)),
    *((slot, (row, len(MENU[0]) + place)) for place, slots in enumerate((ABILITIES, EQUIPMENT, [*UPGRADES, *DONE])) for row, slot in enumerate(slots)),
]
HEARTS_PLACE = (len(EQUIPMENT), len(MENU[0]) + 1)  # (row, column) of the heart count's cell, below the EQUIPMENT column
# The items that pictures.icon makes a 16x16 icon for: each slot's start and its items. A counted slot's items share
# one picture, so only its first item is listed
ITEMS =[item for slot in SLOTS for item in (*([slot.start] if slot.start else []), *(slot.items[:1] if slot.counted else slot.items))]
# dungeon -> its label in the keys row, in tab order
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
    """The file for a picture name: one of OWN_PICTURES, otherwise a randomizer item picture."""
    return OWN_PICTURES.get(name) or PICTURES / f"{name}.gif"


def is_shown(slot: Slot, mode: str) -> bool:
    """Whether the panel shows a slot in this mode. The Zelda slot is only shown in standard mode."""
    return mode == "standard" or ZELDA_DELIVERED not in slot.items


def slot_contents(slot: Slot, held: frozenset[str]) -> SlotContents:
    """What a slot shows, given the items held. A together slot shows every held item. Any other slot shows the last
    held item of slot.items. If none is held, the picture is slot.start, else slot.empty, else the first item's."""
    held_items = [item for item in slot.items if item in held]
    shown = held_items if slot.together else held_items[-1:]
    return SlotContents(
        pictures=[PICTURE_NAMES.get(item, item) for item in shown] or [slot.start or slot.empty or PICTURE_NAMES.get(slot.items[0], slot.items[0])],
        lit=bool(held_items or slot.start),
        count=len(held_items) if slot.counted else 0,
        tip=", ".join(shown) or slot.start or slot.items[0],
    )


def states(slot: Slot) -> list[frozenset[str]]:
    """The sets of a slot's items that can be held, in the order clicks cycle through them."""
    if slot.together:
        first, second = slot.items
        return [frozenset(), frozenset({first}), frozenset({second}), frozenset({first, second})]
    # An upgrade chain: each state holds an item together with every item before it. logic.items_held reports the game's
    # items the same way
    return [frozenset(slot.items[:count]) for count in range(len(slot.items) + 1)]


def clicked(slot: Slot, held: frozenset[str], step: int) -> frozenset[str]:
    """The items held after a click (step 1) or a right click (step -1) on a slot."""
    choices = states(slot)
    held_in_slot = held & frozenset(slot.items)
    now = choices.index(held_in_slot) if held_in_slot in choices else 0
    return (held - held_in_slot) | choices[(now + step) % len(choices)]
