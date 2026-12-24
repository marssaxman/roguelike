#!/usr/bin/env python3
import argparse
import sys
import traceback
import tcod
from tcod import lib
import color
import exceptions
import setup_game
import input_handlers
import graphics
from art_pack import ArtPack, BUNDLED
from display_preferences import DisplayPreferences, preferences_path
from engine import RunOutcome
from generation_seeds import nonnegative_int, parse_seed
from opening_screen import OpeningScreen
from savegame import SAVE_FILENAME, SaveError, clear_save
from sdl_game import SDLGame

HOUSEHOLD_DEMO_SAVE_FILENAME = "household-demo.sav"
HOSTILITY_DEMO_SAVE_FILENAME = "hostility-demo.sav"
WITNESS_DEMO_SAVE_FILENAME = "witness-demo.sav"


def save_game(handler: input_handlers.BaseEventHandler, filename: str) -> None:
    """Save an unfinished run or clear the resume slot for a completed run."""
    if isinstance(handler, input_handlers.EventHandler):
        if handler.engine.outcome is RunOutcome.IN_PROGRESS:
            handler.engine.save_as(filename)
            print("Game saved.")
        else:
            clear_save(filename)


def main(*, seed: int | None = None, decoration_variant: int = 0, art_pack: ArtPack = BUNDLED,
         household_demo: int | None = None, household_debug: bool = False,
         household_floor: int | None = None, hostility_demo: int | None = None,
         witness_demo: int | None = None) -> None:
    # SDL emits routine driver and application details during startup.
    lib.SDL_SetLogPriorities(lib.SDL_LOG_PRIORITY_WARN)

    # how big should the game window be?
    screen_width = 60
    screen_height = 32

    config_path = preferences_path()
    preferences = DisplayPreferences.load(config_path)
    tileset = graphics.build_ui_tileset()
    if witness_demo is not None:
        save_filename = WITNESS_DEMO_SAVE_FILENAME
    elif hostility_demo is not None:
        save_filename = HOSTILITY_DEMO_SAVE_FILENAME
    else:
        save_filename = HOUSEHOLD_DEMO_SAVE_FILENAME if household_demo is not None or household_floor is not None else SAVE_FILENAME
    menu = setup_game.MainMenu(seed=seed, decoration_variant=decoration_variant, household_demo=household_demo,
                               household_floor=household_floor, save_filename=save_filename, hostility_demo=hostility_demo,
                               witness_demo=witness_demo)
    handler: input_handlers.BaseEventHandler = menu

    # create a terminal window to put the game interface in
    with tcod.context.new(
        columns = screen_width,
        rows = screen_height,
        tileset = tileset,
        title = "Bob's insanity",
        vsync = True,
        sdl_window_flags=(
            tcod.context.SDL_WINDOW_MAXIMIZED
            | tcod.context.SDL_WINDOW_RESIZABLE
            | tcod.context.SDL_WINDOW_ALLOW_HIGHDPI
        ),
    ) as context:
        # create a console inside the window we can draw into
        root_console = tcod.console.Console(
            screen_width, screen_height, order="F"
        )
        renderer = context.sdl_renderer
        assert renderer is not None
        sdl_game = SDLGame(
            renderer, tileset, screen_width, screen_height,
            pack=art_pack, zoomed=preferences.map_zoom == 2,
        )
        window = context.sdl_window
        if window:
            window.fullscreen = preferences.fullscreen
        # run the game loop forever
        try:
            while True:
                if isinstance(handler, OpeningScreen):
                    handler.draw(renderer, tileset)
                    renderer.present()
                elif isinstance(handler, input_handlers.EventHandler):
                    sdl_game.draw(handler, root_console)
                    renderer.present()
                else:
                    root_console.clear()
                    handler.on_render(console=root_console)
                    context.present(root_console, integer_scaling=True)

                try:
                    animating_effects = (
                        isinstance(handler, input_handlers.EventHandler)
                        and bool(handler.engine.game_map.combat_effects or handler.engine.game_map.alarm_effects)
                    )
                    resting = isinstance(handler, input_handlers.RestingEventHandler)
                    cancelled_rest = False
                    for event in tcod.event.wait(timeout=0.04 if animating_effects or resting else 0.3):
                        if cancelled_rest and isinstance(event, (tcod.event.KeyDown, tcod.event.MouseButtonDown)):
                            continue
                        if (
                            window and isinstance(event, tcod.event.KeyDown)
                            and event.sym == tcod.event.KeySym.F11
                        ):
                            if not event.repeat:
                                fullscreen = not window.fullscreen
                                window.fullscreen = fullscreen
                                preferences.fullscreen = fullscreen
                                preferences.save(config_path)
                                break
                            continue
                        if isinstance(handler, input_handlers.EventHandler):
                            if hostility_demo is not None and isinstance(event, tcod.event.KeyDown) and event.sym == tcod.event.KeySym.F8:
                                if not event.repeat:
                                    from household.hostility_demo import toggle_archer
                                    print(toggle_archer(handler.engine), flush=True)
                                continue
                            if household_debug and isinstance(event, tcod.event.KeyDown) and event.sym == tcod.event.KeySym.F9:
                                if not event.repeat:
                                    from household.hostility_demo import describe_actor
                                    for actor in handler.engine.game_map.actors:
                                        if actor.household_controller is not None or actor.security or actor.alarm is not None:
                                            print(describe_actor(actor), flush=True)
                                continue
                            if (
                                isinstance(handler, input_handlers.GameOverEventHandler)
                                and isinstance(event, tcod.event.KeyDown)
                                and event.sym in (tcod.event.KeySym.Q, tcod.event.KeySym.ESCAPE)
                            ):
                                if not event.repeat:
                                    save_game(handler, save_filename)
                                    handler = menu
                                    break
                                continue
                            if isinstance(event, tcod.event.KeyDown) and event.sym == tcod.event.KeySym.F10:
                                if not event.repeat:
                                    preferences.map_zoom = 2 if sdl_game.toggle_zoom() else 1
                                    preferences.save(config_path)
                                    break
                                continue
                            if isinstance(event, tcod.event.WindowEvent) and event.type in {
                                "WindowResized", "PixelSizeChanged", "DisplayScaleChanged",
                            }:
                                break
                            previous_handler = handler
                            handler = sdl_game.handle_event(handler, event)
                            if isinstance(previous_handler, input_handlers.RestingEventHandler) and handler is not previous_handler:
                                cancelled_rest = True
                            if handler is not previous_handler and isinstance(handler, input_handlers.GameOverEventHandler):
                                save_game(handler, save_filename)
                                break
                            continue
                        if not isinstance(handler, OpeningScreen):
                            event = context.convert_event(event)
                        handler = handler.handle_events(event)
                    if isinstance(handler, input_handlers.RestingEventHandler):
                        handler = handler.advance()
                        if isinstance(handler, input_handlers.GameOverEventHandler):
                            save_game(handler, save_filename)
                except Exception:  # Handle exceptions in game.
                    traceback.print_exc()  # Print error to stderr.
                    # Then print the error to the message log.
                    if isinstance(handler, input_handlers.EventHandler):
                        handler.engine.message_log.add_message(
                            traceback.format_exc(), color.error
                        )
                        if isinstance(handler, input_handlers.RestingEventHandler):
                            handler = handler.stop("Your rest is interrupted.")
                    else:
                        raise
        except exceptions.QuitWithoutSaving:
            raise
        except SystemExit:  # Save and quit.
            try:
                save_game(handler, save_filename)
            except SaveError as exc:
                raise SystemExit(f"Game not saved. {exc} Move {save_filename} aside to save again.") from None
            raise
        except BaseException:  # Save on any other unexpected exception.
            try:
                save_game(handler, save_filename)
            except Exception as exc:
                print(f"Failed to save game: {exc}", file=sys.stderr)
            raise
        finally:
            if isinstance(handler, OpeningScreen):
                handler.release_textures()
            sdl_game.release_textures()


