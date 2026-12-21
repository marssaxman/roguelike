# Placement catalogue experiment — comparative analysis

## Matched complete towers

One fresh process per tower and condition, alternating order. Each process warms on the same separate synthetic case. Timing includes architecture, analysis, exposure, allocation, local generation and compact record construction. Independent evaluation, serialization, rendering and audit are outside the timer. Peak RSS is the process high-water mark at the end of timed generation.

| Seed | A seconds | B seconds | A/B | A first floor | B first floor | A peak MiB | B peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 10.49 | 1.745 | 6.01 | 1.879 | 0.5328 | 51.34 | 41.36 |
| 42 | 12.76 | 2.026 | 6.296 | 2.09 | 0.5732 | 52.11 | 42.41 |
| 109 | 11.88 | 1.707 | 6.96 | 1.811 | 0.5692 | 51.14 | 40.75 |
| 17 | 11.72 | 1.942 | 6.037 | 1.593 | 0.6461 | 50.95 | 40.9 |
| 53 | 12.57 | 2.224 | 5.649 | 2.091 | 0.5657 | 52.39 | 42.54 |
| 83 | 13.56 | 2.017 | 6.723 | 2.731 | 0.6608 | 51.78 | 40.95 |
| 131 | 12.67 | 2.157 | 5.872 | 1.9 | 0.5787 | 50.16 | 42.58 |
| 257 | 13.21 | 1.812 | 7.29 | 1.703 | 0.4744 | 51.1 | 41.6 |
| 701 | 11.17 | 1.811 | 6.168 | 2.818 | 0.6365 | 51.03 | 40.85 |
| 20261220 | 12.64 | 1.977 | 6.395 | 1.591 | 0.5281 | 51.63 | 41.96 |


## Generation distributions

Ten towers, 100 floors and 2,115 rooms per condition. Times use inclusive p95 and retain all empty rooms.

| Observation (median / p95 / max) | A | B |
| --- | --- | --- |
| Tower seconds | 12.6 / 13.41 / 13.56 | 1.96 / 2.194 / 2.224 |
| Floor seconds | 1.268 / 2.003 / 2.839 | 0.1761 / 0.2706 / 0.322 |
| Room seconds | 0.01368 / 0.242 / 1.283 | 0.003056 / 0.02705 / 0.09382 |
| Empty rooms | 0.0003588 / 0.0009308 / 0.00184 | 0.0002383 / 0.0003993 / 0.0006823 |
| Nonempty rooms | 0.03841 / 0.3198 / 1.283 | 0.006422 / 0.03309 / 0.09382 |
| Seconds/object (aggregate) | 0.01646 | 0.002132 |
| Seconds/acquisition (aggregate) | 0.02368 | 0.002994 |
| Seconds/interior tile (aggregate) | 0.00117 | 0.0001428 |


## Median complete-tower stage times

| Stage | A seconds | B seconds |
| --- | --- | --- |
| Architecture | 0.3081 | 0.3057 |
| Floor analysis | 0.1094 | 0.106 |
| Exposure | 0.05371 | 0.05388 |
| Allocation | 0.01273 | 0.01261 |
| Local generation | 12.09 | 1.398 |


## B measured search stages

Compilation combines intrinsic geometry, static preferences and reverse index construction. Assembly inclusive overlaps validation and related work and must be read separately. Context construction and other uninstrumented overhead are included in local wall time.

| Stage | All ten towers (seconds) |
| --- | --- |
| assembly_inclusive | 0.7798 |
| compile | 6.962 |
| exclusion | 0.07266 |
| influence | 1.585 |
| initialize | 0.1516 |
| inventory | 2.332 |
| record | 0.04084 |
| sample | 0.309 |
| validation | 0.3012 |


## Paired stratified comparisons

Coverage conditioning is descriptive and uses outcomes after the primary design was locked. Comparable rooms can differ in actual size, inventory and activity capacity. Speedups include avoided work, cheaper work and differences in generated content.

| Subset | Pairs | Median A/B | Aggregate A/B | A coverage | B coverage | A capacity/room | B capacity/room |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ≤25 tiles | 644 | 1.528 | 3.415 | 0.09355 | 0.0923 | 0.8913 | 0.823 |
| 26–60 | 863 | 3.515 | 6.068 | 0.1222 | 0.1259 | 2.492 | 2.343 |
| 61–100 | 481 | 7.645 | 8.503 | 0.1538 | 0.1504 | 5.177 | 4.705 |
| >100 | 127 | 9.342 | 10.99 | 0.152 | 0.1587 | 8.307 | 7.78 |
| Irregular | 0 | 0 | — | 0 | 0 | 0 | 0 |
| Rectangular | 2115 | 3.325 | 8.194 | 0.1225 | 0.1232 | 2.965 | 2.744 |
| Similar coverage | 1164 | 1.775 | 8.095 | 0.06845 | 0.06805 | 1.731 | 1.58 |
| Similar object count | 1280 | 1.925 | 6.968 | 0.07536 | 0.07702 | 1.464 | 1.426 |


## Physical and affordance quantities

Every final layout passes the same independent coordinate-based mechanical and ordinary connectivity audit. Assembly membership is verified. Later objects may change ordinary seat approaches, which are measured separately from original assembly construction.

| Measure (all primary rooms) | A | B |
| --- | --- | --- |
| Objects | 7145 | 6733 |
| Acquisitions | 4966 | 4794 |
| Occupied cells | 13721 | 13820 |
| Vacant rooms | 710 | 719 |
| Vacant room area | 21866 | 22423 |
| Ordinary reachable floor tiles | 86352 | 86108 |
| Missing positive intended activities | 1488 | 1554 |
| Secondary capacities present without intent | 680 | 670 |
| Unassociated chairs | 192 | 205 |
| Aligned bookcase pairs | 36 | 20 |
| Large unrelated touching pairs | 38 | 42 |
| All touching pairs | 3958 | 3669 |
| Assembly member chairs | 2179 | 1939 |
| Assembly chairs with final ordinary approach | 2093 | 1847 |


## Assembly provision

Every generated assembly has at least one initially approachable chair. The independent final evaluation may record a lost approach after later acquisitions, in either engine.

| Kind | A groups | A chairs/group | A reachable/group | A zero final approach | B groups | B chairs/group | B reachable/group | B zero final approach |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| dining set | 358 | 5.198 | 4.972 | 1 | 320 | 5.028 | 4.756 | 3 |
| writing station | 318 | 1 | 0.9843 | 5 | 330 | 1 | 0.9848 | 5 |


## Independently accessible interaction positions

Mean accessible positions per physical object, independently re-evaluated from serialized arrangements.

| Measure | A | B |
| --- | --- | --- |
| accessible_standing_positions | 1.899 | 2.001 |
| accessible_seated_positions | 0.6528 | 0.6183 |


## Arrangement descriptors

Distances are cardinal footprint separations, with missing partners omitted and sample counts explicit. Clear table perimeter excludes all occupied cells. No desirability score enters evaluation.

