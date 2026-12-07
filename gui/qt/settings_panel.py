"""The Seed, View and Tracking panels: the window's settings, over the top right corner of the map. Each has a tab
that opens and closes it, and one is open at a time. There is one of each for the window, as the settings are the
same in every dungeon's tab. The window's layout keeps them in that corner.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPalette, QPixmap
from PySide6.QtWidgets import QCheckBox, QComboBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSlider, QStyle, QVBoxLayout, QWidget

from gui.Doors.seed_settings import ENEMY_DROPS, ITEM_FUNCTIONALITY, MODES, POTTERY, TRAP_DOOR_MODES
from gui.qt.items_panel import CORNER, PANEL_COLOUR, TEXT_COLOUR

FAINT_COLOUR = "#8c8c96"  # headings, and the tab of a closed panel
SLIDER_WIDTH = 110
LIGHT, LIGHT_GAP = 8, 4  # side of the light on a tab, and the space between it and the tab's name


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
    """A labelled dropdown that is not a setting: the window fills it and listens to it."""

    name: str
    label: str
    refresh: str = ""  # the name of a refresh button beside it, if it has one


@dataclass(frozen=True)
class TickBox:
    """A tick box that is not a setting: the window sets it and listens to it."""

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
            )
        ]
    ],
}
OPTIONS = {
    row.name: row for columns in PANELS.values() for column in columns for _heading, rows in column for row in rows if isinstance(row, Option)
}

STYLE = f"""
#tab_row, #body {{ background: {PANEL_COLOUR}; border-bottom-left-radius: {CORNER}px; }}
#tab_row[open="true"] {{ border-bottom-left-radius: 0; }}
QPushButton[tab="true"] {{
    background: transparent; color: {FAINT_COLOUR}; padding: 4px 12px 2px 12px;
    border: none; border-bottom: 2px solid transparent;
}}
QPushButton[tab="true"]:hover {{ color: {TEXT_COLOUR}; }}
QPushButton[tab="true"][open="true"] {{ color: {TEXT_COLOUR}; border-bottom-color: {TEXT_COLOUR}; }}
"""


def restyle(widget: QWidget) -> None:
    """Apply the style sheet to a widget again. A rule that goes by a property is only looked up when asked."""
    widget.style().unpolish(widget)
    widget.style().polish(widget)


def in_range(option: Option, value: float) -> float:
    """A slider's setting, brought into the slider's range and onto one of its steps."""
    assert option.slider is not None
    low, high, steps = option.slider
    return min(max(round(value * steps), low), high) / steps


class SettingsPanels(QWidget):
    def __init__(self, values: Mapping[str, Any], changed: Callable[[str, Any], None], actions: Mapping[str, Callable[[], None]]):
        """values: each option's value to start with, by its name.
        changed(name, value): a control was used to change its option to this.
        actions: what each button does, by its name. A button with none cannot be built.
        """
        super().__init__()
        self.changed = changed
        self._do = actions
        self.setStyleSheet(STYLE)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        # The tabs are at the top edge of the map, in a row as wide as the open panel, which hangs under it
        self.tab_row = QWidget()
        self.tab_row.setObjectName("tab_row")
        self.tab_row.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        column.addWidget(self.tab_row)
        tabs = QHBoxLayout(self.tab_row)
        tabs.setContentsMargins(0, 0, 0, 0)
        tabs.setSpacing(0)
        tabs.addStretch(1)
        self.tabs: dict[str, QPushButton] = {}
        self.bodies: dict[str, QWidget] = {}
        self.controls: dict[str, QCheckBox | QComboBox | QSlider] = {}  # by option
        self.buttons: dict[str, QPushButton] = {}  # by name
        self.dropdowns: dict[str, QComboBox] = {}  # by name: the ones that are not settings
        self.boxes: dict[str, QCheckBox] = {}  # by name: the tick boxes that are not settings
        for name, columns in PANELS.items():
            tab = QPushButton(name)
            tab.setObjectName(name)
            tab.setProperty("tab", True)
            tab.setCursor(Qt.CursorShape.PointingHandCursor)
            # A method, not a lambda: Qt would keep a lambda that holds this widget alive, and with it the window
            tab.clicked.connect(self._tab_clicked)
            tabs.addWidget(tab)
            self.tabs[name] = tab
            body = self._body(columns, values)
            column.addWidget(body, alignment=Qt.AlignmentFlag.AlignRight)
            self.bodies[name] = body
        self.open(None)

    def _body(self, columns: list[list[tuple[str, list[Row]]]], values: Mapping[str, Any]) -> QWidget:
        body = QWidget()
        body.setObjectName("body")
        body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        # The colour of the labels' text, set on each: a style sheet's colour would be the colour of a box's tick as
        # well, and a widget under a style sheet does not take its parent's palette
        palette = body.palette()
        palette.setColor(QPalette.ColorRole.WindowText, QColor(TEXT_COLOUR))
        faint = QPalette(palette)
        faint.setColor(QPalette.ColorRole.WindowText, QColor(FAINT_COLOUR))
        row = QHBoxLayout(body)
        row.setContentsMargins(10, 8, 12, 10)
        row.setSpacing(18)
        for sections in columns:
            # A slider or a dropdown has its label beside it. A heading or a tick box is as wide as both
            grid = QGridLayout()
            grid.setHorizontalSpacing(8)
            grid.setVerticalSpacing(5)
            row.addLayout(grid)
            at = 0
            for place, (heading, rows) in enumerate(sections):
                if heading:
                    label = QLabel(heading)
                    label.setPalette(faint)
                    label.setContentsMargins(0, 4 if place else 0, 0, 0)
                    grid.addWidget(label, at, 0, 1, 2)
                    at += 1
                for option in rows:
                    if isinstance(option, TickBox):
                        box = QCheckBox(option.label)
                        box.setPalette(palette)
                        grid.addWidget(box, at, 0, 1, 2)
                        self.boxes[option.name] = box
                        at += 1
                        continue
                    if isinstance(option, Dropdown):
                        label = QLabel(option.label)
                        label.setPalette(palette)
                        dropdown = QComboBox()
                        # As wide as what it lists, whenever that is filled in
                        dropdown.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
                        across = QHBoxLayout()
                        across.setSpacing(4)
                        across.addWidget(dropdown, 1)
                        if option.refresh:
                            button = QPushButton()
                            button.setIcon(self.style().standardIcon(QStyle.StandardPixmap.SP_BrowserReload))
                            button.setToolTip("Refresh")
                            button.clicked.connect(self._do[option.refresh])
                            across.addWidget(button)
                            self.buttons[option.refresh] = button
                        grid.addWidget(label, at, 0)
                        grid.addLayout(across, at, 1)
                        self.dropdowns[option.name] = dropdown
                        at += 1
                        continue
                    if isinstance(option, Buttons):
                        across = QHBoxLayout()
                        across.setSpacing(4)
                        for name, text in option.buttons:
                            button = QPushButton(text)
                            button.clicked.connect(self._do[name])
                            across.addWidget(button)
                            self.buttons[name] = button
                        grid.addLayout(across, at, 0, 1, 2)
                        at += 1
                        continue
                    control = self._control(option, values[option.name])
                    control.setObjectName(option.name)
                    control.setToolTip(option.tip)
                    self.controls[option.name] = control
                    if isinstance(control, QCheckBox):
                        control.setPalette(palette)
                        grid.addWidget(control, at, 0, 1, 2)
                    else:
                        label = QLabel(option.label)
                        label.setPalette(palette)
                        label.setToolTip(option.tip)
                        grid.addWidget(label, at, 0)
                        grid.addWidget(control, at, 1)
                    at += 1
            grid.setRowStretch(at, 1)
        return body

    def _control(self, option: Option, value: Any) -> QCheckBox | QComboBox | QSlider:
        if option.choices:
            dropdown = QComboBox()
            for choice, label in option.choices:
                dropdown.addItem(label, choice)
            dropdown.setCurrentIndex(dropdown.findData(value))
            dropdown.currentIndexChanged.connect(self._picked)
            return dropdown
        if option.slider:
            low, high, steps = option.slider
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(low, high)
            slider.setValue(round(value * steps))
            slider.setFixedWidth(SLIDER_WIDTH)
            slider.valueChanged.connect(self._moved)
            return slider
        box = QCheckBox(option.label)
        box.setChecked(value)
        box.toggled.connect(self._toggled)
        return box

    def _toggled(self, checked: bool) -> None:
        self.changed(self.sender().objectName(), checked)

    def _moved(self, step: int) -> None:
        name = self.sender().objectName()
        slider = OPTIONS[name].slider
        assert slider is not None
        self.changed(name, step / slider[2])

    def _picked(self, index: int) -> None:
        name = self.sender().objectName()
        self.changed(name, OPTIONS[name].choices[index][0])

    def _tab_clicked(self) -> None:
        name = self.sender().objectName()
        self.open(None if self.bodies[name].isVisibleTo(self) else name)

    def open(self, name: str | None) -> None:
        """Open one panel and close the others, or close them all. The layout this is in gives it its new size."""
        self.tab_row.setProperty("open", name is not None)
        restyle(self.tab_row)
        for panel, body in self.bodies.items():
            body.setVisible(panel == name)
            tab = self.tabs[panel]
            tab.setProperty("open", panel == name)
            restyle(tab)

    def set_light(self, panel: str, colour: str) -> None:
        """Show a dot of this colour on a panel's tab, after its name."""
        scale = 4  # drawn larger than it is shown, which keeps its edge smooth
        # The gap is part of the picture: a button has no setting for the space between its icon and its text
        pixmap = QPixmap((LIGHT + LIGHT_GAP) * scale, LIGHT * scale)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(colour))
        painter.drawEllipse(LIGHT_GAP * scale, 0, LIGHT * scale, LIGHT * scale)
        painter.end()
        tab = self.tabs[panel]
        # A button's icon is before its text. Laid out right to left, that is after it
        tab.setLayoutDirection(Qt.LayoutDirection.RightToLeft)
        tab.setIcon(QIcon(pixmap))
        tab.setIconSize(QSize(LIGHT + LIGHT_GAP, LIGHT))

    def show_value(self, name: str, value: Any) -> None:
        """Show an option's value, changed by something other than its control."""
        control = self.controls[name]
        control.blockSignals(True)
        if isinstance(control, QCheckBox):
            control.setChecked(value)
        elif isinstance(control, QComboBox):
            control.setCurrentIndex(control.findData(value))
        else:
            slider = OPTIONS[name].slider
            assert slider is not None
            control.setValue(round(value * slider[2]))
        control.blockSignals(False)

    def mousePressEvent(self, event):
        # A click between the controls is not a click on what is under the panel
        event.accept()

    mouseReleaseEvent = mouseDoubleClickEvent = mousePressEvent
