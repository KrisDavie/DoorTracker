"""Reads the door sections of a randomizer spoiler log into a SeedMap and door marks.

The result is shown with GraphModel.show_seed, the same as a seed's map read from the ROM.
"""

import re
from collections.abc import Iterable

from data.doors_data import (
    default_door_connections,
    default_one_way_connections,
    interior_doors,
    ladders,
    open_edges,
    spiral_staircases,
    straight_staircases,
)
from gui.Doors.randomizer import doors_and_portals
from gui.Doors.rooms import DOORS
from gui.Doors.seed_map import SeedMap

TWO_WAY = (default_door_connections, spiral_staircases, straight_staircases, open_edges, ladders)
SECTIONS = ("Doors:", "Dungeon Lobbies:", "Door Types:")
# Door inside a supertile -> the door on the other side of it. These are never shuffled, so they are not links
INTERIOR = {a: b for pair in interior_doors for a, b in (pair, pair[::-1])}
# What a multiworld log writes before each line of the door sections
PLAYER_PREFIX = re.compile(r"Player \d+: ")


def _door(text: str) -> str:
    """A door's name from a spoiler line. Some lines have " (Dungeon)" after the name: the right side of a Doors
    line, except with basic door shuffle. Three door names contain brackets themselves, so the suffix is only cut
    from text that is not a door's name."""
    text = text.strip()
    return text if text in DOORS else text.rsplit(" (", 1)[0]


def read(lines: Iterable[str]) -> tuple[SeedMap, dict[str, str]] | None:
    """(the seed's map, door -> its door type) from the lines of a spoiler log.

    None for text that has no "Doors:" section, and for a multiworld log, which lists every player's doors.
    A door the log does not list keeps its vanilla link, and an entrance it does not list keeps its vanilla door.
    The door sections have no boss placements, so the map's bosses are empty.
    """
    leads = dict(default_one_way_connections)
    for table in TWO_WAY:
        for a, b in table:
            leads[a], leads[b] = b, a
    entrances = {portal.name: portal.door.name for portal in doors_and_portals()[1]}
    marks: dict[str, str] = {}
    lone_big_key_doors = []  # big key doors the log names only one side of
    one_way = []  # (a, b) for each "a => b" line
    sources = set()  # doors the log gives a destination for
    decoupled = has_doors = False
    section = None
    for line in (line.strip() for line in lines):
        if line.startswith("Decouple Doors:"):
            decoupled = line.split(":", 1)[1].strip() == "Yes"
        elif line.endswith(":"):
            section = line if line in SECTIONS else None
            has_doors = has_doors or section == "Doors:"
        elif not line or section is None:
            continue
        elif PLAYER_PREFIX.match(line):
            return None
        elif section == "Doors:":
            # "a <=> b" for a pair joined both ways, "a => b" for a door that leads to another
            if " <=> " in line:
                a, b = (_door(side) for side in line.split(" <=> "))
                leads[a], leads[b] = b, a
                sources |= {a, b}
            elif " => " in line:
                a, b = (_door(side) for side in line.split(" => "))
                leads[a] = b
                sources.add(a)
                one_way.append((a, b))
        elif section == "Dungeon Lobbies:":
            lobby, door = line.split(": ", 1)
            entrances[lobby] = _door(door)
        elif section == "Door Types:":
            # "A <-> B (Dungeon) Type" for both sides of a door, "A (Dungeon) Type" for one
            names, _, kind = line.rpartition(") ")
            doors = [name.strip() for name in names.rsplit(" (", 1)[0].split(" <-> ")]
            for door in doors:
                marks[door] = kind
            if kind == "Big Key Door" and len(doors) == 1:
                lone_big_key_doors += doors
    if not has_doors:
        return None
    if not decoupled:
        # With coupled doors the log writes a pair as "a => b" when b is blocked as an exit (create_door_spoiler in
        # DoorShuffle.py). The pair is still joined both ways in the ROM. SeedMap.links keeps a pair when each door
        # leads to the other, or when b is one of the doors that never lead back
        for a, b in one_way:
            if b not in sources:
                leads[b] = a
    # The randomizer usually locks the far side of a big key door too, and the log does not say when it has not.
    # The far side is marked as locked unless the log gives it a type of its own
    for door in lone_big_key_doors:
        far_side = leads.get(door) or INTERIOR.get(door)
        if far_side is not None:
            marks.setdefault(far_side, "Big Key Door")
    return SeedMap(leads, entrances, {}), marks
