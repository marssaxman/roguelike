---
id: rog-aksg
status: closed
deps: []
links: []
created: 2026-12-13T06:46:10Z
type: feature
priority: 2
assignee: Mars Saxman
parent: rog-hxb1
tags: [graphics, ui, combat]
---
# Show hits and misses during combat

Combat outcomes are easy to miss because they appear in the message log without a clear cue on the map. Show a short animation when the player or an enemy lands an attack or misses.

## Design

Trigger the effect when the attack resolves. Try an impact flash for a hit and a visibly different swipe or deflection for a miss or a fully absorbed blow. Place the cue so the player can identify the target. Use the same cues for enemy melee and ranged attacks. See [related visual feedback work](rog-sigz.md).

## Acceptance Criteria

During a fight, tell who attacked whom and whether the attack landed by watching the map. Verify both a hit and a miss for player and enemy melee attacks. Check an archer hit and a turn where the player attacks and several enemies respond. Each cue remains readable in the exchange and expires on its own.


## Notes

**2026-12-13T07:06:35Z**

Implemented orange impact flashes and blue deflection streaks for player and enemy melee, plus impacts for archer shots. Verified both animation frames through SDL, all four melee outcomes through the normal key handler, and a turn with three incoming attacks. Effects expire and stay out of saves.
