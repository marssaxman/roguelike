from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import tcod
from PIL import Image

import graphics
from art_ids import Facing, FloorMaterial, SpriteId, WallMaterial
from art_pack import BUNDLED, COOZ, ODDBALL, Sheet, load_sheet
from components.appearance import Appearance


class GraphicsTests(TestCase):
    def test_first_cells_match_the_bundled_art(self) -> None:
        tileset = graphics.build_console_tileset()
        for path, sprite, frame, mirrored in (
            ("Characters/Player0.png", SpriteId.PLAYER, 0, True),
            ("Characters/Player1.png", SpriteId.PLAYER, 1, True),
            ("Objects/Door0.png", SpriteId.DOOR_HORIZONTAL, 0, False),
            ("Items/Potion.png", SpriteId.POTION, 0, False),
            ("Items/Scroll.png", SpriteId.SCROLL, 0, False),
        ):
            with self.subTest(sheet=path), Image.open(f"assets/DawnLike/{path}") as sheet:
                expected = np.asarray(sheet.crop((0, 0, 16, 16)).convert("RGBA"))
                np.testing.assert_array_equal(tileset[graphics.sprite_glyph(sprite, Facing.LEFT, frame)], expected)
                if mirrored:
                    np.testing.assert_array_equal(
                        tileset[graphics.sprite_glyph(sprite, Facing.RIGHT, frame)], expected[:, ::-1],
                    )

    def test_giant_uses_both_source_frames_and_facings(self) -> None:
        tileset = graphics.build_console_tileset()
        for frame in range(2):
            with self.subTest(frame=frame), Image.open(f"assets/DawnLike/Characters/Humanoid{frame}.png") as sheet:
                expected = np.asarray(sheet.crop((0, 336, 16, 352)).convert("RGBA"))
                self.assertTrue(expected[:, :, 3].any())
                np.testing.assert_array_equal(
                    tileset[graphics.sprite_glyph(SpriteId.GIANT, Facing.LEFT, frame)], expected,
                )
                np.testing.assert_array_equal(
                    tileset[graphics.sprite_glyph(SpriteId.GIANT, Facing.RIGHT, frame)], expected[:, ::-1],
                )

    def test_frame_overrides_replace_only_available_glyphs(self) -> None:
        cp437 = tcod.tileset.CHARMAP_CP437
        cooz = load_sheet(COOZ, cp437).tiles
        oddball = load_sheet(ODDBALL, cp437)
        regular = graphics.build_console_tileset()
        self.assertFalse(np.array_equal(cooz[ord("┌")], oddball[ord("╔")]))
        np.testing.assert_array_equal(regular[ord("┌")], oddball[ord("╔")])

        del oddball.tiles[ord("╔")]

        def load_with_missing_corner(source, charmap=None):
            if source == ODDBALL:
                return oddball
            return load_sheet(source, charmap)

        with patch.object(graphics, "load_sheet", side_effect=load_with_missing_corner):
            fallback = graphics.build_console_tileset()
        np.testing.assert_array_equal(fallback[ord("┌")], cooz[ord("┌")])
        np.testing.assert_array_equal(fallback[ord("┐")], oddball[ord("╗")])

    def test_bad_sheet_dimensions_and_missing_cells_name_the_source(self) -> None:
        with self.assertRaisesRegex(ValueError, r"Potion\.png: expected a 128×96 tilesheet, found 128×80"):
            load_sheet(Sheet("DawnLike/Items/Potion.png", 8, 6))

        sheet = load_sheet(Sheet("DawnLike/Items/Potion.png", 8, 5))
        with self.assertRaisesRegex(ValueError, r"Potion\.png: missing tile 40"):
            sheet[40]

    def test_building_a_tileset_does_not_replace_the_active_one(self) -> None:
        with patch.object(graphics, "_tileset", tcod.tileset.Tileset(16, 16), create=True) as active:
            tileset = graphics.build_console_tileset()
            self.assertIs(graphics._tileset, active)
            self.assertIsNot(tileset, active)

    def test_complete_bundled_catalog_and_missing_pack_entries(self) -> None:
        self.assertEqual(set(BUNDLED.sprites), set(SpriteId))
        self.assertEqual(set(BUNDLED.floors), set(FloorMaterial))
        self.assertEqual(set(BUNDLED.walls), set(WallMaterial))
        pack = replace(BUNDLED, name="Test pack", cell_px=32, sprites={}, floors={}, walls={})
        with self.assertLogs("art_pack") as messages:
            self.assertIs(pack.sprite(SpriteId.RAT), BUNDLED.sprite(SpriteId.RAT))
            self.assertIs(pack.sprite(SpriteId.RAT), BUNDLED.sprite(SpriteId.RAT))
            self.assertIs(pack.floor(FloorMaterial.WOOD_1), BUNDLED.floor(FloorMaterial.WOOD_1))
            self.assertIs(pack.wall(WallMaterial.STRIPE_2), BUNDLED.wall(WallMaterial.STRIPE_2))
        self.assertEqual(len(messages.output), 3)
        self.assertIn("Test pack: missing art key 'actor.rat'", messages.output[0])
        self.assertEqual(pack.sprite(SpriteId.RAT).anchor_px, (8, 16))

    def test_sprite_animation_uses_catalog_timing(self) -> None:
        appearance = Appearance(SpriteId.RAT)
        frame_ms = BUNDLED.sprite(SpriteId.RAT).frame_ms
        graphics.animate(appearance, frame_ms - 1)
        self.assertEqual(appearance.frame, 0)
        graphics.animate(appearance, 1)
        self.assertEqual(appearance.frame, 1)
        graphics.animate(appearance, frame_ms)
        self.assertEqual(appearance.frame, 0)
