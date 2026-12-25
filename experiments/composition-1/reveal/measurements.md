# Measurements

All primary rows use generator 10, furnishing 2, ten 49×49 stories and the default room stream. The unit is a matched architectural room unless specified. Full values and physical records are in data/. The [method](METHOD.md) defines the measures. The [interpretation](REPORT.md) discusses their limitations.

## Cohort and occupancy

| Mode | Rooms | Area | Objects | Tiles occupied | Coverage | Bare tiles | Empty rooms | Empty area | Zero intent | Sparse nonempty |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |
| B | 2098 | 99146 | 6723 | 13723 | 13.8% | 85423 | 724 | 22.6% | 592 | 162 |
| C | 2098 | 99146 | 6690 | 13761 | 13.9% | 85385 | 724 | 22.6% | 592 | 162 |
| D | 2098 | 99146 | 6723 | 13723 | 13.8% | 85423 | 724 | 22.6% | 592 | 162 |

## Vacancy by room area

| Area | Rooms | Interior tiles | Zero intent | Empty rooms A / B / C / D |
| --- | --- | --- | --- | --- |
| 1–22 | 704 | 12900 | 370 | 419 / 419 / 419 / 419 |
| 23–65 | 784 | 33952 | 184 | 244 / 244 / 244 / 244 |
| 66–110 | 489 | 37653 | 35 | 55 / 55 / 55 / 55 |
| 111–1000 | 121 | 14641 | 3 | 6 / 6 / 6 / 6 |

## Composition and contact

| Mode | Large pairs | Touching | Rooms affected / eligible | Unrelated contacts | Long tables | Parallel touching | Parallel gap 1 | Spanning risk | Mean depth | Mean imbalance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 391 | 55 | 49 / 232 | 410 | 422 | 8 | 11 | 50 | 2.094 | 2.110 |
| B | 368 | 43 | 41 / 222 | 371 | 419 | 10 | 4 | 43 | 2.170 | 1.855 |
| C | 373 | 45 | 43 / 236 | 345 | 419 | 6 | 5 | 49 | 2.107 | 1.315 |
| D | 368 | 12 | 12 / 222 | 167 | 419 | 4 | 9 | 42 | 2.295 | 1.192 |

## Clearance and use

| Mode | Usable table edge | Bed edge | Standing | Comfortable | Chairs usable | ≥2 exits | Assembly seats | Lost seats | Shared seats | Clear recorded face |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 81.6% | 78.1% | 12937 | 10631 | 2251 | 1565 | 1920 | 54 | 373 | 84.9% |
| B | 85.3% | 83.0% | 13257 | 10924 | 2326 | 1677 | 1974 | 34 | 408 | 85.1% |
| C | 89.5% | 87.3% | 13913 | 11779 | 2335 | 1782 | 1976 | 30 | 446 | 86.1% |
| D | 90.6% | 87.7% | 14320 | 12212 | 2331 | 1786 | 1974 | 29 | 441 | 86.2% |

## Circulation and maneuvering

| Mode | Endpoint pairs | Extra steps | Worst extra | New cuts | Loops | Dead ends | Wide floor | Largest wide, median | Remote floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6101 | 3010 | 26 | 2376 | 50700 | 1455 | 92.0% | 32.0 | 76.1% |
| B | 6101 | 3160 | 28 | 2442 | 50112 | 1465 | 91.9% | 32.0 | 75.5% |
| C | 6101 | 2788 | 24 | 2313 | 49193 | 1293 | 91.7% | 29.0 | 74.2% |
| D | 6101 | 2772 | 22 | 2268 | 49135 | 1409 | 92.0% | 30.0 | 74.1% |

## Spatial distribution in furnished rooms of 49+ tiles

| Mode | Rooms | Offset | Internal offset | Peak excess | Remote patch | Excess >20 points + vacancy | Excess >30 points + vacancy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 924 | 0.134 | 0.172 | 0.239 | 34.0 | 418 | 208 |
| B | 924 | 0.124 | 0.148 | 0.233 | 33.0 | 398 | 168 |
| C | 924 | 0.095 | 0.069 | 0.201 | 29.0 | 289 | 80 |
| D | 924 | 0.104 | 0.085 | 0.206 | 30.0 | 314 | 105 |

Both columns require at least 30% of room area to be remote from furniture. The 20-point threshold is exploratory. The 30-point column recomputes the intended crowded_open flag directly from excess, remote and area. The stored flag is invalid because the component search consumed the remote set before the flag was evaluated. See [the corrected room keys](crowding.json) and the [method](METHOD.md).

## Demand and realized capacities

| Activity | Total intent | Rooms with intent | A | B | C | D |
| --- | --- | --- | --- | --- | --- | --- |
| cooking | 446.16 | 440 | 213 | 207 | 218 | 218 |
| eating | 446.16 | 416 | 1632 | 1703 | 1700 | 1719 |
| reading | 297.44 | 417 | 410 | 421 | 482 | 471 |
| writing | 297.44 | 420 | 299 | 317 | 313 | 318 |
| sleeping | 446.16 | 412 | 459 | 455 | 450 | 455 |
| bathing | 297.44 | 370 | 369 | 391 | 367 | 392 |
| lounging | 446.16 | 428 | 928 | 919 | 915 | 929 |
| storage | 297.44 | 415 | 1561 | 1580 | 1585 | 1587 |

