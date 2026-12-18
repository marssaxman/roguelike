# Furnishing experiment — revealed evidence

Read the [blind comparison pairs](furnishing-experiment-review.md) and form
your own impressions first. This note contains condition identities and
the initial evaluation observations. A joint review with Mars is pending.

## Conditions and replay

The experiment uses the original eleven offerings and the initial rule
values in [furnishing_experiment.py](../src/furnishing_experiment.py).
Neither the rules nor the inventory were tuned after inspecting the pairs.
The order, individual quantiles and floor geometry match between conditions.
The reversed run reuses the same quantile for each offering identity.

Walking distances count cardinal steps between usable working faces, with
chairs passable. An omitted offering would produce an unavailable distance.
Replay any pair with `--experiment --distances` to see every offering pair,
its room relationship, and any actual applied direct affinity factor.
Use `--inspect A:ID` or `--inspect B:ID` for the historical placement weights.

## Impressions from the blind maps

These are my impressions before consulting the condition identities.
They are independent of the later measurements.

- Seed 42, floor nine. Map A has an immediately recognizable cooking and
  preparation corner. Map B has a more recognizable reading/seating area,
  although it has bookshelves in another room as well. Both have a
  plausible separation between the range and desk.
- Seed 42, floor one. Both arrangements are extremely sparse. Map B has a
  conspicuous group of a desk, table, shelves and chair, but the range is
  elsewhere. In Map A, the desk and bookcase make a small recognizable
  pair, with several isolated objects around the floor.
- Seed 6, floor nine. Map A reads more clearly as a cooking area, a study
  and a neighboring reading/seating room. Map B intermingles the range
  and books and puts a table and several chairs elsewhere.
- Seed 42, floor nine with reversed order. Map B's chairs concentrate in
  the room with the worktable, leaving the desk by itself. Map A retains
  seating near the desk and spreads furniture more evenly.

## Explicitly related furnishings

All four pairs placed 11 of 11 offerings on each map. All working faces
and opening approaches passed the placement checks. Distances are shown
from the architectural-only control to the affinity layout. The three
bookcase distances in each cell are ordered by offering IDs 6, 7 and 8.

| Case | Affinity map | Range to worktable | Desk to bookcases | Range to bookcases |
| --- | --- | --- | --- | --- |
| 42, floor 9 | B | 1 → 5 | 18, 26, 16 → 22, 10, 19 | 25, 13, 23 → 24, 22, 23 |
| 42, floor 1 | B | 29 → 58 | 64, 74, 3 → 57, 48, 2 | 81, 83, 66 → 48, 83, 53 |
| 6, floor 9 | A | 17 → 6 | 5, 12, 13 → 6, 11, 12 | 14, 5, 18 → 15, 18, 19 |
| 42, floor 9, reverse | B | 5 → 10 | 9, 26, 17 → 8, 20, 16 | 21, 12, 25 → 26, 14, 30 |

The affinity layout on seed 6 has a useful example of local coherence.
The range and worktable move from separate rooms to the same room, and
the bookcase that was in the range's room moves into another room.
The worktable's range preference was active at its draw, multiplying
its weight by about 2.93.

Even a strong attraction can select a site farther from its partner.
On seed 42 floor nine the worktable's selected site was weighted by the
same 2.93 multiplier, yet its walking distance increased from one to
five. The same-room exponent treats all nonadjacent positions alike,
and the quantile samples from a changed distribution.

## Indirect relationships and room boundaries

An unweighted pair has no declared affinity in either direction. Its
positions can nevertheless be influenced by other offerings. The examples
below are descriptive comparisons of matched draws, with the actual
positive influences retained in the placement histories.

**Seed 42, floor nine, standard order.** Bookcase 7 and chair 10 have no
mutual preference. Both were attracted to desk 2, and their working-face
distance changes from 21 steps in separate rooms to four in the same room.
Bookcase 7 and chair 11 also share the desk as an influencing source.
Their distance changes from 14 to five steps across a door. The latter
suggests an activity extending beyond a single room.

**Seed 6, floor nine.** Bookcase 7 and chair 10 likewise share an
attraction to the desk. They move from separate rooms, 21 steps apart,
to the same room, two steps apart. The desk itself is in the adjoining
room across a door. Both furnishings' draw-time preferences refer to
that desk, giving a potential reading/seating space beyond its room.

