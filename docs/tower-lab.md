# Tower Lab

Tower Lab is a desktop debugger for the [local furnishing engine](local-furnishing.md).
It uses measured tower architecture and the same inventory, size, pose and
seating lotteries as the standalone Python package.

## Launch

From the repository root, use the development environment.

```sh
venv/bin/python tower_lab.py
venv/bin/python tower_lab.py --seed 42 --floor 9 --room 1 --activities 1 .8 0 0
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
venv/bin/python tower_lab.py --scenario l-shaped --inventory-seed 29 --activities 0 0 1 .8
```

The last two examples reproduce the selected narrow dining set and
reference-table library. The four activity intensities are cooking,
eating, reading and writing, in that order. Each is independent and
nonnegative. Spaciousness defaults to one.

The tower seed controls the architecture. Select a floor from 1 through
9, or choose a small room scenario. Each room has a measured room ID.
Enter a room ID or leave the entry blank to inspect the first room on
the floor. Inventory seed controls the room's furnishings. Each room
is generated independently, with the surrounding architecture visible.
The floor-wide view is useful for inspecting room relationships.

Select Regenerate or press R after editing settings. Enter in a numeric
entry also applies the changes. Random chooses a new tower seed and
regenerates. Cancel cooperatively stops generation and preserves the
published prefix. Large rooms can take tens of seconds while the window
remains responsive.

## Inspect and replay

Use Space to play or pause, Left and Right to step, Home and End to jump
to the initial and final available states. The speed menu and timeline
are at the bottom. Clicking or dragging the timeline seeks to an
available acquisition. Generation continues while playback is paused.

The highlighted frame describes the next acquisition before it commits.
A gold and white outline marks the chosen placement. Stepping forward
commits all physical members of a coordinated dining set or writing
station together. The terminal frame shows the acquired objects and the
reason generation stopped.

The inventory lottery shows probabilities and exclusions for each
offering and STOP. Scroll the inspector for activity contributions,
induced demand, satisfaction, acquisition counts, repetition, selection
quantiles, seating capacity and the realized activity measurement at the
current playback position.

Use the mouse wheel to zoom around the pointer, right or middle drag to
pan, and F or Fit to focus the selected room. Fit whole floor resets the
view to all architecture. The window can be resized.

Hover over a tile for coordinates, room, occupancy, eligibility and
weight explanations. Click to pin the tile, and Escape or Unpin to
release it. Scroll the inspector independently. Rejected candidate
positions show the first applicable legality failure and, when available,
the position or furnishing involved.

### Spatial fields and overlays

Use the layer menu to select architectural suitability, neighborhood
affinity, spatial affinity, combined weight, selection probability,
geometric eligibility, functional clearance, circulation conflict or
combined space factors. The map layer displays the ordinary floor plan.

- Architectural, affinity and space factor layers describe
  multiplicative preferences. Their symmetric logarithmic color scales
  center on a neutral factor of one.
- Combined weight and probability use a relative blue-to-orange scale.
  The inspector gives the exact numeric values for an eligible pose.
- Dark grey indicates rejected positions. Purple indicates zero weight.
  The eligibility layer shows legal sites in green.
- The pose menu selects one orientation or aggregates the probability
  over all poses at an anchor. The probability is conditional on the
  selected size. The inspector also shows joint size and pose probability.
- The Inspect size menu can load a different legal or infeasible size at
  the same pre-acquisition state. The worker reconstructs its field using
  the existing scorer. Replay always commits the original selection.
- Probe legal poses checks a chosen physical kind and size against the
  current room, independent of its inventory demand.

Lane displays the original architectural route and opening approaches.
Faces, IDs, Legal, Selected, Preview, Seats and Clearance show working
faces, object identities, eligible sites, the selected candidate,
provisional geometry and interaction/withdrawal geometry.

The Ordinary overlays menu shows architectural endpoints, the chair-free
reachable component, a witness route connecting the endpoints, critical
bottlenecks, and standing interaction positions where a single occupant
could cut circulation. These measured conflicts are available for
inspection. The selected placement weighting uses clearance and the
soft original-lane preference.

### Reproduce a screenshot

```sh
venv/bin/python tower_lab.py --scenario narrow --activities 0 1 0 0 \
    --inventory-seed 29 --decision 1 --screenshot /tmp/narrow.png
```

The indicated one-based acquisition is displayed once generation
finishes. A decision beyond the last acquisition shows the terminal layout.

## Organization

- [tower_lab.py](../tower_lab.py) handles controls, playback interaction
  and the inspector.
- [tower_lab_model.py](../src/tower_lab_model.py) prepares architectural
  scenarios, records compact numerical snapshots, reconstructs committed
  state and evaluates inspected poses.
- [tower_lab_view.py](../src/tower_lab_view.py) draws the map and fields
  using SDL through tcod and Pillow for text.
- [tower_lab_worker.py](../src/tower_lab_worker.py) runs generation and
  alternative-size queries in spawned processes. Workers publish
  acquisitions and snapshots incrementally through a pipe.
- [tower_lab_scenarios.py](../src/tower_lab_scenarios.py) supplies
  regular, narrow, irregular, multi-door and spacious development
  geometries.

The engine's optional observers and cancellation checkpoint support the
lab. Observation snapshots exist in the viewer and are unnecessary for
standalone generation. The selected algorithm keeps a physical decision
record and re-evaluates detailed explanations from the committed prefix.
Tests exercise replay, alternative-size inspection, activity evaluation,
cancellation, viewport navigation, and SDL software rendering.

The experimental conditions, blind reviews and case-ID replay machinery
are retained at the local Git tag `local-furnishing-research`. Its
[archived Tower Lab guide](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/tower-lab.md)
documents the historical interface.

## Floor activity experiments

The [activity distribution experiment](../experiments/activity-1/README.md)
has a dedicated self-contained HTML floor inspector. The
`activity_experiment.py preview` command accepts the tower seed, ordinary
floor, allocation condition and allocation seed. It displays intended
activity fields and each room's vector. With `--furnish`, the same
inspector generates the local furnishings once and exposes realized
activity layers. Switching layers uses the saved results.

The experiment's separate reveal provides exact room IDs, activity
vectors and local seeds for replaying individual acquisitions in Tower
Lab. Open that material after completing the two blind reviews.
