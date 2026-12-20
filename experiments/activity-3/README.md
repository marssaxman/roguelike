# Activity distribution experiment 3

Architectural awareness and household organization. The fixed expanded vocabulary and local engine from experiment 2 are used throughout.

## Review order

1. [Blind individual rooms](blind-rooms.html) — 42 cards. Record impressions by anonymous room ID.
2. [Blind complete floors](blind-floors.html) — 21 cards across three architectural groups. Record comparative impressions by anonymous floor ID.
3. [Optional independent blind floor batch](blind-replication.html) — 28 cards across four architectural groups. Use this after the primary review, if desired, before opening the reveal.
4. **DO NOT OPEN UNTIL AFTER THE BLIND REVIEWS** — [Separate interactive reveal](reveal/index.html).

All galleries are self-contained HTML. Open locally in a browser; the common zoom control and scrollable maps retain consistent tile scale. The reveal includes the locked design, calibration, mappings, paired analysis, compact records and overlay inspection. No subjective experiment-three review has been performed.

## Reproduction and verification

From the repository root, using the usual development environment:

```sh
./check.sh
./test.sh
venv/bin/python activity_experiment3.py verify --cold sample
```

The sample includes all primary conditions on all four architectures at the first two allocation seeds, and all independent furnishing-seed replications. `--cold all` replays the entire record. To reproduce one revealed case or anonymous card, run `venv/bin/python activity_experiment3.py reproduce CASE_ID`.

The following regenerate experiment-three artifacts only. They use the locked conditions and sample; generation consults prior experiment-two physical room records solely via exact local cache keys. Use `--cache` for a different cache directory and `--workers` (1–8) for bounded parallelism. The cold verifier uses a fresh temporary cache and no historical reuse.

```sh
venv/bin/python activity_experiment3.py calibrate
venv/bin/python activity_experiment3.py generality
venv/bin/python activity_experiment3.py generate --workers 6
venv/bin/python activity_experiment3.py analyze
venv/bin/python activity_experiment3.py galleries
```

See [technical verification](verification.md) for checks and overall run cost. Detailed comparative costs, calibration and design decisions are in the separate reveal. The playable game and local furnishing source are untouched. The previous experiments retain their original provenance and physical records.