## Activity overlap and attainment

| Mode | Capacity sum | Requested room-uses | Realized requested | Unrequested realized | Assemblies | Rooms with 2+ actual uses |
| --- | --- | --- | --- | --- | --- | --- |
| A | 5871 | 3318 | 1802 | 680 | 616 | 716 |
| B | 5993 | 3318 | 1813 | 678 | 636 | 701 |
| C | 6030 | 3318 | 1810 | 696 | 636 | 719 |
| D | 6089 | 3318 | 1832 | 698 | 636 | 710 |

## Requested uses with positive capacity

| Activity | A | B | C | D |
| --- | --- | --- | --- | --- |
| cooking | 41.1% | 41.4% | 42.7% | 43.4% |
| eating | 62.5% | 61.5% | 60.6% | 61.8% |
| reading | 32.6% | 33.8% | 35.3% | 35.3% |
| writing | 47.4% | 49.0% | 48.1% | 49.0% |
| sleeping | 55.6% | 54.9% | 54.6% | 54.9% |
| bathing | 56.5% | 58.4% | 55.7% | 58.6% |
| lounging | 59.6% | 58.2% | 57.9% | 58.4% |
| storage | 80.2% | 81.2% | 82.4% | 81.4% |

## Household route probes

| Mode | Activity | Offered | Reachable | Unreached |
| --- | --- | --- | --- | --- |
| A | asleep | 1067 | 1067 | 0 |
| A | eating | 6995 | 6993 | 2 |
| A | reading | 2687 | 2687 | 0 |
| A | resting | 3179 | 3178 | 1 |
| B | asleep | 1082 | 1082 | 0 |
| B | eating | 7280 | 7280 | 0 |
| B | reading | 2710 | 2710 | 0 |
| B | resting | 3245 | 3245 | 0 |
| C | asleep | 1096 | 1095 | 1 |
| C | eating | 7717 | 7717 | 0 |
| C | reading | 2808 | 2808 | 0 |
| C | resting | 3250 | 3250 | 0 |
| D | asleep | 1087 | 1087 | 0 |
| D | eating | 7770 | 7770 | 0 |
| D | reading | 2789 | 2789 | 0 |
| D | resting | 3260 | 3260 | 0 |

These probes use the game’s route planner with an empty floor, a door-capable actor at the arrival point and the game’s actual activity opportunities. The number of opportunities includes multiple uses for a position. The detailed assessment also counts activities without a household action.

## Matched quantities and outcomes

| Mode | Subset | Rooms | Area occupied | Objects | Total capacity | Large contacts | Unrelated | Lost seats | New cuts | Usable table edge |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | All | 1374 | 13704 → 13723 | 6618 → 6723 | 5871 → 5993 | 55 → 43 | 410 → 371 | 54 → 34 | 2376 → 2442 | 81.6% → 85.3% |
| B | Matched | 1120 | 9048 → 9045 | 4327 → 4324 | 3782 → 3784 | 31 → 28 | 227 → 213 | 11 → 9 | 1411 → 1401 | 82.9% → 85.7% |
| B | Fixed | 1374 | 13704 → 13704 | 6618 → 6618 | 5871 → 5986 | 55 → 64 | 410 → 390 | 54 → 46 | 2376 → 2369 | 81.6% → 84.6% |
| C | All | 1374 | 13704 → 13761 | 6618 → 6690 | 5871 → 6030 | 55 → 45 | 410 → 345 | 54 → 30 | 2376 → 2313 | 81.6% → 89.5% |
| C | Matched | 1116 | 8960 → 8979 | 4304 → 4308 | 3789 → 3825 | 25 → 22 | 218 → 182 | 9 → 5 | 1393 → 1270 | 83.2% → 90.2% |
| C | Fixed | 1374 | 13704 → 13704 | 6618 → 6618 | 5871 → 5960 | 55 → 35 | 410 → 316 | 54 → 45 | 2376 → 2210 | 81.6% → 87.5% |
| D | All | 1374 | 13704 → 13723 | 6618 → 6723 | 5871 → 6089 | 55 → 12 | 410 → 167 | 54 → 29 | 2376 → 2268 | 81.6% → 90.6% |
| D | Matched | 1115 | 8979 → 8973 | 4289 → 4283 | 3753 → 3794 | 31 → 7 | 229 → 69 | 11 → 9 | 1395 → 1293 | 82.7% → 91.6% |
| D | Fixed | 1374 | 13704 → 13704 | 6618 → 6618 | 5871 → 6008 | 55 → 12 | 410 → 149 | 54 → 41 | 2376 → 2132 | 81.6% → 89.9% |

Arrows lead from A to the alternative in the same rooms. All requires a nonempty layout on both sides. Matched also requires coverage within five percentage points, object counts within one and capacity sums within one. Fixed holds the actual possessions and assemblies constant. Matched is a descriptive, outcome-conditioned comparison.

