from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import tcod
from tcod.event import KeyDown, KeySym, Modifier, Scancode

from actions import BumpAction, ItemAction, MovementAction, WaitAction
from components.ai import ConfusedEnemy, Epic_friend, Passive
from components.combat import ArcheryCombat, MeleeCombat
from engine import Engine, RunOutcome
import entity_factories
from exceptions import Impossible
from furnishing import FurnishedRoom, Kind, Placement, Pose, RectSite, Site, SizedOffering
from furnishing.geometry import BedPose
from furniture_movement import MAX_REST_TICKS, TRAVERSAL, occupiable
from game_map import GameMap
from game_world import GameWorld
from input_handlers import (
    GameOverEventHandler, LookHandler, MainGameEventHandler, MOVE_KEYS, RestingEventHandler,
)
from maze.basemap import BaseMap, Position, Tile
from procgen import eligible_cells
from savegame import load_game
from test_game_clock import RecordingAI, TimedWait, trace


def key(sym: KeySym, mod: Modifier = Modifier.NONE, *, repeat: bool = False) -> KeyDown:
    return KeyDown(sym=sym, mod=mod, scancode=Scancode.UNKNOWN, repeat=repeat)


def piece(kind: Kind, position: Position, pose: Pose | None = None,
          size: Position = (1, 1), *, face: Position | None = None, identity: int = 1) -> Placement:
    working_face = face or position
    site = Site(1, position, working_face) if pose is None else RectSite(1, position, working_face, pose)
    return Placement(SizedOffering(identity, kind, size), site)


