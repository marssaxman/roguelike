# Measurements

The primary comparison uses the ten matched towers. Fixed D replays A's possessions. E uses the identical inventory in both comparisons. See [the method](METHOD.md) for definitions and [the report](REPORT.md) for interpretation.

## Cohort and occupancy

| Mode | Rooms | Area | Objects | Tiles occupied | Coverage | Bare tiles | Empty rooms | Empty area | Zero intent | Sparse nonempty |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |
| D | 2098 | 99146 | 6723 | 13723 | 13.8% | 85423 | 724 | 22.6% | 592 | 162 |
| E | 2098 | 99146 | 6618 | 13704 | 13.8% | 85442 | 724 | 22.6% | 592 | 163 |

## Vacancy by room area

| Area | Rooms | Interior tiles | Zero intent | Empty rooms A / D / E |
| --- | --- | --- | --- | --- |
| 1–22 | 704 | 12900 | 370 | 419 / 419 / 419 |
| 23–65 | 784 | 33952 | 184 | 244 / 244 / 244 |
| 66–110 | 489 | 37653 | 35 | 55 / 55 / 55 |
| 111–1000 | 121 | 14641 | 3 | 6 / 6 / 6 |

## Composition and contact

| Mode | Large pairs | Touching | Rooms affected / eligible | Unrelated contacts | Long tables | Parallel touching | Parallel gap 1 | Spanning risk | Mean depth | Mean imbalance |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 391 | 55 | 49 / 232 | 410 | 422 | 8 | 11 | 50 | 2.094 | 2.110 |
| D | 368 | 12 | 12 / 222 | 167 | 419 | 4 | 9 | 42 | 2.295 | 1.192 |
| E | 391 | 9 | 8 / 232 | 175 | 422 | 1 | 17 | 48 | 2.190 | 1.620 |

## Clearance and use

| Mode | Usable table edge | Bed edge | Standing | Comfortable | Chairs usable | ≥2 exits | Assembly seats | Lost seats | Shared seats | Clear recorded face |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 81.6% | 78.1% | 12937 | 10631 | 2251 | 1565 | 1920 | 54 | 373 | 84.9% |
| D | 90.6% | 87.7% | 14320 | 12212 | 2331 | 1786 | 1974 | 29 | 441 | 86.2% |
| E | 89.1% | 88.4% | 14031 | 11812 | 2259 | 1637 | 1920 | 46 | 383 | 86.5% |

## Circulation and maneuvering

| Mode | Endpoint pairs | Extra steps | Worst extra | New cuts | Loops | Dead ends | Wide floor | Largest wide, median | Remote floor |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 6101 | 3010 | 26 | 2376 | 50700 | 1455 | 92.0% | 32.0 | 76.1% |
| D | 6101 | 2772 | 22 | 2268 | 49135 | 1409 | 92.0% | 30.0 | 74.1% |
| E | 6101 | 2740 | 24 | 2223 | 49778 | 1417 | 91.4% | 32.0 | 74.7% |

## Spatial distribution in furnished rooms of 49+ tiles

| Mode | Rooms | Offset | Internal offset | Peak excess | Remote patch | Excess >20 points + vacancy | Excess >30 points + vacancy |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 924 | 0.134 | 0.172 | 0.239 | 34.0 | 418 | 208 |
| D | 924 | 0.104 | 0.085 | 0.206 | 30.0 | 314 | 105 |
| E | 924 | 0.119 | 0.142 | 0.221 | 31.0 | 360 | 160 |
Both thresholds require at least 30% remote area. The 30-point threshold uses the corrected crowding flag.

## Demand and realized capacities

| Activity | Total intent | Rooms with intent | A | D | E |
| --- | --- | --- | --- | --- | --- |
| cooking | 446.16 | 440 | 213 | 218 | 216 |
| eating | 446.16 | 416 | 1632 | 1719 | 1647 |
| reading | 297.44 | 417 | 410 | 471 | 424 |
| writing | 297.44 | 420 | 299 | 318 | 299 |
| sleeping | 446.16 | 412 | 459 | 455 | 459 |
| bathing | 297.44 | 370 | 369 | 392 | 369 |
| lounging | 446.16 | 428 | 928 | 929 | 931 |
| storage | 297.44 | 415 | 1561 | 1587 | 1564 |

## Activity overlap and attainment

| Mode | Capacity sum | Requested room-uses | Realized requested | Unrequested realized | Assemblies | Rooms with 2+ actual uses |
| --- | --- | --- | --- | --- | --- | --- |
| A | 5871 | 3318 | 1802 | 680 | 616 | 716 |
| D | 6089 | 3318 | 1832 | 698 | 636 | 710 |
| E | 5909 | 3318 | 1806 | 690 | 616 | 719 |

## Requested uses with positive capacity

| Activity | A | D | E |
| --- | --- | --- | --- |
| cooking | 41.1% | 43.4% | 41.6% |
| eating | 62.5% | 61.8% | 62.5% |
| reading | 32.6% | 35.3% | 32.6% |
| writing | 47.4% | 49.0% | 47.4% |
| sleeping | 55.6% | 54.9% | 55.6% |
| bathing | 56.5% | 58.6% | 56.5% |
| lounging | 59.6% | 58.4% | 59.8% |
| storage | 80.2% | 81.4% | 80.5% |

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

