from unittest import TestCase
from unittest.mock import patch

import numpy as np
import tcod
from PIL import Image

import graphics


class GraphicsTests(TestCase):
    def test_first_cells_match_the_bundled_art(self) -> None:
        tileset = graphics.build_console_tileset()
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

    def test_frame_overrides_replace_only_available_glyphs(self) -> None:
        load_sheet = graphics._load_sheet
        cp437 = tcod.tileset.CHARMAP_CP437
        cooz = load_sheet("Cooz_curses_square_16x16.png", 16, 16, cp437).tiles
        oddball = load_sheet("Oddball_16x16.png", 16, 16, cp437)
        regular = graphics.build_console_tileset()
        self.assertFalse(np.array_equal(cooz[ord("┌")], oddball[ord("╔")]))
        np.testing.assert_array_equal(regular[ord("┌")], oddball[ord("╔")])

        del oddball.tiles[ord("╔")]

        def load_with_missing_corner(filename, columns, rows, charmap=None):
            if filename == "Oddball_16x16.png":
                return oddball
            return load_sheet(filename, columns, rows, charmap)

        with patch.object(graphics, "_load_sheet", side_effect=load_with_missing_corner):
            fallback = graphics.build_console_tileset()
        np.testing.assert_array_equal(fallback[ord("┌")], cooz[ord("┌")])
        np.testing.assert_array_equal(fallback[ord("┐")], oddball[ord("╗")])

    def test_bad_sheet_dimensions_and_missing_cells_name_the_source(self) -> None:
        with self.assertRaisesRegex(ValueError, r"Potion\.png: expected a 128×96 tilesheet, found 128×80"):
            graphics._load_sheet("DawnLike/Items/Potion.png", 8, 6)

        sheet = graphics._load_sheet("DawnLike/Items/Potion.png", 8, 5)
        with self.assertRaisesRegex(ValueError, r"Potion\.png: missing tile 40"):
            sheet[40]

    def test_building_a_tileset_does_not_replace_the_active_one(self) -> None:
        with patch.object(graphics, "_tileset", tcod.tileset.Tileset(16, 16), create=True) as active:
            tileset = graphics.build_console_tileset()
            self.assertIs(graphics._tileset, active)
            self.assertIsNot(tileset, active)
