from unittest import TestCase
from unittest.mock import patch

import numpy as np
from PIL import Image

import graphics
from main import load_tiles


class GraphicsTests(TestCase):
    def test_first_cells_match_the_bundled_art(self) -> None:
        with patch.object(graphics, "_tileset", create=True):
            tileset = load_tiles()
        for path, glyph, mirrored in (
            ("Characters/Player0.png", *graphics._PLAYER[0]),
            ("Characters/Player1.png", *graphics._PLAYER[1]),
            ("Objects/Door0.png", graphics.DOOR_H, None),
            ("Items/Potion.png", graphics.POTION, None),
            ("Items/Scroll.png", graphics.SCROLL, None),
        ):
            with self.subTest(sheet=path), Image.open(f"assets/DawnLike/{path}") as sheet:
                expected = np.asarray(sheet.crop((0, 0, 16, 16)).convert("RGBA"))
                np.testing.assert_array_equal(tileset[glyph], expected)
                if mirrored is not None:
                    np.testing.assert_array_equal(tileset[mirrored], expected[:, ::-1])
