"""Production generation, collision, visibility and an actual furnished round trip."""
from collections import deque
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from dataclasses import replace
from unittest.mock import patch

import numpy as np

from actions import BumpAction, MovementAction, PickupAction
from art_ids import SpriteId
from engine import Engine, RunOutcome
from entity import Actor
import entity_factories
from exceptions import Impossible
from floor_analysis import analyze_floor, SIDES
from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, Site, SizedOffering, furnish_floor, occupied_tiles
from game_map import GameMap
from generation_seeds import GenerationSeeds
from maze.basemap import BaseMap, Position, Tile
from savegame import load_game, write_save
from setup_game import new_game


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
    def test_default_world_matches_direct_furnishing_and_population(self) -> None:
        engine = new_game(seed=42)
        world = engine.game_world
        self.assertEqual(world.generator_revision, 7)
        self.assertEqual(len(world.tower), 10)
        populated_furnished_rooms = 0
        for level, game_map in enumerate(world.tower, 1):
            analysis = analyze_floor(game_map.base_map,
                                     exterior_door=world.base_tower.exterior_door if level == 1 else None)
            expected = furnish_floor(analysis, GenerationSeeds(42), level)
            ordinary = {room_id: replace(room, placements=tuple(p for p in room.placements
                                                                 if p.offering.kind is not Kind.GUARD_STATION))
                        for room_id, room in game_map.furnished_rooms.items()}
            self.assertEqual(ordinary, expected.rooms)
            self.assertFalse(game_map.room_plans)
            self.assertIsNone(game_map.floor_plan)
            stations = [p for p in game_map.furniture_by_id.values() if p.offering.kind is Kind.GUARD_STATION]
            placements = (*expected.placements, *stations)
            self.assertEqual(set(game_map.furniture_at), {point for p in placements for point in occupied_tiles(p.site)})
            self.assertEqual(len(game_map.furniture_by_id), len(placements))
            for point, item in game_map.furniture_at.items():
                self.assertIs(item, game_map.furniture_by_id[(item.site.room_id, item.offering.id)])
                self.assertFalse(game_map.walkable[point])
                self.assertTrue(game_map.terrain_walkable[point])
                self.assertTrue(game_map.transparent[point])
            for actor in game_map.actors:
                if actor.household_controller is not None:
                    from furniture_movement import occupiable
                    self.assertTrue(occupiable(game_map, (actor.x, actor.y)))
                    self.assertNotIn((actor.x, actor.y), (game_map.entry_location, game_map.exit_location))
                    continue
                self.assertTrue(game_map.walkable[actor.x, actor.y])
                if actor is not engine.player:
                    rid = next(rid for rid, r in analysis.rooms.items() if (actor.x,actor.y) in r.tiles)
                    populated_furnished_rooms += bool(game_map.furnished_rooms[rid].placements)
                    if level == 1:
                        self.assertNotEqual(rid, analysis.arrival_room)
            if level == 10:
                amulets = [item for item in game_map.items if item.appearance.sprite is SpriteId.AMULET]
                self.assertEqual(len(amulets), 1)
                self.assertIn((amulets[0].x,amulets[0].y), analysis.rooms[analysis.destination_room].tiles)
        self.assertGreater(populated_furnished_rooms, 0)

    def test_multi_cell_collision_navigation_and_fov(self) -> None:
        engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        base = BaseMap(np.full((8,7), Tile.FLOOR, dtype=object), [], [])
        base.tiles[6,4] = Tile.WALL
        table = Placement(SizedOffering(1,Kind.WORKTABLE,(2,3)),RectSite(1,(3,2),(2,2),Pose(2,3)))
        chair = Placement(SizedOffering(2,Kind.CHAIR),Site(1,(2,2),(2,2)))
        room = FurnishedRoom(1,(0.,)*8,42,(table,chair),(),None)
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
        previous = [f.furnished_rooms for f in engine.game_world.tower]
        explored = [f.explored.copy() for f in engine.game_world.tower]
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"roundtrip.sav"
            write_save(engine,path)
            engine = load_game(path)
        self.assertEqual(previous,[f.furnished_rooms for f in engine.game_world.tower])
        for game_map,seen in zip(engine.game_world.tower,explored):
            np.testing.assert_array_equal(game_map.explored,seen)
            self.assertTrue(all(not game_map.walkable[p] for p in game_map.furniture_at))
        for level in range(10,1,-1):
            assert engine.game_map.entry_location is not None
            walk(engine.game_map.entry_location)
            self.assertEqual(engine.game_world.current_floor,level-1)
        assert engine.game_map.entry_location is not None
        walk(engine.game_map.entry_location)
        x,y = engine.game_world.base_tower.exterior_door
        self.assertTrue(engine.perform_player_action(BumpAction(engine.player,x-engine.player.x,y-engine.player.y)))
        self.assertIs(engine.outcome,RunOutcome.VICTORY)