## Fixed inventory rearrangement

| Mode | Nonempty | Changed | Changed % | Fallback | Unchanged success | Trials | Groups changed | Access vetoes | Capacity vetoes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | 1374 | 1150 | 83.7% | 186 | 38 | 6238 | 3545 | 7 | 98 |
| C | 1374 | 880 | 64.0% | 494 | 0 | 11568 | 1320 | 2295 | 247 |
| D | 1374 | 1044 | 76.0% | 330 | 0 | 25765 | 1991 | 3828 | 219 |

Empty controls are excluded here. Fallback returns the entire original layout in B, or the original when the bounded pass accepts no move in C and D. Successful replay may reproduce the same positions. Changed includes facing or working-face differences.

## Paired changes among furnished rooms

| Mode | Comparison | Outcome | Improved | Same | Worse |
| --- | --- | --- | --- | --- | --- |
| B | Fixed | touch | 17 | 1332 | 25 |
| B | Fixed | unrelated | 118 | 1151 | 105 |
| B | Fixed | new_cuts | 252 | 886 | 236 |
| B | Fixed | lost | 8 | 1366 | 0 |
| B | Fixed | usable | 144 | 1161 | 69 |
| B | Fixed | capacity | 88 | 1286 | 0 |
| B | Fixed | satisfied | 26 | 1348 | 0 |
| C | Fixed | touch | 29 | 1335 | 10 |
| C | Fixed | unrelated | 129 | 1193 | 52 |
| C | Fixed | new_cuts | 193 | 1052 | 129 |
| C | Fixed | lost | 9 | 1365 | 0 |
| C | Fixed | usable | 175 | 1162 | 37 |
| C | Fixed | capacity | 76 | 1298 | 0 |
| C | Fixed | satisfied | 20 | 1354 | 0 |
| C | After reflow | touch | 31 | 1329 | 14 |
| C | After reflow | unrelated | 112 | 1218 | 44 |
| C | After reflow | new_cuts | 142 | 1133 | 99 |
| C | After reflow | lost | 4 | 1370 | 0 |
| C | After reflow | usable | 138 | 1208 | 28 |
| C | After reflow | capacity | 56 | 1318 | 0 |
| C | After reflow | satisfied | 10 | 1364 | 0 |
| D | Fixed | touch | 39 | 1335 | 0 |
| D | Fixed | unrelated | 225 | 1132 | 17 |
| D | Fixed | new_cuts | 260 | 942 | 172 |
| D | Fixed | lost | 13 | 1361 | 0 |
| D | Fixed | usable | 227 | 1132 | 15 |
| D | Fixed | capacity | 104 | 1270 | 0 |
| D | Fixed | satisfied | 28 | 1346 | 0 |
| D | After reflow | touch | 31 | 1341 | 2 |
| D | After reflow | unrelated | 179 | 1182 | 13 |
| D | After reflow | new_cuts | 215 | 999 | 160 |
| D | After reflow | lost | 4 | 1370 | 0 |
| D | After reflow | usable | 172 | 1193 | 9 |
| D | After reflow | capacity | 83 | 1291 | 0 |
| D | After reflow | satisfied | 19 | 1355 | 0 |

For fixed comparisons the before-state is A. For reflow it is that mode's own acquired inventory. More usable edge, capacity and satisfied room-uses count as improvements. Contacts, cuts and seat losses count in the opposite direction. A tie on a metric need not mean the two layouts agree.

## Variation between towers

