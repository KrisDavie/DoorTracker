"""Tests web/page.py outside a browser, with fake js and pyodide modules."""

import asyncio
import importlib
import json
import sys
import types
from pathlib import Path

import pytest

from gui.Doors import mouse
from gui.Doors.graph_model import Player
from support import open_doors

WEB = Path(__file__).resolve().parent.parent / "web"
TAB = "Hyrule_Castle"


class JsException(Exception):
    pass


class JsPage:
    """A fake of the functions page.js exposes to page.py. Records each call in calls. Each showMenu call returns the
    next value of picks, which the test sets."""

    def __init__(self):
        self.calls = []  # (name, arguments)
        self.picks = []

    def __getattr__(self, name):
        def called(*arguments):
            self.calls.append((name, arguments))

        return called

    def names(self):
        return [name for name, _arguments in self.calls]

    async def showMenu(self, entries):
        self.calls.append(("showMenu", json.loads(entries)))
        return self.picks.pop(0)


class LocalStorage(dict):
    blocked = False

    def getItem(self, name):
        if self.blocked:
            raise JsException("The operation is insecure.")
        return self.get(name)

    def setItem(self, name, text):
        self[name] = text

    def removeItem(self, name):
        self.pop(name, None)

    def key(self, number):
        return list(self)[number]

    @property
    def length(self):
        return len(self)


@pytest.fixture
def browser(monkeypatch):
    """Installs fake js and pyodide modules. Yields the fake js."""
    canvas = types.SimpleNamespace(clientWidth=800, clientHeight=600)
    document = types.SimpleNamespace(getElementById=lambda name: canvas)
    # "from js import page" works for any object in sys.modules that has the attribute
    js = types.SimpleNamespace(page=JsPage(), localStorage=LocalStorage(), document=document)
    ffi = types.SimpleNamespace(JsException=JsException)
    for name, module in {"js": js, "pyodide": types.SimpleNamespace(ffi=ffi), "pyodide.ffi": ffi}.items():
        monkeypatch.setitem(sys.modules, name, module)
    monkeypatch.syspath_prepend(str(WEB))
    # Make each test import page again, so that it binds to this test's js. pictures is web/pictures.py
    for name in ("page", "pictures"):
        monkeypatch.delitem(sys.modules, name, raising=False)
    yield js
    for name in ("page", "pictures"):
        sys.modules.pop(name, None)


@pytest.fixture
def page(browser):
    page = importlib.import_module("page").Page()
    page.tracker.show(TAB)
    return page


def test_what_the_page_is_given_to_draw_is_whole(page):
    contents, scene, positions = json.loads(page.contents()), json.loads(page.scene()), json.loads(page.positions())
    assert TAB in contents["dungeons"] and json.loads(page.held())["slots"]
    assert scene["rooms"] and len(positions["rooms"]) == len(scene["rooms"])
    assert scene["links"] and len(positions["links"]) == len(scene["links"])
    # Every picture is in a folder that web/build.py writes
    folders = {"rooms", "icons", "items", "bosses", "enemies"}
    pictures = [room["picture"] for room in scene["rooms"]] + [choice["picture"] for choice in contents["bosses"]]
    assert {picture.split("/")[0] for picture in pictures} <= folders


def test_a_click_goes_to_what_page_js_found_under_the_mouse(page, browser):
    json.loads(page.scene())
    node = page.nodes[0]
    door = open_doors(page.model, node.tile)[0]
    page.press(json.dumps({"door": door, "room": 0}))
    asyncio.run(page.release(0, 0.0, 0.0))
    assert page.map.selected_door == door

    # A right click on a room opens its menu and performs the pick
    browser.page.picks = [mouse.PIN]
    page.press(json.dumps({"room": 0}))
    assert asyncio.run(page.release(2, 0.0, 0.0)) is None
    (menu,) = [entries for name, entries in browser.page.calls if name == "showMenu"]
    assert mouse.PIN in menu and node in page.model.fixed
    # FIT is returned for page.js to perform
    browser.page.picks = [mouse.FIT]
    page.press(json.dumps({}))
    assert asyncio.run(page.release(2, 0.0, 0.0)) == mouse.FIT


def test_a_dragged_room_moves_and_a_dragged_background_does_not(page):
    json.loads(page.scene())
    node = page.nodes[0]
    before = list(page.model.pos[node])
    page.press(json.dumps({"room": 0}))
    assert page.drag(30.0, 0.0)
    asyncio.run(page.release(None, 0.0, 0.0))
    assert page.model.pos[node][0] == pytest.approx(before[0] + 30)
    page.press(json.dumps({}))
    assert not page.drag(30.0, 0.0)


def test_the_view_is_moved_to_follow_the_player(page, browser):
    page.tracker.set_option("follow_player", True)
    json.loads(page.scene())
    node = page.nodes[0]
    x, y = page.model.pos[node]
    page.map.move_camera(x + 2000, y, 1.0)
    page.model.player = Player(node, 256, 256)
    page.player_moved(TAB)
    assert browser.page.calls[-1] == ("cameraMoved", (TAB, x, y, 1.0))


def test_a_browser_that_blocks_storage_gets_a_warning_and_a_page_that_works(browser):
    browser.localStorage.blocked = True
    page = importlib.import_module("page").Page()
    assert "warn" in browser.page.names()
    page.tracker.set_option("labels", False)
    assert page.tracker.storage.names() and not browser.localStorage
