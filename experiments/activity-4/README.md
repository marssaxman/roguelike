# Activity distribution experiment 4

Architectural exposure and sequential distance-weighted affinity, using the fixed expanded local furnishing engine. This directory contains the complete experiment and graphical review materials. The galleries are standalone HTML and run locally without a server or external assets.

## Review order

The [graphical reference sheet](graphical-reference.html) explains every furniture kind, including the minimum and maximum supported footprints and rotations. It is safe to consult throughout the blind review.

1. [Blind individual rooms](blind-rooms.html) — 32 cards. Record observations by anonymous ID.
2. [Blind complete floors](blind-floors.html) — 16 cards across four architectural groups. Record comparative impressions independently of the room review.
3. [Optional extended blind floor review](blind-extended.html) — 16 additional cards, selected by a predetermined second allocation seed.
4. **DO NOT OPEN UNTIL AFTER THE BLIND REVIEWS** — [Separate graphical reveal and quantitative analysis](reveal/index.html).

Each gallery starts in the graphical mode. The legend is available above the plan, and the diagnostic toggle switches to the previous letter-and-color map. Click a case ID in the sidebar or use the previous/next buttons or left/right keys. The zoom slider, fit/reset controls, scrolling and drag-to-pan permit detailed inspection. Within an architectural group, switching cases preserves the zoom and viewport. Grid lines can be enabled separately. Furniture tooltips give type and dimensions. Full-size floor plans can exceed the viewport at 100% zoom.

## Verification and reproduction

The [technical verification record](verification.md) is safe to read before the blind reviews. From the repository root with the standard development environment:

```sh
./check.sh
./test.sh
venv/bin/python activity_experiment4.py verify --cold sample
```

The cold sample covers all four conditions on all four primary architectures at the first allocation seed, plus every independent furnishing-seed replication. Use `--cold all` to replay the full record. To repeat one revealed case or anonymous identifier, use `venv/bin/python activity_experiment4.py reproduce CASE_ID`.

To rebuild experiment four (these commands overwrite experiment-four artifacts only):

```sh
venv/bin/python activity_experiment4.py calibration
venv/bin/python activity_experiment4.py generality
venv/bin/python activity_experiment4.py benchmark
venv/bin/python activity_experiment4.py generate --workers 6
venv/bin/python activity_experiment4.py analyze
venv/bin/python activity_experiment4.py galleries
```

The runner verifies the retained controls and exact cache keys before historical reuse. The fresh cold verifier avoids all prior cache reuse. The optional standalone raster audit uses the locally installed system librsvg and Cairo shared libraries:

```sh
PYTHONPATH=src venv/bin/python experiments/activity-4/reveal/verify_render.py
```

These libraries are used only for independent verification. SVG generation and local HTML review have no such dependency. The executable planner, local generation and evidence records remain separate from graphical rendering. The previous three experiment records and production game are preserved.
