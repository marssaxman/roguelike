# Measurements

The first tables use ordinary acquisition. Later fixed comparisons substitute the full D pass on A's possessions. See [the method](METHOD.md) and [interpretation](REPORT.md).

## Cohort and occupancy

| Mode | Rooms | Area | Objects | Tiles occupied | Coverage | Bare tiles | Empty rooms | Empty area | Zero intent | Sparse nonempty |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |
| D | 2098 | 99146 | 6723 | 13723 | 13.8% | 85423 | 724 | 22.6% | 592 | 162 |
| E | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |
| F | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |
| F+ | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |

## Vacancy by room area

| Area | Rooms | Interior tiles | Zero intent | Empty rooms A / D / E / F / F+ |
| --- | --- | --- | --- | --- |
| 1–22 | 704 | 12900 | 370 | 419 / 419 / 419 / 419 / 419 |
| 23–65 | 784 | 33952 | 184 | 244 / 244 / 244 / 244 / 244 |
| 66–110 | 489 | 37653 | 35 | 55 / 55 / 55 / 55 / 55 |
| 111–1000 | 121 | 14641 | 3 | 6 / 6 / 6 / 6 / 6 |

## Composition and contact

| Mode | Large pairs | Touching | Rooms affected / eligible | Unrelated contacts | Long tables | Parallel touching | Parallel gap 1 | Spanning risk | Mean depth | Mean imbalance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 391 | 55 | 49 / 232 | 410 | 422 | 8 | 11 | 50 | 2.094 | 2.110 |
| D | 368 | 12 | 12 / 222 | 167 | 419 | 4 | 9 | 42 | 2.295 | 1.192 |
| E | 391 | 9 | 8 / 232 | 175 | 422 | 1 | 17 | 48 | 2.190 | 1.620 |
| F | 391 | 11 | 11 / 232 | 142 | 422 | 2 | 13 | 43 | 2.275 | 1.286 |
| F+ | 391 | 12 | 11 / 232 | 146 | 422 | 3 | 12 | 43 | 2.266 | 1.281 |

## Clearance and use

| Mode | Usable table edge | Bed edge | Standing | Comfortable | Chairs usable | ≥2 exits | Assembly seats | Lost seats | Shared seats | Clear recorded face |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 81.6% | 78.1% | 12937 | 10631 | 2251 | 1565 | 1920 | 54 | 373 | 84.9% |
| D | 90.6% | 87.7% | 14320 | 12212 | 2331 | 1786 | 1974 | 29 | 441 | 86.2% |
| E | 89.1% | 88.4% | 14031 | 11812 | 2259 | 1637 | 1920 | 46 | 383 | 86.5% |
| F | 89.6% | 87.0% | 14376 | 12324 | 2264 | 1674 | 1920 | 41 | 432 | 86.8% |
| F+ | 89.5% | 86.8% | 14376 | 12354 | 2264 | 1677 | 1920 | 41 | 432 | 86.7% |

## Circulation and maneuvering

| Mode | Endpoint pairs | Extra steps | Worst extra | New cuts | Loops | Dead ends | Wide floor | Largest wide, median | Remote floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6101 | 3010 | 26 | 2376 | 50700 | 1455 | 92.0% | 32.0 | 76.1% |
| D | 6101 | 2772 | 22 | 2268 | 49135 | 1409 | 92.0% | 30.0 | 74.1% |
| E | 6101 | 2740 | 24 | 2223 | 49778 | 1417 | 91.4% | 32.0 | 74.7% |
| F | 6101 | 2474 | 24 | 2128 | 49419 | 1372 | 92.1% | 32.0 | 74.2% |
| F+ | 6101 | 2014 | 24 | 2061 | 49429 | 1363 | 92.1% | 32.0 | 74.2% |

## Spatial distribution in furnished rooms of 49+ tiles

| Mode | Rooms | Offset | Internal offset | Peak excess | Remote patch | Excess >20 points + vacancy | Excess >30 points + vacancy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 924 | 0.134 | 0.172 | 0.239 | 34.0 | 418 | 208 |
| D | 924 | 0.104 | 0.085 | 0.206 | 30.0 | 314 | 105 |
| E | 924 | 0.119 | 0.142 | 0.221 | 31.0 | 360 | 160 |
| F | 924 | 0.106 | 0.093 | 0.207 | 31.0 | 321 | 128 |
| F+ | 924 | 0.106 | 0.094 | 0.208 | 31.0 | 319 | 131 |
Both thresholds require at least 30% remote area. The corrected indicator uses the 30-point threshold.

## Demand and realized capacities

| Activity | Total intent | Rooms with intent | A | D | E | F | F+ |
| --- | --- | --- | --- | --- | --- | --- | --- |
| cooking | 446.16 | 440 | 213 | 218 | 216 | 221 | 221 |
| eating | 446.16 | 416 | 1632 | 1719 | 1647 | 1656 | 1656 |
| reading | 297.44 | 417 | 410 | 471 | 424 | 480 | 479 |
| writing | 297.44 | 420 | 299 | 318 | 299 | 299 | 299 |
| sleeping | 446.16 | 412 | 459 | 455 | 459 | 459 | 459 |
| bathing | 297.44 | 370 | 369 | 392 | 369 | 371 | 371 |
| lounging | 446.16 | 428 | 928 | 929 | 931 | 935 | 935 |
| storage | 297.44 | 415 | 1561 | 1587 | 1564 | 1572 | 1572 |

## Activity overlap and attainment

| Mode | Capacity sum | Requested room-uses | Realized requested | Unrequested realized | Assemblies | Rooms with 2+ actual uses |
| --- | --- | --- | --- | --- | --- | --- |
| A | 5871 | 3318 | 1802 | 680 | 616 | 716 |
| D | 6089 | 3318 | 1832 | 698 | 636 | 710 |
| E | 5909 | 3318 | 1806 | 690 | 616 | 719 |
| F | 5993 | 3318 | 1825 | 703 | 616 | 726 |
| F+ | 5992 | 3318 | 1825 | 703 | 616 | 726 |

## Requested uses with positive capacity

| Activity | A | D | E | F | F+ |
| --- | --- | --- | --- | --- | --- |
| cooking | 41.1% | 43.4% | 41.6% | 42.7% | 42.7% |
| eating | 62.5% | 61.8% | 62.5% | 62.7% | 62.7% |
| reading | 32.6% | 35.3% | 32.6% | 34.8% | 34.8% |
| writing | 47.4% | 49.0% | 47.4% | 47.4% | 47.4% |
| sleeping | 55.6% | 54.9% | 55.6% | 55.6% | 55.6% |
| bathing | 56.5% | 58.6% | 56.5% | 56.8% | 56.8% |
| lounging | 59.6% | 58.4% | 59.8% | 59.8% | 59.8% |
| storage | 80.2% | 81.4% | 80.5% | 81.2% | 81.2% |

## Household route probes

| Mode | Activity | Offered | Reachable | Unreached |
| --- | --- | --- | --- | --- |
| A | asleep | 1067 | 1067 | 0 |
| A | eating | 6995 | 6993 | 2 |
| A | reading | 2687 | 2687 | 0 |
| A | resting | 3179 | 3178 | 1 |
| D | asleep | 1087 | 1087 | 0 |
| D | eating | 7770 | 7770 | 0 |
| D | reading | 2789 | 2789 | 0 |
| D | resting | 3260 | 3260 | 0 |
| E | asleep | 1125 | 1125 | 0 |
| E | eating | 7697 | 7697 | 0 |
| E | reading | 2703 | 2703 | 0 |
| E | resting | 3190 | 3190 | 0 |
| F | asleep | 1094 | 1094 | 0 |
| F | eating | 7748 | 7748 | 0 |
| F | reading | 2782 | 2782 | 0 |
| F | resting | 3199 | 3199 | 0 |
| F+ | asleep | 1091 | 1091 | 0 |
| F+ | eating | 7736 | 7736 | 0 |
| F+ | reading | 2781 | 2781 | 0 |
| F+ | resting | 3199 | 3199 | 0 |

These probes use the game’s route planner with an empty floor, a door-capable actor at the arrival point and the game’s actual activity opportunities. The number of opportunities includes multiple uses for a position. The detailed assessment also counts activities without a household action.

## Furniture vocabulary

| Kind | A | D | E | F | F+ |
| --- | --- | --- | --- | --- | --- |
| armchair | 257 | 268 | 257 | 257 | 257 |
| bathtub | 217 | 220 | 217 | 217 | 217 |
| bed | 298 | 293 | 298 | 298 | 298 |
| bedside stand | 152 | 154 | 152 | 152 | 152 |
| bookcase | 642 | 644 | 642 | 642 | 642 |
| chair | 2308 | 2360 | 2308 | 2308 | 2308 |
| chest | 352 | 342 | 352 | 352 | 352 |
| cupboard | 595 | 614 | 595 | 595 | 595 |
| desk | 299 | 319 | 299 | 299 | 299 |
| range | 250 | 249 | 250 | 250 | 250 |
| settee | 270 | 264 | 270 | 270 | 270 |
| washstand | 158 | 173 | 158 | 158 | 158 |
| worktable | 820 | 823 | 820 | 820 | 820 |

## Footprints and combinations