**Seed 42, floor one.** Desk 2 and worktable 3 have no mutual affinity,
yet end up three steps apart in the same room, compared with 62 in the
control. Chair 10 was subsequently attracted to both. The chair reinforces
this mixed working arrangement. Its placement came after both surfaces,
so their initial convergence cannot be attributed to that chair.

**Reversed order.** On seed 42 floor nine, the three chairs respond to
the worktable before the desk is offered. The unconstrained range/chair
pairs become concentrated near the worktable via their separate affinities
to it. For example range 1 and chair 10 move from 25 steps apart in
separate rooms to eight steps in the same room. The desk is left without
seating. This is a visible effect of the direction and order of the rules.

These examples show why an indirect relationship may be interesting even
when its endpoint distance increases. They also show that an indirect
chain of active weights is evidence of a possible mechanism, rather
than proof that the chain caused every position in it.

## Exploratory checks across seeds

To provide context beyond the four review pairs, I also compared a fixed
sample of seeds 1–12 on floor nine in standard order. No offerings were
omitted in either condition in this sample. Both runs were reproducible
and their recorded placements satisfied the same geometric constraints.

The offerings retain their identities across a matched pair. Each floor
contains 17 declared attractive pairs, four declared repulsive pairs and
34 unweighted pairs. A declared pair includes a relationship in either
direction, regardless of whether it was active at the later object's draw.
Cases with closer and farther distances count individual matched pairs.

| Declared relationship | Pairs | Mean steps, control | Mean steps, affinity | Shorter | Longer | Equal |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Attraction | 204 | 18.45 | 15.74 | 117 | 71 | 16 |
| Repulsion | 48 | 19.48 | 19.85 | 19 | 15 | 14 |
| Unweighted | 408 | 17.76 | 17.12 | 202 | 176 | 30 |

Of the unweighted pairs, 94 occupy the same room and 147 occupy directly
connected rooms in the control. In the affinity layouts these counts are
102 and 155. The latter consist of 82 pairs across doors and 73 across
passages.

There are 109 unweighted pairs in which both offerings received a positive
affinity multiplier from the same already-placed source. Of those, 51 end
up in the same room, 49 across a direct opening, and nine in separated
rooms. Their matched distances average 15.73 steps in the control and
11.68 steps in the affinity layouts. This group is defined using the
observed affinity layout, so the figures are descriptive and should not
be treated as an independent test of causal effects.

The average number of offerings in the most populated room increases
from 4.17 to 4.75. The largest concentration was six in the control and
eight with affinities. Some additional concentration is consistent with
the intended rule interactions and some may be unhelpful.

Repeat the exploratory measurements with:

```sh
for seed in $(seq 1 12); do
    venv/bin/python plan_demo.py --seed "$seed" --floor 9 --experiment --distances
done
```

These are a small collection of dependent pair observations on twelve
floors. The averages describe the initial experiment and provide no
statistical threshold for deciding whether it works.

## Failure and limitation to retain

Keep seed 42 floor one in particular. In the affinity layout the worktable
is 58 walking steps from the range. The desk and worktable have nevertheless
formed a mixed work area with a chair and a bookcase. The building's 43
rooms and 1,752 interior cells dwarf the fixed inventory of eleven objects.
The trial establishes that a small inventory may remain sparse on a
large floor even when several of its objects form coherent groups.

The reversed seed 42 upper floor is another useful outlier. Its affinity
layout places seven of eleven items in one room and none of the three
chairs in the desk's room. The range and worktable attract each other,
but direction, timing and the limited reach of the rules leave some
activities poorly supported.

Preserve both examples before any tuning. The rule table, natural
room-size bias and sequential placement remain as tested. The question
for the joint review is whether the recognizable local and cross-room
groupings are interesting enough to explore further. A negative assessment
also completes the experiment.

## Checks

All 74 tests and type checking passed. Default seed 42 floor-nine,
ground-floor room-inspection and summit previews were byte-for-byte
identical to the saved pre-experiment output. Neutralized affinities
produce identical placement histories and omissions. The review layouts
and the twelve-floor exploratory sample were replayed with their recorded
draws and checked for legal placement at every step.
