# Tower Lab

Tower Lab is a desktop debugger for the [local furnishing engine](local-furnishing.md).
It uses measured tower architecture and the same inventory, size, pose and
seating lotteries as the standalone Python package.

## Launch

From the repository root, use the development environment.

```sh
venv/bin/python tower_lab.py
venv/bin/python tower_lab.py --seed 42 --floor 9 --room 1 --activities 1 .8 0 0
venv/bin/python tower_lab.py --seed 42 --floor 8 --room 5 --planned
venv/bin/python tower_lab.py --scenario narrow --inventory-seed 29 --activities 0 1 0 0
venv/bin/python tower_lab.py --scenario l-shaped --inventory-seed 29 --activities 0 0 1 .8
```

The last two examples exercise narrow dining and irregular reading/writing scenarios. The eight activity intensities are cooking, eating, reading, writing, sleeping, bathing, lounging and storage, in that order. Four values are accepted as shorthand for zero trailing intensities. Each is independent and nonnegative. Spaciousness defaults to one. The `--planned` option or Planned demand control uses the production floor planner and the room-local production seed, with spaciousness one. Manual mode retains explicit inventory seed and demand controls.

The tower seed controls the architecture. Select a floor from 1 through
10, or choose a small room scenario. Each room has a measured room ID.
Enter a room ID or leave the entry blank to inspect the first room on
the floor. Inventory seed controls the room's furnishings. Each room
is generated independently, with the surrounding architecture visible.
The floor-wide view is useful for inspecting room relationships.

Select Regenerate or press R after editing settings. Enter in a numeric
entry also applies the changes. Random chooses a new tower seed and
regenerates. Cancel cooperatively stops generation and preserves the
published prefix. Generation runs in a worker while the window remains responsive.

## Inspect and replay

Use Space to play or pause, Left and Right to step, Home and End to jump
to the initial and final available states. The speed menu and timeline
are at the bottom. Clicking or dragging the timeline seeks to an
available step. Generation continues while playback is paused.

The highlighted frame describes the next acquisition before it commits.
A gold and white outline marks the chosen placement. Stepping forward
commits all physical members of a dining set, writing station or sleeping
group together. The STOP frame shows the acquired objects and the reason
acquisition ended. The final step shows the rearranged room.

The inventory lottery shows initial probabilities for each offering and STOP, together with any offerings whose attempted acquisitions failed. Scroll the inspector for demand contributions, repetition, actual acquired members and realized activities at the current playback position.

Use the mouse wheel to zoom around the pointer, right or middle drag to
pan, and F or Fit to focus the selected room. Fit whole floor resets the
view to all architecture. The window can be resized.

Hover over a tile for coordinates, room, occupancy, eligibility and
weight explanations. Click to pin the tile, and Escape or Unpin to
release it. Scroll the inspector independently. Rejected candidate
positions show the first applicable legality failure and, when available,
the position or furnishing involved.

### Spatial fields and overlays

Use the layer menu to inspect architectural, influence and combined weights, or geometric eligibility. Probe a physical kind and size using fresh catalogue candidates against the current replay prefix. The probe shows exact legal pose counts and the static and dynamic spatial weights. The tile inspector explains rejection reasons for the next selected primary pose. It is an on-demand explanation of the current arrangement. The historical monotonic rejection masks and retry draws are not retained. Playback shows the actual elected members through STOP. Step back from the finished room to compare it with the acquired layout.

Lane displays the original architectural route. The ordinary overlays show required endpoints, reachable chair-free bare floor, witness routes, critical bottlenecks and standing interaction positions. Committed layouts preserve access to every bare floor tile. Chairs can be used for seated activities without serving as ordinary movement cells.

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
- [tower_lab_worker.py](../src/tower_lab_worker.py) runs generation in a spawned process, publishing acquisitions incrementally through a pipe. The viewer computes on-demand catalogue probes against the displayed prefix.
- [tower_lab_scenarios.py](../src/tower_lab_scenarios.py) supplies
  regular, narrow, irregular, multi-door and spacious development
  geometries.

The engine's optional observers and cancellation checkpoint support the
lab. Observation snapshots exist in the viewer and are unnecessary for
standalone generation. The selected algorithm keeps actual acquisition events and evaluates fresh catalogue probes from the committed prefix.
Tests exercise replay, catalogue inspection, activity evaluation,
cancellation, viewport navigation, and SDL software rendering.

The experimental conditions, blind reviews and case-ID replay machinery
are retained at the local Git tag `local-furnishing-research`. Its
[archived Tower Lab guide](https://github.com/marssaxman/roguelike/blob/fe16e1ea5fe1793ee8b656e9836c46cdcfa5014b/docs/tower-lab.md)
documents the historical interface.
