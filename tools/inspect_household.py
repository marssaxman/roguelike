"""Inspect the cast, personalities and placement of a generated household."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import sys
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import numpy as np
import tcod.path

from generation_seeds import parse_seed
from household.ai import HouseholdAI
from household.casting import DISTINCTIVE_ROLES, Role
from household.environment import UNREACHABLE, adjacent
from household.population import residential_space
from setup_game import new_game


def inspect(seed: int) -> dict[str, Any]:
    world = new_game(seed=seed).game_world
    floors: list[dict[str, Any]] = []
    for number, floor in enumerate(world.tower, 1):
        residents: list[dict[str, Any]] = []
        actors = [a for a in floor.actors if isinstance(a.ai, HouseholdAI)]
        positions = {(a.x, a.y) for a in actors}
        occupied = {(e.x, e.y) for e in floor.entities if e not in actors}
        space = residential_space(floor, occupied=occupied)
        invalid = len(actors) - len(positions & set(space.points))
        narrow = sum(sum(bool(floor.in_bounds(*p) and floor.walkable[p]) for p in adjacent(point)) <= 2
                     for point in positions)
        # Residents move in play. This measures the temporary obstruction if all stand still.
        stranded = 0
        if positions and floor.entry_location is not None:
            cost = np.array(floor.walkable, dtype=np.int8)
            for point in positions:
                cost[point] = 0
            finder = tcod.path.Pathfinder(tcod.path.SimpleGraph(cost=cost, cardinal=1, diagonal=1))
            finder.add_root(floor.entry_location)
            finder.resolve()
            stranded = sum(finder.distance[p] == UNREACHABLE for p in space.points if p not in positions)
        for actor in actors:
            assert isinstance(actor.ai, HouseholdAI)
            identity = actor.household_identity
            if identity is None and not actor.security:
                continue
            residents.append(dict(name=actor.name, role=identity.role.value if identity else actor.name.lower(),
                                  species=identity.species.value if identity else "unspecified",
                                  category=identity.category.value if identity else "security", sprite=actor.appearance.sprite.value,
                                  personality=asdict(actor.ai.personality),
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
    return dict(seed=seed, profile=asdict(profile), desired_cats=profile.desired_cats,
                total=sum(f["humanoids"] + f["cats"] for f in floors),
                cats=sum(f["cats"] for f in floors),
                appetites=dict(Counter(need for f in floors for r in f["residents"]
                                       for need in r["personality"]["appetites"])),
                floors=floors)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=parse_seed, nargs="+", default=[42])
    args = parser.parse_args()
    for seed in args.seeds:
        print(json.dumps(inspect(seed)), flush=True)


if __name__ == "__main__":
    main()
