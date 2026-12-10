"""Mouse handling shared by both UIs: gui/Doors/mouse.py."""

import asyncio

from data.doors_sprite_data import dungeon_lobbies
from gui.Doors import mouse
from gui.Doors.bosses import BOSS_ROOMS
from gui.Doors.checks import checks
from gui.Doors.kill_rooms import KILL_ROOMS
from gui.Doors.mouse import Hit
from gui.Doors.rooms import SUPERTILES, Node
from gui.Doors.tracker import YES
from support import grow, new_tracker, next_link, open_doors, positions


def a_map(dungeon="Turtle_Rock", picks=(), answers=()):
    tracker = new_tracker(answers=answers, picks=picks)
    return tracker.maps[dungeon]


def click(dungeon, hit):
    asyncio.run(mouse.left_click(dungeon, hit))


def right_click(dungeon, hit, x=0.0, y=0.0):
    return asyncio.run(mouse.right_click(dungeon, hit, x, y))


def test_a_click_collects_a_check_and_a_right_click_takes_that_back():
    name = "Eastern Palace - Compass Chest"
    dungeon = a_map("Eastern_Palace")
    hit = Hit(node=Node(*checks[name]["tile"]), check=name)
    click(dungeon, hit)
    assert dungeon.tracker.progress.collected == {name}
    right_click(dungeon, hit)
    assert dungeon.tracker.progress.collected == set()


def test_a_click_on_a_boss_picks_it_and_a_right_click_takes_that_back():
    tile = next(iter(BOSS_ROOMS))
    dungeon = a_map(picks=["Arrghus", None])
    hit = Hit(node=Node(*tile), boss=tile)
    click(dungeon, hit)
    assert dungeon.model.bosses == {tile: "Arrghus"}
    # The second pick is None, as when the picker is closed: the boss stays set
    click(dungeon, hit)
    assert dungeon.model.bosses == {tile: "Arrghus"}
    right_click(dungeon, hit)
    assert dungeon.model.bosses == {}


def test_an_enemys_kind_is_picked_by_clicking_only_in_a_seed_with_enemies_shuffled():
    room = "PoD Mimics 1"
    enemy = (room, KILL_ROOMS[room].enemies[0].number)
    dungeon = a_map("Palace_of_Darkness", picks=["Stalfos"])
    hit = Hit(node=Node(*KILL_ROOMS[room].tile), enemy=enemy)
    click(dungeon, hit)
    assert dungeon.model.enemies == {} and dungeon.tracker.ui.offered == []

    dungeon.tracker.set_option("enemy_shuffle", True)
    click(dungeon, hit)
    assert dungeon.model.enemies == {enemy: "Stalfos"}
    right_click(dungeon, hit)
    assert dungeon.model.enemies == {}


def test_a_click_on_an_annotation_clicks_its_door_and_a_right_click_removes_it():
    dungeon = a_map(picks=["Bow"])
    model = dungeon.model
    door = next(door for tile in model.tiles for door in open_doors(model, tile))
    right_click(dungeon, Hit(door=door))
    assert dungeon.tracker.ui.offered == ["icon"] and model.special_doors[door] == "Bow"

    click(dungeon, Hit(icon=door))
    assert dungeon.selected_door == door
    # A click on the background cancels the link
    click(dungeon, Hit())
    assert dungeon.selected_door is None
    right_click(dungeon, Hit(icon=door))
    assert door not in model.special_doors


def test_a_click_on_an_entrances_icon_does_not_click_its_door():
    dungeon = a_map()
    door = next(door for tile in dungeon.model.tiles for door in open_doors(dungeon.model, tile))
    dungeon.annotate(door, next(iter(dungeon_lobbies[dungeon.model.tab_world])))
    assert door in dungeon.model.lobby_door_names()
    click(dungeon, Hit(icon=door))
    assert dungeon.selected_door is None


def test_a_click_on_a_drops_marker_says_the_player_can_use_it_and_a_right_click_takes_that_back():
    dungeon = a_map("Hyrule_Castle")
    hit = Hit(icon="Sewer Drop")
    click(dungeon, hit)
    assert not dungeon.model.assumed("Sewer Drop")
    right_click(dungeon, hit)
    assert dungeon.model.assumed("Sewer Drop")


