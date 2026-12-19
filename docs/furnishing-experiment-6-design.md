# Experiment six — What does this room want?

Initial design for [rog-js11](../.tickets/rog-js11.md), following the completed
[geometry investigation](furnishing-experiment-5-results.md#final-subjective-review-and-recommendation).
See [emergence](emergence.md), [emergent inventory](emergent-inventory.md),
[activity furnishing](activity-furnishing.md) and [household](household.md).

## Placement and scope

Use the exact recommended experiment-five settings: spatial and coarse
affinities, architectural preferences, table edges, shelf alignment,
geometry-sensitive dimensions with intrinsic floor .05, functional clearance,
soft circulation, adaptive chair-free endpoints and the original lane reference.
In-use and openness weights are off. Restrict placement candidates, existing
furnishings and spatial walking distances to the selected room. Preserve the
measured architectural endpoints and lane. Existing game and earlier experimental
entry points remain separate. Intended activity vectors are entered manually.

## Kind lottery

Stable activity IDs cooking, eating, reading, writing and existing Kind IDs
define the additive matrix from activity-furnishing.md. All intensities are
independent finite nonnegative numbers. Initial demand D is the sum of the
four row contributions. 6A effective weight is D/(1+count). For any positive
weight, use RoomAccess to find the first legal pose, checking smaller sizes
first, and stop the probe as soon as one is found. No spatial scoring is needed
for this check. If there is no legal pose in the full catalog, exclude the kind
for this decision. Recheck after success because geometry has changed. Select
kind before running the existing geometry-sensitive size draw and pose draw.
Three independent deterministic quantiles are derived from inventory seed,
draw index and stream ID (kind=1, size=2, pose=3). Room identity and other
furnishings do not enter these streams. Histories diverge after different draws.

6A/6B nominal budget = round(room area × fraction), ties to even, minimum one
for positive fraction. Default .15. Finish after the first successful placement
that reaches or crosses the budget. The final offering retains the full catalog
and may overshoot up to 15 tiles. This transparent crossing rule gives even tiny
budgets access to large furnishings. Record signed difference and actual area.

## 6B local induced demand

Use current ordinary interaction access, not historical availability. A desk
with a free or seated working face contributes 3 chair-demand units per desk,
satisfied by an approachable chair there. A table contributes 2 units per
desired seat, where desired seats = min(4, .5 × usable perimeter) ×
eating/(.5+eating). Its usable chairs reduce that desired capacity, floored at
zero. A range contributes 3 worktable-demand units, satisfied by a reachable
standing preparation edge within five ordinary walking steps. An accessible
bookcase contributes 2 chair-demand units × reading/(.5+reading), satisfied
by an approachable seat within five ordinary steps of its front. The chair may
also serve a desk/table. All contributions are added and capped at 8 per target
kind before repetition suppression; cap residual and gross independently for
inspection, satisfaction = capped gross minus capped residual. Final weight =
(D + residual)/(1+count). No chair creates reciprocal demand. Tables create
seat demand only under eating pressure. Sharing is allowed, and seating
capacities count distinct chair tiles separately from relationships. No forced
group completion.

## 6C stopping

Remove budget termination. STOP weight = spaciousness ×
(.25 + 18p + 40p² + 2(1-u)), where p = occupied area / room area and
u = ordinary reachable clear tiles / room area. Default spaciousness 1.
Remaining feasible unsatisfied demand competes directly as the summed kind
weights, already reduced by acquisition and relationship satisfaction. The
formula grows as clear reachable area shrinks; it contains no 3×3 patches.
A zero demand or entirely infeasible state terminates with certainty. Record
STOP probability and every terminal decision, including budget and no-offering
terminations. A 128-draw independent safety bound guarantees termination.
Small positive STOP weight permits empty strong-demand rooms but is unlikely
at unit intensities. No tuning before first review.

## Independent measurement

Measure ordinary accessible ranges, tables, book fronts, desks and chairs using
existing room-use evidence. Preparation couples ranges and standing table edges
within five clear walking steps. Reading couples accessible shelf fronts with
approachable chairs at the same distance. Eating seats and writing seats are
actual approachable chairs at usable edges/working faces. Record per-source
relationships and distinct chairs, including shared seats and unassociated
chairs. Cooking capacity = ranges with prep; eating = distinct table seats
(and largest group at one table); reading = distinct seats near a shelf;
writing = distinct desk seats. Summary scores saturate as x/(1+x) with x =
(cooking: paired ranges + .25 accessible ranges; eating: seats;
reading: seats + .25 accessible shelves; writing: seats + .25 accessible desks).
These arbitrary scores support comparisons within an activity, and have different
units from intended intensity. The generator consumes local affordance evidence
for induced relationships but never summary scores or realized capacities as a
generation objective.

## Predeclared sample

Profiles in cooking/eating/reading/writing order are the ten requested vectors.
Assign in order to cramped, narrow, equal-rectangle, tower 42/9 room 1,
table-spacious, l-shaped, tower 42/9 room 3, l-shaped,
tower 6/5 room 9, and cramped. Run each with inventory seeds 11 and 29
in all three conditions (60 layouts). Add matched pure-eating on narrow
and reading/writing on concave at seed 47 in all three conditions (6).
Density comparisons on concave reading/writing seed 11 in A and B at
.08/.25 (4). Strength comparison on tower 42/9 room 1 pure writing,
seed 11 and 29, scale .25 and 2, condition C (4). Total 74 layouts.
The main sample uses .15 and spaciousness 1. Galleries select seed 11
for recognition; seed groups for diversity; matched triplets for mechanism
comparison. Additional outliers selected by measured metrics are identified
explicitly. Actual layouts, dimensions, quantitative evidence, configurations and
anonymous case codes are retained. No post-sample coefficient adjustment.

## Tickets

- [Implementation and measurement](../.tickets/rog-t2q1.md)
- [Tower Lab](../.tickets/rog-6vvi.md)
- [Evidence and galleries](../.tickets/rog-pfgq.md)
- [Joint review](../.tickets/rog-el02.md)

### Supplemental strength comparisons

The original strength probe contains only two seeds and one activity. Before
running the supplement, extend the same matched scaling comparison to pure
cooking (cramped), pure eating (narrow) and pure reading (equal-rectangle).
Use inventory seeds 11 and 29, 6C, .25 and 2 times the corresponding unit
intensity, compared with the same seed's original 6C layout. This adds twelve
layouts, reported separately from the 74 predeclared cases. Include no new
coefficient changes or gallery selection based on these extra results.
