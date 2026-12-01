from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine


class AttestAutomatedTimeoutTest(unittest.TestCase):
    """Automated attestation checks accept a positive integer timeout.

    Existing configs keep the historical 300-second budget. Invalid values
    fail as check results before spawning a command, so a configuration typo
    cannot become either a traceback or an accidentally unbounded process.
    """

    def test_configured_timeout_is_forwarded_and_reported_on_expiry(self) -> None:
        check = {
            "name": "repository-check",
            "kind": "automated",
            "cmd": ["make", "check"],
            "timeout_seconds": 1000,
        }
        expired = subprocess.TimeoutExpired(cmd=check["cmd"], timeout=1000)

        with mock.patch.object(engine.subprocess, "run", side_effect=expired) as run:
            result = engine._run_automated_check(check)

        self.assertEqual((False, "TIMEOUT (>1000s)"), result)
        run.assert_called_once_with(
            check["cmd"],
            capture_output=True,
            text=True,
            errors="backslashreplace",
            timeout=1000,
            cwd=str(engine.REPO_ROOT),
            check=False,
        )

    def test_absent_timeout_uses_existing_300_second_default(self) -> None:
        check = {
            "name": "repository-check",
            "kind": "automated",
            "cmd": ["make", "check"],
        }
        expired = subprocess.TimeoutExpired(cmd=check["cmd"], timeout=300)

        with mock.patch.object(engine.subprocess, "run", side_effect=expired) as run:
            result = engine._run_automated_check(check)

        self.assertEqual((False, "TIMEOUT (>300s)"), result)
        self.assertEqual(300, run.call_args.kwargs["timeout"])

    def test_invalid_timeout_fails_without_spawning_command(self) -> None:
        # 2147484 and 99999999 sit between what POSIX `subprocess.run` can
        # wait (2147483 s) and `threading.TIMEOUT_MAX` (about 9.2e9 s), the
        # guard's old bound: they passed it and crashed attest mid-run.
        invalid_values = (
            True, False, "1000", 0.5, 0, -1,
            engine.MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS + 1, 2147484, 99999999, 10**300,
        )

        for value in invalid_values:
            with (
                self.subTest(timeout_seconds=value),
                mock.patch.object(engine.subprocess, "run") as run,
            ):
                passed, summary = engine._run_automated_check(
                    {
                        "name": "repository-check",
                        "kind": "automated",
                        "cmd": ["make", "check"],
                        "timeout_seconds": value,
                    }
                )

                self.assertFalse(passed)
                self.assertIn("invalid timeout_seconds", summary)
                self.assertIn("positive integer", summary)
                self.assertIn(str(engine.MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS), summary)
                run.assert_not_called()


class AttestAutomatedTimeoutBoundTest(unittest.TestCase):
    """Every timeout the guard accepts is one `subprocess.run` can take.

    The bound is what makes the guard's promise true: a value above it fails
    as a check result before anything is spawned, so it must never exceed
    what the host's subprocess wait can represent.
    """

    def test_largest_accepted_timeout_reaches_subprocess_without_raising(self) -> None:
        # Unmocked: the real wait path of this host. The overflow is monotonic
        # in the value, so the largest accepted timeout passing covers every
        # smaller one. The command exits at once, so nothing waits that long.
        passed, summary = engine._run_automated_check(
            {
                "name": "repository-check",
                "kind": "automated",
                "cmd": [sys.executable, "-I", "-c", "pass"],
                "timeout_seconds": engine.MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS,
            }
        )

        self.assertEqual((True, "OK"), (passed, summary))

    def test_bound_is_the_portable_subprocess_limit(self) -> None:
        # POSIX `poll()` takes int milliseconds; Windows thread joins allow
        # more. One bound for every host keeps a shared config portable.
        self.assertEqual(2147483, engine.MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS)

    def test_shipped_config_template_states_the_bound(self) -> None:
        template = (ROOT / "goc" / "templates" / "game_of_cards" / "config.yaml").read_text()
        stated = f"at most {engine.MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS}"

        self.assertTrue(stated in template, f"the shipped config.yaml template does not say {stated!r}")

    def test_overflow_from_subprocess_is_a_failed_check_not_a_traceback(self) -> None:
        # Backstop for a host whose subprocess wait takes less than the bound.
        check = {
            "name": "repository-check",
            "kind": "automated",
            "cmd": ["make", "check"],
            "timeout_seconds": 1000,
        }
        overflow = OverflowError("timeout is too large")

        with mock.patch.object(engine.subprocess, "run", side_effect=overflow):
            passed, summary = engine._run_automated_check(check)

        self.assertFalse(passed)
        self.assertIn("timeout_seconds 1000 is too large", summary)
        self.assertIn("timeout is too large", summary)


if __name__ == "__main__":
    unittest.main()