# python magic to call the main function when the program begins
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=parse_seed, help="reuse a 32-bit tower seed for new games")
    parser.add_argument("--decoration-variant", type=nonnegative_int, default=0, help="vary a new tower's decoration")
    household = parser.add_mutually_exclusive_group()
    household.add_argument("--household-demo", type=int, choices=range(1, 11), metavar="FLOOR",
                        help="start on a selected floor with a demonstration household")
    household.add_argument("--hostility-demo", type=int, choices=range(1, 10), metavar="FLOOR",
                           help="start with a neutral off-duty archer, F8 toggles hostility")
    household.add_argument("--witness-demo", type=int, choices=range(1, 10), metavar="FLOOR",
                           help="start a local witnessed aggression demonstration")
    household.add_argument("--household-floor", type=int, choices=range(1, 11), metavar="FLOOR",
                           help="start on a selected floor with its naturally generated population")
    parser.add_argument("--household-debug", action="store_true", help="F9 prints resident decisions to the terminal")
    args = parser.parse_args()
    main(seed=args.seed, decoration_variant=args.decoration_variant, household_demo=args.household_demo,
         household_floor=args.household_floor, hostility_demo=args.hostility_demo, witness_demo=args.witness_demo,
         household_debug=args.household_debug or args.household_demo is not None or args.household_floor is not None
         or args.hostility_demo is not None or args.witness_demo is not None)
