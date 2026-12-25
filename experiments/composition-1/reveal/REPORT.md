# Room composition · Reveal

[Anonymous key](mapping.json) · [Method and reproduction](METHOD.md) · [Measurement tables](measurements.md) · [Raw records](data/) · [Verification](verification.json)

The four views in each gallery case are numbered 1 through 4. Read the corresponding `order` array in the key in that order. **A** is the unmodified production catalogue, **B** adds sequential directional pressure, **C** subdivides the room and revisits the resulting territories, and **D** starts with B and relaxes the layout under pressure. The fixed-inventory gallery uses A's physical possessions throughout.

## What the experiment establishes

Simple rules can make a measurable difference to how much of a table people can use and how often large pieces end up pressed together. The clearest evidence comes from moving the same possessions. The cost of revisiting layouts is substantial, and some rooms lose interesting routes or develop new bottlenecks. Whether the changes make a more believable castle is a separate question for the blind review.

**Production recommendation, pending human review.** Keep the existing catalogue for now. If reviewers consistently prefer the less crowded layouts and still find the floors varied, test a narrower version of D that starts with A and visits only groups with a substantial contact or poor usable frontage. Reuse compiled partitions where possible. Measure how much of the observed improvement survives a much smaller search budget. That combination was not tested in this run. C is worth considering if reviewers particularly value distinct regions in mixed rooms. A preference for eccentric clusters or larger uninterrupted spaces would favor keeping the present engine.

![Per-tower contact rates, usable edges, bottlenecks and generation times](tower-distributions.png)

Each dot is a tower, with a vertical mark at the median. The towers are the independent architecture draws. Room counts within a tower share architecture and H2 allocation. The comparisons are descriptive, with no claim of statistical independence across all rooms.

## Same buildings, different inventories

The current ten towers contain 2,098 rooms and 99,146 interior tiles across 100 floors. The count ranges from 172 to 245 rooms per tower. No production room meets the current one-tile corridor predicate. The four policies leave exactly the same 724 rooms empty, representing 22.6% of room area. Of these, 592 have zero assigned intensity and 132 have positive intensity and a STOP termination. Establishing whether initial offerings were feasible would require the separate vacancy investigation. The identical empty set is consistent with a shared starting demand lottery before placement decisions can diverge.

Across the whole cohort, A occupies 13,704 tiles, B and D occupy 13,723, and C occupies 13,761. The object counts are 6,618, 6,723, 6,690 and 6,723 respectively. A's 13.8% coverage and C's 13.9% are close. These aggregate similarities conceal considerable variation within individual rooms.

For example, 257/1/14 loses both large contacts in each alternative, but occupied area falls from 34 tiles to 15 and total capacity from 12 to 6, 6 and 7. It would be misleading to count that as a pure arrangement success. In the 1,115 rooms matched between A and D on coverage, count and capacity, the large contact count still falls from 31 to 7 and usable table edge rises from 82.7% to 91.6%. The stricter possession control gives a similar result.

## The value of rearranging the same objects

Among 1,374 furnished control rooms, B changes 1,150 layouts and falls back in 186. In 38 others the replay succeeds with the same arrangement. C changes 880 and retains 494. D changes 1,044 and retains 330. These rates include changes of orientation or working position. Unchanged C and D rooms include those with no eligible group or no improvement inside the search budget.

| Outcome with control possessions | A | B | C | D |
| --- | ---: | ---: | ---: | ---: |
| Touching large pairs out of 391 | 55 | 64 | 35 | 12 |
| Unrelated contacts | 410 | 390 | 316 | 149 |
| Usable large-table edge | 81.6% | 84.6% | 87.5% | 89.9% |
| Lost assembly seats | 54 | 46 | 45 | 41 |
| New route cuts | 2,376 | 2,369 | 2,210 | 2,132 |
| Sum of eight capacities | 5,871 | 5,986 | 5,960 | 6,008 |

B's sequential replay gains accessible edge but produces more large contacts. The lottery can give an early piece an attractive site and leave a later piece with poor choices. Replaying a control assembly rigidly is also more restrictive than growing it in place. The difference between these results and B's primary run illustrates why both comparisons matter.

D improves the large contact count in 39 fixed rooms and worsens it in none. The other 1,335 tie, mostly because such pairs are uncommon. Of 232 control rooms containing at least two large objects, 49 had a contact. D improves usable edge in 227 fixed rooms and worsens it in 15. The capacity protections guarantee no losses in this comparison, but 104 rooms gain capacity. Fixed-inventory cuts improve in 260 rooms and worsen in 172. A good average can hide a poor route in a particular room.

## What the spatial measures say

**Sequential pressure** raises usable table edge from 81.6% to 85.3% in the primary comparison, lowers opposing-edge imbalance from 2.11 to 1.86 tiles and reduces lost assembly seats from 54 to 34. The total number of new cuts rises by 66 and total excess route length rises by 150 steps. Parallel touching long tables rise from eight to ten pairs. A comfortable site for the incoming item can restrict the space beside an earlier piece.