| Mode | Seed | Contact rate | Unrelated contacts | Edge use | Lost seats | Capacity | New cuts |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6 | 25.0% | 37 | 76.8% | 4 | 535 | 217 |
| A | 42 | 20.5% | 49 | 82.4% | 8 | 607 | 250 |
| A | 109 | 10.0% | 26 | 87.2% | 2 | 510 | 172 |
| A | 17 | 23.1% | 36 | 80.6% | 4 | 535 | 267 |
| A | 53 | 8.3% | 38 | 81.6% | 3 | 620 | 247 |
| A | 83 | 9.1% | 47 | 82.3% | 4 | 623 | 282 |
| A | 131 | 11.4% | 46 | 81.6% | 8 | 700 | 231 |
| A | 257 | 12.2% | 43 | 83.9% | 9 | 593 | 230 |
| A | 701 | 13.9% | 35 | 82.1% | 8 | 500 | 222 |
| A | 20261220 | 13.1% | 53 | 79.2% | 4 | 648 | 258 |
| B | 6 | 13.0% | 35 | 84.8% | 3 | 570 | 226 |
| B | 42 | 13.2% | 39 | 85.3% | 4 | 620 | 228 |
| B | 109 | 16.0% | 34 | 89.4% | 2 | 541 | 184 |
| B | 17 | 8.3% | 30 | 86.0% | 0 | 525 | 276 |
| B | 53 | 4.3% | 30 | 87.7% | 3 | 643 | 265 |
| B | 83 | 10.3% | 37 | 79.2% | 8 | 627 | 254 |
| B | 131 | 9.5% | 34 | 84.5% | 5 | 693 | 252 |
| B | 257 | 14.8% | 47 | 88.9% | 1 | 628 | 260 |
| B | 701 | 12.1% | 32 | 85.5% | 5 | 488 | 230 |
| B | 20261220 | 16.7% | 53 | 82.4% | 3 | 658 | 267 |
| C | 6 | 14.7% | 36 | 86.4% | 4 | 576 | 190 |
| C | 42 | 16.3% | 40 | 87.4% | 11 | 641 | 236 |
| C | 109 | 20.0% | 28 | 91.6% | 2 | 538 | 193 |
| C | 17 | 17.6% | 36 | 88.5% | 0 | 534 | 266 |
| C | 53 | 13.2% | 32 | 91.0% | 1 | 664 | 236 |
| C | 83 | 10.9% | 37 | 88.5% | 3 | 617 | 258 |
| C | 131 | 13.8% | 38 | 91.6% | 1 | 686 | 204 |
| C | 257 | 7.3% | 42 | 90.5% | 4 | 625 | 263 |
| C | 701 | 6.7% | 20 | 89.2% | 3 | 483 | 225 |
| C | 20261220 | 5.7% | 36 | 90.0% | 1 | 666 | 242 |
| D | 6 | 4.3% | 14 | 90.5% | 1 | 579 | 230 |
| D | 42 | 2.6% | 13 | 89.4% | 3 | 628 | 220 |
| D | 109 | 4.0% | 15 | 94.3% | 2 | 550 | 170 |
| D | 17 | 12.5% | 19 | 90.1% | 0 | 534 | 239 |
| D | 53 | 2.2% | 12 | 93.4% | 3 | 659 | 270 |
| D | 83 | 2.6% | 14 | 87.2% | 6 | 635 | 235 |
| D | 131 | 0.0% | 19 | 89.6% | 5 | 702 | 239 |
| D | 257 | 0.0% | 21 | 93.6% | 1 | 639 | 207 |
| D | 701 | 0.0% | 10 | 89.3% | 5 | 495 | 210 |
| D | 20261220 | 6.2% | 30 | 88.9% | 3 | 668 | 248 |

## Furniture vocabulary

| Kind | A | B | C | D |
| --- | --- | --- | --- | --- |
| armchair | 257 | 268 | 256 | 268 |
| bathtub | 217 | 220 | 217 | 220 |
| bed | 298 | 293 | 291 | 293 |
| bedside stand | 152 | 154 | 158 | 154 |
| bookcase | 642 | 644 | 642 | 644 |
| chair | 2308 | 2360 | 2368 | 2360 |
| chest | 352 | 342 | 356 | 342 |
| cupboard | 595 | 614 | 598 | 614 |
| desk | 299 | 319 | 314 | 319 |
| range | 250 | 249 | 252 | 249 |
| settee | 270 | 264 | 262 | 264 |
| washstand | 158 | 173 | 155 | 173 |
| worktable | 820 | 823 | 821 | 823 |

## Footprints and combinations

| Mode | Different kind + size inventories | Different kind sets | Sizes of worktables | Sizes of bookcases | Mixed rooms | Single object | Exactly centered large tables |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 946 | 346 | 10 | 6 | 1117 | 230 | 1 / 617 |
| B | 931 | 352 | 10 | 6 | 1113 | 233 | 1 / 608 |
| C | 933 | 337 | 10 | 6 | 1112 | 232 | 21 / 616 |
| D | 931 | 352 | 10 | 6 | 1113 | 233 | 11 / 608 |

Centering is measured only for tables of three or more tiles. It is descriptive. Production rooms are rectangular and have odd dimensions, making exact centering impossible for an even-length table.

## Three redraws of the same six floors

| Mode | Rooms | Nonempty original | Any furnished | 3 inventories | 3 layouts | Same inventory pairs | Different positions | Capacity 1 | Capacity 2 | Capacity 3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 148 | 99 | 109 | 96 | 99 | 8 | 7 | 392 | 378 | 376 |
| B | 148 | 99 | 109 | 96 | 99 | 8 | 7 | 393 | 421 | 389 |
| C | 148 | 99 | 109 | 96 | 98 | 8 | 4 | 399 | 403 | 399 |
| D | 148 | 99 | 109 | 96 | 98 | 8 | 4 | 407 | 426 | 393 |

The redraws use variants 1–3 for seeds 42 and 109, floors 1, 5 and 8. The inventory signature is a multiset of kinds and catalogue dimensions. The layout signature also includes orientation, position and working face. Empty versus furnished counts as a difference. Identical inventory pairs exclude empty rooms.

## Isolated generation costs

