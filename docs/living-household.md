# Living household — Milestone C

The ordinary game now generates peaceful residents alongside its existing monsters
and possessions. Every resident uses `HouseholdAI`, including the domestic cat.
The household is part of the physical castle and advances with the production
actor scheduler. The research implementation remains on `household-lab`.

## Observe the household

```sh
./run.sh --seed 42 --household-demo 8
```

Press N, then Enter. The demonstration starts on the eighth floor with a sampled humanoid from each
of the eight population categories and a cat, space permitting. The residents begin at
their generated positions and choose activities as the player acts.
Point at a creature or use `/` look mode to read its identity and activity. Bump
a peaceful resident to exchange places when both physical steps are legal. A
resident on furniture may require Shift-direction, just as an empty furnishing
does. A blocked exchange spends no turn. The existing monsters are still active,
including in the demonstration. Look mode and the decision inspector spend no
simulation time in ordinary play. The demonstration saves to `household-demo.sav`
and its Continue uses that same slot.

F9 prints each resident's sampled traits, current normalized needs, activity, planned destination,
last selection reason and best alternative scores to the launching terminal. The
scores include relief, exercise, curiosity and travel time. The demo enables this
inspector automatically. Use `--household-debug` with an ordinary run to enable it
there as well. Ordinary inspection shows only visible activity and identity.

For a normal run use `./run.sh --seed 42` as before. Use
`./run.sh --seed 32 --household-floor 1` to enter a selected floor with its
natural population. Like the demo, this enables F9 and uses the separate
development save slot. Press N to generate the selected tower.

C2 generates Bob's six independent household preferences, then plans humanoid
and cat populations using all the realized furnished floors. Staff and
tradespeople are more common below, prestigious and magical visitors above.
There is roughly one humanoid per 115 usable room cells, capped at twelve,
plus a tower-wide allocation of cats. The summit keeps its special content.
Occupations, apparent ancestry, compatible appearances and individual
personalities are separately represented. The profile and population use
independent seeded streams. Generator revision 5 identifies this casting and
placement model.

See [C2 population design and results](living-household-population.md) for the
complete model, example towers, performance and inspection commands.

## Hostility and ordinary activity (C3.1)

Residents retain their ordinary household AI during an engagement. An actor
with a combat component can temporarily pursue a visible hostile target and
then return to its ordinary decisions. Hostility is directional and independent
of the current target. Existing monsters have their prior initial hostility
toward the player. A house cat considers an ordinary rat prey, with automatic
hunting deferred.

Try `./run.sh --seed 42 --hostility-demo 8`. Press N then Enter, wait twice
with the period key to see the off-duty archer start eating, then F8 to toggle
hostility. Wait four turns to see a shot, toggle F8 again and wait once to
see the archer resume eating. F9 displays activity and combat decisions.
See [Hostility as state](hostility.md) for the architecture, controls and
behavioral comparisons.

## The Witness

Security personnel use the same household AI with an ordinary duty motivation.
Witnessed player aggression creates local expiring information, and alarmed
residents may warn nearby inhabitants or seek a guard station. Household
protection includes hostile orcs, trolls, giants, wizards and security
personnel. Orcs and wizards can also pass on accusations. See
[The Witness](witness.md) for the new generation pass, demonstration, alarm
model and results.

## Behavior and tuning

The starting point is `household-lab` at `2b34749`, particularly Experiment 4's
`personalities-nohab` comparison and the `curiosity-low` sensitivity trial. That
comparison reduced severe reading deprivation and retained differentiated histories.
The .21 curiosity sensitivity reached every room on seed 42/floor 8 with much less
travel than .42. The six experimental personalities informed the production
scales. Generator revision 8 samples each trait independently, retaining the
lower curiosity range and the existing choice rules.

### Individual personalities

`Characteristics` declares capabilities and distributions. Each resident's
`Personality` stores realized appetites, curiosity and a single door-closing
preference. `HouseholdAI` tracks changing need levels, activity and memory.
A literate resident can lack a reading appetite. An absent appetite has no
level, growth or utility contribution. Reading can still relieve fatigue.

