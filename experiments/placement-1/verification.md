# Placement catalogue experiment — review-safe verification

This record contains technical verification only. Comparative measurements
and identities are kept in the separate reveal.

- Primary cohort completed all ten matched ten-story towers, for 100
  architecture floors and 2,115 rooms per implementation.
- The four independently seeded matched floor replications completed
  with 88 rooms per implementation. Geometry and all intended activity
  quantities were fixed, while the room furnishing variant changed.
- The separate controlled suite completed all 21 matched geometry/demand
  cases, including regular rectangles, narrow and irregular rooms,
  internal pillars, narrow necks and a multi-opening junction.
- All completed layouts passed independent coordinate-based footprint,
  mechanical and ordinary circulation audits. The serialized primary
  and replication records were reconstructed independently, rechecked for
  catalogue dimensions, orientations, wall support, working faces,
  connectivity and exact realized-affordance fingerprints. This covered
  4,406 rooms. Assembly membership and seat relationships were checked.
  Final seat approaches are independently assessed, since subsequent
  acquisitions can modify accessibility.
- The incumbent exactly reproduced all 100 previous production
  architecture and physical/affordance fingerprints, including the
  original furnishing seeds and assembly provenance. All 24 historical
  H2 cases (425 rooms) matched with maximum exposure error zero.
- Matched architecture, room identities, areas, intended vectors and
  room-local master seeds were identical across both engines.
- The entire alternative primary sample was cold-replayed with reversed
  floor and room order. All 2,115 room fingerprints matched. The
  incumbent was also independently replayed in reverse room order on
  one floor and compared to its fingerprint.
- Focused unit tests exercise exhaustive small-mask erosion, directional
  support, reverse indices, eager/lazy catalogue state and influence
  equality, deferred weights and conditioned retries, assembly rollback,
  monotonic exact rejection, zero-demand STOP, deterministic physical
  replay and anonymous paired presentation.
- All 106 anonymous review cards were independently checked against
  their reveal entries and renderer output. The graphical SVGs were
  rasterized with system librsvg/Cairo and checked at each interior tile
  center for exact correspondence to the physical footprint. The complete
  reference sheet was also rasterized. Representative paired room, floor,
  stress and replication images were visually inspected. The galleries
  use only local embedded assets and independent anonymous identifiers.
- A headless Firefox screenshot attempt terminated before rendering.
  Raster verification therefore covered map graphics and footprints;
  interactive browser controls were not exercised in a live browser
  in this environment.

The synthetic junction initially attempted several doorways on the same
Builder wall, which permits one doorway per wall. The fixture was corrected
to twelve distinct neighbors and the affected diagnostic pair was generated
from scratch. This did not change the frozen furnishing implementation
or the primary cohort.

The existing production engine remains the gameplay-independent control.
All experimental source, records, verification tools and galleries reside
in the local working tree.

The final standard suite passed **116 tests**. Mypy passed the standard
101 source files and the four explicit experiment tools. All 108
reference-sheet SVGs and 23,304 interior tile centers in review cards
passed raster verification. The preserved incumbent fingerprint file was
derived from the prior optimization's complete-tower records, independently
of the new experiment.

The shared gallery-navigation JavaScript also passed a syntax parse in
the available JavaScript runtime. Browser-specific interaction remains
the limitation noted above.
