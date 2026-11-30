"""Console-script entry point for the `goc` command.

Restores the default SIGPIPE disposition, intercepts `install` / `upgrade`
on `argv[0]` and routes them to standalone argparse parsers over
install.py, and delegates every other invocation to `engine.cli()`, which
builds the engine parser and owns the global flags including `--version`.
Registered as `goc = "goc.cli:main"` in pyproject.toml.
"""

from __future__ import annotations

import signal
import sys

from goc.engine import DeckConfigError, refuse_unreadable_config
from goc.engine import cli as engine_cli
from goc.install import (
    BRIEFING_TARGET_HELP,
    BRIEFING_TARGETS,
    INSTALL_AGENTS_HELP,
    KEEP_LOCAL_SKILLS_HELP,
    LOCAL_SKILLS_HELP,
    UPGRADE_AGENTS_HELP,
    install as _install,
    upgrade as _upgrade,
)


#: Verbs intercepted on `argv[0]` before the engine parser is built. They are
#: routed to standalone argparse parsers over install.py, so they never appear
#: in the engine's subparser registry — anything enumerating goc's full command
#: surface has to union this with that registry.
INSTALL_VERBS = ("install", "upgrade")


def main() -> None:
    """Console-script entry point."""
    # Restore default SIGPIPE disposition so `goc ... | head` exits cleanly
    # instead of leaking a `BrokenPipeError` traceback at interpreter
    # shutdown. Guarded for Windows (no SIGPIPE) and non-main threads
    # (signal.signal raises ValueError off the main thread).
    try:
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    except (AttributeError, ValueError):
        pass

    try:
        _route(sys.argv[1:])
    except DeckConfigError as exc:
        # `cli()` refuses before any engine verb runs; this catches the reads
        # outside it, `goc upgrade`'s `skills_source` lookup above all, so an
        # unreadable config.yaml is named, never a traceback.
        refuse_unreadable_config(exc)


def _route(argv: list[str]) -> None:
    """Send argv to the install verbs or the engine parser."""
    # --version / -V is registered as an argparse action on the engine
    # parser (see goc.engine._build_parser), so it works at any top-level
    # position and is listed in `goc --help`. It is handled inside
    # engine_cli below alongside every other global flag.

    # Route install / upgrade to their argparse-independent functions
    if argv and argv[0] in INSTALL_VERBS:
        sub = argv[0]
        rest = argv[1:]
        import argparse

        if sub == "install":
            p = argparse.ArgumentParser(prog="goc install",
                description="Scaffold a fresh repo with the shared GoC files and selected harnesses.")
            p.add_argument("--dry-run", action="store_true",
                help="Print planned writes; do not touch the filesystem.")
            p.add_argument("--agents", dest="agent_specs", action="append", default=[],
                metavar="AGENTS", help=INSTALL_AGENTS_HELP)
            p.add_argument("--claude", dest="claude_flag", action="store_true",
                help="Shortcut for --agents claude.")
            p.add_argument("--codex", dest="codex_flag", action="store_true",
                help="Shortcut for --agents codex.")
            p.add_argument("--local-skills", dest="local_skills", action="store_true",
                help=LOCAL_SKILLS_HELP)
            p.add_argument("--briefing-target", dest="briefing_target", default="AGENTS.md",
                choices=list(BRIEFING_TARGETS), help=BRIEFING_TARGET_HELP)
            args = p.parse_args(rest)
            _install(
                dry_run=args.dry_run,
                agent_specs=tuple(args.agent_specs),
                claude_flag=args.claude_flag,
                codex_flag=args.codex_flag,
                local_skills=args.local_skills,
                briefing_target=args.briefing_target,
            )
        else:
            p = argparse.ArgumentParser(prog="goc upgrade",
                description="Re-sync skill templates, AGENTS.md, and CLAUDE.md sections from the installed package version.")
            p.add_argument("--dry-run", action="store_true",
                help="Print planned writes; do not touch the filesystem.")
            p.add_argument("--agents", dest="agent_specs", action="append", default=[],
                metavar="AGENTS", help=UPGRADE_AGENTS_HELP)
            p.add_argument("--claude", dest="claude_flag", action="store_true",
                help="Shortcut for --agents claude.")
            p.add_argument("--codex", dest="codex_flag", action="store_true",
                help="Shortcut for --agents codex.")
            p.add_argument("--keep-local-skills", dest="keep_local_skills", action="store_true",
                help=KEEP_LOCAL_SKILLS_HELP)
            p.add_argument("--briefing-target", dest="briefing_target", default=None,
                choices=list(BRIEFING_TARGETS), help=BRIEFING_TARGET_HELP)
            args = p.parse_args(rest)
            _upgrade(
                dry_run=args.dry_run,
                agent_specs=tuple(args.agent_specs),
                claude_flag=args.claude_flag,
                codex_flag=args.codex_flag,
                keep_local_skills=args.keep_local_skills,
                briefing_target=args.briefing_target,
            )
        return

    # Everything else goes to the argparse engine
    engine_cli(argv)


if __name__ == "__main__":
    main()
