from collections.abc import Iterator
from contextlib import contextmanager

import tcod


@contextmanager
def software_video() -> Iterator[None]:
    """Open a headless SDL video session for software rendering tests."""
    lib = tcod.lib
    if lib.SDL_WasInit(lib.SDL_INIT_VIDEO):
        yield
        return

    hint = b"SDL_VIDEO_DRIVER"
    previous = lib.SDL_GetHint(hint)
    previous_value = None if previous == tcod.ffi.NULL else tcod.ffi.string(previous)
    lib.SDL_SetHint(hint, b"dummy")
    try:
        if not lib.SDL_InitSubSystem(lib.SDL_INIT_VIDEO):
            raise RuntimeError(tcod.ffi.string(lib.SDL_GetError()).decode())
        try:
            yield
        finally:
            lib.SDL_QuitSubSystem(lib.SDL_INIT_VIDEO)
    finally:
        if previous_value is None:
            lib.SDL_ResetHint(hint)
        else:
            lib.SDL_SetHint(hint, previous_value)
