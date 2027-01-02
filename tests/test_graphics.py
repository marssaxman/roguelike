from dataclasses import replace
from unittest import TestCase
from unittest.mock import patch

import numpy as np
from numpy.typing import NDArray
from PIL import Image
from tcod.tileset import Tileset

import graphics
from art_ids import Facing, FloorMaterial, SpriteId, WallMaterial
from art_pack import BUNDLED, COOZ, ODDBALL, Frame, Sheet, carpet_frames, load_atlas, load_font
from carpets import Rect, Rug
from components.appearance import Appearance
from map_painter import RoomStyle, paint_terrain
from test_furnishing_geometry import rectangular_floor


def _frame_pixels(frame: Frame) -> NDArray[np.uint8]:
    size = frame.sheet.cell_px
    row, col = divmod(frame.cell, frame.sheet.columns)
    atlas = load_atlas(frame.sheet)
    return atlas[row * size:(row + 1) * size, col * size:(col + 1) * size]


class GraphicsTests(TestCase):
    def test_rug_borders_and_unique_center_ornaments(self) -> None:
        for style, start in enumerate((0, 4, 8, 36, 40, 44)):
            frames = carpet_frames((Rug(Rect(2, 3, 6, 5), style),))
            center = 15 if style in (3, 5) else 13
            for y, offsets in enumerate(((0, 1, 1, 1, 2), (12, 13, center, 13, 14), (24, 25, 25, 25, 26)), 3):
                self.assertEqual([frames[x, y].cell - start for x in range(2, 7)], list(offsets))
            for even in (Rect(2, 3, 5, 5), Rect(2, 3, 6, 6)):
                frames = carpet_frames((Rug(even, style),))
                self.assertNotIn(start + 15, [f.cell for f in frames.values()])

    def test_floor_ornament_requires_a_unique_interior_center(self) -> None:
        for width, height, expected in (
            (5, 3, [(3, 2)]), (4, 3, []), (5, 4, []), (1, 5, []), (5, 1, []), (1, 1, []),
        ):
            level = rectangular_floor(width, height).build()
            for finish in (FloorMaterial.NORTH_BY_BOB, FloorMaterial.STAR_OF_BOB):
                with self.subTest(finish=finish, width=width, height=height):
                    material = BUNDLED.floor(finish)
                    terrain = paint_terrain(level, {1: RoomStyle(finish, WallMaterial.BRICK_1)})
                    ornaments = []
                    for point in level.rooms[0].tiles():
                        tile = terrain[point].base
                        if material.frame(tile.neighbors, center=tile.center) != material.frame(tile.neighbors):
                            ornaments.append(point)
                    self.assertEqual(ornaments, expected)

    def test_material_sheets_preserve_png_transparency(self) -> None:
        # Opaque orange boards and green stripes also occur in the palette.
        for material in (
            BUNDLED.floor(FloorMaterial.WOOD_2), BUNDLED.wall(WallMaterial.STRIPE_6),
            BUNDLED.floor(FloorMaterial.NORTH_BY_BOB), BUNDLED.floor(FloorMaterial.STAR_OF_BOB),
        ):
            sheet = material.sheet
            with self.subTest(sheet=sheet.filename), Image.open(f"assets/{sheet.filename}") as source:
                np.testing.assert_array_equal(load_atlas(sheet), np.asarray(source.convert("RGBA")))

    def test_first_cells_match_the_bundled_art(self) -> None:
        for path, key, index, mirrored in (
            ("Characters/Player0.png", SpriteId.PLAYER, 0, True),
            ("Characters/Player1.png", SpriteId.PLAYER, 1, True),
            ("Objects/Door0.png", SpriteId.DOOR_HORIZONTAL, 0, False),
            ("Items/Potion.png", SpriteId.POTION, 0, False),
            ("Items/Scroll.png", SpriteId.SCROLL, 0, False),
        ):
            with self.subTest(sheet=path), Image.open(f"assets/DawnLike/{path}") as sheet:
                expected = np.asarray(sheet.crop((0, 0, 16, 16)).convert("RGBA"))
                sprite = BUNDLED.sprite(key)
                np.testing.assert_array_equal(_frame_pixels(sprite.frame(index, Facing.LEFT)), expected)
                self.assertEqual(sprite.frame(index, Facing.RIGHT).flip_x, mirrored)

    def test_giant_uses_both_source_frames_and_facings(self) -> None:
        sprite = BUNDLED.sprite(SpriteId.GIANT)
        for index in range(2):
            with self.subTest(frame=index), Image.open(f"assets/DawnLike/Characters/Humanoid{index}.png") as sheet:
                expected = np.asarray(sheet.crop((0, 336, 16, 352)).convert("RGBA"))
                self.assertTrue(expected[:, :, 3].any())
                np.testing.assert_array_equal(_frame_pixels(sprite.frame(index, Facing.LEFT)), expected)
                self.assertTrue(sprite.frame(index, Facing.RIGHT).flip_x)

    def test_frame_overrides_replace_only_available_glyphs(self) -> None:
        cooz = load_font(COOZ)
        oddball = load_font(ODDBALL)
        regular = graphics.build_ui_tileset()
        self.assertFalse(np.array_equal(cooz[ord("┌")], oddball[ord("╔")]))
        np.testing.assert_array_equal(regular[ord("┌")], oddball[ord("╔")])

        del oddball[ord("╔")]

        def load_with_missing_corner(source: Sheet) -> Tileset:
            return oddball if source == ODDBALL else load_font(source)

        with patch.object(graphics, "load_font", side_effect=load_with_missing_corner):
            fallback = graphics.build_ui_tileset()
        np.testing.assert_array_equal(fallback[ord("┌")], cooz[ord("┌")])
        np.testing.assert_array_equal(fallback[ord("┐")], oddball[ord("╗")])

    def test_bad_sheet_dimensions_name_the_source(self) -> None:
        with self.assertRaisesRegex(ValueError, r"Potion\.png: expected a 128×96 tilesheet, found 128×80"):
            load_atlas(Sheet("DawnLike/Items/Potion.png", 8, 6))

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
        sprite = BUNDLED.sprite(SpriteId.RAT)
        frame_ms = sprite.frame_ms
        graphics.animate(appearance, sprite, frame_ms - 1)
        self.assertEqual(appearance.frame, 0)
        graphics.animate(appearance, sprite, 1)
        self.assertEqual(appearance.frame, 1)
        graphics.animate(appearance, sprite, frame_ms)
        self.assertEqual(appearance.frame, 0)
