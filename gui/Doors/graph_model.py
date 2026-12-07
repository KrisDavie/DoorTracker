"""Map model for one dungeon tab: tracked rooms and links, blocks, positions. No UI code.

Rooms linked through facing doorways are joined wall to wall into a block, which moves as one piece.

Static room data is in rooms.py and the solvers are in layout.py.
Save format is compatible with the original grid tracker.
"""

import math
import random
from collections import defaultdict, deque
from collections.abc import Container, Mapping, Sequence
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Any

from data.doors_data import (
    complex_tiles,
    dark_tiles,
    doors_to_regions,
    dungeon_lobbies,
    interior_doors,
    mandatory_tiles,
    out_by_door,
    regions_to_doors,
    simple_tiles,
)
from data.doors_sprite_data import REACHABLE
from data.worlds_data import World, dungeon_worlds
from gui.Doors import layout, rooms, seed_settings
from gui.Doors.bosses import BOSS_ROOMS, beating
from gui.Doors.seed_map import OWN_BOSSES
from gui.Doors.checks import BIG_KEY_DROPS, Drop, checks
from gui.Doors.kill_rooms import KILL_CHECKS, KILL_ROOMS, NA, ROOMS_BY_TILE, clearing
from gui.Doors.layout import LINK_GAP, REPEL_RANGE, enclosing_circle
from gui.Doors.logic import BIG_KEYS, EITHER, ORANGE, STARTING_ITEMS, Rule, combine, holds
from gui.Doors.rules import (
    Condition,
    big_key_passages,
    check_regions,
    check_rules,
    crystals,
    door_kind_rules,
    events,
    boss_trap_doors,
    kept_trap_doors,
    open_trap_doors,
    original_trap_doors,
    passage_rules,
    seeded_rules,
)
from gui.Doors.rooms import (
    DEFAULT_DOORS,
    DOORS,
    DROP_ENDS,
    DROPS_IN,
    Box,
    EdgeKind,
    HOLES,
    Node,
    INTERIOR_DOORS,
    MANUAL_DROPS,
    MANUAL_REGIONS_ADDED,
    ONE_WAY,
    ROOM_LINKS,
    VALID_AUTO_LINKS,
    Rooms,
    Tile,
    door_direction,
    door_fraction,
    door_vector,
    entrance_only,
    supertile,
)

EVENTS = frozenset(events)  # what a rule can ask for that is done somewhere, not picked up
DOOR_KINDS = {"Bomb Door": "Bombable", "Dash Door": "Dashable"}  # a door's mark -> the randomizer's kind of door
CHECKS_BY_TILE: dict[Tile, list[str]] = defaultdict(list)
for _name, _check in checks.items():
    CHECKS_BY_TILE[_check["tile"]].append(_name)

# Geometry, in world units (canvas pixels at zoom 1.0)
THUMB = 128  # supertile thumbnail edge
CHECK_SIZE = 9.0  # side of a check's square, world units
ENEMY_SIZE = 8.0  # side of one of a kill room's enemies, world units
ENEMIES_ACROSS = 5  # the most of them in a row
COMPACT_W = 104  # pass-through tiles collapse to a pill
COMPACT_H = 26
JOIN_GAP = 4  # gap between joined rooms
LOBBY_REACH = 30  # how far from its door an entrance's marker is drawn
MARKER_HALF = 10  # half the side of a marker
MARKER_NAME = (30, 12, 26)  # an entrance's name by its marker: half its width, and how far from the marker's centre
SNAP = THUMB / 8  # grid for joined rooms along the shared wall


@dataclass(eq=False)
class Link:
    """A tracked connection between two doors. Compared by identity, not by its doors."""

    door: str
    linked_door: str
    join: bool | None = None  # True or False once joined or split by hand


@dataclass(frozen=True)
class LobbyDoor:
    """A door that is a way into the dungeon."""

    door: str
    lobby: str  # which entrance; also the icon drawn


@dataclass
class TileState:
    is_dark: bool
    has_been_lit: bool


@dataclass(frozen=True)
class Edge:
    """A line on the map between two doors or ports."""

    a: str
    b: str
    kind: EdgeKind
    link: Link | None = None  # the tracked link, if it is one
    both_ways: bool = False  # warps and holes only


@dataclass(frozen=True)
class Player:
    node: Node
    x: float  # position in the supertile, 0..512
    y: float


class DoorState(Enum):
    OPEN = "open"  # not linked yet, and the player can go out by it
    BLOCKED = "blocked"  # not linked yet, and the player's items do not let them go out by it
    UNROUTED = "unrouted"  # not linked yet, and the map does not lead to it
    LINKED = "linked"  # linked, or an entrance
    INTERIOR = "interior"


@dataclass(frozen=True)
class DoorDot:
    door: str
    x: float  # relative to the node's centre, world units
    y: float


@dataclass(frozen=True)
class CheckSpot:
    name: str  # in gui/Doors/checks.py
    x: float  # relative to the node's centre, world units
    y: float
    kind: str  # "pot" for a key in a pot, "enemy" for one an enemy drops, "big key" for a big key one drops


@dataclass(frozen=True)
class BossSpot:
    tile: Tile  # the boss room
    boss: str | None  # None until the player picks it
    x: float  # relative to the node's centre, world units
    y: float


@dataclass(frozen=True)
class EnemySpot:
    room: str  # the kill room, in gui/Doors/kill_rooms.py
    number: int  # the enemy's place in the room's list of sprites
    kind: str | None  # its kind, or NA; None for one not yet picked, in a seed with enemies shuffled
    picture: str | None  # the kind whose picture shows it, where it has a kind
    x: float  # relative to the node's centre, world units
    y: float


class CheckState(Enum):
    OPEN = "open"  # can be walked to and collected
    BLOCKED = "blocked"  # takes items the player does not hold, to collect or on every route to it
    UNROUTED = "unrouted"  # nothing on the map leads to it yet
    UNROUTED_BLOCKED = "unrouted, blocked"  # nor does the player hold the items it takes to collect


