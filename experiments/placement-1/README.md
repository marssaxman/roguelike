# Placement catalogue experiment

This experiment compares two room-local furnishing engines on identical
production architecture and intended activities. Both use the same physical
catalogue and independent evaluator. The review files are self-contained
HTML with procedural graphical furniture, diagnostic symbols, and no
external assets.

## Review order

The [graphical furniture reference](graphical-reference.html) is safe to
consult throughout the review. It covers all supported sizes and poses.

1. [Blind individual rooms](blind-rooms.html) — 24 matched pairs.
2. [Blind complete floors](blind-floors.html) — 8 matched pairs.
3. [Blind architectural stress cases](blind-stress.html) — 9 matched pairs.
4. [Optional independent furnishing replication](blind-replication.html) — 12 matched pairs.

Record preferences, ties, and independent impressions of plausibility,
character and gameplay interest by anonymous ID. Left/right order is
independently randomized for each pair. The stress cases are separate from
ordinary generated architecture.

Use the pair selector or previous/next buttons (also left/right keys),
the zoom slider, fit and reset, and scrolling or dragging to pan. Both
plans have the same scale. Diagnostic symbols and the optional tile grid
can be toggled. Single-view mode switches between the two realizations
while retaining the zoom and viewport position for detailed floor
comparison. Hovering over graphical furniture identifies its type and
dimensions.

**DO NOT OPEN UNTIL AFTER THE BLIND REVIEWS**

[Quantitative reveal and mappings](reveal/index.html) contains the
experimental settings, measurements, raw case records, comparative
interpretation and reproduction information.

## Technical verification

The [verification record](verification.md) is safe to read before the
review. The experiment is separate from the playable game.

To reproduce the experiment from the repository root with the existing
development environment, the following commands regenerate experimental
records under this directory. The reveal contains comparative findings.

    venv/bin/python tools/placement_experiment.py select
    venv/bin/python tools/placement_experiment.py calibrate
    venv/bin/python tools/placement_experiment.py primary
    venv/bin/python tools/placement_experiment.py synthetic
    venv/bin/python tools/placement_experiment.py diagnostic
    venv/bin/python tools/placement_diagnostics.py verify
    venv/bin/python tools/placement_diagnostics.py counts
    venv/bin/python tools/placement_diagnostics.py vocabulary
    PYTHONPATH=src venv/bin/python -m placement_lab.gallery
    venv/bin/python tools/placement_visual_verify.py
    venv/bin/python tools/placement_report.py

For memory probes, repeat the following with each method letter and
room name (rect-5x5, assembly, rect-21x21).

    venv/bin/python tools/placement_diagnostics.py memory A assembly
    venv/bin/python tools/placement_diagnostics.py sequential-memory A
    venv/bin/python tools/placement_diagnostics.py sequential-memory B

The primary runner alternates order and uses isolated worker processes
sequentially. It does not use simultaneous workers. The optional raster
audit requires the installed system librsvg and Cairo libraries; viewing
any gallery requires only a browser.

Historical control verification uses the read-only sibling reference:

    bash test.sh
    ./check.sh
    venv/bin/python -B tools/verify_furnishing.py --reference ../activity-lab-reference --output /tmp/placement-h2.json

The ordinary tests and paired galleries do not depend on the historical
reference. To regenerate one revealed floor from its master seed, furnishing
variant and method, use the single-case runner with a separate output path:

    venv/bin/python tools/placement_experiment.py single A 42 0 8 /tmp/placement-case.json.gz

The record contains the local room seed, intended vector and exact physical
placements for reproducing an individual room. Detailed profiles are
generated in /tmp by the diagnostic command; compact profile summaries
are retained in the reveal.