| Mode | Different kind + size inventories | Different kind sets | Sizes of worktables | Sizes of bookcases | Mixed rooms | Single object | Exactly centered large tables |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 946 | 346 | 10 | 6 | 1117 | 230 | 1 / 617 |
| D | 931 | 352 | 10 | 6 | 1113 | 233 | 11 / 608 |
| E | 946 | 346 | 10 | 6 | 1117 | 230 | 7 / 617 |
| F | 946 | 346 | 10 | 6 | 1117 | 230 | 13 / 617 |
| F+ | 946 | 346 | 10 | 6 | 1117 | 230 | 13 / 617 |

Centering is measured only for tables of three or more tiles. It is descriptive. Production rooms are rectangular and have odd dimensions, making exact centering impossible for an even-length table.

## Three redraws of the same six floors

| Mode | Rooms | Nonempty original | Any furnished | 3 inventories | 3 layouts | Same inventory pairs | Different positions | Capacity 1 | Capacity 2 | Capacity 3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 148 | 99 | 109 | 96 | 99 | 8 | 7 | 392 | 378 | 376 |
| D | 148 | 99 | 109 | 96 | 98 | 8 | 4 | 407 | 426 | 393 |
| E | 148 | 99 | 109 | 96 | 99 | 8 | 7 | 395 | 381 | 377 |
| F | 148 | 99 | 109 | 96 | 98 | 8 | 4 | 405 | 388 | 380 |
| F+ | 148 | 99 | 109 | 96 | 98 | 8 | 4 | 404 | 388 | 381 |

The redraws use variants 1–3 for seeds 42 and 109, floors 1, 5 and 8. The inventory signature is a multiset of kinds and catalogue dimensions. The layout signature also includes orientation, position and working face. Empty versus furnished counts as a difference. Identical inventory pairs exclude empty rooms.

## Fixed-inventory retention

| Measure | A | D | E | F | F+ | E retained | F retained | F+ retained |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Large contacts | 55 | 12 | 9 | 11 | 12 | 107.0% | 102.3% | 100.0% |
| Affected rooms | 49 | 12 | 8 | 11 | 11 | 110.8% | 102.7% | 102.7% |
| Unrelated contacts | 410 | 149 | 175 | 142 | 146 | 90.0% | 102.7% | 101.1% |
| Parallel contacts | 8 | 3 | 1 | 2 | 3 | 140.0% | 120.0% | 100.0% |
| Parallel gap one | 11 | 13 | 17 | 13 | 12 | — | — | — |
| Spanning risk | 50 | 42 | 48 | 43 | 43 | 25.0% | 87.5% | 87.5% |
| Usable table edge % | 81.637 | 89.873 | 89.120 | 89.609 | 89.503 | 90.9% | 96.8% | 95.5% |
| Usable bed edge % | 78.054 | 87.126 | 88.393 | 86.974 | 86.771 | 114.0% | 98.3% | 96.1% |
| Clear depth | 2.094 | 2.288 | 2.190 | 2.275 | 2.266 | 49.5% | 93.0% | 88.7% |
| Opposing imbalance | 2.110 | 1.259 | 1.620 | 1.286 | 1.281 | 57.5% | 96.8% | 97.5% |
| Crowded with remote area | 208 | 127 | 160 | 128 | 131 | 59.3% | 98.8% | 95.1% |
| Local excess | 0.239 | 0.207 | 0.221 | 0.207 | 0.208 | 55.9% | 99.2% | 96.8% |
| Offset | 0.134 | 0.106 | 0.119 | 0.106 | 0.106 | 53.3% | 99.0% | 98.0% |
| Internal offset | 0.172 | 0.089 | 0.142 | 0.093 | 0.094 | 35.8% | 95.1% | 93.6% |
| Supported heads | 74 | 276 | 151 | 258 | 255 | 38.1% | 91.1% | 89.6% |
| Unique bedside pairs | 15 | 68 | 15 | 57 | 58 | 0.0% | 79.2% | 81.1% |
| Lost seats | 54 | 41 | 46 | 41 | 41 | 61.5% | 100.0% | 100.0% |
| Usable chairs | 2251 | 2264 | 2259 | 2264 | 2264 | 61.5% | 100.0% | 100.0% |
| Chairs with multiple exits | 1565 | 1675 | 1637 | 1674 | 1677 | 65.5% | 99.1% | 101.8% |
| Standing | 12937 | 14448 | 14031 | 14376 | 14376 | 72.4% | 95.2% | 95.2% |
| Comfortable | 10631 | 12411 | 11812 | 12324 | 12354 | 66.3% | 95.1% | 96.8% |
| New cuts | 2376 | 2132 | 2223 | 2128 | 2061 | 62.7% | 101.6% | 129.1% |
| Excess steps | 3010 | 2452 | 2740 | 2474 | 2014 | 48.4% | 96.1% | 178.5% |
| Dead ends | 1455 | 1360 | 1417 | 1372 | 1363 | 40.0% | 87.4% | 96.8% |
| Capacity sum | 5871 | 6008 | 5909 | 5993 | 5992 | 27.7% | 89.1% | 88.3% |
| Realized requests | 1802 | 1830 | 1806 | 1825 | 1825 | 14.3% | 82.1% | 82.1% |
| Cycles | 50700 | 49360 | 49778 | 49419 | 49429 | — | — | — |
| Wide floor % | 92.037 | 92.194 | 91.401 | 92.146 | 92.106 | — | — | — |
| Remote floor % | 76.131 | 74.170 | 74.729 | 74.220 | 74.204 | — | — | — |

Retention compares the change from A with the change from D in this table. A dash indicates a descriptive measure, no improvement by D or a small denominator. The fixed comparison uses identical possessions. Ordinary D has its own inventory.

## Ordinary acquisition retention

| Measure | A | D | E | F | F+ | E retained | F retained | F+ retained |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Large contacts | 55 | 12 | 9 | 11 | 12 | 107.0% | 102.3% | 100.0% |
| Affected rooms | 49 | 12 | 8 | 11 | 11 | 110.8% | 102.7% | 102.7% |
| Unrelated contacts | 410 | 167 | 175 | 142 | 146 | 96.7% | 110.3% | 108.6% |
| Parallel contacts | 8 | 4 | 1 | 2 | 3 | 175.0% | 150.0% | 125.0% |
| Parallel gap one | 11 | 9 | 17 | 13 | 12 | — | — | — |
| Spanning risk | 50 | 42 | 48 | 43 | 43 | 25.0% | 87.5% | 87.5% |
| Usable table edge % | 81.637 | 90.629 | 89.120 | 89.609 | 89.503 | 83.2% | 88.7% | 87.5% |
| Usable bed edge % | 78.054 | 87.750 | 88.393 | 86.974 | 86.771 | 106.6% | 92.0% | 89.9% |
| Clear depth | 2.094 | 2.295 | 2.190 | 2.275 | 2.266 | 47.8% | 89.8% | 85.7% |
| Opposing imbalance | 2.110 | 1.192 | 1.620 | 1.286 | 1.281 | 53.3% | 89.8% | 90.3% |
| Crowded with remote area | 208 | 105 | 160 | 128 | 131 | 46.6% | 77.7% | 74.8% |
| Local excess | 0.239 | 0.206 | 0.221 | 0.207 | 0.208 | 54.0% | 95.9% | 93.6% |
| Offset | 0.134 | 0.104 | 0.119 | 0.106 | 0.106 | 50.4% | 93.6% | 92.7% |
| Internal offset | 0.172 | 0.085 | 0.142 | 0.093 | 0.094 | 34.0% | 90.5% | 89.1% |
| Supported heads | 74 | 272 | 151 | 258 | 255 | 38.9% | 92.9% | 91.4% |
| Unique bedside pairs | 15 | 70 | 15 | 57 | 58 | 0.0% | 76.4% | 78.2% |
| Lost seats | 54 | 29 | 46 | 41 | 41 | 32.0% | 52.0% | 52.0% |
| Usable chairs | 2251 | 2331 | 2259 | 2264 | 2264 | 10.0% | 16.2% | 16.2% |
| Chairs with multiple exits | 1565 | 1786 | 1637 | 1674 | 1677 | 32.6% | 49.3% | 50.7% |
| Standing | 12937 | 14320 | 14031 | 14376 | 14376 | 79.1% | 104.0% | 104.0% |
| Comfortable | 10631 | 12212 | 11812 | 12324 | 12354 | 74.7% | 107.1% | 109.0% |
| New cuts | 2376 | 2268 | 2223 | 2128 | 2061 | 141.7% | 229.6% | 291.7% |
| Excess steps | 3010 | 2772 | 2740 | 2474 | 2014 | 113.4% | 225.2% | 418.5% |
| Dead ends | 1455 | 1409 | 1417 | 1372 | 1363 | 82.6% | 180.4% | 200.0% |
| Capacity sum | 5871 | 6089 | 5909 | 5993 | 5992 | 17.4% | 56.0% | 55.5% |
| Realized requests | 1802 | 1832 | 1806 | 1825 | 1825 | 13.3% | 76.7% | 76.7% |
| Cycles | 50700 | 49135 | 49778 | 49419 | 49429 | — | — | — |
| Wide floor % | 92.037 | 92.003 | 91.401 | 92.146 | 92.106 | — | — | — |
| Remote floor % | 76.131 | 74.111 | 74.729 | 74.220 | 74.204 | — | — | — |

