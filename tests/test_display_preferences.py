import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from display_preferences import DisplayPreferences, preferences_path


class DisplayPreferencesTests(TestCase):
    def setUp(self) -> None:
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.path = self.directory / "bobs-insanity" / "display.json"

    def test_xdg_configuration_directory(self) -> None:
        with patch.dict("os.environ", {"XDG_CONFIG_HOME": str(self.directory)}):
            self.assertEqual(preferences_path(), self.path)
        with patch.object(Path, "home", return_value=self.directory):
            for value in ("", "relative"):
                with self.subTest(value=value), patch.dict("os.environ", {"XDG_CONFIG_HOME": value}):
                    self.assertEqual(preferences_path(), self.directory / ".config/bobs-insanity/display.json")

    def test_missing_malformed_and_partially_invalid_preferences(self) -> None:
        self.assertEqual(DisplayPreferences.load(self.path), DisplayPreferences())
        self.path.parent.mkdir()
        for data in (b"{", b"\xff", b"null", b"[]", b"2", b"{}"):
            with self.subTest(data=data):
                self.path.write_bytes(data)
                self.assertEqual(DisplayPreferences.load(self.path), DisplayPreferences())
        for values, expected in (
            ({"map_zoom": 3, "fullscreen": False}, DisplayPreferences(2, False)),
            ({"map_zoom": 1, "fullscreen": "false"}, DisplayPreferences(1, True)),
            ({"map_zoom": True, "fullscreen": 0}, DisplayPreferences()),
            ({"map_zoom": 1.0, "fullscreen": False}, DisplayPreferences(2, False)),
            ({"fullscreen": False}, DisplayPreferences(2, False)),
            ({"map_zoom": 1}, DisplayPreferences(1, True)),
        ):
            with self.subTest(values=values):
                self.path.write_text(json.dumps(values), encoding="utf-8")
                self.assertEqual(DisplayPreferences.load(self.path), expected)
        with patch.object(Path, "read_text", side_effect=PermissionError):
            self.assertEqual(DisplayPreferences.load(self.path), DisplayPreferences())

    def test_save_round_trip_and_failed_replacement(self) -> None:
        for zoom in (1, 2):
            for fullscreen in (False, True):
                preferences = DisplayPreferences(zoom, fullscreen)
                preferences.save(self.path)
                self.assertEqual(DisplayPreferences.load(self.path), preferences)
        previous = self.path.read_bytes()
        with patch.object(Path, "replace", side_effect=PermissionError), patch("sys.stderr"):
            DisplayPreferences(1, False).save(self.path)
        self.assertEqual(self.path.read_bytes(), previous)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])
