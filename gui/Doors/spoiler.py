"""Reads the door sections of a randomizer spoiler log into a SeedMap and door marks.

The result is shown with GraphModel.show_seed, the same as a seed's map read from the ROM.
"""

from collections.abc import Iterable

from data.doors_data import default_door_connections, default_one_way_connections, ladders, open_edges, spiral_staircases, straight_staircases
from gui.Doors.randomizer import doors_and_portals
from gui.Doors.rooms import DOORS
from gui.Doors.seed_map import SeedMap

TWO_WAY = (default_door_connections, spiral_staircases, straight_staircases, open_edges, ladders)
SECTIONS = ("Doors:", "Dungeon Lobbies:", "Door Types:")


def _door(text: str) -> str:
    """A door's name from a spoiler line. The log writes " (Dungeon)" after it, except with basic door shuffle."""
    text = text.strip()
    return text if text in DOORS else text.rsplit(" (", 1)[0]


def read(lines: Iterable[str]) -> tuple[SeedMap, dict[str, str]]:
    """(the seed's map, door -> its door type) from the lines of a spoiler log.

    A door the log does not list keeps its vanilla link, and an entrance it does not list keeps its vanilla door.
    The log has no boss placements in these sections, so the map's bosses are empty.
    """
    leads = dict(default_one_way_connections)
    for table in TWO_WAY:
        for a, b in table:
            leads[a], leads[b] = b, a
    entrances = {portal.name: portal.door.name for portal in doors_and_portals()[1]}
    marks: dict[str, str] = {}
    lone_big_key_doors = []  # big key doors the log names only one side of
    section = None
    for line in (line.strip() for line in lines):
        if line.endswith(":"):
            section = line if line in SECTIONS else None
        elif not line:
            continue
        elif section == "Doors:":
            for arrow in (" <=> ", " => ", " <= "):
                if arrow in line:
                    a, b = (_door(side) for side in line.split(arrow))
                    if arrow != " <= ":
                        leads[a] = b
                    if arrow != " => ":
                        leads[b] = a
                    break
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
    # The randomizer usually locks the far side of a big key door too, and the log does not say when it has not.
    # The far side is marked as locked unless the log gives it a type of its own
    for door in lone_big_key_doors:
        if door in leads:
            marks.setdefault(leads[door], "Big Key Door")
    return SeedMap(leads, entrances, {}), marks
