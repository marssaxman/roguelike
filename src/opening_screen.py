"""The illustrated title page for a new burglary."""
from __future__ import annotations

from collections.abc import Iterator
from textwrap import wrap
from typing import TYPE_CHECKING

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageChops, ImageEnhance, ImageOps
from tcod.event import KeyDown, KeySym
from tcod.sdl.render import Renderer, Texture

import color
from input_handlers import BaseEventHandler, CONFIRM_KEYS, MainGameEventHandler
from tower_view import render_tower

if TYPE_CHECKING:
    from engine import Engine
    from tcod.tileset import Tileset


PORTRAIT_SIZE = (1560, 1320)


def _lettering(welcome: str, prompt: str, tileset: Tileset) -> Image.Image:
    # Trim the empty edge columns so the bitmap letters fit at native size.
    cell_width, cell_height = tileset.tile_width - 2, tileset.tile_height
    columns = 22
    taunt = wrap(f"Bob: {welcome}", columns)
    prompt_row = 13 + len(taunt)
    image = Image.new("RGBA", (columns * cell_width, (prompt_row + 1) * cell_height))
    for lines, start_row, scale, fg in (
        (("Bob's House", "of Insanity"), 0, 2, color.menu_title),
        (("Steal Bob's amulet", "from the summit.", "Take his life savings", "out the front door."),
         6, 1, color.menu_text),
        (taunt, 11, 1, color.menu_text),
        ((prompt,), prompt_row, 1, color.menu_title),
    ):
        tint = Image.new("RGBA", (cell_width, cell_height), (*fg, 255))
        for row, line in enumerate(lines):
            for column, char in enumerate(line):
                pixels = tileset.get_tile(ord(char))[:, 1:-1]
                glyph = ImageChops.multiply(Image.fromarray(pixels), tint)
                if scale != 1:
                    glyph = glyph.resize((glyph.width * scale, glyph.height * scale), Image.Resampling.NEAREST)
                image.paste(glyph, (column * glyph.width, start_row * cell_height + row * glyph.height))
    return image


class OpeningScreen(BaseEventHandler):
    def __init__(self, engine: Engine, steps: Iterator[int], welcome: str, menu: BaseEventHandler,
                 background: NDArray[np.uint8]) -> None:
        self._engine = engine
        self._steps = steps
        self.loading = True
        self._enter_when_ready = False
        self._completed = 0
        self._welcome = welcome
        self._menu = menu
        self._background = Image.fromarray(background)
        self._portrait: Image.Image | None = None
        self._texture: Texture | None = None

    def advance(self) -> BaseEventHandler:
        """Do one piece of setup between frames, before any turns can run."""
        finished = next(self._steps, None)
        if finished is None:
            self.loading = False
            self.release_textures()
            if self._enter_when_ready:
                return MainGameEventHandler(self._engine)
        elif finished == 0:
            tower = self._engine.game_world.base_tower
            self._portrait = Image.fromarray(render_tower(tower, PORTRAIT_SIZE, background=None))
            self.release_textures()
        else:
            self._completed = finished
        return self

    def ev_keydown(self, event: KeyDown) -> BaseEventHandler | None:
        if event.repeat:
            return None
        if event.sym in CONFIRM_KEYS:
            if self.loading:
                self._enter_when_ready = True
                return None
            self.release_textures()
            return MainGameEventHandler(self._engine)
        if event.sym == KeySym.ESCAPE:
            self.release_textures()
            return self._menu
        return None

    def release_textures(self) -> None:
        """Release the page texture while the SDL context is still alive."""
        self._texture = None

    def draw(self, renderer: Renderer, tileset: Tileset) -> None:
        """Draw the title page in drawable pixels, including on high-DPI displays."""
        size = renderer.output_size
        if min(size) <= 0:
            return
        if self._texture is None or size != (self._texture.width, self._texture.height):
            prompt = "Building the tower..." if self.loading else "[Enter] Go in"
            page = self._compose(size, _lettering(self._welcome, prompt, tileset))
            self._texture = renderer.upload_texture(np.asarray(page))
        renderer.copy(self._texture)
        if self.loading and self._portrait is not None:
            x, y, width, height = self._bar
            renderer.draw_color = (*color.grey, 255)
            renderer.fill_rect(self._bar)
            renderer.draw_color = (*color.menu_title, 255)
            renderer.fill_rect((x, y, width * self._completed / self._engine.game_world.tower_floors, height))

    def _compose(self, size: tuple[int, int], lettering: Image.Image) -> Image.Image:
        width, height = size
        # Keep the torchlit end of the passage in view when the backdrop is cropped.
        page = ImageOps.fit(self._background, size, Image.Resampling.NEAREST, centering=(1, 0.5)).convert("RGBA")
        if width / height >= 1.3:
            page_width, page_height = 960, 512
            portrait_placement = (342, 25, 544)
            text_placement = (33, 111, lettering.width)
        else:
            page_width, page_height = 580, 820
            portrait_placement = (33, 18, 514)
            text_placement = (121, 466, 338)
            # The tighter crop brings the lit passage behind the text.
            page = ImageEnhance.Brightness(page).enhance(0.72)

        scale = min(width / page_width, height / page_height)
        left = (width - scale * page_width) / 2
        top = (height - scale * page_height) / 2
        text_sampling = Image.Resampling.BOX if text_placement[2] * scale < lettering.width else Image.Resampling.NEAREST
        for image, (x, y, draw_width), resampling in (
            (self._portrait, portrait_placement, Image.Resampling.LANCZOS),
            (lettering, text_placement, text_sampling),
        ):
            if image is None:
                continue
            draw_height = draw_width * image.height / image.width
            pixels = (max(1, round(draw_width * scale)), max(1, round(draw_height * scale)))
            origin = round(left + x * scale), round(top + y * scale)
            page.alpha_composite(image.resize(pixels, resampling), origin)
            if image is lettering:
                self._bar = origin[0], origin[1] + pixels[1] + round(6 * scale), pixels[0], max(1, round(3 * scale))
        return page.convert("RGB")
