"""Janker Door Tracker: auto-tracks ALttP door randomizer dungeon layouts through SNI. Qt entry point.

MainWindow implements the UI protocol of gui/Doors/tracker.py, which holds the state and logic.
"""

import argparse
import asyncio
import contextlib
import functools
import signal
import sys
import traceback
from collections.abc import Coroutine
from pathlib import Path
from typing import Any, TypeVar

from PIL import Image
from PySide6.QtCore import QByteArray, QPointF, QSize, QStandardPaths, Qt, QTimer
from PySide6.QtGui import QAction, QColor, QCursor, QIcon, QImage, QKeySequence, QPainter, QPalette, QPixmap, QPolygonF
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from gui import files
from gui.Doors import link_sprite, rooms
from gui.Doors.options import AI_DISCLOSURE, CREDITS, OPTIONS, TRACKING_BUTTONS
from gui.Doors.tracker import BLOCK_OPTIONS, DungeonMap, Storage, Tracker
from gui.qt.graph_page import Assets, GraphPage, wait_cursor
from gui.qt.pickers import BossPicker, EgPicker, EnemyPicker, IconPicker
from gui.qt.settings_panel import SettingsPanels
from gui.qt.tab_rows import TabRows

WINDOW_SIZES = {"small": (1064, 632), "medium": (1588, 888), "large": (2088, 1144)}
TITLE = "Janker Door Tracker"
TRACKER_FILES = "Yaml Files (*.yaml *.yml);;All Files (*)"
TAB_ARROW = QSize(8, 10)  # the arrow on the tab of the dungeon the player is in

Result = TypeVar("Result")


def tab_arrows(colour: QColor) -> tuple[QIcon, QIcon]:
    """The arrow for a tab, and the same space with nothing in it."""
    # Drawn larger than it is shown, which keeps its edges smooth on a dense screen
    scale = 4
    wide, tall = TAB_ARROW.width() * scale, TAB_ARROW.height() * scale
    blank = QPixmap(wide, tall)
    blank.fill(Qt.GlobalColor.transparent)
    arrow = QPixmap(blank)
    painter = QPainter(arrow)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(colour)
    painter.drawPolygon(QPolygonF([QPointF(0, 0), QPointF(wide, tall / 2), QPointF(0, tall)]))
    painter.end()
    return QIcon(arrow), QIcon(blank)


