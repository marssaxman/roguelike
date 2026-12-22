# Household Lab — experiment 4

*Individual interests, exercise and spatial curiosity · December 2026*

[Experiment 1](household-lab.md) produced an efficient, mostly stationary household. [Experiment 2](household-lab-experiment-2.md) introduced habituation, which diversified activity and movement but could produce prolonged frustration. [Experiment 3](household-lab-experiment-3.md) showed that finite-difference discomfort substantially improved physiological need satisfaction. The longer-term [inhabitant and motivation design](inhabitants-and-motivations.md) and [creature and enchantment design](creatures-enchantments-and-bobs-revenge.md) envision a shared decision process working with different sets of motivations and capabilities.

This experiment gives the same six humans specific recreational appetites, an optional exercise appetite and an optional memory of visited rooms. It tests whether these mechanisms create recognizable individual behavior and opportunities for burglary.

## Findings

- Specific recreational appetites produce recognizable differences between individuals. On floor 8, Ada devotes 46.2% of her time to reading under strong habit, Basil 22.9% to Company, Celia makes 41 deliberate walks, and Felix spends 48.1% of his time resting. Their ordinary needs stay manageable. The keen readers' recreational appetite is often severely unmet.
- Habituation restricted to recreational relief protects hunger and fatigue, but a specific appetite with strong habituation can still become frustrating. Disabling recreational habituation is particularly promising. In **personalities-nohab** on floor 8 every inhabitant visits all eight rooms, travel occupies 28.7% of person-time, and severe reading falls from 71.87% of active readers' time to 0.096%. The activity histories remain differentiated.
- Exercise alone provides a small additional reason to take an otherwise useful journey. In the three common-profile exercise trials all actual exercise occurs on journeys to other activities. Room coverage scarcely improves.
- Spatial curiosity reaches both formerly neglected western rooms, and substantially expands coverage on the ground floor. Its original .42 strength produces very high travel (40% on floor 8 and 61% on the ground floor), increased contention and, on the ground floor, substantial social deprivation. Much of this travel consists of seeking useful activities in interesting locations.
- Halving curiosity to .21 on floor 8 still reaches all eight rooms per inhabitant, with travel down to 28.4%. The test was an exploratory sensitivity comparison after observing the main cohort. It supports investigating a less intense curiosity drive alongside satisfiable personal appetites.
- A floor can experience widespread visitation over 10,000 units and still offer privacy over a burglar's 25-unit visit. The spatial maps and short windows reveal busy corridors and comparatively sheltered rooms.

**Suggested first comparisons:** `personalities-nohab` and `personalities` on 42/8, then `curiosity-low` and `appetites` on that floor. For a larger test of excessive circulation, inspect `curiosity` on 78/1. The nohab personality extension was tested only on the demonstration floor. Ground-floor behavior with its otherwise identical setting remains a question.

## Reproduce and watch

The default command and the earlier `--config` and `--scoring` options retain the legacy modes. The new `--variant` option selects a paired Experiment 4 configuration, defaulting to differentiated urgency and the variant's stated habituation preset.

```sh
venv/bin/python household_lab.py --seed 42 --floor 8 --variant personalities-nohab
venv/bin/python household_lab.py --seed 42 --floor 8 --variant personalities
venv/bin/python household_lab.py --seed 42 --floor 8 --variant curiosity-low
venv/bin/python household_lab.py --seed 78 --floor 1 --variant curiosity
venv/bin/python household_lab.py --seed 42 --floor 10 --variant personalities
```

**V** cycles the experimental variants (including legacy), **H** changes the habituation preset and **U** changes scoring. These switches restart the initial population on the same floor. Selecting a variant sets its specified default habit and urgency scoring. Explicit `--config` or `--scoring` overrides are available, and the viewer displays both actual settings. **N** toggles the selected inhabitant's room-novelty overlay (cool rooms have little novelty, warm rooms have more), with room IDs and novelty when zoom permits. Choose a resident in the list or on the map. Inspect active needs, the indication of absent recreational interests, current marginal urgency, habituation, the actual last decision's destination-activity, exercise, novelty and journey-cost contributions, and the alternatives. During travel the route and its goal remain visible. Resting on couches and sleeping on beds use the existing visual poses.

### Cohort

All 24 principal runs use six inhabitants, the three established seed/floor pairs and 10,000 movement units (1,000,000 ticks). Each uses the same initial physical population and furnished environment across the paired variants. Two uniform-quadratic references and two exploratory sensitivity trials on floor 8 bring the retained cohort to 28 full-length runs. The tests use deterministic trajectories, with no inference about sampling variation across all possible buildings.

| Variant | Motivation vocabulary | Habituation | Exercise | Curiosity | Personal profiles |
| --- | --- | --- | --- | --- | --- |
| reference | Legacy | Strong, all consequences | — | — | — |
| selective | Legacy | Strong, recreational consequences | — | — | — |
| appetites | Specific | Strong, recreational consequences | — | — | Common |
| appetites-nohab | Specific | Disabled | — | — | Common |
| exercise | Specific | Selective strong | Yes | — | Common |
| curiosity | Specific | Selective strong | — | .42 | Common |
| combined | Specific | Selective strong | Yes | .42 | Common |
| personalities | Specific | Selective strong | Yes | Individual | Individual |
| curiosity-low | Specific | Selective strong | — | .21 | Common |
| personalities-nohab | Specific | Disabled | Yes | Individual | Individual |

The first eight are the controlled cohort; the last two are follow-ups. After observing the principal trial, halving curiosity in D tests the influence of the initial spatial reward scale. Disabling F's recreational habituation tests whether individual interests and the spatial mechanisms can provide differentiation with satisfiable appetites. No other coefficients were tuned.

```sh
mkdir -p experiments/household-4
for case in '42 8' '42 10' '78 1'; do
    read -r seed floor <<< "$case"
    for variant in reference selective appetites appetites-nohab exercise curiosity combined personalities; do
        venv/bin/python household_lab.py --headless --seed "$seed" --floor "$floor" \
            --variant "$variant" --scoring urgency --population 6 --duration 10000 \
            --json "experiments/household-4/seed-$seed-floor-$floor-$variant-urgency.json"
    done
done
for variant in appetites personalities; do
    venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
        --variant "$variant" --scoring uniform --duration 10000 \
        --json "experiments/household-4/seed-42-floor-8-$variant-uniform.json"
done
for variant in curiosity-low personalities-nohab; do
    venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
        --variant "$variant" --scoring urgency --duration 10000 \
        --json "experiments/household-4/seed-42-floor-8-$variant-urgency.json"
done
venv/bin/python tools/compare_household_interests.py
```

[Population comparison CSV](../experiments/household-4/comparison.csv) · [Individual CSV](../experiments/household-4/individuals.csv) · [Room and burglary-window diagnostics](../experiments/household-4/spatial-diagnostics.json) · [Raw reports and plots](../experiments/household-4/)

## Representation and parameters

### Active motivations and selective relief

An inhabitant retains fixed-size arrays of levels in integer millionths, accumulation rates, individual weights and a Boolean presence tuple. The legacy vocabulary has four slots. The specific vocabulary extends those slots with Reading, Comfort and Exercise, retires Boredom, and uses the former Loneliness slot for Social. The latter is a single appetite for social connection, satisfied by active Company and the existing passive proximity relief. Neither reading nor relaxation supplies social relief. A satisfied active motive can grow again. An absent motive has a false presence entry, zero level, growth and weight, and contributes no satisfaction or utility. Reports omit absence from per-need statistics; selection histories and trace arrays retain the indexed positions with an explicit presence mask. There is no species distinction or new capability restriction. A human without a reading appetite can still use a bookcase as a destination activity for other benefits.

