"""Mouse handling in the map view, driven with real mouse events."""

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QImage, QTransform
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from data.doors_sprite_data import REACHABLE
from gui.Doors import mouse, pictures
from gui.Doors.bosses import BOSSES
from gui.Doors.kill_rooms import PICKS, PICTURES
from gui.Doors.mouse import Hit
from gui.Doors.rooms import DOORS, SUPERTILES
from gui.qt.graph_page import CountsItem, DoorsItem, IconItem, PlayerItem
from support import grow, open_doors, positions


class At:
    """Stands in for a mouse event at a point of the viewport."""

    def __init__(self, point):
        self.point = point

    def position(self):
        return QPointF(self.point)


def page_with_map(window, app):
    window.select_dungeon("Turtle_Rock")
    page = window.pages["Turtle_Rock"]
    grow(page.model, 5)
    page.rebuild()
    page.fit_view()
    app.processEvents()
    return page


def on_screen(page, x, y):
    return page.view.mapFromScene(QPointF(x, y))


def point_on(page, wanted):
    """A viewport point where this Hit is what the mouse is over."""
    if wanted.edge is not None:
        path = next(item for item in page._links if item.edge is wanted.edge).path()
        candidates = [path.pointAtPercent(k / 10) for k in range(1, 10)]
    else:
        x, y = page.model.pos[wanted.node]
        left, top, right, bottom = page.model.box(wanted.node)
        candidates = [QPointF(x + left + (right - left) * i / 6, y + top + (bottom - top) * j / 6) for i in range(1, 6) for j in range(1, 6)]
    for candidate in candidates:
        point = on_screen(page, candidate.x(), candidate.y())
        if page.hit_at(At(point)) == wanted:
            return point
    raise AssertionError(f"nowhere to click on {wanted}")


def test_the_mouse_leaving_the_map_clears_the_hover(window, app):
    page = page_with_map(window, app)
    node = next(iter(page._rooms))
    page.set_hover(Hit(node=node))
    assert page.status.text() != ""
    app.sendEvent(page.view, QEvent(QEvent.Type.Leave))
    assert page.status.text() == ""


def test_a_file_naming_doors_this_version_does_not_know_is_still_drawn(window, app):
    page = page_with_map(window, app)
    saved = page.dungeon.save()
    saved["door_links"].append({"door": "No Such Door N", "linked_door": saved["door_links"][0]["door"]})
    saved["lobby_doors"].append({"door": "No Such Door S", "lobby": "Nowhere"})
    saved["special_doors"]["No Such Door E"] = "Bow"

    page.dungeon.load(saved)
    app.processEvents()
    assert set(page._rooms) == set(page.model.nodes())


def test_a_hole_that_lands_where_the_original_games_does_is_not_picked_to_link(window, app):
    window.select_dungeon("Ice_Palace")
    page = window.pages["Ice_Palace"]
    hole = "Ice Bomb Drop Hole"
    for as_they_were in (True, False):
        page.model.settings["vanilla_drops"] = as_they_were
        page.model.add_tile(DOORS[hole].tile, has_been_lit=True)
        page.rebuild()
        page.fit_view()
        app.processEvents()
        QTest.mouseClick(page.view.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, on_screen(page, *page.model.port(hole)))
        assert page.dungeon.selected_door == (None if as_they_were else hole)


def test_linking_two_doors_by_clicking_then_removing_the_link(window, app):
    page = page_with_map(window, app)
    model, viewport = page.model, page.view.viewport()
    first, second = [doors[0] for doors in (open_doors(model, tile) for tile in model.tiles) if doors][:2]
    links = len(model.door_links)

    QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, on_screen(page, *model.port(first)))
    assert page.dungeon.selected_door == first
    QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, on_screen(page, *model.port(second)))
    assert page.dungeon.selected_door is None
    assert [(x.door, x.linked_door) for x in model.door_links[links:]] == [(first, second)]

    edge = next(item.edge for item in page._links if item.edge.link is model.door_links[-1])
    QTest.mouseClick(viewport, Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, point_on(page, Hit(edge=edge)))
    assert len(model.door_links) == links