Rates are millionths per tick, rounded to integers. Weights are rounded to
three decimals. Pairs are uniform bounds. Triples give the minimum, mode and
maximum of a triangular distribution. The low modes preserve the long upper
tails of comfort and exercise while keeping their means near the old mixture.
Growth and weight are separate draws with no second jitter.

| Individual | Appetite | Probability | Growth | Weight |
| --- | --- | ---: | --- | --- |
| Humanoid | Hunger | 1 | 24–36 | .8–1.2 |
| Humanoid | Fatigue | 1 | 16–24 | .8–1.2 |
| Humanoid | Reading | 2/3 | 9–49 | .60–1.78 |
| Humanoid | Comfort | 2/3 | 8, 9, 32 | .64, .82, 1.68 |
| Humanoid | Exercise | 1 | 7, 9, 58 | .48, .63, 1.62 |
| Guard only | Duty | 1 | 36–54 | .96–1.44 |
| Cat | Hunger | 1 | 20–30 | .8–1.2 |
| Cat | Fatigue | 1 | 28–42 | .96–1.44 |
| Cat | Comfort | 1 | 18–42 | .95–1.85 |
| Cat | Exercise | 1 | 18–46 | .65–1.35 |

Humanoids, including guards, draw curiosity uniformly from .06 to .325 and
close doors habitually with probability .5. Cats draw curiosity from .25 to
.59 around the former .42 and cannot operate doors. Their comfort and exercise
ranges widen around the old means. The [population model](living-household-population.md)
describes the separate streams for traits and starting levels.

### Activity selection

| Parameter | Production value |
| --- | --- |
| Essential discomfort | .8n² + 2n⁶ hunger, .9n² + 1.25n⁶ fatigue |
| Recreational discomfort | .8n² reading and comfort, n² exercise |
| Exercise relief on movement | 350 millionths per elapsed tick |
| Initial active needs | .12–.78 normalized need |
| Travel cost / idle score | .012 per 100 travel ticks / .10 |
| Room novelty recovery | 30,000 elapsed ticks, zero while in the current room |
| Eat / rest / sleep / read / stroll pause | 900 / 1,800 / 3,200 / 1,500 / 100 ticks |
| Nominal relief | Eat .80 hunger and .04 fatigue; rest .48 fatigue and .50 comfort; sleep .90 fatigue; read .75 reading and .12 fatigue |
| Activity quality | Ordinary chair .7 for rest, armchair and settee 1, standing reading .65 |

Candidate utility is the sum of personality-weighted finite differences in
discomfort after anticipated relief, exercise benefit and room novelty, less
travel cost. A single resolved production terrain distance field evaluates
all candidates, including the actual legal approach and climb cost at furniture.
Travel reserves a destination tile and checks occupancy each step.
[Interior doors](doors.md) add actor-local route costs and preserve the pending
step while a capable actor opens a door. Habitual closers shut doors behind
them during ordinary travel. Cats cannot operate doors. A physical
blockage releases the intention and triggers another decision after a short idle wait.
Reading and strolling can be reconsidered if hunger or fatigue reaches .85.
Activity progress is scheduled in waits of at most 300 ticks. Need growth and
relief use elapsed action time, including partial elapsed intervals, and stop
while a floor is suspended. No habituation, social calculation, experiment
scheduler, metrics, traces or gallery code was imported.

The cat declares hunger (25 millionths per tick), fatigue (35, weight 1.2),
comfort (30, weight 1.4) and exercise (32) with novelty strength .42. The same
jitter applies. It can feed at clear floor positions beside dining tables,
rest on ordinary chairs and couches, sleep on beds, and explore. It lacks the
reading motive and capability and cannot use humanoid table-seat dining.
The lab's assumed meals at tables remain abstract opportunities. Bed and couch
opportunities use actual accessible footprint cells in production. All residents
use real entity positions and the same careful movement and seating poses as the
player. The expanded cast uses zero-based Player and Humanoid cells with
both frames and mirroring. The two Cat sheets came from the locally available
original DawnLike v1.81 distribution, verified against its README, using cell 0
and the existing DragonDePlatino/DawnBringer CC BY 4.0 attribution.

