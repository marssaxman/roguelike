# Phase 0 — Mechanical floor continuity

Experiment 1 is archived exactly at commit `1053111`. Its records, galleries, evaluator, reveal and original reproduction commands remain intact in that tree. Reproduce from the historical revision using the existing environment, without switching branches:

```sh
archive=$(mktemp -d)
git archive 1053111 | tar -x -C "$archive"
venv/bin/python "$archive/activity_experiment.py" verify --regenerate
```

A fresh archived cold replay matched all eighteen experiment-one floors exactly before the correction was committed.

In the reported narrow through-room example, the first table occupies a 2×6 footprint and a subsequent 2×3 table seals the side aisle. The approaches remain connected, and both tables retain mechanically accessible perimeter positions. Six otherwise walkable tiles are cut off. The old legality condition accepted this arrangement.

The candidate mechanical flood already visits the connected component of the traversable tiles after removing a non-chair footprint. The new invariant compares the number reached to the number remaining. A missing tile produces the explicit `ISOLATES_FLOOR` rejection. The prior prefix is also checked for complete mechanical reachability. This uses the existing flood without a second search. Chairs remain mechanically traversable and continue to undergo the separate, stronger ordinary endpoint check in which all occupied tiles are obstacles. Assembly primary poses and subsequent chairs use the same legality checks.

The original seed and quantile streams are preserved. Removing illegal candidate poses can alter the weighted draw even when a selected pose was previously legal. The original reference-table regression, for instance, retains its activity capacities but changes two later shelf positions. Historical outputs are reproduced from the historical revision; every experiment-two condition uses corrected legality.

The corrected V1 behavior was separately fingerprinted before and after the expanded vocabulary using all 178 distinct room inputs from experiment one. The complete physical placements, four-activity independent measurements and terminal reasons matched exactly. This can be reproduced using the verification adapter in this directory:

```sh
corrected=$(mktemp -d)
git archive 09bc1d7 | tar -x -C "$corrected"
CHECKOUT="$corrected" OUT=/tmp/activity2-v1-before.json venv/bin/python experiments/activity-2/reveal/verify_v1.py
CHECKOUT="$PWD" OUT=/tmp/activity2-v1-after.json venv/bin/python experiments/activity-2/reveal/verify_v1.py
cmp /tmp/activity2-v1-before.json /tmp/activity2-v1-after.json
```