| Measurement | A | B |
| --- | --- | --- |
| Table perimeter clear fraction | 0.6653 (n=865) | 0.6857 (n=840) |
| Table side clearance imbalance | 0.6538 (n=865) | 0.6636 (n=840) |
| Range-to-nearest-table footprint distance (tiles) | 3.466 (n=238) | 3.43 (n=244) |
| Stand-to-nearest-bed footprint distance (tiles) | 3.523 (n=155) | 2.932 (n=133) |
| Mean footprint coverage | 0.1225 | 0.1232 |
| Largest ordinary empty component / room area | 0.8741 | 0.8717 |
| Densest quadrant / total occupied cells (nonempty) | 0.5783 | 0.5903 |
| Bedside stands nearer head | 66 | 64 |
| Bedside stands nearer foot | 79 | 58 |
| Bedside stands equidistant | 10 | 11 |


## Intended and realized activity

Activity intensity is a demand input and cannot be interpreted as a count of physical facilities. Realized scores and capacities have independent meanings.

| Activity | Identical intended total | A capacity | B capacity | A mean score | B mean score | A missing | B missing |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cooking | 452.2 | 220 | 226 | 0.05565 | 0.05487 | 256 | 253 |
| eating | 452.2 | 1847 | 1588 | 0.117 | 0.1119 | 151 | 159 |
| reading | 301.4 | 462 | 407 | 0.09925 | 0.09204 | 270 | 294 |
| writing | 301.4 | 313 | 325 | 0.06931 | 0.07282 | 225 | 206 |
| sleeping | 452.2 | 463 | 452 | 0.06948 | 0.06557 | 183 | 201 |
| bathing | 301.4 | 372 | 359 | 0.05562 | 0.05271 | 158 | 172 |
| lounging | 452.2 | 944 | 871 | 0.08907 | 0.0852 | 171 | 181 |
| storage | 301.4 | 1649 | 1575 | 0.2475 | 0.2423 | 74 | 88 |


## Physical vocabulary

| Kind | A count | B count |
| --- | --- | --- |
| range | 279 | 269 |
| worktable | 865 | 840 |
| cupboard | 624 | 614 |
| bookcase | 658 | 648 |
| desk | 318 | 330 |
| chair | 2565 | 2326 |
| bed | 331 | 299 |
| bedside stand | 176 | 172 |
| bathtub | 224 | 207 |
| washstand | 151 | 160 |
| settee | 278 | 245 |
| armchair | 267 | 263 |
| chest | 409 | 360 |


## Physical size distribution

| Kind and catalogue dimensions | A | B |
| --- | --- | --- |
| armchair/(1, 1) | 267 | 263 |
| bathtub/(1, 2) | 118 | 99 |
| bathtub/(1, 3) | 106 | 108 |
| bed/(1, 2) | 199 | 139 |
| bed/(2, 3) | 132 | 160 |
| bedside stand/(1, 1) | 176 | 172 |
| bookcase/(1, 1) | 175 | 99 |
| bookcase/(1, 2) | 120 | 142 |
| bookcase/(1, 3) | 123 | 127 |
| bookcase/(1, 4) | 122 | 142 |
| bookcase/(1, 6) | 80 | 85 |
| bookcase/(1, 8) | 38 | 53 |
| chair/(1, 1) | 2565 | 2326 |
| chest/(1, 1) | 222 | 146 |
| chest/(1, 2) | 187 | 214 |
| cupboard/(1, 1) | 624 | 614 |
| desk/(1, 1) | 318 | 330 |
| range/(1, 1) | 279 | 269 |
| settee/(1, 2) | 146 | 115 |
| settee/(1, 3) | 132 | 130 |
| washstand/(1, 1) | 151 | 160 |
| worktable/(1, 1) | 147 | 91 |
| worktable/(1, 2) | 127 | 121 |
| worktable/(1, 3) | 108 | 137 |
| worktable/(1, 4) | 123 | 106 |
| worktable/(1, 6) | 74 | 68 |
| worktable/(1, 8) | 43 | 52 |
| worktable/(2, 3) | 82 | 93 |
| worktable/(2, 4) | 76 | 75 |
| worktable/(2, 6) | 52 | 59 |
| worktable/(2, 8) | 33 | 38 |


## Variety

Mean pairwise cosine within floors excludes zero vectors, then weights each floor equally. Across-tower profiles measure capacity composition rather than exact geometry.

| Measure | A | B |
| --- | --- | --- |
| Inventory | 0.2706 | 0.2735 |
| Realized capacity | 0.2763 | 0.2615 |
| Across-tower capacity composition cosine | 0.9896 | 0.9878 |


## Independent furnishing replication

| Tower | Floor | Method | Rooms | Identical physical records | Mean absolute coverage change | Capacity cosine | Primary capacity | Replication capacity |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 42 | 8 | A | 8 | 0 | 0.1038 | 0.4213 | 39 | 21 |
| 42 | 8 | B | 8 | 0 | 0.03942 | 0.9221 | 29 | 34 |
| 6 | 6 | A | 12 | 2 | 0.06873 | 0.3612 | 39 | 35 |
| 6 | 6 | B | 12 | 1 | 0.08164 | 0.4805 | 45 | 52 |
| 109 | 3 | A | 32 | 10 | 0.06524 | 0.463 | 68 | 80 |
| 109 | 3 | B | 32 | 9 | 0.07268 | 0.4933 | 71 | 77 |
| 83 | 1 | A | 36 | 9 | 0.0622 | 0.5109 | 103 | 105 |
| 83 | 1 | B | 36 | 10 | 0.06764 | 0.391 | 86 | 65 |


## Controlled architecture scaling

One matched seed per geometry/demand pair. Rectangles have both fixed total 3 and realistic density .03, irregular stress cases use realistic density. The junction uses 12 separate neighboring rooms with protected openings. These are deliberately demanding diagnostic inputs, not a representative population sample.

| Shape | Demand | Tiles | Bounding area | Wall frontage | Degree | A seconds | B seconds | A objects | B objects | B compiled | B validations |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| rect-3x5 | fixed | 15 | 15 | 12 | 0 | 0.02843 | 0.004808 | 4 | 5 | 43 | 5 |
| rect-3x5 | scaled | 15 | 15 | 12 | 0 | 0.01099 | 0.002675 | 1 | 3 | 22 | 3 |
| rect-5x5 | fixed | 25 | 25 | 16 | 0 | 0.01864 | 0.004542 | 2 | 3 | 38 | 7 |
| rect-5x5 | scaled | 25 | 25 | 16 | 0 | 0.01263 | 0.004335 | 2 | 3 | 63 | 3 |
| rect-7x7 | fixed | 49 | 49 | 24 | 0 | 0.184 | 0.01965 | 12 | 11 | 286 | 12 |
| rect-7x7 | scaled | 49 | 49 | 24 | 0 | 0.1305 | 0.0221 | 5 | 10 | 376 | 13 |
| rect-9x9 | fixed | 81 | 81 | 32 | 0 | 0.2001 | 0.0155 | 9 | 5 | 316 | 5 |
| rect-9x9 | scaled | 81 | 81 | 32 | 0 | 0.2009 | 0.02161 | 9 | 5 | 334 | 5 |
| rect-11x11 | fixed | 121 | 121 | 40 | 0 | 0.6288 | 0.07376 | 15 | 19 | 1172 | 23 |
| rect-11x11 | scaled | 121 | 121 | 40 | 0 | 0.7738 | 0.02294 | 20 | 12 | 300 | 29 |
| rect-15x15 | fixed | 225 | 225 | 56 | 0 | 0.4168 | 0.09303 | 8 | 10 | 1828 | 10 |
| rect-15x15 | scaled | 225 | 225 | 56 | 0 | 0.5606 | 0.1967 | 8 | 23 | 3097 | 23 |
| rect-21x21 | fixed | 441 | 441 | 80 | 0 | 5.509 | 0.3742 | 15 | 28 | 7227 | 28 |
| rect-21x21 | scaled | 441 | 441 | 80 | 0 | 10.05 | 0.2499 | 32 | 21 | 5438 | 21 |
| L | scaled | 72 | 121 | 40 | 0 | 0.2064 | 0.01674 | 10 | 9 | 336 | 11 |
| alcove | scaled | 79 | 99 | 36 | 0 | 0.1239 | 0.04622 | 6 | 12 | 880 | 36 |
| pillar | scaled | 117 | 121 | 56 | 0 | 0.1499 | 0.0132 | 7 | 4 | 243 | 4 |
| neck | scaled | 86 | 98 | 50 | 0 | 0.0971 | 0.03032 | 5 | 7 | 632 | 8 |
| two-necks | scaled | 95 | 119 | 68 | 0 | 0.3108 | 0.05872 | 14 | 16 | 1003 | 50 |
| long | scaled | 63 | 63 | 44 | 0 | 0.1929 | 0.02388 | 12 | 10 | 312 | 42 |
| junction | scaled | 81 | 81 | 12 | 12 | 0.1448 | 0.03761 | 8 | 12 | 588 | 18 |