These probes use the game’s route planner with an empty floor, a door-capable actor at the arrival point and the game’s actual activity opportunities. The number of opportunities includes multiple uses for a position. The detailed assessment also counts activities without a household action.

## Furniture vocabulary

| Kind | A | D | E |
| --- | --- | --- | --- |
| armchair | 257 | 268 | 257 |
| bathtub | 217 | 220 | 217 |
| bed | 298 | 293 | 298 |
| bedside stand | 152 | 154 | 152 |
| bookcase | 642 | 644 | 642 |
| chair | 2308 | 2360 | 2308 |
| chest | 352 | 342 | 352 |
| cupboard | 595 | 614 | 595 |
| desk | 299 | 319 | 299 |
| range | 250 | 249 | 250 |
| settee | 270 | 264 | 270 |
| washstand | 158 | 173 | 158 |
| worktable | 820 | 823 | 820 |

## Footprints and combinations

| Mode | Different kind + size inventories | Different kind sets | Sizes of worktables | Sizes of bookcases | Mixed rooms | Single object | Exactly centered large tables |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A | 946 | 346 | 10 | 6 | 1117 | 230 | 1 / 617 |
| D | 931 | 352 | 10 | 6 | 1113 | 233 | 11 / 608 |
| E | 946 | 346 | 10 | 6 | 1117 | 230 | 7 / 617 |

Centering is measured only for tables of three or more tiles. It is descriptive. Production rooms are rectangular and have odd dimensions, making exact centering impossible for an even-length table.

## Three redraws of the same six floors

| Mode | Rooms | Nonempty original | Any furnished | 3 inventories | 3 layouts | Same inventory pairs | Different positions | Capacity 1 | Capacity 2 | Capacity 3 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 148 | 99 | 109 | 96 | 99 | 8 | 7 | 392 | 378 | 376 |
| D | 148 | 99 | 109 | 96 | 98 | 8 | 4 | 407 | 426 | 393 |
| E | 148 | 99 | 109 | 96 | 99 | 8 | 7 | 395 | 381 | 377 |

The redraws use variants 1–3 for seeds 42 and 109, floors 1, 5 and 8. The inventory signature is a multiset of kinds and catalogue dimensions. The layout signature also includes orientation, position and working face. Empty versus furnished counts as a difference. Identical inventory pairs exclude empty rooms.

## Retention with identical possessions

| Measure | A | Fixed D | E | Retained |
| --- | --- | --- | --- | --- |
| Large contacts | 55 | 12 | 9 | 107.0% |
| Rooms with large contact | 49 | 12 | 8 | 110.8% |
| Unrelated contacts | 410 | 149 | 175 | 90.0% |
| Parallel touching tables | 8 | 3 | 1 | 140.0% |
| Parallel gap one | 11 | 13 | 17 | — |
| Spanning risk | 50 | 42 | 48 | 25.0% |
| Usable table edge (%) | 81.637 | 89.873 | 89.120 | 90.9% |
| Usable bed edge (%) | 78.054 | 87.126 | 88.393 | 114.0% |
| Mean opposing imbalance | 2.110 | 1.259 | 1.620 | 57.5% |
| Mean clear depth | 2.094 | 2.288 | 2.190 | 49.5% |
| Crowding with unused space | 208 | 127 | 160 | 59.3% |
| Mean local excess | 0.239 | 0.207 | 0.221 | 55.9% |
| Internal offset | 0.172 | 0.089 | 0.142 | 35.8% |
| Occupied offset | 0.134 | 0.106 | 0.119 | 53.3% |
| Remote floor (%) | 76.131 | 74.170 | 74.729 | — |
| Wide floor (%) | 92.037 | 92.194 | 91.401 | — |
| Lost assembly seats | 54 | 41 | 46 | 61.5% |
| Usable chairs | 2251 | 2264 | 2259 | 61.5% |
| Chairs with ≥2 exits | 1565 | 1675 | 1637 | 65.5% |
| Standing positions | 12937 | 14448 | 14031 | 72.4% |
| Comfortable positions | 10631 | 12411 | 11812 | 66.3% |
| New cuts | 2376 | 2132 | 2223 | 62.7% |
| Extra steps | 3010 | 2452 | 2740 | 48.4% |
| Loops | 50700 | 49360 | 49778 | — |
| Dead ends | 1455 | 1360 | 1417 | 40.0% |
| Total capacity | 5871 | 6008 | 5909 | 27.7% |
| Realized requests | 1802 | 1830 | 1806 | 14.3% |
| Supported bed heads | 74 | 276 | 151 | 38.1% |
| Unambiguous bedside pairs | 15 | 68 | 15 | 0.0% |

Retention is the signed improvement of E divided by that of the corresponding D run. A dash marks descriptive measures, a baseline loss, or a difference smaller than the reporting threshold. The same A possessions appear in all three columns.

## Retention with ordinary acquisition