def test_a_right_click_removes_a_link_the_player_made_and_does_nothing_to_another_line():
    dungeon = a_map()
    model = grow(dungeon.model, 5)
    made = next(edge for edge in model.edges() if edge.link is not None)
    other = next(edge for edge in model.edges() if edge.link is None)
    right_click(dungeon, Hit(edge=other))
    assert dungeon.tracker.ui.offered == [] and made.link in model.door_links
    right_click(dungeon, Hit(edge=made))
    assert made.link not in model.door_links


def test_a_rooms_menu_pins_it_and_asks_before_removing_it():
    dungeon = a_map(picks=[mouse.PIN, mouse.REMOVE], answers=[YES])
    model = dungeon.model
    model.add_link(*next_link(model))
    added = list(dungeon.tiles)[-1]
    node = next(node for node in model.nodes() if node.tile == added)
    right_click(dungeon, Hit(node=node))
    assert node in model.fixed
    assert dungeon.tracker.ui.offered == [(mouse.PIN, mouse.REMOVE)]
    right_click(dungeon, Hit(node=node))
    assert dungeon.tracker.ui.offered[-1] == (mouse.UNPIN, mouse.REMOVE)
    assert node.tile not in dungeon.tiles


def test_the_backgrounds_menu_adds_a_supertile_where_it_was_opened_and_leaves_the_view_to_the_ui():
    dungeon = a_map()
    tile = next(tile for tile in SUPERTILES if tile not in dungeon.unavailable_tiles())
    dungeon.tracker.ui.picks = [mouse.ADD, tile, mouse.FIT, mouse.RELAYOUT]
    assert right_click(dungeon, Hit(), 500.0, 400.0) is None
    assert tile in dungeon.tiles
    assert right_click(dungeon, Hit()) == mouse.FIT
    assert right_click(dungeon, Hit()) == mouse.RELAYOUT


def test_a_double_click_adds_a_supertile_beyond_a_door_or_where_the_background_was_clicked():
    dungeon = a_map()
    door = next(door for tile in dungeon.model.tiles for door in open_doors(dungeon.model, tile))
    places = []
    dungeon.add_tile = lambda tile, x, y: places.append((tile, x, y))
    dungeon.tracker.ui.picks = [(1, 1), (2, 2)]
    asyncio.run(mouse.double_click(dungeon, Hit(door=door), 0.0, 0.0))
    asyncio.run(mouse.double_click(dungeon, Hit(), 30.0, 40.0))
    assert places == [((1, 1), *dungeon.place_beyond(door)), ((2, 2), 30.0, 40.0)]


def test_dragging_moves_what_was_pressed_on_or_else_the_view():
    dungeon = a_map()
    model = grow(dungeon.model, 5)
    node = next(n for n in model.nodes() if len(model.blocks.of(n)) > 1)
    before = positions(model)

    press = mouse.Press(dungeon, Hit(node=node), node)
    assert press.drag(10.0, 0.0)
    asyncio.run(press.release(clicked=True))
    assert model.pos[node][0] == before[node][0] + 10.0 and not model.held
    # A press on a link that is drawn over a room drags that room
    edge = next(edge for edge in model.edges() if edge.link is not None)
    assert mouse.Press(dungeon, Hit(edge=edge), node).node == node
    # A press on the background drags no room: drag() returns False, and the UI pans the view
    assert not mouse.Press(dungeon, Hit(), None).drag(10.0, 0.0)


def test_a_ctrl_click_pins_the_block_and_a_middle_click_keeps_a_room_expanded():
    dungeon = a_map()
    model = grow(dungeon.model, 5)
    node = next(n for n in model.nodes() if len(model.blocks.of(n)) > 1)
    mouse.ctrl_click(dungeon, Hit(node=node), node)
    assert model.fixed == set(model.blocks.of(node))
    mouse.middle_click(dungeon, Hit(node=node))
    assert node in model.kept_expanded
