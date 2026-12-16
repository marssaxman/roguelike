"""Handle the loading and initialization of game sessions."""
from __future__ import annotations

import copy
import lzma
import pickle
import traceback
from typing import Optional
import numpy as np
from PIL import Image
import time

import tcod
from tcod import libtcodpy

import color
from engine import Engine, RunOutcome
import entity_factories
from game_world import GameWorld
import input_handlers


# The menu's semigraphics use RGB pixels.
with Image.open("assets/menu_background.png") as image:
    background_image = np.asarray(image.convert("RGB"))


def new_game() -> Engine:
    """Return a brand new game session as an Engine instance."""
    map_shape = 50, 50
    tower_floors = 10
    # TODO: provide seed as an argument so the same game can be replayed
    seed = np.int64(time.time_ns())
    rng = np.random.default_rng(seed)

    player = copy.deepcopy(entity_factories.player)

    engine = Engine(player=player, rng=rng)
    engine.game_world = GameWorld(
        engine=engine,
        tower_floors=tower_floors,
        map_shape=map_shape,
    )
    engine.game_world.go_to_starting_level()
    engine.update_fov()

    engine.message_log.add_message(
        "Bob: Hey, what the fablocks are you doing in my dungeon? Get out of it immediately. ", color.welcome_text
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


def load_game(filename: str) -> Engine:
    """Load an Engine instance from a file."""
    with open(filename, "rb") as f:
        engine = pickle.loads(lzma.decompress(f.read()))
    assert isinstance(engine, Engine)
    return engine


class MainMenu(input_handlers.BaseEventHandler):
    """Handle the main menu rendering and input."""

    def on_render(self, console: tcod.Console) -> None:
        """Render the main menu on a background image."""
        console.draw_semigraphics(background_image, 0, 0)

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
        if event.sym in (tcod.event.KeySym.Q, tcod.event.KeySym.ESCAPE):
            raise SystemExit()
        elif event.sym == tcod.event.KeySym.C:
            try:
                engine = load_game("savegame.sav")
                if engine.outcome is not RunOutcome.IN_PROGRESS:
                    return input_handlers.GameOverEventHandler(engine)
                return input_handlers.MainGameEventHandler(engine)
            except FileNotFoundError:
                return input_handlers.PopupMessage(self, "No saved game to load.")
            except Exception as exc:
                traceback.print_exc()  # Print to stderr.
                return input_handlers.PopupMessage(self, f"Failed to load save:\n{exc}")

        elif event.sym == tcod.event.KeySym.N:
            return input_handlers.MainGameEventHandler(new_game())

        return None
