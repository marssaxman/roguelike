# Tower of Bob

## Proportionate architecture

Tower of Bob is an unreleased personal game for Mars and Malcolm. Optimize for enjoyable gameplay, intelligible code, rapid experimentation and ease of modification. Keep the architecture simple and coherent. Build for actual needs and leave future possibilities open.

## Experimental code has a finite lifetime

Once an experiment has been evaluated and its chosen implementation integrated, remove superseded code, temporary adapters, comparison harnesses and historical equivalence fixtures. Git history is our archive. Replace obsolete implementations outright. Add compatibility layers, rollback paths, transition machinery or alternative production paths only on request.

## Save compatibility

Development saves are disposable. Support the current format and bump its version for incompatible changes. Skip migrations and historical formats. Failed loads must leave the file intact. A subsequent new game may replace it atomically.

## Tests verify enduring behavior

Test game rules, algorithmic invariants and concrete regressions. Prefer small constructed scenes to complete castles. Avoid golden fingerprints that couple unrelated systems or break after intentional changes. Keep comparative experiments, seed sweeps, historical equivalence checks and statistical audits separate from routine tests.

## Documentation discipline

- Keep the README focused on the game, how to obtain and run it, and its principal controls and capabilities.
- Keep the in-game controls screen a quick reference for players. Exclude developer controls, debugging options, experimental launchers and diagnostics.
- Document useful new commands. Skip exhaustive lists of contextual interactions, edge cases, timings and implementation details in both references.
- Put lasting technical explanations in `docs/`. Prefer updating an existing document.
- Small, self-explanatory changes need no design document or implementation report. When in doubt, favor brevity.

## Proportionate verification

This is an actively developed, unreleased game. Fast development iterations are more valuable than exhaustive verification after every change.

- Prefer targeted tests covering the changed behavior and its immediate dependencies.
- Do not routinely run the entire test suite. Reserve full-suite runs for broad architectural changes, integration milestones, or explicit requests.
- For procedural generation changes, test known problematic seeds and a small representative sample. Large seed sweeps, statistical audits, and stress tests are separate activities.
- Run relevant tests once after implementation. Rerun them when subsequent changes could affect their results, not merely to reconfirm an unchanged result.
- Do not expand a small implementation task into a comprehensive audit of adjacent systems.
- If verification is unusually expensive, report what has been verified and what remains untested rather than pursuing exhaustive confidence.

Choose verification effort in proportion to the scope, complexity, and consequences of the change. The goal is reasonable confidence, not proof of correctness.
