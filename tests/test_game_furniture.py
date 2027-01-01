"""Production generation, collision, visibility and an actual furnished round trip."""
from collections import deque
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from actions import BumpAction, MovementAction, PickupAction
from art_ids import SpriteId
from engine import Engine, RunOutcome
from entity import Actor
import entity_factories
from exceptions import Impossible
from floor_analysis import analyze_floor, SIDES
from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, Site, SizedOffering, occupied_tiles
from game_map import GameMap
from maze.basemap import BaseMap, Position, Tile
from savegame import load_game, write_save
from setup_game import new_game
from household.environment import environment
from household.motivation import Activity, GUARD
from furniture_movement import occupiable


def cardinal_path(game_map: GameMap, start: Position, goal: Position) -> list[Position]:
    """Independent coordinate traversal through the actual ordinary movement mask."""
    parents: dict[Position, Position | None] = {start: None}
    queue = deque([start])
    while queue and goal not in parents:
        x, y = queue.popleft()
        for _, dx, dy in SIDES:
            point = x+dx, y+dy
            if game_map.in_bounds(*point) and game_map.walkable[point] and point not in parents:
                parents[point] = (x, y)
                queue.append(point)
    if goal not in parents:
        raise AssertionError(f"No ordinary path from {start} to {goal}")
    route = []
    point = goal
    while point != start:
        route.append(point)
        previous = parents[point]
        assert previous is not None
        point = previous
    return list(reversed(route))