class FurnitureMovementTests(TestCase):
    def scene(self, *pieces: Placement, start: Position = (2, 3),
              walls: tuple[Position, ...] = ()) -> Engine:
        engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(3))
        tiles = np.full((12, 12), Tile.FLOOR, dtype=object)
        for wall in walls:
            tiles[wall] = Tile.WALL
        room = FurnishedRoom(1, (0.,) * 8, 3, pieces, (), None)
        engine.game_map = GameMap(engine, BaseMap(tiles, [], []), furnished_rooms={1: room})
        engine.player.place(*start, engine.game_map)
        engine.update_fov()
        return engine

    def bump(self, engine: Engine, dx: int, dy: int, *, careful: bool = False) -> bool:
        return engine.perform_player_action(BumpAction(engine.player, dx, dy, careful=careful))

    def start_rest(self, engine: Engine) -> RestingEventHandler:
        handler = MainGameEventHandler(engine).handle_events(key(KeySym.PERIOD, Modifier.SHIFT))
        assert isinstance(handler, RestingEventHandler)
        return handler

    def test_shift_bindings_from_sdl_key_translation(self) -> None:
        for sym, (dx, dy) in MOVE_KEYS.items():
            for mod in (Modifier.SHIFT, Modifier.SHIFT | Modifier.NUM):
                with self.subTest(key=sym, mod=mod):
                    scancode = Scancode[sym.name]
                    translated = KeySym(tcod.lib.SDL_GetKeyFromScancode(scancode, mod, True))
                    engine = self.scene(start=(5, 5))
                    handler = MainGameEventHandler(engine)
                    handler.handle_events(KeyDown(sym=translated, mod=mod, scancode=scancode))
                    self.assertEqual((engine.player.x, engine.player.y), (5 + dx, 5 + dy))
                    self.assertEqual(engine.time, 150)
        engine = self.scene()
        for scancode in (Scancode.PERIOD, Scancode.KP_5):
            translated = KeySym(tcod.lib.SDL_GetKeyFromScancode(scancode, Modifier.SHIFT, True))
            rest_handler = MainGameEventHandler(engine).handle_events(
                KeyDown(sym=translated, mod=Modifier.SHIFT, scancode=scancode))
            self.assertIsInstance(rest_handler, RestingEventHandler)
        self.assertEqual(engine.time, 0)
        look = LookHandler(engine)
        look.handle_events(key(KeySym.RIGHT, Modifier.SHIFT))
        self.assertEqual(engine.mouse_location, (7, 3))
        self.assertEqual(engine.time, 0)

    def test_ordinary_and_careful_movement_leave_masks_intact(self) -> None:
        chair = piece(Kind.CHAIR, (3, 3))
        engine = self.scene(chair, walls=((2, 2),))
        observer = entity_factories.rat.spawn(engine.game_map, 9, 9)
        observer.ai = RecordingAI(observer)
        observer.combat = None
        observer.clear_hostility_toward(engine.player)
        self.assertFalse(self.bump(engine, 1, 0))
        self.assertFalse(self.bump(engine, 0, -1, careful=True))
        self.assertEqual(engine.time, 0)
        self.assertTrue(self.bump(engine, 0, 1))
        self.assertEqual(engine.time, 100)
        self.assertFalse(self.bump(engine, 1, -1, careful=True))
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        self.assertEqual(engine.time, 250)
        self.assertTrue(self.bump(engine, 0, -1, careful=True))
        self.assertEqual(engine.time, 425)
        self.assertEqual(len(trace(engine)), 5)
        self.assertFalse(engine.game_map.walkable[3, 3])
        self.assertTrue(occupiable(engine.game_map, (3, 3)))
        self.assertNotIn((3, 3), eligible_cells(engine.game_map, frozenset({(3, 3)})))
        self.assertTrue(self.bump(engine, 0, 1))
        self.assertEqual(engine.time, 575)

    def test_category_costs_and_orientation(self) -> None:
        cases = (
            (piece(Kind.CHAIR, (3, 3)), (2, 3), (1, 0), 175),
            (piece(Kind.ARMCHAIR, (3, 3), face=(2, 3)), (2, 3), (1, 0), 200),
            (piece(Kind.SETTEE, (3, 3), Pose(1, 3, "east"), (1, 3)), (2, 3), (1, 0), 200),
            (piece(Kind.BED, (3, 3), BedPose(2, 1, "west"), (1, 2)), (3, 2), (0, 1), 200),
            (piece(Kind.BED, (3, 3), BedPose(2, 3, "north"), (2, 3)), (3, 6), (0, -1), 200),
            (piece(Kind.WORKTABLE, (3, 3), Pose(2, 3), (2, 3)), (2, 3), (1, 0), 250),
            (piece(Kind.DESK, (3, 3), face=(3, 4)), (2, 3), (1, 0), 250),
        )
        self.assertEqual({item.offering.kind for item, *_ in cases}, set(TRAVERSAL))
        for item, start, (dx, dy), ticks in cases:
            with self.subTest(kind=item.offering.kind, site=item.site):
                engine = self.scene(item, start=start)
                self.assertFalse(self.bump(engine, dx, dy))
                self.assertTrue(self.bump(engine, dx, dy, careful=True))
                self.assertEqual(engine.time, ticks)
                self.assertIs(engine.game_map.furniture_at[engine.player.x, engine.player.y], item)
                self.assertTrue(self.bump(engine, -dx, -dy))
                self.assertEqual(engine.time, ticks + 150)
                self.assertEqual((engine.player.x, engine.player.y), start)

        couch = piece(Kind.SETTEE, (3, 3), Pose(1, 3, "east"), (1, 3))
        engine = self.scene(couch, start=(4, 4))
        self.assertFalse(self.bump(engine, -1, 0, careful=True))
        engine.player.place(2, 3)
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        self.assertFalse(self.bump(engine, 0, 1))
        self.assertTrue(self.bump(engine, 0, 1, careful=True))
        self.assertFalse(self.bump(engine, 1, 0))
        self.assertFalse(self.bump(engine, -1, -1, careful=True))
        self.assertTrue(self.bump(engine, -1, 0))
        self.assertEqual(engine.time, 550)

    def test_collisions_and_delegation(self) -> None:
        chair = piece(Kind.CHAIR, (3, 3))
        table = piece(Kind.WORKTABLE, (4, 3), Pose(), identity=2)
        shelf = piece(Kind.BOOKCASE, (5, 3), Pose(1, 1, "north"), identity=3)
        engine = self.scene(chair, table, shelf)
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        self.assertFalse(self.bump(engine, 1, 0, careful=True))
        self.assertEqual(engine.time, 425)
        rat = entity_factories.rat.spawn(engine.game_map, 3, 3)
        rat.ai = Passive(rat)
        rat.combat = None
        with self.assertRaises(Impossible):
            MovementAction(engine.player, -1, 0, careful=True).execute()
        self.assertTrue(self.bump(engine, -1, 0, careful=True))
        self.assertLess(rat.fighter.hp, rat.fighter.max_hp)
        self.assertEqual(engine.time, 525)
        self.assertEqual((engine.player.x, engine.player.y), (4, 3))
        engine.player.place(2, 5)
        cupboard = entity_factories.pantry_cupboard.spawn(engine.game_map, 3, 5)
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        self.assertEqual(engine.time, 625)
        self.assertEqual((engine.player.x, engine.player.y), (2, 5))
        self.assertIsNotNone(cupboard.mechanism)

    def test_pursuit_approaches_bed_from_floor(self) -> None:
        bed = piece(Kind.BED, (4, 4), BedPose(2, 3, "north"), (2, 3))
        engine = self.scene(bed, start=(4, 5))
        enemy = entity_factories.orc.spawn(engine.game_map, 7, 3)
        for _ in range(8):
            engine.perform_player_action(WaitAction(engine.player))
        self.assertLess(engine.player.fighter.hp, engine.player.fighter.max_hp)
        self.assertTrue(engine.game_map.walkable[enemy.x, enemy.y])

    def test_pursuit_clambers_when_target_has_no_floor_attack_position(self) -> None:
        table = piece(Kind.WORKTABLE, (3, 3), Pose(2, 3), (2, 3))
        engine = self.scene(table, start=(3, 4), walls=((2, 4),))
        enemy = entity_factories.orc.spawn(engine.game_map, 6, 4)
        for _ in range(12):
            engine.perform_player_action(WaitAction(engine.player))
            if engine.player.fighter.hp < engine.player.fighter.max_hp:
                break
        self.assertLess(engine.player.fighter.hp, engine.player.fighter.max_hp)
        self.assertIn((enemy.x, enemy.y), engine.game_map.furniture_at)
        self.assertTrue(engine.game_map.get_names_at_location(3, 4).endswith("worktable"))

    def test_ranged_and_confusion_against_occupied_furniture(self) -> None:
        engine = self.scene(piece(Kind.CHAIR, (3, 3)), start=(3, 3))
        archer = entity_factories.archer.spawn(engine.game_map, 7, 3)
        assert isinstance(archer.combat, ArcheryCombat)
        archer.combat.readybow = 0
        engine.perform_player_action(WaitAction(engine.player))
        self.assertEqual(engine.player.fighter.hp, engine.player.fighter.max_hp - 4)
        self.assertIn((3, 3), {position[:2] for position in engine.game_map.combat_effects})
        archer.place(4, 3)
        archer.ai = ConfusedEnemy(archer, archer.ai, 1)
        # Seed 1 selects west for its first confusion step.
        engine.rng = np.random.default_rng(1)
        before = engine.player.fighter.hp
        engine.perform_player_action(WaitAction(engine.player))
        self.assertLess(engine.player.fighter.hp, before)
        self.assertEqual((engine.player.x, engine.player.y), (3, 3))

    def test_friendly_following_and_automatic_targeting(self) -> None:
        engine = self.scene(piece(Kind.CHAIR, (3, 3)), start=(3, 3))
        friend = entity_factories.rat.spawn(engine.game_map, 8, 3)
        friend.ai = Epic_friend(friend)
        friend.clear_hostility_toward(engine.player)
        for _ in range(5):
            engine.perform_player_action(WaitAction(engine.player))
        self.assertLess(friend.distance(3, 3), 5)
        self.assertTrue(engine.game_map.walkable[friend.x, friend.y])
        self.assertEqual(engine.player.fighter.hp, engine.player.fighter.max_hp)
        engine.player.place(2, 3)
        friend.place(3, 3)
        scroll = deepcopy(entity_factories.Death_Scroll)
        self.assertTrue(engine.player.inventory.add(scroll))
        engine.update_fov()
        self.assertFalse(engine.perform_player_action(ItemAction(engine.player, scroll)))
        self.assertTrue(friend.is_alive)
        friend.become_hostile_toward(engine.player)
        self.assertTrue(engine.perform_player_action(ItemAction(engine.player, scroll)))
        self.assertFalse(friend.is_alive)

    def test_stairs_after_occupancy_and_recovery_suspend_the_old_floor(self) -> None:
        engine = self.scene(piece(Kind.CHAIR, (3, 3)))
        origin = engine.game_map
        origin.base_map.exit = (2, 4)
        entity_factories.upward_stairs.spawn(origin, 2, 4)
        observer = entity_factories.rat.spawn(origin, 9, 9)
        observer.ai = RecordingAI(observer)
        observer.combat = None
        observer.clear_hostility_toward(engine.player)
        destination = GameMap(engine, BaseMap(np.full((12, 12), Tile.FLOOR, dtype=object), [], []))
        destination.base_map.entry = (2, 2)
        entity_factories.downward_stairs.spawn(destination, 2, 2)
        world = GameWorld.__new__(GameWorld)
        world.engine = engine
        world.tower = [origin, destination]
        world.current_floor = 1
        engine.game_world = world

        engine.player.fighter.hp -= 1
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        engine.perform_player_action(WaitAction(engine.player))
        self.assertGreater(engine.player.rest_ticks, 0)
        self.assertTrue(self.bump(engine, -1, 0))
        self.assertEqual(engine.player.rest_ticks, 0)
        departure = engine.time
        readiness = observer.next_ready
        self.assertTrue(self.bump(engine, 0, 1, careful=True))
        self.assertIs(engine.game_map, destination)
        self.assertEqual(engine.time, departure + 100)
        self.assertEqual(origin.suspended_at, departure)
        self.assertEqual(observer.next_ready, readiness)
        self.assertTrue(self.bump(engine, 1, 0))
        self.assertTrue(self.bump(engine, -1, 0, careful=True))
        self.assertIs(engine.game_map, origin)
        self.assertEqual(engine.time, departure + 300)
        self.assertEqual(observer.next_ready, readiness + 300)
        self.assertEqual(engine.player.rest_ticks, 0)

    def test_ordinary_wait_bindings_keep_one_turn_cost(self) -> None:
        engine = self.scene()
        handler = MainGameEventHandler(engine)
        for sym in (KeySym.PERIOD, KeySym.KP_5, KeySym.CLEAR):
            result = handler.handle_events(key(sym))
            assert isinstance(result, MainGameEventHandler)
            handler = result
        self.assertEqual(engine.time, 300)

    def test_wait_recovery_rates_and_fractional_progress(self) -> None:
        cases = ((None, 4000), (piece(Kind.CHAIR, (3, 3)), 2500),
                 (piece(Kind.ARMCHAIR, (3, 3), face=(2, 3)), 1500),
                 (piece(Kind.SETTEE, (3, 3), Pose(1, 2, "east"), (1, 2)), 1500),
                 (piece(Kind.BED, (3, 3), BedPose(1, 2, "north"), (1, 2)), 1000),
                 (piece(Kind.WORKTABLE, (3, 3), Pose()), 4000))
        for item, rate in cases:
            with self.subTest(item=item):
                engine = self.scene(*(item,) if item else (), start=(3, 3))
                player = engine.player
                player.fighter.hp -= 2
                engine.perform_player_action(TimedWait(player, rate + 299))
                self.assertEqual(player.fighter.hp, player.fighter.max_hp - 2)
                engine.perform_player_action(TimedWait(player, 1))
                self.assertEqual(player.fighter.hp, player.fighter.max_hp - 1)
                self.assertEqual(player.rest_ticks, 300)
                engine.perform_player_action(TimedWait(player, rate * 3))
                self.assertEqual(player.fighter.hp, player.fighter.max_hp)
                self.assertEqual(player.rest_ticks, 0)

    def test_ordinary_waits_rest_and_moving_resets_partial_progress(self) -> None:
        engine = self.scene(piece(Kind.CHAIR, (3, 3)))
        player = engine.player
        player.fighter.hp -= 3
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        for _ in range(27):
            engine.perform_player_action(WaitAction(player))
        self.assertEqual(engine.time, 2875)
        self.assertEqual(player.fighter.hp, player.fighter.max_hp - 3)
        self.assertTrue(self.bump(engine, -1, 0))
        self.assertEqual(player.rest_ticks, 0)
        player.fighter.take_damage(1)
        self.assertEqual(player.rest_ticks, 0)

    def test_rest_cancel_and_resume_preserves_only_earned_time(self) -> None:
        engine = self.scene(piece(Kind.CHAIR, (3, 3)), start=(3, 3))
        player = engine.player
        player.fighter.hp -= 1
        for _ in range(5):
            rest = self.start_rest(engine)
            stopped = rest.handle_events(key(KeySym.RIGHT))
            self.assertIsInstance(stopped, MainGameEventHandler)
            stopped.handle_events(key(KeySym.RIGHT, repeat=True))
        self.assertEqual(engine.time, 0)
        self.assertEqual(player.rest_ticks, 0)
        rest = self.start_rest(engine)
        for _ in range(27):
            self.assertIs(rest.advance(), rest)
        self.assertEqual(player.fighter.hp, player.fighter.max_hp - 1)
        self.assertIsInstance(rest.advance(), MainGameEventHandler)
        self.assertEqual(player.fighter.hp, player.fighter.max_hp)
        self.assertEqual(engine.time, 2800)

    def test_rest_visible_enemy_and_newly_visible_enemy(self) -> None:
        engine = self.scene(start=(5, 3), walls=tuple((4, y) for y in range(5)))
        enemy = entity_factories.orc.spawn(engine.game_map, 3, 4)
        assert isinstance(enemy.combat, MeleeCombat)
        enemy.combat.set_target(engine.player)
        enemy.combat.path = [(3, 5), (4, 5), (5, 5)]
        engine.update_fov()
        self.assertFalse(engine.visible_threat())
        rest = self.start_rest(engine)
        for _ in range(3):
            result = rest.advance()
            if result is not rest:
                break
        self.assertIsInstance(result, MainGameEventHandler)
        self.assertTrue(engine.visible_threat())
        time = engine.time
        self.assertIs(result.handle_events(key(KeySym.PERIOD, Modifier.SHIFT)), result)
        self.assertEqual(engine.time, time)
        self.assertEqual(engine.player.rest_ticks, 0)

    def test_damage_even_from_unexpected_source_stops_rest_and_death_is_terminal(self) -> None:
        for damage in (1, 30):
            engine = self.scene()
            player = engine.player
            attacker = entity_factories.orc.spawn(engine.game_map, 8, 8)
            attacker.ai = Passive(attacker)
            attacker.combat = None
            attacker.clear_hostility_toward(player)
            player.fighter.hp -= 2
            player.rest_ticks = 3000
            rest = self.start_rest(engine)

            def hurt() -> int:
                player.fighter.take_damage(damage)
                return 100

            with patch.object(attacker.ai, "perform", side_effect=hurt):
                stopped = rest.advance()
            self.assertEqual(player.rest_ticks, 0)
            if damage == 30:
                self.assertIsInstance(stopped, GameOverEventHandler)
                self.assertIs(engine.outcome, RunOutcome.DEFEAT)
                self.assertEqual(player.fighter.hp, 0)
                self.assertEqual(engine.time, 0)
            else:
                self.assertIsInstance(stopped, MainGameEventHandler)
                self.assertEqual(engine.time, 100)
                self.assertEqual(player.fighter.hp, player.fighter.max_hp - 3)

    def test_healthy_extended_wait_is_bounded(self) -> None:
        engine = self.scene()
        rest = self.start_rest(engine)
        for _ in range(MAX_REST_TICKS // 100 - 1):
            self.assertIs(rest.advance(), rest)
        self.assertIsInstance(rest.advance(), MainGameEventHandler)
        self.assertEqual(engine.time, MAX_REST_TICKS)
        self.assertEqual(engine.player.rest_ticks, 0)

    def test_occupied_save_round_trip_and_partial_recovery(self) -> None:
        engine = self.scene(piece(Kind.BED, (3, 3), BedPose(1, 2, "north"), (1, 2)), start=(2, 3))
        engine.player.fighter.hp -= 1
        self.assertTrue(self.bump(engine, 1, 0, careful=True))
        rest = self.start_rest(engine)
        for _ in range(12):
            self.assertIs(rest.advance(), rest)
        with TemporaryDirectory() as directory:
            path = Path(directory) / "rest.sav"
            engine.save_as(path)
            resumed = load_game(path)
        self.assertEqual(resumed.time, engine.time)
        self.assertEqual(resumed.player.rest_ticks, 1200)
        self.assertFalse(resumed.game_map.walkable[3, 3])
        self.assertEqual((resumed.player.x, resumed.player.y), (3, 3))
        self.assertTrue(resumed.perform_player_action(WaitAction(resumed.player)))
        self.assertEqual(resumed.player.fighter.hp, resumed.player.fighter.max_hp)
        self.assertTrue(self.bump(resumed, -1, 0))
