# Tower of Bob

## Save compatibility

Tower of Bob is unreleased and has no external users. Development saves are disposable.

- Support saving and loading the current game version. Breaking format changes are acceptable.
- Skip historical migrations, compatibility aliases, legacy deserialization and tests of historical formats.
- Reject incompatible saves gracefully and leave the files intact.
- Reconsider backward compatibility before the first public release.

## Documentation discipline

- Keep the README focused on the game, how to obtain and run it, and its principal controls and capabilities.
- Keep the in-game controls screen a quick reference for players. Exclude developer controls, debugging options, experimental launchers and diagnostics.
- Document useful new commands. Skip exhaustive lists of contextual interactions, edge cases, timings and implementation details in both references.
- Put lasting technical explanations in `docs/`. Prefer updating an existing document.
- Small, self-explanatory changes need no design document or implementation report. When in doubt, favor brevity.
