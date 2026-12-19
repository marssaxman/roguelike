# Experiment five — why large tables favor a one-tile wall gap

This is a diagnostic review of the existing algorithm. No coefficients, scoring functions, candidate rules, fixture source code, or recorded layouts changed. The final configuration recommendation remains open.

## Method and geometry

The primary condition reproduces the 5B and 5C banquet hall with spatial affinities, architectural weighting, adaptive chair-free connectivity, original lane reference, functional clearance, soft circulation, openness, and interference during use enabled. The 2×8 table is the first prescribed offering in seed 6, floor 9; the room is empty, before any chairs are offered. I evaluated the exact candidate set using `evaluate_poses`, and checked `ObservedDecision.record_rectangular` and `Playback.explain` against the candidate values. The total weight 41.149921907023575 and actual selected anchor (2,2), orientation 2×8, exactly match E5-B007 and E5-C007. Disabling only openness reproduces E5-C009. Turning off in-use weighting reproduces the 5A adaptive first draw E5-A022.

There are two equally important definitions of clearance from a wall:

- **Minimum wall gap** is the least number of empty interior tiles between any footprint edge and its facing room wall. A table touching any wall has gap zero.
- **Long-side gap** is the least number of empty tiles perpendicular to either long side. For a 2×8 vertical table this is the lesser of the left and right gaps; for an 8×2 horizontal table it is the lesser of the top and bottom gaps.

The prescribed hall has 11×11 interior tiles. An eight-tile table length leaves only three tiles to divide between the end walls, so every possible pose has a minimum gap of zero or one. To compare long sides in this room, hold the vertical orientation and anchor y=3 constant. The end gaps are then two and one tiles. Changing x from 1 to 2 to 3 to 5 compares a wall, one-tile gap, two-tile gap and approximately centered cross-section. All four poses are legal.

The larger comparison constructs a temporary 17×17 rectangular hall in memory using the same wall and corner-landing layout. The original lane runs along the first row in both. Use the identical offering and settings. Hold y=6 for the vertical 2×8 table, leaving five and four tiles at its ends. Anchors x=1,2,3,8 give a long-side wall, one-tile gap, two-tile gap and approximately centered layout with minimum gap four. Both dimensions now have freedom for clearance.

## Complete per-pose weights

The table has architectural base 1.0 and a footprint-space multiplier of `0.75 + exposed_in_room_perimeter / total_perimeter`. There is no table-specific wall-run, wall backing, quiet-room or wall-alignment multiplier. The perimeter has twenty positions. With eight perimeter positions against a wall, the architectural multiplier is 1.35 instead of 1.75. All neighborhood affinity, fine-grained spatial affinity and shelving alignment contributions are unity; no earlier furniture exists. There is also no size lottery for this prescribed table.

Functional clearance examines an immediate usable interaction position I and its further clear reachable position J. Each position contributes (2I+J)/3. Q is 0.8 times the mean of these terms plus 0.2 times a separation term, which is 1 here because there is no other furniture. The multiplier is 4^(Q−1). All prior-object degradation terms are neutral.

Soft circulation depends on the fraction c of usable interactions on the old reference lane and approaches, and shoulder loss L. The multiplier is 4^(−c) × 2^(−L); prior-object conflict degradation is zero. The 5B factor is 2^(−f), where f is the fraction of ordinarily accessible standing positions critical to endpoint connectivity, also with no earlier-object degradation. The openness multiplier is 3^(−D/40), since the maximum number of patches intersecting a 2×8 footprint is (2+2)×(8+2)=40 and both empty halls contain more than 40 patches. D counts distinct clear 3×3 patches lost by the footprint.

### 11×11 hall

The actual first decision is included beside the controlled vertical sequence. All probabilities are over both physical orientations, including every legal candidate. The four controlled examples hold the route interactions and circulation shoulders equal. The actual draw at y=2 exposes the additional lane effect.

| Anchor and long-side gap | Immediate / second-band slots (out of 20) | Q | Patches lost | Architectural | Clearance | Circulation | Openness | 5B | Weight | Probability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| (1, 3) · wall | 12/10 | 0.653 | 18 | 1.350 | 0.6184 | 1.0000 | 0.6100 | 1.0000 | 0.5092 | 1.238% |
| (2, 3) · one | 20/10 | 0.867 | 27 | 1.750 | 0.8312 | 1.0000 | 0.4764 | 1.0000 | 0.6930 | 1.684% |
| (3, 3) · two | 20/18 | 0.973 | 36 | 1.750 | 0.9637 | 1.0000 | 0.3720 | 1.0000 | 0.6274 | 1.525% |
| (5, 3) · centered | 20/18 | 0.973 | 36 | 1.750 | 0.9637 | 1.0000 | 0.3720 | 1.0000 | 0.6274 | 1.525% |
| (2, 2) · actual draw | 20/10 | 0.867 | 27 | 1.750 | 0.8312 | 0.7675 | 0.4764 | 1.0000 | 0.5318 | 1.292% |

