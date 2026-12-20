# Activity distribution experiment 1

The primary comparison contains twelve complete furnished floors across two shared architectural plans, alongside a stratified sample of thirty individual rooms. The galleries are self-contained HTML. Save either file locally and open it in a browser. Their map images, styles and zoom controls are embedded.

## Review in this order

1. [Blind review 1 — individual rooms](blind-rooms.html). Record impressions by anonymous room ID.
2. [Blind review 2 — complete floors](blind-floors.html). Record impressions and comparative preferences by anonymous floor ID.
3. **DO NOT OPEN UNTIL AFTER BOTH REVIEWS** — [separate reveal](reveal/index.html).

The reveal directory contains the locked experimental design, case mapping, physical records, separate replication, independent measurements and allocation-only calibration summaries. Keep it closed while recording blind impressions.

## Development commands

From the repository root, use the existing development environment.

```sh
venv/bin/python activity_experiment.py verify --regenerate
venv/bin/python activity_experiment.py galleries
./check.sh
./test.sh
```

Verification audits every saved case and the optional regeneration flag performs a cold replay. Gallery generation renders from the recorded physical layouts.

After both reviews, the reveal supplies exact case-ID reproduction commands and per-room Tower Lab commands. The dedicated experiment CLI also supports fast allocation-only inspection through its `preview` subcommand. Use `--help` for the seed, floor, condition and allocation-seed options. Add `--furnish` to generate the floor once for the same inspector; its activity layers can then be switched without regeneration. These previews disclose experimental settings.

For reproduction of the full experimental procedure, the `calibrate` and `generate` subcommands regenerate the allocation-only summaries and matched floor records respectively. They write into the reveal directory. The initial furnished batch used four workers and a separate temporary-room cache. Full regeneration from the committed records is available through `verify --regenerate`.
