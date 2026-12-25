"""Regression: a `--closed-since` window compares a date-only `closed_at` by day.

A date-only stamp names a UTC calendar day, not an instant, and
`_is_date_only` states the rule for comparing one with a datetime: at day
granularity, never by promoting it to midnight UTC. The window filter used to
promote it. A relative window's threshold (`now - 24h`) falls later on its
calendar day than that day's midnight, so a card closed on the window's first
day dropped out of `goc --closed-since 24h` (the standup skill's
"closed in the last 24h" view), while `--closed-since <that day>` and
`--done --since <that day>` both listed it.

An absolute `YYYY-MM-DD` threshold is already a midnight, where the two
readings agree, so its results are pinned unchanged here, as are
`--done --since`'s. See
`.game-of-cards/deck/closed-since-window-drops-date-only-closures-from-its-first-day/`.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc.engine import (  # noqa: E402
    _closed_at_instant,
    _closed_on_or_after,
    parse_closed_since,
)

# When the bug was filed; `now - 24h` lands at 01:07:46 on 2026-12-20.
NOW = datetime(2026, 12, 21, 1, 7, 46, tzinfo=timezone.utc)


class RelativeWindowDayGranularityTest(unittest.TestCase):
    def setUp(self) -> None:
        self.threshold = parse_closed_since("24h", now=NOW)
        self.assertEqual(datetime(2026, 12, 20, 1, 7, 46, tzinfo=timezone.utc), self.threshold)

    def test_date_only_stamp_on_the_windows_first_day_is_inside(self) -> None:
        self.assertTrue(
            _closed_on_or_after("2026-12-20", self.threshold),
            "a card closed on the window's first day must not be dropped "
            "because its bare date was read as that day's midnight",
        )

    def test_date_only_stamp_as_a_date_object_compares_by_day_too(self) -> None:
        self.assertTrue(_closed_on_or_after(date(2026, 12, 20), self.threshold))
        self.assertFalse(_closed_on_or_after(date(2026, 12, 19), self.threshold))

    def test_date_only_stamp_before_the_windows_first_day_stays_out(self) -> None:
        self.assertFalse(_closed_on_or_after("2026-12-19", self.threshold))

    def test_date_only_stamp_of_today_is_inside(self) -> None:
        self.assertTrue(_closed_on_or_after("2026-12-21", self.threshold))

    def test_datetime_stamps_still_compare_as_instants(self) -> None:
        # Same calendar day as the threshold, so only the instant decides.
        self.assertFalse(_closed_on_or_after("2026-12-20T01:07:45Z", self.threshold))
        self.assertTrue(_closed_on_or_after("2026-12-20T01:07:46Z", self.threshold))
        self.assertFalse(
            _closed_on_or_after(datetime(2026, 12, 20, tzinfo=timezone.utc), self.threshold),
            "a datetime at midnight is an instant, not a day",
        )

    def test_every_relative_unit_reaches_its_first_days_date_only_closures(self) -> None:
        for window, first_day in (
            ("1h", "2026-12-21"),
            ("7d", "2026-12-14"),
            ("2w", "2026-12-07"),
        ):
            with self.subTest(window=window):
                threshold = parse_closed_since(window, now=NOW)
                self.assertEqual(first_day, threshold.date().isoformat())
                self.assertTrue(_closed_on_or_after(first_day, threshold))
                day_before = (date.fromisoformat(first_day) - timedelta(days=1)).isoformat()
                self.assertFalse(_closed_on_or_after(day_before, threshold))

    def test_threshold_day_is_read_in_utc(self) -> None:
        # 01:00 at +02:00 is 23:00 UTC the day before; date-only stamps are
        # UTC days, so that earlier day is the one the window reaches into.
        threshold = datetime(2026, 12, 21, 1, 0, tzinfo=timezone(timedelta(hours=2)))
        self.assertTrue(_closed_on_or_after("2026-12-20", threshold))
        self.assertFalse(_closed_on_or_after("2026-12-19", threshold))

    def test_missing_or_unparseable_stamp_never_passes(self) -> None:
        for value in (None, "", "not-a-date"):
            with self.subTest(value=value):
                self.assertFalse(_closed_on_or_after(value, self.threshold))


class AbsoluteThresholdUnchangedTest(unittest.TestCase):
    """At a midnight threshold, day and midnight readings must agree."""

    STAMPS = (
        "2026-12-18",
        "2026-12-19",
        "2026-12-20",
        "2026-12-21",
        "2026-12-19T23:59:59Z",
        "2026-12-20T00:00:00Z",
        "2026-12-20T12:00:00Z",
        date(2026, 12, 19),
        date(2026, 12, 20),
    )

    def test_absolute_date_keeps_its_midnight_results(self) -> None:
        threshold = parse_closed_since("2026-12-20", now=NOW)
        for value in self.STAMPS:
            with self.subTest(value=value):
                self.assertEqual(
                    _closed_at_instant(value) >= threshold,
                    _closed_on_or_after(value, threshold),
                )
        self.assertTrue(_closed_on_or_after("2026-12-20", threshold))
        self.assertFalse(_closed_on_or_after("2026-12-19", threshold))
        self.assertFalse(_closed_on_or_after("2026-12-19T23:59:59Z", threshold))


DATE_ONLY_FIRST_DAY = "date-only-on-window-first-day"
DATETIME_INSIDE = "datetime-inside-window"
DATE_ONLY_BEFORE = "date-only-before-window"


class ClosedSinceCliTest(unittest.TestCase):
    """The real CLI path, on the wall clock the window is resolved against."""

    def write_card(self, root: Path, title: str, closed_at: str) -> None:
        card_dir = root / ".game-of-cards" / "deck" / title
        card_dir.mkdir(parents=True)
        (card_dir / "README.md").write_text(
            "---\n"
            f"title: {title}\n"
            f'summary: "Fixture {title}."\n'
            "status: done\n"
            "stage: null\n"
            "contribution: low\n"
            'created: "2020-01-01T00:00:00Z"\n'
            f'closed_at: "{closed_at}"\n'
            "human_gate: none\n"
            "advances: []\n"
            "advanced_by: []\n"
            "tags: [bug]\n"
            "definition_of_done: |\n"
            "  - [x] TDD: fixture\n"
            "---\n\n"
            f"# {title}\n"
        )

    def run_goc(self, root: Path, *args: str) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["PYTHONPATH"] = str(ROOT)
        env.pop("GOC_WORKER", None)
        return subprocess.run(
            [sys.executable, "-m", "goc.cli", *args],
            cwd=root, env=env, text=True, capture_output=True, check=False,
        )

    def titles(self, root: Path, *args: str) -> list[str]:
        result = self.run_goc(root, *args, "--json", "--slim")
        self.assertEqual(0, result.returncode, msg=result.stderr)
        return sorted(c["title"] for c in json.loads(result.stdout))

    def query(self) -> tuple[str, dict[str, list[str]]]:
        """Build a deck stamped from the clock and run every form on it.

        Returns `(first_day, {form: titles})`, or retries once when UTC
        midnight passes between stamping and goc resolving its window.
        """
        for _ in range(2):
            now = datetime.now(tz=timezone.utc)
            first_day = (now - timedelta(hours=24)).date()
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                self.write_card(root, DATE_ONLY_FIRST_DAY, first_day.isoformat())
                self.write_card(
                    root, DATETIME_INSIDE,
                    (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                )
                self.write_card(
                    root, DATE_ONLY_BEFORE, (first_day - timedelta(days=1)).isoformat(),
                )
                validate = self.run_goc(root, "validate")
                self.assertEqual(0, validate.returncode, msg=validate.stdout + validate.stderr)
                results = {
                    "relative": self.titles(root, "--closed-since", "24h"),
                    "absolute": self.titles(root, "--closed-since", first_day.isoformat()),
                    "done-since": self.titles(root, "--done", "--since", first_day.isoformat()),
                }
            if (datetime.now(tz=timezone.utc) - timedelta(hours=24)).date() == first_day:
                return first_day.isoformat(), results
        self.fail("UTC midnight passed during both attempts")

    def test_every_closure_form_lists_the_windows_first_day(self) -> None:
        first_day, results = self.query()
        expected = sorted([DATE_ONLY_FIRST_DAY, DATETIME_INSIDE])
        for form, titles in results.items():
            with self.subTest(form=form, first_day=first_day):
                self.assertEqual(expected, titles)


if __name__ == "__main__":
    unittest.main()