For the controlled y=3 examples c=0, L=0 and f=0. For the actual (2,2) pose c=2/20=0.10, L=2/11=0.182, and f=0, yielding a soft circulation multiplier of 0.7675. The table beside the wall loses eight immediate perimeter positions. At a one-tile gap it restores the immediate interaction positions, but the eight second-band positions along that side are against the wall. The two-tile placement restores that second band. The single immovable one-tile end gap limits the centered pose to eighteen of twenty second-band positions.

### 17×17 hall

All four poses have c=L=f=0. Every factor is evaluated using the same generator. The room has 225 clear 3×3 patches before placement.

| Anchor and long-side gap | Immediate / second-band slots (out of 20) | Q | Patches lost | Architectural | Clearance | Circulation | Openness | 5B | Weight | Probability |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| (1, 6) · wall | 12/12 | 0.680 | 20 | 1.350 | 0.6417 | 1.0000 | 0.5774 | 1.0000 | 0.5002 | 0.280% |
| (2, 6) · one | 20/12 | 0.893 | 30 | 1.750 | 0.8625 | 1.0000 | 0.4387 | 1.0000 | 0.6622 | 0.371% |
| (3, 6) · two | 20/20 | 1.000 | 40 | 1.750 | 1.0000 | 1.0000 | 0.3333 | 1.0000 | 0.5833 | 0.327% |
| (8, 6) · centered | 20/20 | 1.000 | 40 | 1.750 | 1.0000 | 1.0000 | 0.3333 | 1.0000 | 0.5833 | 0.327% |

This isolates the one-tile preference especially clearly. The one-tile gap and the two-tile gap both have architectural factor 1.75. The one-tile gap has a clearance multiplier of 0.8625 versus 1.0 for two tiles. But it destroys 30 patches rather than 40, so openness favors it by 3^(10/40) = 1.3161. Multiplying these effects gives 1.1352: the one-tile pose has about 13.5% higher weight than a centered table, despite inferior clearance. If the table actually touches the wall, it destroys only 20 patches but loses eight immediate positions and architectural exposure; with all enabled factors its weight is 0.5002 versus 0.5833 in the center. The space between one and two tiles is the key conflict.

### Effect of the requested ablations on those same poses

No legality changes occur when a soft preference is disabled, so each row uses the exact same pose. The disabled term becomes 1.0 and all other factors and measured geometry stay fixed. The probability denominator is independently recomputed for the entire legal candidate set.

| Hall | Anchor | All weights | P(all) | Openness off weight | P(openness off) | Clearance off weight | P(clearance off) |
|---|---|---:|---:|---:|---:|---:|---:|
| 11×11 | (1, 3) | 0.5092 | 1.238% | 0.8349 | 0.871% | 0.8234 | 1.688% |
| 11×11 | (2, 3) | 0.6930 | 1.684% | 1.4547 | 1.517% | 0.8336 | 1.709% |
| 11×11 | (3, 3) | 0.6274 | 1.525% | 1.6865 | 1.759% | 0.6511 | 1.335% |
| 11×11 | (5, 3) | 0.6274 | 1.525% | 1.6865 | 1.759% | 0.6511 | 1.335% |
| 17×17 | (1, 6) | 0.5002 | 0.280% | 0.8663 | 0.184% | 0.7794 | 0.397% |
| 17×17 | (2, 6) | 0.6622 | 0.371% | 1.5094 | 0.321% | 0.7677 | 0.391% |
| 17×17 | (3, 6) | 0.5833 | 0.327% | 1.7500 | 0.372% | 0.5833 | 0.297% |
| 17×17 | (8, 6) | 0.5833 | 0.327% | 1.7500 | 0.372% | 0.5833 | 0.297% |