| Mode | Tower s | Floor ms | Room ms | Peak RSS MiB | Initial RSS MiB, median |
| --- | --- | --- | --- | --- | --- |
| A | 1.55 / 1.87 / 1.87 | 150.94 / 233.82 / 325.39 | 2.53 / 21.07 / 98.41 | 58.52 / 59.59 / 59.59 | 54.10 |
| B | 2.07 / 2.49 / 2.49 | 210.09 / 315.01 / 479.88 | 3.06 / 31.21 / 112.38 | 58.79 / 60.02 / 60.02 | 54.31 |
| C | 3.23 / 3.89 / 3.89 | 318.86 / 515.55 / 672.23 | 4.98 / 53.99 / 191.82 | 59.44 / 60.37 / 60.37 | 54.25 |
| D | 4.32 / 5.36 / 5.36 | 455.67 / 680.64 / 929.37 | 7.42 / 76.49 / 317.01 | 59.50 / 60.75 / 60.75 | 54.41 |

Each triple gives median / p95 / maximum. P95 uses the upper observed order statistic, so it equals the maximum across ten towers. A floor includes analysis, H2, room seeds and furnishing. A tower also includes full architecture. Peak RSS is process high water after generation, including imports and warmup.

## Tower seconds by seed

| Seed | Rooms | Area | A | B | C | D |
| --- | --- | --- | --- | --- | --- | --- |
| 6 | 172 | 8516 | 1.464 | 2.485 | 3.885 | 4.961 |
| 42 | 234 | 10782 | 1.867 | 1.957 | 3.256 | 4.368 |
| 109 | 190 | 9170 | 1.299 | 1.680 | 2.475 | 3.633 |
| 17 | 196 | 9268 | 1.355 | 2.086 | 2.765 | 3.900 |
| 53 | 241 | 11261 | 1.799 | 2.122 | 3.393 | 5.358 |
| 83 | 191 | 9335 | 1.729 | 2.003 | 3.243 | 4.195 |
| 131 | 245 | 11193 | 1.653 | 2.173 | 3.407 | 4.601 |
| 257 | 205 | 10029 | 1.362 | 2.245 | 3.063 | 4.305 |
| 701 | 195 | 8991 | 1.353 | 1.688 | 2.469 | 3.497 |
| 20261220 | 229 | 10601 | 1.642 | 2.063 | 3.208 | 4.338 |

## Local cost by interior area

| Area | Rooms | A | B | C | D |
| --- | --- | --- | --- | --- | --- |
| 1–22 | 704 | 0.35 / 3.64 / 8.45 | 0.28 / 4.49 / 10.73 | 0.28 / 7.64 / 16.13 | 0.29 / 10.87 / 21.75 |
| 23–65 | 784 | 2.94 / 10.78 / 24.62 | 3.74 / 14.94 / 35.56 | 6.30 / 23.96 / 56.33 | 9.43 / 35.84 / 122.74 |
| 66–110 | 489 | 8.55 / 26.39 / 71.87 | 12.64 / 36.83 / 78.00 | 22.13 / 60.67 / 117.08 | 32.83 / 84.51 / 148.84 |
| 111–1000 | 121 | 19.78 / 55.88 / 98.41 | 27.62 / 78.12 / 112.38 | 55.72 / 127.78 / 191.82 | 79.11 / 160.29 / 317.01 |

## Local cost by realized coverage

| Mode | Occupancy | Rooms | Room ms |
| --- | --- | --- | --- |
| A | Empty | 724 | 0.30 / 0.51 / 0.82 |
| A | Under 15% | 650 | 3.96 / 15.07 / 48.18 |
| A | 15–30% | 478 | 7.29 / 30.58 / 76.97 |
| A | 30% or more | 246 | 6.54 / 31.28 / 98.41 |
| B | Empty | 724 | 0.25 / 0.42 / 1.32 |
| B | Under 15% | 651 | 5.89 / 24.68 / 72.55 |
| B | 15–30% | 478 | 9.42 / 48.60 / 88.56 |
| B | 30% or more | 245 | 9.31 / 50.65 / 112.38 |
| C | Empty | 724 | 0.25 / 0.41 / 1.13 |
| C | Under 15% | 643 | 8.72 / 37.88 / 101.35 |
| C | 15–30% | 482 | 16.49 / 80.51 / 164.80 |
| C | 30% or more | 249 | 16.62 / 76.68 / 191.82 |
| D | Empty | 724 | 0.26 / 0.43 / 0.69 |
| D | Under 15% | 651 | 14.13 / 56.86 / 317.01 |
| D | 15–30% | 478 | 25.17 / 103.91 / 197.54 |
| D | 30% or more | 245 | 21.75 / 98.88 / 180.44 |

## Most expensive room

| Mode | Seed / floor / room | Area | Objects | Tiles | Room ms |
| --- | --- | --- | --- | --- | --- |
| A | 42 / 7 / 5 | 121 | 15 | 40 | 98.41 |
| B | 6 / 1 / 27 | 121 | 30 | 49 | 112.38 |
| C | 6 / 4 / 21 | 121 | 31 | 58 | 191.82 |
| D | 53 / 7 / 13 | 121 | 6 | 13 | 317.01 |

## Experimental work counters

