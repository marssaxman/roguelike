# Bob's Insanity

Climb a ten-story castle, steal the magical amulet that represents Bob's life
savings, and escape through the front door. Bob has already asked you to leave.
Each new game generates a furnished castle. Furniture blocks walking, while sight remains governed by the architecture. You can travel back down through
the floors you've explored, so remember how you got in.

## Play

With Python 3.10 or later installed, run these commands from the game directory.

```sh
./develop.sh
./run.sh
```

Press **N** to preview the castle for a new game, then **Enter** to go
inside or **Esc** to return to the menu. Press **C** to continue a saved run.

| Key | Action |
| --- | --- |
| Arrow keys or number pad | Move. Walk into stairs or the outside door to use them. |
| **Z** | Pick up an item |
| **E** | Open inventory |
| **A** | Use or equip an item |
| **D** | Drop an item |
| **/** | Look around |
| **V** | Read the message history |
| **.** | Wait a turn |
| **F10** | Toggle 2× map zoom |
| **F11** | Toggle fullscreen |
| **Q** | Save and quit |

## Replay a castle

Find the tower seed in the message history. Start a new game with that seed to
revisit the same starting layout. For example, run `./run.sh --seed 42`.

Malcolm and Mars started this game with the
[Python roguelike tutorial](http://rogueliketutorials.com/tutorials/tcod/v2/).
The DawnLike tiles are by DragonDePlatino, using DawnBringer's palette, and are
licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
