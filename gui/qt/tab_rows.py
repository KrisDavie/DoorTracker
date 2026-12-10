"""A tab bar whose tabs go onto more rows when it is too narrow for them all in one. Qt's own scrolls instead."""

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QAbstractButton, QStyle, QStyleOptionTab, QStylePainter, QTabBar, QWidget


class Tab(QAbstractButton):
    """One tab, sized and drawn by the style as a tab of Qt's own tab bar is."""

    def __init__(self, text: str, parent: QWidget):
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        # One of a bar's tabs is the current one: picking another unpicks it, and a click on it leaves it picked
        self.setAutoExclusive(True)

    def _option(self) -> QStyleOptionTab:
        option = QStyleOptionTab()
        option.initFrom(self)
        option.text, option.icon, option.iconSize = self.text(), self.icon(), self.iconSize()
        option.shape = QTabBar.Shape.RoundedNorth
        if self.isChecked():
            option.state |= QStyle.StateFlag.State_Selected
        return option

    def sizeHint(self) -> QSize:
        option, style, metrics = self._option(), self.style(), self.fontMetrics()
        # As QTabBar works out a tab's size: its text and icon, and the style's space round them
        wide = metrics.horizontalAdvance(self.text()) + self.iconSize().width() + 4 + style.pixelMetric(QStyle.PixelMetric.PM_TabBarTabHSpace, option, self)
        tall = max(metrics.height(), self.iconSize().height()) + style.pixelMetric(QStyle.PixelMetric.PM_TabBarTabVSpace, option, self)
        return style.sizeFromContents(QStyle.ContentsType.CT_TabBarTab, option, QSize(wide, tall), self)

    def paintEvent(self, event):
        QStylePainter(self).drawControl(QStyle.ControlElement.CE_TabBarTab, self._option())


class TabRows(QWidget):
    current_changed = Signal(int)  # the tab picked, by its place

    def __init__(self):
        super().__init__()
        self.tabs: list[Tab] = []  # in the order they were added

    def add_tab(self, text: str) -> None:
        tab = Tab(text, self)
        tab.setChecked(not self.tabs)  # the first is the current one until another is picked
        # A method, not a lambda: Qt would keep a lambda that holds this widget alive
        tab.toggled.connect(self._toggled)
        self.tabs.append(tab)
        self._lay_out()

    def _toggled(self, checked: bool) -> None:
        if checked:
            self.current_changed.emit(next(place for place, tab in enumerate(self.tabs) if tab is self.sender()))

    def set_current(self, place: int) -> None:
        self.tabs[place].setChecked(True)

    def set_icons(self, size: QSize, icons: list[QIcon]) -> None:
        """Give each tab its icon, all of one size."""
        for tab, icon in zip(self.tabs, icons, strict=True):
            tab.setIconSize(size)
            tab.setIcon(icon)
        self._lay_out()

    def _lay_out(self) -> None:
        """Put the tabs in rows, each as full as the bar's width lets it be, and make the bar as tall as the rows."""
        x = y = tall = 0
        for tab in self.tabs:
            size = tab.sizeHint()
            if x and x + size.width() > self.width():
                x, y = 0, y + tall
            tab.setGeometry(x, y, size.width(), size.height())
            x, tall = x + size.width(), size.height()
        self.setFixedHeight(y + tall)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._lay_out()
