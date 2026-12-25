"""Draw an isometric portrait of a generated castle.

The trick is to treat every occupied cell as a little block of stone.
On a closed story even the rooms are solid blocks. Neighboring blocks hide
each other's sides, so all we see is the facade and patches of flat roof.
To look inside, stop at one story and make its floors lower than its walls.

Requires NumPy and Pillow >= 9.1.0. Try these from the project root:
    python src/tower_view.py --seed 42 --size 100 --output exterior.png
    python src/tower_view.py --seed 42 --size 100 --cut 6 --output sixth.png

Pass the generated TowerMap to render_tower.
"""
from __future__ import annotations

import argparse
from collections.abc import Callable, Sequence
from typing import overload

import numpy as np
from numpy.typing import NDArray
from PIL import Image, ImageDraw

from maze.basemap import BaseMap, Position, Tile
from maze.towermap import TowerMap

# Dimensions in drawing units, before fitting the whole tower to the screen.
# A tile's diamond is 2 units wide and 2 * SLOPE high. A larger slope lets
# us see more of the roofs. A taller story makes the same footprint look steeper.
SLOPE = 0.49
HEIGHT = 5
CUT_WALL = 2
CUT_FLOOR = 0.6

# Step toward lighter stone every three stories to catch the eye at the summit.
STONE = ("#e1b982", "#e7bf88", "#ebc78e", "#f5d69e")
WINDOW_SPACING = 4
WINDOW_OFFSET = 2

# Private drawing codes. Zero in either array means there's nothing to draw.
WALL, FLOOR, DOOR = 1, 2, 3
ENTRY, EXIT, EXTERIOR_DOOR = 1, 2, 3
CUT_COLORS = {WALL: "#ffe4ab", FLOOR: "#46606a", DOOR: "#db9553"}


def _prepare_floor(
    level: BaseMap, rotation: int, exterior_door: Position | None = None,
) -> tuple[NDArray[np.uint8], NDArray[np.uint8]]:
    """Rotate the map and its landmarks together, keeping the game's [x, y] order."""
    cells = np.zeros(level.tiles.shape, dtype=np.uint8)
    cells[level.tiles != Tile.VOID] = FLOOR
    cells[level.tiles == Tile.WALL] = WALL
    cells[level.tiles == Tile.DOOR] = DOOR

    marks = np.zeros_like(cells)
    if level.entry is not None:
        marks[tuple(level.entry)] = ENTRY
    if level.exit is not None:
        marks[tuple(level.exit)] = EXIT
    if exterior_door is not None:
        marks[exterior_door] = EXTERIOR_DOOR

    # A ring of empty cells lets the painter look one step past any edge.
    # Even a wall flush with the map boundary has an outside face.
    return np.pad(np.rot90(cells, rotation), 1), np.pad(np.rot90(marks, rotation), 1)


