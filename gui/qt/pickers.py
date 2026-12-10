"""The picker dialogs for icons, bosses, enemies and supertiles. After exec(), choice holds what was picked."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QGridLayout, QTabWidget, QToolButton, QVBoxLayout, QWidget

from gui.Doors import rooms
from gui.Doors.bosses import BOSSES
from gui.Doors.choices import ICON_ROWS, tile_pages, ways_in
from gui.Doors.kill_rooms import NA, PICKS


class Picker(QDialog):
    """A grid of buttons. Clicking one sets choice to the button's name and accepts the dialog."""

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
        """A button for name. It shows picture scaled to side pixels without smoothing, or the name as text if
        picture is None. taken: the button is disabled and darkened."""
        button = QToolButton()
        if picture is None:
            button.setText(name)
        else:
            picture = picture.scaled(side, side, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
            icon = QIcon(picture)
            if taken:
                # Qt's default disabled icon is too pale, so use a darkened picture for the disabled state
                painter = QPainter(picture)
                painter.fillRect(picture.rect(), QColor(0, 0, 0, 190))
                painter.end()
                icon.addPixmap(picture, QIcon.Mode.Disabled)
            button.setIcon(icon)
            button.setIconSize(QSize(side, side))
            button.setToolTip(name.replace("_", " "))
        button.setEnabled(not taken)
        # _pick reads the name from the clicked button's objectName. clicked is not connected to a lambda holding the
        # name, because a lambda that captures a widget keeps it alive after it closes
        button.setObjectName(name)
        button.clicked.connect(self._pick)
        return button


class IconPicker(Picker):
    """Picks an icon for a door."""

    SIDE = 32

    def __init__(self, parent, assets, world, taken):
        """taken: entrances already on the map. Their buttons are disabled."""
        super().__init__(parent, "Annotate door")
        for row, names in enumerate(ICON_ROWS):
            for column, name in enumerate(names):
                self.grid.addWidget(self._button(name, assets.icon(name), self.SIDE), row, column)
        self.grid.setRowMinimumHeight(len(ICON_ROWS), 8)  # a gap above the ways_in row
        for name, column in ways_in(world).items():
            self.grid.addWidget(self._button(name, assets.icon(name), self.SIDE, name in taken), len(ICON_ROWS) + 1, column)


class BossPicker(Picker):
    ACROSS = 5
    SIDE = 64

    def __init__(self, parent, assets):
        super().__init__(parent, "Boss")
        for place, boss in enumerate(BOSSES):
            self.grid.addWidget(self._button(boss, assets.boss(boss), self.SIDE), place // self.ACROSS, place % self.ACROSS)


class EnemyPicker(Picker):
    ACROSS = 10
    SIDE = 40

    def __init__(self, parent, assets):
        super().__init__(parent, "Enemy")
        for place, kind in enumerate([*PICKS, NA]):
            button = self._button(kind, None if kind == NA else assets.enemy(kind), self.SIDE)
            # A fixed size, so that the N/A button, which has no picture, matches the others
            button.setFixedSize(self.SIDE + 8, self.SIDE + 8)
            self.grid.addWidget(button, place // self.ACROSS, place % self.ACROSS)


class EgPicker(QDialog):
    """Pick a supertile to add. Each tab shows one choices.TilePage: its layout grid, with its others grid below."""

    def __init__(self, parent, assets, dungeon, unavailable):
        """dungeon: the tab to show first. unavailable: supertiles whose buttons are disabled."""
        super().__init__(parent)
        self.setWindowTitle("Add supertile")
        self.choice = None
        self.buttons = {}  # tile -> its button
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
        button.setEnabled(tile not in unavailable)
        button.clicked.connect(self._pick)
        self.buttons[tile] = button
        return button

    def _pick(self):
        self.choice = next(tile for tile, button in self.buttons.items() if button is self.sender())
        self.accept()
