# Household Lab — experiment 1

*Living household · initial research branch · December 2026*

Can six people with four needs produce recognizable daily life on a furnished floor of Bob's castle? This experiment runs independently of the playable game, without a burglar, combat, occupations, schedules or portable objects. It uses the current production furnishing algorithm and preserves its original layouts. The broader design lives in [Inhabitants and motivations](inhabitants-and-motivations.md), [A household worth burgling](household.md) and [From intended activities to a living household](activity-furnishing.md).

## Run and watch

From the repository root, with the existing development environment:

```sh
venv/bin/python household_lab.py
venv/bin/python household_lab.py --seed 42 --floor 8 --population 6
venv/bin/python household_lab.py --headless --seed 42 --floor 8 --population 6 --duration 10000
venv/bin/python household_lab.py --headless --seed 42 --floor 8 --duration 10000 --json /tmp/household.json
```

**Start with seed 42, floor 8.** It has eight measured rooms, 36 furnishings, 390 clear cells and usable options for every furnishing-related activity in this trial. At first the people spread across the floor and travel to their chosen destinations. Watch the first hundred movement units at 5 or 20 units per second, then accelerate and see what happens over a much longer interval. Seed 42 floor 10 is a compact counterexample with no reading opportunity. Seed 78 floor 1 tests a much larger environment.

The viewer starts paused. Each human uses the bundled player artwork with an individual color, and the inspector uses the same color and name. The floor uses the production terrain painting, room material choices and furniture pose artwork. The selected path is drawn in gold.

| Control | Action |
| --- | --- |
| Space / Play | Pause or resume |
| Right / Step | Pause and execute one ready inhabitant's event (time may stay the same when several are ready) |
| − / + | Requested movement units per wall-clock second (1, 5, 20, 100, 500, 2000) |
| R / Restart | Pause and regenerate the same seed, floor and population |
| Seed field, Enter / Go | Choose a decimal 32-bit seed and regenerate |
| Page Up/Down or floor −/+ | Select the preceding or following story |
| Wheel, right/middle drag, F / Fit | Zoom around the pointer, pan, fit the floor |
| Click a resident or sidebar row, Tab | Inspect an individual |
| P / Path | Show or hide the selected resident's route and destination |

The inspector shows current needs, personal accumulation rates and weights, action status, ready time, destination and actual most recent decision. The ranked alternatives represent the best available reachable option per activity plus idle, with the chosen utility and travel distance retained at decision time. They are historical scores even as the person's needs change. The recent log shows selections, arrivals, completions and abandonments. The UI uses a bounded number of actor events per display update so accelerated playback can slow on a large floor without blocking the viewer indefinitely.

Reproduce a frame in a headless SDL environment:

```sh
SDL_VIDEO_DRIVER=dummy SDL_VIDEODRIVER=dummy venv/bin/python household_lab.py \
    --seed 42 --floor 8 --at 70 --screenshot /tmp/household.png
```

[Captured frame at movement unit 70](../experiments/household-1/seed-42-floor-8-at-70.png)

## The model

### The floor and its opportunities

Generate the actual ten-story geometry using the ordinary seed stream, then furnish only the selected story through `analyze_floor` and `furnish_floor`. The ground-floor exterior approach is included. Each room's intended activity vector remains the planner's record. `assess_activities` independently supplies its usable physical positions, seating associations and capacities. The actual 8-activity catalogue includes cooking, eating, reading, writing, sleeping, bathing, lounging and storage. This experiment maps a subset to the needs of humans. We never designate a room or repair its inventory to meet the population's needs.

| Activity | Candidate position and physical source |
| --- | --- |
| Eat | Realized dining chair at a worktable |
| Rest | Reachable chair (quality .7), settee or armchair interaction position (quality 1) |
| Sleep | Realized bed access position, with the assessor's bed capacity |
| Read | Accessible reading chair associated with a bookcase (quality 1) or standing at its working face (quality .65) |
| Company | Clear tile within Manhattan distance 2 in the same room as a currently stationary inhabitant |

