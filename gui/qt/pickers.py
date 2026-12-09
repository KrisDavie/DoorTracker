"""The dialogs that pick an icon, a boss, an enemy or a supertile. Each has the one picked in choice."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QGridLayout, QTabWidget, QToolButton, QVBoxLayout, QWidget

from gui.Doors import rooms
from gui.Doors.bosses import BOSSES
from gui.Doors.choices import ICON_ROWS, tile_pages, ways_in
from gui.Doors.kill_rooms import NA, PICKS


class Picker(QDialog):
    """A dialog of buttons, each named for what it picks: choice is the name of the one clicked."""

    def __init__(self, parent, title):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.choice = None
        self.grid = QGridLayout(self)
        self.grid.setSpacing(2)

    def _pick(self):
        self.choice = self.sender().objectName()
        self.accept()

    def _button(self, name: str, picture: QPixmap | None, side: int, taken: bool = False) -> QToolButton:
        """A button that picks this name: with its picture, enlarged to this many pixels across with hard edges,
        or with its name where it has none. taken: it cannot be picked, and is greyed out."""
        button = QToolButton()
        if picture is None:
            button.setText(name)
        else:
            picture = picture.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
            icon = QIcon(picture)
            if taken:
                # Dark, where Qt's own greying of a button that cannot be pressed is pale
                painter = QPainter(picture)
                painter.fillRect(picture.rect(), QColor(0, 0, 0, 190))
                painter.end()
                icon.addPixmap(picture, QIcon.Mode.Disabled)
            button.setIcon(icon)
            button.setIconSize(QSize(side, side))
            button.setToolTip(name.replace("_", " "))
        button.setEnabled(not taken)
        # Signals go to methods, never lambdas: Qt keeps a lambda that holds a widget alive, and the widget with it
        button.setObjectName(name)
        button.clicked.connect(self._pick)
        return button


class IconPicker(Picker):
    """The icons to put on a door."""

    SIDE = 32

    def __init__(self, parent, assets, world, taken):
        """taken: the entrances the map already has, which are greyed out."""
        super().__init__(parent, "Annotate door")
        for row, names in enumerate(ICON_ROWS):
            for column, name in enumerate(names):
                self.grid.addWidget(self._button(name, assets.icon(name), self.SIDE), row, column)
        self.grid.setRowMinimumHeight(len(ICON_ROWS), 8)  # a gap above the ways in
        for name, column in ways_in(world).items():
            self.grid.addWidget(self._button(name, assets.icon(name), self.SIDE, name in taken), len(ICON_ROWS) + 1, column)


class BossPicker(Picker):
    """The bosses a boss room can have, to pick the one it has."""

    ACROSS = 5
    SIDE = 64

    def __init__(self, parent, assets):
        super().__init__(parent, "Boss")
        for place, boss in enumerate(BOSSES):
            self.grid.addWidget(self._button(boss, assets.boss(boss), self.SIDE), place // self.ACROSS, place % self.ACROSS)


class EnemyPicker(Picker):
    """The kinds one of a kill room's enemies can be, to pick the one it is."""

    ACROSS = 10
    SIDE = 40

    def __init__(self, parent, assets):
        super().__init__(parent, "Enemy")
        for place, kind in enumerate([*PICKS, NA]):
            button = self._button(kind, None if kind == NA else assets.enemy(kind), self.SIDE)
            # All one size, the one with no picture too
            button.setFixedSize(self.SIDE + 8, self.SIDE + 8)
            self.grid.addWidget(button, place // self.ACROSS, place % self.ACROSS)


class EgPicker(QDialog):
    """Pick a supertile to add. Each dungeon's tab is its vanilla layout, with its other supertiles underneath."""

    def __init__(self, parent, assets, dungeon, unavailable):
        """dungeon: the one whose tab is shown first. unavailable: the supertiles that cannot be picked."""
        super().__init__(parent)
        self.setWindowTitle("Add supertile")
        self.choice = None
        self.buttons = {}  # by supertile
        tabs = QTabWidget()
        layout = QVBoxLayout(self)
        layout.addWidget(tabs)

        for tile_page in tile_pages():
            page = QWidget()
            grid = QGridLayout(page)
            grid.setSpacing(3)
            for tile, place in tile_page.layout.items():
                grid.addWidget(self._button(tile, assets, unavailable), *place)
            below = grid.rowCount()
            grid.setRowMinimumHeight(below, 12)
            for tile, (row, column) in tile_page.others.items():
                grid.addWidget(self._button(tile, assets, unavailable), below + 1 + row, column)
            tabs.addTab(page, tile_page.title)
            if tile_page.dungeon == dungeon:
                tabs.setCurrentWidget(page)

    def _button(self, tile, assets, unavailable):
        button = QToolButton()
        button.setIcon(QIcon(assets.thumbnail(tile, 96)))
        button.setIconSize(QSize(96, 96))
        button.setToolTip(rooms.WHOLE.title(rooms.Node(*tile)))
        # Disabled if already on the map or used up
        button.setEnabled(tile not in unavailable)
        button.clicked.connect(self._pick)
        self.buttons[tile] = button
        return button

    def _pick(self):
        self.choice = next(tile for tile, button in self.buttons.items() if button is self.sender())
        self.accept()
