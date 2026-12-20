# Experiment four — technical verification

This report is safe to read before the blind reviews. Comparative measurements and interpretation are kept in the separate reveal.

## Execution and provenance

All 80 primary furnished cases and all 16 independent furnishing-seed replications completed. The separate calibration and generality cohorts completed, as did repeated independent planning/graph/kernel benchmarks. The records contain the exact concentration sequences and assignments, candidate-wise affinity diagnostics, intended and realized room data, source and engine/evaluator fingerprints, environment, seed provenance, timing and cache identities. Historical controls were compared against their saved case inputs and complete physical evidence, and all current floors were independently audited.

## Checks

| Check | Result |
| --- | --- |
| Standard unit test suite | 127 passed |
| Static typing | 126 source files checked successfully |
| Existing H, H2 and J controls | 72 historical cases exact, including replications |
| Deterministic planner and matched local seeds | All 96 cases verified |
| Independent physical evaluation, exact footprints and demand conservation | All 96 passed |
| Ordinary circulation and complete mechanical room/floor connectivity | All 96 passed |
| Cold replay | 32 floors, 427 distinct local inputs regenerated without historical reuse; exact physical and planning evidence excluding elapsed timings |
| SVG catalog and orientation | All 13 kinds, supported sizes and rotations checked |
| Complete raster footprint check | All 96 floors, 87,000 walkable interior tiles outside landings, rasterized with system librsvg/Cairo and checked against the actual occupied-tile set |
| Blind artifact verification | All 64 cards and independent identifiers verified, exact regenerated gallery HTML, no experimental case metadata in blind markup |
| Actual graphical inspection | Furniture reference sheet, individual-room drawing and representative primary and extended full-floor SVGs rendered by librsvg/Cairo and visually inspected |
| Gallery controls | Embedded JavaScript syntax checked; navigation, fit/reset, diagnostic visibility, grid and matched pan preservation exercised with simulated DOM controls |

The cold sample comprises every first-allocation-seed primary case and every independent furnishing-seed replica. The independent raster audit checks the center pixel of each interior tile outside landings against actual occupied versus free space. This catches incorrect translations, transformed footprints, overlaps into vacant tiles and missed furnishings. The full SVG generation test also compares counts and exact placement extents for each supported orientation. The ImageMagick internal SVG renderer was unsuitable for the nested transforms, so actual visual verification and the full raster audit use the standards-compliant system librsvg renderer instead.

## Renderer conventions and limitations

Each furniture drawing covers its entire occupied rectangle with a contrasting continuous footprint base, with inset silhouettes and details. Door jambs and centered leaves distinguish doors from open passages, without implying a hinge or swing side. Ordinary chairs have no recorded orientation; their illustrative backs use a fixed north-facing convention. Flexible tables, tubs and chests keep the recorded footprint and use a consistent drawing convention rather than attributing an unrecorded working face. Bed heads, shelving/settee backs and fixed working faces follow actual orientation. Arrival and stairs use conventional directional glyphs and labels, independent of generated furnishings. Colors are uniform material cues, independent of activity, exposure, identity and social importance.

The blind files embed SVG and the previous PNG diagnostic map with independent opaque IDs, so they work offline. The separate interactive reveal embeds all physical plans and links to compressed records. A live browser interaction test was not performed; the standards-compliant rendered SVGs were inspected, and isolated gallery-control behavior was checked using a simulated DOM. The reveal overlay scripts were syntax-checked. Human interpretation and comparative preferences remain pending.

No production generator, local furnishing behavior, vocabulary or movement rules changed. The sole modification to the shared prior-experiment code is an optional verified-allocation input to its independent observer, preserving the default experiment-three behavior. All original experiment artifacts are retained. No Git operations were performed.
