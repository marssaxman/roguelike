# Castle measurements and playtests

Keep the seed, floor and situation with a playtest note. A seed reproduces a castle within the current generator. To compare two approaches, save just before the decision and repeat from the same position.

## Combat arithmetic

Starting HP 30, attack 4 and defense 2 with the starting equipment. Assume
the player strikes first, one adjacent opponent, no healing or movement
and one retaliation per surviving turn. Divide enemy HP by damage per hit
and round up. Multiply the number of surviving turns by damage received
per retaliation, floored at zero.

| Opponent | Hits required | Potential damage taken | XP |
| --- | ---: | ---: | ---: |
| Rat | 1 | 0 | 10 |
| Orc | 3 | 2 | 35 |
| Troll | 4 | 6 | 100 |
| Armored rat | 3 | 4 | 30 |
| Guard | 4 | 6 | 40 |
| Giant | 8 | 42 | 30 |

A guard or archer can appear on the ground floor. The starting player dies
before finishing a giant in a straight exchange. At defense 4, rats, orcs,
armored rats and trolls deal zero melee damage. An archer's ranged action
currently deals a fixed 4. A health potion restores 4. Compare these
breakpoints after each balance pass, then check actual group encounters
and the opportunity to withdraw.

## Playtest sequence

1. **Read the room.** Guess its uses from the furnishings. Which doors offer a route around the household? Try approaching the same room from another side.
2. **Watch a resident.** Follow a meal, a guard leaving a post or a witness carrying a warning. Check how door state and the player's position affect the outcome.
3. **Try a different tactic.** Compare fighting, evading and closing a door. Note time, health, loot and XP. Resume during an investigation.
4. **Run a heist.** Compare the climb and descent. Try stealing the amulet with a full pack. Note where a shortcut matters and where the route has too few decisions.
