"""The tracker's settings, and the Seed, View and Tracking panels that set them: what is in each panel, not how it is
drawn. The desktop window and the web page both build their panels from this.
"""

import math
from dataclasses import dataclass
from typing import Any

import yaml

from gui.Doors import seed_settings
from gui.Doors.layout import REPEL_RANGE
from gui.Doors.seed_settings import ENEMY_DROPS, ITEM_FUNCTIONALITY, MODES, POTTERY, TRAP_DOOR_MODES


@dataclass(frozen=True)
class Option:
    """A setting's control. A tick box, unless it has choices or a slider's range."""

    name: str  # the setting
    label: str
    tip: str = ""
    choices: tuple[tuple[str, str], ...] = ()  # (the setting's value, its label), for a dropdown
    slider: tuple[int, int, int] | None = None  # (lowest step, highest step, steps per unit of the setting)


@dataclass(frozen=True)
class Buttons:
    """A row of buttons, each (name, label)."""

    buttons: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Dropdown:
    """A labelled dropdown that does not just show a setting: the window fills it and listens to it."""

    name: str
    label: str
    refresh: str = ""  # the name of a refresh button beside it, if it has one


@dataclass(frozen=True)
class TickBox:
    """A tick box that does not just show a setting: the window sets it and listens to it."""

    name: str
    label: str


Row = Option | Buttons | Dropdown | TickBox


# What pushes blocks apart: each room's outline, or one circle around each block
REPULSION = (("rooms", "Rooms"), ("circles", "Circles"))
SHOW_REPULSION_TIP = (
    "Draw what pushes blocks apart. Two blocks push when the same kind of outline overlaps.\n"
    "Solid: the push between rooms, which reaches as far as the Spacing slider says.\n"
    "Dashed: the circles of Circles repulsion. They carry the slider's reach, and the rooms only push at close range.\n"
    "Hatched: a pinned block, which pushes but is not moved."
)
# Panel -> its columns, each a list of (heading, rows)
PANELS: dict[str, list[list[tuple[str, list[Row]]]]] = {
    "Seed": [
        [
            (
                "",
                [
                    Option("mode", "Mode", "A standard seed's rules for the escape hold until Zelda is delivered", choices=MODES),
                    Option("swordless", "Swordless"),
                    Option("item_functionality", "Item Functionality", choices=ITEM_FUNCTIONALITY),
                    Option("boss_shuffle", "Boss Shuffle", "Off: each boss room has its own boss"),
                    Option("decoupled_doors", "Decoupled Doors"),
                    Option("trap_door_shuffle", "Trap Door Shuffle", "The seed puts trap doors on other doors than the original game's"),
                    Option("trap_door_mode", "Trap Door Removal", choices=TRAP_DOOR_MODES),
                    Option("enemy_shuffle", "Enemy Shuffle", "Each kill room shows its enemies, to pick the kind of each"),
                    Option("pottery_mode", "Pottery", "Each room counts down its pots that are checks", choices=POTTERY),
                    Option("enemy_drop_mode", "Enemy Drops", "Each room counts down its enemies' drops that are checks", choices=ENEMY_DROPS),
                ],
            )
        ]
    ],
    "View": [
        [
            (
                "Show",
                [
                    Option("show_all_doors", "All Doors"),
                    Option("show_checks", "Checks"),
                    Option("labels", "Labels"),
                    Option("show_fps", "FPS"),
                    Option("show_repulsion", "Repulsion", SHOW_REPULSION_TIP),
                ],
            ),
            (
                "Rooms",
                [
                    Option("trim_rooms", "Trim Rooms"),
                    Option("split_rooms", "Split Partitioned Rooms"),
                    Option("hide_single_route_tiles", "Hide Single Route Tiles"),
                ],
            ),
        ],
        [
            (
                "Layout",
                [
                    Option("auto_join", "Join fitting rooms"),
                    Option("simulate", "Simulate"),
                    Option("follow_player", "Follow player"),
                    Option("spacing", "Spacing", slider=(10, 200, 1)),
                    Option("dead_end_pull", "Dead-end pull", slider=(10, 40, 10)),
                    Option("repulsion", "Repulsion", "Circles: each block repels as one circle around all its rooms", choices=REPULSION),
                    Buttons((("fit", "Fit"), ("relayout", "Re-layout"))),
                ],
            )
        ],
    ],
    "Tracking": [
        [
            (
                "",
                [
                    TickBox("tracking", "Auto-tracking"),
                    Buttons((("reconnect", "Reconnect to SNI"),)),
                    Dropdown("device", "Device", refresh="refresh_devices"),
                    Option("map_reveals", "Map Reveals Rooms", "Once a dungeon's map is held, its tab gets its rooms, links and entrances from the game"),
                    Option("compass_reveals", "Compass Reveals Bosses", "Once a dungeon's compass is held, each boss room on its tab shows its boss"),
                    Buttons((("reveal_all", "Cheat: Reveal All Tiles"),)),
                ],
            ),
            (
                "Autosave",
                [
                    Option("autosaves_kept", "Seeds kept", "How many seeds' maps are autosaved. Past this, the oldest are deleted", slider=(1, 100, 1)),
                ],
            ),
        ]
    ],
}
# The Tracking panel's buttons, a dropdown's refresh button among them, which Tracker.press does
TRACKING_BUTTONS = [
    name
    for _heading, rows in PANELS["Tracking"][0]
    for row in rows
    for name in ([name for name, _label in row.buttons] if isinstance(row, Buttons) else [row.refresh] if isinstance(row, Dropdown) and row.refresh else [])
]
OPTIONS = {
    row.name: row for columns in PANELS.values() for column in columns for _heading, rows in column for row in rows if isinstance(row, Option)
}
# Settings that are attributes of the model: setting -> attribute
MODEL_OPTIONS = {
    "show_all_doors": "show_all_doors",
    "auto_join": "auto_join",
    "repulsion": "repulsion",
    "spacing": "spacing",
    "dead_end_pull": "leaf_pull",
}
# What a room counts down, by the save data's table of them -> the setting that says which of them are checks
COUNTED = {"pot": "pottery_mode", "enemy": "enemy_drop_mode"}