| Measure | A | D | E | Retained |
| --- | --- | --- | --- | --- |
| Large contacts | 55 | 12 | 9 | 107.0% |
| Rooms with large contact | 49 | 12 | 8 | 110.8% |
| Unrelated contacts | 410 | 167 | 175 | 96.7% |
| Parallel touching tables | 8 | 4 | 1 | 175.0% |
| Parallel gap one | 11 | 9 | 17 | — |
| Spanning risk | 50 | 42 | 48 | 25.0% |
| Usable table edge (%) | 81.637 | 90.629 | 89.120 | 83.2% |
| Usable bed edge (%) | 78.054 | 87.750 | 88.393 | 106.6% |
| Mean opposing imbalance | 2.110 | 1.192 | 1.620 | 53.3% |
| Mean clear depth | 2.094 | 2.295 | 2.190 | 47.8% |
| Crowding with unused space | 208 | 105 | 160 | 46.6% |
| Mean local excess | 0.239 | 0.206 | 0.221 | 54.0% |
| Internal offset | 0.172 | 0.085 | 0.142 | 34.0% |
| Occupied offset | 0.134 | 0.104 | 0.119 | 50.4% |
| Remote floor (%) | 76.131 | 74.111 | 74.729 | — |
| Wide floor (%) | 92.037 | 92.003 | 91.401 | — |
| Lost assembly seats | 54 | 29 | 46 | 32.0% |
| Usable chairs | 2251 | 2331 | 2259 | 10.0% |
| Chairs with ≥2 exits | 1565 | 1786 | 1637 | 32.6% |
| Standing positions | 12937 | 14320 | 14031 | 79.1% |
| Comfortable positions | 10631 | 12212 | 11812 | 74.7% |
| New cuts | 2376 | 2268 | 2223 | 141.7% |
| Extra steps | 3010 | 2772 | 2740 | 113.4% |
| Loops | 50700 | 49135 | 49778 | — |
| Dead ends | 1455 | 1409 | 1417 | 82.6% |
| Total capacity | 5871 | 6089 | 5909 | 17.4% |
| Realized requests | 1802 | 1832 | 1806 | 13.3% |
| Supported bed heads | 74 | 272 | 151 | 38.9% |
| Unambiguous bedside pairs | 15 | 70 | 15 | 0.0% |

Retention is the signed improvement of E divided by that of the corresponding D run. A dash marks descriptive measures, a baseline loss, or a difference smaller than the reporting threshold. D acquires its own inventory here. These ratios combine changes of quantity and arrangement.

## Matched changes by furnished room

| Outcome | D better | D worse | E better | E worse | E misses D gain | D tried, no advantage | E ahead | D ahead |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| touch | 39 | 0 | 43 | 0 | 1 | 1349 | 6 | 2 |
| unrelated | 225 | 17 | 195 | 0 | 52 | 1287 | 44 | 64 |
| usable | 227 | 15 | 190 | 3 | 43 | 1288 | 28 | 63 |
| bed_usable | 105 | 36 | 95 | 1 | 14 | 1324 | 54 | 27 |
| lost | 13 | 0 | 8 | 0 | 5 | 1346 | 0 | 5 |
| new_cuts | 260 | 172 | 111 | 71 | 161 | 1155 | 146 | 196 |
| extra | 194 | 117 | 74 | 53 | 133 | 1198 | 105 | 153 |
| comfortable | 623 | 108 | 319 | 35 | 322 | 939 | 146 | 412 |
| capacity | 104 | 0 | 31 | 0 | 79 | 1267 | 6 | 84 |
| satisfied | 28 | 0 | 4 | 0 | 24 | 1327 | 0 | 24 |
| crowded_open | 102 | 21 | 51 | 3 | 54 | 1295 | 23 | 56 |

D is the fixed-inventory pass. Better and worse compare to A. A miss means D improved the measure and E did not. No advantage includes ties and worse values after at least one D trial. A room may contribute to several measures.

In 802 of 1351 furnished rooms with D trials, D gained no advantage over E on any of large or unrelated contacts, new cuts, lost seats, table or bed edge, comfortable positions or total capacity. This screen omits aesthetics and other measures.

## Defects introduced in previously unaffected rooms

| Measure | Fixed D | E |
| --- | --- | --- |
| touch | 0 | 0 |
| unrelated | 12 | 0 |
| parallel | 1 | 0 |
| lost | 0 | 0 |
| new_cuts | 70 | 20 |
| crowded_open | 21 | 3 |

The [room index](room-index.json.gz) gives the seed, floor and room for each miss, regression, new defect and trial without an advantage. It uses the same fixed possessions as the tables above.

## Fixed inventory activity capacities

| Activity | A | Fixed D | E | Retained |
| --- | --- | --- | --- | --- |
| cooking | 213 | 222 | 216 | 33.3% |
| eating | 1632 | 1659 | 1647 | 55.6% |
| reading | 410 | 491 | 424 | 17.3% |
| writing | 299 | 299 | 299 | — |
| sleeping | 459 | 459 | 459 | — |
| bathing | 369 | 371 | 369 | — |
| lounging | 928 | 935 | 931 | 42.9% |
| storage | 1561 | 1572 | 1564 | 27.3% |

## Defect coverage by the selective pass

| Control issue | Rooms | Flagged | Improved | Unchanged | Worse |
| --- | --- | --- | --- | --- | --- |
| touch | 49 | 49 | 43 | 6 | 0 |
| unrelated | 293 | 225 | 195 | 98 | 0 |
| parallel | 8 | 8 | 7 | 1 | 0 |
| lost | 34 | 34 | 8 | 26 | 0 |
| new_cuts | 598 | 348 | 111 | 436 | 51 |
| crowded_open | 208 | 146 | 51 | 157 | 0 |

## Worst room changes with the same possessions

