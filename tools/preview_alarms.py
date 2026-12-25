"""Capture timed SDL frames from the Witness demonstration or ordinary orc combat."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]

import numpy as np
from PIL import Image, ImageDraw
import tcod
from tcod.event import KeyDown, KeySym, Modifier, Scancode
from tcod.sdl.render import new_renderer
from tcod.sdl.video import new_window

import graphics
from household.casting import CAST
from household.motivation import HUMANOID
from household.population import create_resident
from input_handlers import MainGameEventHandler
from sdl_game import SDLGame
from sdl_support import software_video
from setup_game import new_game


def capture(*, orc: bool = False) -> None:
    engine = new_game(seed=14) if orc else new_game(seed=42, witness_demo=8)
    floor = engine.game_map
    handler = MainGameEventHandler(engine)
    console = tcod.console.Console(60, 32, order="F")
    frames = []
    highlights = []

    def press(key: KeySym, mod: Modifier = Modifier.NONE) -> None:
        handler.handle_events(KeyDown(sym=key, scancode=Scancode.UNKNOWN, mod=mod))

    with software_video(), patch("game_map.time.monotonic") as clock:
        window = new_window(960, 512, flags=tcod.lib.SDL_WINDOW_HIDDEN)
        renderer = new_renderer(window, driver="software", vsync=0)
        game = SDLGame(renderer, graphics.build_ui_tileset(), 60, 32, cell_px=32)

        def frame(at: float) -> Image.Image:
            clock.return_value = at
            game.draw(handler, console)
            layout = game._map
            assert layout is not None
            x, y, size, _ = layout.cell_rect(17, 4) if orc else layout.cell_rect(21, 5)
            width, height = (13, 12) if orc else (10, 11)
            return Image.fromarray(renderer.read_pixels(rect=(x, y, size * width, size * height), format="RGB"))

        clock.return_value = 100.
        if orc:
            for key in (KeySym.DOWN, KeySym.END, KeySym.DOWN, *([KeySym.END] * 6), KeySym.LEFT):
                press(key)
            assert (engine.player.x, engine.player.y) == (27, 10)
            before = frame(100.6)
        else:
            press(KeySym.PERIOD)
            press(KeySym.PERIOD)
            # Two extra witnesses and a listener just around the corner from
            # the Valet. Only the setup changes. The scheduler chooses the shout.
            for position, index in (((24, 10), 1), ((25, 11), 3), ((28, 14), 5)):
                appearance = CAST[index]
                personality = HUMANOID.sample(np.random.default_rng(index))
                actor = create_resident(floor, position, appearance.roles[0], appearance,
                                        HUMANOID, personality, np.random.default_rng(index + 100))
                actor.next_ready = 400 if position == (28, 14) else 300
            listener = actor
            before = frame(100.)
        highlights.append(("Before retaliation" if orc else "Before the attack", before))
        frames.extend([before] * 12)

        clock.return_value = 101.
        press(KeySym.UP, Modifier.NONE if orc else Modifier.CTRL)
        if orc:
            assert any(effect is graphics.AlarmEffect.REACTION for _, effect in floor.alarm_effects)
        else:
            assert listener.alarm is None and len(floor.alarm_effects) == 3
        for ms in range(0, 480, 40):
            image = frame(101. + ms / 1000)
            frames.append(image)
            if ms == 40:
                highlights.append(("Strike and witnesses, 40 ms", image))

        clock.return_value = 102.
        # Step southwest to see the listener through the open dining-room door.
        press(KeySym.UP if orc else KeySym.END)
        if not orc:
            assert listener.alarm is not None
            assert (listener, graphics.AlarmEffect.REACTION) in floor.alarm_effects
            assert any(effect is graphics.AlarmEffect.WARNING for _, effect in floor.alarm_effects)
        for ms in range(0, 640, 40):
            image = frame(102. + ms / 1000)
            frames.append(image)
            if ms == 40 or (ms == 440 and not orc):
                highlights.append((f"{'Second strike' if orc else 'Warning'}, {ms} ms", image))
        if orc:
            clock.return_value = 103.
            press(KeySym.UP)
            # The cellarer flees out of sight before warning the scullion.
            for _ in range(4):
                clock.return_value += 1.
                press(KeySym.PERIOD)
            assert any(effect is graphics.AlarmEffect.REACTION for _, effect in floor.alarm_effects)
            for ms in range(0, 640, 40):
                image = frame(107. + ms / 1000)
                frames.append(image)
                if ms == 40:
                    highlights.append(("Scullion hears a warning, 40 ms", image))
        frames.extend([frames[-1]] * 8)
        game.release_textures()

    out = ROOT / "docs" / "screenshots"
    out.mkdir(exist_ok=True)
    width, height = before.size
    sheet = Image.new("RGB", (2 * width + 12, 2 * height + 56), (24, 24, 28))
    labels = ImageDraw.Draw(sheet)
    for index, (title, image) in enumerate(highlights):
        x, y = index % 2 * (width + 12), index // 2 * (height + 28)
        labels.text((x + 6, y + 6), title, fill=(255, 235, 180))
        sheet.paste(image, (x, y + 24))
    name = "orc-witness" if orc else "alarm-effects"
    sheet.save(out / f"{name}.png")
    frames[0].save(out / f"{name}.gif", save_all=True, append_images=frames[1:],
                   duration=40, loop=0, optimize=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orc", action="store_true", help="capture the ordinary seed-14 encounter")
    capture(orc=parser.parse_args().orc)
