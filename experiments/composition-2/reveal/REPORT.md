# Selective reflow · Reveal

[Anonymous key](mapping.json) · [Full measurements](measurements.md) · [Room index](room-index.json.gz) · [Method and reproduction](METHOD.md) · [Verification](verification.json) · [Raw data](data/)

Read each case's `order` array in layout order 1–3. **A** is the current production catalogue. **D** is the original pressure-informed acquisition and bounded reflow. **E** is the production acquisition followed by selective reflow. In the inventory and intervention galleries, D starts with A's possessions. The three prescribed stress cases also use shared possessions.

## Decision

**E recovers most of D's contact and frontage improvements with a small fraction of the additional work.** Its median paired overhead over A is 16.5%. It avoids 90.9% of D's additional tower time. The strongest result is the removal of conspicuous contacts. The more difficult problems are isolated seats, the organization of the whole room and the relationships between different activities.

**Recommendation subject to blind review.** Advance E as the candidate for a small production integration if the review confirms that its repairs improve the appearance of rooms and floors. Keep the current catalogue as the default until that decision. A production implementation should expose the room-local catalogue to an optional finishing pass through an explicit interface, preserve the existing random draw order and test real New Game startup and play. The experiment's scoped instrumentation belongs in the research harness.

A single additional safeguard is worth testing before adoption. When a candidate creates a new narrow route in a room with several protected positions, reject it if the detour or the number of new cuts rises sharply. The current pass can exchange better frontage for a worse route. No such safeguard was added to this run.

![Distribution of contact rates, table access, new bottlenecks and generation times across seeds](tower-distributions.png)

Each dot represents one tower. These plots use ordinary acquisition. The vertical marks are medians. The ten towers are the architectural draws. Rooms within one tower share geometry and activity allocation.

## What survives with identical possessions

The primary cohort has 2,098 rooms across 100 floors, including 1,374 furnished rooms. A and E have exactly 6,618 objects occupying 13,704 of 99,146 interior cells. D normally acquires 6,723 objects occupying 13,723 cells. The fixed comparison starts each method with the same 6,618 objects, dimensions, identities and assemblies. This is the more direct test of the value of a second look.

| Measure | A | Fixed D | E | D improvement retained |
| --- | ---: | ---: | ---: | ---: |
| Large contacts out of 391 possible pairs | 55 | 12 | 9 | 107% |
| Rooms with large contact out of 232 eligible | 49 | 12 | 8 | 111% |
| Unrelated contacts | 410 | 149 | 175 | 90% |
| Parallel touching long tables | 8 | 3 | 1 | 140% |
| Usable table perimeter | 81.6% | 89.9% | 89.1% | 91% |
| Usable bed perimeter | 78.1% | 87.1% | 88.4% | 114% |
| Opposing-edge imbalance in tiles | 2.11 | 1.26 | 1.62 | 58% |
| Crowded rooms with unused space | 208 | 127 | 160 | 59% |
| Comfortable standing positions | 10,631 | 12,411 | 11,812 | 66% |
| Lost assembly seats | 54 | 41 | 46 | 62% |
| New cuts | 2,376 | 2,132 | 2,223 | 63% |
| Excess route steps | 3,010 | 2,452 | 2,740 | 48% |
| Sum of activity capacities | 5,871 | 6,008 | 5,909 | 28% |