| Outcome | Mode | Seed / floor / room | A | After | Difference |
| --- | --- | --- | --- | --- | --- |
| touch | Fixed D | 6 / 1 / 1 | 0.0 | 0.0 | 0.0 |
| touch | E | 6 / 1 / 1 | 0.0 | 0.0 | 0.0 |
| unrelated | Fixed D | 17 / 1 / 26 | 0.0 | 2.0 | 2.0 |
| unrelated | E | 6 / 1 / 1 | 0.0 | 0.0 | 0.0 |
| new_cuts | Fixed D | 83 / 6 / 3 | 0.0 | 9.0 | 9.0 |
| new_cuts | E | 20261220 / 4 / 28 | 5.0 | 13.0 | 8.0 |
| extra | Fixed D | 109 / 3 / 18 | 6.0 | 60.0 | 54.0 |
| extra | E | 20261220 / 2 / 30 | 0.0 | 26.0 | 26.0 |
| usable | Fixed D | 6 / 2 / 18 | 8.0 | 5.0 | -3.0 |
| usable | E | 6 / 2 / 22 | 11.0 | 7.0 | -4.0 |
| bed_usable | Fixed D | 53 / 4 / 13 | 13.0 | 10.0 | -3.0 |
| bed_usable | E | 701 / 4 / 11 | 5.0 | 4.0 | -1.0 |
| comfortable | Fixed D | 257 / 2 / 14 | 18.0 | 11.0 | -7.0 |
| comfortable | E | 6 / 1 / 21 | 28.0 | 22.0 | -6.0 |

## Selective pass

| Furnished rooms | Flagged | No flags | Flagged, unchanged | Changed | Groups flagged | Visits | Checks | Assessments | Moves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1374 | 577 | 797 | 167 | 410 | 933 | 787 | 1596 | 988 | 468 |

## Initial flags by reason

| Reason | Groups | Rooms | Initially flagged groups visited | Rooms changed |
| --- | --- | --- | --- | --- |
| frontage | 497 | 387 | 474 | 285 |
| unrelated contact | 262 | 141 | 178 | 127 |
| seat access | 227 | 182 | 222 | 85 |
| large contact | 217 | 102 | 155 | 95 |
| imbalance | 207 | 193 | 201 | 155 |

## Candidate exclusions and trial vetoes

| Reason | Events |
| --- | --- |
| new contact | 4992 |
| seat mask | 4515 |
| seat exit | 509 |
| gain | 483 |
| BLOCKS_ACCESS | 243 |
| chair circulation | 142 |
| capacity | 102 |
| ISOLATES_FLOOR | 92 |
| BLOCKS_CIRCULATION | 52 |
| chair geometry | 12 |
| lost seat | 2 |
| removal disconnects | 1 |

Seat mask, seat exit and new contact are preliminary screens. A disconnected removal rejects a visit. Other vetoes follow a shortlisted trial. Flags can overlap. A visited group may have been flagged after a preceding move.

## Net effect per committed move

| Outcome | Fixed D | E |
| --- | --- | --- |
| touch | 0.022 | 0.098 |
| unrelated | 0.131 | 0.502 |
| usable | 0.313 | 1.209 |
| bed_usable | 0.090 | 0.436 |
| new_cuts | 0.123 | 0.327 |
| capacity | 0.069 | 0.081 |
| comfortable | 0.894 | 2.524 |

Positive means improvement. These are net room-level changes divided by all accepted moves, including moves that left the particular measure unchanged.

## Case-by-case fixed comparison

| Seed | Large contacts A / D / E | Unrelated A / D / E | Edge A / D / E | Cuts A / D / E | Flagged | Changed | Moves E |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 8 / 3 / 2 | 37 / 12 / 11 | 76.8% / 87.1% / 86.3% | 217 / 204 / 221 | 47 | 39 | 48 |
| 42 | 8 / 3 / 2 | 49 / 17 / 16 | 82.4% / 89.9% / 90.3% | 250 / 227 / 235 | 65 | 50 | 59 |
| 109 | 2 / 0 / 0 | 26 / 9 / 15 | 87.2% / 95.1% / 94.4% | 172 / 135 / 150 | 42 | 32 | 35 |
| 17 | 6 / 2 / 1 | 36 / 14 / 16 | 80.6% / 90.1% / 89.3% | 267 / 240 / 250 | 58 | 40 | 44 |
| 53 | 4 / 0 / 0 | 38 / 14 / 16 | 81.6% / 91.0% / 90.1% | 247 / 224 / 232 | 70 | 48 | 53 |
| 83 | 4 / 0 / 0 | 47 / 17 / 21 | 82.3% / 88.3% / 87.1% | 282 / 249 / 253 | 53 | 38 | 42 |
| 131 | 5 / 0 / 0 | 46 / 18 / 20 | 81.6% / 89.8% / 88.9% | 231 / 250 / 223 | 64 | 43 | 49 |
| 257 | 5 / 1 / 0 | 43 / 17 / 21 | 83.9% / 89.7% / 88.8% | 230 / 197 / 210 | 55 | 38 | 42 |
| 701 | 5 / 1 / 0 | 35 / 6 / 10 | 82.1% / 90.4% / 89.3% | 222 / 196 / 216 | 64 | 40 | 47 |
| 20261220 | 8 / 2 / 4 | 53 / 25 / 29 | 79.2% / 88.1% / 87.6% | 258 / 210 / 233 | 59 | 42 | 49 |

## Existing associations under fixed inventory

