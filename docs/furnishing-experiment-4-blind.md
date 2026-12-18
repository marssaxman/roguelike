# Fourth furnishing experiment — blind review

Open the contact sheets in a browser. Each is a self-contained local HTML file with the maps embedded, so it can also be sent to a collaborator as a single file.

- [Empty-space comparisons](furnishing-experiment-4-space-blind.html) — banquet seating, smaller tables, narrow and concave rooms, shelving, mixed environments, tower floors and offering-order comparisons.
- [Size-choice comparisons](furnishing-experiment-4-size-blind.html) — controlled room geometries, comparable occupied areas and representative tower rooms.

Within each group, the maps share a geometry and a display scale. Condition order is randomized. The case codes identify reproducible arrangements. The gallery includes every fixed-size comparison and the predeclared size-choice visual sample, together with matched groups containing unsuccessful offerings and extreme suitability measurements.

## Inspect a blind case in Tower Lab

From the repository root on furnishing-lab:

```sh
venv/bin/python tower_lab.py --case E4-S062
venv/bin/python tower_lab.py --case E4-D022
```

Substitute any code from the contact sheets. The completed floor appears automatically after generation. Use **Reveal** when you are ready to inspect the underlying conditions and decisions. Home returns to the beginning of the recorded generation; the arrow keys step through the offerings. The previous experiment's case codes, including C-11, A-18, A-27 and B-19, continue to work.

During the review, consider the convenience of sitting at a table and approaching the surrounding furnishings, the character of open floor, the independence of circulation and activities, and the comfort and scale of furnishings in narrow, spacious and concave rooms. The occasional eccentric arrangement is part of the environment's character.

## Run new experiments

These commands specify conditions explicitly; use them after forming your blind impressions.

```sh
# Large table with twelve chairs, clearance and circulation
venv/bin/python tower_lab.py --scenario table-large --seed 6 --clearance --circulation

# Concave and approximately equal-area rectangular fixtures
venv/bin/python tower_lab.py --scenario l-shaped --seed 6 --clearance --circulation --openness --alignment
venv/bin/python tower_lab.py --scenario equal-rectangle --seed 6 --clearance --circulation --openness --alignment

# Variable-size table in the narrow room, including the alternate route
venv/bin/python tower_lab.py --scenario narrow --seed 6 --clearance --circulation --openness --size-policy geometry
venv/bin/python tower_lab.py --scenario narrow-alternate --seed 6 --clearance --circulation --openness --size-policy geometry

# Reconstruct B-19's earlier placements, then offer its table in room 10
venv/bin/python tower_lab.py --scenario B-19-room10 --clearance --circulation --openness --size-policy geometry

# Equal-area narrow and broad table alternatives
venv/bin/python tower_lab.py --scenario narrow --seed 3 --clearance --circulation --openness --size-policy geometry --table-sizes 1x8,2x4

# Upper floor, prescribed occupancy budget and independently drawn dimensions
venv/bin/python tower_lab.py --seed 42 --floor 9 --mode variable --density .15 --clearance --circulation --openness --alignment --order largest
```

The size policy menu selects Original, Independent (extended catalog), Feasible or Geometry. The last two consider all allowed sizes; the fourth experiment uses the geometry-conditioned policy primarily within controlled rooms. Changing the seed, offering order or rule switches requires pressing Regenerate. The B-19 fixture deliberately fixes the original seed, floor, room and pre-placement state.

### Inspecting the new layers

- **Functional clearance**, **Circulation conflict**, **Openness factor** and **Combined empty space** show actual multiplicative contributions. A value of 1 is neutral. For factor fields with multiple orientations, select the orientation to examine its precise values.
- **Current clear patch value** shows the number of completely unoccupied 3×3 patches containing each tile. **Clear patches lost** shows the marginal loss for a candidate footprint. The current patch field can also be examined after all decisions have finished.
- **Clearance** in the overlay row marks existing available interaction clearance with small muted dots. Turn on **Preview** to see the proposed footprint; its clearance and route conflicts use brighter outlines. Gold indicates an interaction position competing with a route, teal indicates clear space, and rose indicates obstructed clearance. In the lost-patch layer, outlines identify the threatened clear patches.
- The tile inspector shows the architectural chair lane multiplier and additional circulation factor separately, as well as their product. Changed clearance and conflicts for earlier furnishings are recorded by identity.
- At a size-choice decision, **Inspect size** lets you examine another size's legal candidates and exact conditional probabilities without regenerating. The selected size and position from the original decision remain in the history. The alternative calculation runs in a separate worker; moving the timeline, choosing Actual size or pressing Cancel abandons that calculation.
- The inspector records each size's intrinsic prior, pose and anchor count, top-three suitability, maximum, conditional expected suitability, selection probability and the actual realized suitability. Conditional placement probabilities are shown alongside joint size-and-position probabilities.
- **Probe size** remains available for investigating the feasibility of a specified furnishing at an arbitrary point in playback.

See [the separate revealed numerical report](furnishing-experiment-4-results.md) after completing subjective review.