Meals and books are abstracted. Beds, armchairs and settees use their standing approach positions as proxies for lying or sitting. Chairs are explicit exceptional seated endpoints, entered from an adjacent ordinary clear tile and exited cardinally. Every furniture footprint remains blocked for ordinary travel, even when nobody is using it. Normal movement through walkable floor and door positions allows eight directions at equal action cost as player movement does. Characters never transit a chair as part of a route. Reservations apply to a concrete destination and to furnishing capacity. One physical furnishing is identified by its room ID and offering ID, even if it has multiple approach tiles. Two people can use a large table at different chairs. A chair serving more than one activity still admits one person. An open approach position may become blocked by a moving resident. There is no cross-floor travel or individualized knowledge of the floor yet.

### Time, needs and actions

A movement takes 100 integer ticks. A priority queue holds `(ready tick, inhabitant ID)` for each actor. At an event, advance the shared clock and evolve all needs and time-weighted metrics over the elapsed interval. Execute one eligible actor's action, then schedule that actor at the end of its duration. Ties use actor ID order. Positions change at the beginning of a movement action and the ensuing 100 ticks count as travel at the new location. During a stationary activity, the actor occupies its interaction position until ready again. All activity effects accrue over the action's duration, including partial durations at the headless endpoint.

The six inhabitants start at distinct seeded positions sampled without replacement from clear room interiors. Ada, Basil, Celia, Dorian, Edith and Felix each start with four need magnitudes sampled uniformly from .12 to .78, accumulation rates varied uniformly by ±20% around the base values and weights uniformly in [.8, 1.2]. The initial random stream is NumPy `SeedSequence([seed, floor, 0x484F5553])`. There is no random draw during decision-making or visualization. The names and colors are stable by identity. Internally needs use integer millionths, exposed as values in [0, 1]. This avoids floating-point drift in the needs when an interactive frame splits an elapsed interval. Time-integral metrics use piecewise linear integration, including the part of the interval after a need reaches either boundary. A severe need is at least .8. Need rates continue during travel, idle and every activity.

The initial base growth per 100 ticks is .003 hunger, .002 fatigue, .0035 boredom and .0025 loneliness. Occupying a tile within two Manhattan steps of someone in the same room also supplies passive loneliness relief of .0015 per 100 ticks, irrespective of current action. Proximity is calculated from actual positions at each elapsed interval. This experiment treats accessible company as available without negotiation or perception. The active Company activity supplies its matrix relief only while another resident is actually in proximity.

| Activity | Duration (ticks) | Nominal total hunger relief | Fatigue | Boredom | Loneliness |
| --- | ---: | ---: | ---: | ---: | ---: |
| Eat | 900 | .80 | .04 | .04 | 0 |
| Rest | 1800 | 0 | .48 | .15 | 0 |
| Sleep | 3200 | 0 | .90 | .08 | 0 |
| Read | 1500 | 0 | .12 | .75 | 0 |
| Company | 1200 | 0 | 0 | .32 | .75 |

Nominal relief is divided by the duration, multiplied by opportunity quality and rounded into millionths per tick. Net rates additionally include the person's continuing growth. The durations and weights are experimental assumptions. They have no effect on the production turn engine.

### Decisions and commitment

When the actor is free, compute one breadth-first distance field on the ordinary movement graph excluding other residents' occupied tiles. Seated opportunities use the shortest reachable cardinal approach plus one step onto the chair. The candidates are only physically afforded activity positions and nearby-to-others Company destinations. Exclude reserved positions, occupied positions and already-filled furnishing capacities. Consider the rest with the common greedy utility:

```text
utility = sum(need[i] × weight[i] × min(need[i], nominal_relief[i] × quality))
          − .012 × travel_steps
```

The minimum caps anticipated benefit by today's need. The current model deliberately scores total relief with a linear journey penalty, without predicting need growth during the journey or comparing relief per elapsed activity time. A 300-tick idle action has fixed utility .10, and wins an exact utility tie. For each activity keep its highest-scoring feasible position, then choose the greatest score with stable iteration-order ties. Repeated equivalent chairs therefore confer no extra lottery weight. There is no random wandering or schedule. A person who idles on a chair still occupies it.