The seven-slot order is Hunger, Fatigue, Boredom (retired), Social, Reading, Comfort, Exercise. All physiological samples (initial levels, growth, weights and positions) are identical to the legacy population. In all common-profile specific runs, the social initial magnitude uses the person's original loneliness sample. The additional initial magnitudes are sampled on the same [.12,.78] interval using a separate seeded stream `SeedSequence([seed, floor, 0x4D4F5449])`. The new appetite rates and weights receive independent uniform [.8,1.2] multipliers using that stream, rounded as in the legacy model. The stream draws values even for absent appetites to preserve pairing when enabling optional mechanisms. B and A2 differ in the vocabulary and sampled recreational parameters; B/C/D/E share their specific vocabulary, initial recreational samples and settings where applicable.

Activity durations, furnishing quality, availability, passive proximity, navigation and the clock follow Experiments 1–3. The gross nominal matrix for the specific vocabulary is:

| Action | Duration in units | Hunger | Fatigue | Social | Reading | Comfort |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Eat | 9 | .80 | .04 | 0 | 0 | 0 |
| Rest | 18 | 0 | .48 | 0 | 0 | .50 |
| Sleep | 32 | 0 | .90 | 0 | 0 | 0 |
| Read | 15 | 0 | .12 | 0 | .75 | 0 |
| Company | 12 | 0 | 0 | .75 | 0 | 0 |
| Walk (arrival pause) | 1 | 0 | 0 | 0 | 0 | 0 |

Comfort reflects the recreational desire to relax in a seat. It continues to grow independently of fatigue. Chairs retain their existing .7 quality and the more comfortable settees and armchairs their 1.0 quality. Reading while standing has quality .65. The previous passive proximity relief of .0015 social per movement unit remains, applied when the motive is present. Company additionally supplies the active relief above, conditional on actual proximity, as in the previous model. There is one social magnitude, so there is no second benefit from a synonymous loneliness motive. Growth may exceed the passive rate, producing recurring interest in active social contact.

The selective control A2 uses the original four needs and satisfaction matrix, with habituation multiplying only the boredom and loneliness effects. The specific selective variants apply the same distinction to the new recreational effects. In the original reference, habituation multiplies every consequence. In A2 and the specific variants, hunger and fatigue relief always have effectiveness 1 before quality and rounding, including fatigue relief from reading. Recreational effects receive the existing strong habituation multiplier (strength .95, rise 20 units, recovery 200 units), predicted over travel and activity as in Experiment 2 and integrated in the same fixed activity-relative blocks. The disabled comparison sets all strengths to zero. Habituation is still observed separately by activity. Eat and Sleep have no recreational effect in B–F, so habituation of these activities has no impact on their specific-vocabulary satisfaction.

The common profile has base appetite growth rates in clock millionths per tick and base weights as follows. Each 100 ticks is an ordinary movement unit.

| Profile | Reading growth/weight | Social growth/weight | Comfort growth/weight | Exercise growth/weight | Curiosity strength |
| --- | --- | --- | --- | --- | ---: |
| Common | 22 / 1 | 25 / 1 | 14 / 1 | 30 / 1 | .42 |
| Ada | 33 / 1.35 | 10 / .65 | 10 / .8 | 12 / .65 | .18 |
| Basil | absent | 42 / 1.45 | 14 / 1 | 22 / .85 | .30 |
| Celia | 11 / .75 | 24 / .95 | absent | 48 / 1.35 | .65 |
| Dorian | 27 / 1.15 | 32 / 1.2 | 14 / 1 | 28 / 1 | .42 |
| Edith | 43 / 1.5 | 16 / .85 | absent | 28 / 1 | .60 |
| Felix | absent | 34 / 1.2 | 27 / 1.4 | 9 / .6 | .12 |

Exercise and curiosity are present only in variants enabling them. The common appetite rates are comparable to legacy need growth (.002–.0035 per movement unit), with a deliberately slower comfort appetite. The profiles change presence, rates and weights through the same matrix rather than assigning actions or rooms. For population sizes larger than six, the experimental profile list repeats in stable identity order.

### Scoring, actual exercise and memory

The principal scoring preset retains the Experiment 3 differentiated curves for hunger (.8n²+2n⁶), fatigue (.9n²+1.25n⁶) and social connection (.25n+.75n²). Reading and Comfort use .8n², and Exercise uses n². Uniform uses n² for every active motive. The original formula remains selectable for legacy reproduction. For each active motive, anticipated destination satisfaction removes the finite difference in discomfort from effective relief, with individual weight and the existing cap. A candidate's total utility is

```text
activity = Σ w_i [D_i(n_i) − D_i(max(0,n_i − effective_relief_i))]
exercise = w_ex [D_ex(n_ex) − D_ex(max(0,n_ex − .035 * steps))]
curiosity = individual_strength * room_novelty(destination_room, current_time)
utility = activity + exercise + curiosity − .012 * steps
idle = .10
```

The common greedy chooser, best candidate per activity, idle tie priority, occupied/reserved positions, capacities, moving-companion checks, blocked-route recovery and ordinary breadth-first routes remain shared across the variants. The score terms use current needs; growth during travel and performance remains omitted from prediction. The exercise motive has no destination satisfaction, and room novelty has no activity relief, so adding them does not count the same satisfaction twice. Finite benefit calculations remain bounded by current outstanding need.

Exercise grows at the person's declared rate while stationary, including idle, blocked waits, and activities. On a successful movement it instead falls at 350 millionths per tick (.035 over a full movement unit), including incidental travel. Actual effects accrue over the existing movement duration, with clamping. A blocked movement attempt provides no relief. Growth of other physiological needs remains unchanged, with no extra movement fatigue. The typical common exercise appetite grows at about .003 per unit, and a dozen moves can relieve as much as .42. At magnitude .6 with weight 1, twelve predicted moves remove .328 of discomfort (against .144 travel cost); further relief is bounded by the remaining appetite. The walking opportunities may carry these benefits alone or they may complement a productive destination activity.

For curiosity, each person keeps a dictionary of last visit ticks, initially containing their starting room. Entering a real interior room, including while passing through to another goal, resets that room's memory. Leaving updates that room's time to the exit tick. Current room novelty is zero throughout occupancy. Openings (room 0) have no curiosity credit. For other rooms, novelty is 1 for unfamiliar places and otherwise `1 − exp(−elapsed / 30000)`, with elapsed in ticks. A rapid return through a doorway therefore recovers very little novelty. The prediction evaluates the destination room at decision time and omits possible intermediate novelty and novelty recovery during the journey. Actual realized curiosity is credited on each real entry, measured using preceding memory and strength, and independent of the reason for travel. There is no separate bonus on completing a destination activity in a room already visited during its journey.

A .42 maximum curiosity contribution can alone pay for a trip of at most about 26 moves while exceeding idle, before comparing productive alternatives. At 100 movement units since the last visit, its contribution is only .119. The .21 sensitivity halves those values. The selected initial scale is thus material relative to the unchanged costs, and on a large floor there are many concurrently valuable rooms. The recovery 300 units is comparable to several ordinary journeys and activities. No persistent room affinity, schedules or full perception system are involved.

A `Walk` candidate uses the same distance field and scoring. The possible destinations are fixed representative interior positions near the geometric center of each room. For each room the lab considers a reachable, unreserved one of its three closest clear positions, in deterministic order. They use the same efficient routes as other opportunities. Exercise allows walking into one's current room as well as other rooms, and curiosity alone considers other rooms. A walk with no movement is excluded. A walk pauses one movement unit on arrival, with no additional relief. The actual movement and entries deliver the entire benefit. For combined variants the label Walk covers deliberate exercise and deliberate visiting; the dominant score contribution distinguishes the apparent purpose in the diagnostics. A useful destination can score highly for curiosity even when the named activity makes little contribution, a consequential result of the additive rule.