With openness disabled, two-tile or greater clearance is preferred in the controlled sequence. With clearance disabled, the strong peripheral openness advantage survives, and the weight of the wall-touching pose rises to approximately that of the one-tile pose. Thus both architectural exposure and functional clearance oppose wall contact, while openness gives a substantial reward for keeping a footprint in the peripheral patch-deficient band.

## Full probability distribution and multiplicity

Each table below groups all orientations of the legal candidate set. Uniform share is the probability of that group if each legal pose were equally likely. Mean weight is per physical pose. Probability mass is the sum of actual weights in the group divided by the total for that condition. Group counts and uniform shares are identical in all three ablations. The 11×11 room has 76 legal poses (38 in each orientation); the 17×17 room has 316 legal poses (158 in each orientation). In each case the only geometrically possible poses excluded in the adaptive empty hall are the four footprints that occupy a landing.

### Minimum wall gap (any of four facing walls)

#### 11×11

| Gap | Legal poses | Uniform share | Mean weight (all) | Mass (all) | Mean (no openness) | Mass (no openness) | Mean (no clearance) | Mass (no clearance) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 44 | 57.89% | 0.5148 | 55.04% | 1.1067 | 50.79% | 0.6563 | 59.19% |
| 1 | 32 | 42.11% | 0.5781 | 44.96% | 1.4745 | 49.21% | 0.6222 | 40.81% |

#### 17×17

| Gap | Legal poses | Uniform share | Mean weight (all) | Mass (all) | Mean (no openness) | Mass (no openness) | Mean (no clearance) | Mass (no clearance) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 92 | 29.11% | 0.5182 | 26.73% | 1.1038 | 21.57% | 0.6701 | 31.38% |
| 1 | 80 | 25.32% | 0.5832 | 26.16% | 1.4654 | 24.90% | 0.6350 | 25.86% |
| 2 | 64 | 20.25% | 0.5833 | 20.94% | 1.7500 | 23.79% | 0.5833 | 19.00% |
| 3 | 48 | 15.19% | 0.5833 | 15.70% | 1.7500 | 17.84% | 0.5833 | 14.25% |
| 4 | 32 | 10.13% | 0.5833 | 10.47% | 1.7500 | 11.89% | 0.5833 | 9.50% |

In the smaller hall the apparent frequency of edge placements is geometrically inevitable. A minimum gap of two is impossible. In the larger hall, 172 of 316 poses (54.43%) are at most one tile from some wall before weighting. With all terms active this group has 52.89% of probability; it has 46.47% without openness and 57.24% without clearance. Openness raises the probability of peripheral placement relative to clearance alone, while the full combination is slightly below the uniform-placement share. The raw frequency combines the size of the peripheral candidate pool with a real one-tile positional advantage in particular cross-sections.

### Minimum long-side gap (both orientations)

#### 11×11

| Gap | Legal poses | Uniform share | Mean weight (all) | Mass (all) | Mean (no openness) | Mass (no openness) | Mean (no clearance) | Mass (no clearance) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 12 | 15.79% | 0.4245 | 12.38% | 0.6825 | 8.54% | 0.7117 | 17.51% |
| 1 | 16 | 21.05% | 0.5033 | 19.57% | 1.0178 | 16.99% | 0.6305 | 20.68% |
| 2 | 16 | 21.05% | 0.5834 | 22.68% | 1.4875 | 24.82% | 0.6283 | 20.61% |
| 3 | 16 | 21.05% | 0.5834 | 22.68% | 1.4875 | 24.82% | 0.6283 | 20.61% |
| 4 | 16 | 21.05% | 0.5834 | 22.68% | 1.4875 | 24.82% | 0.6283 | 20.61% |

#### 17×17

| Gap | Legal poses | Uniform share | Mean weight (all) | Mass (all) | Mean (no openness) | Mass (no openness) | Mean (no clearance) | Mass (no clearance) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 36 | 11.39% | 0.4429 | 8.94% | 0.7492 | 5.73% | 0.7073 | 12.96% |
| 1 | 40 | 12.66% | 0.5465 | 12.26% | 1.1925 | 10.13% | 0.6530 | 13.30% |
| 2 | 40 | 12.66% | 0.5855 | 13.13% | 1.6505 | 14.02% | 0.6036 | 12.29% |
| 3 | 40 | 12.66% | 0.5855 | 13.13% | 1.6505 | 14.02% | 0.6036 | 12.29% |
| 4 | 40 | 12.66% | 0.5855 | 13.13% | 1.6505 | 14.02% | 0.6036 | 12.29% |
| 5 | 40 | 12.66% | 0.5855 | 13.13% | 1.6505 | 14.02% | 0.6036 | 12.29% |
| 6 | 40 | 12.66% | 0.5855 | 13.13% | 1.6505 | 14.02% | 0.6036 | 12.29% |
| 7 | 40 | 12.66% | 0.5855 | 13.13% | 1.6505 | 14.02% | 0.6036 | 12.29% |

