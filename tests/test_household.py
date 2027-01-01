"""Production residents, physical affordances, readiness and floor suspension."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from actions import BumpAction, WaitAction
from art_ids import SpriteId
from art_pack import BUNDLED, load_atlas
from components.ai import Passive
from components.combat import MeleeCombat
from engine import Engine
import entity_factories
from furnishing import FurnishedRoom, Kind, Placement, Site, SizedOffering
from game_map import GameMap
from game_world import GameWorld
from household.ai import HouseholdAI
from household.environment import Environment, Opportunity, Routes, legal_approaches
from household.motivation import (Activity, Appetite, Capability, CAT, Characteristics, GUARD, HUMANOID,
                                  Need, Personality, NEED_SCALE)
from household.casting import CAST, HOUSE_CAT, APPEARANCES_BY_ROLE, Category, Role, cast_role
from household.population import (HouseholdProfile, ResidentialSpace, allocate_cats, create_resident,
                                  populate_floor)
from generation_seeds import GenerationSeeds
from maze.basemap import BaseMap, Builder, Tile
from savegame import load_game


def controller(actor: object) -> HouseholdAI:
    ai = getattr(actor, 'ai', None)
    assert isinstance(ai, HouseholdAI)
    return ai


class PersonalityTests(TestCase):
    def test_sampling_is_repeatable_and_bounded(self) -> None:
        for kind in (HUMANOID, GUARD, CAT):
            rng = np.random.default_rng(42)
            samples = [kind.sample(rng) for _ in range(8)]
            self.assertEqual(samples[0], kind.sample(np.random.default_rng(42)))
            self.assertNotEqual(samples[0], kind.sample(np.random.default_rng(78)))
            for p in samples:
                self.assertTrue(kind.curiosity[0] <= p.curiosity <= kind.curiosity[1])
                self.assertTrue({Need.HUNGER, Need.FATIGUE, Need.EXERCISE} <= p.appetites.keys())
                self.assertEqual(Need.DUTY in p.appetites, kind is GUARD)
                for need, appetite in p.appetites.items():
                    distribution = kind.appetites[need]
                    self.assertTrue(distribution.growth[0] <= appetite.growth <= distribution.growth[-1])
                    self.assertTrue(distribution.weight[0] <= appetite.weight <= distribution.weight[-1])
                if kind is CAT:
                    self.assertFalse(p.closes_doors)
                    self.assertNotIn(Need.READING, p.appetites)
                    self.assertIn(Need.COMFORT, p.appetites)

class HouseholdTests(TestCase):
    def setUp(self) -> None:
        self.rng = np.random.default_rng(42)
        self.engine = Engine(deepcopy(entity_factories.player), np.random.default_rng(42))
        self.chair = Placement(SizedOffering(1, Kind.CHAIR), Site(1, (3, 3), (3, 3)))
        self.room = FurnishedRoom(1, (0.,)*8, .5, 42, (self.chair,), (), None)
        self.floor = self.make_floor()
        self.engine.game_map = self.floor
        self.engine.player.place(1, 1, self.floor)
        self.floor.visible[:] = True

    def make_floor(self) -> GameMap:
        builder = Builder((8, 8))
        for x in range(8):
            for y in range(8):
                builder.place_floor(x, y, 1)
        base = builder.build()
        base.entry = (1, 1)
        floor = GameMap(self.engine, base, furnished_rooms={1: self.room})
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
        appearance = HOUSE_CAT if cat else CAST[0]
        kind = CAT if cat else HUMANOID
        # Keep both optional appetites available for controlled activity tests.
        personality = CAT.sample(self.rng) if cat else Personality({
            Need.HUNGER: Appetite(30), Need.FATIGUE: Appetite(20), Need.READING: Appetite(30, 1.3),
            Need.COMFORT: Appetite(14), Need.EXERCISE: Appetite(24),
        }, .09)
        return controller(create_resident(self.floor, position, appearance.roles[0], appearance,
                                          kind, personality, self.rng))

    def wait(self, count: int) -> None:
        for _ in range(count):
            self.assertTrue(self.engine.perform_player_action(WaitAction(self.engine.player)))

    def test_absent_motivations_and_cat_capabilities(self) -> None:
        cat = self.resident(cat=True)
        self.assertFalse(cat.entity.can_operate_doors)
        self.assertFalse(cat.entity.can_report)
        self.assertNotIn(Capability.WATCH, cat.characteristics.capabilities)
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
        blocker.combat = None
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
        self.floor.furnished_rooms[1] = FurnishedRoom(1, (0.,)*8, .5, 42, (self.chair, second), (), None)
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
        assert isinstance(enemy.combat, MeleeCombat)
        health = player.fighter.hp
        enemy.take_turn()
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
        growth = ai.personality.appetites[Need.HUNGER].growth
        with patch.object(ai.entity, 'action_duration', side_effect=lambda ticks: ticks // 2):
            self.wait(5)
        ai.sync()
        self.assertEqual(ai.age, 500)
        self.assertEqual(ai.levels[Need.HUNGER], growth * 500)

    def test_missing_appetites_leave_other_starting_levels_alone(self) -> None:
        ai = self.resident()
        complete = ai.personality
        ai.configure(HUMANOID, complete, np.random.default_rng(42))
        levels = ai.levels.copy()
        reduced = Personality({n: a for n, a in complete.appetites.items()
                               if n not in (Need.READING, Need.COMFORT)}, complete.curiosity)
        ai.configure(HUMANOID, reduced, np.random.default_rng(42))
        self.assertIn(Capability.READ, ai.characteristics.capabilities)
        self.assertEqual(ai.levels, {n: levels[n] for n in reduced.appetites})
        self.assertEqual(ai._benefit(Need.READING, 1.), 0.)
        self.wait(10)
        self.assertEqual(set(ai.levels), set(reduced.appetites))
        self.assertEqual(set(ai.pending_rates), set(reduced.appetites))

    def test_profile_weights_and_cat_allocation(self) -> None:
        profile = HouseholdProfile.generate(GenerationSeeds(42))
        self.assertEqual(profile, HouseholdProfile.generate(GenerationSeeds(42, decoration_variant=9)))
        self.assertNotEqual(profile, HouseholdProfile.generate(GenerationSeeds(78)))
        neutral = HouseholdProfile(.5, .5, .5, .5, .5, .5)
        lower, upper = neutral.category_weights(1), neutral.category_weights(9)
        self.assertGreater(lower[1], upper[1])
        self.assertGreater(upper[5], lower[5])
        self.assertGreater(upper[7], lower[7])
        self.assertEqual(HouseholdProfile(.5, .5, .5, .5, .5, 0.).desired_cats, 0)
        self.assertEqual(HouseholdProfile(.5, .5, .5, .5, .5, 1.).desired_cats, 12)
        spaces = {1: ResidentialSpace(1000, [(i, 0) for i in range(20)], [1.] * 20),
                  2: ResidentialSpace(100, [(i, 0) for i in range(5)], [1.] * 5),
                  3: ResidentialSpace(500, [(i, 0) for i in range(3)], [1.] * 3)}
        counts = allocate_cats(spaces, {1: 12, 2: 1, 3: 2}, 12, self.rng)
        self.assertEqual(counts, {1: 4, 2: 0, 3: 1})

    def test_occupation_and_appearance_have_multiple_compatible_choices(self) -> None:
        self.assertTrue(all(APPEARANCES_BY_ROLE[role] for role in Role))
        self.assertGreater(len({a.species for a in APPEARANCES_BY_ROLE[Role.GUEST]}), 2)
        self.assertGreater(len({a.species for a in APPEARANCES_BY_ROLE[Role.COOK]}), 1)
        choices = {cast_role(Category.DOMESTIC, self.rng, set(), {}) for _ in range(100)}
        self.assertGreater(len({role for role, _ in choices}), 1)
        self.assertGreater(len({appearance for role, appearance in choices if role == Role.VALET}), 1)
        used: set[SpriteId] = set()
        counts: dict[Role, int] = {}
        for _ in range(10):
            _, appearance = cast_role(Category.DOMESTIC, self.rng, used, counts)
            self.assertIn(appearance.sprite, used)
        self.assertEqual(len(used), 10)

    def test_casting_does_not_shift_individual_personality_or_placement_streams(self) -> None:
        points = [(2, 3), (2, 4), (2, 5)]
        seeds = GenerationSeeds(42)
        samples = []
        for role, appearance in ((Role.BUTLER, CAST[0]), (Role.COOK, CAST[1])):
            with patch("household.population.cast_role", return_value=(role, appearance)):
                populate_floor(self.floor, 1, ResidentialSpace(40, points.copy(), [1.] * 3),
                               [Category.DOMESTIC] * 3, 0, seeds)
            residents = [a for a in self.floor.actors if isinstance(a.ai, HouseholdAI)]
            samples.append([(controller(a).position, controller(a).personality,
                             controller(a).levels) for a in residents])
            self.floor.entities.difference_update(residents)
        self.assertEqual(samples[0], samples[1])

    def test_one_individuals_extra_draws_do_not_shift_other_residents(self) -> None:
        original = Characteristics.sample
        first = True

        def extra_draws(kind: Characteristics, rng: np.random.Generator) -> Personality:
            nonlocal first
            if first:
                rng.random(100)
                first = False
            return original(kind, rng)

        def population() -> list[HouseholdAI]:
            space = ResidentialSpace(40, [(2, 3), (2, 4), (2, 5)], [1.] * 3)
            populate_floor(self.floor, 1, space, [Category.DOMESTIC] * 3, 0, GenerationSeeds(42))
            residents = [controller(a) for a in self.floor.actors if isinstance(a.ai, HouseholdAI)]
            self.floor.entities.difference_update(ai.entity for ai in residents)
            return sorted(residents, key=lambda ai: ai.entity.schedule_id)

        before = population()
        with patch.object(Characteristics, "sample", extra_draws):
            after = population()
        self.assertNotEqual(before[0].personality, after[0].personality)
        for a, b in zip(before, after):
            self.assertEqual((a.position, a.entity.household_identity), (b.position, b.entity.household_identity))
            for need in a.levels.keys() & b.levels.keys():
                self.assertEqual(a.levels[need], b.levels[need])
        self.assertEqual([ai.personality for ai in before[1:]], [ai.personality for ai in after[1:]])

    def test_initial_placement_rejects_a_cell_that_disconnects_floor_space(self) -> None:
        tiles = np.full((7, 5), Tile.WALL, dtype=object)
        tiles[:3, 1:4] = Tile.FLOOR
        tiles[4:, 1:4] = Tile.FLOOR
        tiles[3, 2] = Tile.FLOOR
        base = BaseMap(tiles, [], [])
        base.entry = (1, 2)
        floor = GameMap(self.engine, base)
        space = ResidentialSpace(19, [(3, 2), (5, 1)], [10000., 1.])
        populate_floor(floor, 1, space, [Category.DOMESTIC], 0, GenerationSeeds(42))
        self.assertEqual([(a.x, a.y) for a in floor.actors], [(5, 1)])

    def test_extended_appearances_use_the_same_ai_with_individual_personalities(self) -> None:
        one, two = HUMANOID.sample(self.rng), HUMANOID.sample(self.rng)
        self.assertNotEqual(one, two)
        for appearance in CAST:
            role = appearance.roles[0]
            first = create_resident(self.floor, (2, 3), role, appearance, HUMANOID, one,
                                    np.random.default_rng(19))
            second = create_resident(self.floor, (2, 4), role, appearance, HUMANOID, two,
                                     np.random.default_rng(19))
            self.assertEqual(controller(first).personality, one)
            self.assertEqual(controller(second).personality, two)
            self.wait(1)
            self.assertTrue(controller(first).decisions)
            self.assertTrue(controller(second).decisions)
            self.floor.entities.remove(first)
            self.floor.entities.remove(second)


    def test_first_visit_and_return_preserve_resident_state_after_save(self) -> None:
        resident = self.resident()
        resident.levels[Need.HUNGER] = NEED_SCALE
        self.wait(1)
        self.assertTrue(resident.decisions)
        other = self.make_floor()
        visitor = create_resident(other, (2, 3), CAST[0].roles[0], CAST[0], HUMANOID,
                                  resident.personality, self.rng)
        world = GameWorld.__new__(GameWorld)
        world.engine = self.engine
        world.tower = [self.floor, other]
        self.engine.game_world = world
        world.go_to_starting_level(2)
        self.assertEqual(visitor.next_ready, self.engine.time)
        self.assertEqual(controller(visitor).age, 0)
        self.wait(3)
        delay = resident.entity.next_ready - self.floor.suspended_at
        with TemporaryDirectory() as directory:
            path = Path(directory) / "visit.sav"
            self.engine.save_as(path)
            loaded = load_game(path)
        loaded.game_world.go_to_starting_level(1)
        restored = controller(next(a for a in loaded.game_map.actors if a is not loaded.player))
        self.assertEqual(restored.entity.next_ready - loaded.time, delay)
        self.assertEqual(restored.levels, resident.levels)
        self.assertEqual(restored.goal, resident.goal)
        self.assertEqual(restored.age, resident.age)
        self.assertTrue(loaded.perform_player_action(WaitAction(loaded.player)))

    def test_cast_sprites_have_two_visible_frames_and_mirroring(self) -> None:
        hostile_sprites = (SpriteId.PLAYER, SpriteId.ORC, SpriteId.TROLL, SpriteId.RAT, SpriteId.GUARD, SpriteId.ARCHER,
                           SpriteId.WIZARD, SpriteId.HELPER, SpriteId.ARMORED_RAT, SpriteId.SOLDIER, SpriteId.GIANT)
        hostile_frames = {frame for key in hostile_sprites for frame in BUNDLED.sprite(key).frames}
        for role in (*CAST, HOUSE_CAT):
            sprite = BUNDLED.sprite(role.sprite)
            self.assertTrue(hostile_frames.isdisjoint(sprite.frames))
            self.assertTrue(sprite.mirror_right)
            self.assertEqual(len(sprite.frames), 2)
            for frame in sprite.frames:
                row, col = divmod(frame.cell, frame.sheet.columns)
                pixels = load_atlas(frame.sheet)[row*16:(row+1)*16, col*16:(col+1)*16]
                self.assertTrue(np.any(pixels[:, :, 3]))