def test_clicking_an_annotation_clicks_the_door_under_it(window, app, monkeypatch):
    page = page_with_map(window, app)
    model, viewport = page.model, page.view.viewport()
    door = next(door for tile in model.tiles for door in open_doors(model, tile))
    page.dungeon.annotate(door, "Bow")
    app.processEvents()
    point = on_screen(page, *model.port(door))
    assert page.hit_at(At(point)) == Hit(icon=door)

    QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert page.dungeon.selected_door == door
    page.dungeon.cancel_link()

    async def pick_tile(dungeon):
        return (1, 1)

    places = []
    monkeypatch.setattr(window, "pick_tile", pick_tile)
    monkeypatch.setattr(page.dungeon, "add_tile", lambda tile, x, y: places.append((x, y)))
    QTest.mouseDClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, point)
    assert places == [page.dungeon.place_beyond(door)]


def test_the_window_has_each_picture_at_the_size_it_draws_it(window):
    assets = window.assets
    tile = next(tile for tile in SUPERTILES if pictures.has_dead_rooms(tile))
    assert assets.tile(tile, 512).width() == 512 and assets.tile(tile, 100, trimmed=True).width() == 128
    # Trimmed, it is another picture
    assert assets.tile(tile, 512).toImage() != assets.tile(tile, 512, trimmed=True).toImage()
    assert assets.thumbnail(tile, 100).width() == 100
    for shown in (assets.icon("Bow"), assets.icon("Skull"), assets.icon(REACHABLE)):
        assert shown is not None and (shown.width(), shown.height()) == (16, 16)
    assert assets.boss(BOSSES[0]).width() == 32
    assert not assets.pot().isNull()
    # A picture is as its file has it, what is see-through included
    def pixels(image):
        # As they are drawn: one that is wholly see-through has no colour
        drawn = image.convertToFormat(QImage.Format.Format_ARGB32_Premultiplied)
        return [drawn.pixelColor(x, y).rgba() for y in range(drawn.height()) for x in range(drawn.width())]

    for kind in PICKS:
        assert pixels(assets.enemy(kind).toImage()) == pixels(QImage(str(PICTURES / f"{kind}.png"))), kind


def test_a_rooms_right_click_menu_pins_it(window, app):
    page = page_with_map(window, app)
    node = next(iter(page._rooms))

    def pick_the_first_entry():
        menu = QApplication.activePopupWidget()
        assert menu is not None
        assert [action.text() for action in menu.actions()][0] == mouse.PIN
        QTest.keyClick(menu, Qt.Key.Key_Down)
        QTest.keyClick(menu, Qt.Key.Key_Return)

    QTimer.singleShot(0, pick_the_first_entry)
    QTest.mouseClick(page.view.viewport(), Qt.MouseButton.RightButton, Qt.KeyboardModifier.NoModifier, point_on(page, Hit(node=node)))
    assert node in page.model.fixed


def test_dragging_moves_the_whole_block_and_pins_nothing(window, app):
    page = page_with_map(window, app)
    model, viewport = page.model, page.view.viewport()
    node = next(n for n in model.nodes() if len(model.blocks.of(n)) > 1)
    block = set(model.blocks.of(node))
    before = positions(model)
    start = point_on(page, Hit(node=node))

    QTest.mousePress(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start)
    for step in range(1, 7):
        QTest.mouseMove(viewport, start + QPoint(10 * step, 4 * step))
    QTest.mouseRelease(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, start + QPoint(60, 24))

    moves = {n: (model.pos[n][0] - before[n][0], model.pos[n][1] - before[n][1]) for n in before}
    assert moves[node][0] > 20
    assert {moves[n] for n in block} == {moves[node]}
    assert {moves[n] for n in before if n not in block} <= {(0.0, 0.0)}
    assert not model.fixed and not model.held

    QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, start + QPoint(60, 24))
    assert model.fixed == block


