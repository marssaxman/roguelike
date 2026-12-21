"""Versioned snapshots for local game saves and headless fixtures."""

from __future__ import annotations

import lzma
import os
from pathlib import Path
import pickle
from struct import Struct
from tempfile import NamedTemporaryFile

import numpy as np

from art_ids import FloorMaterial, SpriteId, WallMaterial
from engine import Engine
from entity import Actor
from game_map import GameMap
from game_world import GameWorld
from maze.towermap import TowerMap


SAVE_FILENAME = "savegame.sav"
SAVE_VERSION = 2
_MAGIC = b"BOBSAVE\0"
_HEADER = Struct(">8sH")
_XZ_MAGIC = b"\xfd7zXZ\0"


class SaveError(ValueError):
    """The save is incomplete, incompatible, or contains invalid game state."""


def load_game(filename: str | Path) -> Engine:
    """Read a versioned save or a compatible unversioned snapshot."""
    data = Path(filename).read_bytes()
    if data.startswith(_MAGIC) and len(data) >= _HEADER.size:
        _, version = _HEADER.unpack_from(data)
        if version not in (1, SAVE_VERSION):
            raise SaveError(f"Save version {version} is unsupported. This game uses version {SAVE_VERSION}.")
        compressed = data[_HEADER.size:]
    elif data.startswith(_XZ_MAGIC):
        compressed = data
    else:
        raise SaveError("The save header is missing or incomplete.")

    try:
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
        payload = decoder.decompress(compressed)
    except lzma.LZMAError as exc:
        raise SaveError("The compressed save is corrupt.") from exc
    if not decoder.eof or decoder.unused_data:
        raise SaveError("The compressed save is incomplete or contains trailing data.")

    try:
        return _restore(pickle.loads(payload))
    except SaveError:
        raise
    except (pickle.UnpicklingError, EOFError, ImportError, AttributeError, KeyError, TypeError, ValueError) as exc:
        raise SaveError("The saved world could not be read.") from exc


def _restore(snapshot: object) -> Engine:
    if not isinstance(snapshot, Engine):
        raise SaveError("The save does not contain a game.")
    engine = snapshot
    player = getattr(engine, "player", None)
    active = getattr(engine, "game_map", None)
    if (
        not isinstance(player, Actor) or not isinstance(active, GameMap)
        or not isinstance(getattr(engine, "rng", None), np.random.Generator)
        or getattr(player, "parent", None) is not active or not active.in_bounds(player.x, player.y)
    ):
        raise SaveError("The save is missing the player, active floor, or random state.")

    world = getattr(engine, "game_world", None)
    floors = [active]
    if world is not None:
        if (
            not isinstance(world, GameWorld) or world.engine is not engine
            or not 1 <= world.current_floor <= len(world.tower) or world.tower[world.current_floor - 1] is not active
            or not isinstance(getattr(world, "base_tower", None), TowerMap)
            or len(world.base_tower.levels) != len(world.tower)
        ):
            raise SaveError("The save has an invalid tower or current floor.")
        floors = world.tower

    for floor in floors:
        if (
            not isinstance(floor, GameMap) or floor.engine is not engine
            or (player in floor.entities) != (floor is active)
            or floor.explored.shape != floor.base_map.shape
        ):
            raise SaveError("The save contains inconsistent floor data.")
        if any(
            not isinstance(getattr(entity.appearance, "sprite", None), SpriteId) for entity in floor.entities
        ) or any(
            not isinstance(style.floor, FloorMaterial) or not isinstance(style.wall, WallMaterial)
            for style in floor.room_styles.values()
        ):
            raise SaveError("The save requires a different art catalog.")
    if world is not None and any(base is not floor.base_map for base, floor in zip(world.base_tower.levels, floors)):
        raise SaveError("The saved tower and its floors disagree.")
    engine.update_fov(record_exploration=False)
    return engine


def write_save(engine: Engine, filename: str | Path) -> None:
    """Write and verify a sibling file before atomically replacing the last save."""
    path = Path(filename)
    payload = lzma.compress(pickle.dumps(engine, protocol=pickle.HIGHEST_PROTOCOL))
    temporary = NamedTemporaryFile(
        mode="wb", dir=path.parent, prefix=f".{path.name}.", suffix=".sav", delete=False,
    )
    temporary_path = Path(temporary.name)
    try:
        with temporary:
            temporary.write(_HEADER.pack(_MAGIC, SAVE_VERSION))
            temporary.write(payload)
            temporary.flush()
            os.fsync(temporary.fileno())
        load_game(temporary_path)
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