## Individual variation in production

The comparison sampled 10,000 humanoids and 5,000 cats using the same
resident substreams on seed 42, floor 1, before and after revision 8.
Reading and comfort occurred in 65.8% and 67.7% of humanoids, respectively
(previously 67.3% and 66.4%). The closing preference rose from 33.0% to
50.1%. Its Pearson correlations with curiosity, exercise growth and exercise
weight fell from −.813, −.753 and −.736 to .018, .006 and .014. Reading
and comfort presence correlated at .008, previously −.496.

| Trait | Old mean | New minimum / mean / median / maximum |
| --- | ---: | --- |
| Humanoid reading growth | 28.44 | 9 / 28.90 / 29 / 49 |
| Humanoid comfort growth | 16.16 | 8 / 16.31 / 15 / 32 |
| Humanoid exercise growth | 24.58 | 7 / 24.67 / 23 / 58 |
| Humanoid curiosity | .190 | .060 / .192 / .192 / .325 |
| Cat curiosity | .420 | .250 / .420 / .421 / .590 |

Four paired natural floors ran for 1,200 ordinary waits each with the player
at the landing, unrelated monsters stationary and all household decisions live.
The table pools 45 residents, including four guards and three cats. Time is
weighted by elapsed ticks. Walking includes time spent operating doors.
Activity diversity counts distinct activities other than travel and idle.

| Measure | Previous | Revision 8 |
| --- | ---: | ---: |
| Walking / idle | 26.1% / 45.2% | 32.1% / 38.7% |
| Resting / reading / eating | 10.7% / 7.2% / 6.2% | 11.5% / 6.8% / 5.8% |
| Sleeping / strolling / watch | 2.3% / .7% / 1.6% | 2.9% / .9% / 1.3% |
| Rooms visited per resident | 17.8 | 22.4 |
| Room transitions | 3,845 | 4,483 |
| Activities per resident | 3.78 | 4.31 |
| Blocked steps / unavailable destinations | 98 / 27 | 154 / 27 |
| Humanoid doorway exits / closures | 982 / 81 | 1,147 / 493 |
| Door openings | 166 | 541 |

On the three ground floors, 16 of 38 humanoids preferred closing and
470 of 1,110 exits closed a door (42.1% and 42.3%). Previously those shares
were 31.6% and 7.5%. The mean closed share across floors during waits
601–1,200 rose from 14.7% to 45.5%. Seed 14 reached only 25%, compared
with 52% on 42 and 60% on 78. On 42/8, with two doors, it rose from
16% to 54%. Door operations change subsequent routes and costs.

For the door counts, run `venv/bin/python tools/analyze_doors.py --turns 1200`
and select the three ground floors and 42/8. In a separate timing pass
without action probes, the three ground floors averaged 26.3 ms per wait
on the previous code and 23.7 ms on revision 8. The instrumented runs
averaged 18.3 and 20.1 ms respectively. The spread between runs exceeded
the measured differences.

At or above .85 need, hunger occupied .46% of resident time before and
.34% afterward. Reading fell from .19% to zero among readers. Duty rose
from .07% to .71% among guards. No other needs reached that threshold.
These short samples warrant checking guard attendance and route conflicts
across more towers before adjusting any weights.

On 42/1 the Newlywed combined .322 curiosity with reading growth 47 and
weight 1.705. They spent 17.5% of the interval reading and closed all 44
doors they left. The Goblin butler had exercise growth 9 but curiosity
.297, visited 40 rooms and left all 58 doorways open. On 78/1 the most
curious cat (.478) visited 35 rooms and crossed 30 open thresholds. Its
fatigue growth of 42 coincided with 10.7% of the interval spent asleep.

## Initial state and historical performance (C1.2)

All ten floors generate at startup, including their residents. Residents start
at their seeded positions with their independently sampled personalities and motivation
levels, aware of their starting room and ready at the initial floor clock. Their
first activities and subsequent decisions use the ordinary actor scheduler.
Entering a previously unvisited floor rebases actor readiness to the current
player clock. Leaving and returning preserves existing progress and remaining
delays. Loading a save restores the recorded actor state.

