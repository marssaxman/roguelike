# Castle measurements and playtests

## Prototype baseline

These observations describe revision `d921538`, before the planned changes.
The review used Python 3.10.12, NumPy 1.21.5 and tcod 18.0.0. The headless
sample used seeds 1 through 100, 50×50 cells, box size 8 and ten stories.
Each sample exercised the normal new-game builder with a controlled clock
seed, captured the base maps and inspected the populated maps in a fresh
worker. See the [renderer experiment](graphics.md#evidence-from-the-review)
for the reason to isolate processes.

| Story | Rooms | Shortest route in rooms | Moves to next objective | Enemies | Items |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 40.2 | 9.8 | 60.4 | 59.6 | 19.4 |
| 2 | 38.1 | 9.5 | 58.6 | 56.6 | 18.3 |
| 3 | 35.1 | 9.0 | 56.6 | 51.4 | 17.1 |
| 4 | 30.5 | 8.5 | 52.8 | 59.0 | 28.0 |
| 5 | 24.9 | 7.4 | 46.6 | 49.2 | 21.7 |
| 6 | 18.8 | 6.7 | 42.6 | 54.9 | 17.1 |
| 7 | 13.0 | 5.5 | 34.0 | 37.5 | 11.5 |
| 8 | 8.3 | 4.1 | 25.9 | 23.2 | 7.5 |
| 9 | 5.0 | 3.4 | 20.1 | 15.0 | 4.7 |
| 10 | 3.0 | 3.0 | 14.4 | 8.6 | 3.7 |
| **Mean per tower** | **216.96** | **66.92** | **412.04** | **415.03** | **149.13** |

Room distances count both endpoints of a breadth-first search over actual
connections. Tile distances use the shortest eight-way path at one action
per step, ignoring creatures, counting the bump into the next stair or
arrival on the amulet. The two shortest paths may differ. Enemy counts
exclude the player. Item counts include the amulet and exclude fixtures.
These are observations to compare against as the design changes.

- All 100 samples had a route to the amulet and matched adjacent stair
  coordinates. Interior room area decreased or stayed level going up.
  In 36 towers, at least one higher floor had a larger room count. Measure
  support and area directly when checking the pyramid.
- Of 900 floors below Bob, 758 had an alternative route around part of
  a shortest room path at a cost of at most two more room transitions.
  For each floor, select one shortest path, breaking ties by room ID.
  Search from each room through rooms off that path until rejoining at
  least two positions farther on. Compare the detour length with the
  segment it replaces. A kitchen can make such a bypass interesting.
- The lower five floors held 77.8% of rooms. A tower contained 144 to 283
  rooms. The shortest ascent cost 315 to 504 movement actions.
- Of 21,696 rooms, 21,682 had an enemy and only 14 were quiet. Of 41,503
  enemies, 8,265 began adjacent to a doorway or passage. The current
  width-one corridor test matched zero rooms.
- Seed 42 took 742 successful actions on a scripted trip with enemies
  removed. The route included 370 moves to the amulet, pickup, 370 back
  and the final exit bump. This tests travel and the win condition.
  Balance requires runs with residents active.

### Shapes for furnishing tests

Short side first, counting rotations together. About 48.3% of rooms were
three or four cells across. Keep the [earlier measurements](archive/ROOM-SIZES.txt)
for comparison.

| Size | Rooms | Size | Rooms |
| --- | ---: | --- | ---: |
| 3×3 | 1,276 | 4×11 | 437 |
| 3×4 | 410 | 7×7 | 5,313 |
| 3×7 | 5,090 | 7×11 | 4,853 |
| 3×11 | 2,379 | 11×11 | 1,050 |
| 4×4 | 38 | 4×7 | 850 |

### Regression cases

| Reproduction at the baseline | Expected after the corresponding work |
| --- | --- |
| Floor one, seeds 4, 12, 59 and 78 | Clear the start tile of the orc, rat, archer and potion respectively |
| Seed 42, floor nine | Inspect the [seven-room graph](castle.md#a-real-floor-with-proposed-room-names) and both approaches |
| Walk upstairs, downstairs and up again | One player on one map, no stale visibility |
| Empty pack, then A or D | Clear feedback without a traceback |
| Step behind an opaque door during an archer's wind-up | Resolve using the new line of sight |
| Reload seed 42 in a new process | Joined walls and doors render correctly, even on a different art pack |
| Take the amulet, return and bump the exit | A distinct victory with the entire message visible |
| Run maze_demo.py with and without --stories 10 | Both previews accept the same map parameters |

The [development guide commands](development.md#reproduce-and-inspect-a-castle) use matching
generation inputs in the game and maze demo. Report the seed together with
the generator revision. Generation revision 1 is the first baseline with
independent streams. The seed examples in the historical table above
refer to the prototype layout.

Geometry has one stream for the tower. Room planning, population and
decoration each have one stream per floor. Simulation has a separate
stream for the run. A decoration variant changes the sampling for
materials while keeping the same floor plans, furniture and encounters.
Use `new_game(seed=42, decoration_variant=1)` for a headless comparison.
Full action replay also needs a record of player actions and stable
simulation order.

## Headless generator audit

Run `PYTHONPATH=src venv/bin/python -m maze.audit` from the project root.
It uses the game's tower dimensions and geometry stream for seeds 1–100.
Pass `--seed 42` to check one tower. A failure prints the seed and the
offending floor, room, or coordinate when available. Each seed has a
ten-second timeout. An invariant failure gives the command a nonzero exit
status, and the table summarizes the towers that passed.

The audit checks room and tile connectivity, the exterior door and its adjacent ground-floor entry,
aligned stair landings, and entry at one end of the three-room lair.
Every walkable tile above the ground floor needs a non-void tile
beneath it. The report counts wall tiles that extend over void.

Room sizes are the three most frequent bounding-box dimensions per floor,
with the shorter side first. Routes run from the inside landing to the
upward stair, or to the nearest tile in the far room of the lair. Room
distances include both endpoints, and move distances allow eight-way
movement through ordinary doors. Junctions count rooms with at least three
connections. Loops count independent cycles in the room graph.

## Combat arithmetic

Starting HP 30, attack 4 and defense 2 with the starting equipment. Assume
the player strikes first, one adjacent opponent, no healing or movement
and one retaliation per surviving turn. Divide enemy HP by damage per hit
and round up. Multiply the number of surviving turns by damage received
per retaliation, floored at zero.

| Opponent | Hits required | Potential damage taken | XP |
| --- | ---: | ---: | ---: |
| Rat | 1 | 0 | 10 |
| Orc | 3 | 2 | 35 |
| Troll | 4 | 6 | 100 |
| Armored rat | 3 | 4 | 30 |
| Soldier | 7 | 24 | 30 |
| Giant | 8 | 42 | 30 |

A soldier appears as early as floor two. The starting player dies before
finishing that giant in a straight exchange. At defense 4, rats, orcs,
armored rats and trolls deal zero melee damage. An archer's ranged action
currently deals a fixed 4. A health potion restores 4. Compare these
breakpoints after each balance pass, then check actual group encounters
and the opportunity to withdraw.

## Playtest sequence

1. **Protect the architecture.** Recheck the 100 seeds. Check supported
   footprints, legality of landings and room connections independently
   of art and contents. Run a second check after furnishing. Report the
   first broken journey, seed and positions. Examine unusual successful
   floors too.
2. **Walk twenty kitchens.** Guess the room before revealing labels.
   Find both approaches when possible, reach each fixture, and see whether
   a small room still has a job. Note repetitive arrangements and repairs.
3. **Repeat the same situation.** Try fighting, sneaking and a distraction
   on the same seed. Compare attention, loot, health and XP. Save during
   an investigation and check that it resumes correctly.
4. **Run a heist.** Include the shortest route and deliberate exploration.
   Try both ways past Bob. Measure ascent and escape separately, including
   uneventful turns, shortcuts, the theft with a full pack and what survives
   a restart. Observe a fresh player and record where they needed help.

For each trial record revision, seed, floor, room IDs, intended tactic,
what the player guessed, actual consequence, turns, HP change, XP,
items, alerts and one thing worth keeping or changing. Attach findings to
the relevant ticket with `tk add-note <id> "…"`. Keep a particularly good
seed as well as a failing one.
