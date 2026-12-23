"""Production residents, physical affordances, readiness and warm-up."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from actions import BumpAction, WaitAction
from art_ids import SpriteId
from art_pack import BUNDLED, load_atlas
from components.ai import HostileEnemy, Passive
from engine import Engine
import entity_factories
from furnishing import FurnishedRoom, Kind, Placement, Site, SizedOffering
from game_map import GameMap
from household.ai import HouseholdAI
from household.environment import Environment, Opportunity, Routes, environment, legal_approaches
from household.motivation import Activity, Capability, CAT, CAT_PERSONALITY, HUMANOID, Need, PROFILES, NEED_SCALE
from household.population import CAST, HOUSE_CAT, WARMUP_TICKS, create_resident
from maze.basemap import BaseMap, Tile
from savegame import load_game
from setup_game import new_game


def controller(actor: object) -> HouseholdAI:
    ai = getattr(actor, 'ai', None)
    assert isinstance(ai, HouseholdAI)
    return ai


def resident_state(floor: GameMap) -> list[object]:
    return [(a.schedule_id, a.name, (a.x, a.y), a.next_ready - floor.clock_time,
             a.appearance.sprite, a.appearance.facing, a.appearance.tint,
             deepcopy({key: value for key, value in vars(ai).items() if key != 'entity'}))
            for a in floor.actors if isinstance((ai := a.ai), HouseholdAI)]


class HouseholdTests(TestCase):
    def setUp(self) -> None:
        self.rng = np.random.default_rng(42)
        self.engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        self.chair = Placement(SizedOffering(1, Kind.CHAIR), Site(1, (3, 3), (3, 3)))
        self.room = FurnishedRoom(1, (0.,)*8, 42, (self.chair,), (), None)
        self.floor = self.make_floor()
        self.engine.game_map = self.floor
        self.engine.player.place(1, 1, self.floor)
        self.floor.visible[:] = True

    def make_floor(self) -> GameMap:
        floor = GameMap(self.engine, BaseMap(np.full((8, 8), Tile.FLOOR, dtype=object), [], []),
                        furnished_rooms={1: self.room})
        self.opportunities = (
            Opportunity(Activity.REST, Capability.REST, (3, 3), .7, self.chair, self.chair),
            Opportunity(Activity.EAT, Capability.DINE, (6, 5)),
            Opportunity(Activity.EAT, Capability.FEED, (6, 6)),
            Opportunity(Activity.READ, Capability.READ, (5, 5)),
        )
        floor.household_environment = Environment(self.opportunities, {(x, y): 1 if x < 4 else 2 for x in range(8) for y in range(8)},
                                                   {1: ((2, 2),), 2: ((5, 4),)})
        return floor

    def resident(self, *, cat: bool = False, position: tuple[int, int] = (2, 3)) -> HouseholdAI:
        return controller(create_resident(self.floor, position, HOUSE_CAT if cat else CAST[0],
                                          CAT if cat else HUMANOID, CAT_PERSONALITY if cat else PROFILES[0], self.rng))

    def wait(self, count: int) -> None:
        for _ in range(count):
            self.assertTrue(self.engine.perform_player_action(WaitAction(self.engine.player)))

    def test_absent_motivations_and_cat_capabilities(self) -> None:
        cat = self.resident(cat=True)
        self.assertNotIn(Need.READING, cat.levels)
        self.assertNotIn(Capability.READ, cat.characteristics.capabilities)
        self.assertNotIn(Capability.DINE, cat.characteristics.capabilities)
        cat.levels.update({need: 0 for need in cat.levels})
        cat.levels[Need.HUNGER] = NEED_SCALE
        cat.choose()
        assert cat.goal is not None
        self.assertEqual(cat.goal.capability, Capability.FEED)
        self.wait(40)
        self.assertNotIn(Need.READING, cat.levels)
        self.assertTrue(all(d.opportunity.activity is not Activity.READ for d in cat.decisions))

    def test_essential_urgency_and_diminishing_relief(self) -> None:
        resident = self.resident()
        resident.levels.update({need: 0 for need in resident.levels})
        resident.levels[Need.READING] = NEED_SCALE
        resident.choose()
        assert resident.goal is not None
        self.assertIs(resident.goal.activity, Activity.READ)
        resident.levels[Need.HUNGER] = NEED_SCALE
        resident.choose()
        assert resident.goal is not None
        self.assertIs(resident.goal.activity, Activity.EAT)
        self.assertGreater(resident._benefit(Need.HUNGER, .2), .5)
        resident.levels[Need.HUNGER] = 100_000
        self.assertLess(resident._benefit(Need.HUNGER, .2), .02)

    def test_essential_need_interrupts_a_reader(self) -> None:
        resident = self.resident(position=(5, 5))
        resident.levels.update({need: 0 for need in resident.levels})
        resident.levels[Need.READING] = NEED_SCALE
        self.wait(1)
        self.assertEqual(resident.mode, Activity.READ.value)
        resident.sync()
        resident.levels[Need.HUNGER] = 950_000
        self.wait(7)
        assert resident.goal is not None
        self.assertIs(resident.goal.activity, Activity.EAT)

    def test_furniture_occupancy_release_and_unavailable_route(self) -> None:
        ai = self.resident()
        ai.levels.update({need: 0 for need in ai.levels})
        ai.levels[Need.COMFORT] = 800_000
        self.wait(1)
        self.assertEqual(ai.position, (3, 3))
        self.assertEqual(ai.entity.next_ready, 175)
        self.wait(2)
        self.assertEqual(ai.mode, Activity.REST.value)
        self.assertIn('resting', self.floor.get_names_at_location(3, 3))
        ai.levels[Need.HUNGER] = NEED_SCALE
        self.wait(23)
        self.assertNotEqual(ai.position, (3, 3))
        self.assertIsNone(self.floor.get_blocking_entity_at_location(3, 3))
        ai.abandon('test obstruction')
        ai.levels[Need.COMFORT] = NEED_SCALE
        ai.levels[Need.HUNGER] = 0
        ai.choose()
        assert ai.goal is not None
        self.assertIs(ai.goal.activity, Activity.REST)
        blocker = entity_factories.rat.spawn(self.floor, 3, 3)
        blocker.ai = Passive(blocker)
        self.wait(5)
        self.assertNotEqual(ai.position, (3, 3))
        self.assertTrue(ai.goal is None or ai.goal.position != (3, 3))
        self.floor.entities.remove(blocker)
        self.wait(25)
        self.assertEqual(ai.position, (3, 3))

    def test_removed_furnishing_invalidates_a_reserved_destination(self) -> None:
        ai = self.resident(position=(1, 3))
        ai.levels.update({need: 0 for need in ai.levels})
        ai.levels[Need.COMFORT] = NEED_SCALE
        ai.choose()
        assert ai.goal is not None
        self.assertEqual(ai.goal.position, (3, 3))
        self.floor.furnished_rooms.clear()
        self.floor._derive_terrain_masks()
        self.wait(1)
        self.assertIsNone(ai.goal)
        self.assertEqual(ai.position, (1, 3))
        self.assertTrue(self.floor.walkable[3, 3])

    def test_cached_approaches_respect_occupancy_speed_and_furniture_origin(self) -> None:
        second = Placement(SizedOffering(2, Kind.CHAIR), Site(1, (3, 4), (3, 4)))
        self.floor.furnished_rooms[1] = FurnishedRoom(1, (0.,)*8, 42, (self.chair, second), (), None)
        self.floor._derive_terrain_masks()
        cached = {p: legal_approaches(self.floor, p) for p in self.floor.furniture_at}
        self.floor.household_environment = Environment(self.opportunities, {}, {}, cached)
        resident = self.resident(position=(3, 4))
        target = (3, 3)
        with patch.object(resident.entity, 'action_duration', side_effect=lambda ticks: ticks * 2):
            routes = Routes(resident.entity)
            self.assertEqual(routes.approach(target), (350, (3, 4)))
            self.assertEqual(routes.path(target, (3, 4)), [target])
            self.assertEqual(routes.approach((3, 4)), (0, (3, 4)))
            occupant = entity_factories.orc.spawn(self.floor, *target)
            self.assertIsNone(Routes(resident.entity).approach(target))
            self.floor.entities.remove(occupant)
            resident.entity.place(1, 3)
            blocker = entity_factories.orc.spawn(self.floor, 2, 3)
            cached_route = Routes(resident.entity).approach(target)
            self.assertIsNotNone(cached_route)
            self.floor.household_environment = Environment(self.opportunities, {}, {})
            self.assertEqual(Routes(resident.entity).approach(target), cached_route)
            self.floor.entities.remove(blocker)

    def test_exchange_uses_physical_rules_and_monsters_still_attack_player(self) -> None:
        resident = self.resident(position=(2, 1))
        player = self.engine.player
        hp = resident.entity.fighter.hp
        BumpAction(player, 1, 0).execute()
        self.assertEqual((player.x, player.y), (2, 1))
        self.assertEqual(resident.position, (1, 1))
        self.assertEqual(resident.entity.fighter.hp, hp)
        player.place(2, 3)
        resident.entity.place(3, 3)
        self.assertFalse(self.engine.perform_player_action(BumpAction(player, 1, 0)))
        self.assertEqual(resident.position, (3, 3))
        BumpAction(player, 1, 0, careful=True).execute()
        self.assertEqual((player.x, player.y), (3, 3))
        self.assertEqual(resident.position, (2, 3))
        player.place(5, 5)
        enemy = entity_factories.orc.spawn(self.floor, 5, 4)
        assert isinstance(enemy.ai, HostileEnemy)
        health = player.fighter.hp
        enemy.ai.execute()
        self.assertLess(player.fighter.hp, health)
        self.assertEqual(resident.entity.fighter.hp, hp)

    def test_automatic_targeting_skips_peaceful_residents(self) -> None:
        from actions import ItemAction
        resident = self.resident(position=(2, 1))
        enemy = entity_factories.rat.spawn(self.floor, 4, 1)
        scroll = deepcopy(entity_factories.Death_Scroll)
        self.assertTrue(self.engine.player.inventory.add(scroll))
        hp = resident.entity.fighter.hp
        ItemAction(self.engine.player, scroll).execute()
        self.assertEqual(resident.entity.fighter.hp, hp)
        self.assertLess(enemy.fighter.hp, enemy.fighter.max_hp)

    def test_elapsed_ticks_not_number_of_actions(self) -> None:
        ai = self.resident()
        ai.levels.update({need: 0 for need in ai.levels})
        self.floor.household_environment = Environment((), {}, {})
        growth = ai.appetites[Need.HUNGER].growth
        with patch.object(ai.entity, 'action_duration', side_effect=lambda ticks: ticks // 2):
            self.wait(5)
        ai.sync()
        self.assertEqual(ai.age, 500)
        self.assertEqual(ai.levels[Need.HUNGER], growth * 500)

    def test_warmup_does_not_touch_player_or_monsters_and_runs_once(self) -> None:
        floor = self.make_floor()
        resident = create_resident(floor, (2, 3), CAST[0], HUMANOID, PROFILES[0], self.rng)
        monster = entity_factories.orc.spawn(floor, 6, 2)
        player = self.engine.player
        previous = self.engine.rng.bit_generator.state
        hp = player.fighter.hp
        inventory = list(player.inventory.items)
        messages = list(self.engine.message_log.messages)
        self.engine.warm_household(floor, WARMUP_TICKS)
        ai = controller(resident)
        self.assertEqual(ai.age, WARMUP_TICKS)
        self.assertGreaterEqual(resident.next_ready, 0)
        self.assertEqual((monster.x, monster.y, monster.next_ready), (6, 2, 0))
        self.assertEqual(self.engine.time, 0)
        self.assertEqual((player.x, player.y, player.next_ready), (1, 1, 0))
        self.assertIs(player.gamemap, self.floor)
        self.assertEqual(player.fighter.hp, hp)
        self.assertEqual(player.inventory.items, inventory)
        self.assertEqual(self.engine.message_log.messages, messages)
        self.assertFalse(floor.combat_effects)
        self.assertEqual(self.engine.rng.bit_generator.state, previous)
        result = resident_state(floor)
        self.engine.warm_household(floor, WARMUP_TICKS)
        self.assertEqual(resident_state(floor), result)


class GeneratedHouseholdTests(TestCase):
    def test_first_arrival_matches_eager_warmup_after_save_and_nonzero_clock(self) -> None:
        for seed, demo in ((42, 8), (78, None)):
            with self.subTest(seed=seed, demo=demo):
                deferred = new_game(seed=seed, household_demo=demo)
                eager = deepcopy(deferred)
                eager.update_fov(record_exploration=False)
                for floor in eager.game_world.tower:
                    if floor is not eager.game_map:
                        eager.warm_household(floor, WARMUP_TICKS)
                for engine in (eager, deferred):
                    for _ in range(1 if demo else 3):
                        self.assertTrue(engine.perform_player_action(WaitAction(engine.player)))
                    self.assertGreater(engine.time, 0)
                with TemporaryDirectory() as tmp:
                    path = Path(tmp) / 'visit.sav'
                    deferred.save_as(path)
                    deferred = load_game(path)
                    eager.save_as(path)  # C1-shaped save with all households already warmed.
                    eager = load_game(path)
                self.assertEqual(resident_state(deferred.game_map), resident_state(eager.game_map))
                # The first demo visit is downward, the ordinary one upward.
                directions = (-1, 1, 1, -1) if demo else (1, 1, -1, -1)
                visited = {deferred.game_world.current_floor}
                suspended: dict[int, list[object]] = {}
                for index, direction in enumerate(directions):
                    suspended[deferred.game_world.current_floor] = resident_state(deferred.game_map)
                    destination = deferred.game_world.current_floor + direction
                    visiting = deferred.game_world.tower[destination - 1]
                    self.assertEqual(visiting.household_warmed, destination in visited)
                    for engine in (eager, deferred):
                        before = engine.time, engine.player.next_ready, engine.player.fighter.hp
                        rng = deepcopy(engine.rng.bit_generator.state)
                        if direction == 1:
                            engine.game_world.go_to_next_level()
                        else:
                            engine.game_world.go_to_prev_level()
                        self.assertEqual((engine.time, engine.player.next_ready, engine.player.fighter.hp), before)
                        self.assertEqual(engine.rng.bit_generator.state, rng)
                        self.assertTrue(engine.game_map.household_warmed)
                    self.assertEqual(resident_state(deferred.game_map), resident_state(eager.game_map))
                    if destination in suspended:
                        self.assertEqual(resident_state(deferred.game_map), suspended[destination])
                    visited.add(destination)
                    # Let time pass on a different floor before the return.
                    if index in (0, 1):
                        for engine in (eager, deferred):
                            self.assertTrue(engine.perform_player_action(WaitAction(engine.player)))
                        self.assertEqual(resident_state(deferred.game_map), resident_state(eager.game_map))

    def test_seeded_demo_activities_and_save_resume(self) -> None:
        first = new_game(seed=42, household_demo=8)
        second = new_game(seed=42, household_demo=8)
        self.assertEqual(first.game_world.current_floor, 8)
        self.assertEqual(resident_state(first.game_map), resident_state(second.game_map))
        self.assertEqual(first.time, 0)
        actors = [a for a in first.game_map.actors if isinstance(a.ai, HouseholdAI)]
        self.assertEqual(len(actors), 9)
        self.assertTrue(any(a.appearance.sprite is SpriteId.CAT for a in actors))
        self.assertGreater(len({controller(a).mode for a in actors}), 2)
        self.assertTrue(any(len(controller(a).last_visits) > 1 for a in actors))
        self.assertTrue(any((a.x, a.y) in first.game_map.furniture_at for a in actors))
        self.assertTrue(all(controller(a).age == WARMUP_TICKS for a in actors))
        with patch("procgen.populate_household"), patch("procgen.build_environment", return_value=None):
            baseline = new_game(seed=42)
        def monsters(floor: GameMap) -> list[tuple[str, int, int, int]]:
            return [(a.name, a.x, a.y, a.fighter.hp) for a in floor.actors
                    if a is not floor.engine.player and not a.peaceful]
        for populated, original in zip(first.game_world.tower, baseline.game_world.tower):
            # The active player starts on a different floor in the demo.
            self.assertEqual(monsters(populated), monsters(original))
        self.assertEqual(first.rng.bit_generator.state, baseline.rng.bit_generator.state)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / 'demo.sav'
            first.save_as(path)
            restored = load_game(path)
            self.assertEqual(resident_state(restored.game_map), resident_state(first.game_map))
            self.assertEqual(environment(restored.game_map), environment(first.game_map))
            self.assertEqual(environment(restored.game_world.tower[0]), environment(first.game_world.tower[0]))
            for engine in (first, restored):
                for _ in range(25):
                    if not engine.perform_player_action(WaitAction(engine.player)):
                        break
            self.assertEqual(resident_state(first.game_map), resident_state(restored.game_map))
            self.assertEqual(first.time, restored.time)

    def test_cast_sprites_have_two_visible_frames_and_mirroring(self) -> None:
        for role in (*CAST, HOUSE_CAT):
            sprite = BUNDLED.sprite(role.sprite)
            self.assertTrue(sprite.mirror_right)
            self.assertEqual(len(sprite.frames), 2)
            for frame in sprite.frames:
                row, col = divmod(frame.cell, frame.sheet.columns)
                pixels = load_atlas(frame.sheet)[row*16:(row+1)*16, col*16:(col+1)*16]
                self.assertTrue(np.any(pixels[:, :, 3]))
