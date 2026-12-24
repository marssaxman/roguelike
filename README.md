# Bob's Insanity

Climb a ten-story castle, steal the magical amulet that represents Bob's life
savings, and escape through the front door. Bob has already asked you to leave.
Each game generates a new furnished castle. You can retrace your steps,
so remember how you got in. If someone sees you attack an inhabitant,
they may call for the guards.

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
| Arrows, keypad, Home/End/PageUp/PageDown, H/J/K/L/Y/U/B/N | Move. Bump foes to attack, pass residents, or use doors and stairs. |
| **Shift + direction** | Move carefully, climb furniture or close a door behind you |
| **Ctrl + direction** | Attack an adjacent creature or open or close a door |
| **A** | Target an attack or door. Enter or click to confirm, Esc to cancel. |
| **Z** | Pick up an item |
| **E** | Open inventory. Use Up/Down to select, A to use or equip, D to drop. |
| **/** | Look around |
| **V** | Read the message history |
| **C** | Character information |
| **.**, keypad 5, Clear | Wait one turn |
| **Shift + wait key** or **>** | Rest or wait for events. Press a key or click to stop. |
| **F10** | Toggle map zoom |
| **F11** | Toggle fullscreen |
| **Q** or **Esc** | Save and quit during play |

When looking or targeting, hold Shift, Ctrl or Alt to move the cursor
5, 10 or 20 squares. Rest somewhere safe to recover health. A bed helps.

## Replay a castle

Find the tower seed in the message history. Start a new game with that seed to
revisit the same starting layout. For example, run `./run.sh --seed 42`.

Malcolm and Mars started this game with the
[Python roguelike tutorial](http://rogueliketutorials.com/tutorials/tcod/v2/).
The DawnLike tiles are by DragonDePlatino, using DawnBringer's palette, and are
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