| Mode | Builds | Reuse | Candidates compiled | Scored | Splits | Trials | Accepted | Access vetoes | Capacity vetoes | Compile s | Reflow s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| B | 4334 | 778 | 233866 | 226022 | 0 | 0 | 0 | 0 | 0 | 6.78 | 0.00 |
| C | 7890 | 1185 | 432289 | 322013 | 6512 | 10807 | 1205 | 2108 | 171 | 12.54 | 14.38 |
| D | 7864 | 1197 | 434103 | 374305 | 0 | 25249 | 1767 | 3869 | 257 | 12.47 | 23.00 |

Compilation includes new reflow catalogues. Reflow time includes its compilation. Trials count proposals entering physical checks. B uses only sequential sampling in the primary run. The production control is uninstrumented in these timings.

## Scaling probes

| Case | Mode | Area | Objects | Tiles | Median ms | Range ms |
| --- | --- | --- | --- | --- | --- | --- |
| 3×3 | A | 9 | 3 | 4 | 2.38 | 2.27–2.70 |
| 3×3 | B | 9 | 3 | 4 | 2.60 | 2.55–2.77 |
| 3×3 | C | 9 | 3 | 4 | 4.40 | 4.33–4.71 |
| 3×3 | D | 9 | 3 | 4 | 4.04 | 3.85–4.12 |
| 7×7 | A | 49 | 18 | 26 | 14.60 | 14.56–14.77 |
| 7×7 | B | 49 | 8 | 13 | 5.07 | 4.99–5.11 |
| 7×7 | C | 49 | 12 | 20 | 14.15 | 13.92–14.40 |
| 7×7 | D | 49 | 8 | 13 | 18.13 | 17.64–18.86 |
| 11×11 | A | 121 | 21 | 40 | 37.57 | 31.94–50.76 |
| 11×11 | B | 121 | 19 | 33 | 57.86 | 55.39–61.56 |
| 11×11 | C | 121 | 16 | 24 | 72.67 | 71.35–72.86 |
| 11×11 | D | 121 | 19 | 33 | 144.45 | 141.82–150.74 |
| 15×15 | A | 225 | 32 | 74 | 64.71 | 63.37–65.77 |
| 15×15 | B | 225 | 21 | 39 | 121.14 | 118.38–125.08 |
| 15×15 | C | 225 | 21 | 53 | 232.38 | 226.61–248.78 |
| 15×15 | D | 225 | 21 | 39 | 296.71 | 296.63–310.92 |
| 21×21 | A | 441 | 22 | 47 | 170.82 | 167.23–218.57 |
| 21×21 | B | 441 | 22 | 47 | 315.14 | 284.03–390.88 |
| 21×21 | C | 441 | 22 | 47 | 597.05 | 542.84–604.24 |
| 21×21 | D | 441 | 22 | 47 | 688.31 | 615.78–694.51 |
| sparse | A | 121 | 17 | 25 | 16.93 | 16.09–17.51 |
| sparse | B | 121 | 17 | 25 | 23.21 | 21.12–24.55 |
| sparse | C | 121 | 17 | 25 | 81.96 | 68.11–92.35 |
| sparse | D | 121 | 17 | 25 | 67.35 | 65.95–67.96 |
| dense | A | 121 | 15 | 26 | 25.78 | 24.65–26.94 |
| dense | B | 121 | 32 | 70 | 100.09 | 92.17–139.15 |
| dense | C | 121 | 21 | 44 | 150.16 | 134.46–165.07 |
| dense | D | 121 | 32 | 70 | 140.51 | 139.86–142.67 |

## Separate allocation and catalogue probes

| Case | Mode | Peak KiB | Live blocks | Retained KiB | Partitions | Reuses | Candidates | Profiled compile ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 11×11 | A | 687.1 | 1002 | 53.9 | 6 | 1 | 741 | 83.3 |
| 11×11 | B | 920.9 | 1057 | 56.4 | 5 | 0 | 919 | 101.3 |
| 11×11 | C | 545.8 | 1495 | 88.7 | 4 | 0 | 696 | 81.0 |
| 11×11 | D | 993.2 | 2096 | 130.1 | 10 | 0 | 1838 | 205.0 |
| dense | A | 522.7 | 822 | 43.0 | 5 | 0 | 539 | 77.4 |
| dense | B | 1803.6 | 1105 | 59.0 | 13 | 2 | 1513 | 235.4 |
| dense | C | 1342.6 | 1670 | 108.3 | 16 | 1 | 2224 | 281.7 |
| dense | D | 1831.9 | 2483 | 170.3 | 18 | 3 | 2309 | 389.7 |

Tracemalloc captures Python allocations during one room and reports blocks still live at the snapshot. The separately profiled compilation uses a Python trace hook. Neither instrumented measurement is included in tower timings.

## Stress cases

