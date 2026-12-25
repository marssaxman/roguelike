
from collections.abc import Iterable, Iterator
from typing import List, Tuple

import numpy as np
from numpy.typing import NDArray

from . import offgrid
from . import basemap
from . import connect
from .towermap import TowerMap

Rectangle = tuple[int, int, int, int]
RoomGrid = NDArray[np.uint]
COARSE_FACTOR = 4
# The raster inset is one cell smaller than the map in each dimension.
TOWER_SHAPE = (49, 49)
TOWER_STORIES = 10
TOWER_BOX_SIZE = 8


def _grid_seed(rng: np.random.Generator) -> np.int64:
    return offgrid.hash64(np.int64(rng.integers(0xFFFFFFFF)))


def _coarse_grid(
    shape: Tuple[int, int],
    box_size: int | np.uint,
    seed: np.int64,
    edge: float, # range 0..0.5, controls irregularity of grid
) -> Iterator[Rectangle]:
    """
    Generate an offset grid using a fraction of the target resolution.
    This allows us to set a floor on the minimum room dimension.
    We originally meant to avoid creating rooms with width or height 1,
    because they would be completely filled by wall tiles.
    After play-testing, Malcolm decided that skinny hallways are not fun;
    now we use factor 4 so the minimum room dimension is 3 (+1 wall row).
    """
    width, height = shape
    factor = COARSE_FACTOR
    scaled_box_size = np.uint(box_size + factor - 1)
    for left, top, right, bottom in offgrid.generate(
        width=np.floor_divide(np.uint(width), factor, dtype=np.uint),
        height=np.floor_divide(np.uint(height), factor, dtype=np.uint),
        box_size=np.floor_divide(scaled_box_size, factor, dtype=np.uint),
        seed=seed,
        edge=np.double(edge),
    ):
        yield int(left) * factor, int(top) * factor, int(right) * factor, int(bottom) * factor


def _rasterize(rects: Iterable[Rectangle], grid: RoomGrid) -> None:
    # Allocate an extra row and column, which will be left empty;
    # this means we can skip the range checks when scanning 2x2 boxes.
    width = grid.shape[0]
    height = grid.shape[1]
    counter = 0
    grid[:] = 0
    for rect in rects:
        left, top, right, bottom = rect
        # Skip rects that don't lie completely within the requested area
        if left < 0 or top < 0 or right > width or bottom > height:
            continue
        # Increment the room counter and assign it to the cell region
        counter += 1
        grid[left:right, top:bottom] = counter


def _apply_grid(grid: RoomGrid, builder: basemap.Builder) -> None:
    """Generate map tiles from a raster grid containing room numbers."""
    # Each intersection of four grid cells yields one map tile, so we expect
    # that the grid's width and height are at least one greater than the
    # resulting map dimensions.
    assert grid.shape[0] > builder.shape[0]
    assert grid.shape[1] > builder.shape[1]
    # Convert the small raster once, rather than extracting four NumPy
    # scalars for every tile. Keep the original x/y visitation order.
    columns = grid.tolist()
    for x in range(builder.width):
        left, right = columns[x], columns[x+1]
        for y in range(builder.height):
            tl, tr = left[y], right[y]
            bl, br = left[y+1], right[y+1]
            if tl == tr == bl == br:
                builder.place_floor(x, y, tl)
            elif tl == tr and bl == br:
                builder.place_horz_wall(x, y, tl, bl)
            elif tl == bl and tr == br:
                builder.place_vert_wall(x, y, tl, tr)
            else:
                builder.place_pillar(x, y)


def level(
    shape: Tuple[int, int],
    box_size: int | np.uint = np.uint(8), # minimum 3
    rng: np.random.Generator = np.random.default_rng(),
) -> basemap.BaseMap:
    """Generate a basemap for a level having the specified dimensions."""
    assert box_size >= 3
    width, height = shape
    assert width >= 8 and height >= 8
    # Generate offset grid rectangles which will cover the game area.
    # We will divide the tile grid resolution, to ensure that every rect
    # has enough open area to accommodate wall tiles along its edges.
    # We will also allocate a raster grid one unit larger than the desired
    # map grid, then render into the center of this array, leaving one space
    # empty around every edge. That way we can convert each 2x2 group into
    # one map tile, overscanning the edges, to generate perimeter walls.
    grid = np.zeros((np.uint(width+1), np.uint(height+1)), dtype=np.uint)
    inset = grid[1:width, 1:height]
    grid_seed = _grid_seed(rng)
    rects = _coarse_grid(
        shape=(inset.shape[0], inset.shape[1]),
        box_size=box_size,
        seed=np.int64(grid_seed),
        edge=0.15,
    )
    assert rects
    _rasterize(rects, inset)
    builder = basemap.Builder(shape=shape)
    _apply_grid(grid, builder)
    # The grid squares have become isolated rooms, separated by walls.
    # Connect these rooms into a playable maze.
    connect.fully(builder=builder, rng=rng)
    connect.some(builder=builder, rng=rng)
    connect.corridors(builder=builder)
    return builder.build()