## Instrumented seed-42 operations

Separate untimed instrumentation wraps the production candidate inspector, score function, component method and potential-seat function. Component call sites distinguish mechanical inspection, ordinary and other queries. The inspector includes early geometry rejection, so the component count measures actual floods more closely.

| Operation | A | B |
| --- | --- | --- |
| complete_scores | 75817 | 0 |
| component_assemblies.py:<genexpr> | 97824 | 0 |
| component_assemblies.py:potential | 18897 | 0 |
| component_circulation.py:critical | 1006 | 933 |
| component_circulation.py:missing_after | 5369 | 187 |
| component_circulation.py:reached_after | 1395 | 229 |
| component_geometry.py:__init__ | 1545 | 734 |
| component_geometry.py:inspect | 80334 | 565 |
| components | 206370 | 2648 |
| inspections | 194287 | 948 |
| potential_seat_queries | 18897 | 0 |


## Exact inspector rejection reasons

B counts include rejected provisional chairs. An exact illegal primary is removed monotonically; we count such removals separately. The experiment does not revalidate discarded candidates to determine how many would subsequently become legal.

| Reason | A seed 42 | B seed 42 | B all primary rooms |
| --- | --- | --- | --- |
| BLOCKS_ACCESS | 1192 | 19 | 294 |
| BLOCKS_CIRCULATION | 730 | 127 | 654 |
| CIRCULATION_ENDPOINT | 8067 | 0 | 0 |
| ISOLATES_FLOOR | 1003 | 12 | 123 |
| LANDING | 377 | 0 | 0 |
| NEEDS_WALL | 2862 | 0 | 0 |
| NO_FREE_FACE | 913 | 37 | 330 |
| OCCUPIED | 24821 | 0 | 0 |
| OUTSIDE_ROOM | 68444 | 0 | 0 |
| UNREACHABLE_FACE | 15 | 0 | 2 |
| WORKING_FACE | 4882 | 0 | 0 |


## B catalogue operation totals

A single exclusion bit operation can remove many candidates. Counts of IDs excluded and operations sampled are different measures. Monotonic rejections count only exact primary rejection; failed assemblies retain the primary and reject it for the current attempt.

| Counter | Value |
| --- | --- |
| access_contexts | 6915 |
| acquisitions | 4794 |
| candidate_bytes | 90779392 |
| compiled | 232887 |
| compiled_kinds | 3677 |
| excluded | 97133 |
| exhausted_sizes | 346 |
| failed_assemblies | 42 |
| geometric_anchors | 430069 |
| index_bytes | 13883524 |
| inventory_retries | 13 |
| monotonic_rejects | 877 |
| objects | 6733 |
| partitions | 4388 |
| placement_draws | 5713 |
| placement_retries | 919 |
| sampled_weights | 237447 |
| seat_tests | 2145 |
| size_retries | 333 |
| validations | 8384 |
| Largest partition | 434 |
| Largest room catalogue | 1609 |
| Mean compiled kinds/room | 1.739 |
| Exact validations/physical object | 1.245 |
| Excluded candidate IDs/acquisition | 20.26 |


## Isolated memory probes

tracemalloc runs separately from timing. Retained Python allocations include the returned room and statistics and residual interpreter allocations. Primary RSS uses untraced generation; B candidate/index byte estimates omit shared coordinate objects.

| Method | Room | Objects | Baseline RSS MiB | Peak RSS MiB | Traced peak MiB | Traced retained MiB |
| --- | --- | --- | --- | --- | --- | --- |
| A | assembly | 42 | 41.48 | 62.11 | 9.487 | 0.2134 |
| A | rect-21x21 | 28 | 38.77 | 168.9 | 51.89 | 0.2302 |
| A | rect-5x5 | 1 | 38.48 | 40.08 | 0.9487 | 0.1089 |
| B | assembly | 28 | 41.65 | 42.07 | 0.8665 | 0.09613 |
| B | rect-21x21 | 47 | 38.55 | 54.03 | 6.791 | 0.117 |
| B | rect-5x5 | 4 | 38.41 | 38.66 | 0.1795 | 0.07821 |


## Sequential process memory

Separately run three successive towers in each process and discard complete results before the next. Python allocator arenas may retain high-water memory after room and record objects are released.

| Method | Seed | Initial RSS MiB | With result MiB | After release MiB | Lifetime peak MiB |
| --- | --- | --- | --- | --- | --- |
| A | 6 | 38.48 | 55.23 | 55.23 | 55.23 |
| A | 42 | 38.48 | 56.39 | 56.39 | 56.39 |
| A | 109 | 38.48 | 56.39 | 56.39 | 56.39 |
| B | 6 | 38.51 | 47.07 | 47.07 | 47.07 |
| B | 42 | 38.51 | 49.16 | 48.33 | 49.16 |
| B | 109 | 38.51 | 48.33 | 48.33 | 49.16 |


## Synthetic vocabulary scaling

An isolated 21×21 room benchmark using 13 fixed offering draws and five deterministic repetitions. Inactive variants have zero demand; eligible variants split unit total selection weight. Physically identical variants share shape geometry and distinct variants introduce new rectangular shape families. Eager builds all eligible geometry, lazy builds elected geometry. This benchmark exercises mask erosion, reverse indices and inventory iteration only. It does not emulate complete A or B engines with artificial enum extensions.