class GameFurnitureTests(TestCase):
    def test_generated_population_and_fixtures(self) -> None:
        engine = new_game(seed=42, household_floor=8)
        world = engine.game_world
        self.assertIs(engine.game_map, world.tower[7])
        self.assertEqual((engine.player.x, engine.player.y), engine.game_map.entry_location)
        self.assertEqual(engine.time, 0)
        actors = [actor for floor in world.tower for actor in floor.actors]
        self.assertEqual({a.next_ready for a in actors}, {0})
        self.assertEqual(len({a.schedule_id for a in actors}), len(actors))
        self.assertTrue(any(a.household_identity for a in actors))
        for level, floor in enumerate(world.tower, 1):
            self.assertIs(floor.base_map, world.base_tower.levels[level - 1])
            doors = {tuple(map(int, p)) for p in np.argwhere(floor.base_map.tiles == Tile.DOOR)}
            self.assertEqual(set(floor.door_at), doors)
            self.assertTrue(all(not door.is_open for door in floor.door_at.values()))
            self.assertTrue(doors.isdisjoint(floor.furniture_at))
            self.assertTrue(all(floor.get_actor_at_location(*p) is None for p in doors))
            for actor in floor.actors:
                self.assertTrue(occupiable(floor, (actor.x, actor.y)))
                if actor is not engine.player:
                    self.assertNotIn((actor.x, actor.y), (floor.entry_location, floor.exit_location))
                if actor.security:
                    assert actor.household_controller is not None
                    self.assertEqual(actor.household_controller.characteristics, GUARD)
                    self.assertTrue(actor.can_report and actor.protected)
            if floor.exit_location is not None:
                station, = (item for item in floor.furniture_by_id.values()
                            if item.offering.kind is Kind.GUARD_STATION)
                self.assertTrue(floor.walkable[station.site.working_face])
                self.assertTrue(any(op.activity is Activity.WATCH and op.furnishing is station
                                    for op in environment(floor).opportunities))
                self.assertEqual(sum(a.security and not a.hostile_toward(engine.player) for a in floor.actors), 1)

        ground = world.tower[0]
        entrance, = (e for e in ground.entities if e.appearance.sprite is SpriteId.ENTRANCE)
        self.assertEqual((entrance.x, entrance.y), world.base_tower.exterior_door)
        self.assertIs(ground.base_map.tiles[entrance.x, entrance.y], Tile.WALL)
        self.assertNotEqual(ground.entry_location, world.base_tower.exterior_door)
        summit = world.tower[-1]
        analysis = analyze_floor(summit.base_map)
        savings, = (item for item in summit.items if item.appearance.sprite is SpriteId.AMULET)
        self.assertIn((savings.x, savings.y), analysis.rooms[analysis.destination_room].tiles)

    def test_multi_cell_collision_navigation_and_fov(self) -> None:
        engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        base = BaseMap(np.full((8,7), Tile.FLOOR, dtype=object), [], [])
        base.tiles[6,4] = Tile.WALL
        table = Placement(SizedOffering(1,Kind.WORKTABLE,(2,3)),RectSite(1,(3,2),(2,2),Pose(2,3)))
        chair = Placement(SizedOffering(2,Kind.CHAIR),Site(1,(2,2),(2,2)))
        room = FurnishedRoom(1,(0.,)*8,.5,42,(table,chair),(),None)
        game_map = GameMap(engine,base,furnished_rooms={1:room})
        engine.game_map = game_map
        engine.player.place(2,3,game_map)
        for cell in occupied_tiles(table.site):
            self.assertIs(game_map.furniture_at[cell],table)
        self.assertFalse(game_map.walkable[2,2])
        with self.assertRaises(Impossible):
            MovementAction(engine.player,1,0).perform()
        with self.assertRaises(Impossible):
            BumpAction(engine.player,0,-1).perform()
        self.assertEqual((engine.player.x,engine.player.y),(2,3))
        enemy = entity_factories.rat.spawn(game_map,5,2)
        assert enemy.ai is not None
        path = enemy.ai.get_path_to(2,3)
        self.assertTrue(path)
        self.assertFalse(set(path)&game_map.furniture_at.keys())
        with self.assertRaises(Impossible):
            MovementAction(enemy,-1,0).perform()
        # Furniture and architectural wall both on the lower edge of the raw FOV.
        raw = np.zeros(base.shape,dtype=np.bool_)
        raw[3,4] = raw[6,4] = True
        with patch("engine.compute_fov",return_value=raw):
            engine.update_fov()
        self.assertTrue(game_map.visible[3,4])
        self.assertFalse(game_map.visible[6,4])
        self.assertEqual(game_map.get_names_at_location(3,4),"Worktable")
        self.assertEqual(game_map.get_names_at_location(3,3),"")
        game_map.visible[2,2] = True
        self.assertEqual(game_map.get_names_at_location(2,2),"Chair")

    def test_walk_steal_save_resume_and_escape(self) -> None:
        engine = new_game(seed=6)
        # Suppress combat in this test only. Real movement, FOV, stair and pickup
        # actions are exercised, including both directions through every floor.
        for game_map in engine.game_world.tower:
            game_map.entities.difference_update(
                entity for entity in tuple(game_map.entities) if isinstance(entity,Actor) and entity is not engine.player
            )

        def walk(goal: Position) -> None:
            for x,y in cardinal_path(engine.game_map,(engine.player.x,engine.player.y),goal):
                door = engine.game_map.door_at.get((x, y))
                if door is not None and not door.is_open:
                    origin = engine.player.x, engine.player.y
                    self.assertTrue(engine.perform_player_action(BumpAction(engine.player, x-origin[0], y-origin[1])))
                    self.assertEqual((engine.player.x, engine.player.y), origin)
                self.assertTrue(engine.perform_player_action(BumpAction(engine.player,x-engine.player.x,y-engine.player.y)))

        for level in range(1,10):
            assert engine.game_map.exit_location is not None
            walk(engine.game_map.exit_location)
            self.assertEqual(engine.game_world.current_floor,level+1)
        savings = next(item for item in engine.game_map.items if item.appearance.sprite is SpriteId.AMULET)
        walk((savings.x,savings.y))
        self.assertTrue(engine.perform_player_action(PickupAction(engine.player)))
        self.assertIn(savings,engine.player.inventory.items)
        door = next(iter(engine.game_world.tower[0].door_at.values()))
        door.set_open(True)
        explored = engine.game_map.explored.copy()
        prestige = {r: room.prestige for r, room in engine.game_world.tower[0].furnished_rooms.items()}
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"roundtrip.sav"
            write_save(engine,path)
            engine = load_game(path)
        self.assertTrue(engine.game_world.tower[0].door_at[door.position].is_open)
        self.assertEqual(prestige, {r: room.prestige for r, room in engine.game_world.tower[0].furnished_rooms.items()})
        np.testing.assert_array_equal(engine.game_map.explored, explored)
        self.assertTrue(engine.game_map.furniture_at)
        self.assertTrue(all(not engine.game_map.walkable[p] for p in engine.game_map.furniture_at))
        for level in range(10,1,-1):
            assert engine.game_map.entry_location is not None
            walk(engine.game_map.entry_location)
            self.assertEqual(engine.game_world.current_floor,level-1)
        assert engine.game_map.entry_location is not None
        walk(engine.game_map.entry_location)
        x,y = engine.game_world.base_tower.exterior_door
        self.assertTrue(engine.perform_player_action(BumpAction(engine.player,x-engine.player.x,y-engine.player.y)))
        self.assertIs(engine.outcome,RunOutcome.VICTORY)