Retention compares the change from A with the change from D in this table. A dash indicates a descriptive measure, no improvement by D or a small denominator. The fixed comparison uses identical possessions. Ordinary D has its own inventory.

## Associations under fixed inventory

| Measure | Mode | Original | Lost | Gained | Final |
| --- | --- | --- | --- | --- | --- |
| headed | D | 74 | 0 | 202 | 276 |
| headed | E | 74 | 0 | 77 | 151 |
| headed | F | 74 | 0 | 184 | 258 |
| headed | F+ | 74 | 0 | 181 | 255 |
| bedside | D | 15 | 7 | 60 | 68 |
| bedside | E | 15 | 0 | 0 | 15 |
| bedside | F | 15 | 0 | 42 | 57 |
| bedside | F+ | 15 | 0 | 43 | 58 |

## Activity capacity with identical possessions

| Use | A | D | E | F | F+ |
| --- | --- | --- | --- | --- | --- |
| cooking | 213 | 222 | 216 | 221 | 221 |
| eating | 1632 | 1659 | 1647 | 1656 | 1656 |
| reading | 410 | 491 | 424 | 480 | 479 |
| writing | 299 | 299 | 299 | 299 | 299 |
| sleeping | 459 | 459 | 459 | 459 | 459 |
| bathing | 369 | 371 | 369 | 371 | 371 |
| lounging | 928 | 935 | 931 | 935 | 935 |
| storage | 1561 | 1572 | 1564 | 1572 | 1572 |

## Spatial motifs with identical possessions

| Mode | Nonempty | Changed | Unchanged | Distinct motifs | Max repeats | Horizontal tables | Vertical tables | Centered | Symmetric |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 1374 | 0 | 1374 | 1364 | 2 | 316 | 301 | 1 | 90 |
| D | 1374 | 1044 | 330 | 1323 | 6 | 310 | 307 | 14 | 158 |
| E | 1374 | 410 | 964 | 1358 | 2 | 323 | 294 | 7 | 114 |
| F | 1374 | 1025 | 349 | 1323 | 6 | 317 | 300 | 13 | 158 |
| F+ | 1374 | 1021 | 353 | 1324 | 6 | 316 | 301 | 13 | 158 |

## Largest continuous spaces in furnished rooms

| Mode | Wide tiles median / p95 / max | Remote tiles median / p95 / max | Wide ≥25 tiles | Remote ≥25 tiles |
| --- | --- | --- | --- | --- |
| A | 37.00 / 87.00 / 119.00 | 22.00 / 69.00 / 113.00 | 855 | 644 |
| D | 36.50 / 90.00 / 119.00 | 17.00 / 69.00 / 113.00 | 820 | 551 |
| E | 36.50 / 88.00 / 119.00 | 19.00 / 69.00 / 113.00 | 831 | 589 |
| F | 37.00 / 90.00 / 119.00 | 17.00 / 69.00 / 113.00 | 822 | 560 |
| F+ | 37.00 / 90.00 / 119.00 | 17.00 / 69.00 / 113.00 | 824 | 562 |

## Room changes with fixed possessions

| Measure | Mode | Better | Worse | Same | Missed D gain | Ahead of D | Behind D |
| --- | --- | --- | --- | --- | --- | --- | --- |
| touch | D | 39 | 0 | 1335 | 0 | 0 | 0 |
| touch | E | 43 | 0 | 1331 | 1 | 6 | 2 |
| touch | F | 41 | 0 | 1333 | 1 | 4 | 3 |
| touch | F+ | 40 | 0 | 1334 | 2 | 4 | 3 |
| unrelated | D | 225 | 17 | 1132 | 0 | 0 | 0 |
| unrelated | E | 195 | 0 | 1179 | 52 | 44 | 64 |
| unrelated | F | 225 | 9 | 1140 | 15 | 30 | 25 |
| unrelated | F+ | 223 | 9 | 1142 | 17 | 30 | 28 |
| usable | D | 227 | 15 | 1132 | 0 | 0 | 0 |
| usable | E | 190 | 3 | 1181 | 43 | 28 | 63 |
| usable | F | 226 | 13 | 1135 | 6 | 17 | 18 |
| usable | F+ | 226 | 12 | 1136 | 7 | 20 | 21 |
| bed_usable | D | 105 | 36 | 1233 | 0 | 0 | 0 |
| bed_usable | E | 95 | 1 | 1278 | 14 | 54 | 27 |
| bed_usable | F | 102 | 30 | 1242 | 6 | 19 | 17 |
| bed_usable | F+ | 100 | 30 | 1244 | 8 | 20 | 21 |
| lost | D | 13 | 0 | 1361 | 0 | 0 | 0 |
| lost | E | 8 | 0 | 1366 | 5 | 0 | 5 |
| lost | F | 13 | 0 | 1361 | 0 | 0 | 0 |
| lost | F+ | 13 | 0 | 1361 | 0 | 0 | 0 |
| comfortable | D | 623 | 108 | 643 | 0 | 0 | 0 |
| comfortable | E | 319 | 35 | 1020 | 322 | 146 | 412 |
| comfortable | F | 614 | 109 | 651 | 30 | 71 | 106 |
| comfortable | F+ | 616 | 107 | 651 | 32 | 88 | 115 |
| new_cuts | D | 260 | 172 | 942 | 0 | 0 | 0 |
| new_cuts | E | 111 | 71 | 1192 | 161 | 146 | 196 |
| new_cuts | F | 248 | 163 | 963 | 22 | 51 | 57 |
| new_cuts | F+ | 247 | 153 | 974 | 26 | 70 | 61 |
| extra | D | 194 | 117 | 1063 | 0 | 0 | 0 |
| extra | E | 74 | 53 | 1247 | 133 | 105 | 153 |
| extra | F | 184 | 110 | 1080 | 18 | 30 | 37 |
| extra | F+ | 195 | 76 | 1103 | 18 | 75 | 28 |
| capacity | D | 104 | 0 | 1270 | 0 | 0 | 0 |
| capacity | E | 31 | 0 | 1343 | 79 | 6 | 84 |
| capacity | F | 95 | 0 | 1279 | 14 | 5 | 17 |
| capacity | F+ | 95 | 0 | 1279 | 14 | 5 | 18 |
| crowded_open | D | 102 | 21 | 1251 | 0 | 0 | 0 |
| crowded_open | E | 51 | 3 | 1320 | 54 | 23 | 56 |
| crowded_open | F | 100 | 20 | 1254 | 4 | 4 | 5 |
| crowded_open | F+ | 99 | 22 | 1253 | 7 | 6 | 10 |
| headed | D | 166 | 0 | 1208 | 0 | 0 | 0 |
| headed | E | 71 | 0 | 1303 | 96 | 2 | 112 |
| headed | F | 157 | 0 | 1217 | 10 | 2 | 18 |
| headed | F+ | 154 | 0 | 1220 | 13 | 2 | 21 |
| bedside | D | 53 | 4 | 1317 | 0 | 0 | 0 |
| bedside | E | 0 | 0 | 1374 | 53 | 4 | 53 |
| bedside | F | 41 | 0 | 1333 | 15 | 7 | 17 |
| bedside | F+ | 41 | 0 | 1333 | 16 | 9 | 17 |

## Rooms E retained

| Measure | Mode | Improved | Worse | D improved | Both improved | D alone |
| --- | --- | --- | --- | --- | --- | --- |
| touch | F | 0 | 0 | 0 | 0 | 0 |
| touch | F+ | 0 | 0 | 0 | 0 | 0 |
| unrelated | F | 38 | 9 | 48 | 37 | 11 |
| unrelated | F+ | 38 | 9 | 48 | 37 | 11 |
| usable | F | 34 | 7 | 35 | 33 | 2 |
| usable | F+ | 35 | 6 | 35 | 33 | 2 |
| bed_usable | F | 8 | 25 | 10 | 7 | 3 |
| bed_usable | F+ | 8 | 25 | 10 | 7 | 3 |
| lost | F | 5 | 0 | 5 | 5 | 0 |
| lost | F+ | 5 | 0 | 5 | 5 | 0 |
| comfortable | F | 287 | 70 | 294 | 279 | 15 |
| comfortable | F+ | 288 | 70 | 294 | 278 | 16 |
| new_cuts | F | 125 | 84 | 133 | 120 | 13 |
| new_cuts | F+ | 125 | 83 | 133 | 119 | 14 |
| extra | F | 95 | 58 | 102 | 95 | 7 |
| extra | F+ | 102 | 44 | 102 | 94 | 8 |
| capacity | F | 59 | 0 | 63 | 59 | 4 |
| capacity | F+ | 59 | 0 | 63 | 59 | 4 |
| crowded_open | F | 40 | 17 | 41 | 40 | 1 |
| crowded_open | F+ | 41 | 17 | 41 | 40 | 1 |
| headed | F | 63 | 0 | 69 | 63 | 6 |
| headed | F+ | 62 | 0 | 69 | 62 | 7 |
| bedside | F | 25 | 0 | 31 | 24 | 7 |
| bedside | F+ | 25 | 0 | 31 | 24 | 7 |

