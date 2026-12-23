# Playable furnished castle

The ordinary New Game path now eagerly generates and furnishes every floor, including Bob's summit. It uses the selected H2 activity distribution and placement catalogue with the established architecture and room seed streams. The existing opening, controls, combat, closing message, ascent, descent and objective remain part of ordinary gameplay.

## Implementation

- The existing GameWorld constructs the ten-story tower. procgen.py analyzes each actual floor, including the ground-floor exterior door, and calls furnish_floor with the one-based level and the same GenerationSeeds. The result is retained as compact FurnishedRoom records on each GameMap.
- GameMap derives a coordinate-to-placement index and a (room ID, offering ID)-to-placement index. A multi-tile object appears once in its room record. Its cells all point to the same placement object. Ordinary walkability combines terrain and physical occupancy. The architectural transparency mask and lower-edge wall visibility rule remain terrain-based.
- The renderer derives static furniture frame cells from physical poses and assembly membership. The 16×9 RGBA atlas and explicit row-major poses from the integration artwork live in assets/furniture. Front directions, bed headboards and chair associations are resolved from actual geometry. The existing SDL atlas and viewport code handles each visible or explored cell, and draws furniture between terrain and entities. No graphical randomness or renderer state enters world generation or persistence.
- Population still uses the independent per-floor population stream, existing encounter tables and item probabilities. The first-floor arrival room is quiet, and about a third of the remaining eligible rooms are quiet, selected independently of furnishing. Corridors keep their previous population rule. Spawns draw from ordered clear, unoccupied room cells without replacement, reserving both landings and exterior access. Insufficient room space simply limits the requested spawn count. Bob's savings are placed once in the measured summit destination room before ordinary population.
- Save format version 2 stores physical placements, room-local identities, intended activities, seeds and assembly membership alongside existing world state. Terrain masks and furniture indexes are rebuilt on load. Version 1 and compatible unversioned snapshots load as their original worlds, including prototype fixtures. The gameplay generator revision is 2, and FURNISHING_REVISION remains 2. The stream identifiers remain stable.

The prototype room planner, its standalone preview, legacy fixture types and pickle module paths are retained for research and previous saves. New worlds use random terrain materials from the independent decoration stream. To assess a finished game room independently, reconstruct the FurnishedFloor architecture with prepare_floor(analyze_floor(game_map.base_map, exterior_door=actual_ground_door)) and pass the stored game_map.furnished_rooms. Then call `furnishing.assessment.assess_room(furnished, room_id)` with the reconstructed FurnishedFloor.

## Verification

The real new-game audit used seeds 6, 42, 109, 17, 53, 83, 131, 257, 701 and 20261220. All 100 architectural floors and all 2,115 room records matched the established corrected catalogue oracle exactly, including intentions, room seeds, ordered physical placements, working faces, assembly memberships, termination reasons and independent realized affordances. The audit compares canonical fingerprints with the compact reference manifest retained during consolidation. It independently floods coordinate sets for ordinary and mechanical accessibility, compares the game movement mask with terrain minus occupied cells, and verifies physical and population legality, stair fixtures, the far summit objective, connected paths and atlas coverage for every generated object.

| Measure | Verified |
| --- | ---: |
| Complete towers | 10 |
| Rooms | 2,115 |
| Furniture objects | 6,733 |
| Occupied interior tiles | 13,783 |
| Bare ordinarily reachable interior tiles | 86,698 |
| Inaccessible bare tiles | 0 |
| Ordinary floor and opening tiles, full floors | 89,529 |
| Unreachable summit objectives | 0 |
| Forbidden initial population overlaps | 0 |

A controlled seed-6 test removed mobile enemies in the test fixture, then used normal BumpAction, MovementAction, PickupAction, stair transitions, write_save/load_game and the outside-door mechanism. It walked the entire ten-story ascent, picked up the actual generated amulet, saved on the summit, resumed with unchanged furnishings and exploration, walked back down and won. This is a navigation and objective regression, not a judgment of combat balance. Actual enemy pathfinding and movement around furniture were also tested.

A genuine version-1 game generated and saved before the implementation was loaded successfully afterward, with its legacy rooms and fixtures intact. The permanent save regressions also exercise version-1 and unversioned loading, fresh-process continuation and an actual rendered frame after saving on a landing.

