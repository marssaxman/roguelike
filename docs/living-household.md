# Living household — Milestone C

The ordinary game now generates peaceful residents alongside its existing monsters
and possessions. Every resident uses `HouseholdAI`, including the domestic cat.
The household is part of the physical castle and advances with the production
actor scheduler. The research implementation remains on `household-lab`.

## Observe the household

```sh
./run.sh --seed 42 --household-demo 8
```

Press N, then Enter. The demonstration starts on the eighth floor with the eight
suggested humanoid roles and a cat, space permitting. On seed 42, the housekeeper
is eating and the cook is resting in the player's view immediately upon arrival.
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

For a normal run use `./run.sh --seed 42` as before. On ordinary furnished floors
there is roughly one resident per 110 unoccupied room tiles, up to six per floor,
with a 30% chance of a cat occupying the first slot. The summit is excluded from
ordinary household generation. The population stream is independent of geometry,
monsters, loot, decoration and the runtime simulation RNG. Generator revision 3
records the additional generation pass. Older saved worlds retain their existing
population.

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
Travel reserves a destination tile and checks occupancy each step. A blockage
releases the intention and triggers another decision after a short idle wait.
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
player. The cast uses the requested zero-based Player and Humanoid cells with
both frames and mirroring. The two Cat sheets came from the locally available
original DawnLike v1.81 distribution, verified against its README, using cell 0
and the existing DragonDePlatino/DawnBringer CC BY 4.0 attribution.

## Warm-up and performance

`WARMUP_TICKS` in `src/household/population.py` is 10,000, equivalent to 100
ordinary movements. All floors are generated during startup with their initial
residents. On the first arrival at any floor, including a demonstration start,
the destination runs the same equal-time actor batch scheduler with only
household controllers eligible. The player has not yet entered the destination
and hostile actors remain as physical obstructions.
At the horizon the resident's elapsed need effects are integrated and outstanding
readiness delays are rebased to the original floor clock. This preserves the
partly completed actions, physical occupancy, motivations, memories and goals
without using the player's time, RNG, resources or combat effects. The floor
activates and receives the player after the warm-up. Each floor warms once on
its first visit. Save/load retains both warmed floors and unvisited households.
The environment caches static furniture approaches derived from production
step rules and rebuilds them with the terrain masks.

The [C1.1 performance and idle analysis](living-household-performance.md)
measured a 35–39% startup improvement and explains the time-weighted idle
patterns. In the original eager-warm-up C1 measurements, full ten-floor
generation with residents took approximately
3.5–5.1 seconds for seeds 78 and 42, compared with 2.0–2.3 seconds with the
household pass bypassed. The timings include the furnishing and population passes
and vary with concurrent CPU load. Eleven ordinary floor-8 waits with active
hostiles and residents took 29 ms in total before the player was defeated.

For the longer resident-only checks, existing monsters remained as static
obstructions. Sampled every 1,000 ticks through another 100,000 ticks after warm-up:

| Seed / floor | Residents | Observed activity modes | Distinct rooms remembered per resident | Simulation time on this machine |
| --- | ---: | --- | --- | ---: |
| 42 / 8 demo | 9 | walking, eating, reading, resting, strolling, idle | 4–8 | 2.5 s |
| 78 / 1 | 6 | walking, eating, reading, resting, sleeping, strolling, idle | 3–40 | 6.6 s |
| 14 / 1 | 6 | walking, eating, reading, resting, strolling, idle | 4–34 | 5.8 s |

There were no overlapping living actors or illegal furniture occupancies in these
samples. On 42/8 four residents occupied furniture at the end of warm-up, and
480 of 900 resident samples were on furnishing cells in the longer run. The cat
remembered all eight rooms. On 78/1 the cat was asleep at arrival and visited 40
rooms during the longer run. The selected floor-8 launcher smoke test confirmed
visible inspection, F9, and Save/Continue without spending a turn.

All 172 tests passed with Python warnings treated as errors, including the
original combat, clock, save and rendering tests. The type check passed on
106 source files. The two render reference frames affected by the extra
residents were updated for generator revision 3. Repeated launcher testing
also exposed an SDL resource lifetime issue, corrected by explicitly releasing
the game textures and console atlas before closing their renderer.

## Remaining work

The original sampled idle fraction was 58% on 42/8, 61% on 78/1 and 44% on 14/1.
The C1.1 time-weighted analysis confirms these fractions. Most idle time is
spent seated and almost every idle selection has a reachable candidate below
the utility threshold. The first pass retains the
experimental appetite scales and the original monster generator. Playtest the
population density, food access and off-screen/nearby resident activity before
replacing that generator. Shared floor affordances currently model meals as
available at furnished tables, with no consumed inventory or food depletion.
Residents know the floor's realized destinations. They do not yet have jobs with
obligations, individualized perception, social relationships, crime reactions,
fleeing, alarms or retaliation. Ordinary bump attacks and automatic enemy
selection exclude peaceful residents; existing area spell damage can hit them
as collateral. No deliberate-attack binding has been added.