class MainWindow(QMainWindow):
    """The desktop window. Implements gui/Doors/tracker.py's UI."""

    def __init__(self, args: argparse.Namespace, storage: Storage):
        super().__init__()
        self.setWindowTitle(TITLE)
        self.loop: asyncio.AbstractEventLoop | None = None  # created by _asyncio_loop on first use
        self._pump: QTimer | None = None  # the timer that runs the asyncio loop: see start_task
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._autosave_due)
        self._player_heads: dict[bytes, QPixmap] = {}  # sprite bytes -> pixmap. A cache for player_head
        self.pages: dict[str, GraphPage] = {}  # dungeon name -> its page, in tab order
        self.tracker = Tracker(self, storage, args)
        settings = self.tracker.settings
        geometry = None if args.size else settings["window"]
        # restoreGeometry returns False for bytes that are not a geometry
        if not (geometry and self.restoreGeometry(QByteArray.fromHex(geometry.encode()))):
            self.resize(*WINDOW_SIZES[args.size or "medium"])

        eg_map = Path(__file__).parent / "data" / "maps" / "egmap.png"
        self.assets = Assets(Image.open(eg_map))

        # A tab for each dungeon, and under them the page of the one picked
        self.tab_bar = TabRows()
        self.tabs = QStackedWidget()
        self.tab_bar.current_changed.connect(self.tabs.setCurrentIndex)
        central = QWidget()
        column = QVBoxLayout(central)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        column.addWidget(self._build_status_row())
        column.addWidget(self.tab_bar)
        # The Seed, View and Tracking panels are over the top right corner of the map, in whichever tab is shown:
        # what they set is the same in every tab. They share the pages' place in the layout, which keeps them in
        # its corner
        self.panels = SettingsPanels(
            settings,
            self._set_option,
            {
                # fit and relayout are the View panel's buttons. The Tracking panel's buttons call Tracker.press
                "fit": self._fit,
                "relayout": self._relayout,
                **{name: functools.partial(self._press, name) for name in TRACKING_BUTTONS},
            },
        )
        self.tracking_box = self.panels.boxes["tracking"]
        # clicked, not toggled: only a tick made by hand
        self.tracking_box.clicked.connect(self._tracking_clicked)
        self.device_list = self.panels.dropdowns["device"]
        # Only a pick made by hand: filling the list is not one
        self.device_list.activated.connect(self._device_picked)
        self.devices_changed()
        self.tracking_changed()
        over = QGridLayout()
        over.addWidget(self.tabs, 0, 0)
        over.addWidget(self.panels, 0, 0, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
        column.addLayout(over, 1)
        self.setCentralWidget(central)
        for name, dungeon in self.tracker.maps.items():
            page = GraphPage(self, dungeon, self.assets, use_gl=not args.no_gl)
            self.pages[name] = page
            self.tabs.addWidget(page)
            self.tab_bar.add_tab(name.replace("_", " "))
        # The tab of the dungeon the player is in has an arrow. Every other tab has the arrow's space, so that no
        # tab moves when the arrow does
        self._tab_arrow, self._no_tab_arrow = tab_arrows(self.tab_bar.palette().color(QPalette.ColorRole.WindowText))
        self.highlight_dungeon(None)
        if settings["tab"] in self.pages:
            self.select_dungeon(settings["tab"])
        self._build_menus()

    def _build_menus(self):
        bar = self.menuBar()
        file_menu = bar.addMenu("File")
        file_menu.addAction("New", self.new_map).setShortcut(QKeySequence.StandardKey.New)
        file_menu.addAction("Open Tracker Data", self._open).setShortcut(QKeySequence.StandardKey.Open)
        file_menu.addAction("Save Tracker Data", self.save_file).setShortcut(QKeySequence.StandardKey.Save)
        self.autosave_action = QAction("Autosave", self, checkable=True)
        self.autosave_action.setChecked(self.tracker.autosave_on)
        # triggered is only emitted for a click. toggled would also be emitted by setChecked in autosave_changed
        self.autosave_action.triggered.connect(self._set_autosave)
        file_menu.addAction(self.autosave_action)
        file_menu.addSeparator()
        file_menu.addAction("Exit", self.close)
        help_menu = bar.addMenu("Help")
        help_menu.addAction("AI Disclosure", self._ai_disclosure)
        help_menu.addAction("Credits", self._credits)

    def _build_status_row(self) -> QWidget:
        """The row above the tabs: the hover text and the FPS readout."""
        status_row = QWidget()
        row = QHBoxLayout(status_row)
        row.setContentsMargins(6, 3, 6, 3)
        self.status = QLabel("")  # shows the hover text
        self.status.setMinimumWidth(50)
        row.addWidget(self.status, 1)
        # Frames drawn by the current tab in the last second, and the last frame's duration
        self.fps_label = QLabel("")
        self.fps_label.setMinimumWidth(self.fps_label.fontMetrics().horizontalAdvance("000 fps  00.0 ms") + 8)
        self.fps_label.setVisible(self.tracker.settings["show_fps"])
        row.addWidget(self.fps_label)
        return status_row

    # ----------------------------------------------- menu and panel handlers

    # The menu and panel signals are connected to the methods below, not to lambdas: a lambda that captures the window
    # keeps it alive after it closes

    def new_map(self) -> None:
        self.run(self.tracker.new_map())

    def _open(self) -> None:
        file, _ = QFileDialog.getOpenFileName(self, "Open Tracker Data", ".", TRACKER_FILES)
        if file:
            self.load_file(file)

    def load_file(self, file: str) -> bool:
        """Open a tracker file or a spoiler log. Returns False, with the map unchanged, if nothing was loaded."""
        try:
            with open(file, mode="r") as fh:
                text = fh.read()
        except UnicodeDecodeError:
            text = ""  # not a text file. For empty text, open_text shows its "File not opened" warning
        return self.run(self.tracker.open_text(text, file))

    def save_file(self) -> None:
        file, _ = QFileDialog.getSaveFileName(self, "Save Tracker Data", ".", TRACKER_FILES)
        if not file:
            return
        if not file.endswith((".yaml", ".yml")):
            file += ".yaml"
        try:
            files.write_text(Path(file), self.tracker.tracker_file())
        except OSError as error:
            traceback.print_exc()
            self.warn("Tracker data not saved", f"{file}\n\n{error!r}")

    def _set_autosave(self, checked: bool) -> None:
        self.tracker.set_autosave(checked)

    def _ai_disclosure(self) -> None:
        QMessageBox.about(self, "AI Disclosure", AI_DISCLOSURE)

    def _credits(self) -> None:
        QMessageBox.about(self, "Credits", CREDITS)

    def _set_option(self, name: str, value: bool | float | str) -> None:
        with wait_cursor() if name in BLOCK_OPTIONS else contextlib.nullcontext():
            self.tracker.set_option(name, value)

    def _fit(self) -> None:
        self.current_page().fit_view()

    def _relayout(self) -> None:
        self.current_page().relayout()

    def _tracking_clicked(self, on: bool) -> None:
        self.tracker.set_tracking(on)

    def _device_picked(self, place: int) -> None:
        self.tracker.pick_device(self.device_list.itemText(place))

    def _press(self, button: str) -> None:
        self.run(self.tracker.press(button))

    # ------------------------------------------------------------------------ tabs

    def current_page(self) -> GraphPage:
        return list(self.pages.values())[self.tabs.currentIndex()]

    def current_dungeon(self) -> str:
        return self.current_page().dungeon.name

    def select_dungeon(self, dungeon: str) -> None:
        self.tab_bar.set_current(list(self.pages).index(dungeon))

    def highlight_dungeon(self, dungeon: str | None) -> None:
        self.tab_bar.set_icons(TAB_ARROW, [self._tab_arrow if name == dungeon else self._no_tab_arrow for name in self.pages])

    # --------------------------------------------------------------------- dialogs

    async def ask(self, title: str, text: str, *answers: str, warning: bool = False) -> str:
        """QMessageBox.exec blocks until the dialog is closed, so this coroutine never suspends. The auto-tracking task
        does not run while the dialog is open."""
        box = QMessageBox(QMessageBox.Icon.Warning if warning else QMessageBox.Icon.Question, title, text, parent=self)
        buttons = {box.addButton(answer, QMessageBox.ButtonRole.ActionRole): answer for answer in answers}
        last = list(buttons)[-1]
        box.setEscapeButton(last)
        if warning:
            box.setTextFormat(Qt.TextFormat.RichText)
            box.setDefaultButton(last)
        box.exec()
        return buttons.get(box.clickedButton(), answers[-1])

    def warn(self, title: str, text: str) -> None:
        QMessageBox.warning(self, title, text)

    # Like ask, the pickers and the menu block until they are closed

    async def pick_icon(self, dungeon: DungeonMap) -> str | None:
        dialog = IconPicker(self, self.assets, dungeon.model.tab_world, dungeon.entrances_taken())
        return dialog.choice if dialog.exec() else None

    async def pick_boss(self) -> str | None:
        dialog = BossPicker(self, self.assets)
        return dialog.choice if dialog.exec() else None

    async def pick_enemy(self) -> str | None:
        dialog = EnemyPicker(self, self.assets)
        return dialog.choice if dialog.exec() else None

    async def pick_tile(self, dungeon: DungeonMap) -> rooms.Tile | None:
        dialog = EgPicker(self, self.assets, dungeon.name, dungeon.unavailable_tiles())
        return dialog.choice if dialog.exec() else None

    async def menu(self, *entries: str) -> str | None:
        menu = QMenu(self)
        actions = {menu.addAction(entry): entry for entry in entries}
        chosen = menu.exec(QCursor.pos())
        menu.deleteLater()
        return actions.get(chosen) if chosen is not None else None

    # ----------------------------------------------- updates from the tracker

    def option_changed(self, name: str) -> None:
        value = self.tracker.settings[name]
        # Update the setting's control. The change may have come from a tracker file or the game, not from the control
        if name in OPTIONS:
            self.panels.show_value(name, value)
            self.panels.controls[name].setEnabled(self.tracker.can_set(name))
        if name == "show_fps":
            self.fps_label.setVisible(value)
        for page in self.pages.values():
            page.option_changed(name)

    def autosave_changed(self) -> None:
        self.autosave_action.setChecked(self.tracker.autosave_on)

    def tracking_changed(self) -> None:
        on = self.tracker.tracking
        self.tracking_box.setChecked(on)
        self.device_list.setEnabled(on and self.device_list.count() > 0)
        self.panels.buttons["refresh_devices"].setEnabled(on)
        self.panels.set_light("Tracking", self.tracker.light)
        self.setWindowTitle(f"{TITLE} - {self.tracker.status}" if self.tracker.status else TITLE)

    def devices_changed(self) -> None:
        devices = self.tracker.devices
        self.device_list.clear()
        self.device_list.addItems(devices)
        # None of them, if the one in use is no longer listed
        self.device_list.setCurrentIndex(self.device_list.findText(self.tracker.device or ""))
        self.device_list.setPlaceholderText("" if devices else "No Devices")
        self.device_list.setEnabled(self.tracker.tracking and bool(devices))

    def map_changed(self, dungeon: str) -> None:
        self.pages[dungeon].rebuild()

    def map_replaced(self, dungeon: str) -> None:
        self.pages[dungeon].map_replaced()

    def rooms_moved(self, dungeon: str) -> None:
        self.pages[dungeon].rooms_moved()

    def player_moved(self, dungeon: str) -> None:
        self.pages[dungeon].player_moved()

    def held_changed(self) -> None:
        for page in self.pages.values():
            page.held_changed()

    def repaint_maps(self) -> None:
        for page in self.pages.values():
            page.scene.update()

    def player_head(self) -> QPixmap | None:
        """The player's head sprite as a pixmap. None if tracker.player_head is None. The player is then drawn as a cross."""
        head = self.tracker.player_head
        if head is None:
            return None
        if head not in self._player_heads:
            size = link_sprite.SIZE
            self._player_heads[head] = QPixmap.fromImage(QImage(head, size, size, QImage.Format.Format_RGBA8888))
        return self._player_heads[head]

    # ----------------------------------------------------------- timers and asyncio

    def save_after(self, seconds: float) -> None:
        self._save_timer.start(round(seconds * 1000))

    def cancel_save(self) -> None:
        self._save_timer.stop()

    def _autosave_due(self) -> None:
        self.tracker.autosave_due()

    def _asyncio_loop(self) -> asyncio.AbstractEventLoop:
        if self.loop is None:
            self.loop = asyncio.new_event_loop()
        return self.loop

    def run(self, decision: Coroutine[Any, Any, Result]) -> Result:
        """Run a Tracker coroutine and return its result. The coroutine only awaits this window's dialogs, which block
        instead of suspending, so run_until_complete returns as soon as the coroutine does."""
        return self._asyncio_loop().run_until_complete(decision)

    def start_task(self, work: Coroutine[Any, Any, None]) -> asyncio.Task[None]:
        """Schedule a coroutine as an asyncio task. A Qt timer runs the asyncio loop every 10 ms."""
        task = self._asyncio_loop().create_task(work)
        if self._pump is None:
            self._pump = QTimer(self)
            self._pump.setInterval(10)
            self._pump.timeout.connect(self._pump_asyncio)
            self._pump.start()
        return task

    def _pump_asyncio(self):
        """Run pending asyncio callbacks once, from the Qt timer."""
        loop = self.loop
        # The loop is already running if a task has a dialog open: the dialog's Qt event loop fires this timer too
        if loop is None or loop.is_running():
            return
        loop.call_soon(loop.stop)
        loop.run_forever()

    def closeEvent(self, event):
        self.tracker.stop_tracking()
        self.tracker.save_now()
        self.tracker.set_setting("window", bytes(self.saveGeometry().toHex().data()).decode())
        super().closeEvent(event)


def install_interrupt_handler(app, window):
    """Close the window on Ctrl+C.

    Python signal handlers only run when the interpreter does, so a no-op timer wakes it while Qt's
    event loop is running.
    """
    signal.signal(signal.SIGINT, lambda signum, frame: window.close())
    wake = QTimer(app)
    wake.timeout.connect(lambda: None)
    wake.start(150)
    app._interrupt_wake = wake


def main():
    parser = argparse.ArgumentParser(description="Auto-tracker for dungeon layouts in the ALttP door randomizer")
    parser.add_argument("tracker_file", nargs="?", default=None, help="Tracker data (yaml) or spoiler to load on startup")
    parser.add_argument("--size", choices=list(WINDOW_SIZES), default=None, help="Set the window size, instead of the size it last had")
    parser.add_argument("--port", type=int, default=8191, help="SNI connection port")
    parser.add_argument("--debug", action="store_true", default=False, help="Enable debug logging")
    parser.add_argument(
        "--no-autotrack",
        action="store_true",
        default=False,
        help="Don't automatically track doors (No SNI connection - Race Legal)",
    )
    parser.add_argument("--no-gl", action="store_true", default=False, help="Draw without OpenGL")
    args, qt_args = parser.parse_known_args()

    app = QApplication([sys.argv[0]] + qt_args)
    # Names the per-user folder
    app.setApplicationName("JankerDoorTracker")
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "data" / "JankerTracker.ico")))
    folder = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation))
    folder.mkdir(parents=True, exist_ok=True)
    window = MainWindow(args, files.FileStorage(folder))
    window.show()
    install_interrupt_handler(app, window)
    # The last run's map is restored unless a file was given and it loaded
    loaded = bool(args.tracker_file) and window.load_file(args.tracker_file)
    window.tracker.start_autosave(restore=not loaded)
    if window.tracker.settings["tracking"] and not args.no_autotrack:
        window.tracker.start_tracking()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