| Relationship | Mode | Original | Lost | Gained |
| --- | --- | --- | --- | --- |
| Bed head supported | D | 74 | 0 | 202 |
| Bed head supported | E | 74 | 0 | 77 |
| Unique head-side stand | D | 15 | 7 | 60 |
| Unique head-side stand | E | 15 | 0 | 0 |

## Room changes and repeated motifs

| Mode | Furnished | Changed vs A | Unchanged | Unique motifs | Most common | Horizontal tables | Vertical tables | Centered tables | Mirror symmetry |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 1374 | 0 | 1374 | 1364 | 2 | 316 | 301 | 1 | 90 |
| Fixed D | 1374 | 1044 | 330 | 1323 | 6 | 310 | 307 | 14 | 158 |
| E | 1374 | 410 | 964 | 1358 | 2 | 323 | 294 | 7 | 114 |

## Isolated generation costs

| Mode | Tower s | Floor ms | Room ms | Peak RSS MiB | Initial RSS MiB |
| --- | --- | --- | --- | --- | --- |
| A | 1.78 / 1.99 / 1.99 | 177.90 / 247.97 / 267.03 | 2.84 / 24.41 / 101.32 | 61.27 / 62.48 / 62.48 | 55.68 |
| D | 5.00 / 5.63 / 5.63 | 547.89 / 771.69 / 965.82 | 8.81 / 88.28 / 238.34 | 62.84 / 64.26 / 64.26 | 55.69 |
| E | 1.99 / 2.38 / 2.38 | 210.93 / 304.05 / 341.82 | 3.36 / 30.65 / 87.57 | 62.76 / 64.16 / 64.16 | 55.65 |

Triples show median / upper empirical p95 / maximum. With ten towers the last two coincide. Initial RSS is the median high-water mark after warmup. The fixed pass starts with saved possessions, so its total is not an end-to-end tower time.

## Matched tower clocks

| Seed | Rooms | A s | D s | E s | E overhead | D extra cost avoided | Fixed D pass ms | E pass ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 6 | 172 | 1.675 | 4.961 | 1.971 | 17.7% | 91.0% | 2626.5 | 224.0 |
| 42 | 234 | 1.868 | 5.204 | 2.097 | 12.2% | 93.1% | 2667.1 | 261.2 |
| 109 | 190 | 1.517 | 4.335 | 1.763 | 16.2% | 91.3% | 2576.4 | 171.2 |
| 17 | 196 | 1.660 | 4.458 | 1.925 | 16.0% | 90.5% | 2365.4 | 205.2 |
| 53 | 241 | 1.885 | 5.368 | 2.256 | 19.7% | 89.4% | 2947.0 | 282.2 |
| 83 | 191 | 1.862 | 5.031 | 2.015 | 8.2% | 95.2% | 2584.5 | 263.7 |
| 131 | 245 | 1.988 | 5.626 | 2.380 | 19.7% | 89.2% | 2921.9 | 312.6 |
| 257 | 205 | 1.699 | 4.916 | 1.952 | 14.9% | 92.1% | 2631.7 | 235.8 |
| 701 | 195 | 1.607 | 4.337 | 1.875 | 16.7% | 90.2% | 2407.9 | 237.0 |
| 20261220 | 229 | 1.860 | 5.300 | 2.176 | 17.0% | 90.8% | 2918.5 | 233.6 |

Median paired overhead relative to A is 16.5%. Median share of additional D time avoided is 90.9%.

## Room size and inventory scaling

| Band | Rooms A | A ms | D ms | E ms | E pass ms |
| --- | --- | --- | --- | --- | --- |
| area 1–22 | 704 | 0.42 / 4.63 / 9.72 | 0.34 / 12.87 / 23.89 | 0.48 / 5.54 / 16.77 | 0.01 / 1.48 / 5.56 |
| area 23–65 | 784 | 3.27 / 12.96 / 32.77 | 11.19 / 41.91 / 82.74 | 3.62 / 15.83 / 40.03 | 0.08 / 3.81 / 13.34 |
| area 66–110 | 489 | 9.83 / 30.64 / 52.23 | 37.71 / 100.31 / 154.53 | 11.36 / 34.27 / 61.76 | 0.17 / 7.69 / 24.96 |
| area 111–1000 | 121 | 22.68 / 63.50 / 101.32 | 88.37 / 178.10 / 238.34 | 30.96 / 79.08 / 87.57 | 4.00 / 14.05 / 51.24 |
| count 0–0 | 724 | 0.34 / 0.62 / 1.30 | 0.28 / 0.51 / 0.98 | 0.37 / 0.66 / 1.17 | 0.01 / 0.02 / 0.06 |
| count 1–3 | 670 | 3.05 / 9.69 / 39.04 | 9.89 / 35.37 / 75.81 | 3.50 / 12.27 / 30.73 | 0.08 / 3.04 / 8.20 |
| count 4–8 | 500 | 8.98 / 27.11 / 77.64 | 34.02 / 94.46 / 180.75 | 10.86 / 32.53 / 59.22 | 0.50 / 6.47 / 24.96 |
| count 9–16 | 175 | 17.84 / 50.28 / 101.32 | 61.30 / 161.51 / 238.34 | 23.50 / 58.41 / 81.00 | 3.82 / 11.23 / 31.67 |
| count 17–1000 | 29 | 27.34 / 73.77 / 88.73 | 86.48 / 170.09 / 221.46 | 37.67 / 86.03 / 87.57 | 8.87 / 22.08 / 51.24 |

