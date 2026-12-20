# Experiment 3 — technical verification

This document contains technical status and reproduction information. The separate reveal contains comparative findings.

## Execution

The locked primary cohort of 140 floor cases and 28 independent furnishing-seed replications completed. Allocation-only calibration recorded 216 cases and generality sampling recorded 252 further cases. Full primary generation took about 105 seconds, and furnishing replication about 19 seconds with six workers, including reused historical cache entries. There were 1,390 distinct primary local inputs (312 reused) and 306 distinct replication inputs (41 reused). All generated evidence retains exact local input cache keys and source fingerprints, and the calibration, primary, replication and observations records are gzip-compressed JSON. Planner/graph and local timing are separately recorded in the reveal data. Enabling one BLAS thread per process avoids oversubscription of the small dense graph operations.

## Checks

| Check | Status |
| --- | --- |
| Standard test suite | 121 passed (including all ten experiment-three tests) |
| Focused experiment-three suite | 10 passed |
| Static analysis | 118 Python source files checked |
| Exact preservation of prior F | 22 matched historical expanded-vocabulary cases, including all 20 primary F cases and two historical furnishing replications |
| Deterministic planning | All 168 plans replayed exactly |
| Matched geometry, concentration sequence and quantiles | All primary and replication matches verified |
| Demand conservation, local seeds, independent evaluator and physical footprints | All 168 independently audited |
| Room and complete-floor ordinary endpoint and mechanical continuity | All 168 passed |
| Independent furnishing replication | All 28 held the plan fixed and used the independent local seed |
| Cold replay | 84 floors, 889 distinct local inputs, fresh cache, historical reuse disabled; exact physical and planning evidence, elapsed timing excluded |
| Blind galleries | All 91 cards regenerated exactly; independent namespaces, no case keys or hidden experimental metadata in markup or PNG metadata |
| Visual inspection | Individual-room HTML rendered in headless Firefox; largest embedded full-floor PNGs in both floor batches inspected at original tile resolution |

The cold replay included all primary cases at the first two allocation seeds, covering all 3 primary review architectures, the optional floor batch and the room review, and every furnishing replication. Cold replay took about 76 seconds with six workers. Verification of all 168 cases also restores saved furnishing objects and independently recomputes the local evaluator and connectivity. The full physical record matches exactly on the historical reference cases except elapsed timings. The new planner uses only an attributed graph, with no imports of furnishing or geometric representations; the external adapter constructs the graph from architectural analysis.

## Limitations

This is a small exploratory comparison on four shared architectures, with repeated allocation seeds and matched local furnishing seeds. The one exposure metric and simple journey demand model are hypotheses. Related opportunities, washstands and tubs, nearest reachable targets, shortest graph routes and tile detours have the precise semantics documented in the locked design. Results apply to those definitions and the existing local furnishing engine. The graph-only planner has no tile information, and the bounded stochastic optimizer is not guaranteed to converge to an equilibrium or global optimum. The diagnostic tile distances and private exposure are measurements, never feedback. The optional blind batch changes allocation seed, while the separate quantitative replication changes furnishing seed. The actual floor images were inspected independently; an interactive browser test of the floor zoom and reveal overlays was not performed. The renderer reuses the existing tested gallery layout and common zoom controls.

Experiment 1 and 2 artifacts, the playable game and the local furnishing implementation are unchanged. The only shared lab-source change is to allow the existing independent physical audit/measure functions to accept a supplied allocation and audit; their default experiment-two behavior remains intact. No Git state was modified.
