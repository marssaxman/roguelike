# Experiment seven — Functional furnishing assemblies and differentiated diminishing returns

[rog-b5q0](../.tickets/rog-b5q0.md), following the completed
[experiment-six review](furnishing-experiment-6-results.md#completed-joint-subjective-review).
The [household](household.md), [activity-furnishing](activity-furnishing.md)
and [emergent-inventory](emergent-inventory.md) proposals distinguish intentions
from actual opportunities.

## Conditions and coefficients (fixed before evaluation)

- Control = unmodified 6C.
- 7A = functional assemblies, original count suppression.
- 7B = individual offerings and differentiated suppression (experiment-six matrix).
- 7AB = assemblies and differentiated suppression.

All retain the reviewed experiment-five geometry, .05 intrinsic size floor,
locality, ordinary adaptive connectivity, existing independent activity scores,
and 6C STOP formula .25 + 18p + 40p² + 2(1-u), multiplied by spaciousness 1
in the sample. No budget. Evaluate STOP between complete acquisitions.
128 draws remains the safety bound. Use the original kind/size/position seeds
indexed by inventory acquisition. Histories diverge after different choices.

7A and 7AB start with the proposed offering matrix. Normalize each row to its
original 6C sum so that the initial relative STOP pressure is matched. Preserve
all within-row proportions. Rows total 10, 8, 7, 10 respectively.

| Activity | Range | Worktable | Dining set | Cupboard | Writing station | Bookcase | Chair | Row multiplier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Cooking | 5 | 4 | 0 | 2 | 0 | 0 | 0 | 10/11 |
| Eating | 0 | 1 | 5 | 1 | 0 | 0 | 0 | 8/7 |
| Reading | 0 | 0 | 0 | 0 | 1 | 4 | 3 | 7/8 |
| Writing | 0 | 1 | 0 | 1 | 5 | 2 | 0 | 10/9 |

The two assembly offerings have stable identifiers distinct from the six
physical kinds. Only acquired offerings count toward repetition. Preserve
induced demand formulae and cap of 8 per target kind. For standalone
worktables in the assembly conditions multiply both gross and residual
table-induced chair pressure by .25; dining-set tables keep the full original
pressure. The actual accessible seats satisfy those demands, whether acquired
as part of an assembly or independently. Existing ranges can use an accessible
dining-set table edge for preparation. Reading sees all ordinary chairs.

7B/7AB use (initial + residual)/(1 + repetition × acquisition count).
Coefficients are range 5, desk or writing station 3, dining set 2.5,
worktable and cupboard 1.5, bookcase .5, chair 1. The chair's outstanding
opportunities remain important. Individual desk placement stays available
in 6C/7B. No size-aware count or hard limit on kind abundance.

## Assembly placement

A writing station is an ordinary desk and one new chair on its canonical
working face. A dining set consists of an ordinary variable-size worktable
and at least one new usable chair at its perimeter. Both use the original
placement enumerator and spatial factors. For each legal primary pose,
compute the ordinary network after the primary footprint. Potential seats
are empty, ordinarily reachable interaction positions outside architectural
endpoints that individually preserve ordinary connectivity when occupied.
Each such position has a reachable predecessor on an ordinary path and
therefore a reachable approach after occupation. This proves a one-chair
assembly exists, so a short-circuit scan before the kind draw can exclude
impossible offerings exactly. Existing chairs at the perimeter still serve
as actual seats but do not discharge the new-assembly minimum.

The dining seating target for perimeter P = 2(width+height) is

    requested = min(10, max(1, ceil(P * (.35 + .2*eating/(.5+eating) + .2*q))))

where q is a fresh deterministic quantile (stream 4, indexed by offering).
A unit table asks for 2–3 in typical conditions, 2×8 approximately 8–10
under dining demand. The target is a preference and the minimum contract
is one approachable seat. Capacity factor = min(1, potential/requested)^2.
Multiply the table pose weight by this factor and multiply its existing spatial
quality for the top-three-anchor geometry-sensitive size summary by the same
factor. Keep the .05 intrinsic floor and uniform size prior. This penalizes
poor large-table opportunities without multiplying by the number of subsets or
potential seats once the request is covered. Writing-station capacity factor
is 1 for a feasible desk/seat pair.

Choose size and pose using the existing stream 2 and 3 quantiles and scoring
conventions. Construct on a provisional copy, attempting up to requested chairs
with the existing spatial scoring over only that surface's eligible seats.
Separate member pose quantiles use stream 5 and member index. Require ordinary
approach for each new chair and retain that access for earlier new chairs in
the assembly using a fresh ordinary network. Existing mechanical/architectural
constraints remain exact. If no further eligible chair is possible, retain a
valid partial seating population; record target shortfall and blocked candidate
attempts. This is a greedy bounded construction, not a proof of maximum seating.
There is no full-aisle requirement. The first feasible seat is guaranteed
by the primary check, with exact validation during construction. No primary
without its minimum chair is committed. A writing station has exactly one
chair and no substitution. The full assembly is published and committed as
one acquisition (individual physical decisions recorded). Playback shows
the primary size/pose heatmap and selected member footprints, then commits
all members together. Alternative size inspection uses the same seating
constraint. Later acquisitions may affect accessibility of existing chairs,
as in experiment six; report final usability independently of provenance.

## Predeclared matched sample

Reuse the ten manual profile/geometry pairs from experiment six exactly
(cramped cooking, narrow eating, equal-rectangle reading, actual tower
42/9 room 1 writing, 17×17 kitchen/dining, l-shaped reading/writing, actual
tower 42/9 room 3 mixed, l-shaped unusual, tower 6/5 room 9 low, cramped empty).
Use inventory seeds 11 and 29 for each (20 settings), plus seed 47 on narrow
eating and l-shaped reading/writing (2). Compare all four conditions for each:
88 layouts. Strength comparisons on narrow eating and tower 42/9 room 1
writing at .25 and 2× their unit inputs, seeds 11 and 29, all four conditions
(add 32 layouts); the unit cases are already in the matched sample. Total 120.
All use spaciousness 1. Historical 6A/6B diagnostics are shown from recorded
evidence, with fresh 6C controls on the same inputs. E6-009, 072 and 061 map to
the same narrow/eating/29 input; E6-018 and 067 to concave/reading-writing/29;
E6-013 to writing/11; E6-014 to writing/29; E6-066 to eating/11; E6-071
to spacious kitchen/dining/11; E6-049 to low/29; E6-024 to unusual/11;
E6-057 to .25 writing/11. The prior 6A/6B area budgets differ from 6C.

Galleries: ten seed-11 combined recognition panels; five anonymous four-way
matched groups (eating/29, writing/29, kitchen/dining/11, reading/writing/11,
unusual/11); seed 11,29,47 combined eating and reading-writing diversity;
historical diagnostics grouped by unique inputs alongside combined outcomes.
Add a compact deliberately selected subset of measured outliers. Keep all
settings and quantitative evidence separate. Compare realized support, occupancy
and counts across matched pairs, and describe support differences within a
five-percentage-point occupancy band for a density-aware comparison.

## Tickets

[Assembly and repetition](../.tickets/rog-1hum.md) ·
[Tower Lab](../.tickets/rog-36bs.md) ·
[Evaluation](../.tickets/rog-gx0u.md) ·
[Joint review](../.tickets/rog-y50g.md).

## Final review diagnostic (predeclared)

The joint review selects 7AB as the mechanism for subsequent development.
Compare four matrices, preserving every other coefficient and the
independent evaluator. The E and W suffixes identify removal of direct
worktable demand from eating and writing, respectively.

| Replay condition | Eating → Worktable | Writing → Worktable | Eating row multiplier | Writing row multiplier |
| --- | ---: | ---: | ---: | ---: |
| 7AB | 1 | 1 | 8/7 | 10/9 |
| 7AB-E0 | 0 | 1 | 8/6 | 10/9 |
| 7AB-W0 | 1 | 0 | 8/7 | 10/8 |
| 7AB-EW0 | 0 | 0 | 8/6 | 10/8 |

Cooking and reading retain their original rows and normalization.
The variants alter only the unscaled activity-derived contribution, so
independent worktables remain feasible through other existing demands.
No geometry or acquisition prohibition is introduced.

Replay all 30 inputs of the recorded 7AB cohort using each matrix,
including all 22 representative inputs and eight strength inputs.
The 120 results include the exact current-matrix replays as a control;
all other experiment-seven settings and recorded cases remain separate.
Compare representative and strength cohorts separately. Use the prior
large unseated table criterion (independent worktable area at least 12
tiles and no ordinarily accessible dining seat), count tables and
affected rooms. Measure per-activity mean support among positive
intentions, zero-score positive rooms, distinct dining and writing seats,
zero-intent score ≥.5, and diversity across paired seeds. Each layout
can contain useful uses beside intended ones; examine the nine requested
cases side by side, including any unchanged reference or successful
arrangements, and keep the complete quantitative evidence for all inputs.
Select the simplest reasonable matrix after reviewing the results;
retain the current one if findings remain genuinely ambiguous.