## Most expensive rooms

| Mode | Seed / floor / room | Area | Objects | Generation ms | Reflow ms |
| --- | --- | --- | --- | --- | --- |
| A | 42 / 7 / 5 | 121 | 15 | 101.32 | 0.00 |
| D | 701 / 5 / 17 | 121 | 11 | 238.34 | 146.36 |
| E | 83 / 3 / 32 | 121 | 23 | 87.57 | 16.54 |

## Work over ten towers

| Mode | Builds | Hits | Candidates | Scored | Tries | Moves | Compile s | Reflow s |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| D | 7864 | 1197 | 434103 | 374305 | 25249 | 1767 | 14.156 | 26.464 |
| Fixed D | 3553 | 418 | 201558 | 149789 | 25765 | 1991 | 6.634 | 26.647 |
| E | 0 | 786 | 31464 | 20459 | 1596 | 468 | 0.000 | 2.426 |

D counts include acquisition and reflow. Fixed D and E count the pass alone. For E, candidates are eligible primary anchors before the inexpensive screens. A production catalogue is never rebuilt for an ordinary E visit. D counts include compiled candidate totals.

## E time by stage

| Stage | Total ms | Per tower ms | Fraction of pass |
| --- | --- | --- | --- |
| Diagnosis | 236.6 | 23.7 | 9.8% |
| Ranking and neighbor pressure | 1242.3 | 124.2 | 51.2% |
| Legality | 347.5 | 34.8 | 14.3% |
| Assessment | 521.4 | 52.1 | 21.5% |
| Catalogue rebuild | 0.0 | 0.0 | 0.0% |

## E work by room status

| Status | Rooms | Pass µs | Checks | Moves |
| --- | --- | --- | --- | --- |
| empty | 724 | 7.04 / 15.33 / 56.16 | 0 | 0 |
| unflagged | 797 | 86.91 / 228.39 / 705.98 | 0 | 0 |
| flagged unchanged | 167 | 1734.45 / 6760.16 / 51241.56 | 716 | 0 |
| changed | 410 | 3546.04 / 11233.98 / 24961.18 | 880 | 468 |

## Controlled scaling

| Case | Mode | Area | Objects | Tiles | Median ms | Range ms |
| --- | --- | --- | --- | --- | --- | --- |
| 3×3 | A | 9 | 3 | 4 | 3.19 | 3.12–4.03 |
| 3×3 | D | 9 | 3 | 4 | 4.56 | 4.45–4.96 |
| 3×3 | E | 9 | 3 | 4 | 2.81 | 2.77–3.13 |
| 7×7 | A | 49 | 18 | 26 | 20.61 | 18.24–23.82 |
| 7×7 | D | 49 | 8 | 13 | 22.00 | 21.06–24.10 |
| 7×7 | E | 49 | 18 | 26 | 18.57 | 18.04–18.85 |
| 11×11 | A | 121 | 21 | 40 | 47.04 | 46.89–56.61 |
| 11×11 | D | 121 | 19 | 33 | 171.15 | 159.05–189.13 |
| 11×11 | E | 121 | 21 | 40 | 64.37 | 61.70–65.14 |
| 15×15 | A | 225 | 32 | 74 | 76.71 | 71.76–87.63 |
| 15×15 | D | 225 | 21 | 39 | 354.87 | 347.23–369.15 |
| 15×15 | E | 225 | 32 | 74 | 102.17 | 96.68–110.22 |
| 21×21 | A | 441 | 22 | 47 | 207.19 | 183.90–223.91 |
| 21×21 | D | 441 | 22 | 47 | 761.12 | 731.31–789.89 |
| 21×21 | E | 441 | 22 | 47 | 225.18 | 216.43–252.50 |
| sparse | A | 121 | 17 | 25 | 21.92 | 18.13–23.88 |
| sparse | D | 121 | 17 | 25 | 84.17 | 78.57–88.42 |
| sparse | E | 121 | 17 | 25 | 33.62 | 32.65–36.50 |
| dense | A | 121 | 15 | 26 | 28.00 | 27.59–50.07 |
| dense | D | 121 | 32 | 70 | 193.19 | 172.91–195.15 |
| dense | E | 121 | 15 | 26 | 37.53 | 33.96–41.20 |

## Allocation probes

| Case | Mode | Objects | Peak KiB | Retained KiB | Live blocks |
| --- | --- | --- | --- | --- | --- |
| 11×11 | A | 21 | 681.8 | 50.2 | 940 |
| 11×11 | D | 19 | 994.2 | 131.4 | 2104 |
| 11×11 | E | 21 | 831.8 | 102.0 | 1478 |
| dense | A | 15 | 521.1 | 44.6 | 831 |
| dense | D | 32 | 1804.5 | 142.4 | 2085 |
| dense | E | 15 | 619.2 | 80.6 | 1240 |

## Separate catalogue and call profile