In the 11×11 room, long-side gaps zero and one comprise 36.84% of legal poses, with 31.95% of all-term mass, 25.53% without openness, and 38.18% without clearance. In the 17×17 room these are 24.05% of legal poses, 21.20% of all-term mass, 15.86% without openness, and 26.26% without clearance. Averaging both orientations obscures the local optimum because the static lane runs along the north wall: near-lane horizontal poses can incur substantial circulation penalties.

### Long-side gap conditional on the vertical 2×8 orientation

This extra breakdown holds orientation fixed as in the representative sequence. The denominators are the total candidate weights in that orientation alone; actual draw probabilities in the earlier tables still use both orientations.

#### 11×11

| Gap | Legal poses | Uniform share | Mean weight (all) | Mass (all) | Mean (no openness) | Mass (no openness) | Mean (no clearance) | Mass (no clearance) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 6 | 15.79% | 0.4433 | 13.09% | 0.7133 | 9.12% | 0.7433 | 18.37% |
| 1 | 8 | 21.05% | 0.5679 | 22.36% | 1.1487 | 19.59% | 0.7121 | 23.46% |
| 2 | 8 | 21.05% | 0.5464 | 21.52% | 1.3934 | 23.76% | 0.5884 | 19.39% |
| 3 | 8 | 21.05% | 0.5464 | 21.52% | 1.3934 | 23.76% | 0.5884 | 19.39% |
| 4 | 8 | 21.05% | 0.5464 | 21.52% | 1.3934 | 23.76% | 0.5884 | 19.39% |

#### 17×17

| Gap | Legal poses | Uniform share | Mean weight (all) | Mass (all) | Mean (no openness) | Mass (no openness) | Mean (no clearance) | Mass (no clearance) |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 18 | 11.39% | 0.4830 | 9.66% | 0.8183 | 6.23% | 0.7704 | 13.91% |
| 1 | 20 | 12.66% | 0.6286 | 13.97% | 1.3736 | 11.62% | 0.7507 | 15.06% |
| 2 | 20 | 12.66% | 0.5729 | 12.73% | 1.6183 | 13.69% | 0.5900 | 11.84% |
| 3 | 20 | 12.66% | 0.5729 | 12.73% | 1.6183 | 13.69% | 0.5900 | 11.84% |
| 4 | 20 | 12.66% | 0.5729 | 12.73% | 1.6183 | 13.69% | 0.5900 | 11.84% |
| 5 | 20 | 12.66% | 0.5729 | 12.73% | 1.6183 | 13.69% | 0.5900 | 11.84% |
| 6 | 20 | 12.66% | 0.5729 | 12.73% | 1.6183 | 13.69% | 0.5900 | 11.84% |
| 7 | 20 | 12.66% | 0.5729 | 12.73% | 1.6183 | 13.69% | 0.5900 | 11.84% |

In the vertical-only samples the one-tile long-side gap has the highest mean weight under all three empty-space terms and 5B: 0.568 versus 0.546 for gaps of two or more in the 11×11 hall, and 0.629 versus 0.573 in the 17×17 hall. With openness disabled, the mean weights favor the deeper interior again. For the wall gap itself the mean weight is lower with clearance enabled.

### Static lane interaction

For example, in the 17×17 hall take an 8×2 horizontal table with x=5. The north one-tile-gap pose at (5,2) and the south one-tile-gap pose at (5,15) each have forty possible maximum patch intersections, destroy 30 of them, architectural multiplier 1.75, clearance multiplier 0.8625, and 5B multiplier 1.0. The north candidate has c=8/20=0.4 and L=8/17=0.471, giving circulation ×0.4145 and total weight 0.2745. The equivalent south candidate has circulation ×1 and weight 0.6622. The horizontal centered pose at (5,8) has weight 0.5833. Thus a quiet wall-side placement can be favored over the center while the corresponding near-lane pose is penalized. This is a distinct effect of the fixed lane reference.

The 5B term has little impact in these empty-hall conditions: the 11×11 total weight with the 5B factor disabled is 41.59228 instead of 41.14992, and the 17×17 total is 178.80788 instead of 178.32457. All four controlled poses have zero critical use positions in each hall.