# What is kept between launches, and its value on a first launch. A saved setting not listed here is ignored
DEFAULT_SETTINGS: dict[str, Any] = {
    "autosave": True,
    "autosaves_kept": 20.0,  # see Tracker._keep_autosaves. A float, as each slider's setting is
    "tab": None,  # dungeon of the selected tab
    "window": None,  # QWidget.saveGeometry(), as hex
    "show_items": True,  # the items panel is open; its tab changes this
    # The View panel
    "show_all_doors": False,
    "show_checks": True,
    "labels": True,
    "show_fps": False,
    "trim_rooms": True,
    "split_rooms": True,
    "hide_single_route_tiles": False,
    "auto_join": True,
    "simulate": False,
    "follow_player": False,
    "spacing": float(REPEL_RANGE),
    "dead_end_pull": 2.5,
    "repulsion": "rooms",
    "show_repulsion": False,
    # The seed's settings, which the Seed panel shows. They are also kept with each map, which brings its own when
    # it is opened: these are what the window starts with
    **seed_settings.DEFAULTS,
    # The Tracking panel
    "tracking": True,  # as the user last set it, not whether it is running
    "device": None,  # the one the user last picked
    "map_reveals": False,
    "compass_reveals": False,
    # No control, and a saved value is not read: no seed moves where a hole lands (link_doors_prep in the
    # randomizer's DoorShuffle.py)
    "vanilla_drops": True,
}
UNREAD_SETTINGS = {"vanilla_drops"}

# The light on the Tracking tab: auto-tracking is off, cannot reach SNI or the device, is waiting for a device, or is
# reading one
LIGHT_OFF, LIGHT_LOST, LIGHT_WAITING, LIGHT_READING = "#8c8c96", "#d04848", "#e0c040", "#40c060"
# What the Help menu shows
AI_DISCLOSURE = "<p>This tracker was written with Claude. Sorry about that.</p>"
CREDITS = (
    "<p>Based on Muffins' Jank (Auto)Door Tracker.</p>"
    "<p>Logic from aerinon's <a href='https://github.com/aerinon/ALttPDoorRandomizer'>ALttP Door Randomizer</a> "
    "(<a href='https://github.com/aurabot24/ALttPDoorRandomizer'>aurabot24's fork</a>).</p>"
    "<p>Auto-tracking is through <a href='https://github.com/alttpo/sni'>SNI</a>.</p>"
    "<p>Enemy pictures from <a href='https://zeldawiki.wiki'>Zelda Wiki</a>, by way of StripesOO7's "
    "<a href='https://github.com/StripesOO7/alttp-ap-poptracker-pack'>ALttP PopTracker pack</a>.</p>"
    "<p>Attic pictures from codemann8's "
    "<a href='https://github.com/codemann8/alttpr_codetracker_codemann8'>CodeTracker</a>.</p>"
    "<p>The pictures from The Legend of Zelda: A Link to the Past are copyright Nintendo.</p>"
)


def in_range(option: Option, value: float) -> float:
    """A slider's setting, brought into the slider's range and onto one of its steps."""
    assert option.slider is not None
    low, high, steps = option.slider
    return min(max(round(value * steps), low), high) / steps


def right_kind(name: str, value: Any) -> bool:
    """Whether a value read from a file is one a setting can have."""
    default = DEFAULT_SETTINGS[name]
    if isinstance(default, bool):
        return isinstance(value, bool)
    if isinstance(default, str):
        # One of a dropdown's choices
        return value in [choice for choice, _label in OPTIONS[name].choices]
    if isinstance(default, float):
        # yaml also reads .nan and .inf as numbers
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    # A setting with no default is text, once it has a value
    return value is None or isinstance(value, str)


def parse_settings(text: str) -> dict[str, Any]:
    """The settings a settings file holds. Raises if it is not one, or a value is of the wrong kind."""
    saved = yaml.safe_load(text)
    if not isinstance(saved, dict):
        raise ValueError("not a list of settings")
    settings = {}
    for name, value in saved.items():
        if name not in DEFAULT_SETTINGS or name in UNREAD_SETTINGS:
            continue
        if not right_kind(name, value):
            raise ValueError(f"{name}: {value!r}")
        settings[name] = value
    return settings