| Case | Mode | Builds | Reuse | Extra reuse | Candidates | Inspect calls | Assessments | Pressure calls | Compile ms | Inspect ms | Assessment ms | Pressure ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 11×11 | A | 6 | 1 | 0 | 741 | 22 | 0 | 0 | 112.65 | 2.07 | 0.00 | 0.00 |
| 11×11 | D | 10 | 0 | 0 | 1838 | 138 | 7 | 1665 | 230.39 | 11.54 | 20.11 | 167.70 |
| 11×11 | E | 6 | 1 | 3 | 741 | 40 | 7 | 369 | 89.30 | 4.35 | 18.96 | 24.12 |
| dense | A | 5 | 0 | 0 | 539 | 20 | 0 | 0 | 65.82 | 1.69 | 0.00 | 0.00 |
| dense | D | 18 | 0 | 0 | 2309 | 79 | 3 | 1092 | 301.74 | 7.99 | 11.56 | 111.89 |
| dense | E | 5 | 0 | 1 | 539 | 22 | 2 | 44 | 68.56 | 1.94 | 3.57 | 4.94 |

These are separate traced calls with instrumentation overhead. Reuse counts ordinary calls to compile with a cached key. Extra reuse is direct retrieval of the existing acquisition partition during E. Inspect counts production RoomAccess calls, excluding E's own chair-prefix flood checks.

## Fresh towers

| Seed | Mode | Rooms | Coverage | Contacts | Unrelated | Edge | Lost | Cuts | Capacity | Seconds |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 314 | A | 223 | 13.8% | 6 | 47 | 81.46% | 2 | 281 | 622 | 1.848 |
| 918 | A | 220 | 12.7% | 7 | 40 | 83.24% | 8 | 265 | 545 | 1.675 |
| 1415 | A | 242 | 12.8% | 5 | 48 | 83.29% | 7 | 243 | 635 | 1.833 |
| 314 | D | 223 | 13.0% | 1 | 11 | 91.77% | 0 | 263 | 614 | 5.102 |
| 918 | D | 220 | 12.3% | 1 | 12 | 89.59% | 0 | 222 | 541 | 4.478 |
| 1415 | D | 242 | 13.0% | 0 | 17 | 93.47% | 1 | 253 | 655 | 5.299 |
| 314 | E | 223 | 13.8% | 1 | 20 | 89.29% | 2 | 266 | 627 | 2.180 |
| 918 | E | 220 | 12.7% | 2 | 20 | 87.86% | 7 | 247 | 548 | 1.860 |
| 1415 | E | 242 | 12.8% | 0 | 23 | 91.24% | 6 | 244 | 639 | 2.118 |

## Stress cases