E retained 964 of 1374 furnished rooms. All changes are relative to A. A miss includes a tie with A when fixed D improved.

## New defects in previously unaffected rooms

| Defect | D | E | F | F+ |
| --- | --- | --- | --- | --- |
| touch | 0 | 0 | 0 | 0 |
| unrelated | 12 | 0 | 6 | 6 |
| parallel | 1 | 0 | 0 | 0 |
| lost | 0 | 0 | 0 | 0 |
| new_cuts | 70 | 20 | 65 | 61 |
| crowded_open | 21 | 3 | 20 | 22 |

## Largest fixed-inventory regressions

| Mode | Measure | Seed / floor / room | A | Result |
| --- | --- | --- | --- | --- |
| D | usable | 6 / 2 / 18 | 8.0 | 5.0 |
| D | bed_usable | 53 / 4 / 13 | 13.0 | 10.0 |
| D | comfortable | 257 / 2 / 14 | 18.0 | 11.0 |
| D | new_cuts | 83 / 6 / 3 | 0.0 | 9.0 |
| D | extra | 109 / 3 / 18 | 6.0 | 60.0 |
| E | usable | 6 / 2 / 22 | 11.0 | 7.0 |
| E | bed_usable | 701 / 4 / 11 | 5.0 | 4.0 |
| E | comfortable | 6 / 1 / 21 | 28.0 | 22.0 |
| E | new_cuts | 20261220 / 4 / 28 | 5.0 | 13.0 |
| E | extra | 20261220 / 2 / 30 | 0.0 | 26.0 |
| F | usable | 701 / 1 / 36 | 12.0 | 8.0 |
| F | bed_usable | 53 / 4 / 13 | 13.0 | 11.0 |
| F | comfortable | 6 / 1 / 21 | 28.0 | 22.0 |
| F | new_cuts | 6 / 6 / 3 | 3.0 | 14.0 |
| F | extra | 20261220 / 2 / 30 | 0.0 | 26.0 |
| F+ | usable | 701 / 1 / 36 | 12.0 | 8.0 |
| F+ | bed_usable | 53 / 1 / 36 | 13.0 | 11.0 |
| F+ | comfortable | 6 / 1 / 21 | 28.0 | 22.0 |
| F+ | new_cuts | 6 / 4 / 21 | 0.0 | 13.0 |
| F+ | extra | 83 / 3 / 29 | 2.0 | 10.0 |

## Material changes by fixed D in rooms E retained

| Mode | Rooms | Same physical record as D | Different but within one tile | Materially different | Still unchanged |
| --- | --- | --- | --- | --- | --- |
| F | 588 | 496 | 6 | 86 | 18 |
| F+ | 588 | 477 | 10 | 101 | 20 |

Still unchanged is a subset of materially different. This screen considers pose and displacement only, without requiring improved metrics or a human preference.

## Different solutions to the same inventory

| Mode | Changed vs A | Changed among E retained | Identical to fixed D | Materially different from D | D changed but this did not |
| --- | --- | --- | --- | --- | --- |
| E | 410 | 0 | 443 | 865 | 639 |
| F | 1025 | 619 | 1113 | 240 | 21 |
| F+ | 1021 | 617 | 1078 | 270 | 25 |

## Selected diagnostic rooms

| Seed / floor / room | Mode | Contacts | Edge | Cuts | Extra steps | Worst pair | Capacity |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 20261220 / 4 / 28 | A | 1 | 11/18 | 5 | 0 | 0 | 6 |
| 20261220 / 4 / 28 | D | 0 | 14/18 | 1 | 0 | 0 | 6 |
| 20261220 / 4 / 28 | E | 0 | 18/18 | 13 | 14 | 10 | 6 |
| 20261220 / 4 / 28 | F | 0 | 18/18 | 11 | 14 | 10 | 6 |
| 20261220 / 4 / 28 | F+ | 0 | 17/18 | 6 | 0 | 0 | 6 |
| 20261220 / 2 / 30 | A | 2 | 41/54 | 10 | 0 | 0 | 18 |
| 20261220 / 2 / 30 | D | 0 | 51/54 | 6 | 18 | 14 | 18 |
| 20261220 / 2 / 30 | E | 1 | 51/54 | 8 | 26 | 14 | 18 |
| 20261220 / 2 / 30 | F | 1 | 51/54 | 8 | 26 | 14 | 18 |
| 20261220 / 2 / 30 | F+ | 2 | 43/54 | 14 | 4 | 2 | 18 |
| 109 / 3 / 18 | A | 0 | 10/10 | 0 | 6 | 2 | 4 |
| 109 / 3 / 18 | D | 0 | 10/10 | 5 | 60 | 16 | 4 |
| 109 / 3 / 18 | E | 0 | 10/10 | 0 | 4 | 2 | 4 |
| 109 / 3 / 18 | F | 0 | 10/10 | 0 | 4 | 2 | 4 |
| 109 / 3 / 18 | F+ | 0 | 10/10 | 0 | 4 | 2 | 4 |
| 83 / 6 / 3 | A | 0 | 35/46 | 0 | 0 | 0 | 2 |
| 83 / 6 / 3 | D | 0 | 36/46 | 9 | 0 | 0 | 2 |
| 83 / 6 / 3 | E | 0 | 35/46 | 0 | 0 | 0 | 2 |
| 83 / 6 / 3 | F | 0 | 36/46 | 9 | 0 | 0 | 2 |
| 83 / 6 / 3 | F+ | 0 | 36/46 | 9 | 0 | 0 | 2 |
| 6 / 2 / 22 | A | 1 | 11/14 | 12 | 12 | 8 | 3 |
| 6 / 2 / 22 | D | 1 | 11/14 | 12 | 12 | 8 | 3 |
| 6 / 2 / 22 | E | 0 | 7/14 | 7 | 2 | 2 | 3 |
| 6 / 2 / 22 | F | 1 | 11/14 | 12 | 12 | 8 | 3 |
| 6 / 2 / 22 | F+ | 1 | 11/14 | 12 | 12 | 8 | 3 |
| 42 / 2 / 10 | A | 0 | 10/10 | 1 | 0 | 0 | 7 |
| 42 / 2 / 10 | D | 0 | 10/10 | 1 | 0 | 0 | 7 |
| 42 / 2 / 10 | E | 0 | 10/10 | 1 | 0 | 0 | 7 |
| 42 / 2 / 10 | F | 0 | 10/10 | 1 | 0 | 0 | 7 |
| 42 / 2 / 10 | F+ | 0 | 10/10 | 1 | 0 | 0 | 7 |
| 109 / 9 / 3 | A | 0 | 6/8 | 0 | 0 | 0 | 7 |
| 109 / 9 / 3 | D | 0 | 8/8 | 0 | 0 | 0 | 7 |
| 109 / 9 / 3 | E | 0 | 8/8 | 0 | 0 | 0 | 7 |
| 109 / 9 / 3 | F | 0 | 8/8 | 0 | 0 | 0 | 7 |
| 109 / 9 / 3 | F+ | 0 | 8/8 | 0 | 0 | 0 | 7 |

## Protected routes under fixed inventory

| Mode | Pairs | Longer | Shorter | Severe pairs | Severe rooms | Doubled +4 rooms | Max pair increase | New cuts +5 rooms | Previously zero, now ≥5 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D | 4144 | 227 | 335 | 80 | 59 | 27 | 18 | 21 | 9 |
| E | 4144 | 89 | 125 | 29 | 22 | 15 | 18 | 11 | 6 |
| F | 4144 | 205 | 308 | 68 | 53 | 24 | 18 | 20 | 10 |
| F+ | 4144 | 141 | 297 | 0 | 0 | 0 | 6 | 14 | 8 |

## Cumulative effect by accepted move

| Mode | Measure | First | Second | Third | Fourth | Total | First share |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F | touch | 43 | 1 | 0 | 0 | 44 | 97.7% |
| F | unrelated | 210 | 45 | 10 | 3 | 268 | 78.4% |
| F | usable | 559 | 33 | 10 | 1 | 603 | 92.7% |
| F | bed_usable | 179 | 8 | -7 | -4 | 176 | 101.7% |
| F | capacity | 86 | 27 | 8 | 1 | 122 | 70.5% |
| F | new_cuts | 271 | -1 | -26 | 4 | 248 | 109.3% |
| F | extra | 566 | -16 | -20 | 6 | 536 | 105.6% |
| F | comfortable | 1498 | 185 | 9 | 1 | 1693 | 88.5% |
| F+ | touch | 42 | 1 | 0 | 0 | 43 | 97.7% |
| F+ | unrelated | 207 | 43 | 11 | 3 | 264 | 78.4% |
| F+ | usable | 549 | 34 | 11 | 1 | 595 | 92.3% |
| F+ | bed_usable | 176 | 7 | -6 | -5 | 172 | 102.3% |
| F+ | capacity | 86 | 26 | 8 | 1 | 121 | 71.1% |
| F+ | new_cuts | 296 | 18 | 1 | 0 | 315 | 94.0% |
| F+ | extra | 852 | 102 | 40 | 2 | 996 | 85.5% |
| F+ | comfortable | 1506 | 183 | 38 | -4 | 1723 | 87.4% |