def _filter_rects(rects: Iterable[Rectangle], mask: RoomGrid) -> Iterator[Rectangle]:
    """Return each rect which intersects any nonzero element of the mask."""
    width = mask.shape[0]
    height = mask.shape[1]
    for left, top, right, bottom in rects:
        left = max(0, min(left, width))
        top = max(0, min(top, height))
        right = max(0, min(right, width))
        bottom = max(0, min(bottom, height))
        if right-left <= 1 or bottom-top <= 1:
            continue
        if np.any(mask[left:right, top:bottom]):
            yield left, top, right, bottom


def _make_lair_mask(grid: RoomGrid, size: int = 8) -> None:
    # The topmost floor contains the Lair of Bob, which must cover at least
    # the centermost NxN tiles of the game map.
    width = grid.shape[0]
    height = grid.shape[1]
    center_x = np.floor_divide(width, 2, dtype=np.uint)
    center_y = np.floor_divide(height, 2, dtype=np.uint)
    half_size = np.floor_divide(np.uint(size+1), 2, dtype=np.uint)
    mask_l = np.subtract(center_x, half_size, dtype=np.uint)
    mask_r = np.add(center_x, half_size, dtype=np.uint)
    mask_t = np.subtract(center_y, half_size, dtype=np.uint)
    mask_b = np.add(center_y, half_size, dtype=np.uint)
    assert mask_l >= 0 and mask_t >= 0
    assert mask_r <= width and mask_b <= height
    _rasterize([(int(mask_l), int(mask_t), int(mask_r), int(mask_b))], grid)


def tower(
    shape: Tuple[int, int],
    stories: int | np.uint, # minimum 1
    box_size: int | np.uint = np.uint(8), # minimum 3
    rng: np.random.Generator = np.random.default_rng(),
) -> TowerMap:
    assert stories > 0
    width, height = shape
    assert width >= 8 and height >= 8
    # We will generate one level after another, reusing the same raster grid,
    # using each floor's footprint as a mask for the next, to ensure that the
    # tower only grows and never leaves an upper floor unsupported.
    grid = np.zeros((np.uint(width+1), np.uint(height+1)), dtype=np.uint)
    # Keep the inset aligned to the coarse grid so clipping cannot create
    # a one-cell strip which _filter_rects would discard.
    inset_width = (width - 1) // COARSE_FACTOR * COARSE_FACTOR
    inset_height = (height - 1) // COARSE_FACTOR * COARSE_FACTOR
    inset = grid[1:1+inset_width, 1:1+inset_height]
    inset_shape = (inset.shape[0], inset.shape[1])
    mask = np.zeros_like(inset)

    # The initial mask is a centered area large enough for Lair of Bob
    # A centered four-cell mask can lie entirely within one coarse cell
    # on an odd-sized coarse grid, making a three-room summit impossible.
    lair_size = COARSE_FACTOR
    if any((dimension // COARSE_FACTOR) % 2 for dimension in inset_shape):
        lair_size += 2
    _make_lair_mask(mask, size=lair_size)
    # Lair of Bob is special: we want exactly three rooms of reasonably
    # proportional size - the antechamber, Bob's room, and the amulet room.
    # There should be exactly two doors and no corridors on this map.
    # We will set up the parameters to make this probable, then loop until
    # we get what we want.
    levels: List[basemap.BaseMap] = list()
    while not levels:
        grid_seed = _grid_seed(rng)
        # make slightly more regular rooms than normal to encourage the
        # desired layout to occur. 
        rects = _coarse_grid(
            shape=inset_shape,
            box_size=np.uint(5),
            seed=np.int64(grid_seed),
            edge=0.22,
        )
        inset[:] = 0
        _rasterize(_filter_rects(rects, mask), inset)
        builder = basemap.Builder(shape=shape)
        _apply_grid(grid, builder)
        if len(builder.room_ids()) != 3:
            continue
        if not connect.lair(builder=builder, rng=rng):
            continue
        levels.append(builder.build())

    # Generate the rest of the ziggurat.
    for level in range(1, stories):
        # Add the previous level's footprint to the mask for this level.
        mask[inset.nonzero()] = 1
        # Generate an offset grid and render it into the room grid.
        grid_seed = _grid_seed(rng)
        rects = _coarse_grid(
            shape=inset_shape,
            box_size=box_size,
            seed=np.int64(grid_seed),
            edge=0.1
        )
        # Rasterize every rectangle which overlays the required mask.
        _rasterize(_filter_rects(rects, mask), inset)
        # Build a level map from the room grid.
        builder = basemap.Builder(shape=shape)
        _apply_grid(grid, builder)
        connect.fully(builder=builder, rng=rng)
        connect.some(builder=builder, rng=rng)
        connect.corridors(builder=builder)
        levels.append(builder.build())
        connect.floors(levels[level-1], levels[level], rng)

    # We generate floors from the top down, appending each one as we create
    # it, but we want to start the game on the bottom floor and move upward.
    levels.reverse()
    exterior_door = connect.entrance(levels[0], rng)
    return TowerMap(levels, exterior_door)
