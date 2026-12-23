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


def new_game(*, seed: int | None = None, decoration_variant: int = 0, print_seed: bool = False,
             household_demo: int | None = None, household_floor: int | None = None,
             hostility_demo: int | None = None, witness_demo: int | None = None) -> Engine:
    """Return a brand new game session as an Engine instance."""
    if sum(value is not None for value in (household_demo, household_floor, hostility_demo, witness_demo)) > 1:
        raise ValueError("Choose a single demonstration or natural household.")
    start_floor = next((value for value in (witness_demo, hostility_demo, household_demo, household_floor)
                        if value is not None), None)
    if start_floor is not None and not 1 <= start_floor <= TOWER_STORIES:
        raise ValueError(f"Choose a floor from 1 through {TOWER_STORIES}.")
    seeds = GenerationSeeds(choose_seed(seed), decoration_variant)
    player = copy.deepcopy(entity_factories.player)

    engine = Engine(player=player, rng=seeds.rng(Stream.SIMULATION))
    engine.game_world = GameWorld(
        engine=engine,
        seeds=seeds,
        tower_floors=TOWER_STORIES,
        map_shape=TOWER_SHAPE,
        household_demo=hostility_demo if hostility_demo is not None else household_demo,
    )
    engine.game_world.go_to_starting_level(start_floor or 1)
    engine.update_fov()
    if hostility_demo is not None:
        from household.hostility_demo import configure_demo
        configure_demo(engine)
    if witness_demo is not None:
        from household.witness_demo import configure_demo as configure_witness_demo
        configure_witness_demo(engine)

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

    def __init__(self, *, seed: int | None = None, decoration_variant: int = 0, household_demo: int | None = None,
                 household_floor: int | None = None, save_filename: str | None = None,
                 hostility_demo: int | None = None, witness_demo: int | None = None) -> None:
        self.seed = seed
        self.decoration_variant = decoration_variant
        self.household_demo = household_demo
        self.household_floor = household_floor
        self.hostility_demo = hostility_demo
        self.witness_demo = witness_demo
        self.save_filename = save_filename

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

        menu_width = 27
        for i, text in enumerate(
            ["[N] Play a new game", "[C] Continue last game", "[H] Controls", "[Q] quit like a little baby"]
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
            save_filename = self.save_filename if self.save_filename is not None else SAVE_FILENAME
            try:
                engine = load_game(save_filename)
                if engine.outcome is not RunOutcome.IN_PROGRESS:
                    Path(save_filename).unlink(missing_ok=True)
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
            if self.witness_demo is not None:
                engine = new_game(seed=self.seed, decoration_variant=self.decoration_variant, print_seed=True,
                                  witness_demo=self.witness_demo)
            elif self.hostility_demo is not None:
                engine = new_game(seed=self.seed, decoration_variant=self.decoration_variant, print_seed=True,
                                  hostility_demo=self.hostility_demo)
            elif self.household_floor is not None:
                engine = new_game(seed=self.seed, decoration_variant=self.decoration_variant, print_seed=True,
                                  household_floor=self.household_floor)
            elif self.household_demo is None:
                engine = new_game(seed=self.seed, decoration_variant=self.decoration_variant, print_seed=True)
            else:
                engine = new_game(seed=self.seed, decoration_variant=self.decoration_variant, print_seed=True,
                                  household_demo=self.household_demo)
            return OpeningScreen(engine, BOB_WELCOME, self, background_image)

        elif event.sym == tcod.event.KeySym.H:
            return ControlsScreen(self)

        return None


def _movement_reference() -> tuple[str, ...]:
    """Show each set of direction keys in its spatial arrangement."""
    labels = {tcod.event.KeySym.PAGEUP: "PageUp", tcod.event.KeySym.PAGEDOWN: "PageDown"}
    columns = []
    for title, grid in input_handlers.MOVEMENT_KEY_GRIDS:
        names = [
            [labels.get(key, key.name.removeprefix("KP_").title()) if key is not None else "" for key in row]
            for row in grid
        ]
        cell_width = max(2, max(len(name) for row in names for name in row))
        columns.append([
            title.center(3 * cell_width + 2),
            *(" ".join(name.center(cell_width) for name in row) for row in names),
        ])
    return tuple("   ".join(row) for row in zip(*columns))


class ControlsScreen(input_handlers.BaseEventHandler):
    """Show the essential gameplay controls from the main menu."""

    SECTIONS = (
        ("Movement", (*_movement_reference(),
            "Bump foes to attack, pass residents, use doors/stairs.",
            "Shift + direction: move carefully or climb furniture.",
            "Ctrl + direction: deliberately attack adjacent creature.",
            "A: target an attack. Enter/click confirms, Esc cancels.",
        )),
        ("Waiting and resting", (
            "Period / keypad 5 / Clear: wait one turn.",
            "Shift + wait key (also >): rest or wait for events.",
        )),
        ("Items and equipment", (
            "Z: pick up an item at your feet. E: open inventory.",
        )),
        ("Information", (
            "/: look around.",
            "C: character information.",
            "V: message history.",
        )),
        ("Display and saving", (
            "F10: toggle map zoom. F11: toggle fullscreen.",
            "Defaults: 2x zoom and fullscreen. Choices are saved.",
            "Q/Esc: save and quit (or close the window).",
        )),
    )

    def __init__(self, menu: MainMenu) -> None:
        self.menu = menu

    def on_render(self, console: tcod.Console) -> None:
        console.draw_semigraphics(_fit_menu_background(console.width, console.height), 0, 0)
        console.draw_frame(1, 1, console.width - 2, console.height - 2, fg=color.menu_title, bg=color.black)
        console.print(console.width // 2, 1, " Controls ",
                      fg=color.menu_title, bg=color.black, alignment=libtcodpy.CENTER)

        y = 3
        for heading, lines in self.SECTIONS:
            console.print(3, y, heading, fg=color.menu_title)
            y += 1
            for line in lines:
                console.print(3, y, line, fg=color.menu_text)
                y += 1
            y += 1

        console.print(console.width // 2, console.height - 3, "[Q/Esc] Main menu",
                      fg=color.menu_title, alignment=libtcodpy.CENTER)

    def ev_keydown(self, event: tcod.event.KeyDown) -> Optional[input_handlers.BaseEventHandler]:
        if event.repeat:
            return None
        if event.sym in (tcod.event.KeySym.Q, tcod.event.KeySym.ESCAPE):
            return self.menu
        return None