Each column is the net gain attributable to that numbered commit, including losses. A share can exceed 100% if later moves reverse some gains. Rooms with fewer than four moves contribute zero after their last commit.

## Marginal search

| Mode | Position | Accepted moves | Net score gain |
| --- | --- | --- | --- |
| F | 1 | 1522 | 1515.26 |
| F | 2 | 129 | 118.28 |
| F | 3 | 44 | 43.28 |
| F | 4 | 22 | 21.77 |
| F | 5 | 15 | 15.80 |
| F+ | 1 | 1467 | 1442.90 |
| F+ | 2 | 150 | 149.56 |
| F+ | 3 | 55 | 55.67 |
| F+ | 4 | 25 | 26.28 |
| F+ | 5 | 15 | 14.75 |

Position is the primary-only rank before the neighbor term. These counts are not independent estimates of the benefit of cutting the shortlist. See the separate calibration comparison.

## Route checks and consequences

| Mode | Rooms with severe commit | Severe commits | Different from F | Materially different | All cut increases | Worst extra vs bare |
| --- | --- | --- | --- | --- | --- | --- |
| F | 56 | 89 | 0 | 0 | 163 | 24 |
| F+ | 0 | 0 | 56 | 45 | 153 | 24 |

## Safeguard decisions

| Checked | Vetoes | Rooms | Groups blocked | Alternative commits | Affected pairs | Largest increase | Median increase | Only cumulative |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1604 | 103 | 56 | 62 | 41 | 128 | 24 | 6.0 | 3 |

## Rejected proposals and final tradeoffs

| Measure | Vetoes with gain | Vetoes with loss | F better rooms | F+ better rooms | Net F+ gain vs F |
| --- | --- | --- | --- | --- | --- |
| touch | 2 | 0 | 1 | 0 | -1 |
| unrelated | 14 | 0 | 3 | 0 | -4 |
| usable | 19 | 1 | 5 | 4 | -8 |
| bed_usable | 13 | 2 | 4 | 1 | -4 |
| capacity | 8 | 0 | 1 | 0 | -1 |
| new_cuts | 15 | 54 | 12 | 27 | 67 |
| extra | 10 | 92 | 1 | 52 | 460 |
| comfortable | 35 | 45 | 13 | 26 | 30 |

Vetoes can be competing proposals for the same group. Their effects must not be added. The final comparison includes any subsequent alternative and all consequences of the changed path through the search.

## Worst protected-pair regressions

| Mode | Seed / floor / room | Endpoints | A steps | Final steps | Increase |
| --- | --- | --- | --- | --- | --- |
| D | 17 / 4 / 15 | [[18, 21], [23, 22]] | 6 | 24 | 18 |
| E | 53 / 5 / 20 | [[35, 21], [35, 25]] | 4 | 22 | 18 |
| F | 17 / 4 / 15 | [[18, 21], [23, 22]] | 6 | 24 | 18 |
| F+ | 6 / 6 / 3 | [[21, 15], [30, 19]] | 13 | 19 | 6 |

## Tower, floor and room clocks

| Mode | Tower s | Floor ms | Room ms | Peak RSS MiB | Pass s per tower |
| --- | --- | --- | --- | --- | --- |
| A | 1.41 / 1.64 / 1.64 | 137.69 / 200.87 / 220.07 | 2.22 / 19.71 / 82.10 | 61.16 / 61.95 / 61.95 | 0.00 / 0.00 / 0.00 |
| D | 3.93 / 4.43 / 4.43 | 437.33 / 606.82 / 714.26 | 7.06 / 69.49 / 196.65 | 62.82 / 64.28 / 64.28 | 2.13 / 2.37 / 2.37 |
| E | 1.63 / 1.84 / 1.84 | 168.24 / 239.09 / 257.91 | 2.57 / 24.01 / 77.11 | 62.49 / 64.32 / 64.32 | 0.20 / 0.23 / 0.23 |
| F | 2.00 / 2.27 / 2.27 | 213.62 / 298.59 / 341.24 | 3.73 / 29.84 / 68.51 | 63.16 / 64.61 / 64.61 | 0.60 / 0.65 / 0.65 |
| F+ | 2.00 / 2.27 / 2.27 | 213.36 / 302.05 / 340.53 | 3.80 / 29.74 / 70.56 | 63.44 / 64.83 / 64.83 | 0.61 / 0.68 / 0.68 |

Each triple is median / upper empirical p95 / maximum. The ten observations make the tower p95 equal to the maximum. The pass column is summed room-local reflow time.

## Paired tower seconds

| Seed | A | D | E | F | F+ | F overhead | F+ overhead | F extra vs E ms | F+ extra vs E ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 1.361 | 3.895 | 1.533 | 1.910 | 1.956 | 40.3% | 43.7% | 376.9 | 422.5 |
| 42 | 1.480 | 4.176 | 1.747 | 2.146 | 2.128 | 45.0% | 43.8% | 399.2 | 381.2 |
| 109 | 1.176 | 3.468 | 1.379 | 1.765 | 1.826 | 50.1% | 55.3% | 386.3 | 447.7 |
| 17 | 1.323 | 3.683 | 1.510 | 1.991 | 1.928 | 50.5% | 45.8% | 481.3 | 418.6 |
| 53 | 1.505 | 4.324 | 1.746 | 2.177 | 2.206 | 44.7% | 46.6% | 431.6 | 460.6 |
| 83 | 1.436 | 3.908 | 1.643 | 2.002 | 2.006 | 39.4% | 39.6% | 359.1 | 363.0 |
| 131 | 1.640 | 4.435 | 1.837 | 2.270 | 2.268 | 38.4% | 38.3% | 432.5 | 430.9 |
| 257 | 1.376 | 3.962 | 1.621 | 2.004 | 1.985 | 45.7% | 44.3% | 383.2 | 363.9 |
| 701 | 1.266 | 3.475 | 1.518 | 1.805 | 1.827 | 42.6% | 44.3% | 286.8 | 308.8 |
| 20261220 | 1.519 | 4.230 | 1.732 | 2.169 | 2.222 | 42.8% | 46.3% | 436.9 | 490.0 |

## Paired cost differences

| Mode | Median overhead vs A | D additional cost avoided | Extra vs E ms | Extra vs E % |
| --- | --- | --- | --- | --- |
| E | 15.2% | 91.6% | 0.0 | 0.0% |
| F | 43.7% | 75.9% | 392.7 | 24.1% |
| F+ | 44.3% | 75.5% | 420.6 | 24.9% |

## Generation stages

| Mode | Geometry s | Plan and analysis s | Acquisition s | Pass s | Total s |
| --- | --- | --- | --- | --- | --- |
| A | 1.638 | 1.744 | 10.548 | 0.000 | 14.082 |
| D | 1.631 | 1.791 | 14.833 | 21.113 | 39.554 |
| E | 1.649 | 1.781 | 10.619 | 1.966 | 16.266 |
| F | 1.636 | 1.777 | 10.553 | 6.009 | 20.240 |
| F+ | 1.632 | 1.762 | 10.555 | 6.147 | 20.353 |

Totals cover all ten towers. Small differences include overhead between the clocks. D's acquisition includes sequential pressure.

## Room scaling by A's inventory and area

| Band | Rooms | A | D | E | F | F+ | F+ pass ms |
| --- | --- | --- | --- | --- | --- | --- | --- |
| area 1–22 | 704 | 0.30 / 3.34 / 7.28 | 0.25 / 10.37 / 21.66 | 0.33 / 4.36 / 9.28 | 0.36 / 5.81 / 11.36 | 0.35 / 5.71 / 11.13 | 0.01 / 2.54 / 4.79 |
| area 23–65 | 784 | 2.63 / 9.90 / 24.59 | 8.77 / 33.08 / 63.07 | 3.04 / 11.59 / 23.31 | 4.58 / 15.36 / 50.17 | 4.59 / 15.19 / 32.81 | 1.67 / 6.21 / 9.58 |
| area 66–110 | 489 | 7.66 / 22.35 / 50.67 | 29.24 / 77.33 / 122.45 | 9.12 / 28.80 / 53.61 | 14.22 / 32.48 / 48.73 | 14.19 / 33.49 / 51.70 | 5.88 / 10.93 / 35.20 |
| area 111–1000 | 121 | 18.98 / 51.33 / 82.10 | 71.98 / 140.85 / 196.65 | 23.95 / 55.00 / 77.11 | 30.83 / 61.33 / 68.51 | 31.77 / 62.32 / 70.56 | 11.14 / 18.77 / 38.39 |
| count 0–0 | 724 | 0.28 / 0.43 / 0.56 | 0.24 / 0.35 / 0.68 | 0.30 / 0.46 / 0.77 | 0.31 / 0.47 / 0.78 | 0.31 / 0.47 / 0.61 | 0.01 / 0.01 / 0.04 |
| count 1–3 | 670 | 2.38 / 7.68 / 27.39 | 7.92 / 28.06 / 79.91 | 2.66 / 9.06 / 17.68 | 4.12 / 13.00 / 36.26 | 4.14 / 13.14 / 29.84 | 1.70 / 5.76 / 11.68 |
| count 4–8 | 500 | 7.02 / 21.35 / 48.59 | 27.03 / 77.33 / 150.31 | 8.70 / 25.12 / 44.75 | 12.78 / 32.39 / 58.33 | 12.97 / 32.32 / 57.74 | 5.42 / 11.46 / 28.41 |
| count 9–16 | 175 | 14.52 / 38.59 / 82.10 | 46.89 / 125.74 / 196.65 | 17.98 / 45.13 / 61.36 | 22.44 / 53.32 / 68.51 | 22.74 / 58.49 / 70.56 | 7.89 / 15.65 / 38.39 |
| count 17–1000 | 29 | 20.90 / 51.42 / 65.46 | 71.36 / 135.29 / 154.26 | 29.23 / 63.61 / 77.11 | 30.58 / 66.49 / 67.78 | 31.77 / 67.04 / 67.96 | 10.73 / 19.70 / 35.20 |

