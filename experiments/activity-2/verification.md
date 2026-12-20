# Experiment two — verification record

This record reports technical verification only. The two blind galleries and the separate reveal are organized in the [review README](README.md).

## Cohorts and recorded cost

- 64 independent local vocabulary calibration trials.
- 8 separate cost-calibration floors (112 room instances).
- 200 primary floors, 3,450 room instances, 3,121 unique local generation inputs.
- 20 independent furnishing-seed replication floors, 400 room instances, 373 unique local generation inputs.
- Primary generation about 255 seconds, replication about 32 seconds, using six workers.

All primary inputs use the fixed total demand density and locked vocabulary coefficients. The corrected local engine is the same for both vocabulary conditions. No primary case was removed or repaired in response to its physical outcome.

## Verification

| Check | Result |
| --- | --- |
| Existing and new standard tests | 111 passed |
| Static typing | 110 source files checked successfully |
| Mechanical room continuity | All 220 furnished floors audited |
| Assembled floor continuity and ordinary endpoints | All 220 passed |
| Independent realized opportunity recomputation | Matched every saved room |
| Exact allocation and seed provenance | Matched every saved case |
| Cold replay of preselected sample | 60 floor cases matched exactly, elapsed timing excluded |
| Original four-activity behavior | 178 distinct experiment-one inputs matched exactly before and after the vocabulary extension, using corrected legality on both sides |
| Historical experiment-one cold replay | 18 original floors matched at the historical revision |
| Blind artifact tests | All 70 cards regenerated exactly from their separate mapping; no hidden condition, seed or intended activity information |
| Browser visual smoke test | Both blind HTML galleries rendered and inspected in headless Firefox |

The full cold sample contains 40 primary cases (all first-allocation-seed method/vocabulary combinations across all four architectures) and 20 furnishing-seed replications. It regenerated 1,023 distinct local inputs in a fresh cache, approximately 84 seconds with six workers.

The independent audit checks room-local ordinary endpoint connectivity, complete mechanical connectivity of remaining interior tiles, physical footprint legality, mechanical access to required interaction faces, the assembled floor and the evaluator's accessible opportunities. Chairs remain mechanically traversable, while the separate ordinary network excludes all occupied cells.

The original allocation mechanisms, generator and four-activity furnishing random streams are preserved. G uses the same F stream with a Beta inverse-CDF transform; different remainder termination can desynchronize later activities. The full-floor inspector is a separate HTML/CLI research tool. The playable game and its generation paths are untouched.

No human judgments of experiment two were made during these checks.