The SDL software renderer was exercised with the supplied real artwork. Reference frames, multi-cell clipping when the object anchor is off screen, visible/remembered/unseen cells, source and display scaling, map picking, resize, fullscreen, inventory panels, combat markers and alternate art-pack fallback were tested. The furniture catalogue test covers all thirteen kinds, all supported dimensions and orientations, and directed assembly seating. Rendered screenshots are kept in /tmp/bob-integration-work/. In particular, player-109.png is a normal FOV view captured after entering through the actual main menu and walking 55 steps to a furnished ground-floor room, with enemy turns suppressed for the screenshot. The seed-42 floor 8 and summit frames use deliberately revealed exploration to inspect furniture across the entire visible viewport.

## Population comparison

Before implementation, the previous game generated the same ten seeds through its normal new-game path. This comparison counts initial non-player monsters and loose items (including the ten summit amulets). The encounter templates and floor progression tables were preserved.

| Floor | Previous monsters | Furnished monsters | Previous items | Furnished items |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 384 | 380 | 122 | 192 |
| 2 | 417 | 587 | 134 | 187 |
| 3 | 354 | 532 | 121 | 178 |
| 4 | 419 | 601 | 192 | 288 |
| 5 | 376 | 474 | 166 | 227 |
| 6 | 398 | 513 | 123 | 164 |
| 7 | 288 | 342 | 99 | 122 |
| 8 | 210 | 261 | 66 | 85 |
| 9 | 142 | 156 | 43 | 51 |
| 10 | 78 | 84 | 36 | 40 |
| Total | 3,066 | 3,930 | 1,102 | 1,534 |

There are 28% more monsters and 39% more loose items across the cohort. Ground-floor monster counts are almost unchanged. This is a material balance change, especially on the middle floors. It follows from populating formerly excluded prototype rooms, drawing placements without replacement, and the resulting change in the population stream's consumption. The underlying encounter and item weights were left intact. Real playtesting should assess encounter pressure in narrower furnished passages before changing those tables.

## New-game performance

Measured on the local development machine using Python 3.10 and one numerical-library thread. The ten isolated timing-only subprocesses loaded the game modules, then timed new_game through all ten floors, starting placement and FOV, initial inventory and welcome message. There was no renderer, audit, furnishing result cache or save operation in the timed interval. The production audit also measured generation before independent checks in a shared process.

| Measure | Time or memory |
| --- | ---: |
| Previous prototype game, ten successive seeds, median | 0.731 s |
| Furnished game, ten successive audited seeds, median | 1.952 s |
| Furnished game, ten isolated timing-only seeds, median | 2.055 s |
| Isolated generation min–max | 1.774–2.255 s |
| Isolated process baseline RSS, median | 53.45 MiB |
| Isolated generation peak RSS, median / maximum | 60.46 / 61.51 MiB |
| Seed 42 compressed save | 56,234 bytes (54.9 KiB) |
| Seed 42 write and validate save | 0.176 s |
| Seed 42 independent load | 0.058 s |

The earlier standalone engine median was approximately 2.05 s. End-to-end generation is in the same range despite additional population, decoration and gameplay state work. Machine timing variation precludes treating the small difference as an exact estimate of integration overhead. The budget for eager first-generation gameplay remains comfortably met.

The old prototype run recorded 73.82 MiB process high-water RSS across ten successive towers. The new shared-process audit reached 88.95 MiB after independent measurement and save compression from earlier cases; its highest actual RSS at generation completion was 77.11 MiB. The isolated numbers above provide the useful new-game peak without intervening audits or LZMA compression. Memory numbers include loaded game and menu modules.

## Reproduction and play

```sh
./run.sh --seed 42
./run.sh --seed 78
./run.sh --seed 109
./run.sh --seed 6
```

Press N to create an ordinary furnished game, then Enter to enter the castle. Seed 109 offers a ground-floor banquet room with long tables surrounded by chairs. Seed 78 offers a varied ground floor. Seed 42 includes familiar upper-floor architecture and a long dining table on level 8. Seed 6 is the controlled round-trip regression seed. The same seed with a different --decoration-variant changes materials while preserving furniture, population and simulation streams. Continue loads the saved physical world. F10 zooms the map.

```sh
bash test.sh
./check.sh
./check.sh tools/audit_game_furnishing.py
venv/bin/python -B tools/audit_game_furnishing.py --output /tmp/bob-game-audit.json
venv/bin/python -B tools/audit_game_furnishing.py --timing-only --seeds 42 --output /tmp/bob-game-timing.json
```

The complete suite passed 109 tests, and mypy passed on 94 standard source files and the four maintained verification/benchmark tools. Compilation was checked with compileall using a temporary bytecode directory. The existing installed development environment was used.

The existing [furnishing engine performance report](furnishing-performance.md) and [verification report](furnishing-verification.md) retain the earlier standalone engine baseline and research provenance. The new headless audit performs measurements before the independent correctness checks and does not initialize the renderer or overwrite existing saves.
