from __future__ import annotations

from art_ids import Facing, SpriteId
from components.base_component import BaseComponent

Tint = tuple[int, int, int]


class Appearance(BaseComponent):
    def __init__(
        self, sprite: SpriteId = SpriteId.MISSING, tint: Tint = (255, 255, 255),
    ) -> None:
        self.sprite = sprite
        self.tint = tint
        self.facing = Facing.LEFT
        self.frame = 0
        self.frame_elapsed_ms = 0.0

    def __getstate__(self) -> dict[str, object]:
        state = vars(self).copy()
        del state["frame"], state["frame_elapsed_ms"]
        return state

    def __setstate__(self, state: dict[str, object]) -> None:
        vars(self).update(state)
        self.frame = 0
        self.frame_elapsed_ms = 0.0

    def move(self, dx: int, dy: int) -> None:
        if dx < 0:
            self.facing = Facing.LEFT
        elif dx > 0:
            self.facing = Facing.RIGHT