## Worst room generation

| Mode | Seed / floor / room | Area | Objects | Time ms | Reflow ms |
| --- | --- | --- | --- | --- | --- |
| A | 42 / 7 / 5 | 121 | 15 | 82.10 | 0.00 |
| D | 701 / 5 / 17 | 121 | 11 | 196.65 | 92.84 |
| E | 83 / 5 / 11 | 121 | 27 | 77.11 | 45.96 |
| F | 42 / 7 / 5 | 121 | 15 | 68.51 | 11.77 |
| F+ | 6 / 5 / 2 | 121 | 10 | 70.56 | 11.14 |

## Work and reuse

| Mode | Groups | Eligible | Visits | Builds | Hits | Scanned | Mask survivors | Scored | Trials | Assessments | Accepted | Pass seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D | — | — | — | 7864 | 1197 | — | 434103 | 374305 | 25249 | — | 1767 | 21.113 |
| E | — | — | 787 | 0 | 786 | — | 31464 | 20459 | 1596 | 988 | 468 | 1.966 |
| F | 4698 | 4281 | 3530 | 0 | 3523 | 201360 | 133786 | 101754 | 2577 | 2935 | 1732 | 6.009 |
| F+ | 4698 | 4281 | 3530 | 0 | 3523 | 201360 | 133772 | 101743 | 2677 | 3018 | 1712 | 6.147 |

D counts compiled candidates and includes acquisition. Fixed D starts with a new catalogue. E, F and F+ count only reflow, and their mask survivors are candidates remaining after live occupancy and working-face exclusions. Fast screens can remove more before scoring. Missing fields were not instrumented in the reference algorithms.

## Pass time across the ten towers in milliseconds

| Mode | Diagnosis | Ranking incl. pressure | Pressure within ranking | Physical | Assessment | Guard | Compilation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| D | — | — | — | — | — | — | 11430.1 |
| E | 206.4 | 984.4 | — | 296.9 | 420.5 | — | 0.0 |
| F | 188.3 | 3953.5 | 2145.4 | 649.4 | 1111.2 | 0.0 | 0.0 |
| F+ | 187.6 | 3947.2 | 2140.0 | 658.0 | 1150.9 | 93.7 | 0.0 |

Pressure includes primary score calculation and the neighbor term. Compilation is included in ranking when required. D's compilation includes acquisition. Residual time includes orchestration and physical record creation.

## Filter and rejection events

| Reason | E | F | F+ |
| --- | --- | --- | --- |
| BLOCKS_ACCESS | 243 | 250 | 250 |
| BLOCKS_CIRCULATION | 52 | 62 | 69 |
| ISOLATES_FLOOR | 92 | 144 | 147 |
| NO_FREE_FACE | 0 | 7 | 7 |
| UNREACHABLE_FACE | 0 | 1 | 1 |
| capacity | 102 | 161 | 161 |
| chair circulation | 142 | 82 | 89 |
| chair geometry | 12 | 132 | 132 |
| contact | 0 | 18396 | 18395 |
| gain | 483 | 8152 | 8139 |
| head support | 0 | 4772 | 4770 |
| lost seat | 2 | 6 | 6 |
| new contact | 4992 | 0 | 0 |
| removal disconnects | 1 | 7 | 7 |
| safeguard | 0 | 0 | 103 |
| seat exit | 509 | 168 | 168 |
| seat mask | 4515 | 8864 | 8864 |

## Controlled scaling

| Case | Mode | Area | Objects | Occupied | Median ms | Range ms |
| --- | --- | --- | --- | --- | --- | --- |
| 3×3 | A | 9 | 3 | 4 | 2.62 | 2.21–3.21 |
| 3×3 | D | 9 | 3 | 4 | 4.08 | 4.04–4.08 |
| 3×3 | E | 9 | 3 | 4 | 2.87 | 2.46–3.19 |
| 3×3 | F | 9 | 3 | 4 | 2.87 | 2.49–2.93 |
| 3×3 | F+ | 9 | 3 | 4 | 2.41 | 2.40–3.13 |
| 7×7 | A | 49 | 18 | 26 | 13.55 | 13.35–14.41 |
| 7×7 | D | 49 | 8 | 13 | 17.73 | 17.70–19.32 |
| 7×7 | E | 49 | 18 | 26 | 15.49 | 15.01–16.00 |
| 7×7 | F | 49 | 18 | 26 | 18.95 | 18.78–21.21 |
| 7×7 | F+ | 49 | 18 | 26 | 18.20 | 17.55–18.48 |
| 11×11 | A | 121 | 21 | 40 | 32.98 | 32.93–33.08 |
| 11×11 | D | 121 | 19 | 33 | 146.62 | 140.16–148.11 |
| 11×11 | E | 121 | 21 | 40 | 53.50 | 51.51–53.70 |
| 11×11 | F | 121 | 21 | 40 | 50.94 | 49.19–65.62 |
| 11×11 | F+ | 121 | 21 | 40 | 48.59 | 48.46–50.75 |
| 15×15 | A | 225 | 32 | 74 | 62.35 | 61.30–71.20 |
| 15×15 | D | 225 | 21 | 39 | 312.25 | 294.31–315.39 |
| 15×15 | E | 225 | 32 | 74 | 84.95 | 77.71–103.49 |
| 15×15 | F | 225 | 32 | 74 | 117.60 | 109.37–123.48 |
| 15×15 | F+ | 225 | 32 | 74 | 96.44 | 87.41–110.38 |
| 21×21 | A | 441 | 22 | 47 | 159.09 | 157.72–179.11 |
| 21×21 | D | 441 | 22 | 47 | 614.08 | 605.02–626.81 |
| 21×21 | E | 441 | 22 | 47 | 184.18 | 183.29–204.16 |
| 21×21 | F | 441 | 22 | 47 | 203.02 | 200.19–223.05 |
| 21×21 | F+ | 441 | 22 | 47 | 219.38 | 199.12–223.23 |
| sparse | A | 121 | 17 | 25 | 15.76 | 15.28–16.18 |
| sparse | D | 121 | 17 | 25 | 66.59 | 66.09–67.34 |
| sparse | E | 121 | 17 | 25 | 26.45 | 25.85–27.35 |
| sparse | F | 121 | 17 | 25 | 24.05 | 23.81–24.70 |
| sparse | F+ | 121 | 17 | 25 | 25.31 | 22.00–27.09 |
| dense | A | 121 | 15 | 26 | 23.56 | 23.08–25.88 |
| dense | D | 121 | 32 | 70 | 140.58 | 137.49–158.05 |
| dense | E | 121 | 15 | 26 | 28.21 | 27.84–29.42 |
| dense | F | 121 | 15 | 26 | 37.70 | 36.94–38.53 |
| dense | F+ | 121 | 15 | 26 | 37.57 | 36.38–40.22 |

## Allocation peaks

| Case | Mode | Objects | Peak KiB | Retained KiB | Blocks |
| --- | --- | --- | --- | --- | --- |
| 11×11 | A | 21 | 670.9 | 41.3 | 776 |
| 11×11 | D | 19 | 994.3 | 131.4 | 2104 |
| 11×11 | E | 21 | 831.8 | 102.0 | 1478 |
| 11×11 | F | 21 | 832.5 | 113.4 | 1702 |
| 11×11 | F+ | 21 | 832.1 | 113.6 | 1703 |
| dense | A | 15 | 522.8 | 43.3 | 821 |
| dense | D | 32 | 1803.3 | 139.6 | 2053 |
| dense | E | 15 | 623.5 | 84.8 | 1291 |
| dense | F | 15 | 656.0 | 80.9 | 1251 |
| dense | F+ | 15 | 657.4 | 81.6 | 1265 |

## Fixed D pass work

| Builds | Reuse | Candidates | Scored | Trials | Accepted | Compile s | Pass s |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 3553 | 418 | 201558 | 149789 | 25765 | 1991 | 5.364 | 21.483 |

## Held-out route checks

| Mode | Rooms with severe increase vs A | Offered | Unreached |
| --- | --- | --- | --- |
| A | 0 | 4547 | 4 |
| D | 43 | 4998 | 2 |
| E | 12 | 4793 | 6 |
| F | 24 | 4835 | 3 |
| F+ | 0 | 4836 | 3 |

These compare ordinary outputs, including D's own acquisition. The comparison covers the three fresh towers together. See verification.json for all missed interactions.

## Fresh towers

