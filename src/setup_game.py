"""Handle the loading and initialization of game sessions."""
from __future__ import annotations

import copy
import traceback
from functools import lru_cache
from pathlib import Path
from typing import Optional

import numpy as np
from numpy.typing import NDArray
import tcod
from PIL import Image, ImageOps
from tcod import libtcodpy

import color
from engine import Engine, RunOutcome
import entity_factories
from game_world import GameWorld
from generation_seeds import GenerationSeeds, Stream, choose_seed
import input_handlers
from maze.create import TOWER_SHAPE, TOWER_STORIES
from opening_screen import OpeningScreen
from savegame import SAVE_FILENAME, SaveError, load_game as load_game


# The menu's semigraphics use RGB pixels.
with Image.open("assets/menu_background.png") as image:
    background_image = np.asarray(image.convert("RGB"))

BOB_WELCOME = "Hey, what the fablocks are you doing in my dungeon? Get out of it immediately."


@lru_cache(maxsize=1)
def _fit_menu_background(columns: int, rows: int) -> NDArray[np.uint8]:
    """Fit the full passage into the menu's 2-by-2 semigraphics cells."""
    fitted = ImageOps.pad(
        Image.fromarray(background_image), (2 * columns, 2 * rows),
        method=Image.Resampling.LANCZOS, color=color.black,
    )
    return np.asarray(fitted)


def new_game(*, seed: int | None = None, decoration_variant: int = 0, print_seed: bool = False) -> Engine:
    """Return a brand new game session as an Engine instance."""
    seeds = GenerationSeeds(choose_seed(seed), decoration_variant)
    player = copy.deepcopy(entity_factories.player)

    engine = Engine(player=player, rng=seeds.rng(Stream.SIMULATION))
    engine.game_world = GameWorld(
        engine=engine,
        seeds=seeds,
        tower_floors=TOWER_STORIES,
        map_shape=TOWER_SHAPE,
    )
    engine.game_world.go_to_starting_level()
    engine.update_fov()

    seed_label = seeds.label()
    engine.message_log.add_message(seed_label)
    if print_seed:
        print(seed_label)
    engine.message_log.add_message(
        f"Bob: {BOB_WELCOME} ", color.welcome_text
    )

    # Give the player armor and a weapon to start out with.
    leather_armor = copy.deepcopy(entity_factories.leather_armor)
    leather_armor.parent = player.inventory
    player.inventory.items.append(leather_armor)
    player.equipment.toggle_equip(leather_armor, add_message=False)

    dagger = copy.deepcopy(entity_factories.dagger)
    dagger.parent = player.inventory
    player.inventory.items.append(dagger)
    player.equipment.toggle_equip(dagger, add_message=False)

    return engine


class MainMenu(input_handlers.BaseEventHandler):
    """Handle the main menu rendering and input."""

    def __init__(self, *, seed: int | None = None, decoration_variant: int = 0) -> None:
        self.seed = seed
        self.decoration_variant = decoration_variant

    def on_render(self, console: tcod.Console) -> None:
        """Render the main menu on a background image."""
        console.draw_semigraphics(_fit_menu_background(console.width, console.height), 0, 0)

        console.print(
            console.width // 2,
            console.height // 2 - 4,
            "Bob really fucking hates you",
            fg=color.menu_title,
            alignment=libtcodpy.CENTER,
        )
        console.print(
            console.width // 2,
            console.height - 2,
            "By Malcolm, Mars and Bob, (We didn't ask bob for help)",
            fg=color.menu_title,
            alignment=libtcodpy.CENTER,
        )

        menu_width = 24
        for i, text in enumerate(
            ["[N] Play a new game", "[C] Continue last game", "[Q] quit like a little baby"]
        ):
            console.print(
                console.width // 2,
                console.height // 2 - 2 + i,
                text.ljust(menu_width),
                fg=color.menu_text,
                bg=color.black,
                alignment=libtcodpy.CENTER,
                bg_blend=libtcodpy.BKGND_ALPHA(64),
            )

    def ev_keydown(
        self, event: tcod.event.KeyDown
    ) -> Optional[input_handlers.BaseEventHandler]:
        if event.repeat:
            return None
        if event.sym in (tcod.event.KeySym.Q, tcod.event.KeySym.ESCAPE):
            raise SystemExit()
        elif event.sym == tcod.event.KeySym.C:
            try:
                engine = load_game(SAVE_FILENAME)
                if engine.outcome is not RunOutcome.IN_PROGRESS:
                    Path(SAVE_FILENAME).unlink(missing_ok=True)
                    return input_handlers.PopupMessage(self, "No saved game to load.")
                if getattr(engine, "game_world", None) is None:
                    raise SaveError("This snapshot has no tower to continue.")
                if engine.player.level.requires_level_up:
                    return input_handlers.LevelUpEventHandler(engine)
                return input_handlers.MainGameEventHandler(engine)
            except FileNotFoundError:
                return input_handlers.PopupMessage(self, "No saved game to load.")
            except (SaveError, OSError) as exc:
                return input_handlers.PopupMessage(self, f"Failed to load save:\n{exc}")
            except Exception as exc:
                traceback.print_exc()  # Print to stderr.
                return input_handlers.PopupMessage(self, f"Failed to load save:\n{exc}")

        elif event.sym == tcod.event.KeySym.N:
            engine = new_game(seed=self.seed, decoration_variant=self.decoration_variant, print_seed=True)
            return OpeningScreen(engine, BOB_WELCOME, self, background_image)

        return None