The retention percentages are ratios of improvements from A, calculated before rounding. The [complete comparisons](measurements.md#retention-with-identical-possessions) give the raw data for each measure. A few pairs can swing a percentage considerably. For example, eliminating seven of eight parallel contacts leaves 17 pairs with a one-cell gap versus eleven in A. A narrow aisle can be a useful access strip or a cramped channel. The number of tables spanning nearly the whole room falls only from 50 to 48.

E detected every room with a large contact. It improved 43 of 49, left six unchanged on that measure and introduced none. All ten towers have fewer large contacts than A and better table access. E leaves fewer contacts than fixed D in five towers and ties in four. In seed 20261220 it leaves four versus two. The per-seed numbers are in the [fixed comparison](measurements.md#case-by-case-fixed-comparison).

The broad unrelated measure finds 293 affected rooms, of which 225 receive a flag. E reduces contact in 195 and worsens none. D improves 225 and worsens 17. This is consistent with E's deliberate reluctance to introduce fresh contact. The protection is local to the moved primary. An arrangement that already has an unrelated contact can trade one neighbor for another.

The upper tail matters. E leaves nine touching large pairs in eight rooms. In 6/3/27 the two dining groups fail seat-fit and circulation checks. In 20261220/6/10 the pass moves a table but leaves two large contacts. D clears both. In 20261220/2/30, E clears one of two contacts, gains ten usable edge positions and adds 26 excess route steps. D clears both contacts there and adds 18 steps. These are examples where the remaining objects constrain the move. A better arrangement may require making space with a smaller piece first.

## What selectivity buys

Of 1,374 furnished rooms, 797 pass through without a flag. Another 167 have a flag but retain the original arrangement. E changes 410 rooms, with 468 accepted moves across 787 group visits. Fixed D changes 1,044 rooms and accepts 1,991 moves. E reaches physical checks on 1,596 proposals, against 25,765 in fixed D. The visit budget limits both wasted work and the number of opportunities for collateral changes.

The most common initial reason is poor frontage, with 497 groups in 387 rooms. The 933 initially flagged groups yield 787 visits, including groups flagged after a preceding change. A repaired problem can disappear before its other participant is considered. Of the shortlisted trials, 483 fail the gain threshold, 243 block access, 142 fail chair circulation, 102 lose capacity and two would lose a usable assembly seat. There are also 4,992 early contact exclusions and 4,515 seat-mask exclusions. These screens operate before the expensive checks.

The net effect per commit is about 1.21 recovered table-edge positions for E and 0.31 for fixed D. The corresponding figures for unrelated contacts removed are 0.50 and 0.13. E spends its moves on problems with visible consequences. In 802 of 1,351 furnished rooms with D trials, the larger search budget produces no advantage over E on any of eight tracked contact, access, route and capacity outcomes. This screen leaves room for a subjective preference for a different layout.

## Circulation and functional utility

Every audited room preserves ordinary connectivity across all bare cells. All E commits preserve the eight-component capacity vector and each previously usable assembly seat. The initial acquisition can nevertheless leave a seat without a bare approach. E flags all 34 rooms with such losses but recovers seats in only eight of them. Fixed D recovers seats in 13. A fixed dining arrangement may have no feasible new position with its exact chair offsets. A later object may also have blocked a chair that could be recovered by moving that object instead.

E improves 111 rooms on new cuts and worsens 71. It introduces cuts in 20 previously unaffected rooms. Fixed D introduces cuts in 70. The aggregate extra route length improves under both passes, yet fixed D gains more. E retains more graph cycles than fixed D, with 49,778 versus 49,360 and 50,700 in production. About 91.4% of bare floor remains in a clear 2×2 square, compared with 92.0% for A. The median largest wide component remains 32 tiles. These are movement proxies. A guarded approach, sightline or escape around a table can matter more than the average path.

The capacity gains are modest. With fixed possessions, E gains 15 dining seats and 14 reading seats, compared with 27 and 81 for D. E realizes four additional requested room-uses versus 28 for fixed D. D can produce incidental affordances by moving furniture that already has comfortable access. E rarely revisits those layouts. A change that preserves capacity can still reduce working edge, as at 6/2/22 where E clears a large contact but leaves seven of fourteen usable positions instead of eleven.

The ordinary comparison combines acquisition and rearrangement. D reaches 6,089 total capacity with 636 assemblies versus 5,909 and 616 in E. E retains 83% of D's table-edge improvement and 97% of its reduction in unrelated contacts, but just 17% of its total capacity increase. It retains 32% of the reduction in lost assembly seats. Pressure during acquisition can influence how many seats are obtained and which ones retain access. A post-pass cannot compensate by buying more furniture.

The [route check](verification.json) reproduces the reserved-landing exception from the first study. In seed 109, floor 9, room 3, A offers two eating opportunities and one resting opportunity at (26, 25). Their only bare approach is the exit at (27, 25), reserved by the route planner. All three opportunities are valid under the game's physical tests. E relocates the group and the exception disappears. No unreachable E or D opportunities appeared in the primary, fresh or replicated floor probes. This observation does not establish that the landing problem is solved. The rule remains unchanged and future seeds may reproduce it.

## Beds, variety and density

E preserves all 15 original unambiguous bedside pairs and all 74 supported bed heads. It brings 77 additional bed heads to walls. Fixed D gains more wall support, ending at 276, but breaks seven of the original bedside pairs and creates 60 new ones. E creates no additional unambiguous pairs. The conservative freeze protects an existing relationship and limits the ability to discover a new one. A bedroom assembly or a general rule for enclosing a recognizable functional area belongs in a separate experiment.

The measured position diversity changes little under E. The 1,374 furnished rooms contain 1,364 distinct relative motifs in A, 1,358 in E and 1,323 in fixed D. The most common motif appears twice in A and E and six times in fixed D. Exact centering of large tables rises from one to seven under E and to fourteen with fixed D. Occupied masks with at least one axis of reflection rise from 90 to 114 under E. These counts include simple rooms, and symmetry alone is neither a success nor a failure.

The independent redraws give A and E 99 rooms with three distinct layouts, compared with 98 for normal D. All three produce 96 rooms with three distinct inventories. The eight identical-inventory pairs are too few to draw strong conclusions about repeatability. The fixed comparison and the full-floor gallery help distinguish diversity of arrangements from diversity of possessions.

The density disparity remains. A and E have 724 empty rooms, including 592 without assigned intensity, and 163 further rooms with positive coverage at or below 5%. At the other extreme, 93 rooms have at least 40% coverage. Only six of 121 rooms above 110 tiles are empty, versus 419 of 704 in the smallest area band. Reflow cannot affect those distributions. A separate study should measure allocation, initial STOP and feasibility before choosing a density policy. A room left empty by design can be an asset.

## Illustrated cases

The selected examples below are explanatory. The anonymous room and floor samples use control inputs alone. The intervention gallery intentionally includes counterexamples and is unsuitable for estimating prevalence.

### Two dining groups

**S6-C36850** starts with two 2×6 tables, each with two attached chairs. E chooses the first group, moves it one tile right and two tiles up and stops. All 32 perimeter positions are usable, up from 20. D reaches the same arrangement. The production acquisition mechanism did not generate this fixture. It was built to put the rigid-seat rule under pressure. [Move record](dining.json)

![Two adjoining dining groups, followed by the two rearrangements](dining.png)

The original two-table and crowded-end challenges, **S6-5C07D3** and **S6-038F6B**, both reach full edge access with a single E move. In the dormitory, E removes the large contact while retaining seven objects and capacity eight. The sparse hall retains its initial arrangement.

### Repair in an ordinary room

**X6-A8C02D**, seed 131, floor 6, room 24. The short worktable is pressed against a cupboard and the long table. Moving just the short table into the lower part of the room clears both relationships, exposes all 26 usable edge positions and keeps zero new cuts. D also separates the tables and moves other furniture. The different locations leave different routes through the room. [Move record](tables.json)

![An ordinary room before and after moving one short table](tables.png)

### A new bottleneck

Seed 20261220, floor 4, room 28. E moves the smaller table toward the upper entrance. Table access rises from 11 of 18 to all 18, but new cuts rise from five to thirteen and there are fourteen extra route steps. Fixed D leaves one cut and fourteen usable edge positions. This is the largest increase in new cuts under E. The move wins on local geometry while constraining circulation between protected positions. [Move record](bottleneck.json)

![A small table relocates near an entrance and restricts the route](bottleneck.png)

### A flagged room kept intact

**X6-451729**, seed 53, floor 8, room 3. A long dining group sits against the upper wall. E flags its frontage, imbalance and restricted seating. The proposed alternatives fail contact, seat and access checks. D moves several objects and recovers seven more edge positions. E leaves the original room intact. [Move record](retained.json)

![A retained dining room and the alternative after full reflow](retained.png)

The irregular examples reinforce the difference. In the pillar room E improves table access from 25 to 26 of 28 and eliminates all seven new cuts. In the six-opening room it gains one usable edge position at the expense of three extra new cuts. In the L-shaped parlor it leaves 17 cuts versus 18 originally. The banquet retains two inaccessible assembly seats. These single draws illustrate limits of the local search.

## Cost and scaling

| Generation cost | A | D | E |
| --- | ---: | ---: | ---: |
| Median complete tower | 1.779 s | 4.996 s | 1.993 s |
| Worst tower | 1.988 s | 5.626 s | 2.380 s |
| Median room | 2.84 ms | 8.81 ms | 3.36 ms |
| Room p95 | 24.41 ms | 88.28 ms | 30.65 ms |
| Median process peak RSS | 61.27 MiB | 62.84 MiB | 62.76 MiB |

The difference between the median tower times is 0.213 s for E over A. The median of the ten paired relative costs is 16.5%, with a range of 8.2–19.7%. The separate reflow clocks total 2.426 s for E and 26.647 s for fixed D. E therefore uses 9.1% of the fixed D pass time. These are current furnished-generation timings on the same machine and exclude population, independent evaluation and rendering.

E reuses 786 partitions and builds none on the primary pass. Fixed D builds 3,553 and reuses 418. E scores 20,459 primary candidates and validates 1,596 proposals, with 988 detailed assessments. Ranking and neighbor pressure consume 51.2% of E's pass time, assessment 21.5%, legality 14.3% and diagnosis 9.8%. The remaining time is bookkeeping. Empty rooms take a median of seven microseconds in reflow and unflagged furnished rooms 87 microseconds.

Rooms above 110 tiles take a median 4 ms of E reflow. Rooms with at least 17 objects take 8.87 ms. The costliest E pass, 83/5/11, takes 51.2 ms on 27 items. It rejects seven opportunities for capacity loss, makes no move and spends the whole visit budget. This suggests that room complexity and failed assessments can matter more than floor area alone. In the 21×21 probe with 22 objects covering 47 cells under each policy, median total room times are 207 ms, 761 ms and 225 ms. In the 11×11 dense probe E's traced peak is 619 KiB versus 521 KiB for A and 1,805 KiB for D. D acquired more objects there. The one-room catalogue capture limits its lifetime, although E retains some geometry longer and increases the whole-process peak by about 1.5 MiB over A.

The three independent fresh towers also show fewer large contacts and more usable edge in E than A. They contain 685 rooms. The aggregate large contact count falls from 18 to three, compared with two for normal D. E takes 1.86–2.18 s and A 1.68–1.85 s. This is a small generalization check. There is no separate fixed D run on these fresh seeds.

## Implications for production

The practical implementation needs a room-scoped finishing hook, an explicit separation between reusable geometry and mutable exclusions, and a group transaction that validates the final layout. The research code reuses the existing pressure function, field calculation, physical inspection and assessment. Its main new work is diagnosis, masking and the shortlisted transaction. The game should continue to store compact physical records. There is no need for a persistent reflow history.

The largest possible simplification is to focus only on contact and lost frontage. That might reduce work further but would also omit some open-space and seat repairs. A more useful next check is whether a small route veto avoids the conspicuous adverse examples. Ranking is the largest remaining expense. Profiling suggests caching the directional masks of adjacent pieces or using a cheaper first ranking before pressure evaluation. The current budget already meets the timing target, so these changes need a reason grounded in player experience.

The evidence supports a cheap repair pass for individual problems. The broad benefits of D in distributed space, incidental activity and bed placement remain distinct. The human review should decide whether those differences outweigh the cost and greater number of changed rooms. No production policy was selected by the benchmark alone.
