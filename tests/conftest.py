import argparse
import gc
import os

import pytest

# No windows on screen while testing; must be set before Qt starts
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="session")
def app():
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.fixture
def open_window(app):
    """Yields open_window(folder=None, size="medium"), which opens a MainWindow that is not connected to SNI. The
    window stores its files in folder, or in memory if folder is None. Every opened window is closed after the test."""
    import DoorsTracker
    from gui.files import FileStorage
    from support import MemoryStorage

    opened = []

    def open_window(folder=None, size="medium"):
        args = argparse.Namespace(tracker_file=None, size=size, port=8191, debug=False, no_autotrack=True, no_gl=True)
        window = DoorsTracker.MainWindow(args, FileStorage(folder) if folder else MemoryStorage())
        window.show()
        app.processEvents()
        opened.append(window)
        return window

    yield open_window
    while opened:
        opened.pop().close()
    # A window and its tabs refer to each other, so only the garbage collector frees them, and left to itself it
    # runs too rarely: the windows of dozens of tests pile up, at over 300 MB each
    gc.collect()


@pytest.fixture
def window(open_window):
    return open_window()


@pytest.fixture
def tracker():
    """The tracker with no window."""
    from support import new_tracker

    return new_tracker()
