# Tower Lab

Tower Lab is a desktop debugger for the two furnishing experiments
([rog-zz0g](../.tickets/rog-zz0g.md), [rog-92t1](../.tickets/rog-92t1.md)).
It uses the same measured tower floors, offered inventories, quantiles,
legality checks and weighting functions as the terminal experiments.

## Launch

From the repository root, use the development environment.

```sh
venv/bin/python tower_lab.py
venv/bin/python tower_lab.py --seed 6 --floor 9 --condition spatial
venv/bin/python tower_lab.py --seed 42 --floor 1 --density 0.10 --condition spatial
```

The third example offers 175 objects and can take tens of seconds. The
window opens immediately and publishes decisions as they become available.

![Seed 6, floor nine, chair decision](tower-lab-screenshot.png)

### Choose an experiment

Edit the seed, or use the random seed button. Select a non-summit floor
and a condition. Architecture uses architectural preferences alone,
coarse affinity also uses the first experiment's directed relationships,
and spatial affinity adds the second experiment's tile-scale preferences.
Choose either the original eleven objects or a density inventory. The
density field in the interface is a percentage. The command-line density
argument uses a fraction. Standard and reverse order work with either
inventory. Fully shuffled order is available for density inventories.

Select **Regenerate** or press R to apply the settings. Entering a seed or
density and pressing Enter also applies the settings. The controls retain
all other settings. **Cancel** stops generation at a draw boundary and
keeps the available history. Regenerating starts a fresh history.

### Watch and inspect a decision

Use Space to play or pause, Left and Right to step, Home and End to jump
to the beginning or the end of the available history. The speed menu and
timeline are at the bottom. Clicking or dragging the timeline seeks to an
available decision. The bright segment shows committed decisions. The
muted segment shows the generated prefix. Generation continues while
playback is paused. The upper-right status reports generation progress.

The highlighted decision is the next offering. Its field shows the
state before the furnishing is committed. A gold and white outline marks
the chosen candidate. Step forward to commit it and reveal the next
field. Skips advance the timeline without adding furniture. At the end,
the map shows the complete available layout.

The decision log scrolls with the mouse wheel. Select any entry to see
its pre-placement state. The Follow button returns the log to automatic
tracking. Inspect the map with the mouse wheel to zoom around the
pointer, right or middle drag to pan, and F or Fit to reset the viewport.
The window can be resized.

Hover over a tile for coordinates, room, occupancy, eligibility and
weight explanations. Click to pin the tile, and Escape or Unpin to
release it. Scroll the inspector independently for the full list of
factors and spatial opportunities. Rejected positions show the first
applicable rejection from the existing legality checks.

Toggle Lane to see reserved circulation and opening approaches, Faces
to see interaction positions, IDs to label furnishings, Legal to mark
eligible and rejected sites, and Selected to turn the chosen-candidate
marker on or off.

### Read the fields

Use the layer menu above the map to switch between the ordinary plan,
architectural suitability, neighborhood affinity, spatial affinity,
combined weight, selection probability and geometric eligibility. Layer
changes use the recorded decision without running generation again.

- Architecture is the product of the named architectural factors.
- Neighborhood and spatial affinity display the actual multiplicative
  contributions. Cyan/green indicates attraction, rose indicates
  repulsion, and the neutral slate color represents a factor of 1. A
  logarithmic, symmetric scale keeps the neutral value fixed. The legend
  gives the decision-specific scale limits. A disabled affinity layer
  has a neutral value throughout its legal sites.
- Combined weight and normalized probability use a blue-to-orange
  relative scale. The upper legend value is the maximum for the current
  draw. The inspector gives exact numeric values for the inspected site.
- Dark grey means rejected and purple means zero weight. The existing
  positive weighting rules ordinarily give every legal site nonzero
  weight. The eligibility layer shows the legal sites in green.

The inspector also displays the combined preferred-site probability
mass and each directed spatial opportunity before and after applying
spatial weights. For architecture and coarse-affinity conditions the
after mass is hypothetical, on the actual legal sites for that draw.
Scroll to see each contributing furnishing's identity and factors.

![Seed 42, ground floor, density inventory](tower-lab-ground-floor.png)

### Reproduce a screenshot

```sh
venv/bin/python tower_lab.py --seed 6 --floor 9 --condition spatial --decision 4 --screenshot /tmp/chair-decision.png
```

This captures the indicated one-based decision after generation finishes
and exits. The saved review images use the Lane and Faces overlays.

## Implementation and validation

The tool uses SDL via tcod for windows, events and rendering, Pillow for
text textures, and NumPy for the recorded numerical fields. These are
existing project dependencies. Tk is unavailable in the development
environment. The custom controls are a small set of buttons, numeric
entries, menus and scrolling panels.

`generate_layout` accepts an optional observation callback. It receives
the same candidates and decision used by the sampler and first rejection
reasons collected inside the legal-site enumeration. The observer copies
five float64 values per candidate (architectural weight, coarse factor,
spatial factor, combined weight, probability), five int16 location
components, and a uint8 rejection code per map tile. The ordinary
generator does not allocate these snapshots. The existing decision
record retains the selected and alternative sites, skip information and
spatial opportunity masses.

Detailed explanations are evaluated lazily for the inspected legal site
using the same scoring functions and the exact preceding placements.
Playback rebuilds the committed prefix from recorded decisions. The
viewer presents each object as an identity, anchor, occupied tiles and
interaction positions. The candidate record currently captures the
single canonical pose supplied by the existing generator. Supporting
future rectangular candidates with alternative orientations and faces
will require extending the candidate record to carry that information.

