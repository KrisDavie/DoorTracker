"""The dialogs that pick an icon, a boss, an enemy or a supertile. Each has the one picked in choice."""

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QGridLayout, QTabWidget, QToolButton, QVBoxLayout, QWidget

import data.doors_sprite_data as sprites
from data.vanilla_data import vanilla_layout_optimized
from gui.Doors import rooms
from gui.Doors.bosses import BOSSES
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
    """The icons to put on a door: rows of marks, items and equipment, then the ways in. Those are this dungeon's
    entrances, in the same four places for every dungeon, and a place the player can get to."""

    # The marks; the items, with the two keys; the equipment; the upgrades. The sheet's slash mark is not here: it is
    # the first sword
    ROWS = (
        ("Bomb Door", "Dash Door", "Trap Door", "Skull", "Checkmark", "Crossmark", "Peg Switch", "Blue Peg", "Orange Peg", "Drop"),
        ("Bow", "Blue Boomerang", "Red Boomerang", "Hookshot", "Bombs", "Mushroom", "Magic Powder", "Fire Rod", "Ice Rod", "Lamp"),
        ("Bombos", "Ether", "Quake", "Hammer", "Shovel", "Ocarina", "Bug Catching Net", "Book of Mudora", "Bottle", "Magic Mirror"),
        ("Cane of Somaria", "Cane of Byrna", "Cape", "Pegasus Boots", "Power Glove", "Titans Mitts", "Flippers", "Moon Pearl", "Key Door", "Big Key Door"),
        ("Fighter Sword", "Master Sword", "Tempered Sword", "Golden Sword", "Blue Shield", "Red Shield", "Mirror Shield", "Green Mail", "Blue Mail", "Red Mail"),
        ("Magic Upgrade (1/2)", "Magic Upgrade (1/4)"),
    )
    ENTRANCES = 4  # the most a dungeon has
    SIDE = 32

    def __init__(self, parent, assets, world, taken):
        """taken: the entrances the map already has, which are greyed out."""
        super().__init__(parent, "Annotate door")
        for row, names in enumerate(self.ROWS):
            for column, name in enumerate(names):
                self.grid.addWidget(self._button(name, assets.icon(name), self.SIDE), row, column)
        self.grid.setRowMinimumHeight(len(self.ROWS), 8)  # a gap above the ways in
        ways_in = len(self.ROWS) + 1
        for column, name in enumerate(sprites.dungeon_lobbies[world]):
            self.grid.addWidget(self._button(name, assets.icon(name), self.SIDE, name in taken), ways_in, column)
        self.grid.addWidget(self._button(sprites.REACHABLE, assets.icon(sprites.REACHABLE), self.SIDE), ways_in, self.ENTRANCES)
        self.grid.addWidget(self._button(sprites.CHICKEN, assets.icon(sprites.CHICKEN), self.SIDE), ways_in, len(self.ROWS[0]) - 1)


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

        # Supertiles the vanilla layouts leave out, by dungeon
        laid_out = {tile for layout_data in vanilla_layout_optimized.values() for tile in layout_data["tiles"]}
        left_out = {}
        for tile in sorted(rooms.SUPERTILES):
            if tile not in laid_out:
                left_out.setdefault(rooms.SUPERTILES[tile].dungeon, []).append(tile)

        for name, layout_data in vanilla_layout_optimized.items():
            tiles = layout_data["tiles"]
            if not tiles:
                continue
            page = QWidget()
            grid = QGridLayout(page)
            grid.setSpacing(3)
            columns = [t["map_tile"][0] for t in tiles.values()]
            rows = [t["map_tile"][1] for t in tiles.values()]
            for tile, placement in tiles.items():
                button = self._button(tile, assets, unavailable)
                grid.addWidget(button, placement["map_tile"][1] - min(rows), placement["map_tile"][0] - min(columns))
            # A gap, then the rest in rows as wide as the layout
            width = max(columns) - min(columns) + 1
            below = max(rows) - min(rows) + 1
            grid.setRowMinimumHeight(below, 12)
            for index, tile in enumerate(left_out.get(name, [])):
                grid.addWidget(self._button(tile, assets, unavailable), below + 1 + index // width, index % width)

            tabs.addTab(page, "Other Lobby Tiles" if name == "Lobbyable_Tiles" else name.replace("_", " "))
            if name == dungeon:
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