| Case | Mode | Objects | Tiles | Capacity | Usable / edge | Lost seats | Contacts | Cuts | Moves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Limited choices | A | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Limited choices | D | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Limited choices | E | 3 | 4 | 1 | 0 / 0 | 0 | 0 | 3 | 0 |
| Narrow dining | A | 3 | 5 | 2 | 0 / 0 | 0 | 0 | 4 | 0 |
| Narrow dining | D | 8 | 10 | 4 | 0 / 0 | 0 | 0 | 7 | 0 |
| Narrow dining | E | 3 | 5 | 2 | 0 / 0 | 0 | 0 | 6 | 1 |
| Long gallery | A | 7 | 8 | 6 | 0 / 0 | 0 | 0 | 6 | 0 |
| Long gallery | D | 7 | 8 | 6 | 0 / 0 | 0 | 0 | 6 | 2 |
| Long gallery | E | 7 | 8 | 6 | 0 / 0 | 0 | 0 | 6 | 0 |
| Narrow bedroom | A | 6 | 13 | 7 | 0 / 0 | 0 | 0 | 6 | 0 |
| Narrow bedroom | D | 4 | 10 | 5 | 0 / 0 | 0 | 0 | 5 | 1 |
| Narrow bedroom | E | 6 | 13 | 7 | 0 / 0 | 0 | 0 | 6 | 2 |
| Compact dining | A | 4 | 11 | 3 | 10 / 12 | 0 | 0 | 0 | 0 |
| Compact dining | D | 4 | 11 | 3 | 12 / 12 | 0 | 0 | 0 | 2 |
| Compact dining | E | 4 | 11 | 3 | 12 / 12 | 0 | 0 | 0 | 1 |
| Narrow workroom | A | 14 | 25 | 12 | 15 / 16 | 0 | 0 | 7 | 0 |
| Narrow workroom | D | 18 | 34 | 22 | 16 / 16 | 0 | 0 | 13 | 2 |
| Narrow workroom | E | 14 | 25 | 12 | 16 / 16 | 0 | 0 | 4 | 1 |
| Great hall | A | 10 | 23 | 8 | 14 / 14 | 0 | 0 | 1 | 0 |
| Great hall | D | 10 | 23 | 8 | 14 / 14 | 0 | 0 | 0 | 4 |
| Great hall | E | 10 | 23 | 8 | 14 / 14 | 0 | 0 | 1 | 0 |
| L-shaped parlor | A | 20 | 41 | 19 | 18 / 22 | 0 | 0 | 18 | 0 |
| L-shaped parlor | D | 17 | 39 | 19 | 20 / 22 | 0 | 0 | 5 | 3 |
| L-shaped parlor | E | 20 | 41 | 19 | 18 / 22 | 0 | 0 | 17 | 1 |
| Recess | A | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 0 | 0 |
| Recess | D | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 0 | 3 |
| Recess | E | 5 | 7 | 3 | 0 / 0 | 0 | 0 | 0 | 1 |
| Pillar | A | 17 | 39 | 18 | 25 / 28 | 0 | 0 | 7 | 0 |
| Pillar | D | 18 | 40 | 18 | 26 / 28 | 0 | 0 | 0 | 2 |
| Pillar | E | 17 | 39 | 18 | 26 / 28 | 0 | 0 | 0 | 1 |
| Two bays | A | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 0 |
| Two bays | D | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 2 |
| Two bays | E | 5 | 5 | 3 | 0 / 0 | 0 | 0 | 0 | 0 |
| Six openings | A | 18 | 43 | 16 | 25 / 28 | 0 | 0 | 4 | 0 |
| Six openings | D | 19 | 44 | 21 | 24 / 24 | 0 | 0 | 1 | 4 |
| Six openings | E | 18 | 43 | 16 | 26 / 28 | 0 | 0 | 7 | 3 |
| Clustered doors | A | 19 | 40 | 19 | 26 / 26 | 0 | 0 | 11 | 0 |
| Clustered doors | D | 31 | 66 | 29 | 41 / 44 | 0 | 0 | 9 | 0 |
| Clustered doors | E | 19 | 40 | 21 | 26 / 26 | 0 | 0 | 1 | 2 |
| Banquet | A | 38 | 76 | 34 | 56 / 58 | 2 | 0 | 7 | 0 |
| Banquet | D | 34 | 70 | 36 | 58 / 58 | 0 | 0 | 11 | 1 |
| Banquet | E | 38 | 76 | 34 | 56 / 58 | 2 | 0 | 7 | 0 |
| Dormitory | A | 7 | 34 | 8 | 19 / 20 | 0 | 1 | 0 | 0 |
| Dormitory | D | 7 | 34 | 8 | 20 / 20 | 0 | 0 | 0 | 2 |
| Dormitory | E | 7 | 34 | 8 | 20 / 20 | 0 | 0 | 0 | 1 |
| Study and lounge | A | 12 | 34 | 16 | 23 / 24 | 0 | 0 | 6 | 0 |
| Study and lounge | D | 25 | 59 | 35 | 24 / 24 | 0 | 1 | 5 | 1 |
| Study and lounge | E | 12 | 34 | 16 | 23 / 24 | 0 | 0 | 6 | 0 |
| Library | A | 21 | 34 | 20 | 11 / 12 | 0 | 0 | 1 | 0 |
| Library | D | 21 | 37 | 22 | 12 / 12 | 0 | 0 | 1 | 3 |
| Library | E | 21 | 34 | 21 | 12 / 12 | 0 | 0 | 1 | 1 |
| Kitchen and dining | A | 20 | 52 | 15 | 44 / 46 | 1 | 0 | 6 | 0 |
| Kitchen and dining | D | 23 | 55 | 19 | 44 / 46 | 0 | 0 | 6 | 4 |
| Kitchen and dining | E | 20 | 52 | 15 | 44 / 46 | 1 | 0 | 6 | 0 |
| Room for two tables | A | 4 | 18 | 2 | 18 / 26 | 0 | 1 | 0 | 0 |
| Room for two tables | D | 4 | 18 | 2 | 26 / 26 | 0 | 0 | 0 | 2 |
| Room for two tables | E | 4 | 18 | 2 | 26 / 26 | 0 | 0 | 0 | 1 |
| Crowded end | A | 6 | 21 | 5 | 14 / 22 | 0 | 1 | 0 | 0 |
| Crowded end | D | 6 | 21 | 5 | 22 / 22 | 0 | 0 | 0 | 2 |
| Crowded end | E | 6 | 21 | 5 | 22 / 22 | 0 | 0 | 0 | 1 |
| Competing dining sets | A | 6 | 28 | 4 | 20 / 32 | 0 | 1 | 0 | 0 |
| Competing dining sets | D | 6 | 28 | 4 | 32 / 32 | 0 | 0 | 0 | 1 |
| Competing dining sets | E | 6 | 28 | 4 | 32 / 32 | 0 | 0 | 0 | 1 |
| Sleeping and writing | A | 16 | 32 | 14 | 8 / 8 | 0 | 0 | 0 | 0 |
| Sleeping and writing | D | 16 | 32 | 13 | 8 / 8 | 0 | 0 | 2 | 1 |
| Sleeping and writing | E | 16 | 32 | 14 | 8 / 8 | 0 | 0 | 0 | 0 |
| Sparse hall | A | 9 | 14 | 8 | 14 / 14 | 0 | 0 | 0 | 0 |
| Sparse hall | D | 9 | 14 | 8 | 14 / 14 | 0 | 0 | 0 | 0 |
| Sparse hall | E | 9 | 14 | 8 | 14 / 14 | 0 | 0 | 0 | 0 |

## Calibration, reflow only

| Policy | Rooms | Flagged | Visits | Checks | Moves | Contacts | Unrelated | Usable edge | Bed edge | Cuts | Capacity | ms |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A | 149 | — | — | 0 | 0 | 4 | 30 | 367/436 | 92/129 | 199 | 387 | 0.1 |
| fixed D | 149 | — | — | 1535 | 122 | 1 | 9 | 399/436 | 110/129 | 186 | 395 | 1530.5 |
| selective | 149 | 31 | 37 | 46 | 21 | 2 | 21 | 392/436 | 110/129 | 208 | 391 | 131.6 |
| broad | 149 | 39 | 46 | 66 | 25 | 2 | 21 | 395/436 | 112/129 | 203 | 391 | 113.7 |
| deeper | 149 | 39 | 49 | 85 | 29 | 1 | 19 | 396/436 | 111/129 | 186 | 391 | 120.7 |