Maintain the selected destination throughout the journey and the activity. Reserving the spot and compatible furnishing capacity at selection reduces competition from two agents seeking one seat. Recompute a route to the same destination only if the next step is blocked. If no route exists, wait one movement duration and retry up to three times. Also abandon travel if elapsed time exceeds twice the initial route plus ten movement steps. Both are bounded recovery from path contention. Social targets are snapshots of another person's location, not a continually moving pursuit target. A company-seeker checks proximity to the target at arrival and abandons if the target has left. During Company, satisfaction follows actual proximity, even if the nominal companion leaves and another is present. Completion counts describe reaching the end of an action, including Company actions which lost some of their effect. There is no forced mutual conversation, no occupancy reservation of the companion, and no explicit social relationship.

The main limitations of this abstraction are the physical approach proxy for some furniture, universal knowledge of available places, deterministic greediness and coarse commitment. These are appropriate starting hypotheses to review before increasing complexity. Missing or inaccessible opportunities and unsatisfied needs are measured rather than repaired.

## Initial measurement

The three complete runs used the same parameters, six inhabitants and 1,000,000 ticks (10,000 movement units). A short additional run on the demonstration floor gives the initial transient. There were no coefficient changes after observing the outcomes. During verification we added bounded travel recovery and corrected the adjacent-chair approach rule. The retained reports were generated after these mechanical fixes. The final demonstration run reproduced the identical fingerprint on repetition. The numerical reports record population, revisions, exact per-inhabitant needs and actions, per-room intentions and realized capacities, room dwell and visit counts, furnishing utilization, recent events, and a tile-entry traffic histogram. The latter counts initial placement and movement arrivals, including seated endpoints. Room 0 in the actor metrics denotes time in an opening or otherwise outside a room's owned interior. The candidate-position count includes alternative approaches and shared uses, so it is not itself simultaneous capacity. Unavailable and unreachable option counts accumulate per decision, and count evaluated positions rather than unique objects.

| Seed / floor | Rooms | Eat / Rest / Sleep / Read candidate positions | Idle % | Travel % | Company proximity % | Most used room (% of person-time) |
| --- | ---: | --- | ---: | ---: | ---: | --- |
| 42 / 8 | 8 | 8 / 14 / 3 / 11 | 72.0 | 1.8 | 98.8 | room 1 (99.4%) |
| 42 / 10 | 3 | 5 / 7 / 5 / 0 | 70.0 | 2.2 | 93.5 | room 2 (99.9%) |
| 78 / 1 | 41 | 33 / 56 / 24 / 42 | 70.3 | 2.0 | 89.7 | room 7 (65.1%), room 5 (33.3%) |

All percentages use elapsed person-time, with proximity counted whenever another person occupies a nearby same-room tile. The dominant room is chosen retrospectively from actual dwell time. On seed 42 floor 8 the first 100 units instead involved 20.3% travel, 24.3% idle, 18.0% rest, 22.0% active Company and 5.3% sleep. The initial motion visibly settles into a much more stationary pattern.

| Seed / floor | Completed Eat / Rest / Sleep / Read / Company | Abandonments | Blocked moves / failed routes | Mean needs H/F/B/L |
| --- | --- | ---: | --- | --- |
| 42 / 8 | 503 / 293 / 1 / 2 / 492 | 9 | 2 / 1 | .159 / .154 / .190 / .048 |
| 42 / 10 | 483 / 327 / 0 / 0 / 540 | 2 | 2 / 0 | .162 / .149 / .192 / .048 |
| 78 / 1 | 561 / 304 / 4 / 3 / 491 | 3 | 0 / 0 | .153 / .141 / .162 / .076 |

All 14 abandonments involved Company journeys. Moving social targets are a likely contributor, and failed route searches were rare. Some activities were still in progress at the endpoint. Across the long runs no severe fatigue or boredom time occurred. Severe hunger was .016% of person-time on floor 8 and .057% on seed 78 floor 1. Severe loneliness on seed 78 floor 1 was .048%. The summit had no reading opportunity, but its other activities relieved boredom. The reports also show that a bed's presence alone rarely led to sleep.

