import numpy as np
from numpy.typing import NDArray
from functools import lru_cache

import color

# Tile graphics structured type compatible with Console.tiles_rgb.
graphic_dt = np.dtype(
    [
        ("ch", np.int32),  # Unicode codepoint.
        ("fg", "3B"),  # 3 unsigned bytes, for RGB colors.
        ("bg", "3B"),
    ]
)

terrain_dt = np.dtype(
    [
        ("dark", graphic_dt),  # Graphics for when this tile is not in FOV.
        ("light", graphic_dt),  # Graphics for when the tile is in view.
    ]
)

@lru_cache(maxsize=None)
def terrain(char_id: int) -> NDArray[np.void]:
    return np.array(
        ((char_id, (95, 95, 127), color.black), (char_id, color.white, color.black)),
        dtype=terrain_dt,
    )

# Shroud represents tiles which have not yet been explored
SHROUD = np.array((ord(" "), color.white, color.black), dtype=graphic_dt)

# Map initialization value used prior to style painting
DEFAULT = np.array(
    ((ord("#"), (127, 127, 127), (50, 50, 150)), (ord("#"), color.white, (200, 180, 50))),
    dtype=terrain_dt,
)

