"""Inspect naturally generated households, or sample inexpensive profile distributions."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import tcod.path

from generation_seeds import GenerationSeeds, nonnegative_int, parse_seed
from household.ai import HouseholdAI
from household.casting import DISTINCTIVE_ROLES, HUMANOID_CATEGORIES, Role
from household.motivation import PROFILES
from household.environment import UNREACHABLE, adjacent
from household.population import HouseholdProfile, residential_space
from setup_game import new_game

PROFILE_NAMES = ("Ada", "Basil", "Celia", "Dorian", "Edith", "Felix")


def inspect(seed: int) -> dict:
    world = new_game(seed=seed).game_world
    floors = []
    for number, floor in enumerate(world.tower, 1):
        residents = []
        actors = [a for a in floor.actors if isinstance(a.ai, HouseholdAI)]
        positions = {(a.x, a.y) for a in actors}
        occupied = {(e.x, e.y) for e in floor.entities if e not in actors}
        space = residential_space(floor, occupied=occupied)
        invalid = len(actors) - len(positions & set(space.points))
        narrow = sum(sum(bool(floor.in_bounds(*p) and floor.walkable[p]) for p in adjacent(point)) <= 2
                     for point in positions)
        # Residents move in play. This measures the temporary obstruction if all stand still.
        stranded = 0
        if positions:
            cost = np.array(floor.walkable, dtype=np.int8)
            for point in positions:
                cost[point] = 0
            finder = tcod.path.Pathfinder(tcod.path.SimpleGraph(cost=cost, cardinal=1, diagonal=1))
            finder.add_root(floor.entry_location)
            finder.resolve()
            stranded = sum(finder.distance[p] == UNREACHABLE for p in space.points if p not in positions)
        for actor in floor.actors:
            if not isinstance(actor.ai, HouseholdAI):
                continue
            identity = actor.household_identity
            if identity is None and not actor.security:
                continue
            residents.append(dict(name=actor.name, role=identity.role.value if identity else actor.name.lower(),
                                  species=identity.species.value if identity else "unspecified",
                                  category=identity.category.value if identity else "security", sprite=actor.appearance.sprite.value,
                                  personality="cat" if identity and identity.role == Role.CAT else
                                  PROFILE_NAMES[PROFILES.index(actor.ai.personality)],
                                  position=[actor.x, actor.y]))
        humanoids = [r for r in residents if r["role"] != Role.CAT.value]
        sprites = Counter(r["sprite"] for r in humanoids)
        roles = Counter(r["role"] for r in humanoids)
        cats = len(residents) - len(humanoids)
        floors.append(dict(floor=number, area=space.area, humanoids=len(humanoids), cats=cats,
                           cells_per_humanoid=round(space.area / len(humanoids), 1) if humanoids else None,
                           categories=dict(Counter(r["category"] for r in residents)),
                           repeated_appearances=sum(n - 1 for n in sprites.values()),
                           repeated_distinctive_roles=sum(max(0, roles[r.value] - 1) for r in DISTINCTIVE_ROLES),
                           invalid_placements=invalid, narrow_starts=int(narrow),
                           temporarily_unreachable_room_cells=int(stranded), residents=residents))
    profile = world.household_profile
    assert profile is not None
    return dict(seed=seed, profile=asdict(profile), desired_cats=profile.desired_cats,
                total=sum(f["humanoids"] + f["cats"] for f in floors),
                cats=sum(f["cats"] for f in floors),
                personalities=dict(Counter(r["personality"] for f in floors for r in f["residents"])),
                floors=floors)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=parse_seed, nargs="+", default=None)
    parser.add_argument("--sample", type=nonnegative_int, default=0, help="generate seeds 0 through N-1 additionally")
    parser.add_argument("--profiles", type=nonnegative_int, default=0, help="sample N profiles without generating towers")
    args = parser.parse_args()
    for seed in dict.fromkeys([*(args.seeds or []), *range(args.sample)] or ([] if args.profiles else [42])):
        print(json.dumps(inspect(seed)), flush=True)
    if args.profiles:
        cat_counts: Counter[int] = Counter()
        totals = {floor: [0.] * len(HUMANOID_CATEGORIES) for floor in (1, 5, 9)}
        for seed in range(args.profiles):
            profile = HouseholdProfile.generate(GenerationSeeds(seed))
            cat_counts[profile.desired_cats] += 1
            for floor, values in totals.items():
                weights = profile.category_weights(floor)
                for i, weight in enumerate(weights):
                    values[i] += weight / sum(weights)
        print(json.dumps(dict(profile_sample=args.profiles, desired_cats=dict(sorted(cat_counts.items())),
                              mean_category_probabilities={
                                  floor: {category.value: value / args.profiles for category, value in
                                          zip(HUMANOID_CATEGORIES, values)} for floor, values in totals.items()})))


if __name__ == "__main__":
    main()
