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
from engine import Engine, RunOutcome
from entity import Actor
from game_map import GameMap
from furniture_movement import occupiable
from game_world import GameWorld
from maze.towermap import TowerMap


SAVE_FILENAME = "savegame.sav"
SAVE_VERSION = 5
_MAGIC = b"BOBSAVE\0"
_HEADER = Struct(">8sH")


class SaveError(ValueError):
    """The save is incomplete, incompatible, or contains invalid game state."""


def _check_header(data: bytes) -> None:
    if len(data) < _HEADER.size:
        raise SaveError("The save header is missing or incomplete.")
    if _HEADER.unpack_from(data) != (_MAGIC, SAVE_VERSION):
        raise SaveError("Incompatible save version. Start a new game.")


def _check_slot(path: Path) -> None:
    """Protect incompatible files even if the player skipped Continue."""
    if path.exists():
        with path.open("rb") as existing:
            _check_header(existing.read(_HEADER.size))


def clear_save(filename: str | Path) -> None:
    path = Path(filename)
    try:
        _check_slot(path)
    except SaveError:
        return
    path.unlink(missing_ok=True)


def load_game(filename: str | Path) -> Engine:
    """Read and validate a current game snapshot."""
    data = Path(filename).read_bytes()
    _check_header(data)

    try:
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
        payload = decoder.decompress(data[_HEADER.size:])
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
    player = engine.player
    active = engine.game_map
    if (
        not isinstance(player, Actor) or not isinstance(active, GameMap)
        or not isinstance(engine.rng, np.random.Generator)
        or player.parent is not active or not active.in_bounds(player.x, player.y)
    ):
        raise SaveError("The save is missing the player, active floor, or random state.")

    world = getattr(engine, "game_world", None)
    floors = [active]
    if world is not None:
        if (
            not isinstance(world, GameWorld) or world.engine is not engine
            or not 1 <= world.current_floor <= len(world.tower) or world.tower[world.current_floor - 1] is not active
            or not isinstance(world.base_tower, TowerMap)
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
            not isinstance(entity.appearance.sprite, SpriteId) for entity in floor.entities
        ) or any(
            not isinstance(style.floor, FloorMaterial) or not isinstance(style.wall, WallMaterial)
            for style in floor.room_styles.values()
        ):
            raise SaveError("The save requires a different art catalog.")
        if any(door.parent.blocks_movement and floor.get_actor_at_location(*point) is not None
               for point, door in floor.door_at.items()):
            raise SaveError("A closed doorway is occupied.")
    if world is not None and any(base is not floor.base_map for base, floor in zip(world.base_tower.levels, floors)):
        raise SaveError("The saved tower and its floors disagree.")
    _validate_clock(engine, floors)
    engine.update_fov(record_exploration=False)
    return engine


def _validate_clock(engine: Engine, floors: list[GameMap]) -> None:
    if type(engine.time) is not int or engine.time < 0:
        raise SaveError("The saved game has an invalid simulation time.")
    if engine.outcome is RunOutcome.IN_PROGRESS and engine.player.next_ready != engine.time:
        raise SaveError("The saved game is between player decisions.")
    if type(engine._next_actor_id) is not int or engine._next_actor_id <= 0:
        raise SaveError("The saved game has an invalid actor identity counter.")
    identities: set[int] = set()
    for floor in floors:
        if type(floor.suspended_at) is not int or not 0 <= floor.suspended_at <= engine.time:
            raise SaveError("The saved floor has an invalid suspension time.")
        now = floor.clock_time
        for actor in floor.actors:
            if (
                type(actor.schedule_id) is not int or not 0 <= actor.schedule_id < engine._next_actor_id
                or actor.schedule_id in identities
                or type(actor.next_ready) is not int or actor.next_ready < now
            ):
                raise SaveError("The saved actor has an invalid schedule.")
            if not occupiable(floor, (actor.x, actor.y)):
                raise SaveError("The saved actor cannot occupy its position.")
            if type(actor.rest_ticks) is not int or actor.rest_ticks < 0:
                raise SaveError("The saved actor has invalid recovery progress.")
            identities.add(actor.schedule_id)


def write_save(engine: Engine, filename: str | Path) -> None:
    """Write and verify a sibling file before atomically replacing the last save."""
    path = Path(filename)
    _check_slot(path)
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