### Matched random draw

Using the original table placement quantile and candidate ordering, the evaluated variants select the following anchors. These are individual reproducible draws; the distribution comparisons above give the mechanism’s effect.

| Hall | Condition | Legal poses | Total weight | Selected anchor | Orientation | Minimum gap | Long-side gap |
|---|---|---:|---:|---|---|---:|---:|
| 11×11 | All terms | 76 | 41.14992 | (2, 2) | 2×8 | 1 | 1 |
| 11×11 | Openness off | 76 | 95.87698 | (2, 3) | 2×8 | 1 | 1 |
| 11×11 | Clearance off | 76 | 48.78510 | (2, 1) | 2×8 | 0 | 1 |
| 11×11 | 5B off (5A) | 76 | 41.59228 | (2, 2) | 2×8 | 1 | 1 |
| 17×17 | All terms | 316 | 178.32457 | (3, 3) | 8×2 | 2 | 2 |
| 17×17 | Openness off | 316 | 470.78796 | (3, 6) | 8×2 | 2 | 5 |
| 17×17 | Clearance off | 316 | 196.45220 | (2, 15) | 8×2 | 1 | 1 |
| 17×17 | 5B off (5A) | 316 | 178.80788 | (3, 3) | 2×8 | 2 | 2 |

## Interpretation

The clear-patch concern is confirmed as a **local preference for the one-tile gap** in otherwise equivalent spacious poses. Two immediate bands of clearance are rewarded, but the 3×3 feature rewards the proximity of a wall throughout the first two tile bands; keeping a one-tile strip between a table and wall eliminates the table’s overlap with a full band of ten clear patches. The multiplicative reward for that loss reduction is larger than the penalty for missing eight withdrawal positions.

The all-term total near-wall share is slightly below a uniform-pose lottery in the larger room, and wall-touching placements remain less desirable per pose with clearance applied. Relative to disabling openness, the distribution shifts toward the periphery. The fixed lane also depresses certain orientations and placements independently. Once earlier furniture is present, the clear-patch field and legal candidate pool change; these tests isolate the first table draw, not every later large table in the full tower.

No recommendation or coefficient change is made pending review.

## Reproduction

Inspect the original 11×11 comparison in Tower Lab using `venv/bin/python tower_lab.py --case E5-B007` or `--case E5-C009`, reveal, then Home to inspect the initial table candidates. In the first case the in-use factor and all three space preferences are enabled. In the second only openness is disabled.

The following read-only example reproduces the candidate pool in both halls. It uses the exact evaluator rather than a separately approximated score. Group the evaluated sites by the formula given above; the weights normalize by their sum.

```python
from dataclasses import replace
from floor_analysis import analyze_floor
from furnishing_experiment import prepare_floor
from furnishing_rectangles import evaluate_poses
from maze.basemap import Builder
from tower_lab_model import Settings, prepare_experiment

settings = Settings(seed=6, scenario="table-large", clearance=True,
                    circulation=True, openness=True, ordinary_policy="adaptive",
                    use_conflicts=True)
geometry, inventory = prepare_experiment(settings)
offering = inventory.draws[0].offering

n = 17
builder = Builder((n + 2, n + 2))
for x in range(1, n + 1):
    for y in range(1, n + 1):
        builder.place_floor(x, y, 1)
    builder.place_pillar(x, 0)
    builder.place_pillar(x, n + 1)
for y in range(1, n + 1):
    builder.place_pillar(0, y)
    builder.place_pillar(n + 1, y)
base = builder.build()
base.entry, base.exit = (1, 1), (n, 1)
large = prepare_floor(analyze_floor(base))

for floor in (geometry.floor, large):
    for s in (settings, replace(settings, openness=False),
              replace(settings, clearance=False)):
        candidates, _ = evaluate_poses(
            floor, offering, (), room_id=1, condition=s.condition,
            table_edges=s.table_edges, alignment=s.alignment,
            rules=s.rules, circulation=s.circulation_rules)
        total = sum(c.weight for c in candidates)
        print(len(candidates), total)
        # Each c.site has anchor and pose.width/height; c.space has the actual factors.
        # Probability of any physical pose: c.weight / total.
```

Run from the repository root with `PYTHONPATH=src:. venv/bin/python`. See the [complete reveal mapping](furnishing-experiment-5-reveal.md) for the rest of the blind cases.
