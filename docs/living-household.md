# Living household

Residents choose activities using their own needs, available furnishings and the time it takes to reach them. A guard can leave a post for supper. A witness can interrupt a meal to flee or warn someone. See [hostility](hostility.md) for turn priorities and [the Witness](witness.md) for reports and flight.

## Population and casting

The tower is built and furnished before civilian residents are placed. Bob's summit has no civilian household. The [security pass](witness.md#stations-and-guard-duty) assigns guard duty separately.

Each appearance declares compatible occupations. The generator chooses a category, then a role and appearance. It prefers unused sprites on the floor and gives repeated distinctive roles weight .12. A resident's occupation and apparent ancestry determine their name. Personality is sampled independently of both.

### Bob's profile

Sociability, extravagance, pretension, intellectual interests, occult interests
and fondness for cats are independent Beta(2, 2) draws on [0, 1]. This favors
moderate values while admitting combinations of strong preferences. The
parameters are private to development inspection and affect population only.

The category weights are interpolated
linearly between floors 2, 5 and 8 and clamped outside these centers. Each weight
is multiplied by 2 raised to 3 times (interest - .5), giving a range of .354 to
2.828 before normalization.

| Category | Floors 1–2 | Floor 5 | Floors 8–9 | Interest |
| --- | ---: | ---: | ---: | --- |
| Domestic | 30 | 25 | 25 | Extravagance |
| Kitchen | 20 | 15 | 10 | Extravagance |
| Administration | 10 | 10 | 5 | .7 intellectual + .3 extravagance |
| Trades | 20 | 10 | 5 | Mean of extravagance and sociability |
| Ordinary guests | 12 | 18 | 12 | Sociability |
| Distinguished | 3 | 10 | 20 | .75 pretension + .25 sociability |
| Scholarly | 3 | 7 | 8 | .75 intellectual + .25 sociability |
| Magical | 2 | 5 | 15 | .75 occult + .25 sociability |

### Density and placement

Usable room area comprises ordinary walkable, statically reachable cells
within non-corridor rooms, excluding furniture and the stair, arrival and
doorway cells and their cardinal approaches. Occupied cells count toward
area but cannot receive a resident. Floors must have realized household
opportunities and at least 24 usable cells to receive humanoids.

The nominal humanoid count is the nearest integer to area / 115 multiplied
by (.85 + .15 × (sociability + extravagance)) and an independent uniform
factor from .9 to 1.1. Counts range from one to twelve on suitable floors,
limited by available space. Placement samples without replacement, weighting
a room with actual activity opportunities by an additional .75 and a cell
with at least three walkable cardinal neighbors by .35 over a base weight
of 1. Before accepting each placement, production's ordinary eight-neighbor
terrain graph must retain connectivity among every previously reachable
cell other than the proposed occupant's cell. This check prevents a new
stationary household from immediately cutting off a passage. Monsters and
items remain in their already generated positions. Residents start ready at tick zero.

The cat target is round(12 × fondness^2.3). Cats supplement the humanoids and
are allocated among eligible residential floors with probability proportional
to usable area, without exceeding four cats, max(1, floor(area / 250)),
or the remaining free-cell count. Floors below 150 usable cells receive no
cats. If there is insufficient legal placement space, the count may fall
short. Cats use Cat 0 and the restricted CAT characteristics.

The tower profile and cat allocation use their own streams. Floor-local density, casting, placement and category choices use separate keys. Each resident gets independent personality and starting-level draws. Missing appetites leave other starting levels unchanged.

## Motivation

### Individual personalities

`Characteristics` declares capabilities and distributions. Each resident's
`Personality` stores realized appetites, curiosity and a single door-closing
preference. `HouseholdAI` tracks changing need levels, activity and memory.
A literate resident can lack a reading appetite. An absent appetite has no
level, growth or utility contribution. Reading can still relieve fatigue.

Rates are millionths per tick, rounded to integers. Weights are rounded to
three decimals. Pairs are uniform bounds. Triples give the minimum, mode and
maximum of a triangular distribution. The low modes give comfort and exercise long upper tails.
Growth and weight are separate draws.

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
.59 and cannot operate doors.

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
while a floor is suspended.

A cat can feed beside a dining table, rest, sleep, explore and flee a personal aggressor. Meals are opportunities at accessible positions. Residents occupy real tiles and use the same furniture movement rules as the player.

## What to watch in play

In earlier household trials, much of the time labeled idle was spent sitting or lying down. Residents usually had reachable alternatives whose scores fell below the idle threshold. Check the competing scores and needs before adding more furniture. A standing resident stuck in a passage is a different problem from somebody sitting comfortably after supper.

Lower curiosity reduced travel while still allowing exploration. Independent personality draws let a curious inhabitant leave doors open while a less adventurous one closes them. Look for the effect on pursuit and sight lines as well as on room visits. F9 shows the current choice and its alternatives. [Inspection commands](development.md#inspect-a-household)