Experiment 5 compared arrival states after 0, 5, 10, 25, 50, 100 and 200 ordinary
movement turns in a blind visual gallery. Zero warm-up was among the preferred
arrival states on seed 42, floor 8. After 25 movement turns the observed
configurations were subjectively difficult to distinguish. These were visual
playtest judgments. Production warm-up was removed in favor of seeded initial
placement followed by ordinary simulation.

The environment still caches static legal furniture approaches and movement costs
derived from production step rules. The cache is rebuilt with static terrain masks. Operating a door updates live
transparency and leaves this environment cache available.
The [C1.1 performance and idle analysis](living-household-performance.md) is a
historical record of the prior warm-up lifecycle and its measured behavior.

| Seed | C1.1 startup | C1.2 startup | C1.1 first visit to floor 2 | C1.2 first visit to floor 2 |
| --- | ---: | ---: | ---: | ---: |
| 42 | 2.331 s | 2.189 s | 228.3 ms | 0.098 ms |
| 78 | 2.027 s | 1.718 s | 141.6 ms | 0.071 ms |
| 14 | 1.895 s | 1.706 s | 158.3 ms | 0.089 ms |

C1.2 values are medians of three runs on this machine through `new_game` and the
first transition at tick zero, using `PYTHONHASHSEED=0 venv/bin/python tools/benchmark_household.py`. The benchmark also measures
50 ordinary waits with all actors participating. Seeds, initial resident states
and population RNG were verified against the C1.1 generator. Actual C1 and C1.1
saved worlds loaded with identical resident state to their respective original
loaders and retained that state when entering another floor before another turn.

### Early gameplay observations

On the first ordinary wait, all six residents moved on each of seeds 42, 78 and
14, as did all nine on the seed 42 floor-8 demo. This synchronized first step is
an effect of residents starting ready together. Their destinations and subsequent
activity durations vary. By turn 25 on the ordinary starting floors, 4–6
residents were occupying furniture. On seed 42 two were asleep and four resting.
At turn 50, residents had visited 2–5 distinct room IDs per resident across the
three starting floors, with walking, reading, eating, resting and idle modes
present. All three players retained 30 HP after 50 waits.

On the floor-8 demo, waiting exposed the player to the existing monsters and
ended in defeat during the eleventh attempted wait. By tick 1,000, one resident
was reading and one resting, while others were walking or idle. In a separate
resident-only observation with stationary monsters and the player absent, five
residents occupied furniture at turn 25 (three resting, two reading, two eating,
two walking in total). At turn 50, three occupied furniture, and every resident
had moved and visited 2–4 rooms. There were no overlapping living actors or
illegal resident occupancies at any sampled turn.

The diagnostic uses the ordinary production scheduler with hostile readiness
held beyond its observation horizon, entirely within development code. It
starts immediately by default. The optional `--lead-in-ticks` argument supports
research comparisons with earlier observations. A 10,000-tick lead-in on
42/8 reproduced C1.1's subsequent 100,000-tick activity, idle, room, decision
and per-resident history measurements exactly.

The revised reference renders differ only where residents are initially visible.
Removing peaceful actors from both C1.1 and C1.2 comparison renders produced
identical pixels in all twelve map and modal views. The full suite passed 173
tests with warnings treated as errors, and mypy passed on 106 source files.
Production code is 33 lines shorter, retaining the shared arrival path and the
cached furniture approaches.

## Remaining work

The original sampled idle fraction was 58% on 42/8, 61% on 78/1 and 44% on 14/1.
The C1.1 time-weighted analysis confirms these fractions. Most idle time is
spent seated and almost every idle selection has a reachable candidate below
the utility threshold. C2 retains the experimental appetite scales and the original monster
generator. Playtest the expanded population density, food access and
off-screen/nearby resident activity before replacing that generator. Shared floor affordances currently model meals as
available at furnished tables, with no consumed inventory or food depletion.
Residents know the floor's realized destinations. Guard duty and local
responses to witnessed attacks now use those destinations. Other occupational
duties, social relationships, theft detection and broader recognition remain
future work. Deliberate attacks and offensive spells can provoke inhabitants.