**Subdivision** produces the smallest internal offset in the 924 furnished rooms of at least 49 tiles. It moves from 0.172 of the room diagonal in A to 0.069. The number with both a local occupancy excess above 30 points and at least 30% remote floor drops from 208 to 80. The exploratory 20-point threshold gives 418 to 289. These figures use the [corrected flag](crowding.json) derived from raw area and excess. The [method](METHOD.md#evaluation) explains the error in the archived indicator.

C's final pass matters. Before the pass, C has 68 large contacts. After it, 45 remain. Reflow improves 31 rooms and worsens 14 on this measure. The combination of subdivision and a second look works better than the incoming territory alone for this outcome. The largest remote patch falls from a median of 34 tiles to 29. A room can feel more evenly used while losing a substantial open bay.

**Pressure with reflow** retains B's inventory exactly. The pass moves at least one group in 978 rooms. Large contacts fall from 43 to 12, unrelated contacts from 371 to 167 and mean opposing imbalance from 1.86 to 1.19 tiles. Each tower has a lower large-pair contact rate and more usable table edge than A. The pass improves capacity in 83 rooms and recovers five assembly seats. It can still introduce a new contact, as happened in two rooms on this comparison.

The effect on long slabs is smaller. D has four touching parallel pairs and nine pairs separated by one tile, compared with eight and eleven in A. The spanning screen flags 42 tables in D and 50 in A. The independent route measures provide more direct evidence than the bounding-box screen. All policies retain ordinary access to every unoccupied floor tile. Roughly 92% of bare floor belongs to at least one clear 2×2 square in each case. D reduces the total extra distance between protected positions from 3,010 to 2,772 steps, but also reduces cycle rank from 50,700 to 49,135. A clear direct route can coexist with fewer alternative routes. A tactical judgment needs play.

## Utility and actual use

A realizes 1,802 of 3,318 requested room-activity pairs, B realizes 1,813, C 1,810 and D 1,832. Total capacity rises from 5,871 in A to 6,089 in D. The differences are concentrated in dining and reading. D supplies 1,719 dining seats versus 1,632 in A, but the share of rooms requesting eating that get at least one seat drops from 62.5% to 61.8%. The additional seats are concentrated in fewer requested rooms. Sleeping and lounging coverage also slip slightly. See the [per-activity tables](measurements.md#demand-and-realized-capacities) for the full breakdown.

Ordinary usable chair positions rise from 2,251 to 2,331 between A and D. Chairs with at least two bare approaches rise from 1,565 to 1,786. The stricter standing proxy rises from 10,631 to 12,212 distinct positions. The rate of usable bed edges rises from 78.1% to 87.7%. Even D leaves 29 of 1,974 assembly chairs without an ordinary approach. The pressure penalty cannot guarantee that a later acquisition will leave each chair usable, and reflow protects seats already usable when it begins.

The game's route probes found four unreachable opportunities across all primary floors, at two distinct positions. In seed 109, A on floor 9 offers two eating opportunities and one resting opportunity at (26, 25). C on floor 7 offers sleep at (13, 6). The opportunities are valid and the ordinary bare-floor audit passes. In both cases the only reachable bare approach is the exit landing, which the household route planner reserves. The other neighboring furniture positions have no ordinary route into them. This is an interaction between the game's reserved landing and mechanical seat access, worth keeping in mind when evaluating a production change. All 45 sampled resident routes reached valid destinations. These were selected reachable examples on otherwise empty floors, without competing residents.

## Variety and spatial character

The same ten table sizes and six shelf lengths appear in each policy. A has 946 distinct kind-and-size inventories, B and D 931, and C 933. The number of rooms with at least two kinds stays between 1,112 and 1,117. C exactly centers 21 of 616 large tables, D 11 of 608, B one of 608 and A one of 617. Exact center is a limited test, especially for even-length pieces in odd-sized rooms. It does suggest that subdivision sometimes makes a recognizable central focus.

In the three extra redraws on six fixed floors, 109 rooms receive furniture at least once. Every policy gives 96 rooms three different inventories. A and B give 99 rooms three distinct layouts, C and D give 98. Most variation comes from acquisition. Among just eight nonempty same-inventory pairs per policy, seven differ in arrangement under A and B and four under C and D. This is too small to settle whether reflow makes otherwise similar rooms look alike. Inspect the redraws and floor gallery for repeated motifs. In particular, consider whether the distribution of open space still suggests a room with a history.

## Case evidence

The illustrations here are selected to explain mechanisms. The ordinary blind gallery was selected independently of the alternatives.

- **R5-4BB376, seed 42/8/8.** A, B and D have the same ten objects occupying 22 tiles. A final 1×8 worktable leaves B with 17 new cuts and one large contact. D moves the table, bath, bed and two cupboards, ending with three cuts, no large contact, and 18 of 18 table-edge cells usable. A already had four cuts and no contact. The benefit is a recovery from a bad sequence. In the fixed version **I5-4FE929**, starting from A instead, C creates 14 cuts and D six. The starting state matters.
- **R5-0C7F0F, seed 6/6/8.** The final dining set takes a substantial share of the room. C turns and moves the beds into separate territories while retaining the dining group. The two beds and table become legible areas of the same room. The new-cut count is zero versus five in A, with 15 objects instead of 17 and capacity 14 instead of 16. This suggests a good example for judging social plausibility against the cost of a smaller inventory.
- **S5-716677, room for two tables.** The prescribed 2×6 and 1×4 worktables touch in a 15×11 room. B retains the starting arrangement. C recovers two of the eight unavailable perimeter positions but leaves the tables touching. D separates them and exposes all 26 positions. In **S5-409531** the larger table comes with two attached chairs. The same pass preserves the group and opens all 22 table-edge positions, versus 14 originally.
- **53/5/15.** The control packs nine objects into 18 tiles. Six of twelve table-edge positions are usable and 45 tiles are remote. D also has nine objects and 18 occupied tiles. All twelve edge positions are usable and 33 tiles are remote. The two inventories differ in use, so this is a coverage comparison. The underlying peak excess is 0.766 in A and 0.454 in D. Both retain substantial empty space.
- **17/3/20.** D improves B's usable perimeter from 14 to 18 out of 20 while adding a large contact and raising new cuts from one to eleven. The neighbor term cannot prevent all local tradeoffs. In **I5-13C889**, a different room on the same floor, the fixed pass reduces ten cuts to four.
- **83/7/12 and 6/1/27.** A late crowded assembly leaves six seats without bare approaches in B and D at 83/7/12. A loses one, with 24 objects versus 33. C loses none with 23. At 6/1/27, B gains ten capacity units over A but creates 27 new cuts versus two. D still has 25. With A's fixed possessions, both C and D retain two. Inventory changed the problem.
- **Controlled extremes.** C's banquet packs 44 objects into 95 tiles with 53 capacity units and 29 new cuts. D's 34 objects cover 70 tiles with 36 capacity units and eleven cuts. C's six-opening case trades a large contact and nine new cuts for a high edge rate. D has one cut there. In the dormitory all four have seven objects and 34 occupied tiles, and both final passes remove the large contact. The narrow neck and alcove remain legal. The single draw per geometry illustrates behavior without estimating prevalence.

### Acquisitions and moves

[Full reflow image](reflow.png) · [Every step](reflow.json)

![A late worktable followed by five relocations in seed 42](reflow.png)

[Full subdivision image](subdivision.png) · [Every step](subdivision.json)

![Territories for two beds, an armchair and a dining set in seed 6](subdivision.png)

The colored boundaries identify the soft territory used for each move. Numbers identify the primary item in each claim. A piece or its chairs can cross a boundary. The diagram shows a new allocation at each accepted move.

## Cost and limits

Median complete furnished tower time is 1.55 s for A, 2.07 s for B, 3.23 s for C and 4.32 s for D. All alternatives take longer than A on every seed. The historical development timings used a different generation context. These clocks include current architecture and H2 and stop before game population. The practical cost of D is about 2.77 s per tower over the fresh control, with a worst observed tower of 5.36 s.

The dominant pressure on startup is work in larger rooms. D's median in rooms above 110 tiles is 79.11 ms versus A's 19.78 ms. The most expensive D room, 53/7/13, has only six objects over 13 tiles but 2,314 compiled candidates, 12 partition builds, no hits and 47 inspected moves. It takes 317 ms. Compilation alone accounts for about 150 ms. At 21×21 the four methods all place 22 objects over 47 tiles. Median room time is 171, 315, 597 and 688 ms respectively. This is a stress size outside the ordinary cohort.

Across ten towers D tries 25,249 moves and commits 1,767. Its reflow uses 23.00 s, including catalogue work. C makes 6,512 splits and commits 1,205 changes from 10,807 trials, spending 14.38 s in reflow. The reflow pass constructs new catalogues and pays for fresh geometry even in easy rooms. Selective visits and catalogue reuse are plausible targets for a future experiment. The current timings include experimental counters and a local acquisition loop, so they measure these implementations as a whole.

Median process peak RSS ranges from 58.52 MiB in A to 59.50 MiB in D. The separately traced dense room peaks at 523 KiB for A and 1,832 KiB for D, with substantially different inventories. Both process high water and Python allocation snapshots are sensitive to allocator reuse. These measurements suggest startup time is the more immediate cost on this machine.

The experiment isolates ordinary furnishings before population. It cannot settle the effect of guard stations, cast behavior, combat or furnishing changes during play. The historical case pairs are represented by current counterparts and the original placement-lab images were unavailable. The controlled cases are single draws, and the replication subset covers only six floors. The strongest remaining question is whether a viewer prefers the new spacing at room and floor scale often enough to warrant any production work. The anonymous exports should be read before a selection decision.
