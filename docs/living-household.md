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

F9 prints each resident's current normalized needs, activity, planned destination,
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
placement model. Existing saves keep their previous resident states and cast.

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
travel than .42. The production human profiles therefore retain the Ada–Felix
reading, comfort and exercise rates and weights, with their individual curiosity
strengths halved (.06–.325). A profile is sampled independently of role and sprite.
Social appetite and company are omitted for this milestone.

| Parameter | Production value |
| --- | --- |
| Hunger / fatigue growth | 30 / 20 millionths per tick for humanoids, independently jittered ±20% |
| Essential discomfort | .8n² + 2n⁶ hunger, .9n² + 1.25n⁶ fatigue |
| Recreational discomfort | .8n² reading and comfort, n² exercise |
| Exercise relief on movement | 350 millionths per elapsed tick |
| Initial active needs / weights | .12–.78 normalized need, weight jitter ±20% |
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
step while a capable actor opens a door. Two seeded profiles prefer closing
behind themselves during ordinary travel. Cats cannot operate doors. A physical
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

## Initial state and historical performance (C1.2)

All ten floors generate at startup, including their residents. Residents start
at their seeded positions with their independently sampled profiles and motivation
levels, aware of their starting room and ready at the initial floor clock. Their
first activities and subsequent decisions use the ordinary actor scheduler.
Entering a previously unvisited floor rebases actor readiness to the current
player clock. Leaving and returning preserves existing progress and remaining
delays. Loading an earlier save retains the recorded actor state and discards
the obsolete warm-up flag.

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