Generation runs in a spawned process with an incremental pipe to the
window. This keeps CPU-bound generation separate from SDL event handling.
The pipe provides natural backpressure. The viewer retains available
decisions while playback moves independently. Cancellation is cooperative
at draw boundaries. Restarting discards the previous generation and
releases its worker. A separate process has interpreter overhead but avoids
competition for Python execution time between rendering and generation.

### Measured observation cost

Measurements use the spatial condition in standard order, including
geometry generation and spatial diagnostics. The plain and observed
runs were measured independently in the headless generator. Peak RSS is
process maximum resident memory. Numeric storage is the sum of the
snapshot array sizes, excluding Python records and the viewer's own
rendering resources.

| Seed/floor | Density | Offerings | Plain time | Observed time | Plain peak RSS | Observed peak RSS | Numeric fields |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 6/9 | 20% | 35 | 0.680 s | 0.665 s | 34.71 MiB | 35.15 MiB | 0.247 MiB |
| 42/1 | 10% | 175 | 30.368 s | 31.892 s | 38.72 MiB | 48.22 MiB | 9.496 MiB |

The upper-floor runtime variation is within measurement noise. The larger
run spent approximately 5% more time observing, and used about 9.5 MiB
more peak memory. The plain and observed layouts had identical hashes
of their full decision and placement records for both cases.

In two full graphical ground-floor trials, the spawned worker published
its first decision after 0.88–0.93 seconds and completed the 175 decisions
in 37.5–39.3 seconds including pipe publication. The software renderer
took a median of 42–43 ms per draw while generation was running and 54–59 ms
per rendered playback step after completion. An earlier version using
a generation thread had a median draw time above one second during the
same ground-floor trial. The process boundary resolved that rendering
contention. The window's normal event loop redraws when state changes.

Tests cover the original fixed-inventory fingerprints and matched
conditions, exact recorded candidate counts and weights, probability
normalization, skip and rejection recording, restoration of previous
placement states, viewport picking after zoom/pan/resize, layer selection,
log and timeline navigation, and background cancellation and restart.
Graphical exercise uses SDL's software renderer with headless and
offscreen windows. See the review screenshots above.

## Experiment six — activity inventory

Choose **Inventory** from the layout mode menu, or launch with:

```sh
venv/bin/python tower_lab.py --mode inventory --seed 42 --floor 9 --room 1 --inventory-seed 11 --inventory-condition 6C --activities 0 0 0 1
venv/bin/python tower_lab.py --mode inventory --scenario l-shaped --inventory-condition 6B --density .15 --activities 0 0 1 .8
venv/bin/python tower_lab.py --case E6-021
```

Select the tower floor and type its room ID, or choose a controlled empty
fixture. The available room IDs appear below the controls after preparing
geometry. Enter independent cooking, eating, reading and writing intensities,
and an inventory seed for reproducible variation. Specify 6A (activity
demand), 6B (activity plus local furnishing-induced demand) or 6C (the same
demand with a probabilistic STOP). Budget is a percentage for 6A/6B.
Spaciousness controls the STOP weight in 6C. Each regeneration uses the
reviewed experiment-five placement configuration throughout.

Playback shows the pre-placement lottery in the ranked bars on the right.
The selected kind's size and position appear below the bars. The map's
heatmap is conditional on the selected offering and its dimensions.
Scroll the demand and tile inspector to see the initial activity
contributions (cooking/eating/reading/writing), induced demand and
satisfaction, repetition divisor, feasibility status and effective
weight. Intended intensities and independently realized scores are
displayed together with distinct seating and preparation capacities.
Arrow keys and timeline commit one placement at a time. At End, the
terminal trace reports the occupied area, remaining demand and reason
for stopping.

The existing orientation fields, alternative-size inspection, tile
explanations, overlays and circulation diagnostics are available. The
inventory lottery uses short-circuit legality probes, and only the chosen
kind undergoes the complete geometry-sensitive size and pose evaluation.
Blind case replay conceals intentions until Reveal.

See the [first blind review](furnishing-experiment-6-blind.md) and
[experiment-six design](furnishing-experiment-6-design.md).

## Experiment seven — functional assemblies

Inventory mode adds **7A · assemblies**, **7B · repetition** and
**7AB · combined** alongside the existing **6C · STOP** control. Try:

```sh
venv/bin/python tower_lab.py --mode inventory --scenario narrow --inventory-seed 11 --inventory-condition 7AB --activities 0 1 0 0
venv/bin/python tower_lab.py --case E7-040
```

The probability panel ranks inventory offerings, so a dining set or writing
station can appear as one alternative. Physical member symbols remain
ordinary tables, desks and chairs. On an assembly draw the primary pose
heatmap and size alternatives are conditioned on potential seating.
The Selected overlay marks the actual primary and chair member footprints.
Scroll the inspector for requested, individually feasible and achieved
seating, construction effort and member identities. The repetition divisor
uses the acquired offering count and its coefficient. Left/Right and the
timeline commit or remove the whole group together, and the separate
realized activities update with the committed physical arrangement.
Select End to inspect final access and STOP. The four review galleries
and replay aliases are linked from the [experiment-seven blind guide](furnishing-experiment-7-blind.md).

### Final working configuration

Use **7AB-E0** in inventory mode for the selected local furnishing
mechanism. It retains writing's independent worktable contribution and
removes the direct eating contribution. The final matrix sensitivity
variants **7AB-W0** and **7AB-EW0** are selectable in the same condition
menu, alongside historical 7AB. See [the working design](local-furnishing.md)
and [the final side-by-side matrix comparison](furnishing-experiment-7-matrix-contact.html).

```sh
venv/bin/python tower_lab.py --mode inventory --scenario narrow --inventory-condition 7AB-E0 --inventory-seed 29 --activities 0 1 0 0
venv/bin/python tower_lab.py --case E7-M059-E0
```