def _entrance_view(levels: Sequence[BaseMap], exterior_door: Position) -> tuple[int, float]:
    """Choose an entrance-facing view with a clear sightline into the doorway."""
    ground = levels[0]
    x, y = exterior_door
    width, height = ground.shape
    # The outside door is in a north or south wall. Both rotations in each
    # pair expose that wall, from opposite sides of the approach.
    north = y == 0 or ground.tiles[x, y - 1] == Tile.VOID
    outward = -1 if north else 1
    rotations = (2, 1) if north else (0, 3)
    steps = np.arange(1, 2 * max(width, height))
    ys = y + outward * (1 + steps // 2)
    pitches = []
    for sideways in (outward, -outward):
        # A ray from the middle of the door crosses alternating x and y
        # boundaries every half tile. Find the roofline it has to clear.
        xs = x + sideways * ((steps + 1) // 2)
        inside = (xs >= 0) & (xs < width) & (ys >= 0) & (ys < height)
        roof = HEIGHT * np.count_nonzero(
            [level.tiles[xs[inside], ys[inside]] != Tile.VOID for level in levels], axis=0
        )
        # Aim the sightline through the middle of the opening above its sill.
        pitch = np.max((roof - 1.8) / steps[inside], initial=SLOPE)
        pitches.append(float(pitch))

    best = int(np.argmin(pitches))
    return rotations[best], min(pitches[best], 1.5)


@overload
def _project(x: int, y: int, z: float, slope: float) -> tuple[int, float]: ...


@overload
def _project(
    x: NDArray[np.intp], y: NDArray[np.intp], z: float, slope: float,
) -> tuple[NDArray[np.intp], NDArray[np.float64]]: ...


def _project(
    x: int | NDArray[np.intp], y: int | NDArray[np.intp], z: float, slope: float,
) -> tuple[int | NDArray[np.intp], float | NDArray[np.float64]]:
    """Project a corner. Works on whole arrays for framing and scalars for drawing.

    Step in +x and you go right and down. Step in +y and you go left and
    down. Take both steps and the horizontal motion cancels, landing at
    the near tip of the diamond. Height lifts all four corners equally.
    """
    return x - y, (x + y) * slope - z


def _frame(
    floors: Sequence[tuple[NDArray[np.uint8], NDArray[np.uint8]]],
    cut: int | None, slope: float, width: int, height: int,
) -> tuple[float, float, float]:
    """Find one scale and origin for the entire visible stack."""
    bounds = []
    for story, (grid, _) in enumerate(floors):
        x, y = np.nonzero(grid)
        if not len(x):
            continue
        u, base = _project(x, y, story * HEIGHT, slope)
        rise = np.where(grid[x, y] == WALL, CUT_WALL, CUT_FLOOR) if story + 1 == cut else HEIGHT

        # The back corner is highest. Allow one unit on either side and
        # space below the base for the front corner.
        bounds.append((u.min() - 1, u.max() + 1, (base - rise).min(), base.max() + 2 * slope))

    if not bounds:
        raise ValueError("Empty tower")
    lefts, rights, tops, bottoms = zip(*bounds)
    left, right = min(lefts), max(rights)
    top, bottom = min(tops), max(bottoms)

    # Center the silhouette, including any eccentric wings. Leave 3% margin
    # at each end of the tighter axis. Centering floors separately would
    # move the upper stories off their foundations.
    scale = 0.94 * min(width / (right - left), height / (bottom - top))
    origin_x = (width - scale * (left + right)) / 2
    origin_y = (height - scale * (top + bottom)) / 2
    return scale, origin_x, origin_y


def _draw_face(
    draw: ImageDraw.ImageDraw, point: Callable[[float, float], tuple[int, int]],
    u: float, v: float, slope: float, side: int, rise: float,
    along_wall: int, entrance: bool, opened: bool,
) -> None:
    """Paint one tile-wide facade from the roofline down.

    (u, v) is the back corner of the block's top. The front corner is
    directly below it on screen. From there the left and right roof edges
    run uphill toward their respective side corners. A strip of wall is
    just that sloping edge copied twice at different vertical offsets.
    """
    front_y = v + 2 * slope
    side_y = v + slope

    def band(start: float, stop: float, color: str) -> None:
        # Offsets are measured DOWN from the roof, in the same units as HEIGHT.
        draw.polygon([
            point(u, front_y + start),
            point(u + side, side_y + start),
            point(u + side, side_y + stop),
            point(u, front_y + stop),
        ], color)

    # Light from the left. The change in value makes a corner visible
    # even where two walls meet without an outline.
    lit = side == -1
    band(0, rise, "#bb7951" if lit else "#805343")
    if opened:
        return  # The low cut edges would have no room for a full facade.

    # These short strips join across adjacent tiles into continuous ledges.
    band(0, 0.34, "#f4c37e" if lit else "#b98257")
    band(0.35, 0.68, "#523e39")  # Shadow under the projecting lip.
    band(rise - 0.42, rise, "#594137")  # Dark seam between stories.

    if entrance:
        # Project the arch and its stone surround onto the exposed wall.
        for inset, top, color in (
            (0.03, 0.85, "#e4b987" if lit else "#be916c"),
            (0.19, 1.24, "#161b23"),
        ):
            outline = (
                (inset, rise), (inset, top + 0.90),
                (inset + 0.15, top + 0.16), (0.5, top),
                (0.85 - inset, top + 0.16), (1 - inset, top + 0.90),
                (1 - inset, rise),
            )
            draw.polygon([
                point(u + side * along, front_y - along * slope + down)
                for along, down in outline
            ], color)
    elif along_wall % WINDOW_SPACING == WINDOW_OFFSET:
        band(1.6, 3.35, "#443437")


def render_tower(
    tower: TowerMap,
    size: tuple[int, int] = (960, 512),
    *,
    cut: int | None = None,
    rotation: int | None = None,
    samples: int = 2,
    background: tuple[int, int, int] | None = (20, 35, 49),
) -> NDArray[np.uint8]:
    """Return uint8 pixels [y, x, channel] for a (width, height) viewport.

    Leave cut unset for the exterior. Set it to 1 to open the ground floor.
    Rotation counts quarter turns. By default, bring the entrance toward us.
    Samples is the enlargement on each axis before shrinking to display size.
    Pass background=None to return RGBA pixels with a transparent backdrop.
    """
    width, height = size
    maps = tower.levels
    if not maps or min(width, height, samples) < 1:
        raise ValueError("Need maps and positive image dimensions and samples")
    if cut is not None and not 1 <= cut <= len(maps):
        raise ValueError("Invalid cut floor")
    ground = maps[0]
    shape = ground.tiles.shape
    if any(level.tiles.shape != shape for level in maps):
        raise ValueError("Floors must share one coordinate system")

    slope = SLOPE
    if rotation is None:
        rotation, slope = _entrance_view(maps, tower.exterior_door)

    # A one-based cut doubles as the number of floors to keep.
    floors = [
        _prepare_floor(level, rotation % 4, tower.exterior_door if story == 0 else None)
        for story, level in enumerate(maps[:cut])
    ]
    canvas = (width * samples, height * samples)
    scale, origin_x, origin_y = _frame(floors, cut, slope, *canvas)
    if background is None:
        image = Image.new("RGBA", canvas)
    else:
        image = Image.new("RGB", canvas, background)
    draw = ImageDraw.Draw(image)

    def point(u: float, v: float) -> tuple[int, int]:
        # Round only here, so two polygons sharing a vertex agree on its pixel.
        return round(origin_x + scale * u), round(origin_y + scale * v)

    # Painter's algorithm. Upper stories cover lower ones. Within a story,
    # increasing x and y puts both neighbors nearer the viewer later in the
    # drawing order. They paint over whatever lies behind them.
    markers = []
    for story, (grid, marks) in enumerate(floors):
        opened = story + 1 == cut
        above = floors[story + 1][0] if story + 1 < len(floors) else None
        for x, y in zip(*np.nonzero(grid)):
            x, y = int(x), int(y)
            tile = grid[x, y]
            mark = marks[x, y]
            rise: float = HEIGHT
            if opened:
                rise = CUT_WALL if tile == WALL else CUT_FLOOR
            u, base = _project(x, y, story * HEIGHT, slope)
            v = base - rise

            # On the left face y is constant, so count windows along x.
            # On the right face x is constant, so count along y. Subtract
            # the padding. Every story uses the same ruler, even across
            # setbacks. With spacing 4 and offset 2 we get bays 2, 6, 10...
            #
            # This ruler lives in the rotated image. Windows can shift on
            # rotation. For real windows, rotate the planner's chosen sites
            # and face directions with the map, just as we do for the entry.
            faces = (
                (-1, grid[x, y + 1], x - 1),
                (+1, grid[x + 1, y], y - 1),
            )
            for side, neighbor, along_wall in faces:
                # An equal-height neighbor hides the whole side. In a cutaway
                # the wall still shows above a low floor or doorway.
                exposed_wall = opened and tile == WALL and neighbor != WALL
                if neighbor and not exposed_wall:
                    continue
                entrance = mark == EXTERIOR_DOOR
                _draw_face(draw, point, u, v, slope, side, rise, along_wall, entrance, opened)

            if opened:
                color = CUT_COLORS[tile]
                if mark in (ENTRY, EXIT):
                    markers.append((*point(u, v + slope), mark))
            elif above is not None and (above[x, y + 1] or above[x - 1, y]):
                # A narrow patch of darker roof where the next story rises
                # helps separate terraces. Two neighbor tests fake the shade.
                color = "#c59868"
            else:
                color = STONE[min(story // 3, len(STONE) - 1)]

            draw.polygon([
                point(u, v),
                point(u + 1, v + slope),
                point(u, v + 2 * slope),
                point(u - 1, v + slope),
            ], color)

    # Draw these last so that a nearby wall can't hide a stair marker.
    radius = max(0.85 * scale, 4 * samples)
    for x, y, mark in markers:
        box = (x - radius, y - radius, x + radius, y + radius)
        color = "#59edce" if mark == ENTRY else "#ff8854"
        draw.ellipse(box, color, "#102029", samples)

    # At samples=2, four working pixels contribute to each output pixel's
    # area. Filtering the larger drawing softens stair steps on diagonal edges.
    return np.array(image.resize(size, Image.Resampling.LANCZOS))


if __name__ == "__main__":
    from generation_seeds import GenerationSeeds, Stream, parse_seed
    from maze.create import TOWER_SHAPE, tower

    parser = argparse.ArgumentParser(description="Draw a generated castle to PNG.")
    parser.add_argument("--size", type=int, default=100)
    parser.add_argument("--seed", type=parse_seed, default=42)
    parser.add_argument("--cut", type=int)
    parser.add_argument("--rotation", type=int)
    parser.add_argument("--output", default="tower.png")
    args = parser.parse_args()
    if args.size not in (TOWER_SHAPE[0], 50, 100):
        parser.error(f"Use {TOWER_SHAPE[0]}, 50 or 100 for this demo.")
    base_tower = tower((args.size, args.size), stories=10, rng=GenerationSeeds(args.seed).rng(Stream.GEOMETRY))
    pixels = render_tower(base_tower, (1200, 860), cut=args.cut, rotation=args.rotation)
    Image.fromarray(pixels).save(args.output)
