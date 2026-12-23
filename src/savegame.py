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
from entity import Actor, CreatureKind
from game_map import GameMap
from furniture_movement import occupiable
from game_world import GameWorld
from maze.towermap import TowerMap


SAVE_FILENAME = "savegame.sav"
SAVE_VERSION = 3
_MAGIC = b"BOBSAVE\0"
_HEADER = Struct(">8sH")
_XZ_MAGIC = b"\xfd7zXZ\0"


class SaveError(ValueError):
    """The save is incomplete, incompatible, or contains invalid game state."""


def load_game(filename: str | Path) -> Engine:
    """Read a versioned save or a compatible unversioned snapshot."""
    data = Path(filename).read_bytes()
    version = 0
    if data.startswith(_MAGIC) and len(data) >= _HEADER.size:
        _, version = _HEADER.unpack_from(data)
        if version not in (1, 2, SAVE_VERSION):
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
        return _restore(pickle.loads(payload), version)
    except SaveError:
        raise
    except (pickle.UnpicklingError, EOFError, ImportError, AttributeError, KeyError, TypeError, ValueError) as exc:
        raise SaveError("The saved world could not be read.") from exc


def _restore(snapshot: object, version: int) -> Engine:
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
    if version < 3 and not hasattr(engine, "time"):
        _migrate_clock(engine, floors)
    _validate_clock(engine, floors)
    _migrate_hostility(engine, floors)
    engine.update_fov(record_exploration=False)
    return engine


def _migrate_hostility(engine: Engine, floors: list[GameMap]) -> None:
    """Translate legacy controllers and recover creature classifications in old saves."""
    from components.ai import ConfusedEnemy, HostileArcher, HostileEnemy, Passive
    from components.combat import RangedCombat, MeleeCombat
    from household.ai import HouseholdAI
    from household.motivation import CAT

    for floor in floors:
        for actor in floor.entities:
            if not isinstance(actor, Actor):
                continue
            old_target = vars(actor).pop("explicit_hostility", None)
            if "hostile_actors" not in vars(actor):
                actor.hostile_actors = (old_target,) if isinstance(old_target, Actor) else ()
            if "combat" in vars(actor):
                continue
            peaceful = vars(actor).pop("peaceful", False)
            actor.combat = None
            actor.hostile_to_player = False
            actor.hostile_actors = ()
            actor.creature_kind = None
            actor.hostile_kind = None
            ordinary = actor.ai
            override = None
            while isinstance(ordinary, ConfusedEnemy):
                override = ordinary
                ordinary = ordinary.previous_ai
            if isinstance(ordinary, (HostileEnemy, HostileArcher)):
                combat = RangedCombat() if isinstance(ordinary, HostileArcher) else MeleeCombat()
                if isinstance(combat, RangedCombat) and isinstance(ordinary, HostileArcher):
                    combat.readybow = ordinary.readybow
                combat.path = list(ordinary.path)
                if combat.path:
                    combat.target = engine.player
                    # The old route may end at a furniture approach. It
                    # did not record the exact last observed target tile.
                actor.combat = combat
                actor.hostile_to_player = not peaceful
                if override is None:
                    actor.ai = Passive(actor)
                else:
                    override.previous_ai = Passive(actor)
            if isinstance(ordinary, HouseholdAI) and ordinary.characteristics == CAT:
                actor.creature_kind = CreatureKind.CAT
                actor.hostile_kind = CreatureKind.RAT
            # These older records had no creature classifications; art was
            # their only persistent distinction between the two rat kinds.
            if actor.appearance.sprite is SpriteId.RAT:
                actor.creature_kind = CreatureKind.RAT
            elif actor.appearance.sprite is SpriteId.ARMORED_RAT:
                actor.creature_kind = CreatureKind.ARMORED_RAT


def _migrate_clock(engine: Engine, floors: list[GameMap]) -> None:
    """Old saves were made between rounds, with all living actors ready."""
    engine.time = 0
    engine._next_actor_id = 1
    engine.player.schedule_id = 0
    engine.player.next_ready = 0
    for floor in floors:
        floor.suspended_at = 0
        actors = [
            entity for entity in floor.entities
            if isinstance(entity, Actor) and entity is not engine.player
        ]
        for actor in sorted(actors, key=lambda actor: (actor.x, actor.y, actor.name)):
            actor.next_ready = 0
            actor.schedule_id = -1
            if actor.is_alive:
                actor.schedule_id = engine._next_actor_id
                engine._next_actor_id += 1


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