## Measurements and visualization

The earlier reports, selection traces, need integration and urgency measures are preserved. The Experiment 4 section records the variant, motive names, original paired population plus initial motivation arrays (id, presence mask, level millionths, growth, weights, curiosity strength), each individual's tile observations, ordered room entries, visits, substantial visits, exploration choices, movement counts, decision score totals, realized exercise reduction, realized curiosity value and proximity encounter starts.

- **Occupancy** sums elapsed person-time on each actual simulation tile, including furniture approach proxies and stationary time. **Traffic** counts actual movement arrivals, excluding initial placement and unsuccessful moves. Both are measured at the existing physical positions used for simulation, so their sums independently reconcile with elapsed time and successful movement. Visual furniture poses are maintained in the interactive viewer.
- Entry traces contain tick, room, journey purpose and whether it was the target room at entry. Room 0 is excluded from room coverage and considered only in elapsed and transition accounting. Initial placement is included in room visits, excluded from actual movement and from the observer's entry-window count. Substantial visits are continuous stays of at least five movement units in a room, including any longer traversals. Target-entry versus passage-entry counts separately identify entries to planned destination rooms. Walk-target entries are deliberate location visits. Ordinary activity journeys account for all other successful movement. This distinction does not assert that every target journey was completed, so the abandonment logs remain necessary.
- Coverage is the fraction of reachable rooms entered by each inhabitant; the comparison verifier confirms all room interiors are statically reachable from the paired initial positions. Per-room and per-individual intervals are calculated between recorded entries. Concentration uses the most-used interior room's person-time share, excluding room 0 from the numerator. The reversal measure counts A→B→A patterns in the sequence of nonzero rooms after collapsing adjacent identical room IDs. Repeated three-transition closed loops (e.g. A→B→C→A) are also counted. Geometry can cause loops even without a lasting behavioral cycle.
- Proximity encounter starts count each pair newly within the existing two-Manhattan-step same-room neighborhood during a positive-duration interval. Simultaneous encounters are observationally symmetric; the combined count counts each pair once. This approximates encountering someone while passing them. It does not assert visibility or awareness.
- For a stationary observer occupying a room, compute the union of all inhabitants' occupied intervals in that room. Its occupied fraction estimates the chance that at a sampled instant the observer would share the room with someone. Gaps in the union provide vacancy durations including the initial and final censored portions. Count entries into actual door tiles from the tile-traffic histogram. In consecutive nonoverlapping 25-, 50- and 100-unit windows, measure the fraction of room interiors with any positive-duration occupancy, and separately the fraction entered by someone during the window. The latter excludes initial placement. These are room-based presence and encounter approximations, independent of line of sight.
- Physiological severe time uses the original threshold .8 and time integration. Individual stats contain only active motivations. The population CSV averages magnitude and severe fraction over inhabitants possessing the relevant motive, with a presence count. A blank means the motive is absent from the population. Raw indexed histories have the presence mask for analysis.

The heat maps render the actual generated production-art floor and furniture footprint, using a common logarithmic intensity scale per measure and floor across the principal variants. Positive occupancy values below one person-movement unit share the lowest displayed color; traffic counts start at one. Uncolored tiles have no recorded use. Actual tile values are retained in the JSON reports. The gallery uses one shared scale per measure across six individuals. The blind gallery randomly permutes identities using seed 404, with a separate key. No names or profile descriptions appear in the blind figure.

[Floor 8 occupancy map](../experiments/household-4/seed-42-floor-8-occupancy.png) · [Floor 8 traffic map](../experiments/household-4/seed-42-floor-8-traffic.png) · [Ground-floor traffic comparison](../experiments/household-4/seed-78-floor-1-traffic.png) · [Curiosity strength sensitivity](../experiments/household-4/curiosity-sensitivity.png)

