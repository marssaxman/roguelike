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
from generation_seeds import nonnegative_int, parse_seed
from opening_screen import OpeningScreen
from savegame import SAVE_FILENAME
from sdl_game import SDLGame


def save_game(handler: input_handlers.BaseEventHandler, filename: str) -> None:
    """If the current event handler has an active engine, then save it."""
    if isinstance(handler, input_handlers.EventHandler):
        handler.engine.save_as(filename)
        print("Game saved.")


def main(*, sdl_map: bool = False, seed: int | None = None, decoration_variant: int = 0) -> None:
    # SDL emits routine driver and application details during startup.
    lib.SDL_SetLogPriorities(lib.SDL_LOG_PRIORITY_WARN)

    # how big should the game window be?
    screen_width = 60
    screen_height = 32

    if sdl_map:
        tileset = graphics.build_ui_tileset()
    else:
        tileset = graphics.build_console_tileset()
        graphics.set_render_tileset(tileset)
    handler: input_handlers.BaseEventHandler = setup_game.MainMenu(seed=seed, decoration_variant=decoration_variant)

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
        sdl_game = SDLGame(renderer, tileset, screen_width, screen_height) if sdl_map else None
        # take over the whole screen - no window chrome
        window = context.sdl_window
        if window:
            window.fullscreen = True
        # run the game loop forever
        try:
            while True:
                if isinstance(handler, OpeningScreen):
                    handler.draw(renderer, tileset)
                    renderer.present()
                elif sdl_game is not None and isinstance(handler, input_handlers.EventHandler):
                    sdl_game.draw(handler, root_console)
                    renderer.present()
                else:
                    root_console.clear()
                    handler.on_render(console=root_console)
                    context.present(root_console, integer_scaling=True)

                try:
                    animating_combat = (
                        isinstance(handler, input_handlers.EventHandler)
                        and bool(handler.engine.game_map.combat_effects)
                    )
                    for event in tcod.event.wait(timeout=0.04 if animating_combat else 0.3):
                        if (
                            window and isinstance(event, tcod.event.KeyDown)
                            and event.sym == tcod.event.KeySym.F11
                        ):
                            if not event.repeat:
                                window.fullscreen = not window.fullscreen
                                if sdl_game is not None:
                                    break
                            continue
                        if sdl_game is not None and isinstance(handler, input_handlers.EventHandler):
                            if isinstance(event, tcod.event.KeyDown) and event.sym == tcod.event.KeySym.F10:
                                if not event.repeat:
                                    sdl_game.toggle_zoom()
                                    break
                                continue
                            if isinstance(event, tcod.event.WindowEvent) and event.type in {
                                "WindowResized", "PixelSizeChanged", "DisplayScaleChanged",
                            }:
                                break
                            handler = sdl_game.handle_event(handler, event)
                            continue
                        if not isinstance(handler, OpeningScreen):
                            event = context.convert_event(event)
                        handler = handler.handle_events(event)
                except Exception:  # Handle exceptions in game.
                    traceback.print_exc()  # Print error to stderr.
                    # Then print the error to the message log.
                    if isinstance(handler, input_handlers.EventHandler):
                        handler.engine.message_log.add_message(
                            traceback.format_exc(), color.error
                        )
                    else:
                        raise
        except exceptions.QuitWithoutSaving:
            raise
        except SystemExit:  # Save and quit.
            save_game(handler, SAVE_FILENAME)
            raise
        except BaseException:  # Save on any other unexpected exception.
            try:
                save_game(handler, SAVE_FILENAME)
            except Exception as exc:
                print(f"Failed to save game: {exc}", file=sys.stderr)
            raise
        finally:
            if isinstance(handler, OpeningScreen):
                handler.release_textures()
            # Release the game's textures while their renderer is still alive.
            sdl_game = None


# python magic to call the main function when the program begins
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdl-map", action="store_true", help="draw the map with SDL layers")
    parser.add_argument("--seed", type=parse_seed, help="reuse a 32-bit tower seed for new games")
    parser.add_argument("--decoration-variant", type=nonnegative_int, default=0, help="vary a new tower's decoration")
    args = parser.parse_args()
    main(sdl_map=args.sdl_map, seed=args.seed, decoration_variant=args.decoration_variant)
