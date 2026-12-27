# Placement catalogue consolidation verification

This report records the catalogue extraction before gameplay integration. The [furnished game report](furnished-game.md) covers subsequent end-to-end generation and verification.

The behavioral reference is the corrected method B in the read-only sibling placement-lab checkout. The accessibility correction was already present there. No patch was applied to the archive. The previous furnished-tower source was independently preserved in a temporary directory before extraction, for performance and input-stream comparisons.

## Reference and results

Before replacing the old engine, the migration adapter ran the corrected reference from explicit source paths in isolated Python processes. The reference never imported the production implementation. The ten ordinary production tower seeds were 6, 42, 109, 17, 53, 83, 131, 257, 701 and 20261220. Each uses default H2 intentions, normal room seed derivation, ten stories and spaciousness one.

| Evidence | Result |
| --- | --- |
| Complete architecture, room identities/membership, graph and exposure | Exact on all 100 floors, including entrance and summit |
| H2 concentration sequence, draw order, destinations and final vectors | Exact, including comparison with the old engine |
| Local seed, ordered physical placements, IDs, types, dimensions, orientation, origin and working face | Exact on all 2,115 rooms |
| Ordered assembly membership and terminal reason | Exact on all rooms |
| Independent realized scores, capacities, physical opportunities and associations | Exact on all rooms |
| Independent coordinate-based physical and connectivity audits | Passed on all 100 floors |
| Fresh process replay | Four complete production cohort executions matched the original reference fingerprints |
| Final maintained verification, same-process and reversed floor/room order | Three complete final-representation repetitions (6,345 rooms), plus reversed complete cohort |

The comparison serializes ordered physical room records and independent realized activity records using canonical JSON (sorted mapping keys and sets, ordered lists preserved). SHA-256 room fingerprints include the actual semantic outputs and use the original exact floating-point values. Floor fingerprints separately cover prepared architecture, graph analysis and H2 draws with intentions. There is no numerical tolerance. Timing, incidental implementation representations and diagnostic histories of rejected candidates are excluded. The archived null size-quantile and empty candidate-availability fields were removed from the physical types, so the manifest normalizes those two fields away using the original captured reference records. The complete raw records were captured outside the repository. The original manifest from the corrected reference is in commit `aea769f`.

The catalogue and production runs independently matched these totals.

| Measure | Corrected reference and production |
| --- | ---: |
| Rooms | 2,115 |
| Physical objects | 6,733 |
| Occupied room tiles | 13,783 |
| Unoccupied interior floor tiles | 86,698 |
| Ordinarily reachable interior floor tiles | 86,698 |
| Inaccessible unoccupied tiles | 0 |
| Aggregate realized capacity, all eight activities | 5,945 |

All preliminary cross-checks match. Exact layout equivalence with the older exhaustive scorer is intentionally superseded. Its H2 planning and seed infrastructure remain identical. Earlier local and activity-lab equivalence reports remain historical research records.

## Accessibility regressions

The stronger rule requires every bare interior tile to belong to one ordinary cardinal component containing all required architectural endpoints. Chairs count as ordinary obstacles but remain mechanically available for seated interactions. RoomAccess enforces the stronger rule for solid furniture and every provisional chair. Coordinate-based verification independently reconstructs both clear sets and floods from the architectural endpoints. Full-floor connectivity is checked through actual openings and the arrival tile. The audit also checks footprint dimensions, non-overlap, working faces, wall support and assembly identities.

The four historical malformed arrangements are retained as a small geometry/placement fixture independent of the experimental archive. The corrected legality check rejects the earliest placement that isolates otherwise-walkable bare floor in every case.

| Case | Previously isolated bare tiles | First rejected placement (zero-based) |
| --- | ---: | ---: |
| R-5B79AB | 23 | 5 |
| R-494570 | 47 | 9 |
| R-5EB47A | 7 | 2 |
| R-C028B1 | 5 | 5 |

Targeted tests also exercise a single-entry room, chair/solid barricades in either order, a provisional assembly that would isolate a corner, a narrow neck, legal rerouting, empty geometry, and seated interaction distinctions. Existing tests cover supported sizes and orientations, realization, stable seeds and room-order independence. Catalogue tests compare bitboard erosion with coordinate enumeration over all small masks, check reverse indices and late compilation, and exercise monotonic exact rejection. Tower Lab tests cover actual acquisition replay, fresh catalogue probes, cancellation, navigation and SDL software rendering.

## Repeat the checks

The current `tests/fixtures/furnishing-reference.json` records the ten seeds
under generator revision 12 and furnishing revision 5. The 49×49 towers contain 2,098 rooms across 100
floors. The verifier checks these fingerprints in either generation order. The production reflow pass matched the selected composition reference on the ten towers and three additional seeds before the cabinet change. Revision 5 exempts members of the same group from external contact penalties. The refactor preserved every room in revision 4. The correction changed 20 room fingerprints and three floor capacity vectors. The separate cabinet-face protection changed no measured layout.

From the repository root with the development environment installed.

```sh
bash test.sh
./check.sh
./check.sh tools/benchmark_furnishing.py tools/verify_furnishing.py tools/furnishing_checks.py
venv/bin/python -B tools/verify_furnishing.py
venv/bin/python -B tools/verify_furnishing.py --reverse-order
venv/bin/python -B tools/benchmark_furnishing.py --output /tmp/furnishing.json
venv/bin/python -B tools/verify_furnishing.py --benchmark /tmp/furnishing.json
```

The maintained verifier reports mismatched seed, floor, field or room identity. It needs no reference checkout, experimental records or graphical dependencies. For a smaller run supply --seeds 42; --full-records on the benchmark includes canonical physical and realized records to diagnose a mismatched fingerprint. The reference adapter is migration infrastructure and is not required by production.

The earlier catalogue comparison used furnishing revision 2. The current game includes bounded rearrangement and optional sleeping-group cabinets. Run the game audit to check furniture indexing, population, movement masks and artwork against the current records.

The earlier catalogue performance baseline is in [furnishing-performance.md](furnishing-performance.md).
