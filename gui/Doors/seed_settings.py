"""The seed's settings: what the seed was made with, as far as the tracker asks. Everything that depends on one of
them reads it from here: the rules, the kill rooms, the bosses and the counts of pots and enemies.

They are set in the window's Seed panel, and the ones the game can tell are set from the game. They are kept with
the map. What changes as the seed is played, like the items held or Zelda being delivered, is not a setting.
"""

from collections.abc import Mapping
from typing import Any

from gui.Doors.logic import EXPERT_ITEMS, HARD_ITEMS, ITEMS_AT, NO_SWORDS, PROGRESS_AT, SWORD, SWORDLESS, ZELDA_DELIVERED

# The randomizer's values for the settings that have more than two, each with its name for it
MODES = (("open", "Open"), ("standard", "Standard"), ("inverted", "Inverted"))
ITEM_FUNCTIONALITY = (("normal", "Normal"), ("hard", "Hard"), ("expert", "Expert"))
# Reduced and Clustered make checks of some of the dungeon pots, picked for each seed: they go by the value for
# every one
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
TRAP_DOOR_MODES = (
    ("vanilla", "No Removal"),
    ("optional", "Removed If Blocking Path"),
    ("boss", "Also Remove Boss Traps"),
    ("oneway", "Remove All Annoying Traps"),
)
# Setting -> its value in a seed made with the randomizer's own defaults. Named after the randomizer's settings
DEFAULTS: dict[str, Any] = {
    "mode": "open",  # one of MODES
    "swordless": False,
    "item_functionality": "normal",  # one of ITEM_FUNCTIONALITY
    "boss_shuffle": False,
    "enemy_shuffle": False,
    "decoupled_doors": False,
    # Whether door_type_mode is one that puts trap doors on other doors than the original game's: all or chaos
    "trap_door_shuffle": False,
    "trap_door_mode": "optional",  # one of TRAP_DOOR_MODES
    "pottery_mode": "none",  # one of POTTERY
    "enemy_drop_mode": "none",  # one of ENEMY_DROPS
}
# What the tracker has no setting for, and so takes as the randomizer's default wherever it is asked: the bow's
# mode, which in a retro seed has arrows to buy, and enemies' health, which a seed can shuffle


def facts(seed: Mapping[str, Any]) -> frozenset[str]:
    """What holds in a seed with these settings, by the names the rules ask for it by. They are asked for like
    items, so these are held along with the player's own."""
    found = set()
    if seed["swordless"]:
        found.add(SWORDLESS)
    if seed["item_functionality"] == "hard":
        found.add(HARD_ITEMS)
    elif seed["item_functionality"] == "expert":
        found.add(EXPERT_ITEMS)
    # Only a standard seed starts with Zelda still to deliver (init_open_mode_sram in the randomizer's Rom.py)
    if seed["mode"] != "standard":
        found.add(ZELDA_DELIVERED)
    return frozenset(found)


def read(save: bytes) -> dict[str, Any]:
    """The settings a game shows, from the ITEMS_LENGTH bytes of its save data at ITEMS_AT."""
    found: dict[str, Any] = {"swordless": save[SWORD - ITEMS_AT] == NO_SWORDS}
    if save[PROGRESS_AT - ITEMS_AT] < 2:
        # Zelda is still to deliver, which is only so in a standard seed. Once she is, the mode cannot be told
        found["mode"] = "standard"
    return found