def test_the_player_is_drawn_over_a_rooms_counts_and_those_over_its_icons_and_door_dots(window, app):
    page = page_with_map(window, app)
    model = page.model
    tile = next(tile for tile in model.tiles if open_doors(model, tile))
    door = open_doors(model, tile)[0]
    model.annotate(door, "Bomb Door", [])
    page.rebuild()
    # The player stands on the door with the icon
    page.dungeon.auto_draw_player(DOORS[door].x * 512, DOORS[door].y * 512, tile)
    assert page._player.isVisible()
    # The items whose bounding box is at the player, topmost first
    at = page.scene.items(page._player.pos(), Qt.ItemSelectionMode.IntersectsItemBoundingRect, Qt.SortOrder.DescendingOrder, QTransform())
    kinds = [type(item) for item in at if isinstance(item, (PlayerItem, CountsItem, IconItem, DoorsItem))]
    assert kinds[:4] == [PlayerItem, CountsItem, IconItem, DoorsItem]


def test_the_player_marker_is_hidden_when_there_is_no_player(window, app):
    page = page_with_map(window, app)
    assert not page._player.isVisible()
    page.dungeon.auto_draw_player(256, 256, next(iter(page.model.tiles)))
    assert page._player.isVisible()
    page.dungeon.clear_player()
    assert not page._player.isVisible()


def test_the_player_marker_follows_an_arrival_in_another_part_of_a_split_supertile(window, app):
    window.select_dungeon("Turtle_Rock")
    page = window.pages["Turtle_Rock"]
    model = page.model
    tile = next(tile for tile, record in SUPERTILES.items() if record.dungeon == "Turtle_Rock" and len(record.parts) > 1)
    first, second = (SUPERTILES[tile].parts[part][0] for part in (0, 1))
    model.add_tile(tile, has_been_lit=True)
    # An icon on a door of each part has both parts drawn
    model.annotate(first, "Checkmark", [])
    model.annotate(second, "Checkmark", [])
    page.rebuild()
    here, there = model.rooms.node(first), model.rooms.node(second)
    assert here != there and {here, there} <= set(page._rooms)
    # The two parts are drawn apart
    model.pos[there] = [model.pos[here][0] + 300, model.pos[here][1]]
    page.dungeon.arrived(first)
    page.dungeon.auto_draw_player(DOORS[first].x * 512, DOORS[first].y * 512, tile)
    assert model.player is not None and model.player.node == here
    before = page._player.pos()
    page.dungeon.arrived(second)
    assert model.player.node == there
    assert page._player.pos().x() == before.x() + 300


def test_the_arrow_on_the_tab_of_the_players_dungeon_moves_no_tab(window, app):
    tabs = window.tab_bar.tabs

    def places():
        app.processEvents()
        return [tab.geometry() for tab in tabs]

    before = places()
    window.highlight_dungeon("Eastern_Palace")
    assert places() == before
    assert [tab.text() for tab in tabs if tab.icon().cacheKey() == window._tab_arrow.cacheKey()] == ["Eastern Palace"]


def test_the_tabs_go_onto_more_rows_when_the_window_is_too_narrow_for_one(window, app):
    bar, tabs = window.tab_bar, window.tab_bar.tabs

    def rows():
        app.processEvents()
        return sorted({tab.y() for tab in tabs})

    # The test screen is narrower than the window, so there is more than one row to begin with
    before, row = len(rows()), tabs[0].height()
    window.resize(400, window.height())
    # Every tab is in the bar, and the bar is as tall as its rows
    assert len(rows()) > before and max(tab.geometry().right() for tab in tabs) < bar.width()
    assert bar.height() == row * len(rows())
    # A click on a tab of any row shows its page
    QTest.mouseClick(tabs[-1], Qt.MouseButton.LeftButton)
    assert window.current_dungeon() == list(window.pages)[-1]
