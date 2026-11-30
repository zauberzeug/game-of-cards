from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine


class LoadDeckConfigNonMappingTest(unittest.TestCase):
    """`load_deck_config()` must never hand a caller a non-mapping
    config.yaml, and never read one as "no config" either.

    A bare-list or scalar `.game-of-cards/config.yaml` parses to a Python
    list/str (or fails to parse); returning it unguarded crashed every
    caller's `.get()` — `auto_commit_enabled()` on every mutating verb,
    `get_skills_source()` in `goc validate` / `goc upgrade` — after the target
    card was already mutated on disk but before the auto-commit. Coercing it
    to `{}` stopped the crash but replaced the whole file with each caller's
    defaults without a word, so the loader raises `DeckConfigError` instead,
    naming the file (card
    `unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on`).
    """

    def _load_with_config(self, text: str) -> dict:
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.yaml"
            cfg.write_text(text)
            with mock.patch.object(engine, "GAME_OF_CARDS_CONFIG_FILE", cfg), \
                    mock.patch.object(
                        engine, "LEGACY_DECK_CONFIG_FILE",
                        Path(d) / "absent.yaml"):
                return engine.load_deck_config()

    def test_bare_list_raises_naming_the_file(self):
        with self.assertRaises(engine.DeckConfigError) as ctx:
            self._load_with_config("- a\n- b\n")
        self.assertIn("config.yaml", str(ctx.exception))
        self.assertIn("parsed to a list", str(ctx.exception))

    def test_scalar_raises_naming_the_file_and_line(self):
        # yaml_lite rejects a scalar config.yaml outright; the loader names
        # the file and the parser's line instead of a raw ParseError.
        with self.assertRaises(engine.DeckConfigError) as ctx:
            self._load_with_config("just a string\n")
        self.assertIn("config.yaml: line 1:", str(ctx.exception))

    def test_valid_mapping_is_preserved(self):
        self.assertEqual(
            self._load_with_config("skills_source: vendored\n"),
            {"skills_source": "vendored"},
        )

    def test_empty_file_coerces_to_empty_dict(self):
        # An empty file sets nothing, so the defaults are what it means.
        self.assertEqual(self._load_with_config(""), {})
        self.assertEqual(self._load_with_config("# comments only\n"), {})

    def test_get_skills_source_on_non_mapping_config_raises_cleanly(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "config.yaml"
            cfg.write_text("- a\n- b\n")
            with mock.patch.object(engine, "GAME_OF_CARDS_CONFIG_FILE", cfg), \
                    mock.patch.object(
                        engine, "LEGACY_DECK_CONFIG_FILE",
                        Path(d) / "absent.yaml"):
                # Once an AttributeError ('list' has no 'get'), then a silent
                # 'auto'; now the config error the CLI reports.
                with self.assertRaises(engine.DeckConfigError):
                    engine.get_skills_source()


if __name__ == "__main__":
    unittest.main()