| Case | Interior | Mode | Objects | Occupied | Capacity | Usable / edge | Lost seats | Contacts | New cuts | Moves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Limited choices | 9 | A | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Limited choices | 9 | B | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Limited choices | 9 | C | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Limited choices | 9 | D | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Narrow dining | 21 | A | 3 | 5 | 2 | 0 / 0 | 0 | 0 | 4 | 0 |
| Narrow dining | 21 | B | 8 | 10 | 4 | 0 / 0 | 0 | 0 | 7 | 0 |
| Narrow dining | 21 | C | 8 | 10 | 5 | 0 / 0 | 0 | 0 | 7 | 0 |
| Narrow dining | 21 | D | 8 | 10 | 4 | 0 / 0 | 0 | 0 | 7 | 0 |
| Long gallery | 45 | A | 7 | 8 | 6 | 0 / 0 | 0 | 0 | 6 | 0 |
| Long gallery | 45 | B | 7 | 8 | 6 | 0 / 0 | 0 | 0 | 6 | 0 |
| Long gallery | 45 | C | 7 | 8 | 5 | 0 / 0 | 0 | 0 | 6 | 1 |
| Long gallery | 45 | D | 7 | 8 | 6 | 0 / 0 | 0 | 0 | 6 | 2 |
| Narrow bedroom | 28 | A | 6 | 13 | 7 | 0 / 0 | 0 | 0 | 6 | 0 |
| Narrow bedroom | 28 | B | 4 | 10 | 5 | 0 / 0 | 0 | 0 | 5 | 0 |
| Narrow bedroom | 28 | C | 6 | 14 | 6 | 0 / 0 | 0 | 0 | 7 | 0 |
| Narrow bedroom | 28 | D | 4 | 10 | 5 | 0 / 0 | 0 | 0 | 5 | 1 |
| Compact dining | 49 | A | 4 | 11 | 3 | 10 / 12 | 0 | 0 | 0 | 0 |
| Compact dining | 49 | B | 4 | 11 | 3 | 12 / 12 | 0 | 0 | 0 | 0 |
| Compact dining | 49 | C | 4 | 11 | 3 | 12 / 12 | 0 | 0 | 0 | 0 |
| Compact dining | 49 | D | 4 | 11 | 3 | 12 / 12 | 0 | 0 | 0 | 2 |
| Narrow workroom | 77 | A | 14 | 25 | 12 | 15 / 16 | 0 | 0 | 7 | 0 |
| Narrow workroom | 77 | B | 18 | 34 | 22 | 15 / 16 | 0 | 0 | 13 | 0 |
| Narrow workroom | 77 | C | 14 | 25 | 12 | 15 / 16 | 0 | 0 | 0 | 1 |
| Narrow workroom | 77 | D | 18 | 34 | 22 | 16 / 16 | 0 | 0 | 13 | 2 |
| Great hall | 285 | A | 10 | 23 | 8 | 14 / 14 | 0 | 0 | 1 | 0 |
| Great hall | 285 | B | 10 | 23 | 8 | 14 / 14 | 0 | 0 | 1 | 0 |
| Great hall | 285 | C | 10 | 23 | 9 | 14 / 14 | 0 | 0 | 1 | 2 |
| Great hall | 285 | D | 10 | 23 | 8 | 14 / 14 | 0 | 0 | 0 | 4 |
| L-shaped parlor | 110 | A | 20 | 41 | 19 | 18 / 22 | 0 | 0 | 18 | 0 |
| L-shaped parlor | 110 | B | 17 | 39 | 16 | 19 / 22 | 1 | 1 | 10 | 0 |
| L-shaped parlor | 110 | C | 22 | 54 | 26 | 18 / 22 | 0 | 1 | 12 | 3 |
| L-shaped parlor | 110 | D | 17 | 39 | 19 | 20 / 22 | 0 | 0 | 5 | 3 |
| Recess | 103 | A | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 0 | 0 |
| Recess | 103 | B | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 1 | 0 |
| Recess | 103 | C | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 0 | 1 |
| Recess | 103 | D | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 0 | 3 |
| Pillar | 139 | A | 17 | 39 | 18 | 25 / 28 | 0 | 0 | 7 | 0 |
| Pillar | 139 | B | 18 | 40 | 15 | 26 / 28 | 0 | 0 | 0 | 0 |
| Pillar | 139 | C | 17 | 39 | 17 | 26 / 28 | 0 | 0 | 6 | 2 |
| Pillar | 139 | D | 18 | 40 | 18 | 26 / 28 | 0 | 0 | 0 | 2 |
| Two bays | 93 | A | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 0 |
| Two bays | 93 | B | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 0 |
| Two bays | 93 | C | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 1 |
| Two bays | 93 | D | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 2 |
| Six openings | 143 | A | 18 | 43 | 16 | 25 / 28 | 0 | 0 | 4 | 0 |
| Six openings | 143 | B | 19 | 44 | 19 | 24 / 24 | 0 | 0 | 4 | 0 |
| Six openings | 143 | C | 16 | 40 | 13 | 26 / 28 | 0 | 1 | 9 | 3 |
| Six openings | 143 | D | 19 | 44 | 21 | 24 / 24 | 0 | 0 | 1 | 4 |
| Clustered doors | 135 | A | 19 | 40 | 19 | 26 / 26 | 0 | 0 | 11 | 0 |
| Clustered doors | 135 | B | 31 | 66 | 29 | 41 / 44 | 0 | 0 | 9 | 0 |
| Clustered doors | 135 | C | 21 | 41 | 22 | 20 / 20 | 0 | 0 | 3 | 2 |
| Clustered doors | 135 | D | 31 | 66 | 29 | 41 / 44 | 0 | 0 | 9 | 0 |
| Banquet | 195 | A | 38 | 76 | 34 | 56 / 58 | 2 | 0 | 7 | 0 |
| Banquet | 195 | B | 34 | 70 | 36 | 58 / 58 | 0 | 0 | 11 | 0 |
| Banquet | 195 | C | 44 | 95 | 53 | 69 / 82 | 1 | 0 | 29 | 1 |
| Banquet | 195 | D | 34 | 70 | 36 | 58 / 58 | 0 | 0 | 11 | 1 |
| Dormitory | 165 | A | 7 | 34 | 8 | 19 / 20 | 0 | 1 | 0 | 0 |
| Dormitory | 165 | B | 7 | 34 | 8 | 19 / 20 | 0 | 1 | 0 | 0 |
| Dormitory | 165 | C | 7 | 34 | 8 | 18 / 20 | 0 | 0 | 0 | 2 |
| Dormitory | 165 | D | 7 | 34 | 8 | 20 / 20 | 0 | 0 | 0 | 2 |
| Study and lounge | 143 | A | 12 | 34 | 16 | 23 / 24 | 0 | 0 | 6 | 0 |
| Study and lounge | 143 | B | 25 | 59 | 32 | 24 / 24 | 0 | 1 | 18 | 0 |
| Study and lounge | 143 | C | 21 | 56 | 29 | 23 / 24 | 0 | 0 | 5 | 2 |
| Study and lounge | 143 | D | 25 | 59 | 35 | 24 / 24 | 0 | 1 | 5 | 1 |
| Library | 143 | A | 21 | 34 | 20 | 11 / 12 | 0 | 0 | 1 | 0 |
| Library | 143 | B | 21 | 37 | 20 | 12 / 12 | 0 | 0 | 4 | 0 |
| Library | 143 | C | 21 | 37 | 21 | 12 / 12 | 0 | 0 | 0 | 3 |
| Library | 143 | D | 21 | 37 | 22 | 12 / 12 | 0 | 0 | 1 | 3 |
| Kitchen and dining | 143 | A | 20 | 52 | 15 | 44 / 46 | 1 | 0 | 6 | 0 |
| Kitchen and dining | 143 | B | 23 | 55 | 19 | 43 / 46 | 0 | 0 | 16 | 0 |
| Kitchen and dining | 143 | C | 19 | 47 | 15 | 40 / 42 | 0 | 0 | 4 | 4 |
| Kitchen and dining | 143 | D | 23 | 55 | 19 | 44 / 46 | 0 | 0 | 6 | 4 |
| Room for two tables | 165 | A | 4 | 18 | 2 | 18 / 26 | 0 | 1 | 0 | 0 |
| Room for two tables | 165 | B | 4 | 18 | 2 | 18 / 26 | 0 | 1 | 0 | 0 |
| Room for two tables | 165 | C | 4 | 18 | 2 | 20 / 26 | 0 | 1 | 0 | 1 |
| Room for two tables | 165 | D | 4 | 18 | 2 | 26 / 26 | 0 | 0 | 0 | 2 |
| Crowded end | 187 | A | 6 | 21 | 5 | 14 / 22 | 0 | 1 | 0 | 0 |
| Crowded end | 187 | B | 6 | 21 | 5 | 17 / 22 | 0 | 0 | 0 | 4 |
| Crowded end | 187 | C | 6 | 21 | 5 | 18 / 22 | 0 | 1 | 0 | 4 |
| Crowded end | 187 | D | 6 | 21 | 5 | 22 / 22 | 0 | 0 | 0 | 2 |

