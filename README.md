# Bob's Insanity

Climb a ten-story castle, steal the magical amulet that represents Bob's life
savings, and escape through the front door. Bob has already asked you to leave.
Each new game generates a furnished castle. Furniture blocks ordinary walking.
Shift-direction lets you climb onto suitable pieces and open or close doors
in passing. Closed doors block movement and sight and attenuate warnings. You can travel back down through the floors you've explored,
so remember how you got in.

## Play

With Python 3.10 or later installed, run these commands from the game directory.

```sh
./develop.sh
./run.sh
```

Press **N** to preview the castle for a new game, then **Enter** to go
inside or **Esc** to return to the menu. Press **C** to continue a saved run,
or **H** to view the controls reference.

| Key | Action |
| --- | --- |
| Arrows, keypad directions, Home/End/PageUp/PageDown, H/J/K/L/Y/U/B/N | Move, bump to attack hostile creatures, exchange places with peaceful residents, or operate fixtures. Bump a closed interior door to open it, then move through. Walk into stairs or the outside door to use them. |
| **Shift + direction** | Move carefully or clamber onto chairs, couches, beds and tables. Open and enter a closed door, or leave an open doorway and close it behind you. Move off furniture through an accessible edge. |
| **Ctrl + direction** | Deliberately attack an adjacent creature or open/close an unoccupied adjacent door |
| **A** | Target an attack or door operation, confirm with Enter or a map click, cancel with Esc |
| **Z** | Pick up an item |
| **E** | Open inventory |
| **A** (inventory) | Use or equip an item |
| **D** (inventory) | Drop an item |
| **/** | Look around |
| **V** | Read the message history |
| **C** | Character information |
| **.**, keypad 5, Clear | Wait one turn |
| **Shift + .** or **Shift + keypad 5** (also Shift-Clear) | Rest until healed, interrupted or the time limit. At full health, wait for events. |
| Any fresh gameplay key or map click during rest | Cancel rest |
| **F10** | Toggle between 1× and 2× map zoom during play |
| **F11** | Toggle fullscreen |
| **Q** or **Esc** | Save and quit from normal play |

In targeting and look mode, Shift/Ctrl/Alt move the cursor 5/10/20 cells.
See [Interior doors](docs/doors.md) for timing and a reproducible bedroom playtest.

The game initially uses fullscreen and 2× map zoom. F10 and F11 remember
your choices across games and application launches. Preferences live in
`$XDG_CONFIG_HOME/bobs-insanity/display.json` (normally
`~/.config/bobs-insanity/display.json`). On small windows, the map uses
1× if 2× would leave room for fewer than 20 columns or 12 rows, and
restores your requested zoom when there is enough room again.

Safe waiting gradually restores health, with faster recovery on seating and
beds. For the movement costs, recovery rates, and short furniture playtest
routes, see [Furniture movement and recovery](docs/furniture-movement.md).

## Replay a castle

Find the tower seed in the message history. Start a new game with that seed to
revisit the same starting layout. For example, run `./run.sh --seed 42`.

## Watch the household

Residents eat, read, rest, sleep and walk around furnished floors. Point at a
resident with the mouse or use look mode to see their identity and activity.
To start directly on the demonstration floor with a full cast and a cat, run
`./run.sh --seed 42 --household-demo 8`, then N and Enter. F9 prints their
decisions to the terminal. The demo uses its own `household-demo.sav` slot.

To try a witnessed attack, launch `./run.sh --seed 42 --witness-demo 8`.
Start a new game, wait twice and press Ctrl + Up. See [The Witness](docs/witness.md) for
reproduction instructions and alarm behavior.
For tuning and more details see [Living household](docs/living-household.md).

Malcolm and Mars started this game with the
[Python roguelike tutorial](http://rogueliketutorials.com/tutorials/tcod/v2/).
The DawnLike tiles are by DragonDePlatino, using DawnBringer's palette, and are
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
