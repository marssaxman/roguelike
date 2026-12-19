# Fifth furnishing experiment — blind review

Open the following self-contained HTML contact sheets locally. Each file contains its map images and can be shared independently.

- [Ordinary circulation comparisons](furnishing-experiment-5-A-blind.html)
- [Circulation during use](furnishing-experiment-5-B-blind.html)
- [Architectural openness comparisons](furnishing-experiment-5-C-blind.html)

Each group shows matched geometry and offering inputs at a common display scale. The conditions are presented anonymously. The gallery includes selected comparison groups, historical counterexamples and informative failures; the broader cohort is preserved as separate evidence.

Consider how someone would actually cross the room, approach furniture or use it while others pass. Notice generous open floor, purposeful density, narrow but useful routes, places where people could maneuver around one another, and uncomfortable concentrations. The environment should still suit an eccentric castle.

## Investigate a blind case in Tower Lab

From the repository root on furnishing-lab:

```sh
venv/bin/python tower_lab.py --case E5-A051
venv/bin/python tower_lab.py --case E5-B003
```

Substitute any case code from the galleries. **Reveal** exposes generation controls and decision history whenever you are ready. Home returns to the start of the recorded generation, arrow keys step through the offerings, and End shows the completed arrangement. Earlier case codes still work.

## Run fresh comparisons

These commands specify conditions explicitly. Use them independently after the blind review.

```sh
# The same banquet hall with two ordinary circulation policies.
venv/bin/python tower_lab.py --scenario table-large --seed 6 --clearance --circulation --openness --ordinary-policy strict
venv/bin/python tower_lab.py --scenario table-large --seed 6 --clearance --circulation --openness --ordinary-policy adaptive

# Variable dimensions and adaptive circulation in the narrow room.
venv/bin/python tower_lab.py --scenario narrow --seed 6 --clearance --circulation --openness --size-policy geometry --ordinary-policy adaptive --use-conflicts

# The original B-19 prefix, restricted table decision and original quantiles.
venv/bin/python tower_lab.py --scenario B-19-room10 --clearance --circulation --openness --size-policy geometry --ordinary-policy adaptive --use-conflicts

# Concave room and the old lane reference ablation.
venv/bin/python tower_lab.py --scenario l-shaped --seed 6 --clearance --circulation --openness --alignment --ordinary-policy adaptive
venv/bin/python tower_lab.py --scenario l-shaped --seed 6 --clearance --circulation --openness --alignment --ordinary-policy adaptive --no-lane-reference

# Upper tower floor with geometry-sensitive dimensions and largest-first ordering.
venv/bin/python tower_lab.py --seed 42 --floor 9 --mode variable --density .20 --order largest --ordinary-policy adaptive --clearance --circulation --openness --alignment --size-policy geometry --use-conflicts
```

### Ordinary circulation controls and overlays

The **Route** menu selects Existing, Strict or Adaptive legality. **Lane reference** controls the original lane’s contribution to adaptive soft preferences. **Circulation** remains the experiment-four soft weighting switch, and **In-use** controls the additional single-user conflict factor separately. Change settings, then press Regenerate.

Use **Ordinary overlays** to toggle any combination of the following. These controls work with historical layouts as well.

- **Endpoints** outlines opening approaches and landings in gold, with a rose cross for an endpoint disconnected from its room's ordinary root.
- **Reachable** outlines the unoccupied component reachable from the room's root endpoint. This includes side branches.
- **Routes** marks one illustrative connecting network with teal blocks. The lane overlay shows the original route independently (gold under strict protection, muted under adaptive legality). The displayed network can change during playback.
- **Bottlenecks** outlines nonterminal positions whose temporary occupation would disconnect necessary endpoints.
- **Use conflicts** marks critical standing positions with rose diagonals. With Preview enabled, a candidate's possible ordinary interaction positions are outlined in teal when noncritical and rose when critical.

Hover or select a candidate to preview its footprint and the change in circulation. Under the route overlays, new network tiles are outlined in brighter green and vanished tiles in rose; disconnected endpoints are marked. The tile inspector reports endpoints, ordinary accessibility, actual rejection reasons, candidate interaction counts, and the 5B contribution (when enabled). It also reports changes in earlier objects' opportunities and conflict fractions. The **Interference during use** heatmap shows the actual optional weighting factor.

Size selection continues using the experiment-four mechanism. **Inspect size** reveals an alternate size's real conditional field with the corresponding legality checks. The supplementary intrinsic-floor sensitivity analysis recalculates probabilities from the evaluated size summaries; the lower floors are diagnostic only.

## Revealed evidence

After reviewing the arrangements, open [the separate quantitative report](furnishing-experiment-5-results.md). It contains ordinary furnishing usability, the zero-position and lost-opportunity diagnostics, size-selection floor sensitivity, runtime, omissions, original replay checks and links to the full numerical evidence. The completed joint review, [final local algorithm recommendation](furnishing-experiment-5-results.md#final-subjective-review-and-recommendation) and [verification contact sheet](furnishing-experiment-5-R-contact.html) are available separately.