The final two cases use explicitly prescribed possessions and a legal control arrangement. Other stress rows use the stated intensity vector and seed. The full case definitions are in the lock. Treat one draw per geometry as an illustration.

## Calibration record

| Run | Mode | Rooms | Objects | Tiles | Large contacts | Pairs | Usable edge | Lost seats | Capacity | New cuts | Moves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| pilot | A | 149 | 425 | 843 | 4 | 11 | 84.2% | 1 | 387 | 199 | 0 |
| pilot | B | 149 | 461 | 899 | 2 | 15 | 86.9% | 2 | 410 | 230 | 0 |
| pilot | C | 149 | 457 | 878 | 3 | 13 | 88.2% | 1 | 411 | 196 | 82 |
| pilot | D | 149 | 461 | 899 | 0 | 15 | 91.0% | 1 | 417 | 204 | 168 |
| calibration | A | 149 | 425 | 843 | 4 | 11 | 84.2% | 1 | 387 | 199 | 0 |
| calibration | B | 149 | 448 | 879 | 2 | 13 | 86.0% | 1 | 394 | 225 | 0 |
| calibration | C | 149 | 461 | 882 | 3 | 14 | 88.7% | 1 | 415 | 195 | 80 |
| calibration | D | 149 | 448 | 879 | 0 | 13 | 92.1% | 1 | 402 | 199 | 113 |