| Registered | Eligible | Distinct shapes | Inventory ms | Eager geometry ms | Lazy geometry ms | Eager partitions | Lazy partitions |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 13 | 13 | False | 0.07414 | 19.36 | 12.54 | 13 | 8 |
| 13 | 13 | True | 0.07234 | 18.74 | 11.28 | 13 | 8 |
| 13 | 13 | False | 0.07499 | 19.73 | 12.51 | 13 | 8 |
| 13 | 13 | True | 0.07345 | 18.8 | 11.73 | 13 | 8 |
| 26 | 13 | False | 0.08436 | 19.11 | 12.04 | 13 | 8 |
| 26 | 13 | True | 0.08429 | 18.64 | 11.47 | 13 | 8 |
| 26 | 26 | False | 0.1161 | 19.14 | 12.76 | 13 | 9 |
| 26 | 26 | True | 0.118 | 46.2 | 19.31 | 26 | 10 |
| 52 | 13 | False | 0.1096 | 19.8 | 14.38 | 13 | 8 |
| 52 | 13 | True | 0.1094 | 18.87 | 11.64 | 13 | 8 |
| 52 | 52 | False | 0.208 | 19.53 | 13.16 | 13 | 9 |
| 52 | 52 | True | 0.211 | 123.1 | 30.63 | 52 | 11 |
| 104 | 13 | False | 0.1514 | 19.19 | 12.41 | 13 | 8 |
| 104 | 13 | True | 0.1516 | 18.71 | 11.13 | 13 | 8 |
| 104 | 104 | False | 0.3971 | 19.15 | 11.66 | 13 | 8 |
| 104 | 104 | True | 0.4026 | 366.9 | 46.73 | 104 | 12 |
| 200 | 13 | False | 0.269 | 21.49 | 12.73 | 13 | 8 |
| 200 | 13 | True | 0.2681 | 20.39 | 12.7 | 13 | 8 |
| 200 | 200 | False | 0.7457 | 20.34 | 12.01 | 13 | 8 |
| 200 | 200 | True | 0.777 | 920.9 | 58.54 | 200 | 12 |


## Repeated diagnostic workloads

| Tower | Floor | Room | A median seconds | B median seconds |
| --- | --- | --- | --- | --- |
| 257 | 2 | 11 | 1.297 | 0.0501 |
| 42 | 8 | all | 0.6138 | 0.07327 |
| 42 | 1 | all | 1.71 | 0.2334 |


## Profile call attribution

cProfile is separate from wall-time benchmarks. Tower profile covers the complete runner; floor_run and furnishing functions isolate generation from independent evaluation. Cumulative times overlap nested calls.

| Method | Workload | Function | Calls | Self seconds | Cumulative seconds |
| --- | --- | --- | --- | --- | --- |
| A | tower | inventory.py:furnish_room | 235 | 0.221 | 20.78 |
| A | tower | placement_experiment.py:floor_run | 10 | 0.0006333 | 20.76 |
| A | tower | placement.py:evaluate_poses | 2002 | 0.008859 | 15.18 |
| A | tower | space.py:score | 75960 | 1.059 | 6.487 |
| A | tower | geometry.py:inspect | 194901 | 1.695 | 5.534 |
| A | tower | connectivity.py:component | 207855 | 2.236 | 2.236 |
| A | tower | assemblies.py:potential_seats | 19038 | 0.01379 | 1.619 |
| A | tower | inventory.py:decision_weights | 766 | 0.13 | 1.585 |
| A | tower | activities.py:room_affordances | 1000 | 0.01872 | 0.3683 |
| A | tower | activities.py:score | 1872 | 0.0005264 | 0.0005264 |
| A | room | inventory.py:furnish_room | 1 | 0.01328 | 1.953 |
| A | room | placement.py:evaluate_poses | 63 | 0.0003882 | 1.051 |
| A | room | assemblies.py:potential_seats | 4026 | 0.003236 | 0.5799 |
| A | room | connectivity.py:component | 42420 | 0.5611 | 0.5611 |
| A | room | space.py:score | 4480 | 0.0809 | 0.5133 |
| A | room | geometry.py:inspect | 14555 | 0.111 | 0.4064 |
| A | room | inventory.py:decision_weights | 10 | 0.002133 | 0.04374 |
| A | room | activities.py:room_affordances | 10 | 0.0002472 | 0.008998 |
| B | tower | engine.py:furnish | 235 | 0.02091 | 2.821 |
| B | tower | placement_experiment.py:floor_run | 10 | 0.0005016 | 2.817 |
| B | tower | engine.py:acquire | 525 | 0.009826 | 1.987 |
| B | tower | catalogue.py:compile | 572 | 0.4152 | 1.371 |
| B | tower | demand.py:demand_weights | 758 | 0.0717 | 0.4321 |
| B | tower | catalogue.py:_influence | 2445 | 0.2781 | 0.3608 |
| B | tower | activities.py:room_affordances | 992 | 0.01634 | 0.3435 |
| B | tower | catalogue.py:commit | 523 | 0.01035 | 0.3192 |
| B | tower | catalogue.py:sample | 664 | 0.007643 | 0.202 |
| B | tower | engine.py:grow_assembly | 78 | 0.005775 | 0.1439 |
| B | tower | geometry.py:inspect | 961 | 0.01249 | 0.04977 |
| B | tower | connectivity.py:component | 3010 | 0.03127 | 0.03127 |
| B | tower | activities.py:score | 1872 | 0.0005193 | 0.0005193 |
| B | room | engine.py:furnish | 1 | 0.0002883 | 0.08713 |
| B | room | engine.py:acquire | 6 | 0.0001914 | 0.0664 |
| B | room | catalogue.py:compile | 7 | 0.01074 | 0.03152 |
| B | room | engine.py:grow_assembly | 4 | 0.0007374 | 0.02293 |
| B | room | catalogue.py:_influence | 84 | 0.01159 | 0.01505 |
| B | room | catalogue.py:commit | 6 | 0.000323 | 0.01139 |
| B | room | demand.py:demand_weights | 7 | 0.0009118 | 0.008246 |
| B | room | catalogue.py:sample | 6 | 0.0001166 | 0.006614 |
| B | room | activities.py:room_affordances | 7 | 0.0001823 | 0.006108 |
| B | room | geometry.py:inspect | 49 | 0.000348 | 0.003657 |
| B | room | connectivity.py:component | 98 | 0.001685 | 0.001685 |


## Separate calibration records

Calibration used independent synthetic geometry/seed combinations. All cases audited and settings were frozen before primary generation.

| Method | Rooms | Objects | Capacities | Seconds |
| --- | --- | --- | --- | --- |
| A | 12 | 109 | 101 | 3.172 |
| B | 12 | 118 | 102 | 0.3803 |


## Interpretation and limitations

Across the matched towers, aggregate timed generation A/B is 6.32×.
The measured complete medians are 12.605 s and
1.960 s. A generates 7,145 objects
and B generates 6,733, with aggregate footprint coverage 13.7%
and 13.8%. Across individual matched rooms, B takes less elapsed time in 1,983 of 2,115 cases. The number of physical objects differs in 1,258 room pairs. Aggregate summed capacities are 6,270 and 5,803.
These describe different physical layouts. The time per placed object
and comparable coverage/count strata help separate reduced local work from
changes in the amount of content. The matched rooms within five percentage points of equal coverage have an aggregate A/B local time ratio of 8.10. The inspector and component counters
measure actual search work on a matched tower independently of those timings.

B pays catalogue compilation and influence costs only for considered
kinds/sizes, retains reverse indices until room completion, and replaces
full hypothetical clearance scoring with bounded local fields. Its
monotonic policy sacrifices occasionally recoverable candidates. Size
selection, geometric preferences and assembly growth alter the physical
distribution as well as performance. Read the activity-specific capacities,
spatial descriptors and independent replications alongside the timing
tables. Neither the influence field nor aggregate capacity constitutes an
aesthetic objective. The human paired reviews must inform any production
decision. This is a small deterministic sample with architecture-level
dependence. The synthetic vocabulary results isolate mechanisms and cannot
predict full-engine performance with actual future furniture definitions.