The three initially parallel headless runs took 21.3, 14.8 and 65.8 seconds for 16,742, 16,649 and 16,639 actor events respectively (generation excluded). They competed for CPU time. A second demonstration run took 20.8 seconds during concurrent headless measurements and reproduced fingerprint `a6902deac0c34935ecda14aaed7b556d1e8535754ec868169f930a88eeff2f52`. These are wall-time observations on the development machine, not a controlled benchmark. We use an ordinary breadth-first route field per decision without an availability-field optimization. Large floors and repeated idle decisions dominate the cost.

Raw reports

- [Seed 42, floor 8, full run](../experiments/household-1/seed-42-floor-8.json)
- [Seed 42, floor 8, first 100 units](../experiments/household-1/seed-42-floor-8-first-100.json)
- [Seed 42, floor 10](../experiments/household-1/seed-42-floor-10.json)
- [Seed 78, floor 1](../experiments/household-1/seed-78-floor-1.json)

## Observations and questions for the next comparison

The model produced coordinated-looking gatherings spontaneously. The floor 8 inhabitants converged on the large table room with a settee. Two clusters formed on the much larger ground floor, accounting for over 98% of its person-time in just two rooms. Social opportunities move with people, so once somebody pauses near a place that offers a meal and a chair, the others have overlapping reasons to stay. In the floor 8 screenshot Ada seeks company with Felix while Basil leaves one interaction and heads toward Edith. The diagnostic score for faraway sleep is low even though the bed is physically accessible.

This is a striking emergent result, but the settled household does little. More than two-thirds of simulated time is idle, and the bulk of all activity occurs in one or two rooms. It resembles a dinner party that never ends. The ability to fulfill needs with a nearby chair, meal and companionship appears to dominate the score, even with many beds and bookcases elsewhere. Several plausible causes deserve separate trials. They are hypotheses under the current model, and no replacement coefficients have been selected:

- Compare the current utility against time-normalized or intermittent-relief formulations. Test why sleep loses to short rests even when a bed is convenient. Compare rates, durations and continued accumulation without seeking a prescribed activity distribution.
- Vary passive proximity relief independently from active Company and its boredom relief. Does purposeful social contact still arise when it competes with reading? Do people form and leave groups?
- Inspect idle behavior and the idle threshold. Would inexpensive exploratory movement, weaker commitment to a position after finishing, or anticipation of future needs make people use more of the building? Compare against idle as it is now.
- Study distance penalty and the benefit of a spatially coherent mixed neighborhood versus easy confinement to a single room. Measure room dwell and distinct visits alongside needs. Keep genuinely missing opportunities in the cohort.
- Observe how much meaningful activity happens over a burglar's plausible visit of tens of moves, as distinct from the long-run average. Look for understandable departures and valuable vacant spaces before introducing jobs or portable objects.

## Files and verification

- `household_lab.py` launches either mode with the same core.
- `src/household/environment.py` adapts the production floor and affordances and supplies ordinary routing.
- `src/household/decision.py` contains the utility matrix, tunable rate/cost constants, candidate scoring and recorded alternatives.
- `src/household/simulation.py` owns people, the queue, time evolution and action commitment. `metrics.py` and `report.py` measure and summarize the shared simulation.
- `src/household/viewer.py` uses Tower Lab's Canvas and Viewport with the game art and inspector.
- `tests/test_household_lab.py` tests clock duration, exact bounded need evolution, utility, inaccessible and contested positions, furnishing capacity, route abandonment, missing opportunities, production geometry, deterministic chunked replay and interactive SDL controls.

Verification passed all 124 tests in the full existing-plus-experiment suite. After correcting adjacent-chair access, all ten Household Lab tests passed, including the new chair-route regression. Mypy passed on 104 source files. The full headless cohort ran again with the corrected route rule, and the demo matched its final repeat exactly. The SDL software-renderer test exercises drawing, selection, independent simulation advancement, speed, zoom, restart and floor/seed changes. The captured frame was visually inspected.

The experimental implementation and outputs live on `household-lab`. The production game, AI, generation and save format are untouched. The results are a basis for human review of the first model, with further inhabitant behavior explicitly deferred.
