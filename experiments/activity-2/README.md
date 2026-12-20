# Activity distribution experiment 2

The primary blind comparison contains fifty individual-room cards and twenty complete floors. Both galleries are self-contained HTML. Save them locally and open them in a browser; use the common zoom control to inspect the architecture and furniture.

## Review in this order

1. [Blind review 1 — individual rooms](blind-rooms.html). Record impressions by anonymous room ID.
2. [Blind review 2 — complete floors](blind-floors.html). Record impressions and comparative preferences by anonymous floor ID.
3. **DO NOT OPEN UNTIL AFTER BOTH REVIEWS** — [separate reveal](reveal/index.html).

The primary cohort contains four architectures, five independent allocation seeds, two vocabularies and five allocation mechanisms. A separate furnishing-seed replication is also recorded. The reveal contains the locked design, calibration evidence, anonymous mappings, compact records, independent observations and interactive activity/exposure fields. Human judgments remain pending.

## Verification and reproduction

See [verification results](verification.md) for technical checks and generation cost. From the repository root:

```sh
./check.sh
./test.sh
venv/bin/python activity_experiment2.py verify
venv/bin/python activity_experiment2.py verify --cold sample
```

The cold sample includes every first-allocation-seed primary case and the entire furnishing-seed replication. Use `--cold all` to regenerate every recorded case. The CLI audits all rooms and floors before cold replay.

After both reviews, use the reveal's case IDs to reproduce an individual full floor and optionally save a revealed inspector:

```sh
venv/bin/python activity_experiment2.py reproduce CASE_ID --output /tmp/activity2-case.html
```

To regenerate the locked experiment and its analysis, use:

```sh
PYTHONPATH=src venv/bin/python -m activity_lab.vocabulary_calibration
venv/bin/python activity_experiment2.py calibrate-cost
venv/bin/python activity_experiment2.py generate --workers 6
venv/bin/python activity_experiment2.py analyze
venv/bin/python activity_experiment2.py galleries
```

These commands replace experiment-two artifacts only. For new generation, the default room cache is `/tmp/activity2-room-cache`; use `--cache` to supply another directory. Physical records and observations are stored as gzip-compressed canonical JSON. The reveal is independent HTML, with client-side layer inspection of the recorded physical maps.

Experiment one is preserved in its original data and source revision at `1053111`. The [continuity record](reveal/continuity.md) gives historical replay instructions. The experiment-one CLI checks its source fingerprint before any run to protect the historical artifacts.