The instrumented seed-42 run performs 194,287 A inspections and 948 B inspections, with 206,370 and 2,648 bitboard component calls. A's full hypothetical candidate scores number 75,817; B's field sampling has a different meaning and its sampled weights are counted separately. At whole-cohort scale, B compiles on average 1.74 distinct physical kinds per room and excludes 20.3 candidate IDs per successful acquisition on average (including late-partition exclusions). This directly tests avoided work. The capacity changes by activity are shown separately in the activity table. Aggregate capacity can obscure changes in provision of particular facilities.

The mean clear-table-edge fraction is 0.665 in A and 0.686 in B; the largest ordinary empty component as a fraction of room area averages 0.874 and 0.872. These quantities depend on the entire arrangement and physical density. Clear space, empty components and table-edge imbalance cannot distinguish intentional vacancy from incidental unused space. The paired density strata and graphical reviews are essential for interpreting these results.

The phase measurements include lightweight counters and clocks for B,
while detailed A search counts are captured in a separate instrumented
run. Python object memory estimates are shallow; traced allocation and
process RSS are complementary. Profiles and benchmarks use single-process,
single-threaded ordinary Python and the project dependency versions.

## Reveal mapping and local measurements

| Gallery | Pair | Anonymous ID | Method | Case provenance | Intended (C/E/R/W/S/B/L/St) | Capacity (same order) | Objects | Local seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blind-rooms.html | 1 | R-4271E1 | A | {"tower":6,"level":5,"room":15,"variant":0} | 0.438/0/2.614/0/0/0/0/0.5326 | 0/0/0/0/0/0/0/0 | 0 | 0.001447 |
| blind-rooms.html | 1 | R-BD096B | B | {"tower":6,"level":5,"room":15,"variant":0} | 0.438/0/2.614/0/0/0/0/0.5326 | 0/0/1/1/0/0/0/6 | 11 | 0.04396 |
| blind-rooms.html | 2 | R-B863E0 | B | {"tower":42,"level":7,"room":5,"variant":0} | 0.609/0/2.133/0.05303/3.59/0.1026/0/0 | 0/2/3/1/5/0/0/4 | 15 | 0.07807 |
| blind-rooms.html | 2 | R-811DB8 | A | {"tower":42,"level":7,"room":5,"variant":0} | 0.609/0/2.133/0.05303/3.59/0.1026/0/0 | 0/1/3/2/4/0/0/6 | 17 | 0.5351 |
| blind-rooms.html | 3 | R-CF4583 | B | {"tower":6,"level":1,"room":36,"variant":0} | 0/0/0/0/0/0/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.0002264 |
| blind-rooms.html | 3 | R-768205 | A | {"tower":6,"level":1,"room":36,"variant":0} | 0/0/0/0/0/0/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.0003819 |
| blind-rooms.html | 4 | R-A6C03E | A | {"tower":42,"level":2,"room":25,"variant":0} | 0/0/0/0/2.414/0/0/4.921 | 0/0/0/0/1/0/0/3 | 4 | 0.04522 |
| blind-rooms.html | 4 | R-BF5847 | B | {"tower":42,"level":2,"room":25,"variant":0} | 0/0/0/0/2.414/0/0/4.921 | 0/0/0/0/2/0/0/3 | 4 | 0.01204 |
| blind-rooms.html | 5 | R-6A6FC0 | B | {"tower":6,"level":1,"room":1,"variant":0} | 0/0.8287/0/0/0/0/0/0.292 | 0/8/0/0/0/0/0/0 | 9 | 0.005778 |
| blind-rooms.html | 5 | R-BEED83 | A | {"tower":6,"level":1,"room":1,"variant":0} | 0/0.8287/0/0/0/0/0/0.292 | 0/3/0/0/0/0/0/1 | 5 | 0.07118 |
| blind-rooms.html | 6 | R-CE83C1 | B | {"tower":6,"level":1,"room":5,"variant":0} | 0/0/0/0/0/0/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.0002275 |
| blind-rooms.html | 6 | R-DD7AB0 | A | {"tower":6,"level":1,"room":5,"variant":0} | 0/0/0/0/0/0/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.000405 |
| blind-rooms.html | 7 | R-BDC660 | A | {"tower":257,"level":1,"room":10,"variant":0} | 3.279/6.58/0/0/0/0.116/0/0 | 0/6/0/0/0/0/0/0 | 10 | 0.2472 |
| blind-rooms.html | 7 | R-7D4481 | B | {"tower":257,"level":1,"room":10,"variant":0} | 3.279/6.58/0/0/0/0.116/0/0 | 1/4/0/0/0/0/0/0 | 7 | 0.01081 |
| blind-rooms.html | 8 | R-DE22CB | A | {"tower":6,"level":1,"room":9,"variant":0} | 0/0/0/0/0/0.1047/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.0007519 |
| blind-rooms.html | 8 | R-A0B34D | B | {"tower":6,"level":1,"room":9,"variant":0} | 0/0/0/0/0/0.1047/0/0 | 0/0/0/0/0/1/0/0 | 1 | 0.001485 |
| blind-rooms.html | 9 | R-00B43C | B | {"tower":257,"level":1,"room":22,"variant":0} | 0/0/0/0/0/4.897/0/0 | 0/0/0/0/0/3/0/2 | 6 | 0.01044 |
| blind-rooms.html | 9 | R-C1804B | A | {"tower":257,"level":1,"room":22,"variant":0} | 0/0/0/0/0/4.897/0/0 | 0/0/0/0/0/3/0/2 | 7 | 0.04181 |
| blind-rooms.html | 10 | R-E26809 | A | {"tower":17,"level":1,"room":4,"variant":0} | 7.629/0/0/0/0/0/0/0 | 1/0/0/0/0/0/0/1 | 4 | 0.02054 |
| blind-rooms.html | 10 | R-1CDA7E | B | {"tower":17,"level":1,"room":4,"variant":0} | 7.629/0/0/0/0/0/0/0 | 1/0/0/0/0/0/0/1 | 4 | 0.004504 |
| blind-rooms.html | 11 | R-BF250F | B | {"tower":109,"level":1,"room":30,"variant":0} | 0.5328/0/0/0/0/0/0.08503/0 | 1/0/0/0/0/0/0/2 | 4 | 0.01104 |
| blind-rooms.html | 11 | R-7998BC | A | {"tower":109,"level":1,"room":30,"variant":0} | 0.5328/0/0/0/0/0/0.08503/0 | 1/0/0/0/0/0/0/0 | 2 | 0.08611 |
| blind-rooms.html | 12 | R-E67DC7 | A | {"tower":6,"level":6,"room":8,"variant":0} | 0/2.854/0/0.1839/0.9105/0/1.978/0 | 0/7/0/0/0/0/0/1 | 11 | 0.6902 |
| blind-rooms.html | 12 | R-5B79AB | B | {"tower":6,"level":6,"room":8,"variant":0} | 0/2.854/0/0.1839/0.9105/0/1.978/0 | 0/9/0/0/4/0/1/0 | 20 | 0.05723 |
| blind-rooms.html | 13 | R-D93AD3 | A | {"tower":257,"level":3,"room":32,"variant":0} | 0/0/4.759/3.361/0/0.9779/0/0 | 0/0/1/1/0/1/0/2 | 5 | 0.052 |
| blind-rooms.html | 13 | R-8C2B9B | B | {"tower":257,"level":3,"room":32,"variant":0} | 0/0/4.759/3.361/0/0.9779/0/0 | 0/0/2/1/0/1/0/3 | 8 | 0.02059 |
| blind-rooms.html | 14 | R-20816D | A | {"tower":42,"level":8,"room":8,"variant":0} | 1.035/0/0.07982/0/2.004/1.241/0/0.1622 | 0/0/0/0/1/1/0/1 | 5 | 0.1562 |
| blind-rooms.html | 14 | R-BD370D | B | {"tower":42,"level":8,"room":8,"variant":0} | 1.035/0/0.07982/0/2.004/1.241/0/0.1622 | 1/0/0/0/1/2/0/4 | 10 | 0.0346 |
| blind-rooms.html | 15 | R-81BCBE | A | {"tower":20261220,"level":2,"room":29,"variant":0} | 6.426/0.06509/1.945/0.5793/0/0/4.315/0 | 1/0/0/0/0/0/8/1 | 7 | 0.2185 |
| blind-rooms.html | 15 | R-B0A859 | B | {"tower":20261220,"level":2,"room":29,"variant":0} | 6.426/0.06509/1.945/0.5793/0/0/4.315/0 | 3/5/4/1/0/0/4/3 | 19 | 0.06431 |
| blind-rooms.html | 16 | R-8650F3 | A | {"tower":20261220,"level":1,"room":14,"variant":0} | 0/0/0/5.125/0/0/0/0 | 0/0/2/2/0/0/0/3 | 8 | 0.0571 |
| blind-rooms.html | 16 | R-7CFE3F | B | {"tower":20261220,"level":1,"room":14,"variant":0} | 0/0/0/5.125/0/0/0/0 | 0/0/2/2/0/0/0/2 | 7 | 0.009755 |
| blind-rooms.html | 17 | R-109525 | B | {"tower":6,"level":1,"room":14,"variant":0} | 0/0/0.9866/0/0/0/0/0.5505 | 0/0/0/0/0/0/0/0 | 0 | 0.0005682 |
| blind-rooms.html | 17 | R-BB9EF6 | A | {"tower":6,"level":1,"room":14,"variant":0} | 0/0/0.9866/0/0/0/0/0.5505 | 0/0/1/0/0/0/0/3 | 4 | 0.07516 |
| blind-rooms.html | 18 | R-494570 | B | {"tower":131,"level":1,"room":14,"variant":0} | 0.7052/0.1452/0.2532/0/7.801/0.8541/0/0 | 0/0/0/0/0/0/0/1 | 13 | 0.0518 |
| blind-rooms.html | 18 | R-F0CFE7 | A | {"tower":131,"level":1,"room":14,"variant":0} | 0.7052/0.1452/0.2532/0/7.801/0.8541/0/0 | 0/8/0/0/3/0/0/0 | 13 | 0.2182 |
| blind-rooms.html | 19 | R-A6FFB5 | A | {"tower":109,"level":2,"room":3,"variant":0} | 0/5.136/0.05149/0/0/0/7.137/0 | 0/9/0/0/0/0/3/0 | 12 | 0.1123 |
| blind-rooms.html | 19 | R-668EFC | B | {"tower":109,"level":2,"room":3,"variant":0} | 0/5.136/0.05149/0/0/0/7.137/0 | 0/7/0/0/0/0/1/1 | 10 | 0.0103 |
| blind-rooms.html | 20 | R-731E95 | B | {"tower":6,"level":1,"room":35,"variant":0} | 0/0/0/0.3471/0/0/0.05848/0 | 0/0/0/1/0/0/0/0 | 2 | 0.001872 |
| blind-rooms.html | 20 | R-0D906B | A | {"tower":6,"level":1,"room":35,"variant":0} | 0/0/0/0.3471/0/0/0.05848/0 | 0/0/0/1/0/0/1/0 | 4 | 0.02122 |
| blind-rooms.html | 21 | R-08943F | B | {"tower":6,"level":2,"room":16,"variant":0} | 0/0/0/0/0/0/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.0001623 |
| blind-rooms.html | 21 | R-EBF920 | A | {"tower":6,"level":2,"room":16,"variant":0} | 0/0/0/0/0/0/0/0 | 0/0/0/0/0/0/0/0 | 0 | 0.0002338 |
| blind-rooms.html | 22 | R-E6DE4C | A | {"tower":109,"level":9,"room":1,"variant":0} | 0.7495/0.6741/0.6818/0.5426/0.887/0.1342/0.1229/0.2024 | 2/11/0/0/1/1/0/2 | 22 | 0.9399 |
| blind-rooms.html | 22 | R-A4D2DC | B | {"tower":109,"level":9,"room":1,"variant":0} | 0.7495/0.6741/0.6818/0.5426/0.887/0.1342/0.1229/0.2024 | 1/3/0/1/0/0/0/0 | 10 | 0.03075 |
| blind-rooms.html | 23 | R-05BD2E | B | {"tower":109,"level":1,"room":24,"variant":0} | 0/6.793/0.5959/0/0/0/0/0 | 0/7/1/0/0/0/0/2 | 16 | 0.01776 |
| blind-rooms.html | 23 | R-C31225 | A | {"tower":109,"level":1,"room":24,"variant":0} | 0/6.793/0.5959/0/0/0/0/0 | 0/8/0/0/0/0/0/0 | 9 | 0.1592 |
| blind-rooms.html | 24 | R-5EB47A | B | {"tower":109,"level":3,"room":19,"variant":0} | 0/6.176/0/0/0/0.214/0/0 | 0/3/0/0/0/0/0/0 | 4 | 0.002403 |
| blind-rooms.html | 24 | R-C028B1 | A | {"tower":109,"level":3,"room":19,"variant":0} | 0/6.176/0/0/0/0.214/0/0 | 0/4/0/0/0/0/0/0 | 7 | 0.02711 |
| blind-floors.html | 1 | F-4ECCD4 | B | {"tower":83,"level":1,"room":null,"variant":0} | 7.646/7.645/5.097/5.097/7.645/5.097/7.645/5.097 | 3/19/10/10/7/4/14/19 | 102 | 0.2068 |
| blind-floors.html | 1 | F-3D205F | A | {"tower":83,"level":1,"room":null,"variant":0} | 7.646/7.645/5.097/5.097/7.645/5.097/7.645/5.097 | 8/26/7/5/10/3/16/28 | 125 | 2.271 |
| blind-floors.html | 2 | F-EC5AF0 | B | {"tower":257,"level":2,"room":null,"variant":0} | 7.758/7.758/5.172/5.172/7.758/5.172/7.758/5.172 | 4/25/7/3/3/9/13/29 | 105 | 0.208 |
| blind-floors.html | 2 | F-8BE263 | A | {"tower":257,"level":2,"room":null,"variant":0} | 7.758/7.758/5.172/5.172/7.758/5.172/7.758/5.172 | 6/37/7/6/8/9/16/26 | 137 | 2.805 |
| blind-floors.html | 3 | F-1F9D48 | B | {"tower":6,"level":6,"room":null,"variant":0} | 3.078/3.078/2.052/2.052/3.078/2.052/3.078/2.052 | 2/9/2/5/6/3/4/14 | 63 | 0.1579 |
| blind-floors.html | 3 | F-A32CB0 | A | {"tower":6,"level":6,"room":null,"variant":0} | 3.078/3.078/2.052/2.052/3.078/2.052/3.078/2.052 | 2/8/4/4/3/3/1/14 | 47 | 1.165 |
| blind-floors.html | 4 | F-B30C80 | A | {"tower":17,"level":10,"room":null,"variant":0} | 0.3555/0.3555/0.237/0.237/0.3555/0.237/0.3555/0.237 | 0/0/0/1/2/1/0/0 | 7 | 0.05036 |
| blind-floors.html | 4 | F-6B3B41 | B | {"tower":17,"level":10,"room":null,"variant":0} | 0.3555/0.3555/0.237/0.237/0.3555/0.237/0.3555/0.237 | 0/1/0/0/2/2/0/1 | 9 | 0.01782 |
| blind-floors.html | 5 | F-D996ED | B | {"tower":42,"level":7,"room":null,"variant":0} | 4.072/4.072/2.715/2.715/4.072/2.715/4.072/2.715 | 3/13/4/3/9/3/13/13 | 68 | 0.189 |
| blind-floors.html | 5 | F-A1357E | A | {"tower":42,"level":7,"room":null,"variant":0} | 4.072/4.072/2.715/2.715/4.072/2.715/4.072/2.715 | 3/13/10/4/4/4/7/17 | 68 | 1.305 |
| blind-floors.html | 6 | F-F346E4 | B | {"tower":42,"level":8,"room":null,"variant":0} | 2.07/2.07/1.38/1.38/2.07/1.38/2.07/1.38 | 1/8/0/2/1/2/3/12 | 36 | 0.06923 |
| blind-floors.html | 6 | F-2BC0E3 | A | {"tower":42,"level":8,"room":null,"variant":0} | 2.07/2.07/1.38/1.38/2.07/1.38/2.07/1.38 | 0/12/5/1/1/1/9/10 | 39 | 0.6082 |
| blind-floors.html | 7 | F-3AFF32 | B | {"tower":701,"level":5,"room":null,"variant":0} | 4.378/4.379/2.919/2.919/4.378/2.919/4.378/2.919 | 3/18/2/2/7/4/3/9 | 65 | 0.1373 |
| blind-floors.html | 7 | F-55165E | A | {"tower":701,"level":5,"room":null,"variant":0} | 4.378/4.379/2.919/2.919/4.378/2.919/4.378/2.919 | 3/15/4/0/8/8/4/15 | 68 | 1.176 |
| blind-floors.html | 8 | F-D0EB82 | A | {"tower":109,"level":3,"room":null,"variant":0} | 6.835/6.835/4.557/4.557/6.835/4.557/6.835/4.557 | 1/23/4/6/5/7/4/18 | 90 | 0.954 |
| blind-floors.html | 8 | F-C503C5 | B | {"tower":109,"level":3,"room":null,"variant":0} | 6.835/6.835/4.557/4.557/6.835/4.557/6.835/4.557 | 2/11/5/4/7/2/9/31 | 87 | 0.178 |
| blind-stress.html | 1 | S-21E896 | B | {"shape":"alcove","scaled":true,"seed":509325} | 0.3555/0.3555/0.237/0.237/0.3555/0.237/0.3555/0.237 | 0/0/0/0/1/1/2/5 | 12 | 0.04622 |
| blind-stress.html | 1 | S-D4D32E | A | {"shape":"alcove","scaled":true,"seed":509325} | 0.3555/0.3555/0.237/0.237/0.3555/0.237/0.3555/0.237 | 0/1/0/0/0/0/3/2 | 6 | 0.1239 |
| blind-stress.html | 2 | S-B16ABF | A | {"shape":"two-necks","scaled":true,"seed":509328} | 0.4275/0.4275/0.285/0.285/0.4275/0.285/0.4275/0.285 | 0/9/0/0/0/1/0/1 | 14 | 0.3108 |
| blind-stress.html | 2 | S-F2DF8E | B | {"shape":"two-necks","scaled":true,"seed":509328} | 0.4275/0.4275/0.285/0.285/0.4275/0.285/0.4275/0.285 | 2/4/3/1/2/0/1/1 | 16 | 0.05872 |
| blind-stress.html | 3 | S-A532C3 | B | {"shape":"pillar","scaled":true,"seed":509326} | 0.5265/0.5265/0.351/0.351/0.5265/0.351/0.5265/0.351 | 0/0/1/0/0/0/0/2 | 4 | 0.0132 |
| blind-stress.html | 3 | S-D515BF | A | {"shape":"pillar","scaled":true,"seed":509326} | 0.5265/0.5265/0.351/0.351/0.5265/0.351/0.5265/0.351 | 0/0/0/0/1/0/5/1 | 7 | 0.1499 |
| blind-stress.html | 4 | S-57638C | A | {"shape":"neck","scaled":true,"seed":509327} | 0.387/0.387/0.258/0.258/0.387/0.258/0.387/0.258 | 0/0/0/1/1/1/2/0 | 5 | 0.0971 |
| blind-stress.html | 4 | S-6EB3C5 | B | {"shape":"neck","scaled":true,"seed":509327} | 0.387/0.387/0.258/0.258/0.387/0.258/0.387/0.258 | 1/0/0/0/1/1/2/1 | 7 | 0.03032 |
| blind-stress.html | 5 | S-1AE844 | A | {"tower":257,"level":2,"room":11,"variant":0} | 0/5.041/0.1738/0/0/0/0.6836/0 | 0/33/0/0/0/0/0/0 | 42 | 1.283 |
| blind-stress.html | 5 | S-57FFCB | B | {"tower":257,"level":2,"room":11,"variant":0} | 0/5.041/0.1738/0/0/0/0.6836/0 | 0/22/3/0/0/0/0/2 | 28 | 0.04717 |
| blind-stress.html | 6 | S-7DEAA4 | B | {"shape":"rect-3x5","scaled":true,"seed":509317} | 0.0675/0.0675/0.045/0.045/0.0675/0.045/0.0675/0.045 | 0/0/0/0/0/0/0/3 | 3 | 0.002675 |
| blind-stress.html | 6 | S-963906 | A | {"shape":"rect-3x5","scaled":true,"seed":509317} | 0.0675/0.0675/0.045/0.045/0.0675/0.045/0.0675/0.045 | 0/0/0/0/0/0/0/0 | 1 | 0.01099 |
| blind-stress.html | 7 | S-8BEA00 | A | {"shape":"long","scaled":true,"seed":509329} | 0.2835/0.2835/0.189/0.189/0.2835/0.189/0.2835/0.189 | 2/3/0/0/1/0/3/2 | 12 | 0.1929 |
| blind-stress.html | 7 | S-1D6C0B | B | {"shape":"long","scaled":true,"seed":509329} | 0.2835/0.2835/0.189/0.189/0.2835/0.189/0.2835/0.189 | 0/2/1/0/0/0/1/3 | 10 | 0.02388 |
| blind-stress.html | 8 | S-E2C59F | A | {"shape":"junction","scaled":true,"seed":509330} | 0.3645/0.3645/0.243/0.243/0.3645/0.243/0.3645/0.243 | 1/2/0/1/0/0/0/1 | 8 | 0.1448 |
| blind-stress.html | 8 | S-3831D5 | B | {"shape":"junction","scaled":true,"seed":509330} | 0.3645/0.3645/0.243/0.243/0.3645/0.243/0.3645/0.243 | 0/4/0/1/2/0/0/1 | 12 | 0.03761 |
| blind-stress.html | 9 | S-C81746 | A | {"shape":"rect-21x21","scaled":true,"seed":509323} | 1.984/1.984/1.323/1.323/1.984/1.323/1.984/1.323 | 1/12/6/1/2/2/4/5 | 32 | 10.05 |
| blind-stress.html | 9 | S-CA6672 | B | {"shape":"rect-21x21","scaled":true,"seed":509323} | 1.984/1.984/1.323/1.323/1.984/1.323/1.984/1.323 | 0/6/3/0/1/2/3/5 | 21 | 0.2499 |
| blind-replication.html | 1 | X-3DF1B7 | B | {"tower":109,"level":3,"room":19,"variant":1} | 0/6.176/0/0/0/0.214/0/0 | 0/2/0/0/0/0/0/0 | 5 | 0.00359 |
| blind-replication.html | 1 | X-FE367B | A | {"tower":109,"level":3,"room":19,"variant":1} | 0/6.176/0/0/0/0.214/0/0 | 0/3/0/0/0/0/0/1 | 5 | 0.01804 |
| blind-replication.html | 2 | X-B5CA27 | A | {"tower":6,"level":6,"room":6,"variant":1} | 0.04714/0.0238/0.03371/0/0.2618/0/0/1.74 | 0/0/0/0/1/0/0/4 | 5 | 0.08455 |
| blind-replication.html | 2 | X-648E55 | B | {"tower":6,"level":6,"room":6,"variant":1} | 0.04714/0.0238/0.03371/0/0.2618/0/0/1.74 | 0/0/0/0/0/0/0/0 | 1 | 0.003424 |
| blind-replication.html | 3 | X-06675E | B | {"tower":83,"level":1,"room":16,"variant":1} | 0.1622/0/0/2.064/1.206/0.06812/0/3.356 | 0/0/0/0/0/0/0/3 | 5 | 0.008079 |
| blind-replication.html | 3 | X-164F5C | A | {"tower":83,"level":1,"room":16,"variant":1} | 0.1622/0/0/2.064/1.206/0.06812/0/3.356 | 0/0/0/1/0/1/0/5 | 12 | 0.1006 |
| blind-replication.html | 4 | X-687A5F | B | {"tower":83,"level":1,"room":9,"variant":1} | 2.231/0.07114/0/0/0/0/1.518/0 | 1/0/0/0/0/0/1/1 | 5 | 0.01541 |
| blind-replication.html | 4 | X-B03064 | A | {"tower":83,"level":1,"room":9,"variant":1} | 2.231/0.07114/0/0/0/0/1.518/0 | 3/1/1/0/0/0/4/3 | 11 | 0.1583 |
| blind-replication.html | 5 | X-7108EC | A | {"tower":109,"level":3,"room":11,"variant":1} | 0/0/0/0.1837/0/0/0/1.529 | 0/0/0/0/0/0/0/4 | 4 | 0.03244 |
| blind-replication.html | 5 | X-9E6399 | B | {"tower":109,"level":3,"room":11,"variant":1} | 0/0/0/0.1837/0/0/0/1.529 | 0/0/1/1/0/0/0/5 | 8 | 0.0167 |
| blind-replication.html | 6 | X-75C504 | A | {"tower":83,"level":1,"room":10,"variant":1} | 0/0.5987/0.1893/2.163/0/0/3.439/0.02913 | 0/0/1/2/0/0/5/4 | 12 | 0.2547 |
| blind-replication.html | 6 | X-635258 | B | {"tower":83,"level":1,"room":10,"variant":1} | 0/0.5987/0.1893/2.163/0/0/3.439/0.02913 | 0/6/1/1/0/0/0/2 | 12 | 0.0347 |
| blind-replication.html | 7 | X-7587FB | A | {"tower":42,"level":8,"room":1,"variant":1} | 0.07947/1.43/0.1265/0.04819/0/0/1.959/0 | 0/0/0/1/0/0/3/0 | 4 | 0.02845 |
| blind-replication.html | 7 | X-38BB1F | B | {"tower":42,"level":8,"room":1,"variant":1} | 0.07947/1.43/0.1265/0.04819/0/0/1.959/0 | 0/8/3/0/0/0/4/2 | 15 | 0.02212 |
| blind-replication.html | 8 | X-7C860E | A | {"tower":42,"level":8,"room":6,"variant":1} | 0/0/0/1.235/0/0/0/0.08736 | 0/0/2/2/0/0/0/1 | 5 | 0.03744 |
| blind-replication.html | 8 | X-C6C6F4 | B | {"tower":42,"level":8,"room":6,"variant":1} | 0/0/0/1.235/0/0/0/0.08736 | 0/0/0/1/0/0/0/0 | 2 | 0.003709 |
| blind-replication.html | 9 | X-D84447 | A | {"tower":42,"level":8,"room":8,"variant":1} | 1.035/0/0.07982/0/2.004/1.241/0/0.1622 | 0/0/0/0/0/0/0/0 | 2 | 0.09157 |
| blind-replication.html | 9 | X-1A0FA8 | B | {"tower":42,"level":8,"room":8,"variant":1} | 1.035/0/0.07982/0/2.004/1.241/0/0.1622 | 1/1/0/0/2/0/0/1 | 8 | 0.02671 |
| blind-replication.html | 10 | X-7262C6 | A | {"tower":109,"level":3,"room":6,"variant":1} | 0/0/1.49/0/0/0/0.356/0 | 0/0/3/0/0/0/0/4 | 7 | 0.1143 |
| blind-replication.html | 10 | X-A1B796 | B | {"tower":109,"level":3,"room":6,"variant":1} | 0/0/1.49/0/0/0/0.356/0 | 0/0/2/1/0/0/7/3 | 10 | 0.03065 |
| blind-replication.html | 11 | X-6FB1A6 | B | {"tower":6,"level":6,"room":12,"variant":1} | 0/0/1.555/0.6563/0.8383/0/0.1177/0.2232 | 0/0/1/1/2/0/0/3 | 8 | 0.02843 |
| blind-replication.html | 11 | X-8D6C64 | A | {"tower":6,"level":6,"room":12,"variant":1} | 0/0/1.555/0.6563/0.8383/0/0.1177/0.2232 | 0/1/1/0/2/0/0/1 | 6 | 0.149 |
| blind-replication.html | 12 | X-BA3EF9 | B | {"tower":6,"level":6,"room":8,"variant":1} | 0/2.854/0/0.1839/0.9105/0/1.978/0 | 0/10/0/1/2/0/2/3 | 18 | 0.04485 |
| blind-replication.html | 12 | X-F240D4 | A | {"tower":6,"level":6,"room":8,"variant":1} | 0/2.854/0/0.1839/0.9105/0/1.978/0 | 0/5/2/0/0/0/3/2 | 10 | 0.6068 |