def plate_places(count: int, x: float, y: float, checks: Sequence[CheckSpot]) -> list[tuple[float, float]]:
    """Where the middles of this many of a kill room's enemies are drawn, relative to the node's centre: in rows
    centred on (x, y), kept inside the supertile and off the checks' squares.

    An enemy that drops a key stands where its check is drawn. The rows go above or below the checks in their
    way, whichever is nearer.
    """
    wide, tall = min(count, ENEMIES_ACROSS) * ENEMY_SIZE, -(-count // ENEMIES_ACROSS) * ENEMY_SIZE
    edge = THUMB / 2 - 2
    left = min(max(x - wide / 2, -edge), edge - wide)
    top = min(max(y - tall / 2, -edge), edge - tall)
    reach = CHECK_SIZE / 2

    def covered(top: float) -> bool:
        return any(left - reach < check.x < left + wide + reach and top - reach < check.y < top + tall + reach for check in checks)

    if covered(top):
        clear = [at for check in checks for at in (check.y + reach, check.y - reach - tall) if -edge <= at <= edge - tall and not covered(at)]
        top = min(clear, key=lambda at: abs(at - top), default=top)
    return [(left + (place % ENEMIES_ACROSS + 0.5) * ENEMY_SIZE, top + (place // ENEMIES_ACROSS + 0.5) * ENEMY_SIZE) for place in range(count)]


def regions_at(name: str) -> list[str]:
    """The regions going through a door puts you in. A region's own name gives that region."""
    found = doors_to_regions.get(name)
    # The randomizer names one passage after the region it leads to. Nothing arrives at a passage, so that name
    # is the region
    if found is None or (name in regions_to_doors and name not in DOORS):
        return [name]
    regions = [found]
    if name in MANUAL_REGIONS_ADDED:
        regions.append(MANUAL_REGIONS_ADDED[name])
    return regions


@dataclass(frozen=True)
class RepulsionShape:
    """What one block repels with, in world units."""

    circle: layout.Circle | None  # None when repelling wall to wall
    boxes: list[Box]  # its rooms
    reach: float  # of the push between circles, when there is one
    contact: float  # reach of the push between rooms
    fixed: bool  # pinned or held: it pushes other blocks but is not moved


@dataclass
class Blocks:
    """Nodes grouped into blocks by the joined links. A node on its own is a block of one."""

    root: dict[Node, Node] = field(default_factory=dict)  # node -> the node its block is named after
    offset: dict[Node, tuple[float, float]] = field(default_factory=dict)  # node -> (x, y) from its root
    members: dict[Node, list[Node]] = field(default_factory=dict)  # root -> its nodes
    joined: set[Link] = field(default_factory=set)  # links whose two rooms are joined at the doorway

    def of(self, node: Node) -> list[Node]:
        """Every node in the block this node is in."""
        return self.members.get(self.root.get(node, node), [node])


class GraphModel:
    """One dungeon tab: tracked data, blocks and positions."""

    def __init__(self, tab_world: World, settings: dict[str, bool]):
        self.tab_world = tab_world
        self.dungeon_name = [k for k, v in dungeon_worlds.items() if v == tab_world][0]
        self.settings = settings
        self.show_all_doors = False
        self.linking = False  # a link is being made: every door is shown, to pick its other end from
        self.auto_join = True
        self.spacing = float(REPEL_RANGE)  # repulsion reach
        self.leaf_pull = 2.5  # pull boost for blocks linked to a single other block
        self.repulsion = "rooms"  # "circles": each block repels as one enclosing circle
        self.items = STARTING_ITEMS  # what the player holds
        self._shown_rooms = rooms.Rooms(True, whole=self.is_hidden_dark)
        self.reset()

    @property
    def rooms(self) -> Rooms:
        """Room lookups as shown on the map: an unlit dark supertile is one card, whatever its parts."""
        return self._shown_rooms if self.settings.get("split_rooms", True) else rooms.WHOLE

    @property
    def enemy_shuffle(self) -> bool:
        """The seed has enemies shuffled: a kill room's are the ones the player picks."""
        return self.settings["enemy_shuffle"]

    @property
    def real_rooms(self) -> Rooms:
        """Room lookups by the supertiles' real parts, for recording where the player has been."""
        return rooms.SPLIT if self.settings.get("split_rooms", True) else rooms.WHOLE

    def reset(self) -> None:
        self.tiles: dict[Tile, TileState] = {}
        self.door_links: list[Link] = []
        self.lobby_doors: list[LobbyDoor] = []
        self.special_doors: dict[str, str] = {}  # door -> icon
        self.bosses: dict[Tile, str] = {}  # boss room -> its boss, as the player picked it or as the seed has it
        self.bosses_revealed: set[Tile] = set()  # the boss rooms that have had the seed's own boss: see reveal_bosses
        # (kill room, enemy's number) -> the kind the player picked for it: one of kill_rooms.PICKS, or NA
        self.enemies: dict[tuple[str, int], str] = {}
        self.revealed = False  # the map is the seed's own, put here by show_seed
        self.kept_expanded: set[Node] = set()  # see toggle_expanded
        self.sanc_dungeon = False

        self.pos: dict[Node, list[float]] = {}  # [x, y] of the supertile centre, world units
        self.fixed: set[Node] = set()  # pinned
        self.unsettled: set[Node] = set()  # new, movable by the incremental layout
        self.compact: set[Node] = set()
        self.blocks = Blocks()
        self.doors_available: set[str] = set()
        self._routed: dict[str, int] = {}  # regions the map leads to; see _find_reach
        # and those of them the player's items let them walk to, each with the crystal barriers that can be down
        self._reachable: dict[str, int] = {}
        self._held: frozenset[str] = frozenset()  # the items, and what the player can do with them; see _find_reach
        self._held_unrouted: frozenset[str] = frozenset()  # the same, for a check with no way to it
        self._routed_doors: set[str] = set()  # the doors and passages the map leads to
        self._passable_doors: set[str] = set()  # and those of them the player's items let them go out by
        self._unkilled: dict[str, set[int]] = {}  # kill room -> its enemies the player's items do not kill, by number
        self._kill_locked: set[str] = set()  # the ways out of a kill room that takes killing them
        self.player: Player | None = None
        self.visited: set[Node] = set()  # where the player has been; saved as reached_parts
        self.used_entrances: set[str] = set()  # see assumed()
        self._whole: set[Tile] = set()  # split supertiles shown whole; see nodes()
        self.provisional: dict[Tile, Node] = {}  # guessed from position when the supertile was added
        self.located: Node | None = None  # where the player is, once known
        self._sighted: Tile | None = None  # supertile of the last position report
        self._layout_signature: tuple | None = None
        self._join_rank: dict[Link, int] = {}  # join priority, lowest first
        self.held: set[Node] = set()  # being dragged
        self._damping: dict[Node, layout.Damping] = {}
        self._last_step = 0.0
        self._linked_doors: set[str] = set()
        self._piece_cache: dict[Node, list[Box]] = {}
        # Solver inputs that only change when the blocks are rebuilt; see _build_blocks
        self._settle_springs: list[layout.Spring] | None = None
        self._body_rects: dict[Node, list[layout.Rect]] = {}  # by block root
        for tile in mandatory_tiles[self.tab_world]:
            self._ensure_tile(tile)
        self.update()

    # ------------------------------------------------------------------ changes

    def untouched(self) -> bool:
        """Whether nothing has been tracked or added since reset(). A reset map already has its drop entrances."""
        fresh = GraphModel(self.tab_world, self.settings)

        def icons(model: GraphModel) -> dict[str, str]:
            # Not the original game's trap doors. Those are marked by the seed's settings as they were when the map
            # was made, which may not be as they are now
            return {door: icon for door, icon in model.special_doors.items() if door not in original_trap_doors}

        return not self.door_links and icons(self) == icons(fresh) and set(self.tiles) == set(fresh.tiles)

    def update(self) -> None:
        """Rebuild blocks and lay out new nodes. Call after any data change."""
        self._sync_model()
        self._layout()
        self._refresh_door_sets()

    def relayout(self) -> bool:
        """Full layout; pinned nodes stay. Returns True if nothing was placed before."""
        self._sync_model()
        self._optimise_join_order()
        before = self.bounds() if self.pos else None
        self._layout(full=True)
        if before is not None and not self.fixed:
            # Pinned nodes already hold the map in place; recentring would move them
            self._keep_centre(before)
        self._refresh_door_sets()
        return before is None

    def settle(self, iterations: int) -> None:
        """Run the solver in place for some iterations."""
        if not self.pos:
            return
        if self._settle_springs is None:
            # The same until the blocks are next rebuilt, and slow to work out: Simulate settles 60 times a second
            self._settle_springs = self._springs(self._layout_edges())
        self._relax(iterations=iterations, old_mobility=1.0, springs=self._settle_springs, cold=True)

    def _refresh_door_sets(self) -> None:
        self._linked_doors = set()
        for link in self.door_links:
            self._linked_doors.add(link.door)
            self._linked_doors.add(link.linked_door)
        for edge in self.edges():
            if edge.kind is EdgeKind.DROP:
                # Vanilla drop with its landing on the map counts as linked
                self._linked_doors.add(edge.a)
                self._linked_doors.add(edge.b)

    def add_link(self, door: str, linked_door: str) -> None:
        self.door_links.append(Link(door, linked_door))
        self.update()

    def remove_link(self, link: Link) -> None:
        self.door_links.remove(link)
        self.update()

    def toggle_join(self, link: Link) -> str | None:
        """Join or split the rooms on a link. Returns an error message or None."""
        if link in self.blocks.joined:
            link.join = False
            self.update()
            return None
        if self.join_offset(link.door, link.linked_door) is None:
            return "These two doors cannot be joined: only north/south and east/west doorways fit together"
        link.join = True
        self._sync_model()
        if link not in self.blocks.joined:
            link.join = None
            self._sync_model()
            return "Cannot join here: the rooms would land on top of rooms already in the block"
        self.update()
        return None

    def set_pinned(self, node: Node, pinned: bool) -> None:
        """Pin or unpin a node's whole block."""
        members = self.blocks.of(node)
        if pinned:
            self.fixed.update(members)
        else:
            self.fixed.difference_update(members)

    def nodes(self) -> list[Node]:
        """Nodes on the map.

        A part of a split supertile is included when it has a link, entrance or icon, the player has
        been in it, or a fixed drop/warp leads to it from another node. If no part qualifies, or the
        supertile is kept expanded, all parts are included.
        """
        split = [tile for tile in self.tiles if self.rooms.part_count(tile) > 1]
        shown = {Node(*tile) for tile in self.tiles if self.rooms.part_count(tile) == 1}
        self._whole = set()
        if split:
            # Not a trap door mark on one of the original game's trap doors: the seed's settings put those there
            # (see _ensure_tile), and they do not say the player has been to the door
            used = {door for door, icon in self.special_doors.items() if icon != "Trap Door" or door not in original_trap_doors}
            for link in self.door_links:
                used.update((link.door, link.linked_door))
            used.update(entry.door for entry in self.lobby_doors)
            for door in used:
                if door in DOORS and DOORS[door].tile in self.tiles:
                    shown.add(self.rooms.node(door))
            shown.update(node for node in self.visited if node.tile in self.tiles)
            shown.update(node for tile, node in self.provisional.items() if tile in self.tiles)
            shown.update(node for node in self.kept_expanded if node.tile in self.tiles)
            # Fixed drops and warps, as directed (from, to)
            fixed = []
            for link in ROOM_LINKS:
                if link.kind is not EdgeKind.HOLE or self.settings.get("vanilla_drops"):
                    fixed.append((link.a, link.b))
                    if link.both_ways:
                        fixed.append((link.b, link.a))
            if self.settings.get("vanilla_drops"):
                fixed += list(MANUAL_DROPS.items())
            leads = [(self.rooms.node(a), self.rooms.node(b)) for a, b in fixed]
            leads = [(a, b) for a, b in leads if a.tile in self.tiles and b.tile in self.tiles]
            grew = True
            while grew:
                grew = False
                for a, b in leads:
                    if a in shown and b not in shown:
                        shown.add(b)
                        grew = True
            for tile in split:
                parts = [Node(*tile, k) for k in range(self.rooms.part_count(tile))]
                if any(node in self.kept_expanded for node in parts):
                    shown.update(parts)
                elif not any(node in shown for node in parts):
                    # Unlit dark room: one placeholder node
                    shown.update(parts[:1] if self.is_hidden_dark(tile) else parts)
                    self._whole.add(tile)
        return [Node(*tile, k) for tile in self.tiles for k in range(self.rooms.part_count(tile)) if (*tile, k) in shown]

    def player_node(self, tile: Tile, x: float, y: float) -> Node:
        """Node for a position in a supertile. A guess: areas of different parts can overlap."""
        if self.real_rooms.part_count(tile) == 1:
            return Node(*tile)
        # Smallest containing area wins (a nook inside its lobby)
        best = None
        for k, boxes in enumerate(supertile(tile).areas):
            for left, top, right, bottom in boxes:
                if left <= x <= right and top <= y <= bottom:
                    area = (right - left) * (bottom - top)
                    if best is None or area < best[0]:
                        best = (area, k)
        return Node(*tile, best[1] if best else 0)

    def arrive(self, door: str) -> None:
        """Record that the player entered by this door; overrides any position guess."""
        if door not in DOORS:
            return
        node = self.real_rooms.node(door)
        self.located = node
        self.visited.add(node)
        self.provisional.pop(node.tile, None)
        if self.player is not None and self.player.node.tile == node.tile:
            self.player = replace(self.player, node=node)
        if self.assumed(door):
            self._use_entrance(door)

    def assumed(self, door: str) -> bool:
        """Whether a door is an entrance the map has without the player having used it.

        The drops into a dungeon and the mirror route into the sanctuary are put on the map as entrances because
        they are always there. That does not say the player can get to them, so one counts as a way in only once
        the player has come in by it, or has clicked it to say they can. Being seen in its room is not enough:
        the room may have a part that the entrance's part cannot be reached from.
        """
        return entrance_only(door) and door not in self.used_entrances

    def set_entrance_used(self, door: str, used: bool) -> None:
        """Say that the player can use one of those entrances, or take that back."""
        if used:
            self.used_entrances.add(door)
        else:
            self.used_entrances.discard(door)
        self.update()

    def dropped_in(self, tile: Tile, x: float, y: float) -> None:
        """The player fell into the dungeon from outside and landed here: by the nearest drop into this supertile."""
        drops = [d.door for d in self.lobby_doors if d.door in DROPS_IN and self.assumed(d.door) and DOORS[d.door].tile == tile]
        if drops:
            self._use_entrance(min(drops, key=lambda door: math.dist((DOORS[door].x * 512, DOORS[door].y * 512), (x, y))))

    def _use_entrance(self, door: str) -> None:
        self.used_entrances.add(door)
        self._find_reach()

    def locate(self, tile: Tile, x: float, y: float) -> Node | None:
        """Node the player is in, or None if not yet known.

        Uses the node set by arrive() while the player stays in that supertile. Otherwise guesses from
        position, but not on the first report in a split supertile: the tracker reports position
        before the door, so the guess waits one report.
        """
        if self.located is not None and self.located.tile == tile:
            return self.located
        self.located = None
        if self.real_rooms.part_count(tile) > 1 and self._sighted != tile:
            self._sighted = tile
            return None
        self._sighted = tile
        self.located = self.player_node(tile, x, y)
        self.visited.add(self.located)
        self.provisional.pop(tile, None)
        return self.located

    def move_player(self, tile: Tile, x: float, y: float) -> Node | None:
        """Put the player at a position in a supertile. Returns the node, or None while locate() does not know it."""
        node = self.locate(tile, x, y)
        if node is not None:
            self.player = Player(node, x, y)
        return node

    def clear_player(self) -> None:
        self.player = None

    def drag(self, node: Node, dx: float, dy: float) -> None:
        """Move a node's block, and hold it against the solver until drop()."""
        self.held = set(self.blocks.of(node))
        for member in self.held:
            self.pos[member][0] += dx
            self.pos[member][1] += dy

    def drop(self) -> None:
        """End a drag. The block stays where it was put, without being pinned."""
        self.unsettled -= self.held
        self.held = set()

    def unpin_all(self) -> None:
        self.fixed = set()

    def toggle_expanded(self, node: Node) -> None:
        """Keep a node expanded, or stop: it is never collapsed and its supertile shows every part."""
        self.kept_expanded ^= {node}
        self.update()

    def light(self, tile: Tile) -> bool:
        """Record that a dark supertile has been seen lit. Returns True if that is new."""
        state = self.tiles[tile]
        if state.has_been_lit:
            return False
        state.has_been_lit = True
        # The parts take the place of the single card the supertile was while unlit
        card = Node(*tile)
        for part in range(1, self.rooms.part_count(tile)):
            if card in self.pos:
                self.pos[Node(*tile, part)] = list(self.pos[card])
            if card in self.fixed:
                self.fixed.add(Node(*tile, part))
        self.update()
        return True

    def show_seed(self, links: list[tuple[str, str]], entrances: dict[str, str], marks: Mapping[str, str] | None = None) -> None:
        """This tab's dungeon as the seed made it, in place of the map that was there.

        links: the doors the seed joined, in every dungeon, as (door, the door it leads to).
        entrances: this dungeon's own, by name -> the door each comes in by.
        marks: door -> door type, in every dungeon, from a spoiler log. The ones on this dungeon's doors are set.
        What can be walked to from the entrances is this dungeon: the links there are kept, and every room is lit.
        A boss room still on the map keeps its boss, and a kill room its enemies.
        """
        used, bosses, bosses_revealed, enemies = self.used_entrances, self.bosses, self.bosses_revealed, self.enemies
        notes = {door: icon for door, icon in self.special_doors.items() if door not in self.lobby_door_names()}
        # The doors of rooms on the map that would be marked as trap doors on coming onto it, and have no icon: the
        # player took the mark off
        not_trap_doors = {door for door in kept_trap_doors(self.settings) if DOORS[door].tile in self.tiles and door not in self.special_doors}
        self.reset()
        self.used_entrances, self.revealed = used, True
        for name, door in entrances.items():
            self.add_lobby_door(door, name)
        self.door_links = [Link(door, leads_to) for door, leads_to in links]
        # The ROM read says nothing of holes: they are taken to land where the original game's do
        reached, _, gone_out_by = self._walk(self.lobby_door_names(), None, falls=True)
        # Keep a link if its door is an exit of a reached region, directly or through a dependent passage
        self.door_links = [link for link in self.door_links if link.door in gone_out_by]
        self.special_doors.update(notes)
        self.special_doors.update({door: icon for door, icon in (marks or {}).items() if doors_to_regions.get(door) in reached})
        self._sync_model()
        # A room with no doors is only fallen or warped into, so no link brings it onto the map
        for region, room in rooms.DOORLESS_ROOMS.items():
            if region in reached:
                self._ensure_tile(room.tile)
        if marks is not None:
            # A spoiler log names the trap doors the seed kept, but for the boss rooms' own, which it never names
            listed = original_trap_doors - boss_trap_doors
            not_trap_doors = (not_trap_doors - listed) | {door for door in listed if marks.get(door) != "Trap Door"}
        for door in not_trap_doors:
            if self.special_doors.get(door) == "Trap Door":
                del self.special_doors[door]
        for state in self.tiles.values():
            state.has_been_lit = True
        self.bosses = {tile: boss for tile, boss in bosses.items() if tile in self.tiles}
        self.bosses_revealed = bosses_revealed & set(self.tiles)
        self.enemies = {(room, number): kind for (room, number), kind in enemies.items() if KILL_ROOMS[room].tile in self.tiles}
        self.relayout()
        self._find_reach()

    def bosses_to_reveal(self) -> bool:
        """Whether a boss room on the map has not had the seed's own boss: see reveal_bosses."""
        return any(tile in BOSS_ROOMS and tile not in self.bosses_revealed for tile in self.tiles)

    def reveal_bosses(self, bosses: dict[Tile, str]) -> None:
        """Give each boss room on the map the seed's own boss, in place of any picked for it.

        bosses: boss rooms' bosses, as the seed has them.
        """
        rooms = {tile for tile in self.tiles if tile in BOSS_ROOMS}
        self.bosses |= {tile: bosses[tile] for tile in rooms if tile in bosses}
        self.bosses_revealed |= rooms
        self._find_reach()

    def add_tile(
        self,
        tile: Tile,
        has_been_lit: bool = False,
        at: tuple[float, float] | None = None,
        player: tuple[float, float] | None = None,
    ) -> bool:
        """Add a supertile. With player=(x, y), only the part at that position is shown at first."""
        if tile in self.tiles:
            return False
        self._ensure_tile(tile, has_been_lit=has_been_lit)
        if player is not None and self.real_rooms.part_count(tile) > 1:
            self.provisional[tile] = self.player_node(tile, *player)
        if at is not None:
            self.pos[Node(*tile)] = [at[0], at[1]]
        self.update()
        return True

    def remove_tile(self, tile: Tile) -> bool:
        """Remove a supertile and everything attached to it."""
        if tile in mandatory_tiles[self.tab_world] or tile not in self.tiles:
            return False
        doors = set(supertile(tile).doors)
        doors.discard("Sanctuary Mirror Route")
        self.door_links = [x for x in self.door_links if x.door not in doors and x.linked_door not in doors]
        self.lobby_doors = [x for x in self.lobby_doors if x.door not in doors]
        for door in doors:
            self.special_doors.pop(door, None)
        self.bosses.pop(tile, None)
        self.bosses_revealed.discard(tile)
        self.enemies = {(room, number): kind for (room, number), kind in self.enemies.items() if KILL_ROOMS[room].tile != tile}
        del self.tiles[tile]
        for node in [n for n in self.pos if n.tile == tile]:
            del self.pos[node]
        self.kept_expanded = {n for n in self.kept_expanded if n.tile != tile}
        self.fixed = {n for n in self.fixed if n.tile != tile}
        self.visited = {n for n in self.visited if n.tile != tile}
        self.provisional.pop(tile, None)
        if self.located is not None and self.located.tile == tile:
            self.located = None
        if self.player and self.player.node.tile == tile:
            self.player = None
        self.update()
        return True

    def annotate(self, door: str, icon: str, lobbies: Container[str]) -> None:
        """Put an icon on a door. Lobby icons also make the door an entrance, as do a drop and a place the player
        can get to. It takes the place of what the door had: an entrance is switched for another, or for an icon."""
        self.lobby_doors = [x for x in self.lobby_doors if x.door != door]
        if icon in lobbies or icon in ("Drop", REACHABLE):
            self.add_lobby_door(door, icon)
            if "Drop" in door:
                self.special_doors[door] = "Drop"
        else:
            self.special_doors[door] = icon
        self.update()

    def remove_annotation(self, door: str) -> None:
        if door == "Sanctuary Mirror Route":
            return
        self.lobby_doors = [x for x in self.lobby_doors if x.door != door]
        self.special_doors.pop(door, None)
        self.update()

    # ------------------------------------------------------- auto tracking entry

    def unlinkable(self, door: str) -> bool:
        """Whether the player does not link a door: a hole or where one lands, with holes landing where the
        original game's do."""
        return bool(self.settings.get("vanilla_drops")) and (door in MANUAL_DROPS or door in DROP_ENDS)

    def can_link(self, door: str, linked_door: str) -> bool:
        """Whether two doors can be linked by the player. A hole is linked only to where a hole lands, and nothing
        else is linked to there."""
        ends = {door, linked_door}
        if any(self.unlinkable(end) for end in ends):
            return False
        return bool(ends & set(MANUAL_DROPS)) == bool(ends & DROP_ENDS)

    def auto_add_door_link(self, door: str | None, linked_door: str | None) -> bool:
        for d in [door, linked_door] if not self.decoupled() else [door]:
            if d is None or self.has_target(d) or d in INTERIOR_DOORS or d in self.lobby_door_names():
                return False
        if door is None or linked_door is None:
            return False
        directions = {door_direction(door), door_direction(linked_door)}
        if directions not in VALID_AUTO_LINKS or not self.can_link(door, linked_door):
            return False
        self.add_link(door, linked_door)
        return True

    def auto_add_lobby(self, door: str | None) -> bool:
        current_lobbies = [x.lobby for x in self.lobby_doors]
        if (
            door is None
            or door in self.lobby_door_names()
            or door in INTERIOR_DOORS
            or door_direction(door) in ["No", "We", "Ea", "Up", "Dn"]
        ):
            return False
        lobby = None
        for possible_lobby in dungeon_lobbies[self.tab_world]:
            if possible_lobby not in current_lobbies:
                lobby = possible_lobby
                break
        if lobby is None:
            return False
        self.add_lobby_door(door, lobby)
        self.update()
        return True

    # ---------------------------------------------------------------- save / load

    def load(self, data: dict[str, Any]) -> bool:
        """Load one tab's section of a tracker file. Returns True if it had saved positions."""
        # Older files say "stack" and "stacked_links" for "join" and "joined_links"
        self.door_links = []
        for x in data.get("door_links", []):
            join = x.get("join", x.get("stack"))
            self.door_links.append(Link(x["door"], x["linked_door"], None if join is None else bool(join)))
        joins_saved = "joined_links" in data or "stacked_links" in data
        # joined_links holds positions in door_links
        self._join_rank = {}
        for rank, n in enumerate(data.get("joined_links", data.get("stacked_links")) or []):
            if 0 <= n < len(self.door_links):
                self._join_rank[self.door_links[n]] = rank
        self.lobby_doors = [LobbyDoor(x["door"], x["lobby"]) for x in data.get("lobby_doors", [])]
        self.special_doors = dict(data.get("special_doors", {}))
        self.revealed = bool(data.get("revealed"))
        self.bosses = {}
        for key, boss in (data.get("bosses") or {}).items():
            column, row = str(key).split("__")
            self.bosses[(int(column), int(row))] = boss
        self.bosses_revealed = {(int(column), int(row)) for column, row in (key.split("__") for key in data.get("bosses_revealed") or [])}
        self.enemies = {(room, int(number)): kind for room, picked in (data.get("enemies") or {}).items() for number, kind in picked.items()}
        self.used_entrances = set(data.get("used_entrances") or [])
        self.tiles = {}
        self.pos = {}
        self.fixed = set()
        self.unsettled = set()
        self.player = None
        self._layout_signature = None
        self._damping = {}
        for key, lit in data.get("tiles", {}).items():
            column, row = str(key).split("__")
            self._ensure_tile((int(column), int(row)), has_been_lit=bool(lit), mark_trap_doors=False)
        self.visited, self.provisional, self.located, self._sighted = set(), {}, None, None
        for key in data.get("reached_parts") or []:
            node = Node(*(int(x) for x in str(key).split("__")))
            if node.tile in self.tiles and node.part < self.real_rooms.part_count(node.tile):
                self.visited.add(node)
        self.kept_expanded = set()
        for key in data.get("expanded") or []:
            node = Node(*(int(x) for x in str(key).split("__")))
            if node.tile in self.tiles:
                self.kept_expanded.add(node)
        for key, value in (data.get("graph_layout") or {}).items():
            # Keys: "x__y" for part 0, "x__y__part" otherwise
            node = Node(*(int(x) for x in str(key).split("__")))
            if node.tile in self.tiles and node.part < self.rooms.part_count(node.tile):
                self.pos[node] = [float(value[0]), float(value[1])]
                if len(value) > 2 and value[2]:
                    self.fixed.add(node)
        had_positions = bool(self.pos)
        self._sync_model()
        if self.pos and not joins_saved:
            # File from before joins were saved: infer them from saved positions
            rank = 0
            for link in self.door_links:
                a, b = link.door, link.linked_door
                rel = self.join_offset(a, b)
                if rel is None:
                    continue
                na, nb = self.rooms.node(a), self.rooms.node(b)
                if na not in self.pos or nb not in self.pos:
                    continue
                if (
                    abs(self.pos[nb][0] - self.pos[na][0] - rel[0]) < 2
                    and abs(self.pos[nb][1] - self.pos[na][1] - rel[1]) < 2
                ):
                    self._join_rank[link] = rank
                    rank += 1
            self._build_blocks()
        if self.pos and all(n in self.pos for n in self.nodes()):
            # Keep saved positions, but re-seat blocks in case join offsets changed since the save
            for root, members in self.blocks.members.items():
                anchor = next((m for m in members if m in self.fixed), root)
                self._place_block(anchor, *self.pos[anchor])
            self._layout_signature = self._signature()
        else:
            self._optimise_join_order()
        self._layout(full=not self.pos)
        self._refresh_door_sets()
        return had_positions

    def save(self) -> dict[str, Any]:
        door_links = []
        for link in self.door_links:
            entry: dict[str, str | bool] = {"door": link.door, "linked_door": link.linked_door}
            if link.join is not None:
                entry["join"] = link.join
            door_links.append(entry)
        position = {link: n for n, link in enumerate(self.door_links)}
        enemies: dict[str, dict[int, str]] = {}
        for (room, number), kind in self.enemies.items():
            enemies.setdefault(room, {})[number] = kind
        return {
            "door_links": door_links,
            # Joined links as positions in door_links, in claim order, so load rebuilds the same blocks
            "joined_links": [position[link] for link in self._join_order() if link in self.blocks.joined],
            "lobby_doors": [{"door": x.door, "lobby": x.lobby} for x in self.lobby_doors],
            "tiles": {f"{t[0]}__{t[1]}": state.has_been_lit for t, state in self.tiles.items()},
            # Parts reached without a link (falls, warps) would otherwise be lost on reload
            "reached_parts": sorted(
                f"{n.x}__{n.y}__{n.part}"
                for n in self.visited | set(self.provisional.values())
                if n.tile in self.tiles and self.real_rooms.part_count(n.tile) > 1
            ),
            "special_doors": dict(self.special_doors),
            "bosses": {f"{x}__{y}": boss for (x, y), boss in self.bosses.items()},
            "bosses_revealed": sorted(f"{x}__{y}" for x, y in self.bosses_revealed),
            "enemies": enemies,
            "revealed": self.revealed,
            "used_entrances": sorted(self.used_entrances),
            "expanded": sorted(f"{n.x}__{n.y}__{n.part}" for n in self.kept_expanded),
            "graph_layout": {
                (f"{n.x}__{n.y}" if n.part == 0 else f"{n.x}__{n.y}__{n.part}"): [
                    round(p[0], 1),
                    round(p[1], 1),
                    n in self.fixed,
                ]
                for n, p in self.pos.items()
            },
        }

    # ------------------------------------------------- data, blocks, layout, forces

    def _ensure_tile(self, tile: Tile, has_been_lit: bool = False, mark_trap_doors: bool = True) -> None:
        """Put a supertile on the map, if it is not there.

        mark_trap_doors: mark its doors that the seed's settings take as trap doors, where the door has no icon.
            This is the only time they are marked: the settings changing later marks nothing and takes no mark
            off, and nor does the player taking one off. Not for a supertile read from a file, whose marks are
            in the file.
        """
        if tile in self.tiles:
            return
        self.tiles[tile] = TileState(tile in dark_tiles, has_been_lit)
        if mark_trap_doors:
            for door in kept_trap_doors(self.settings):
                if DOORS[door].tile == tile:
                    self.special_doors.setdefault(door, "Trap Door")

    def decoupled(self) -> bool:
        return self.settings["decoupled_doors"]

    def is_hidden_dark(self, tile: Tile) -> bool:
        state = self.tiles.get(tile)
        return bool(state and state.is_dark and not state.has_been_lit)

    def link_map(self) -> dict[str, str]:
        """door -> linked door, both directions unless doors are decoupled."""
        links = {}
        for link in self.door_links:
            links[link.door] = link.linked_door
            if not self.decoupled():
                links.setdefault(link.linked_door, link.door)
        return links

    def has_target(self, door: str) -> bool:
        for link in self.door_links:
            if link.door == door:
                return True
            if not self.decoupled() and link.linked_door == door:
                return True
        return False

    def lobby_door_names(self) -> list[str]:
        return [x.door for x in self.lobby_doors]

    def add_lobby_door(self, door: str, lobby: str) -> None:
        if door not in self.lobby_door_names():
            self.lobby_doors.append(LobbyDoor(door, lobby))
        self.special_doors[door] = lobby

    def _sync_model(self) -> None:
        """Add any supertile referenced by a link or lobby; refresh derived state."""
        used = [door for link in self.door_links for door in (link.door, link.linked_door)]
        used += [lobby.door for lobby in self.lobby_doors]
        for door in used:
            if door in DOORS:
                self._ensure_tile(DOORS[door].tile)

        # Drop entrances and the sanctuary mirror route are always entrances
        lobby_doors = self.lobby_door_names()
        for tile in list(self.tiles):
            for door in supertile(tile).doors:
                if door.startswith("Sanctuary") and not self.sanc_dungeon:
                    self.sanc_dungeon = True
                    if "Sanctuary Mirror Route" in DOORS:
                        self.add_lobby_door("Sanctuary Mirror Route", "Sanctuary_Mirror")
                if "Drop" in door and door in dungeon_lobbies[self.tab_world] and door not in lobby_doors:
                    self.add_lobby_door(door, door)

        # Add the supertiles that fixed connections lead to. That can show more parts, which lead further.
        while True:
            doors = self._reachable_doors(both_ways=False)
            led_to = {DOORS[door].tile for door in doors if door in DOORS} - set(self.tiles)
            if not led_to:
                break
            for tile in sorted(led_to):
                self._ensure_tile(tile)
        self.doors_available = self._reachable_doors()
        self._find_reach()

        self._piece_cache = {}
        self.compact = self._compact_nodes()
        self._piece_cache = {}
        self._build_blocks()

    def _reachable_doors(self, both_ways: bool = True) -> set[str]:
        """Doors reachable from the lobbies via regions, fixed connections and links.

        With both_ways=False, warps and drops are followed only the way they go. Which door dots are
        shown uses both ways; which supertiles are added to the map does not.
        """
        adjacency = defaultdict(set)
        for a, b in DEFAULT_DOORS.items():
            adjacency[a].add(b)
            if both_ways or a not in ONE_WAY:
                adjacency[b].add(a)
        # A dependent passage exits through its controller door
        for passage, door in out_by_door.items():
            adjacency[passage].add(door)
        for link in self.door_links:
            adjacency[link.door].add(link.linked_door)
            if not self.decoupled():
                adjacency[link.linked_door].add(link.door)

        seen = set()
        queue = deque()

        def push(name):
            if name not in seen:
                seen.add(name)
                queue.append(name)

        def drain():
            while queue:
                name = queue.popleft()
                if name in regions_to_doors:
                    for member in regions_to_doors[name]:
                        push(member)
                if name in doors_to_regions:
                    push(doors_to_regions[name])
                if name in MANUAL_REGIONS_ADDED:
                    push(MANUAL_REGIONS_ADDED[name])
                for other in adjacency.get(name, ()):
                    push(other)

        for lobby in self.lobby_doors:
            push(lobby.door)
        drain()

        # Nodes not reached from a lobby show all their doors
        for node in self.nodes():
            names = self.rooms.doors(node)
            if not any(name in seen for name in names):
                for name in names:
                    push(name)
                drain()
        return seen

    def _leads(self, falls: bool) -> dict[str, list[str]]:
        """Door or passage -> the doors and regions it comes out at, each only the way it goes.

        falls: whether a hole lands where it does in the original game.
        """
        leads = defaultdict(list)
        moved = set() if falls else HOLES
        for a, b in DEFAULT_DOORS.items():
            if a not in moved:
                leads[a].append(b)
        for a, b in interior_doors:
            leads[b].append(a)
        for link in self.door_links:
            ways = [(link.door, link.linked_door)]
            if not self.decoupled():
                ways.append((link.linked_door, link.door))
            for a, b in ways:
                # A fall is tracked as a link too, and nothing comes up out of a hole
                if b not in ONE_WAY:
                    leads[a].append(b)
        return leads

    def _walk(self, starts: list[str], items: frozenset[str] | None, falls: bool | None = None) -> tuple[dict[str, int], frozenset[str], set[str]]:
        """Walk from some doors as the randomizer does, going through each door and passage only the way it goes.

        Returns the regions reached, each with the crystal barriers that can be down on getting there (BLUE,
        ORANGE, or EITHER for both); what the player holds by the end: their items, and what gets done on the
        way, like draining the swamp; and the doors and passages gone out by, linked to anything or not.

        A door or passage is gone through when its crystal barrier, if it has one, is down and its rule is met,
        out of a boss room whose boss the player has picked, when that boss can be beaten, out of a kill room
        when its enemies can be killed, and by a door marked as a big key door or into Zelda's cell or Blind's,
        when the big key is held.
        What is reached stays reached. A rule can ask for a region reached, so every way out is tried again until
        no more is reached. Only then is what got done on the way counted, and every way out tried again: a rule
        can ask for something not done, and is asked before it is.

        items: what the player holds. None for no rules and no barriers.
        falls: whether a hole lands where it does in the original game. None for what the option says.
        """
        leads = self._leads(bool(self.settings.get("vanilla_drops")) if falls is None else falls)
        reached: dict[str, int] = {}
        held = items or frozenset()
        gone_out_by: set[str] = set()
        queue: deque[str] = deque()
        # Way out of a boss room -> what going past the boss picked for the room takes
        beaten = {way: beating(tile, boss, self.dungeon_name) for tile, room in BOSS_ROOMS.items() if (boss := self.boss_of(tile)) for way in room.ways}
        # The exits into Zelda's cell and Blind's cell (big_key_passages) need this dungeon's big key
        big_key = BIG_KEYS[self.dungeon_name]
        # Way out of a kill room -> what killing its enemies takes
        killed = {way: self.kill_rule(room) for way, room in self._kill_ways().items()}
        seeded, marked = self._seeded_rules(), self._mark_rules()
        # Doors a Trap Door mark blocks: all but the ones in open_trap_doors, which the randomizer keeps passable
        trapped = {door for door, icon in self.special_doors.items() if icon == "Trap Door" and door not in open_trap_doors}

        def arrive(name: str, down: int) -> None:
            for region in regions_at(name):
                if reached.get(region, 0) | down != reached.get(region, 0):
                    reached[region] = reached.get(region, 0) | down
                    queue.append(region)

        for start in starts:
            # A dungeon is entered with the orange barriers down
            arrive(start, EITHER if items is None else ORANGE)
        tried = None  # how much was reached when every way out was last tried again; it only ever grows
        while True:
            while queue:
                region = queue.popleft()
                down = reached[region]
                for way_out in regions_to_doors.get(region, ()):
                    # A dependent passage exits through its controller door. It uses that door's link and the rules
                    # the randomizer copies from a controller to its dependents: door kind and big key (bomb_rules
                    # and the bk_doors loop in Rules.py). A trap on the controller does not block the dependent:
                    # change_door_to_trap disconnects dependents only for a Normal controller, and both of those
                    # are trap exceptions. Everything else is looked up by the passage's own name
                    door = out_by_door.get(way_out, way_out)
                    # A way through a barrier takes its colour down, and leaves it down. The way back from hitting
                    # a crystal switch leaves whichever the player likes
                    barrier = crystals.get(way_out, 0)
                    rules = (
                        passage_rules.get(way_out, True),
                        seeded.get(way_out, True),
                        marked.get(door, True),
                        way_out not in trapped,
                        beaten.get(way_out, True),
                        killed.get(way_out, True),
                        big_key if way_out in big_key_passages else True,
                    )
                    if items is None or ((not barrier or down & barrier) and all(holds(rule, held, reached) for rule in rules)):
                        # The door is recorded too: door_state() reads this set to draw the door's dot
                        gone_out_by.update((way_out, door))
                        for target in leads.get(door, ()):
                            arrive(target, barrier or down)
            if items is None:
                break
            now = (len(reached), sum(reached.values()))
            if now == tried:
                done = {event for event, (region, rule) in events.items() if region in reached and holds(rule, held, reached)}
                if done <= held:
                    break
                held |= done
            tried = now
            queue.extend(reached)
        return reached, held, gone_out_by

    def _find_reach(self) -> None:
        """Work out which regions the map leads to, and which of them the player's items let them walk to."""
        # Only an entrance is a place to start from: a room nothing leads to has no way to it yet
        starts = [door for door in self.lobby_door_names() if not self.assumed(door)]
        self._routed, _, self._routed_doors = self._walk(starts, None)
        # The rules ask for what holds in the seed as they ask for items
        self._reachable, self._held, self._passable_doors = self._walk(starts, self.items | seed_settings.facts(self.settings))
        # For a check the map does not lead to, what gets done on the way to it is not known: only items are asked
        self._held_unrouted = self._held | EVENTS
        self._unkilled = {room: self._unkillable(room) for room in KILL_ROOMS}
        self._kill_locked = {way for way, room in self._kill_ways().items() if self._unkilled[room]}

    def set_items(self, items: frozenset[str]) -> None:
        self.items = items
        self._find_reach()

    def check_state(self, name: str) -> CheckState:
        """Whether a check can be collected, as far as the map and the player's items say."""
        region = check_regions[name]
        rule = check_rules.get(name, True)
        if name.endswith("- Big Chest"):
            # A big chest takes the big key of the dungeon it is in, which with crossed doors is this tab's
            rule = ("all", rule, BIG_KEYS[self.dungeon_name])
        if name in KILL_CHECKS:
            rule = ("all", rule, self.kill_rule(KILL_CHECKS[name]))
        routed = region in self._routed
        if routed:
            opens = holds(rule, self._held, self._reachable)
        else:
            # Nor is it known what would be reached by then: what the rule asks of a region is taken as met
            opens = holds(rule, self._held_unrouted)
        if opens and region in self._reachable:
            return CheckState.OPEN
        if routed:
            return CheckState.BLOCKED
        return CheckState.UNROUTED if opens else CheckState.UNROUTED_BLOCKED

    def _compact_nodes(self) -> set[Node]:
        """Nodes to collapse: fully linked, single-route supertiles."""
        if not self.settings["hide_single_route_tiles"]:
            return set()
        links = self.link_map()
        lobbies = set(self.lobby_door_names())
        compact: set[Tile] = set()
        for tile in self.tiles:
            if tile not in simple_tiles and tile not in complex_tiles:
                continue
            if any(node.tile == tile for node in self.kept_expanded) or self.is_hidden_dark(tile):
                continue
            exits = [d for d in supertile(tile).doors if d not in INTERIOR_DOORS]
            if any(d in lobbies for d in exits):
                continue
            linked = {d for d in exits if d in links}
            if tile in complex_tiles:
                paths = complex_tiles[tile]["paths"]
                all_paths = set().union(*paths)
                if linked in paths or linked == all_paths:
                    compact.add(tile)
            elif exits and len(linked) == len(exits):
                compact.add(tile)
        return {Node(*tile, k) for tile in compact for k in range(self.rooms.part_count(tile))}

    def pieces(self, node: Node) -> list[Box]:
        """Cached _work_out_pieces."""
        pieces = self._piece_cache.get(node)
        if pieces is None:
            pieces = self._piece_cache[node] = self._work_out_pieces(node)
        return pieces

    def _work_out_pieces(self, node: Node) -> list[Box]:
        """Drawn rectangles of a node as (left, top, right, bottom), relative to the supertile centre."""
        if node in self.compact:
            return [(-COMPACT_W / 2, -COMPACT_H / 2, COMPACT_W / 2, COMPACT_H / 2)]
        half = THUMB / 2
        live = supertile(node.tile).live
        if not live or not self.settings.get("trim_rooms") or self.is_hidden_dark(node.tile):
            return [(-half, -half, half, half)]
        # Auto-detected rooms are on an 8px grid and get a margin; hand-set areas are exact
        found = {tuple(b) for b in live}
        if self.rooms.part_count(node.tile) > 1:
            live = supertile(node.tile).areas[node.part] or live
        scale = THUMB / 512
        pieces = []
        for b in live:
            pad = 6 if tuple(b) in found else 0
            pieces.append(
                (
                    max(0, b[0] - pad) * scale - half,
                    max(0, b[1] - pad) * scale - half,
                    min(512, b[2] + pad) * scale - half,
                    min(512, b[3] + pad) * scale - half,
                )
            )
        return pieces

    def lobby_direction(self, door: str) -> tuple[int, int]:
        """The way an entrance's marker hangs off its door. (0, 0) for one drawn on the spot, having no dot to
        point at."""
        if self.is_hidden_dark(self.rooms.node(door).tile):
            return (0, 1)
        if entrance_only(door):
            return (0, 0)
        if "Drop" in door:
            return (0, -1)
        facing = door_vector(door)
        if facing is not None:
            return facing
        # Stairs face no way on the map: off the side of the room they are nearest
        x, y = self.port_offset(door)
        left, top, right, bottom = self.box(self.rooms.node(door))
        return min((x - left, (-1, 0)), (right - x, (1, 0)), (y - top, (0, -1)), (bottom - y, (0, 1)))[1]

    def marker_boxes(self, node: Node) -> list[Box]:
        """Where the entrances on a node have their markers, stems and names, relative to the supertile centre.
        The layout keeps other rooms off them."""
        boxes = []
        for lobby in self.lobby_doors:
            if lobby.door not in DOORS or self.rooms.node(lobby.door) != node:
                continue
            dx, dy = self.lobby_direction(lobby.door)
            if (dx, dy) == (0, 0):
                continue
            x, y = self.port_offset(lobby.door)
            mx, my = x + dx * LOBBY_REACH, y + dy * LOBBY_REACH
            boxes.append((min(x, mx) - MARKER_HALF, min(y, my) - MARKER_HALF, max(x, mx) + MARKER_HALF, max(y, my) + MARKER_HALF))
            # The name is under the marker, or over one that points up
            half, near, far = MARKER_NAME
            boxes.append((mx - half, my + near, mx + half, my + far) if dy >= 0 else (mx - half, my - far, mx + half, my - near))
        return boxes

    def box(self, node: Node) -> Box:
        """Bounding box of a node's pieces."""
        pieces = self.pieces(node)
        return (
            min(p[0] for p in pieces),
            min(p[1] for p in pieces),
            max(p[2] for p in pieces),
            max(p[3] for p in pieces),
        )

    def size(self, node: Node) -> tuple[float, float]:
        left, top, right, bottom = self.box(node)
        return right - left, bottom - top

    def port_offset(self, door: str) -> tuple[float, float]:
        """Door position relative to its node's centre, world units."""
        node = self.rooms.node(door)
        fx, fy = door_fraction(door)
        w, h = self.size(node)
        if node in self.compact:
            direction = door_direction(door)
            if direction == "No":
                return (fx - 0.5) * w * 0.8, -h / 2
            if direction == "So":
                return (fx - 0.5) * w * 0.8, h / 2
            if direction == "We":
                return -w / 2, (fy - 0.5) * h * 0.6
            if direction == "Ea":
                return w / 2, (fy - 0.5) * h * 0.6
            return (fx - 0.5) * w * 0.8, (fy - 0.5) * h * 0.6
        if self.is_hidden_dark(node.tile):
            fx = fy = 0.5
        return (fx - 0.5) * THUMB, (fy - 0.5) * THUMB

    def _joinable(self, node: Node) -> bool:
        return node.tile in self.tiles and node not in self.compact and not self.is_hidden_dark(node.tile)

    def join_offset(self, a: str, b: str) -> tuple[float, float] | None:
        """Offset of b's node from a's when the two are joined at these doorways; None unless they face each other."""
        da, db = door_vector(a), door_vector(b)
        if da is None or db is None or (da[0] + db[0], da[1] + db[1]) != (0, 0):
            return None
        na, nb = self.rooms.node(a), self.rooms.node(b)
        if na == nb or not self._joinable(na) or not self._joinable(nb):
            return None
        if a not in DOORS or b not in DOORS:
            return None
        fax, fay = door_fraction(a)
        fbx, fby = door_fraction(b)
        # Walls of the pieces the doors are on, not the supertile edges
        pa, pb = self._piece_at(a), self._piece_at(b)
        gap = JOIN_GAP if self.settings.get("trim_rooms") else 0.0
        if da[0] == 0:
            across = round((fax - fbx) * THUMB / SNAP) * SNAP
            return across, (pa[1] - pb[3] - gap) if da[1] < 0 else (pa[3] - pb[1] + gap)
        across = round((fay - fby) * THUMB / SNAP) * SNAP
        return ((pa[0] - pb[2] - gap) if da[0] < 0 else (pa[2] - pb[0] + gap)), across

    def _piece_at(self, door: str) -> Box:
        """The piece of its node nearest to a door."""
        ox, oy = self.port_offset(door)
        return min(
            self.pieces(self.rooms.node(door)),
            key=lambda p: max(p[0] - ox, 0, ox - p[2]) + max(p[1] - oy, 0, oy - p[3]),
        )

    def _join_order(self, rank: dict[Link, int] | None = None) -> list[Link]:
        """Links in the order they get to join: manual first, then rank, then age."""
        rank = self._join_rank if rank is None else rank
        big = len(rank) + len(self.door_links)
        age = {link: n for n, link in enumerate(self.door_links)}
        return sorted(self.door_links, key=lambda link: (link.join is not True, rank.get(link, big + age[link]), age[link]))

    def _compute_blocks(self, order: list[Link]) -> Blocks:
        """Join facing doorways in the given order, skipping joins that would overlap.

        Returns the Blocks.
        """
        nodes = self.nodes()
        root = {n: n for n in nodes}
        off = {n: (0.0, 0.0) for n in nodes}
        members = {n: [n] for n in nodes}
        # A room is not joined on where it would sit on another's entrance marker
        boxes = {n: self.pieces(n) + self.marker_boxes(n) for n in nodes}
        # Parts of a supertile shown whole stay in one block at zero offset
        for tile in self._whole:
            parts = [n for n in nodes if n.tile == tile]
            for part in parts[1:]:
                root[part] = parts[0]
                members[parts[0]] += members.pop(part)
        joined = set()
        auto = self.auto_join
        for link in order:
            if link.join is False or (link.join is None and not auto):
                continue
            a, b = link.door, link.linked_door
            rel = self.join_offset(a, b)
            if rel is None:
                continue
            na, nb = self.rooms.node(a), self.rooms.node(b)
            ra, rb = root[na], root[nb]
            # Shift from b's block frame to a's
            sx = off[na][0] + rel[0] - off[nb][0]
            sy = off[na][1] + rel[1] - off[nb][1]
            if ra == rb:
                if abs(sx) < 1 and abs(sy) < 1:
                    joined.add(link)
                continue
            clash = False
            for m in members[rb]:
                mx, my = off[m][0] + sx, off[m][1] + sy
                for k in members[ra]:
                    kx, ky = off[k]
                    clash = any(
                        mx + ml < kx + kr - 1 and kx + kl < mx + mr - 1 and my + mt < ky + kb - 1 and ky + kt < my + mb - 1
                        for ml, mt, mr, mb in boxes[m]
                        for kl, kt, kr, kb in boxes[k]
                    )
                    if clash:
                        break
                if clash:
                    break
            if clash:
                continue
            if len(members[rb]) > len(members[ra]):
                # Merge the smaller block into the bigger
                ra, rb, sx, sy = rb, ra, -sx, -sy
            for m in members[rb]:
                off[m] = (off[m][0] + sx, off[m][1] + sy)
                root[m] = ra
            members[ra] += members.pop(rb)
            joined.add(link)
        return Blocks(root, off, members, joined)

    def _build_blocks(self) -> None:
        self.blocks = self._compute_blocks(self._join_order())
        self._settle_springs = None
        self._body_rects = {}

    def _optimise_join_order(self) -> None:
        """Random search for the order that joins the most links. Full re-layout only."""
        candidates = [x for x in self.door_links if self.join_offset(x.door, x.linked_door) is not None]
        if len(candidates) < 3:
            return

        def joins(rank):
            return len(self._compute_blocks(self._join_order(rank)).joined)

        rng = random.Random(len(self.door_links))
        best_rank = {link: i for i, link in enumerate(self._join_order())}
        best_score = joins(best_rank)
        for _ in range(60):
            shuffled = candidates[:]
            rng.shuffle(shuffled)
            rank = {link: i for i, link in enumerate(shuffled)}
            score = joins(rank)
            if score > best_score:
                best_score, best_rank = score, rank
        self._join_rank = best_rank
        self._build_blocks()

    def _place_block(self, anchor: Node, x: float, y: float) -> None:
        """Move a block so that `anchor` is at (x, y)."""
        ax, ay = self.blocks.offset[anchor]
        for m in self.blocks.of(anchor):
            mx, my = self.blocks.offset[m]
            self.pos[m] = [x + mx - ax, y + my - ay]

    def port(self, door: str) -> tuple[float, float]:
        ox, oy = self.port_offset(door)
        x, y = self.pos[self.rooms.node(door)]
        return x + ox, y + oy

    def edges(self, known: Container[Node] | None = None) -> list[Edge]:
        """Everything drawn between doors, as Edges."""
        known = self.pos if known is None else known
        edges = []
        seen = set()
        for link in self.door_links:
            a, b = link.door, link.linked_door
            if a not in DOORS or b not in DOORS:
                continue  # a file can name doors this version does not know
            if self.rooms.node(a) not in known or self.rooms.node(b) not in known:
                continue
            edges.append(Edge(a, b, EdgeKind.INTERIOR if a in INTERIOR_DOORS else EdgeKind.LINK, link))
            seen.add(frozenset((a, b)))
        # Interior doors not already tracked as links
        for a, b in interior_doors:
            if frozenset((a, b)) in seen:
                continue
            if a not in DOORS or b not in DOORS:
                continue
            if self.rooms.node(a) not in known or self.rooms.node(b) not in known:
                continue
            if not self._door_visible(a) or not self._door_visible(b):
                continue
            edges.append(Edge(a, b, EdgeKind.INTERIOR))
        # Drops can be shuffled: only assumed when the vanilla_drops setting is on
        vanilla_drops = MANUAL_DROPS if self.settings.get("vanilla_drops") else {}
        for a, b in vanilla_drops.items():
            if frozenset((a, b)) in seen or self.has_target(a):
                continue
            if self.rooms.node(a) not in known or self.rooms.node(b) not in known:
                continue
            if not self._door_visible(a) or not self._door_visible(b):
                continue
            edges.append(Edge(a, b, EdgeKind.DROP))
        # Warps are never shuffled; unmarked holes follow vanilla_drops
        drawn = {frozenset((edge.a, edge.b)) for edge in edges}
        for link in ROOM_LINKS:
            if link.kind is EdgeKind.HOLE and not self.settings.get("vanilla_drops"):
                continue
            if link.drop and frozenset((link.drop, MANUAL_DROPS[link.drop])) in drawn:
                continue  # a drop is drawn between the same rooms
            na, nb = self.rooms.node(link.a), self.rooms.node(link.b)
            if na not in known or nb not in known or self.is_hidden_dark(na.tile) or self.is_hidden_dark(nb.tile):
                continue
            edges.append(Edge(link.a, link.b, link.kind, both_ways=link.both_ways))
        return edges

    def _door_visible(self, door: str) -> bool:
        if self.show_all_doors or self.linking or not self.lobby_doors:
            return True
        return door in self.doors_available

    def _signature(self) -> tuple:
        """Layout inputs; the layout reruns only when this changes."""
        return (
            tuple(sorted(self.nodes())),
            frozenset(self.blocks.joined),
            tuple(sorted(self.compact)),
            len(self.door_links),
            tuple(sorted(tuple(sorted(m)) for m in self.blocks.members.values())),
        )

    def _layout(self, full: bool = False) -> None:
        gap = layout.link_gap(self.spacing)
        nodes = self.nodes()
        if not nodes:
            return
        present = set(nodes)
        for node in list(self.pos):
            if node not in present:
                del self.pos[node]
        self.fixed &= present
        self.unsettled &= present

        signature = self._signature()
        if not full and signature == self._layout_signature and all(n in self.pos for n in nodes):
            return
        self._layout_signature = signature

        if full:
            # Deterministic: drop previous positions
            self._damping = {}
            for node in nodes:
                if node not in self.fixed:
                    self.pos.pop(node, None)

        # Seat each block on a member that already has a position
        for root, members in self.blocks.members.items():
            placed = [m for m in members if m in self.pos]
            if not placed:
                continue
            anchor = next((m for m in placed if m in self.fixed), root if root in self.pos else placed[0])
            self.unsettled -= set(members)
            self._place_block(anchor, *self.pos[anchor])

        edges = self._layout_edges()
        pending = {root for root in self.blocks.members if root not in self.pos}
        new_nodes = [m for root in pending for m in self.blocks.members[root]]

        def place_from(anchor_door, new_door):
            anchor = self.rooms.node(anchor_door)
            new = self.rooms.node(new_door)
            ax, ay = self.pos[anchor]
            aox, aoy = self.port_offset(anchor_door)
            nox, noy = self.port_offset(new_door)
            direction = door_vector(anchor_door)
            if direction is None:
                opposite = door_vector(new_door)
                direction = (-opposite[0], -opposite[1]) if opposite else (1, 0.35)
            self._place_block(new, ax + aox + direction[0] * gap - nox, ay + aoy + direction[1] * gap - noy)

        def place_loose(root):
            placed = list(self.pos.values())
            if not placed:
                self._place_block(root, 0.0, 0.0)
            elif self.player and self.player.node in self.pos and self.player.node not in self.blocks.of(root):
                px, py = self.pos[self.player.node]
                self._place_block(root, px + THUMB + LINK_GAP * 2, py + 20.0)
            else:
                max_x = max(p[0] for p in placed)
                min_y = min(p[1] for p in placed)
                self._place_block(
                    root, max_x + THUMB + LINK_GAP * 3, min_y + (len(placed) % 5) * (THUMB + LINK_GAP)
                )

        # Place lobby blocks first
        lobby_roots = [self.blocks.root.get(self.rooms.node(x.door)) for x in self.lobby_doors if x.door in DOORS]
        order = [r for r in lobby_roots if r in pending] + sorted(pending, key=lambda r: -len(self.blocks.members[r]))
        while pending:
            progressed = True
            while progressed:
                progressed = False
                for edge in edges:
                    ra, rb = self.blocks.root[self.rooms.node(edge.a)], self.blocks.root[self.rooms.node(edge.b)]
                    if ra in pending and rb not in pending:
                        place_from(edge.b, edge.a)
                        pending.discard(ra)
                        progressed = True
                    elif rb in pending and ra not in pending:
                        place_from(edge.a, edge.b)
                        pending.discard(rb)
                        progressed = True
            if pending:
                root = next(r for r in order if r in pending)
                place_loose(root)
                pending.discard(root)

        self.unsettled |= set(new_nodes)
        springs = self._springs(edges)
        if not full:
            # Incremental: move only the new blocks
            self._relax(iterations=90, old_mobility=0.0, springs=springs, cold=True)
            # then separate overlaps
            self._relax(iterations=0, old_mobility=1.0, springs=springs, cold=True)
        else:
            # Stress for the global shape, then forces to shorten links and separate overlaps
            self._stress_layout(edges)
            self._relax(iterations=180, old_mobility=1.0, springs=springs, improve=True)
            self._relax(iterations=150, old_mobility=1.0, springs=springs, cold=True)
            self._park_unlinked(edges)
        self._laid_spacing = self.spacing

        linked = set()
        for edge in edges:
            linked.update(self.blocks.of(self.rooms.node(edge.a)))
            linked.update(self.blocks.of(self.rooms.node(edge.b)))
        self.unsettled -= linked

    def repulsion_shapes(self) -> list[RepulsionShape]:
        """A RepulsionShape per block, for the debug overlay."""
        shapes = []
        circles = self.repulsion == "circles"
        for root, members in self.blocks.members.items():
            if any(m not in self.pos for m in members):
                continue
            boxes = []
            for m in members:
                x, y = self.pos[m]
                boxes.extend((x + left, y + top, x + right, y + bottom) for left, top, right, bottom in self.pieces(m))
            circle = None
            if circles:
                corners = [(bx, by) for left, top, right, bottom in boxes for bx in (left, right) for by in (top, bottom)]
                circle = enclosing_circle(corners)
            fixed = any(m in self.fixed or m in self.held for m in members)
            contact = layout.contact_range(self.spacing, circles)
            shapes.append(RepulsionShape(circle, boxes, self.spacing, contact, fixed))
        return shapes

    def _park_unlinked(self, edges: list[Edge]) -> None:
        """Line up unlinked blocks beside the map."""
        linked = set()
        for edge in edges:
            linked.add(self.blocks.root[self.rooms.node(edge.a)])
            linked.add(self.blocks.root[self.rooms.node(edge.b)])
        loose = [
            r
            for r, members in self.blocks.members.items()
            if r not in linked and not any(m in self.fixed for m in members)
        ]
        rest = [n for r in self.blocks.members if r not in loose for n in self.blocks.members[r]]
        if not loose or not rest:
            return
        right = max(self.pos[n][0] + self.box(n)[2] for n in rest)
        y = min(self.pos[n][1] + self.box(n)[1] for n in rest)
        gap = max(self.spacing, LINK_GAP)
        for r in sorted(loose):
            members = self.blocks.members[r]
            left = min(self.blocks.offset[m][0] + self.box(m)[0] for m in members)
            top = min(self.blocks.offset[m][1] + self.box(m)[1] for m in members)
            bottom = max(self.blocks.offset[m][1] + self.box(m)[3] for m in members)
            self._place_block(r, right + gap * 2 - left, y - top)
            y += bottom - top + gap

    def _layout_edges(self) -> list[Edge]:
        """Edges between different blocks."""
        return [
            e
            for e in self.edges(known=set(self.nodes()))
            if e.link not in self.blocks.joined and self.blocks.root[self.rooms.node(e.a)] != self.blocks.root[self.rooms.node(e.b)]
        ]

    def _bodies(self, old_mobility: float) -> list[layout.Body]:
        """Blocks as layout.Body, in blocks.members order. Unsettled blocks are free; the rest get old_mobility."""
        bodies = []
        for root, members in self.blocks.members.items():
            rects = self._body_rects.get(root)
            if rects is None:
                rects = self._body_rects[root] = []
                for m in members:
                    ox, oy = self.blocks.offset[m]
                    for left, top, right, bottom in self.pieces(m) + self.marker_boxes(m):
                        rects.append((ox + (left + right) / 2, oy + (top + bottom) / 2, (right - left) / 2, (bottom - top) / 2))
            if any(m in self.fixed or m in self.held for m in members):
                mobility = 0.0
            elif all(m in self.unsettled for m in members):
                mobility = 1.0
            else:
                mobility = old_mobility
            bodies.append(layout.Body(rects, mobility, len(members), self._damping.setdefault(root, layout.Damping())))
        return bodies

    def _springs(self, edges: list[Edge]) -> list[layout.Spring]:
        """Edges as layout.Spring, with bodies numbered in blocks.members order."""
        index = {root: i for i, root in enumerate(self.blocks.members)}
        springs = []
        for edge in edges:
            na, nb = self.rooms.node(edge.a), self.rooms.node(edge.b)
            ax, ay = self.port_offset(edge.a)
            bx, by = self.port_offset(edge.b)
            springs.append(
                layout.Spring(
                    a=index[self.blocks.root[na]],
                    ax=ax + self.blocks.offset[na][0],
                    ay=ay + self.blocks.offset[na][1],
                    b=index[self.blocks.root[nb]],
                    bx=bx + self.blocks.offset[nb][0],
                    by=by + self.blocks.offset[nb][1],
                    facing_a=door_vector(edge.a),
                    facing_b=door_vector(edge.b),
                )
            )
        return springs

    def _stress_layout(self, edges: list[Edge]) -> None:
        """Place every unpinned block with the stress solver."""
        roots = list(self.blocks.members)
        boxes, movable = [], []
        for root in roots:
            members = self.blocks.members[root]
            parts = [(self.blocks.offset[m], self.box(m)) for m in members]
            boxes.append(
                (
                    min(off[0] + box[0] for off, box in parts),
                    min(off[1] + box[1] for off, box in parts),
                    max(off[0] + box[2] for off, box in parts),
                    max(off[1] + box[3] for off, box in parts),
                )
            )
            movable.append(not any(m in self.fixed for m in members))
        xs, ys = layout.stress(
            boxes,
            movable,
            [self.pos[r][0] - self.blocks.offset[r][0] for r in roots],
            [self.pos[r][1] - self.blocks.offset[r][1] for r in roots],
            self._springs(edges),
            spacing=self.spacing,
        )
        for root, x, y, free in zip(roots, xs, ys, movable):
            if free:
                self._place_block(root, x + self.blocks.offset[root][0], y + self.blocks.offset[root][1])

    def _relax(
        self, iterations: int, old_mobility: float, springs: list[layout.Spring], improve: bool = False, cold: bool = False
    ) -> float:
        """Run the force solver on the current positions. Returns total link length."""
        roots = list(self.blocks.members)
        xs, ys, cost, self._last_step = layout.relax(
            self._bodies(old_mobility),
            [self.pos[r][0] for r in roots],
            [self.pos[r][1] for r in roots],
            springs,
            iterations=iterations,
            spacing=self.spacing,
            leaf_pull=self.leaf_pull,
            improve=improve,
            cold=cold,
            circles=self.repulsion == "circles",
        )
        for root, x, y in zip(roots, xs, ys):
            self._place_block(root, x, y)
        return cost

    def _keep_centre(self, before: Box) -> None:
        """Translate the map so its bounds centre matches `before`."""
        after = self.bounds()
        dx = (before[0] + before[2] - after[0] - after[2]) / 2
        dy = (before[1] + before[3] - after[1] - after[3]) / 2
        for position in self.pos.values():
            position[0] += dx
            position[1] += dy

    def bounds(self) -> Box:
        if not self.pos:
            return 0, 0, 1, 1
        x0 = min(self.pos[n][0] + self.box(n)[0] for n in self.pos)
        y0 = min(self.pos[n][1] + self.box(n)[1] for n in self.pos)
        x1 = max(self.pos[n][0] + self.box(n)[2] for n in self.pos)
        y1 = max(self.pos[n][1] + self.box(n)[3] for n in self.pos)
        return x0, y0, x1, y1

    def door_dots(self, node: Node) -> list[DoorDot]:
        """The door dots drawn on a node."""
        dots = []
        for door in self.rooms.doors(node):
            if entrance_only(door):
                continue
            if not self._door_visible(door):
                continue
            if door in INTERIOR_DOORS and node in self.compact:
                continue
            dots.append(DoorDot(door, *self.port_offset(door)))
        return dots

    def door_state(self, door: str) -> DoorState:
        """How a door's dot is drawn, as far as the map and the player's items say."""
        # A kill room's door stays shut on enemies the player cannot kill, whatever else the door is
        if door in self._kill_locked:
            return DoorState.BLOCKED
        if door in INTERIOR_DOORS:
            return DoorState.INTERIOR
        if door in self._linked_doors or door in self.lobby_door_names():
            return DoorState.LINKED
        if door not in self._routed_doors:
            return DoorState.UNROUTED
        return DoorState.OPEN if door in self._passable_doors else DoorState.BLOCKED

    def boss_spots(self, node: Node) -> list[BossSpot]:
        """The boss drawn on a node, if it has a boss room. None on a pill, or on a dark room not yet seen lit."""
        if node.tile not in BOSS_ROOMS or node in self.compact or self.is_hidden_dark(node.tile):
            return []
        room = BOSS_ROOMS[node.tile]
        return [BossSpot(node.tile, self.boss_of(node.tile), (room.x / 512 - 0.5) * THUMB, (room.y / 512 - 0.5) * THUMB)]

    def boss_of(self, tile: Tile) -> str | None:
        """A boss room's boss: the one picked for it or read from the seed, or else its own in a seed without
        bosses shuffled. None for not known."""
        return self.bosses.get(tile) or (None if self.settings["boss_shuffle"] else OWN_BOSSES.get(tile))

    def can_beat_boss(self, tile: Tile) -> bool:
        """Whether the player's items beat a boss room's boss. One not known counts as beaten."""
        boss = self.boss_of(tile)
        return boss is None or holds(beating(tile, boss, self.dungeon_name), self._held, self._reachable)

    def set_boss(self, tile: Tile, boss: str | None) -> None:
        """Say which boss a boss room has. None takes back a pick."""
        if boss is None:
            self.bosses.pop(tile, None)
        else:
            self.bosses[tile] = boss
        self._find_reach()

    def enemy_kinds(self, room: str) -> list[str | None]:
        """The kind of each of a kill room's enemies, in their order, or NA: the original game's, or in a seed
        with enemies shuffled as the player picked it, and None until they have."""
        enemies = KILL_ROOMS[room].enemies
        if not self.enemy_shuffle:
            return [enemy.original for enemy in enemies]
        return [self.enemies.get((room, enemy.number)) for enemy in enemies]

    def kill_rule(self, room: str) -> Rule:
        """What killing a kill room's enemies takes. One not known could be anything: it is taken as one that
        need not be killed."""
        return clearing(room, tuple(kind or NA for kind in self.enemy_kinds(room)), self.settings["swordless"])

    def _ways_in(self) -> set[str]:
        """The doors the seed has made ways in to the dungeon, as the map has them."""
        return {lobby.door for lobby in self.lobby_doors if lobby.lobby != REACHABLE}

    def _seed_has(self, condition: Condition) -> bool:
        """Whether the seed is one a rule that depends on it holds in, as the map has it."""
        kind, *asked = condition
        if kind == "trapped":
            return self.special_doors.get(asked[0]) == "Trap Door"
        if kind == "not entrance":
            return asked[0] not in self._ways_in()
        region, boss = asked
        return any(self.boss_of(DOORS[door].tile) == boss for door in regions_to_doors[region] if door in DOORS)

    def _seeded_rules(self) -> dict[str, Rule]:
        """Exit -> the randomizer's seed-dependent rules for it whose condition holds on this map (see _seed_has)."""
        return {way: combine("all", [rule for condition, rule in rules.items() if self._seed_has(condition)]) for way, rules in seeded_rules.items()}

    def _mark_rules(self) -> dict[str, Rule]:
        """Door -> the rule its mark adds to exiting through it, for the marks that also apply to the door's
        dependent passages.

        Bomb Door and Dash Door use the randomizer's rule for that door kind. Big Key Door needs this dungeon's big
        key. A mark applies to the marked door only, not to the door it is linked to. Trap Door is not here: it
        blocks only the door's own exit (see _walk)."""
        found: dict[str, Rule] = {}
        for door, icon in self.special_doors.items():
            if icon in DOOR_KINDS:
                found[door] = door_kind_rules[DOOR_KINDS[icon]]
            elif icon == "Big Key Door":
                found[door] = BIG_KEYS[self.dungeon_name]
        return found

    def _kill_ways(self) -> dict[str, str]:
        """Way out of a kill room that takes killing its enemies -> the room. Some of a room's doors take it only
        as trap doors, which a seed can make them: those once they are marked as one. A door the seed has made a
        way in to the dungeon takes none, as challenge_room_rules in Rules.py has it."""
        ways_in = self._ways_in()
        found = {}
        for name, room in KILL_ROOMS.items():
            traps = [way for way in room.trap_ways if self.special_doors.get(way) == "Trap Door"]
            found |= {way: name for way in (*room.ways, *traps) if way not in ways_in}
        return found

    def _unkillable(self, room: str) -> set[int]:
        """The numbers of a kill room's enemies that the player's items do not kill: none when they kill the room.
        Each that they would not kill on its own; or, when it is only all together that they do not, every one
        that has to be killed. The randomizer's rule for a room can ask for more than each enemy alone does."""
        if holds(self.kill_rule(room), self._held, self._reachable):
            return set()
        enemies = KILL_ROOMS[room].enemies
        counted = [(place, enemy.number, kind) for place, (enemy, kind) in enumerate(zip(enemies, self.enemy_kinds(room))) if kind not in (None, NA)]
        alone = set()
        for place, number, kind in counted:
            only = tuple(kind if at == place else NA for at in range(len(enemies)))
            if not holds(clearing(room, only, self.settings["swordless"]), self._held, self._reachable):
                alone.add(number)
        return alone or {number for _place, number, _kind in counted}

    def unkilled(self, room: str) -> set[int]:
        """The numbers of a kill room's enemies that the player's items do not kill; see _unkillable."""
        return self._unkilled[room]

    def enemy_spots(self, node: Node) -> list[EnemySpot]:
        """The enemies drawn on a node, for each kill room on it. In a seed with enemies shuffled, every one; in
        any other, those the player's items do not kill. None on a pill, or on a dark room not yet seen lit."""
        if node in self.compact or self.is_hidden_dark(node.tile):
            return []
        split = self.rooms.part_count(node.tile) > 1
        checks = self.check_spots(node)
        spots = []
        for name in ROOMS_BY_TILE.get(node.tile, ()):
            room = KILL_ROOMS[name]
            x, y = room.middle
            if split and self.player_node(node.tile, x, y) != node:
                continue
            shown = []
            for enemy, kind in zip(room.enemies, self.enemy_kinds(name)):
                if self.enemy_shuffle:
                    shown.append((enemy.number, kind, None if kind == NA else kind))
                elif enemy.number in self._unkilled[name]:
                    shown.append((enemy.number, kind, enemy.picture))
            places = plate_places(len(shown), (x / 512 - 0.5) * THUMB, (y / 512 - 0.5) * THUMB, checks)
            spots += [EnemySpot(name, number, kind, picture, *place) for (number, kind, picture), place in zip(shown, places)]
        return spots

    def set_enemy(self, room: str, number: int, kind: str | None) -> None:
        """Say which kind one of a kill room's enemies is: one of kill_rooms.PICKS, or NA. None for not known."""
        if kind is None:
            self.enemies.pop((room, number), None)
        else:
            self.enemies[(room, number)] = kind
        self._find_reach()

    def drops_on(self, node: Node, drops: Sequence[Drop]) -> list[Drop]:
        """Those of a supertile's pots and enemies that are on a node. None on a pill, or on a dark room not yet
        seen lit. In a split supertile each is on the part it is drawn in."""
        if node in self.compact or self.is_hidden_dark(node.tile):
            return []
        split = self.rooms.part_count(node.tile) > 1
        return [drop for drop in drops if not split or self.player_node(node.tile, drop.x, drop.y) == node]

    def check_spots(self, node: Node) -> list[CheckSpot]:
        """The checks drawn on a node. None on a pill, or on a dark room not yet seen lit."""
        if node in self.compact or self.is_hidden_dark(node.tile):
            return []
        split = self.rooms.part_count(node.tile) > 1
        spots = []
        for name in CHECKS_BY_TILE.get(node.tile, ()):
            check = checks[name]
            # A split supertile's checks each go on the part they are in
            if not split or self._check_node(name) == node:
                kind = "big key" if name in BIG_KEY_DROPS else check["flags"][0][0]
                spots.append(CheckSpot(name, (check["x"] / 512 - 0.5) * THUMB, (check["y"] / 512 - 0.5) * THUMB, kind))
        return spots

    def _check_node(self, name: str) -> Node:
        """The part of its supertile a check is in: the one with a door of the check's region.

        A guess from where the check is drawn when its region has no door of its own; the parts' areas can overlap.
        """
        check = checks[name]
        for door in regions_to_doors.get(check_regions[name], ()):
            if door in DOORS and DOORS[door].tile == check["tile"]:
                return self.rooms.node(door)
        return self.player_node(check["tile"], check["x"], check["y"])
