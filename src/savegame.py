"""Versioned snapshots for local game saves and headless fixtures."""

from __future__ import annotations

import lzma
import os
from pathlib import Path
import pickle
from struct import Struct
from tempfile import NamedTemporaryFile

from engine import Engine


SAVE_FILENAME = "savegame.sav"
SAVE_VERSION = 8
_MAGIC = b"BOBSAVE\0"
_HEADER = Struct(">8sH")


class SaveError(ValueError):
    """The save is incomplete, incompatible, or contains invalid game state."""


def _check_header(data: bytes) -> None:
    if len(data) < _HEADER.size:
        raise SaveError("The save header is missing or incomplete.")
    if _HEADER.unpack_from(data) != (_MAGIC, SAVE_VERSION):
        raise SaveError("Incompatible save version. Start a new game.")


def clear_save(filename: str | Path) -> None:
    Path(filename).unlink(missing_ok=True)


def load_game(filename: str | Path) -> Engine:
    """Load the current snapshot and refresh visibility without exploring new tiles."""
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
        engine = pickle.loads(payload)
        if not isinstance(engine, Engine):
            raise SaveError("The save does not contain a game.")
        engine.update_fov(record_exploration=False)
        return engine
    except SaveError:
        raise
    except Exception as exc:
        raise SaveError("The saved world could not be read.") from exc


def write_save(engine: Engine, filename: str | Path) -> None:
    """Write a complete sibling file before atomically replacing the last save."""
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
        os.replace(temporary_path, path)
    finally:
        temporary_path.unlink(missing_ok=True)