![Principal trials' actual pedestrian traffic on floor 8](../experiments/household-4/seed-42-floor-8-traffic.png)

[Blind individual gallery](../experiments/household-4/personalities-gallery-blind.png) · [Separate answer key](../experiments/household-4/blind-gallery-key.json) · [Named gallery](../experiments/household-4/personalities-gallery.png)

Allocate time for the blind gallery before revealing the key if you wish to infer personalities from the spatial patterns. The matched floor and paired individual scales support comparison, but an activity history offers additional evidence.

To regenerate plots with the optional plotting environment:

```sh
venv/bin/python -m pip install -r requirements-household-plots.txt
venv/bin/python tools/plot_household_spatial.py
```

The plotting package remains optional for simulation and viewing.

## Controlled results

### Activity and spatial distribution

Idle and travel are percentages of total elapsed person-time, and diversity is mean effective activity types as in Experiment 2 (including Walk starts). Coverage is mean percentage of accessible interior rooms visited per person. Whole-run coverage and short-window presence are distinct measures. Completed activities are shown in Eat / Rest / Sleep / Read / Company / Walk order. The CSV contains additional time shares, repetition, movement and failed journey measures.

| Seed/floor | Variant | Score | Idle / travel % | Effective types | Coverage % | Completions E/R/S/Rd/C/W | Abandonments |
| --- | --- | --- | --- | ---: | ---: | --- | ---: |
| 42/8 | reference | urgency | 37.3 / 13.6 | 4.09 | 75.0 | 393 / 531 / 41 / 438 / 706 / 0 | 34 |
| 42/8 | selective | urgency | 48.9 / 9.6 | 3.54 | 64.6 | 386 / 215 / 1 / 476 / 863 / 0 | 13 |
| 42/8 | appetites | uniform | 27.2 / 17.3 | 3.56 | 75.0 | 310 / 664 / 1 / 981 / 317 / 0 | 24 |
| 42/8 | appetites | urgency | 33.5 / 15.6 | 3.67 | 75.0 | 315 / 599 / 1 / 852 / 343 / 0 | 24 |
| 42/8 | appetites-nohab | urgency | 64.2 / 10.0 | 3.94 | 60.4 | 360 / 273 / 1 / 287 / 253 / 0 | 0 |
| 42/8 | exercise | urgency | 29.8 / 17.8 | 3.69 | 75.0 | 315 / 612 / 1 / 863 / 377 / 0 | 32 |
| 42/8 | curiosity | urgency | 12.6 / 40.0 | 3.89 | 100.0 | 327 / 462 / 0 / 770 / 464 / 13 | 342 |
| 42/8 | combined | urgency | 11.3 / 40.3 | 3.82 | 100.0 | 327 / 471 / 0 / 789 / 478 / 7 | 316 |
| 42/8 | personalities | uniform | 9.9 / 34.7 | 3.16 | 100.0 | 358 / 594 / 0 / 809 / 590 / 64 | 218 |
| 42/8 | personalities | urgency | 12.5 / 35.0 | 3.28 | 100.0 | 347 / 546 / 3 / 726 / 624 / 65 | 228 |
| 42/8 | curiosity-low | urgency | 22.8 / 28.4 | 3.71 | 100.0 | 323 / 504 / 0 / 836 / 391 / 0 | 115 |
| 42/8 | personalities-nohab | urgency | 39.3 / 28.7 | 3.92 | 100.0 | 360 / 324 / 1 / 296 / 463 / 85 | 158 |
| 42/10 | reference | urgency | 34.1 / 6.3 | 2.88 | 72.2 | 475 / 558 / 83 / 0 / 1560 / 0 | 25 |
| 42/10 | selective | urgency | 44.0 / 3.3 | 2.47 | 66.7 | 499 / 423 / 0 / 0 / 1629 / 0 | 9 |
| 42/10 | appetites | urgency | 65.6 / 2.1 | 2.78 | 61.1 | 420 / 688 / 0 / 0 / 267 / 0 | 1 |
| 42/10 | appetites-nohab | urgency | 76.8 / 1.7 | 2.89 | 61.1 | 436 / 344 / 0 / 0 / 234 / 0 | 0 |
| 42/10 | exercise | urgency | 59.1 / 7.8 | 2.90 | 61.1 | 456 / 641 / 1 / 0 / 345 / 0 | 46 |
| 42/10 | curiosity | urgency | 47.5 / 17.0 | 3.41 | 100.0 | 360 / 674 / 17 / 0 / 443 / 60 | 81 |
| 42/10 | combined | urgency | 46.2 / 18.7 | 3.43 | 100.0 | 369 / 637 / 13 / 0 / 481 / 66 | 124 |
| 42/10 | personalities | urgency | 43.5 / 16.2 | 3.37 | 100.0 | 393 / 651 / 82 / 0 / 520 / 56 | 57 |
| 78/1 | reference | urgency | 43.5 / 11.0 | 4.28 | 32.1 | 475 / 446 / 76 / 321 / 646 / 0 | 33 |
| 78/1 | selective | urgency | 56.1 / 7.2 | 3.65 | 21.1 | 465 / 214 / 1 / 376 / 689 / 0 | 17 |
| 78/1 | appetites | urgency | 39.1 / 9.7 | 3.73 | 23.2 | 413 / 829 / 0 / 546 / 325 / 0 | 21 |
| 78/1 | appetites-nohab | urgency | 65.2 / 6.8 | 3.90 | 18.7 | 441 / 289 / 0 / 285 / 279 / 0 | 10 |
| 78/1 | exercise | urgency | 39.6 / 11.0 | 3.81 | 23.6 | 424 / 767 / 0 / 498 / 378 / 0 | 38 |
| 78/1 | curiosity | urgency | 3.5 / 60.9 | 5.16 | 99.6 | 268 / 438 / 31 / 362 / 361 / 279 | 673 |
| 78/1 | combined | urgency | 3.4 / 59.5 | 5.16 | 97.2 | 268 / 454 / 39 / 380 / 371 / 285 | 644 |
| 78/1 | personalities | urgency | 5.0 / 50.6 | 3.87 | 89.8 | 306 / 430 / 56 / 555 / 473 / 309 | 443 |

### Severe need time

Percentages use only person-time for inhabitants with that motivation. B/L refers to the old boredom and loneliness. S/R/C/X refers to the new social, reading, comfort and exercise appetites. A dash is absence. Values rounded to one decimal may hide very brief episodes; the CSV and raw reports retain finer precision.

| Seed/floor | Variant | Score | Severe H/F % | Legacy B/L % | Social/Reading/Comfort/Exercise % |
| --- | --- | --- | --- | --- | --- |
| 42/8 | reference | urgency | 0.03 / 0.05 | 1.00 / 0.00 | — / — / — / — |
| 42/8 | selective | urgency | 0.00 / 0.00 | 2.37 / 0.00 | — / — / — / — |
| 42/8 | appetites | uniform | 0.00 / 0.00 | — / — | 0.02 / 36.98 / 20.97 / — |
| 42/8 | appetites | urgency | 0.00 / 0.00 | — / — | 0.00 / 48.33 / 38.36 / — |
| 42/8 | appetites-nohab | urgency | 0.00 / 0.00 | — / — | 0.00 / 0.02 / 0.00 / — |
| 42/8 | exercise | urgency | 0.00 / 0.00 | — / — | 0.00 / 46.77 / 26.94 / 0.00 |
| 42/8 | curiosity | urgency | 0.00 / 0.00 | — / — | 0.32 / 52.16 / 5.33 / — |
| 42/8 | combined | urgency | 0.00 / 0.00 | — / — | 0.31 / 49.79 / 0.46 / 0.00 |
| 42/8 | personalities | uniform | 0.00 / 0.03 | — / — | 1.29 / 71.46 / 23.54 / 0.00 |
| 42/8 | personalities | urgency | 0.00 / 0.00 | — / — | 0.39 / 71.87 / 24.34 / 0.00 |
| 42/8 | curiosity-low | urgency | 0.00 / 0.00 | — / — | 0.16 / 48.95 / 9.34 / — |
| 42/8 | personalities-nohab | urgency | 0.00 / 0.00 | — / — | 0.01 / 0.10 / 0.00 / 0.00 |
| 42/10 | reference | urgency | 0.00 / 0.00 | 95.48 / 0.00 | — / — / — / — |
| 42/10 | selective | urgency | 0.00 / 0.00 | 95.74 / 0.00 | — / — / — / — |
| 42/10 | appetites | urgency | 0.00 / 0.00 | — / — | 0.00 / 98.34 / 6.59 / — |
| 42/10 | appetites-nohab | urgency | 0.00 / 0.00 | — / — | 0.00 / 98.34 / 0.00 / — |
| 42/10 | exercise | urgency | 0.00 / 0.00 | — / — | 0.00 / 98.34 / 0.00 / 0.00 |
| 42/10 | curiosity | urgency | 0.00 / 0.00 | — / — | 0.00 / 98.34 / 18.60 / — |
| 42/10 | combined | urgency | 0.00 / 0.00 | — / — | 0.00 / 98.34 / 10.13 / 0.00 |
| 42/10 | personalities | urgency | 0.00 / 0.00 | — / — | 0.00 / 98.18 / 42.04 / 0.00 |
| 78/1 | reference | urgency | 0.00 / 0.00 | 0.61 / 0.17 | — / — / — / — |
| 78/1 | selective | urgency | 0.00 / 0.00 | 1.17 / 0.17 | — / — / — / — |
| 78/1 | appetites | urgency | 0.00 / 0.00 | — / — | 0.05 / 1.54 / 67.49 / — |
| 78/1 | appetites-nohab | urgency | 0.00 / 0.00 | — / — | 0.05 / 0.01 / 0.00 / — |
| 78/1 | exercise | urgency | 0.00 / 0.00 | — / — | 0.12 / 0.13 / 28.80 / 0.00 |
| 78/1 | curiosity | urgency | 1.50 / 0.00 | — / — | 49.72 / 25.84 / 63.61 / — |
| 78/1 | combined | urgency | 1.34 / 0.00 | — / — | 45.34 / 23.01 / 61.64 / 0.00 |
| 78/1 | personalities | urgency | 1.73 / 0.00 | — / — | 24.81 / 60.97 / 60.90 / 0.00 |

## Interpretation

### 1. Specific appetites and recognizable behavior

On floor 8 the selective control reduces mean fatigue from .395 in reference to .138, increases idle time and returns some of the concentration around convenient meal and rest locations. It establishes that preserving physiological relief alone changes the behavior. Moving from selective to appetites then raises travel from 9.6% to 15.6%, increases room entry events and reduces mean top-room concentration from 62.7% to 33.3%. On the summit the missing reading affordance makes a profound difference. With a specific interest, boredom can no longer be satisfied incidentally by a meal, rest or conversation. The three summit rooms remain mostly quiet in appetites, with 65.6% idle and 2.1% travel. The reading motive remains severe almost continuously because there is no way to satisfy it.

Individual differentiation is especially visible in the personality trial on floor 8. The following values are full-run activity completions, movement arrivals, the share of each person's time in their most occupied room, and severe reading/comfort person-time. Dashes in the severe columns mean the motivation is absent.

| Person | Read | Company | Rest | Walk | Moves | Top room % | Severe reading / comfort % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ada | 308 | 14 | 44 | 0 | 2491 | 25.1 | 95.24 / 0 |
| Basil | 1 | 191 | 96 | 1 | 2943 | 31.8 | — / 0 |
| Celia | 42 | 94 | 46 | 41 | 4192 | 17.5 | .69 / — |
| Dorian | 166 | 90 | 76 | 0 | 4333 | 19.0 | 96.70 / 3.36 |
| Edith | 209 | 71 | 17 | 23 | 4749 | 21.2 | 94.85 / — |
| Felix | 0 | 164 | 267 | 0 | 2117 | 55.9 | — / 94.01 |

Ada's activity pattern is that of a frequent reader with little Company. Basil seeks social interaction much more often. Celia makes the most pure walks and Edith spends even more time travelling than Celia (47.8% versus 42.2%); this is an emergent difference due to Edith's mixed intellectual and exploratory appetites. Felix is the most stationary and spends almost half his time resting. Dorian alternates intellectual and social pursuits.

The divergence is meaningful, but the severe reading time among Ada, Dorian and Edith is unsatisfactory. This is a case of a specific desire creating a recognizable pattern regardless of whether it is actually met. Distinct activity counts alone do not establish a satisfying household.

On the summit, Ada, Dorian and Edith are severely unsatisfied in their reading appetite for 99.56%, 99.13% and 98.89% of their time, respectively. They have no reading completions. Basil and Felix have no reading appetite in their metadata and no reading statistic to depress their satisfaction. Their more achievable interests still evolve and compete normally. The common profile on the specific-appetite summit variants has reading severe for 98.34% of its active person-time. There is no substitution, automatic suppression or creation of opportunities when the environment lacks a bookcase.

### 2. Is additional habituation useful?

For common appetites on floor 8, strong recreational diminution creates 852 completed Reads and 599 Rests with severe Reading and Comfort in 48.33% and 38.36% of active person-time. Without habituation, Reading and Comfort severe fractions fall to .02% and zero, with 287 Reads and 273 Rests. Mean effective types increase from 3.65 to about 3.9, and consecutive repetitions of activity starts decline from 24.2% to 4.0%. Idle rises from 33.5% to 64.2%, and travel falls from 15.6% to 10.0%. This is a real tradeoff between busy activity and the buildup/satiation cycle of interests. Much of the extra activity under strong habituation is repeated attempts.

On the larger ground floor common specific Comfort is severely unsatisfied for 67.49% of time under strong but has no severe time with no habituation. Physical relief continues to satisfy fatigue in all these selective trials. Finite-difference scoring gives benefit to partially satisfying a need, but cannot make insufficient effective relief adequate. Changing the curve from urgency to uniform on floor 8 reduces common severe Reading to 36.98% and Comfort to 20.97%, with travel rising to 17.3%. The F uniform comparison leaves severe Reading nearly unchanged (71.46% versus 71.87%) and Comfort slightly lower (23.54% versus 24.34%). Thus recreational frustration is present under either set of curves.

The follow-up F-without-habituation experiment addresses the problem more directly. With precisely the same individual growth, weight, presence, initial state, exercise and novelty rules, severe Reading falls to .096% and Comfort to zero. Travel falls from 35.0% to 28.7%, and repeated activities from 24.4% to 5.8%. All six residents still visit all eight rooms; 85 completed pure Walks occur compared with 65 under strong habit. Individual differences persist.

| Person | Reads (nohab) | Company (nohab) | Rest (nohab) | Walk (nohab) | Severe reading % |
| --- | ---: | ---: | ---: | ---: | --- |
| Ada | 79 | 14 | 43 | 0 | .133 |
| Basil | 5 | 116 | 49 | 5 | — |
| Celia | 46 | 91 | 57 | 43 | .062 |
| Dorian | 77 | 84 | 49 | 7 | .189 |
| Edith | 89 | 64 | 38 | 30 | 0 |
| Felix | 0 | 94 | 88 | 0 | — |

The nohab variant is a useful candidate for readable daily life. The natural appetites provide enough satiation for activity transitions, and spatial motivations provide independent reasons to leave a room. In this experiment additional all-recreational strong habituation seems excessive for common or keen appetites. Habituation with milder strength, on selected pleasure consequences, and at more realistic durations is still a possible future variable.

### 3. Exercise alone

The exercise-only run on floor 8 increases travel from 15.6% to 17.8%, but coverage remains 75% and rooms 4 and 5 remain unvisited. On the ground floor, travel increases from 9.7% to 11.0%, coverage from 23.2% to 23.6%; the summit shows more movement inside essentially the same portion of the floor, 2.1% to 7.8% travel. No pure Walk is selected in any exercise-only run. All actual exercise comes from travel to other activities. In these cases incidental walking is enough to satisfy the common exercise appetite, so there is little pressure left by the time a walk without a productive goal would become attractive. On floor 8 exercise's mean magnitude is .065 and no severe time occurs; the actual total reduction from movement across the six inhabitants is 149.07 normalized need units. There is no meaningful fatigue penalty for exercising within this trial.

Thus exercise supplies a bounded incentive to prefer more distant otherwise useful opportunities. It does not by itself strongly broaden spatial distribution at these rates, and on the summit some extra movement is within the main room. In variants including both mechanisms, all pure Walk choices in this cohort have curiosity at least as large as exercise in their score breakdown. Being able to go for a walk is still useful for a creature with fewer other productive motives, or for a purpose when novelty has become sufficiently attractive.

### 4. Western rooms and curiosity

The two western rooms on 42/8 are rooms **4** and **5**. Room 4 occupies x=9–15, y=21–31 (77 interior cells), and is reached only through room 5. It contains a worktable with no eligible dining chair and an armchair, with one Rest candidate. Room 5 is three tiles wide (x=17–19, y=21–31; 33 cells), contains two chests and a cupboard, and connects rooms 4 and 6. The presence of storage and a worktable supplies no established personal activity in this abstraction. Room 6 (77 cells) contains desks, a cupboard and two resting chairs, and connects the inner floor to these western rooms. By contrast room 1 offers six eating and eight resting positions, and the eastern bookcase rooms provide reading. All eight room interiors are reachable in the ordinary unoccupied routing graph from every initial inhabitant. From the central representative in room 1, reaching the representative tiles in rooms 4 and 5 costs 33 and 25 moves, respectively; from room 6 the costs are 16 and 8 moves. The armchair's greater quality and distance still compete with much more convenient seats. No preference for either room or change to furnishing was made.

The following visit statistics are pooled across six inhabitants. A target entry is when the resident's plan has that room as destination. A substantial visit lasts at least five units, and can occur while crossing a room. The occupied percentage measures elapsed time during which at least one inhabitant is present.

| Variant (urgency) | R4 entries / substantial | R4 occupied % | R5 entries / target / substantial | R5 occupied % |
| --- | --- | ---: | --- | ---: |
| Reference | 0 / 0 | 0 | 0 / 0 / 0 | 0 |
| Selective | 0 / 0 | 0 | 0 / 0 / 0 | 0 |
| Appetites | 0 / 0 | 0 | 0 / 0 / 0 | 0 |
| Appetites-nohab | 0 / 0 | 0 | 0 / 0 / 0 | 0 |
| Exercise | 0 / 0 | 0 | 0 / 0 / 0 | 0 |
| Curiosity | 210 / 201 | 51.2 | 419 / 8 / 8 | 12.3 |
| Combined | 213 / 205 | 51.3 | 425 / 7 / 7 | 12.4 |
| Personalities | 173 / 169 | 45.8 | 347 / 52 / 52 | 12.6 |
| Curiosity-low | 106 / 106 | 43.8 | 211 / 0 / 0 | 6.2 |
| Personalities-nohab | 152 / 151 | 48.5 | 304 / 64 / 64 | 11.8 |

The neglected armchair room becomes an ordinary part of household circulation, and room 5 mostly acts as an access passage. With low curiosity, nobody enters room 5 as the selected destination, yet everybody eventually visits it on the way to and from the armchair. Its longest vacancy is 301 units, versus 10,000 in the reference. Room 4 receives 106 visits, about half as many as common full-strength curiosity, but it is occupied for 43.8% of elapsed time. The effect depends on the value of other routes and the location of existing activity opportunities. This is the intended distinction between visitation and actual occupation.

At ground-floor scale, reference leaves 19 of 41 room interiors unvisited by everyone, appetites-nohab 23. Full-strength curiosity visits every room across the population (99.6% mean per-person coverage) and combined 97.2% per-person coverage; F visits all rooms collectively with 89.8% mean per-person coverage. The least occupied rooms in F include 41, 35, 23 and 39. These are small unfurnished rooms with no direct local satisfaction affordances. Room 41 (four by four) is adjacent to room 35 and the exterior, and is occupied only .57% of the time, with 13 entries. Room 23 is a small terminal room off 16, occupied 1.09% of the time. Contrast the rooms 3 and 4 in the top part of the floor, which have bookcases and tables and are occupied 53% and 49% of the time in F. A global uniform novelty bonus distributes travel widely, but affordance and geometry still distinguish heavily used rooms from relatively private ones.

### 5. Do exercise and curiosity complement each other?

Combined inherits both benefits with no separate reward for walking aimlessly. On floor 8, curiosity alone produces 40.05% travel and combined 40.30%; both reach all rooms per individual. Common exercise's score total in the exercise-only run is 21.97, falling to 8.26 in combined. Already-expanded circulation often satisfies exercise, reducing its contribution to further decisions. Comfort severe time declines from 5.33% to .46% when exercise is added to curiosity, suggesting a secondary influence on where the inhabitants rest; mean exercise is .024. The selective combined model yields modest complementarity in choices but nearly identical aggregate spatial coverage. On the ground floor combined actually travels slightly less (59.5% versus 60.9%) while preserving almost all of the curiosity coverage. This is consistent with overlapping opportunities for movement satisfaction.

A location reward can dominate the utility even for a nominally useful activity. The high travel cost of curiosity has side effects on other motives by leaving less time to satisfy them. On the ground floor curiosity raises severe social time to 49.72% and severe Comfort to 63.61%; combined remains severely social for 45.34% and Comfort for 61.64%. Hunger is more often severe because of time lost to commitments, particularly long journeys. Curiosity also increases contention: on floor 8 abandonment counts are 24 in appetites, 342 in curiosity, 316 in combined and 228 in F. Blocked moves rise from 85 to 568 and failed route attempts from 29 to 304 when adding curiosity to appetites. Low curiosity reduces these to 115 abandonments, 250 blocked moves and 110 failed route attempts. F-nohab yields 158, 249 and 110 respectively. Many plans involve mobile companions, and the existing arrival proximity condition matters more during frequent journeys.

### 6. Inference of personalities

The blind spatial gallery makes a useful little recognition exercise. The inhabitant with concentrated heavy occupancy in the meal/seat room, and very little southern traffic, seems likely to prefer familiar comforts. A person with many repeated bookcase destinations has an intellectual interest; one with visitation across the less useful western rooms may be more curious. All six F profiles visit every room on this particular floor, so coverage by itself is insufficient to distinguish them. The heat intensity and dwelling patterns offer evidence; the activity-start histories offer much stronger evidence. This is desirable for the longer-term goal that a burglar can form a hypothesis through observing what the household actually does.

A high appetite is not a literal ability or instruction to use one kind of object. At unit 94, Basil, whose reading appetite is absent, selects Read in room 7 once. Its actual anticipated fatigue benefit is only .00094, exercise benefit .00296, curiosity .300, travel penalty .096, net +.208. The utility is dominated by the novel reading room. It seems odd that he chooses to read once arriving given his absence of interest and almost nonexistent fatigue. Because the same candidate supplies a higher marginal benefit than a pure Walk, the current model prefers it and commits to a full reading duration. This reveals a consequence of combining independent journey rewards with destination activity rather than adding an inferred desire to read. The F-nohab variant also yields five Read completions for Basil for these sorts of reasons. Future tests could investigate distinguishing the decision to visit a place from the duration of optional activity there. The current experiment retains the one-journey choice.

### 7. Burglary-scale routines and privacy

The following window statistics are approximate opportunities from the perspective of a burglar who would be sharing the room with an inhabitant. For a typical consecutive 25-, 50- or 100-unit window, the numbers are mean percentages of room interiors with any occupied interval in the window. The entry columns count only actual room entry during that window, so a room inhabited throughout a window without someone entering contributes to occupancy and not entry.

| Seed/floor | Variant | Rooms occupied 25/50/100 % | Rooms entered 25/50/100 % | Door arrivals | Pair encounter starts |
| --- | --- | --- | --- | ---: | ---: |
| 42/8 | reference | 46.2 / 52.5 / 59.2 | 21.2 / 35.6 / 52.2 | 453 | 1032 |
| 42/8 | appetites | 60.1 / 66.6 / 71.1 | 30.1 / 49.9 / 66.0 | 630 | 708 |
| 42/8 | appetites-nohab | 34.8 / 38.2 / 42.8 | 15.4 / 25.4 / 37.5 | 433 | 784 |
| 42/8 | exercise | 61.0 / 68.6 / 72.5 | 33.5 / 54.3 / 67.9 | 682 | 815 |
| 42/8 | curiosity | 88.8 / 96.2 / 99.2 | 72.2 / 90.9 / 98.6 | 1236 | 1237 |
| 42/8 | combined | 88.7 / 96.1 / 99.8 | 72.2 / 90.7 / 98.2 | 1235 | 1272 |
| 42/8 | personalities | 84.7 / 94.4 / 98.4 | 65.7 / 86.1 / 97.1 | 1088 | 1200 |
| 42/8 | curiosity-low | 80.1 / 90.3 / 96.0 | 56.1 / 78.8 / 92.6 | 920 | 968 |
| 42/8 | personalities-nohab | 80.1 / 91.1 / 97.8 | 57.9 / 79.2 / 95.2 | 952 | 1004 |
| 42/10 | reference | 51.2 / 54.5 / 59.7 | 13.2 / 24.8 / 40.7 | 170 | 1450 |
| 42/10 | appetites | 33.5 / 33.7 / 34.0 | 0.1 / 0.2 / 0.3 | 5 | 665 |
| 42/10 | appetites-nohab | 33.5 / 33.7 / 34.0 | 0.1 / 0.2 / 0.3 | 5 | 588 |
| 42/10 | exercise | 33.8 / 34.0 / 34.3 | 0.2 / 0.5 / 1.0 | 7 | 2074 |
| 42/10 | curiosity | 81.8 / 87.3 / 96.7 | 49.2 / 66.7 / 86.3 | 947 | 1579 |
| 42/10 | combined | 83.1 / 89.3 / 97.7 | 53.6 / 70.2 / 88.7 | 1073 | 1833 |
| 42/10 | personalities | 84.2 / 90.7 / 98.0 | 53.7 / 73.8 / 90.0 | 989 | 1745 |
| 78/1 | reference | 10.0 / 12.2 / 14.8 | 4.5 / 8.1 / 12.6 | 616 | 768 |
| 78/1 | appetites | 8.7 / 9.5 / 10.9 | 3.4 / 5.9 / 8.9 | 459 | 777 |
| 78/1 | appetites-nohab | 5.5 / 5.7 / 6.1 | 2.4 / 3.9 / 5.4 | 407 | 963 |
| 78/1 | exercise | 10.0 / 10.9 / 11.9 | 4.3 / 7.5 / 10.9 | 529 | 817 |
| 78/1 | curiosity | 27.5 / 36.7 / 50.1 | 22.7 / 33.9 / 48.3 | 3027 | 1003 |
| 78/1 | combined | 27.3 / 36.7 / 49.8 | 22.5 / 33.9 / 47.8 | 2932 | 982 |
| 78/1 | personalities | 25.5 / 34.7 / 47.5 | 20.2 / 31.2 / 45.4 | 2480 | 899 |

On floor 8 reference, 25-unit windows see occupancy in an average of 3.7 of eight rooms, with entry to 1.7. Under curiosity those averages become 7.1 and 5.8. Virtually every room is occupied at some point during a typical 100-unit window (99.25%). With personalities-nohab, 25-unit occupancy averages 80.09% of rooms and entry 57.94%. Despite the wide long-run coverage there are still appreciable gaps in local occupancy. Room 4 in this trial has median vacancy 61.5 units and p90 145 units (including boundary intervals), and room 5's median vacancy is 22 units, p90 72. A burglar might use the quieter room to wait until an inhabitant emerges and then follow the main route. Observing a few such transitions makes the dead-end armchair room and the passage into it intelligible.

On the ground floor reference, someone enters only 4.54% of rooms in a typical 25-unit window. Full curiosity raises that to 22.66%, or about 9.3 rooms out of 41. In spite of every room receiving a visit over the full run, occupants are still very sparse at ordinary burglary timescales. The F ground-floor room 41 has a maximum vacancy interval of 1961 units, room 35 a gap of 1502, compared with the much busier corridors and upper meal/reading cluster shown in the map. The disparity between the 25-unit entered fraction and the whole-run coverage is essential for assessing quiet rooms.

Pair encounter starts and door traffic also increase with exploration. On floor 8, full curiosity records 1236 actual doorway arrivals and 1237 pair proximity encounter starts, against 453 and 1032 reference. Personalities-nohab has 952 doorway arrivals and 1004 proximity encounters. A busy floor map does not imply sustained company: curiosity often brings inhabitants past one another for brief intervals, especially on the larger floor. The game has no full observer or light/vision model in these trials, so these numbers describe potential exposure rather than detection probability.

### 8. Exploration versus mechanical inspection

With full common curiosity, much of the high travel is **productive in name**: only .60% of actual moves on floor 8 are part of a pure Walk, and yet room use changes completely. Most new visits are to food, reading, rest or Company destinations whose utility is augmented by the spatial term. The most important case is room 4. In its reachable western cul-de-sac, there is one quality-1 armchair. Someone often chooses to rest there with modest fatigue because novelty makes the journey worthwhile. This creates repeated appearances at a place that was never visited before. The name of the action alone would underestimate curiosity's contribution.

The additive bonus is strong. The cohort's sum of selected curiosity contributions on floor 8 is 285.45 in D, compared with the sum of selected activity benefits 429.02 and total travel cost 284.96; the term is consequential. Halving it reduces selected curiosity contributions to 125.27 and total travel cost to 201.35, without eliminating spatial coverage. On the ground floor full curiosity makes inhabitants spend over 60% of time travelling, often leaving recreation and companionship unsatisfied. These are poor physiological/social tradeoffs even if the coverage result is impressive.

A route through rooms 6→5→4 and back through 5 becomes common because of the actual topology. Reversal percentages across the sequence of distinct room interiors are 53.0% in floor 8 reference, 75.4% in selective and 27.6% in curiosity (combined 27.7%, F 29.7%). The new spatial mechanism encourages variation rather than merely increasing immediate backtracking. Still, a few closed sequences recur, such as 6→7→8→6. For example the combined trial has eight such closed sequences for Basil, also four in the reverse orientation beginning in room 7. There is no evidence of a single exactly periodic patrol, but recurrent travel through the same choke points and the very high proportion of travel suggest that novelty alone can turn into a generalized inspection drive. Lower curiosity and no additional recreational habituation appear more promising for a daily-life simulation with opportunities for interruption.

### 9. Which mechanisms are worth retaining?

The strongest findings favor three separable changes: preserve effective physical restoration, adopt individually present recreational appetites, and include a modest spatial motive whose memory updates on actual passage. Exercise provides a useful additional interpretation of journeys and can remain a weak optional motive for further investigation. Strong recreational habituation has undesirable effects on specific appetites at the tested rates and is unnecessary to create differentiated activities in the personality/nohab case. Curiosity at .42 and particularly .65 has a large effective reward relative to the old travel and idle costs. Reduce or differentiate curiosity before considering a wider deployment, and examine its recovery timescale and room-affinity meaning on larger floors. The .21 comparison and personalities-nohab both warrant watching; the latter is a useful experiment in recognizing characters without requiring them to remain dissatisfied.

## Timelines and individual cases

The Experiment 3 timeline tool now handles the specific vocabulary and the active mask, including Exercise and Walk. It continues reading the earlier trace format. The offline plot shows actual needs, weighted marginal discomfort, performed activities and travel goals, habituation (where enabled), actual decision utilities and actual room IDs. The decision ledger prints actual per-need anticipated benefits and the separate exercise/curiosity/travel terms. The plot retains the clear distinction between instantaneous need pressure and the specific anticipated benefit of a candidate. Spatial heat maps show the full-run larger context, and the viewer's novelty overlay makes the selected resident's changing room appeal visible.

The matching initial profiles and actual captured histories provide three contrasting case studies. The 2000-unit traces are optional reproducible shorter replays of the same personalities cohort; the explorer also has a retained full-run trace from the deterministic full-run repeat.

### Ada — the reader

[Strong habituation, 500–1000](../experiments/household-4/Ada-500-1000.png) · [No habituation, 500–1000](../experiments/household-4/Ada-nohab-500-1000.png)

![Ada, strong recreational habituation, units 500–1000](../experiments/household-4/Ada-500-1000.png)

At 532, Ada has hunger .008, fatigue .027 and reading .864. Reading in room 7 scores +.102, including .175 reading benefit and .001 fatigue benefit, .010 novelty, and travel cost .084. She reads, with reading still .842 at completion at 554. Repeating Read is selected for +.107 despite an estimated effectiveness of only .116. By 572, her reading desire is still about .843, and a bookcase in room 8 wins, with reading benefit .103 and novelty .090 against travel cost .084. Although her choices are recognizable intellectual routines, habituation makes each attempt weak. The model supports her individuality while creating the excessive frustration visible across the whole 10,000-unit run.

![Ada, no additional recreational habituation, units 500–1000](../experiments/household-4/Ada-nohab-500-1000.png)

In the matched nohab trajectory, at unit 556 reading .422 motivates a journey to room 3. Activity benefit is .222 (including .207 reading), exercise .002, curiosity .036, travel .156, final utility +.103. She arrives and completes the reading activity at 584 with reading .025. At 668 her reading appetite has recovered to .293 and another Read has utility +.141. By completion at 683 the need is zero. The visible routine now has recognizable periods of satisfaction, rest and other activities. It is a plausible starting point for watching a contented reader's habits.

### Basil — a socially oriented inhabitant

[Basil's timeline, 500–1000](../experiments/household-4/Basil-500-1000.png)

![Basil, units 500–1000](../experiments/household-4/Basil-500-1000.png)

Reading is absent from his panels. At 563 he seeks Felix in room 1 with social .221. The selected Company receives .111 social benefit, .003 exercise benefit and travel cost .012, yielding +.102. At 597 the social magnitude has recovered to .299; Company has +.124 utility and no travel. At 636 a more distant conversation in room 7 scores +.110 (social .126, exercise .034, curiosity .130, minus travel .180). This is a transition that a burglar could potentially learn to anticipate in conjunction with changing company and internal pressure. The interaction is also vulnerable to moving companions, visible in the timeline and journey logs. The single Read observed at time 94 remains the instructive exception discussed above.

### Celia — the explorer

[Celia, 500–1000](../experiments/household-4/Celia-500-1000.png) · [Celia, 1100–1600](../experiments/household-4/Celia-1100-1600.png) · [Whole-run overview](../experiments/household-4/Celia-overview.png)

![Celia's walk to the western passage, units 1100–1600](../experiments/household-4/Celia-1100-1600.png)

At 1224 Celia is in room 2 with hunger .126, fatigue .162 and exercise .224. She selects a deliberate walk to room 5, an otherwise uninteresting storage passage, nineteen steps away. It provides no destination satisfaction, but estimated exercise benefit .0719 plus novelty .2623 minus .228 travel yields +.10618, just ahead of fixed idle .10. A further rest in room 4 has +.09456 and a bookcase in room 7 +.07632. She reaches room 5 at 1243 with exercise zero. After the one-unit arrival pause her exercise has grown to .0044 and she selects the armchair in room 4, which she reaches at 1250. The trace demonstrates both the way exercise and novelty can jointly justify an apparently aimless walk, and how a simple exploratory detour can develop into a recognizable use of a remote comfortable place. No future route or schedule has been committed at either decision.

To regenerate these windows, install the optional plot package as above. Replay any named person on any chosen floor and configuration for a sufficiently long horizon. The trace limits extra storage to the selected inhabitant and records actual state at integration boundaries. The renderer does not feed back into decisions.

```sh
for person in Ada Basil Celia; do
    venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
        --variant personalities --duration 2000 --trace-person "$person" \
        --trace "experiments/household-4/seed-42-floor-8-personalities-$person.trace.json.gz"
    venv/bin/python tools/plot_household_timeline.py \
        --trace "experiments/household-4/seed-42-floor-8-personalities-$person.trace.json.gz" \
        --start 500 --end 1000 --output "/tmp/$person.png" --decisions
done
venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
    --variant personalities-nohab --duration 2000 --trace-person Ada \
    --trace /tmp/Ada-nohab.trace.json.gz
venv/bin/python tools/plot_household_timeline.py --trace /tmp/Ada-nohab.trace.json.gz \
    --start 500 --end 1000 --output /tmp/Ada-nohab.png --decisions
venv/bin/python tools/plot_household_timeline.py \
    --trace experiments/household-4/seed-42-floor-8-personalities-Celia.trace.json.gz \
    --start 1100 --end 1600 --output /tmp/Celia-walk.png --decisions
venv/bin/python household_lab.py --headless --seed 42 --floor 8 \
    --variant personalities --duration 10000 --trace-person Celia \
    --trace /tmp/Celia-full.trace.json.gz --json /tmp/personalities-repeat.json
venv/bin/python tools/plot_household_timeline.py --trace /tmp/Celia-full.trace.json.gz \
    --output /tmp/Celia-overview.png
```

## Limitations and next investigations

The vocabulary is intentionally small. Social connection conflates a passive wish for company and an active social appetite in one measure, with different sources of relief. That prevents accidental double scoring but leaves open the question of independent active conversation and lonely isolation. The new recreation growth rates and weights are hypotheses, and the very high frustration with strong habituation shows how their relation to duration and available relief matters. The summit reading appetite is deliberately unachievable under the current available actions. In the long term an unsatisfied interest may lead to seeking books elsewhere or substituting an activity, subject to the capabilities and environment of the individual.

Movement provides exercise and has its inherited time cost. It has no direct fatigue or injury consequence. Current journey scoring omits prediction of changes to other needs during a journey. Moreover, all destinations have equal potential novelty for a given resident. A large floor with many empty rooms can therefore produce an overpowering renewal of spatial utility. Changing the number and placement of representative walk destinations or defining a longer period of partial rather than complete memory refresh could also change the results. The present experiment uses the simple visit-memory rule explicitly described above. It offers no evidence that exact values generalize to different floor geometries or population densities. A future spatial motive might combine affinity and novelty, but explicit routes, territories and patrols remain deferred.

Occupancy/traffic visualizations and room-based observer statistics are observational and have no utility role. The room metric can overstate encounter potential in a large chamber or understate visibility across an open doorway. Closed-loop counts are descriptive and do not establish exact periodicity. The blind gallery is an informal interpretability aid, without a controlled human recognition study.

Experiment 4 leaves the production game, creature species, equipment, furnishing generation, schedules, obligations and player interactions outside the lab. The next valuable gameplay questions concern whether a resident can be recognized by watching a few of their motions, whether quiet places offer useful hiding opportunities, and which spatial rewards encourage manageable rather than incessant motion. The richer motives provide foundations to test those questions without prescribing routes.

## Verification and retained artifacts

All 28 full-length comparisons reached the requested horizon. The comparison tool verified the same original initial population fingerprint, static room/furnishing evidence, initial physiological levels, growth and weights, reachability of room interiors, individual tile-occupancy accounting, room-entry timeline accounting and physical movement counts. The three Experiment 4 reference runs match **all three archived Experiment 3 fingerprints** for their respective seeds and floors. The direct legacy floor-8 baseline reproduced the Experiment 1 fingerprint, and a direct original-strong run reproduced both Experiment 2 fingerprints. The original Experiment 2 comparison CSV and Experiment 3 comparison CSV, individual CSV and aggregate JSON regenerated byte for byte against the retained reports. Earlier documents and artifacts were left in place.

A separate full, trace-enabled personality replay reproduced all four report fingerprints of the trace-free paired run, including Experiment 4 fingerprint `126c9c52ff8c87b7e992ce2f7a76e3090956f57faddc8573451be5b2a1bfa211`. Its recorded Celia decisions, events and completed integration intervals also matched the shorter retained trace up to its endpoint. The full trace and overview are retained. Simulation wall times ranged from about 32 to 255 seconds in concurrent batches, excluding generation, and reflect shared CPU load. Full timeline capture is optional; the standard report stores compact per-tile histograms, room entry and activity/selection histories. All Experiment 4 artifacts total about 22 MB.

The final standard test run passed 150 tests with Python warnings treated as errors (123 seconds). The new tests cover absent vs satisfied appetites, selective physical/recreational relief, actual incidental/deliberate and failed movement, finite bounded exercise benefit, candidate scoring and pure walks, room novelty and actual memory entry/exit behavior, trace-enabled replay through clock subdivisions, occupancy and traffic consistency, raster orientation and unit conversion, and variant switching plus a novelty-overlay draw without altering the simulation. The existing tests cover legacy habituation and urgency, prior fingerprints, generation, production gameplay and viewer operation. Type checking passed on 115 standard source files, the comparison tool and both plotting tools (optional Matplotlib imports ignored for the last two).

```sh
PYTHONWARNINGS=error ./test.sh
./check.sh
./check.sh tools/compare_household_interests.py
./check.sh --ignore-missing-imports tools/plot_household_spatial.py tools/plot_household_timeline.py
venv/bin/python tools/compare_household_interests.py
venv/bin/python tools/compare_household_habituation.py --output /tmp/household-2-check.csv
cmp /tmp/household-2-check.csv experiments/household-2/comparison.csv
mkdir -p /tmp/household-3-check
cp experiments/household-3/seed-*-floor-*-*.json /tmp/household-3-check/
venv/bin/python tools/compare_household_urgency.py --directory /tmp/household-3-check
cmp /tmp/household-3-check/comparison.csv experiments/household-3/comparison.csv
```

The new implementation is concentrated in the laboratory-specific modules. `src/household/motivation.py` declares presets, presence, specific satisfaction, profile parameters and novelty. `decision.py` calculates the journey and activity benefits inside the existing candidate comparison, and `simulation.py` integrates them through the existing movement and activity events. `spatial.py` observes movement, room entry and tile occupancy. `report.py` appends the Experiment 4 diagnostics and fingerprint only for selected variants. The viewer and optional trace use those same decision-state records. `tools/compare_household_interests.py` verifies the paired reports and computes observation-window, vacancy and individual spatial summaries; `tools/plot_household_spatial.py` and `tools/plot_household_timeline.py` render the retained figures. No gameplay engine, production furnishing algorithm or prior experiment artifact was modified.
