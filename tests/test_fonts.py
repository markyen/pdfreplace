from __future__ import annotations

import os
import unittest
from pathlib import Path, PureWindowsPath
from unittest import mock

from pdfreplace import fonts


class FontHelpersTest(unittest.TestCase):
    def test_candidate_font_keys_handles_subset_and_suffixes(self) -> None:
        keys = fonts.candidate_font_keys("ABCDEE+Calibri-BoldItalicMT")
        self.assertIn("calibribolditalicmt", keys)
        self.assertIn("calibri", keys)
        self.assertIn("calibribolditalic", keys)

    def test_make_font_alias_normalizes_name(self) -> None:
        self.assertEqual(fonts.make_font_alias("ABCDEE+Calibri-Bold"), "f_calibribold")

    def test_standard_font_roots_macos(self) -> None:
        with mock.patch.object(fonts.sys, "platform", "darwin"), mock.patch.object(fonts.os, "name", "posix"):
            roots = fonts.standard_font_roots()
        self.assertIn(Path("/System/Library/Fonts"), roots)
        self.assertIn(Path("/Library/Fonts"), roots)
        self.assertIn(Path.home() / "Library" / "Fonts", roots)

    def test_standard_font_roots_windows(self) -> None:
        with (
            mock.patch.object(fonts.sys, "platform", "win32"),
            mock.patch.object(fonts.os, "name", "nt"),
            mock.patch.object(fonts, "Path", PureWindowsPath),
            mock.patch.dict(os.environ, {"WINDIR": r"C:\Windows", "LOCALAPPDATA": r"C:\Users\me\AppData\Local"}, clear=True),
        ):
            roots = fonts.standard_font_roots()
        self.assertIn(PureWindowsPath(r"C:\Windows") / "Fonts", roots)
        self.assertIn(PureWindowsPath(r"C:\Users\me\AppData\Local") / "Microsoft" / "Windows" / "Fonts", roots)

    def test_standard_font_roots_linux(self) -> None:
        with (
            mock.patch.object(fonts.sys, "platform", "linux"),
            mock.patch.object(fonts.os, "name", "posix"),
            mock.patch.dict(os.environ, {"XDG_DATA_HOME": "/tmp/xdg-data"}, clear=True),
        ):
            roots = fonts.standard_font_roots()
        self.assertIn(Path("/usr/share/fonts"), roots)
        self.assertIn(Path("/usr/local/share/fonts"), roots)
        self.assertIn(Path.home() / ".fonts", roots)
        self.assertIn(Path.home() / ".local" / "share" / "fonts", roots)
        self.assertIn(Path("/tmp/xdg-data") / "fonts", roots)

    def test_font_cache_dir_uses_override(self) -> None:
        with mock.patch.dict(os.environ, {"PDFREPLACE_FONT_CACHE_DIR": "~/custom-cache"}, clear=True):
            self.assertEqual(fonts.font_cache_dir(), Path("~/custom-cache").expanduser())

    def test_cached_or_downloaded_carlito_font_returns_existing_file(self) -> None:
        cache_dir = Path("test-cache")
        existing = cache_dir / fonts.CARLITO_FONT_FILES["bold"]
        with (
            mock.patch.object(fonts, "font_cache_dir", return_value=cache_dir),
            mock.patch.object(Path, "is_file", autospec=True, side_effect=lambda self: self == existing),
        ):
            resolved = fonts.cached_or_downloaded_carlito_font("bold")
        self.assertEqual(resolved, existing)

    def test_resolve_replacement_font_prefers_base14(self) -> None:
        self.assertEqual(fonts.resolve_replacement_font("Helvetica-Bold"), ("hebo", None))

    def test_resolve_replacement_font_uses_system_index(self) -> None:
        with mock.patch.object(fonts, "load_system_font_index", return_value={"calibri": "/fonts/Calibri.ttf"}):
            self.assertEqual(
                fonts.resolve_replacement_font("Calibri"),
                ("f_calibri", "/fonts/Calibri.ttf"),
            )

    def test_resolve_replacement_font_falls_back_to_carlito(self) -> None:
        with (
            mock.patch.object(fonts, "load_system_font_index", return_value={}),
            mock.patch.object(fonts, "cached_or_downloaded_carlito_font", return_value=Path("/cache/Carlito-BoldItalic.ttf")),
        ):
            self.assertEqual(
                fonts.resolve_replacement_font("Calibri-BoldItalic"),
                ("f_carlitobolditalic", "/cache/Carlito-BoldItalic.ttf"),
            )


if __name__ == "__main__":
    unittest.main()