| Seed | Mode | Rooms | Contacts | Unrelated | Table edge | Cuts | Capacity | Tower s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 3037 | A | 227 | 7 | 58 | 77.7% | 299 | 720 | 1.488 |
| 9001 | A | 244 | 10 | 57 | 83.1% | 284 | 688 | 1.533 |
| 20270117 | A | 217 | 10 | 52 | 82.9% | 229 | 606 | 1.562 |
| 3037 | D | 227 | 1 | 12 | 91.3% | 259 | 702 | 4.307 |
| 9001 | D | 244 | 2 | 21 | 93.1% | 296 | 701 | 4.298 |
| 20270117 | D | 217 | 2 | 17 | 89.9% | 236 | 653 | 4.239 |
| 3037 | E | 227 | 1 | 31 | 87.1% | 293 | 725 | 1.698 |
| 9001 | E | 244 | 1 | 34 | 90.0% | 261 | 690 | 1.732 |
| 20270117 | E | 217 | 2 | 31 | 87.8% | 208 | 607 | 1.542 |
| 3037 | F | 227 | 1 | 21 | 87.4% | 281 | 734 | 2.159 |
| 9001 | F | 244 | 1 | 25 | 90.8% | 249 | 698 | 2.171 |
| 20270117 | F | 217 | 1 | 17 | 88.5% | 197 | 614 | 2.120 |
| 3037 | F+ | 227 | 1 | 22 | 87.4% | 253 | 733 | 2.148 |
| 9001 | F+ | 244 | 1 | 25 | 90.8% | 242 | 698 | 2.186 |
| 20270117 | F+ | 217 | 1 | 18 | 88.5% | 181 | 614 | 2.128 |

## Architectural challenges

| Name | Mode | Objects | Tiles | Contacts | Table edge | Lost | Cuts | Excess | Capacity | Moves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Limited choices | A | 3 | 4 | 0 | 0/0 | 0 | 3 | 0 | 1 | 0 |
| Limited choices | D | 3 | 4 | 0 | 0/0 | 0 | 3 | 0 | 1 | 0 |
| Limited choices | E | 3 | 4 | 0 | 0/0 | 0 | 3 | 0 | 1 | 0 |
| Limited choices | F | 3 | 4 | 0 | 0/0 | 0 | 3 | 0 | 1 | 0 |
| Limited choices | F+ | 3 | 4 | 0 | 0/0 | 0 | 3 | 0 | 1 | 0 |
| Narrow dining | A | 3 | 5 | 0 | 0/0 | 0 | 4 | 0 | 2 | 0 |
| Narrow dining | D | 8 | 10 | 0 | 0/0 | 0 | 7 | 0 | 4 | 0 |
| Narrow dining | E | 3 | 5 | 0 | 0/0 | 0 | 6 | 0 | 2 | 1 |
| Narrow dining | F | 3 | 5 | 0 | 0/0 | 0 | 6 | 0 | 2 | 1 |
| Narrow dining | F+ | 3 | 5 | 0 | 0/0 | 0 | 6 | 0 | 2 | 1 |
| Long gallery | A | 7 | 8 | 0 | 0/0 | 0 | 6 | 2 | 6 | 0 |
| Long gallery | D | 7 | 8 | 0 | 0/0 | 0 | 6 | 2 | 6 | 2 |
| Long gallery | E | 7 | 8 | 0 | 0/0 | 0 | 6 | 2 | 6 | 0 |
| Long gallery | F | 7 | 8 | 0 | 0/0 | 0 | 6 | 2 | 6 | 2 |
| Long gallery | F+ | 7 | 8 | 0 | 0/0 | 0 | 6 | 2 | 6 | 2 |
| Narrow bedroom | A | 6 | 13 | 0 | 0/0 | 0 | 6 | 0 | 7 | 0 |
| Narrow bedroom | D | 4 | 10 | 0 | 0/0 | 0 | 5 | 0 | 5 | 1 |
| Narrow bedroom | E | 6 | 13 | 0 | 0/0 | 0 | 6 | 0 | 7 | 2 |
| Narrow bedroom | F | 6 | 13 | 0 | 0/0 | 0 | 5 | 0 | 7 | 3 |
| Narrow bedroom | F+ | 6 | 13 | 0 | 0/0 | 0 | 5 | 0 | 7 | 3 |
| Compact dining | A | 4 | 11 | 0 | 10/12 | 0 | 0 | 0 | 3 | 0 |
| Compact dining | D | 4 | 11 | 0 | 12/12 | 0 | 0 | 0 | 3 | 2 |
| Compact dining | E | 4 | 11 | 0 | 12/12 | 0 | 0 | 0 | 3 | 1 |
| Compact dining | F | 4 | 11 | 0 | 12/12 | 0 | 1 | 0 | 3 | 3 |
| Compact dining | F+ | 4 | 11 | 0 | 12/12 | 0 | 1 | 0 | 3 | 3 |
| Narrow workroom | A | 14 | 25 | 0 | 15/16 | 0 | 7 | 0 | 12 | 0 |
| Narrow workroom | D | 18 | 34 | 0 | 16/16 | 0 | 13 | 0 | 22 | 2 |
| Narrow workroom | E | 14 | 25 | 0 | 16/16 | 0 | 4 | 0 | 12 | 1 |
| Narrow workroom | F | 14 | 25 | 0 | 16/16 | 0 | 0 | 0 | 12 | 3 |
| Narrow workroom | F+ | 14 | 25 | 0 | 16/16 | 0 | 0 | 0 | 12 | 3 |
| Great hall | A | 10 | 23 | 0 | 14/14 | 0 | 1 | 0 | 8 | 0 |
| Great hall | D | 10 | 23 | 0 | 14/14 | 0 | 0 | 0 | 8 | 4 |
| Great hall | E | 10 | 23 | 0 | 14/14 | 0 | 1 | 0 | 8 | 0 |
| Great hall | F | 10 | 23 | 0 | 14/14 | 0 | 0 | 0 | 8 | 2 |
| Great hall | F+ | 10 | 23 | 0 | 14/14 | 0 | 0 | 0 | 8 | 2 |
| L-shaped parlor | A | 20 | 41 | 0 | 18/22 | 0 | 18 | 8 | 19 | 0 |
| L-shaped parlor | D | 17 | 39 | 0 | 20/22 | 0 | 5 | 0 | 19 | 3 |
| L-shaped parlor | E | 20 | 41 | 0 | 18/22 | 0 | 17 | 8 | 19 | 1 |
| L-shaped parlor | F | 20 | 41 | 0 | 20/22 | 0 | 10 | 0 | 19 | 3 |
| L-shaped parlor | F+ | 20 | 41 | 0 | 20/22 | 0 | 10 | 0 | 19 | 3 |
| Recess | A | 5 | 7 | 0 | 0/0 | 0 | 0 | 0 | 3 | 0 |
| Recess | D | 5 | 7 | 0 | 0/0 | 0 | 0 | 0 | 3 | 3 |
| Recess | E | 5 | 7 | 0 | 0/0 | 0 | 0 | 0 | 3 | 1 |
| Recess | F | 5 | 7 | 0 | 0/0 | 0 | 1 | 0 | 3 | 3 |
| Recess | F+ | 5 | 7 | 0 | 0/0 | 0 | 1 | 0 | 3 | 3 |
| Pillar | A | 17 | 39 | 0 | 25/28 | 0 | 7 | 0 | 18 | 0 |
| Pillar | D | 18 | 40 | 0 | 26/28 | 0 | 0 | 0 | 18 | 2 |
| Pillar | E | 17 | 39 | 0 | 26/28 | 0 | 0 | 0 | 18 | 1 |
| Pillar | F | 17 | 39 | 0 | 26/28 | 0 | 0 | 0 | 18 | 3 |
| Pillar | F+ | 17 | 39 | 0 | 26/28 | 0 | 0 | 0 | 18 | 3 |
| Two bays | A | 5 | 5 | 0 | 0/0 | 0 | 0 | 0 | 3 | 0 |
| Two bays | D | 5 | 5 | 0 | 0/0 | 0 | 0 | 0 | 3 | 2 |
| Two bays | E | 5 | 5 | 0 | 0/0 | 0 | 0 | 0 | 3 | 0 |
| Two bays | F | 5 | 5 | 0 | 0/0 | 0 | 0 | 0 | 3 | 2 |
| Two bays | F+ | 5 | 5 | 0 | 0/0 | 0 | 0 | 0 | 3 | 2 |
| Six openings | A | 18 | 43 | 0 | 25/28 | 0 | 4 | 38 | 16 | 0 |
| Six openings | D | 19 | 44 | 0 | 24/24 | 0 | 1 | 34 | 21 | 4 |
| Six openings | E | 18 | 43 | 0 | 26/28 | 0 | 7 | 42 | 16 | 3 |
| Six openings | F | 18 | 43 | 0 | 26/28 | 0 | 7 | 40 | 16 | 4 |
| Six openings | F+ | 18 | 43 | 0 | 26/28 | 0 | 7 | 40 | 16 | 4 |
| Clustered doors | A | 19 | 40 | 0 | 26/26 | 0 | 11 | 38 | 19 | 0 |
| Clustered doors | D | 31 | 66 | 0 | 41/44 | 0 | 9 | 4 | 29 | 0 |
| Clustered doors | E | 19 | 40 | 0 | 26/26 | 0 | 1 | 2 | 21 | 2 |
| Clustered doors | F | 19 | 40 | 0 | 26/26 | 0 | 1 | 2 | 21 | 2 |
| Clustered doors | F+ | 19 | 40 | 0 | 26/26 | 0 | 1 | 2 | 21 | 2 |
| Banquet | A | 38 | 76 | 0 | 56/58 | 2 | 7 | 0 | 34 | 0 |
| Banquet | D | 34 | 70 | 0 | 58/58 | 0 | 11 | 8 | 36 | 1 |
| Banquet | E | 38 | 76 | 0 | 56/58 | 2 | 7 | 0 | 34 | 0 |
| Banquet | F | 38 | 76 | 0 | 56/58 | 2 | 6 | 0 | 35 | 1 |
| Banquet | F+ | 38 | 76 | 0 | 56/58 | 2 | 6 | 0 | 35 | 1 |
| Dormitory | A | 7 | 34 | 1 | 19/20 | 0 | 0 | 0 | 8 | 0 |
| Dormitory | D | 7 | 34 | 0 | 20/20 | 0 | 0 | 0 | 8 | 2 |
| Dormitory | E | 7 | 34 | 0 | 20/20 | 0 | 0 | 0 | 8 | 1 |
| Dormitory | F | 7 | 34 | 0 | 20/20 | 0 | 0 | 0 | 8 | 1 |
| Dormitory | F+ | 7 | 34 | 0 | 20/20 | 0 | 0 | 0 | 8 | 1 |
| Study and lounge | A | 12 | 34 | 0 | 23/24 | 0 | 6 | 0 | 16 | 0 |
| Study and lounge | D | 25 | 59 | 1 | 24/24 | 0 | 5 | 0 | 35 | 1 |
| Study and lounge | E | 12 | 34 | 0 | 23/24 | 0 | 6 | 0 | 16 | 0 |
| Study and lounge | F | 12 | 34 | 0 | 24/24 | 0 | 0 | 0 | 16 | 3 |
| Study and lounge | F+ | 12 | 34 | 0 | 24/24 | 0 | 0 | 0 | 16 | 3 |
| Library | A | 21 | 34 | 0 | 11/12 | 0 | 1 | 0 | 20 | 0 |
| Library | D | 21 | 37 | 0 | 12/12 | 0 | 1 | 0 | 22 | 3 |
| Library | E | 21 | 34 | 0 | 12/12 | 0 | 1 | 0 | 21 | 1 |
| Library | F | 21 | 34 | 0 | 12/12 | 0 | 1 | 0 | 21 | 1 |
| Library | F+ | 21 | 34 | 0 | 12/12 | 0 | 1 | 0 | 21 | 1 |
| Kitchen and dining | A | 20 | 52 | 0 | 44/46 | 1 | 6 | 2 | 15 | 0 |
| Kitchen and dining | D | 23 | 55 | 0 | 44/46 | 0 | 6 | 0 | 19 | 4 |
| Kitchen and dining | E | 20 | 52 | 0 | 44/46 | 1 | 6 | 2 | 15 | 0 |
| Kitchen and dining | F | 20 | 52 | 0 | 46/46 | 0 | 2 | 0 | 16 | 3 |
| Kitchen and dining | F+ | 20 | 52 | 0 | 46/46 | 0 | 2 | 0 | 16 | 3 |
| Room for two tables | A | 4 | 18 | 1 | 18/26 | 0 | 0 | 0 | 2 | 0 |
| Room for two tables | D | 4 | 18 | 0 | 26/26 | 0 | 0 | 0 | 2 | 2 |
| Room for two tables | E | 4 | 18 | 0 | 26/26 | 0 | 0 | 0 | 2 | 1 |
| Room for two tables | F | 4 | 18 | 0 | 26/26 | 0 | 0 | 0 | 2 | 1 |
| Room for two tables | F+ | 4 | 18 | 0 | 26/26 | 0 | 0 | 0 | 2 | 1 |
| Crowded end | A | 6 | 21 | 1 | 14/22 | 0 | 0 | 0 | 5 | 0 |
| Crowded end | D | 6 | 21 | 0 | 22/22 | 0 | 0 | 0 | 5 | 2 |
| Crowded end | E | 6 | 21 | 0 | 22/22 | 0 | 0 | 0 | 5 | 1 |
| Crowded end | F | 6 | 21 | 0 | 22/22 | 0 | 0 | 0 | 5 | 3 |
| Crowded end | F+ | 6 | 21 | 0 | 22/22 | 0 | 0 | 0 | 5 | 3 |
| Competing dining sets | A | 6 | 28 | 1 | 20/32 | 0 | 0 | 0 | 4 | 0 |
| Competing dining sets | D | 6 | 28 | 0 | 32/32 | 0 | 0 | 0 | 4 | 1 |
| Competing dining sets | E | 6 | 28 | 0 | 32/32 | 0 | 0 | 0 | 4 | 1 |
| Competing dining sets | F | 6 | 28 | 0 | 32/32 | 0 | 0 | 0 | 4 | 1 |
| Competing dining sets | F+ | 6 | 28 | 0 | 32/32 | 0 | 0 | 0 | 4 | 1 |
| Sleeping and writing | A | 16 | 32 | 0 | 8/8 | 0 | 0 | 0 | 14 | 0 |
| Sleeping and writing | D | 16 | 32 | 0 | 8/8 | 0 | 2 | 0 | 13 | 1 |
| Sleeping and writing | E | 16 | 32 | 0 | 8/8 | 0 | 0 | 0 | 14 | 0 |
| Sleeping and writing | F | 16 | 32 | 0 | 8/8 | 0 | 0 | 0 | 14 | 2 |
| Sleeping and writing | F+ | 16 | 32 | 0 | 8/8 | 0 | 0 | 0 | 14 | 2 |
| Sparse hall | A | 9 | 14 | 0 | 14/14 | 0 | 0 | 0 | 8 | 0 |
| Sparse hall | D | 9 | 14 | 0 | 14/14 | 0 | 0 | 0 | 8 | 0 |
| Sparse hall | E | 9 | 14 | 0 | 14/14 | 0 | 0 | 0 | 8 | 0 |
| Sparse hall | F | 9 | 14 | 0 | 14/14 | 0 | 0 | 0 | 8 | 0 |
| Sparse hall | F+ | 9 | 14 | 0 | 14/14 | 0 | 0 | 0 | 8 | 0 |

