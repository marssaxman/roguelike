"""Store display choices independently of the saved game."""
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile


def preferences_path() -> Path:
    """Resolve the XDG user configuration directory."""
    config_home = Path(os.environ.get("XDG_CONFIG_HOME", ""))
    if not config_home.is_absolute():
        config_home = Path.home() / ".config"
    return config_home / "bobs-insanity" / "display.json"


@dataclass
class DisplayPreferences:
    map_zoom: int = 2
    fullscreen: bool = True

    @classmethod
    def load(cls, path: Path) -> "DisplayPreferences":
        preferences = cls()
        try:
            values = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            return preferences
        if isinstance(values, dict):
            zoom = values.get("map_zoom")
            if type(zoom) is int and zoom in (1, 2):
                preferences.map_zoom = zoom
            fullscreen = values.get("fullscreen")
            if isinstance(fullscreen, bool):
                preferences.fullscreen = fullscreen
        return preferences

    def save(self, path: Path) -> None:
        """Replace the preference file atomically, even if no game is active."""
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = NamedTemporaryFile(
                mode="w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False,
            )
            temporary_path = Path(temporary.name)
            try:
                with temporary:
                    json.dump(asdict(self), temporary, indent=2)
                    temporary.write("\n")
                temporary_path.replace(path)
            finally:
                temporary_path.unlink(missing_ok=True)
        except OSError as exc:
            print(f"Failed to save display preferences: {exc}", file=sys.stderr)