## Calibration

| Policy | Rooms | Moves | Trials | Contact | Unrelated | Table edge | Bed edge | Cuts | Capacity | Severe | Vetoes | Pass ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 149 | 0 | 0 | 4 | 30 | 367 | 92 | 199 | 387 | 0 | 0 | 0.1 |
| fixed D | 149 | 122 | 1535 | 1 | 9 | 399 | 110 | 186 | 395 | 4 | 0 | 1318.7 |
| E | 149 | 29 | 85 | 1 | 19 | 396 | 111 | 186 | 391 | 0 | 0 | 104.7 |
| D budget | 149 | 122 | 164 | 1 | 9 | 399 | 110 | 186 | 395 | 4 | 0 | 453.9 |
| defects only | 149 | 34 | 50 | 1 | 19 | 400 | 111 | 170 | 391 | 1 | 0 | 98.8 |
| area | 149 | 109 | 139 | 1 | 12 | 400 | 110 | 195 | 395 | 5 | 0 | 350.5 |
| potential | 149 | 109 | 143 | 1 | 10 | 400 | 113 | 192 | 395 | 4 | 0 | 366.6 |
| first | 149 | 112 | 143 | 1 | 11 | 402 | 109 | 173 | 395 | 4 | 0 | 352.1 |
| short | 149 | 110 | 140 | 1 | 11 | 401 | 109 | 171 | 394 | 4 | 0 | 323.2 |
| few groups | 149 | 75 | 91 | 2 | 17 | 399 | 111 | 191 | 393 | 3 | 0 | 237.6 |
| deep | 149 | 118 | 157 | 1 | 8 | 402 | 110 | 177 | 395 | 4 | 0 | 418.2 |
| general | 149 | 112 | 143 | 1 | 11 | 402 | 109 | 173 | 395 | 4 | 0 | 354.1 |
| looser | 149 | 112 | 149 | 1 | 11 | 401 | 109 | 168 | 394 | 0 | 5 | 354.9 |
| guarded | 149 | 112 | 149 | 1 | 11 | 401 | 109 | 168 | 394 | 0 | 5 | 347.2 |

## Other development floors

| Policy | Rooms | Moves | Trials | Contact | Unrelated | Table edge | Bed edge | Cuts | Capacity | Severe | Vetoes | Pass ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 190 | 0 | 0 | 3 | 47 | 428 | 156 | 242 | 439 | 0 | 0 | 0.1 |
| first | 190 | 136 | 209 | 1 | 16 | 463 | 183 | 221 | 447 | 4 | 0 | 405.8 |
| general | 190 | 135 | 207 | 1 | 16 | 465 | 183 | 225 | 447 | 4 | 0 | 393.4 |
| looser | 190 | 134 | 209 | 1 | 16 | 465 | 181 | 202 | 447 | 2 | 3 | 407.4 |
| guarded | 190 | 133 | 213 | 1 | 16 | 465 | 181 | 202 | 447 | 0 | 7 | 401.5 |
