"""goc engine — deck verbs, card loader/validator, and kanban-style views.

Computes filtered views over `.game-of-cards/deck/<title>/README.md`
frontmatter (legacy project-root `deck/` is supported as a fallback, with
dual-tree conflict detection). The deck is the project's card-tracking
surface — one card per work item on a kanban board.

Invoked via the `goc` console script (`goc.cli:main`), which wires this
module's parser plus the install/upgrade verbs from `goc.install`. The card
frontmatter schema is package data at `goc/schema.yaml` (`SCHEMA_FILE`
below); the methodology skills ship as templates under `goc/templates/`.
"""

from __future__ import annotations

import filecmp
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import argparse
from goc._vendor import yaml_lite as yaml

# ────────────────────────────────────────────────────────────────────────────
# Paths

PACKAGE_DIR = Path(__file__).resolve().parent  # installed package dir (goc/)


def _goc_command() -> list[str]:
    """argv that runs this same engine again, through its launcher file.

    Never through `python -m`: that puts the working directory (the consumer repo) first
    on sys.path, so its own `goc/` package or a module named after a standard one would run
    instead. See `goc/_launch.py`.
    """
    return [sys.executable, str(PACKAGE_DIR / "_launch.py")]


_DUAL_TREE_CONFLICT: bool = False
_LEGACY_ONLY: bool = False


def _linked_worktree_common_dir(cwd: Path) -> Path | None:
    """Return git's common directory if cwd is inside a linked worktree, else None.

    Signal: git rev-parse --git-common-dir differs from --git-dir when cwd is
    a linked worktree. The two are compared as resolved paths, never as
    printed: from a subdirectory of the primary working tree git prints
    --git-dir absolute and --git-common-dir relative to cwd, two spellings of
    the same directory.
    """
    try:
        r_git = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True, text=True, cwd=str(cwd), timeout=5,
        )
        r_common = subprocess.run(
            ["git", "rev-parse", "--git-common-dir"],
            capture_output=True, text=True, cwd=str(cwd), timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if r_git.returncode != 0 or r_common.returncode != 0:
        return None
    # `cwd / p` is `p` itself when git printed an absolute path.
    git_dir = (cwd / r_git.stdout.strip()).resolve()
    common_path = (cwd / r_common.stdout.strip()).resolve()
    if git_dir == common_path:
        return None  # primary working tree, not a worktree
    return common_path


def _is_bare_repository(git_dir: Path) -> bool:
    """Whether the config in `git_dir` sets `core.bare` (`git clone --bare`
    writes it). Read with `--file` so no repository discovery runs."""
    try:
        r = subprocess.run(
            ["git", "config", "--file", str(git_dir / "config"),
             "--bool", "--get", "core.bare"],
            capture_output=True, text=True, timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return False
    return r.stdout.strip() == "true"


def _primary_working_tree(common_dir: Path) -> Path | None:
    """Return the primary working tree of the repository whose git common
    directory is `common_dir`, or None when there is none to find.

    Git derives the main working tree by stripping `/.git` from the common
    directory (`git worktree list` lists it first). So the parent is the
    primary working tree only for a non-bare directory named `.git`. A bare
    clone has no primary working tree at all. That covers `repo.git`, `.bare`
    behind a `.git` gitfile, and a bare repository cloned as `.git`. A git
    directory kept apart from its checkout (`--separate-git-dir`, a submodule's
    `.git/modules/<name>`) does not sit inside its primary working tree. In
    each case the parent is a plain folder that holds no deck to share.
    """
    if common_dir.name != ".git" or _is_bare_repository(common_dir):
        return None
    return common_dir.parent


def _detect_worktree_common_root(cwd: Path) -> Path | None:
    """Return the primary working tree root if cwd is inside a linked git
    worktree of a repository that has one (`_primary_working_tree`), else None.
    """
    common_dir = _linked_worktree_common_dir(cwd)
    return None if common_dir is None else _primary_working_tree(common_dir)


class DeckConfigError(Exception):
    """A config.yaml goc reads is there but cannot be read as settings.

    The file does not parse, does not decode, or holds something other than a
    mapping. The vendored parser rejects valid YAML outside its subset, a
    leading `---` and a folded `>` scalar among it. The message names the file,
    the line where the parser gives one, and the reason. goc reports it rather
    than running on its defaults, which can reverse what the file sets:
    `auto_commit: false` would start committing, `closure_on_integration: true`
    would stop guarding `goc done`, and `goc attest` would find no checks.
    """

    def __init__(self, path: Path, reason: str):
        super().__init__(f"{path}: {reason}")
        self.path = path
        self.reason = reason


def _read_config_file(path: Path) -> dict:
    """Parse one config.yaml into its settings, or raise `DeckConfigError`.

    The one reader of the file, for `load_deck_config` and the shared-deck
    opt-in alike. An empty file, or one of comments alone, sets nothing: {}.
    """
    try:
        data = yaml.safe_load(path.read_text())
    except OSError as exc:
        raise DeckConfigError(path, f"cannot be read: {exc.strerror or exc}") from exc
    except ValueError as exc:  # yaml_lite's ParseError, UnicodeDecodeError
        raise DeckConfigError(path, str(exc)) from exc
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise DeckConfigError(
            path, f"the file parsed to a {type(data).__name__}, not to key: value settings"
        )
    return data


def _shared_deck_request(config_root: Path) -> str | None:
    """Name what asks for the shared worktree deck, or None when nothing does.

    The GOC_WORKTREE_DECK=shared env var wins without requiring the config to
    exist yet. Otherwise `workflow.worktree_deck: shared` in
    `config_root/.game-of-cards/config.yaml` does. A config there that cannot
    be read raises `DeckConfigError`: whether it asks for the shared deck is
    unknown, and either answer may pick the deck the file does not mean.
    """
    if os.environ.get("GOC_WORKTREE_DECK", "").lower() == "shared":
        return "GOC_WORKTREE_DECK=shared"
    config_path = config_root / ".game-of-cards" / "config.yaml"
    if config_path.exists():
        workflow = _read_config_file(config_path).get("workflow")
        if isinstance(workflow, dict) and workflow.get("worktree_deck") == "shared":
            return f"worktree_deck: shared in {config_path}"
    return None


def _shared_worktree_deck_root(cwd: Path) -> Path | None:
    """Return the primary working tree root when cwd is in a linked git
    worktree that opted into worktree_deck=shared, else None. The opt-in is
    read from the primary's config, which governs the deck it holds; a config
    there that cannot be read raises `DeckConfigError`."""
    common_root = _detect_worktree_common_root(cwd)
    if common_root is None:
        return None
    return common_root if _shared_deck_request(common_root) else None


def _unshareable_worktree_deck_warning(cwd: Path, deck_root: Path) -> str | None:
    """Return why the shared deck asked for from cwd is off, or None.

    That happens in a linked worktree of a repository with no primary working
    tree to share a deck from (`_primary_working_tree`), a bare clone above
    all. Shared mode then stays off, and the walk resolves the worktree's own
    deck, goc's per-worktree default. The caller asked for one shared deck, so
    the CLI says it is off. Otherwise a claim made here would stop reaching the
    other worktrees without a word. The request is the env var, or the key in
    the config the walk found (`deck_root`). With no primary there is no other
    config to read.
    """
    request = _shared_deck_request(deck_root)
    if request is None:
        return None
    common_dir = _linked_worktree_common_dir(cwd)
    if common_dir is None or _primary_working_tree(common_dir) is not None:
        return None
    if _is_bare_repository(common_dir):
        why = f"{common_dir} is a bare repository, so this layout has no primary working tree"
    else:
        why = (f"{common_dir} is not the .git directory of a working tree, so goc "
               "finds no primary working tree to read")
    return (f"{request} is ignored: shared mode reads the deck from the primary "
            f"working tree, but {why}. goc uses this worktree's own deck instead, "
            "so a claim made here reaches other worktrees only through a merge.")


def _git_toplevel(cwd: Path) -> Path | None:
    """Return the top level of the git working tree holding cwd, else None."""
    try:
        r = subprocess.run(
            ["git", "rev-parse", "--show-toplevel"],
            capture_output=True, text=True, cwd=str(cwd), timeout=5,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired):
        return None
    if r.returncode != 0 or not r.stdout.strip():
        return None
    return Path(r.stdout.strip())


def _resolve_project_roots(cwd: Path) -> tuple[Path, Path]:
    """Return `(repo_root, deck_root)` for cwd — the one derivation of both.

    `deck_root` is `_resolve_deck_root(cwd)`. `repo_root` is the project being
    managed: the root that attest checks run in, validate's parity checks
    read, and `goc install` / `goc upgrade` write. It IS `deck_root`, from cwd
    or any nested directory, except under the shared-deck worktree redirect:
    there `deck_root` is the primary tree, while the code being worked on is
    the linked worktree's own checkout, so `repo_root` is that tree's top
    level (cwd when git cannot name it). With no deck found, both are cwd.
    In a linked worktree whose primary config cannot be read, neither root is
    known, and `DeckConfigError` says why (`_shared_deck_request`).
    """
    shared_root = _shared_worktree_deck_root(cwd)
    if shared_root is not None:
        return _git_toplevel(cwd) or cwd, shared_root
    deck_root = _walk_to_deck_root(cwd)
    return deck_root, deck_root


def _resolve_deck_root(cwd: Path) -> Path:
    """Return the root for deck and config file resolution.

    When running inside a git worktree AND worktree_deck=shared is enabled
    (GOC_WORKTREE_DECK=shared env var or workflow.worktree_deck: shared in
    the common root's config.yaml), returns the primary working tree root so
    all worktrees share a single deck. A repository with no primary working
    tree (a bare clone, `_primary_working_tree`) takes the walk instead, and
    `cli()` warns that the request is ignored. Otherwise, walk from cwd towards the
    filesystem root and return the nearest ancestor that already contains a
    `.game-of-cards/` directory. The walk may climb through plain directories
    (a workspace holding several repos can own one deck above them), but it
    stops before entering a *different* git working tree — an ancestor that
    carries a `.git` entry beyond the current tree's own root. Sharing a deck
    across working trees (e.g. a linked worktree nested inside the primary
    tree) is opt-in via worktree_deck=shared, never implied by nesting.
    Falling back to cwd keeps read-only commands useful before installation;
    mutating creation commands must reject that fallback instead of silently
    scaffolding a second deck. `REPO_ROOT` is derived from this same result
    by `_resolve_project_roots`, so every root reader follows the walk too.
    The runtime hooks carry a mirror of this resolution, the shared-deck
    redirect and the walk both (`_find_project_dir`), pinned to this function
    by tests/test_project_root_from_subdirectory.py.
    """
    return _resolve_project_roots(cwd)[1]


def _walk_to_deck_root(cwd: Path) -> Path:
    """The nearest-ancestor walk of `_resolve_deck_root`, without the
    shared-deck worktree redirect."""
    own_tree_root_passed = False
    for candidate in (cwd, *cwd.parents):
        has_git = (candidate / ".git").exists()
        if own_tree_root_passed and has_git:
            # A `.git` entry above the current tree's own root marks a
            # different working tree (enclosing repo, or the primary tree
            # around a nested linked worktree). Inheriting its deck would
            # share state across trees without the worktree_deck opt-in.
            break
        if (candidate / ".game-of-cards").is_dir():
            return candidate
        if has_git:
            own_tree_root_passed = True
    return cwd


def _resolve_deck_dir(repo_root: Path) -> Path:
    """Return the deck directory for single-tree scenarios.

    Sets _DUAL_TREE_CONFLICT when both .game-of-cards/deck/ and deck/ exist
    so the CLI group can refuse before dispatching any mutating subcommand.
    Sets _LEGACY_ONLY when only deck/ exists so callers can warn.
    """
    global _DUAL_TREE_CONFLICT, _LEGACY_ONLY
    canonical = repo_root / ".game-of-cards" / "deck"
    legacy = repo_root / "deck"
    if canonical.exists() and legacy.exists():
        _DUAL_TREE_CONFLICT = True
        _LEGACY_ONLY = False
        return canonical
    _DUAL_TREE_CONFLICT = False
    if canonical.exists():
        _LEGACY_ONLY = False
        return canonical
    if legacy.exists():
        _LEGACY_ONLY = True
        return legacy
    _LEGACY_ONLY = False
    return canonical


def _import_time_project_roots(cwd: Path) -> tuple[Path, Path, DeckConfigError | None]:
    """`_resolve_project_roots` for the module-level roots, which must not raise.

    They are resolved on import, where an exception would turn every command,
    `goc --help` included, into a traceback. So when the primary's config
    cannot be read, the roots fall back to the plain walk, and the error is
    returned for `cli()`, which refuses every verb on it.
    """
    try:
        repo_root, deck_root = _resolve_project_roots(cwd)
    except DeckConfigError as exc:
        walked = _walk_to_deck_root(cwd)
        return walked, walked, exc
    return repo_root, deck_root, None


# REPO_ROOT: project being managed (consuming repo's root), derived with
# DECK_ROOT from one walk, so it names the root from any nested directory.
REPO_ROOT, DECK_ROOT, _ROOTS_CONFIG_ERROR = _import_time_project_roots(Path.cwd())
DECK_DIR = _resolve_deck_dir(DECK_ROOT)
SCHEMA_FILE = PACKAGE_DIR / "schema.yaml"
GAME_OF_CARDS_CONFIG_FILE = DECK_ROOT / ".game-of-cards" / "config.yaml"
LEGACY_DECK_CONFIG_FILE = DECK_ROOT / ".claude" / "config.yaml"

# ────────────────────────────────────────────────────────────────────────────
# Frontmatter parser — used for every card's README.md

# The `(\n+)` group captures the blank line(s) between the last frontmatter
# field and the closing `---` so that yaml_lite — not the delimiter — decides
# their fate (a `|+` keep scalar must retain its trailing blank line, while a
# bare scalar ignores it). A naive `(.*?)\n---` lets the delimiter swallow that
# newline, silently shortening a final keep block scalar on every round-trip.
FRONTMATTER_RE = re.compile(r"^---\n(.*?)(\n+)---[ \t]*(?:\n(.*))?$", re.DOTALL)


class FrontmatterError(ValueError):
    """Raised when the opening `---` is present but frontmatter is malformed.

    Distinct from the legitimate ({}, text) return path of `parse_frontmatter`,
    which signals "no frontmatter delimiters present at all" — a normal state
    for non-card files. This exception is for the corrupt-card case where the
    opener is there but the closer is missing or the YAML inside is unparseable.
    """


def parse_frontmatter(text: str) -> tuple[dict, str]:
    """Extract YAML between leading `---` markers; return (data, body).

    Three outcomes:
      - No opening `---` at line 1  → returns ({}, text) (non-frontmatter file)
      - Opening present, closing missing/unparseable → raises FrontmatterError
      - Both delimiters present, YAML valid → returns (data, body)
    """
    if not (text.startswith("---\n") or text.startswith("---\r\n")):
        return {}, text
    m = FRONTMATTER_RE.match(text)
    if not m:
        raise FrontmatterError(
            "frontmatter unterminated: opening '---' at line 1 has no "
            "matching closing '---' delimiter"
        )
    # group(2) is the blank line(s) before the closing `---`; hand them to
    # yaml_lite so a final `|+` keep scalar keeps its trailing blank line.
    # group(3) is the body (None when `---` sits at EOF with no trailing line).
    try:
        data = yaml.safe_load(m.group(1) + m.group(2))
    except ValueError as exc:
        raise FrontmatterError(
            f"YAML parse error inside frontmatter: {exc}"
        ) from exc
    if data is None:
        data = {}
    elif not isinstance(data, dict):
        raise FrontmatterError(
            "frontmatter is not a mapping: the YAML between the '---' "
            f"delimiters parsed to a {type(data).__name__}, expected key/value pairs"
        )
    return data, m.group(3) or ""


def read_card_text(readme: Path) -> str:
    """Read a card's README.md, raising FrontmatterError if its bytes do not decode.

    `UnicodeDecodeError` is a `ValueError` but not a `FrontmatterError`, so a
    bare `read_text()` let one undecodable card past every broken-card handler
    (`load_all_cards`' warn-and-skip, `validate_deck_directories`' ERROR line,
    `load_card_or_exit`'s diagnostic) and crash the whole deck view with a
    traceback naming no file. Undecodable bytes can only be rejected, never
    repaired, so they take the corrupt-card path. Which codec cards are read in
    is a separate question (`goc-crashes-on-hosts-whose-default-encoding-is-not-utf-8`).
    """
    try:
        return readme.read_text()
    except UnicodeDecodeError as exc:
        raise FrontmatterError(f"README.md is not decodable text: {exc}") from exc


# Characters that force a quoted scalar wherever in the value they appear.
# TAB is in the class because it is illegal ANYWHERE in a YAML plain scalar —
# a strict reader refuses `summary: column<TAB>separated` with "while scanning
# for the next token" — while the leading/trailing cases alone are caught by
# the `s != s.strip()` trigger below. A double-quoted scalar carries a literal
# TAB unchanged (YAML's `nb-json` admits #x9), so quoting is the whole fix.
_YAML_NEEDS_QUOTE = re.compile(r"[:#'\"\\\[\]\{\}\,`@\t]")
# YAML 1.2 §5.3 `c-indicator` — the spec's closed list of characters that carry
# syntactic meaning. Taken from the spec rather than from the shapes the
# vendored parser happens to reinterpret, because the emitter's contract is
# "output any YAML reader accepts", not "output yaml_lite survives": the parser
# round-trips `!tag`, `%dir`, `- item`, `? key`, `|pipe` and `>fold` faithfully
# while strict YAML refuses all six, so a trigger derived from parser behaviour
# alone stays silent on every one of them. The correct oracle is the union of
# strict-YAML legality and the parser's coercions — see the card
# `goc-writes-card-summaries-a-standard-yaml-reader-cannot-parse`.
_YAML_INDICATORS = frozenset("-?:,[]{}#&*!|>'\"%@`")
# `-`, `?` and `:` are indicators only when followed by whitespace or standing
# alone: `-v` and `?query` are ordinary plain scalars, while `- v` is a sequence
# entry, `? v` an explicit key, and a bare `-` an empty sequence entry. This
# exemption holds in BLOCK context, which is where every caller but two puts a
# scalar; inside a flow collection `?` binds unconditionally — see
# `_YAML_FLOW_HAZARDS`.
_YAML_SPACE_BOUND_INDICATORS = frozenset("-?:")
# Every other indicator is illegal at position 0 whatever follows it. Several
# members are already caught anywhere by `_YAML_NEEDS_QUOTE`; the set stays
# spec-complete rather than minimized so it can serve as the single definition
# of "cannot open a plain scalar" for `scripts/check_card_frontmatter_yaml.py`,
# which imports it instead of restating it.
_YAML_INDICATOR_FIRST = _YAML_INDICATORS - _YAML_SPACE_BOUND_INDICATORS
# Whole-value tokens the parser interprets as block/folded scalar indicators.
# Covers both bare-indicator forms (`|`, `|-`, `>+`) and the explicit-indent
# forms the vendored parser's `_BLOCK_INDICATOR_RE` / `_FOLDED_INDICATOR_RE`
# accept (`|2`, `|3`, `|10`, `|2-`, `|2+`, and the folded peers `>2`, `>10`,
# `>2-`, `>2+`). Both branches carry `\d*` so the explicit-indent digit run is
# recognized on the folded side too — the parser's folded recognizer accepts
# it, so an unquoted `>2` would crash on re-parse. Coupled by shape to
# `yaml._BLOCK_INDICATOR_RE` / `yaml._FOLDED_INDICATOR_RE` so the emitter's
# quote-trigger cannot drift from the parser's recognizers.
_YAML_BLOCK_HEADER_RE = re.compile(r"^(?:\|\d*[-+]?|>\d*[-+]?)$")
# YAML 1.2 §7.4 `c-flow-indicator` plus the flow-context key indicator: inside
# a flow collection (`[a, b]`, `{who: a, where: b}`) a plain scalar may contain
# none of these *anywhere*, not merely at position 0. `,[]{}` are already
# quoted anywhere by `_YAML_NEEDS_QUOTE`, so the set adds exactly one character
# — `?`, which `_YAML_SPACE_BOUND_INDICATORS` exempts because in block context
# it binds only when space-bound. The set stays spec-complete rather than
# minimized to `{"?"}` so it reads as "the flow-context rule" and survives any
# future narrowing of `_YAML_NEEDS_QUOTE`.
_YAML_FLOW_HAZARDS = frozenset(",[]{}?")


def _contains_line_break(s: str) -> bool:
    """True when `s` holds any character str.splitlines() treats as a line
    boundary (LF plus CR, VT, FF, FS, GS, RS, NEL, U+2028, U+2029).

    The vendored parser splits the document with str.splitlines()
    (`yaml_lite._Parser(text.splitlines())`), so any such character — not just
    LF — breaks a scalar on re-parse, truncating its value and dropping every
    frontmatter field below it. Deriving the predicate from str.splitlines()
    itself is what keeps the emitter's line-break guard from drifting from the
    parser's line-splitting: a hand-maintained character list near the `"\\n"`
    check would inevitably miss the other nine. `"".join(s.splitlines())` drops
    exactly the break characters and nothing else, so it differs from `s` iff
    `s` contains at least one.
    """
    return "".join(s.splitlines()) != s


def _opens_with_yaml_indicator(s: str) -> bool:
    """True when `s`'s first character bars it from being a YAML plain scalar.

    Derived from `_YAML_INDICATORS`, the spec's closed indicator list, so a
    shape nobody has reported yet is already covered — the per-shape drift this
    predicate replaces is catalogued on
    `frontmatter-emitter-quote-trigger-reenumerates-parser-shapes-and-keeps-drifting`.
    The three space-bound indicators bind only when the value is exactly the
    indicator or the indicator is followed by a space or TAB (YAML's `s-white`);
    a line break cannot reach here, `_contains_line_break` refuses it first.
    """
    if not s:
        return False
    if s[0] in _YAML_INDICATOR_FIRST:
        return True
    return s[0] in _YAML_SPACE_BOUND_INDICATORS and s[1:2] in ("", " ", "\t")


def _parser_coerces_scalar(s: str) -> bool:
    """True when the vendored parser would coerce bare scalar `s` to a
    non-string (int / None / bool).

    Derived by reference from the parser's own recognizers
    (`yaml._INT_RE`, `yaml._NULL_SET`, `yaml._TRUE_SET`, `yaml._FALSE_SET`)
    plus its empty-string branch (`if not text` in `_parse_scalar`)
    so the emitter's quote-trigger and the parser's coercion cannot drift.
    `_DATE_RE` is intentionally excluded: the parser returns date-shaped
    scalars as the original string, so they round-trip bare unchanged.
    """
    return (
        s == ""
        or s in yaml._NULL_SET
        or s in yaml._TRUE_SET
        or s in yaml._FALSE_SET
        or bool(yaml._INT_RE.match(s))
    )


def _yaml_inline(value, *, flow: bool = False) -> str:
    """Render a scalar/list as inline YAML for flat-frontmatter use.

    Multi-line strings are NOT supported here — emit_frontmatter detects
    them and uses literal-block style (`|-`) instead.

    `flow=True` says the rendered scalar is spliced into a YAML *flow*
    collection rather than written as a block mapping value. Flow context
    admits a strictly narrower plain scalar, so the quote trigger widens by
    `_YAML_FLOW_HAZARDS`. Two call sites enter one: the list branch below
    (which emits `[a, b]`) sets it on its own recursion, and `_emit_worker`
    sets it for the `{who: …, where: …}` mapping. Callers writing an ordinary
    block value must leave it False — widening unconditionally would quote
    every `?`-bearing summary in a deck for no reason.
    """
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        # The rendered form IS a flow sequence, so its elements are in flow
        # context whatever context the list itself sits in.
        return (
            "[]" if not value
            else "[" + ", ".join(_yaml_inline(v, flow=True) for v in value) + "]"
        )
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        # The vendored parser has no float recognizer (only `_INT_RE`), so a
        # bare float would read back as a string — silent type-loss. No card
        # frontmatter field is a float, so refuse at the boundary rather than
        # advertise a type that cannot round-trip.
        raise FrontmatterError(
            f"float frontmatter values are not supported (got {value!r}); "
            "store the value as a string or int."
        )
    s = str(value)
    if _contains_line_break(s):
        # The inline emitter has no double-quoted escape for line breaks that
        # round-trips through the vendored parser, and emitting bare destroys
        # every frontmatter field below this one (the parser splits the scalar
        # on the break via str.splitlines(), so the trailing lines are read as
        # top-level non-key text and end the mapping early). LF-delimited text
        # must route through `emit_frontmatter`, which detects it and uses
        # literal-block style (`|-`) — see the docstring above. Other line
        # breaks (CR, VT, FF, FS, GS, RS, NEL, U+2028, U+2029) cannot round-trip
        # at all — literal-block style would silently rewrite them to LF and the
        # parser has no escape that decodes them — so they are refused outright,
        # the same boundary posture as the float branch above.
        raise FrontmatterError(
            "frontmatter scalar contains a line-break character the vendored "
            "parser splits on (str.splitlines breaks on LF plus CR/VT/FF/FS/GS/"
            "RS/NEL/U+2028/U+2029); emitting it bare would truncate the value "
            "and drop every field below it. Route LF-delimited text through "
            "emit_frontmatter (block-scalar `|-`); other line breaks are "
            "unsupported."
        )
    # The quote trigger is the UNION of two oracles, because either one alone
    # leaves real defects standing. Strict-YAML legality (the first two
    # clauses) covers shapes the vendored parser reads back faithfully but no
    # other YAML reader accepts — `goc install` promises consumers each card is
    # "a plain Markdown file with YAML frontmatter". Parser reinterpretation
    # (the last three) covers shapes that are legal YAML yet come back from
    # `yaml_lite` as a different value, or crash it. The `|`/`>` heads of
    # `_YAML_BLOCK_HEADER_RE` are now subsumed by the indicator set; the clause
    # stays as the parser side of the union, so narrowing either half alone
    # still leaves a bare block header quoted.
    if (
        _YAML_NEEDS_QUOTE.search(s)
        or _opens_with_yaml_indicator(s)
        or _parser_coerces_scalar(s)
        or bool(_YAML_BLOCK_HEADER_RE.match(s))
        or s != s.strip()
        or (flow and not _YAML_FLOW_HAZARDS.isdisjoint(s))
    ):
        # Escape \ and " for safe inclusion in "..." YAML scalar.
        escaped = s.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    return s


def _emit_block_field(key: str, value: str, *, indicator: str) -> list[str]:
    """Render a multi-line string field with literal-block style (`|` or `|-`).

    Content lines get a fixed 2-space prefix. The parser infers the block
    indent from the first content line, so a content line whose own text begins
    with whitespace would otherwise corrupt the round-trip: the inflated first
    line either raises (a later, less-indented line is judged ambiguous) or
    silently folds a shared leading indent into the block indent. We therefore
    emit an explicit indentation indicator (`|2` / `|2-`) — which pins the block
    indent to the 2-space prefix regardless of the content's own leading
    whitespace — in either of two cases: the first non-blank content line begins
    with whitespace, OR a whitespace-only (but non-empty) line precedes the first
    non-blank line. The latter line would otherwise be collapsed to "" by the
    parser, which treats any blank-after-rstrip line as a structural blank while
    the block indent is still unknown (`block_indent is None`).
    """
    raw = value or ""
    if indicator.endswith("+"):
        # Keep chomp (`|+`): preserve every trailing blank line. The parser
        # reads a keep block back as "\n".join(chunks) + "\n", so the content
        # lines to emit are exactly `raw` minus its single final newline —
        # rstrip()ing here would discard the very blank lines keep exists to
        # preserve.
        text = raw[:-1] if raw.endswith("\n") else raw
        lines = text.split("\n")
    else:
        # Clip (`|`) and strip (`|-`) both drop trailing blank lines.
        text = raw.rstrip("\n")
        lines = text.splitlines()
    first_idx = next((i for i, ln in enumerate(lines) if ln.strip()), len(lines))
    first_content = lines[first_idx] if first_idx < len(lines) else ""
    if first_content[:1].isspace() or any(
        ln and not ln.strip() for ln in lines[:first_idx]
    ):
        indicator = f"{indicator[0]}2{indicator[1:]}"
    out = [f"{key}: {indicator}"]
    for ln in lines:
        out.append(f"  {ln}" if ln else "")
    return out


_BLOCK_LIST_FIELDS = frozenset({"advances", "advanced_by", "supersedes", "superseded_by"})


def _emit_worker(value) -> str:
    """Emit the `worker` field value as inline YAML.

    Flat string (`worker: gpu-rig`) when only `who` is set; inline mapping
    (`worker: {who: gpu-rig, where: feature/foo}`) when both are set.

    The mapping branch is a YAML *flow* collection, so both members render with
    `flow=True`: a plain scalar there may not carry `,[]{}` or `?` anywhere.
    The flat branch is an ordinary block mapping value and must NOT set it —
    `worker: who?knows` is legal and quoting it would churn every such card.
    """
    if value is None:
        return "null"
    if isinstance(value, str):
        return _yaml_inline(value)
    if isinstance(value, dict):
        who = value.get("who", "")
        where = value.get("where")
        if where:
            return (
                f"{{who: {_yaml_inline(who, flow=True)}, "
                f"where: {_yaml_inline(where, flow=True)}}}"
            )
        return _yaml_inline(who)
    return _yaml_inline(str(value))


def emit_frontmatter(fm: dict, *, body: str = "") -> str:
    """Render frontmatter as flat YAML matching the schema's example format.

    `definition_of_done` always uses `|` block style. Every member of
    `_BLOCK_LIST_FIELDS` — the four bidirectional-edge fields `advances`,
    `advanced_by`, `supersedes`, and `superseded_by` — uses block-style lists
    (one `- item` per line) when non-empty; empty lists still render as `[]`.
    `worker` emits as a flat string when only `who` is set, or an inline
    mapping when `where` is also set. Other multi-line strings pick their block
    chomp indicator three ways from the value's trailing-newline state so the
    emit->parse round-trip is faithful: `|+` (keep) when the value ends in a
    blank line (`\\n\\n`), `|` (clip) when it ends in a single newline, and
    `|-` (strip) when it ends in neither.
    Single-line strings are rendered inline.
    """
    lines = ["---"]
    for key, value in fm.items():
        if key == "definition_of_done":
            dod = value or ""
            if isinstance(dod, str) and _contains_line_break(dod.replace("\n", "")):
                # DoD always uses literal-block style, which round-trips only
                # LF: _emit_block_field splits on str.splitlines() and the
                # parser rejoins with LF, so a non-LF break (CR/VT/FF/...)
                # would be silently rewritten to LF — fabricating or
                # destroying a `- [ ]` checkbox and thus the closure count.
                # Refuse it at the boundary via the shared message, the same
                # posture every other multi-line field already takes.
                _yaml_inline(dod)
            lines.extend(_emit_block_field(key, dod, indicator="|"))
            continue
        if key in _BLOCK_LIST_FIELDS and isinstance(value, list) and value:
            lines.append(f"{key}:")
            for item in value:
                lines.append(f"  - {_yaml_inline(item)}")
            continue
        if key == "worker":
            lines.append(f"{key}: {_emit_worker(value)}")
            continue
        if (
            isinstance(value, str)
            and "\n" in value
            and not _contains_line_break(value.replace("\n", ""))
        ):
            # Literal-block style faithfully round-trips ONLY LF line breaks:
            # _emit_block_field splits on str.splitlines() and the parser reads
            # the lines back joined with LF, so any *other* break character
            # (CR/VT/FF/...) would be silently rewritten to LF. A value carrying
            # such a character therefore falls through to `_yaml_inline` below,
            # which refuses it at the boundary rather than corrupting it here.
            #
            # Pick the chomp indicator from the value's own trailing-newline
            # state so the emit->parse round-trip is faithful. The parser reads
            # a keep block (`|+`) back with every trailing blank line intact, a
            # clip block (`|`) back with exactly one trailing newline, and a
            # strip block (`|-`) back with none. The three-way choice is
            # required: hard-coding `|-` silently dropped a trailing newline,
            # and the two-way `|`/`|-` choice silently dropped a *trailing
            # blank line* (a value ending in `\n\n` clipped down to one `\n`)
            # on every re-emit of such a field — e.g. a multi-line `summary`.
            if value.endswith("\n\n"):
                indicator = "|+"
            elif value.endswith("\n"):
                indicator = "|"
            else:
                indicator = "|-"
            lines.extend(_emit_block_field(key, value, indicator=indicator))
            continue
        lines.append(f"{key}: {_yaml_inline(value)}")
    lines.append("---")
    out = "\n".join(lines) + "\n"
    if body:
        out += body if body.startswith("\n") else "\n" + body
    return out


def mutate_frontmatter_field(text: str, field_name: str, new_value: str) -> str:
    """Line-anchored regex replacement of `field: <whatever>`.

    Handles both single-line fields (`field: value`) and block-style fields
    (`field:\n  - item`). Avoids YAML round-trip (which reorders keys).
    """
    m = FRONTMATTER_RE.match(text)
    if not m:
        raise ValueError("no frontmatter found")
    fm_text = m.group(1)
    # group(2) is the blank-line run before the closing `---` (a final `|+`
    # keep scalar's trailing blank line lives here); group(3) is the body.
    # Re-emit the blank run between the frontmatter and `---` so the keep
    # scalar round-trips. For the common single-newline separator this is
    # byte-identical to the prior two-group behavior.
    trailing = m.group(2)
    body = m.group(3) or ""
    # Match the field header and any block continuation that belongs to it.
    # A continuation only opens with an indented line directly after the
    # header, so a flat scalar (`status: x`) followed by a blank line keeps
    # the match on the header alone. Once inside the block, an internal blank
    # line is absorbed only when a further indented line follows it — so a
    # blank line preceding the next top-level `key:` line ends the match
    # instead of swallowing the structural separator (or the line after it).
    pattern = re.compile(
        rf"^{re.escape(field_name)}:[ \t]*[^\n]*"
        rf"(?:\n[ \t]+[^\n]*(?:\n[ \t]+[^\n]*|\n(?=\n*[ \t]))*)?",
        re.MULTILINE,
    )
    if not pattern.search(fm_text):
        # Field absent — append at the end of the frontmatter block.
        fm_text = fm_text.rstrip() + f"\n{field_name}: {new_value}"
    else:
        fm_text = pattern.sub(lambda _: f"{field_name}: {new_value}", fm_text, count=1)
    return f"---\n{fm_text}{trailing}---\n{body}"


def remove_frontmatter_field(text: str, field_name: str) -> str:
    """Line-anchored removal of `field: <whatever>` (and any block continuation).

    Inverse of `mutate_frontmatter_field`: drops the field's line(s) entirely
    rather than rewriting the value, so an optional flag returns to its absent
    (default) state without leaving `field: false` noise behind. No-op if the
    field is absent. Avoids a YAML round-trip (which would reorder keys), matching
    the sibling mutator's contract."""
    m = FRONTMATTER_RE.match(text)
    if not m:
        raise ValueError("no frontmatter found")
    fm_text = m.group(1)
    trailing = m.group(2)
    body = m.group(3) or ""
    pattern = re.compile(
        rf"^{re.escape(field_name)}:[ \t]*[^\n]*"
        rf"(?:\n[ \t]+[^\n]*(?:\n[ \t]+[^\n]*|\n(?=\n*[ \t]))*)?"
        rf"\n?",
        re.MULTILINE,
    )
    fm_text = pattern.sub("", fm_text, count=1)
    return f"---\n{fm_text}{trailing}---\n{body}"


DECISION_REQUIRED_RE = re.compile(
    r"^## Decision required[^\n]*\n(.*?)(?=^## |\Z)",
    re.MULTILINE | re.DOTALL,
)


def extract_decision_required_section(body: str) -> str | None:
    """Return the body of the `## Decision required` section, or None if absent."""
    m = DECISION_REQUIRED_RE.search(body)
    return m.group(1).strip() if m else None


# A *resolved* `## Decision` block, as opposed to a pending `## Decision
# required` section. Two shipped forms count as resolved: the bare
# `## Decision` heading `goc decide` writes, and the `## Decision
# (rubric-derived)` heading `Skill(create-card)` pre-writes when the project
# rubric resolves a gate-`none` card. The optional `(…)` qualifier admits the
# rubric-derived form (and any future parenthetical variant); the pending
# `## Decision required` section is still excluded because its heading carries a
# bare word, not a parenthetical, before the newline.
RESOLVED_DECISION_RE = re.compile(
    r"^## Decision(?: \([^)\n]*\))?[ \t]*\n(.*?)(?=^## |\Z)",
    re.MULTILINE | re.DOTALL,
)


def extract_resolved_decision_text(body: str) -> str | None:
    """Return the text of a resolved `## Decision` block, or None if absent."""
    m = RESOLVED_DECISION_RE.search(body)
    return m.group(1).strip() if m else None


# Re-scope / reversal language in a recorded decision. When `goc decide`'s
# `--decision` matches this, the decision is overturning or re-framing a
# verdict the card already states elsewhere (summary, body banner, DoD,
# neighbor references) — surfaces `goc decide` does NOT auto-update. Drives
# both the decide-time reconciliation reminder and the advisory validator
# `validate_decision_verdict_coherence`. See
# goc-decide-leaves-stale-verdict-content-when-recording-a-rescope.
# "no longer" counts only before a verdict word ("the refutation no longer
# holds") and "instead of" not at all: both are everyday words in decisions
# that reverse nothing ("_cmd_decide no longer refuses terminal cards"). Read
# it through `rescope_marker`, which also skips a match that only names
# something (`superseded_by`, a card slug).
RESCOPE_MARKERS_RE = re.compile(
    r"\b(?:re-?scop\w*|supersed\w*|revers\w*|overturn\w*|"
    r"no\s+longer\s+(?:holds?|stands?|true|valid|correct|refuted|disproved|"
    r"disproven|unviable)|was wrong|now\s+viable|actually\s+viable)\b",
    re.IGNORECASE,
)

# Strong negative-verdict tokens. A summary or body banner carrying one of
# these alongside a re-scope/reversal decision is the self-contradiction we
# flag (a "REFUTED" summary over a "viable" decision). Bare "viable" is
# deliberately absent — only the negated forms count as a negative verdict.
# Read it through `negative_verdict`: `disproved` is also a status name, and a
# summary that names the status ("the card flips to `disproved`") states no
# verdict.
NEGATIVE_VERDICT_RE = re.compile(
    r"\b(?:refuted|disproved|disproven|unviable|not viable|do not pursue|"
    r"don't pursue|does\s+not\s+(?:work|converge)|doesn't\s+(?:work|converge)|"
    r"won't\s+work|will\s+not\s+work)\b",
    re.IGNORECASE,
)

# A token either list matches asserts nothing when it only *names* something.
# `disproved` and `superseded` are statuses a card holds, so a summary listing
# the terminal statuses (`done`/`disproved`/`superseded`) under a decision that
# says "no longer" fired the coherence check on five coherent cards on
# 2026-10-22 — and the decisions were reworded just to quiet it
# (verdict-coherence-check-mistakes-the-disproved-status-name-for-a-negative-verdict).
# `_names_rather_than_asserts` skips a match on two tiers:
#   - code or an identifier, for any token: inside an inline `code` span,
#     joined by an underscore (`superseded_by`), or one part of a hyphenated
#     run of three or more parts (a card slug);
#   - a status name used as a name, for a token equal to a status value: in a
#     list with another status ("done/disproved/superseded", "disproved or
#     superseded"), after a status cue ("status", "flips to", "as", "mark
#     this"), or qualifying a card or a piece of the status machinery
#     ("disproved cards", "the card is disproved", "the superseded gate").
# A verdict that happens to use a status word ("Verdict: DISPROVED",
# "Disproved 2026-06-24.") matches none of these and still counts.
_STATUS_LIST_BEFORE_RE = re.compile(
    r"\b(\w+)[\s`'\"*]*(?:[/|,&]|\bor\b|\band\b)[\s`'\"*({\[]*$", re.IGNORECASE
)
_STATUS_LIST_AFTER_RE = re.compile(
    r"[\s`'\"*)}\]]*(?:[/|,&]|\bor\b|\band\b)[\s`'\"*]*(\w+)", re.IGNORECASE
)
_STATUS_CUE_BEFORE_RE = re.compile(
    r"(?:\bstatus\s*[:=]?|\bgoc\s+status\s+\S+|\b(?:to|as)|"
    r"\bmark(?:s|ed|ing)?(?:\s+(?:it|this|that|the\s+card))?)[\s`'\"*]*$",
    re.IGNORECASE,
)
_CARD_BEFORE_RE = re.compile(
    r"\bcards?\s+(?:is|are|was|were|be|been|gets?|got|becomes?|became)[\s`'\"*]*$",
    re.IGNORECASE,
)
_STATUS_NOUN_AFTER_RE = re.compile(
    r"[\s`'\"*]*(?:cards?|status(?:es)?|gates?|columns?|transitions?|flips?)\b",
    re.IGNORECASE,
)


def _names_rather_than_asserts(text: str, m: re.Match[str]) -> bool:
    """Whether match `m` in `text` only names a code token, an identifier, or
    a status — see the comment above `_STATUS_LIST_BEFORE_RE`."""
    start, end = m.span()
    if text.count("`", 0, start) % 2:
        return True
    while start > 0 and (text[start - 1].isalnum() or text[start - 1] in "-_"):
        start -= 1
    while end < len(text) and (text[end].isalnum() or text[end] in "-_"):
        end += 1
    word = text[start:end]
    if "_" in word or word.count("-") >= 2:
        return True
    if m.group(0).lower() not in STATUS_VALUES:
        return False
    before, after = text[: m.start()], text[m.end():]
    for neighbor in (_STATUS_LIST_BEFORE_RE.search(before), _STATUS_LIST_AFTER_RE.match(after)):
        if neighbor and neighbor.group(1).lower() in STATUS_VALUES:
            return True
    return bool(
        _STATUS_CUE_BEFORE_RE.search(before)
        or _CARD_BEFORE_RE.search(before)
        or _STATUS_NOUN_AFTER_RE.match(after)
    )


def _asserted(pattern: re.Pattern[str], text: str) -> re.Match[str] | None:
    """First match of `pattern` in `text` that asserts rather than names."""
    return next(
        (m for m in pattern.finditer(text) if not _names_rather_than_asserts(text, m)),
        None,
    )


def negative_verdict(text: str) -> re.Match[str] | None:
    """The first negative verdict `text` states — `NEGATIVE_VERDICT_RE` minus
    status names, code and identifiers."""
    return _asserted(NEGATIVE_VERDICT_RE, text)


def rescope_marker(text: str) -> re.Match[str] | None:
    """The first re-scope/reversal marker `text` states — `RESCOPE_MARKERS_RE`
    minus status names, code and identifiers."""
    return _asserted(RESCOPE_MARKERS_RE, text)


def _body_banner_lines(body: str) -> list[str]:
    """Blockquote (`> …`) banner lines in a card body — the `> ⚠ VERDICT`
    callouts a re-scope can leave stale."""
    return [ln for ln in body.splitlines() if ln.lstrip().startswith(">")]


def replace_or_append_decision(body: str, decision: str, reasoning: str, today: str) -> str:
    """Replace `## Decision required` with `## Decision`, or append a new section.

    The replace branch's regex stops at the lookahead `(?=^## |\\Z)` — it does
    not consume the next `## ` heading, but it does consume the blank line
    that previously separated the deliberation from that heading. The block
    therefore ends in `\\n\\n` so the result keeps a blank line before any
    following section. The append branch's leading `\\n\\n` already gives the
    new block its own separator from prior content; the trailing `\\n\\n` then
    leaves a single trailing blank line at end-of-file, matching the
    prevailing convention.
    """
    block = f"## Decision\n\n*Resolved {today}:* {decision}\n\n*Reasoning:* {reasoning}\n\n"
    if DECISION_REQUIRED_RE.search(body):
        return DECISION_REQUIRED_RE.sub(lambda _: block, body, count=1)
    return body.rstrip("\n") + "\n\n" + block


# ────────────────────────────────────────────────────────────────────────────
# Schema


@dataclass
class Schema:
    required_fields: list[str]
    optional_fields: list[str]
    title_pattern: str
    status_values: list[str]
    stage_values: list  # str or None
    contribution_values: list[str]
    human_gate_values: list[str]
    human_gate_default: str
    waiting_on_values: list[str]
    canonical_tags: set[str]


def load_schema() -> Schema:
    if not SCHEMA_FILE.exists():
        print(f"FATAL: {SCHEMA_FILE} missing", file=sys.stderr)
        sys.exit(3)
    fm = yaml.safe_load(SCHEMA_FILE.read_text()) or {}
    canonical_tags = set(fm.get("canonical_tags") or [])
    canonical_tags |= _load_consuming_repo_tags()
    try:
        return Schema(
            required_fields=fm["required_fields"],
            optional_fields=fm["optional_fields"],
            title_pattern=fm["title_pattern"],
            status_values=fm["status_values"],
            stage_values=fm["stage_values"],
            contribution_values=fm["contribution_values"],
            human_gate_values=fm["human_gate_values"],
            human_gate_default=fm["human_gate_default"],
            waiting_on_values=fm["waiting_on_values"],
            canonical_tags=canonical_tags,
        )
    except KeyError as e:
        print(f"FATAL: schema.yaml missing field {e}", file=sys.stderr)
        sys.exit(3)


_FENCED_YAML = re.compile(r"```ya?ml\n(.*?)```", re.DOTALL)

_UNKNOWN_TAG_REMEDY = (
    "add a project-local tag in .game-of-cards/canonical-tags.md "
    "(under a `canonical_tags:` YAML block, merged by `goc validate`); "
    "for a tag that should ship with goc, open a PR against the goc repo"
)


def _load_consuming_repo_tags() -> set[str]:
    """Merge tags declared in `.game-of-cards/canonical-tags.md`.

    Consuming repos extend goc's canonical_tags set by adding a fenced
    YAML block:

        ```yaml
        canonical_tags:
          - my-project-tag
          - another-tag
        ```

    Multiple blocks accumulate. Missing or empty file: no-op (returns set()).
    """
    extension_file = DECK_ROOT / ".game-of-cards" / "canonical-tags.md"
    if not extension_file.exists():
        return set()
    out: set[str] = set()
    for match in _FENCED_YAML.finditer(extension_file.read_text()):
        # Guard the parse itself, not just the shape: `_FENCED_YAML`
        # matches every ```yaml block in the file, and the vendored
        # `yaml_lite` parser raises `ParseError` (a `ValueError`) on YAML
        # features it doesn't support (folded `>` scalars, anchors/aliases,
        # tab indentation). An unparseable illustrative block would
        # otherwise crash every goc command via `load_schema()` at import
        # time. Skip the bad block; sibling blocks still contribute. This
        # mirrors the `try/except` guards in `load_deck_config`,
        # `parse_frontmatter`, and `_resolve_deck_root`.
        try:
            block = yaml.safe_load(match.group(1)) or {}
        except Exception:
            continue
        # Guard the block shape too: a non-mapping block (a bare list, a
        # scalar) has no `.get` — calling it would crash the same way.
        if not isinstance(block, dict):
            continue
        value = block.get("canonical_tags") or []
        if not isinstance(value, list):
            continue
        # Guard elements, not just the container: a non-string element
        # would either crash (`set.update` raises TypeError on an
        # unhashable nested list/dict) or silently pollute the tag set
        # (an int/bool can never match a string tag). Filter to str,
        # matching the engine's non-string-element guard family.
        out.update(t for t in value if isinstance(t, str))
    return out


# ────────────────────────────────────────────────────────────────────────────
# Card model

DOD_OPEN_BOX = re.compile(r"^[ \t]*- \[ \]", re.MULTILINE)
DOD_DONE_BOX = re.compile(r"^[ \t]*- \[x\]", re.MULTILINE | re.IGNORECASE)
# Matches any DoD checkbox line (open or checked), case-insensitive so it
# agrees with DOD_OPEN_BOX + DOD_DONE_BOX on the same `[X]`/`[x]` set.
DOD_ANY_BOX = re.compile(r"^[ \t]*- \[[ xX]\]")

# A ```- or ~~~-fenced code block inside the (block-scalar) definition_of_done
# field shows checkbox lines as *examples*, not real DoD items. The scanners
# below must skip those lines, otherwise an illustrative `- [ ]` inflates the
# unchecked-box count and makes the card impossible to close.
DOD_FENCE_DELIM = re.compile(r"^[ \t]*((`{3,})|(~{3,}))")


def _dod_fenced_mask(lines: list[str]) -> list[bool]:
    """Per-line flag: True when the line opens/closes or sits inside a fenced
    code block, and so must not be treated as a DoD checkbox. All three DoD
    scanners (count_dod_boxes, _dod_box_indices, untagged_dod_items) route
    through this so they cannot drift apart on fence handling; the body scanner
    `frontmatter_copy_lines` uses it to skip fenced examples the same way.

    Fence matching follows CommonMark §4.5: a block opened with a run of one
    fence character (``` or ~~~) is closed only by a fence of the *same*
    character whose run length is >= the opener's. A ``~~~`` line inside a
    backtick block (or vice versa, or a shorter run) is content, not a close —
    so it stays masked and the mask cannot desynchronize on mismatched fences.
    """
    mask: list[bool] = []
    fence_char: str | None = None  # "`" or "~" while inside a block; None outside
    fence_len = 0
    for ln in lines:
        m = DOD_FENCE_DELIM.match(ln)
        if m:
            run = m.group(1)
            char = run[0]
            length = len(run)
            # Text after the fence run. An opening fence may carry an info
            # string (e.g. ```yaml); a *closing* fence may not (CommonMark
            # §4.5) — it may be followed only by spaces or tabs.
            trailing = ln[m.end():]
            if fence_char is None:
                # Opening fence: remember its character and run length. Any
                # info string after the run is ignored for masking purposes.
                fence_char = char
                fence_len = length
                mask.append(True)
                continue
            if char == fence_char and length >= fence_len and not trailing.strip():
                # Matching closing fence (bare — no info string).
                fence_char = None
                fence_len = 0
                mask.append(True)
                continue
            # A fence delimiter that does not close the current block is just
            # content inside it (e.g. an illustrative ~~~ in a backtick block,
            # or a same-char run bearing an info string like ```yaml).
            mask.append(True)
        else:
            mask.append(fence_char is not None)
    return mask


def _dod_box_indices(lines: list[str]) -> list[int]:
    """0-based line indices of DoD checkbox lines, counted the same way the
    canonical box counter (DOD_OPEN_BOX + DOD_DONE_BOX) counts them — i.e.
    case-insensitively and skipping fenced-code-block lines. This is the index
    space LLM quality-pass verdicts target, so the rewriter must agree with the
    counter on which lines are boxes."""
    fenced = _dod_fenced_mask(lines)
    return [
        i
        for i, ln in enumerate(lines)
        if not fenced[i] and DOD_ANY_BOX.match(ln)
    ]

# Method-class tags declare each DoD item's closure semantic with a one-token
# colon-suffixed prefix (e.g. "- [ ] TDD: ..."). See Skill(card-schema)
# "DoD method tags" for the vocabulary. Detection is line-anchored, matching
# the DOD_*_BOX predicates above.
DOD_METHOD_TAGS = ("TDD", "EMPIRICAL", "MECHANICAL", "PROCESS")
DOD_TAGGED_BOX = re.compile(
    r"^[ \t]*- \[[ xX]\] (?:" + "|".join(DOD_METHOD_TAGS) + r"): "
)


@dataclass
class Card:
    title: str
    path: Path
    frontmatter: dict
    body: str
    dod_open: int
    dod_done: int

    @property
    def dod_freeform(self) -> bool:
        return self.dod_open == 0 and self.dod_done == 0

    @property
    def status(self) -> str:
        # Coerce None/non-string to a string, mirroring `contribution` below.
        # A card with `status: null` (or a bare `status:`) parses to a Python
        # None with the key present, so a plain `.get("status", "")` returns
        # None — which then crashes the table/board renderers that call string
        # methods on the value. `goc validate` still flags the bad status from
        # the raw `fm["status"]`, so coercing here only protects the renderers.
        v = self.frontmatter.get("status")
        return "" if v is None else str(v)

    @property
    def stage(self):
        return self.frontmatter.get("stage")

    @property
    def contribution(self) -> str:
        v = self.frontmatter.get("contribution")
        return "" if v is None else str(v)

    @property
    def human_gate(self) -> str:
        # Coerce None/non-string to a string, mirroring `status` / `contribution`
        # above. A card with `human_gate: null` (or a bare `human_gate:`) parses
        # to a Python None with the key present, so a plain `.get("human_gate",
        # "")` returns None — which then crashes the table renderer
        # (`_display_width`) on the GATE cell. `goc validate` still flags the bad
        # value from the raw `fm["human_gate"]`; coercing to "" keeps the
        # readiness predicate (`human_gate != "none"`) treating it as gated.
        v = self.frontmatter.get("human_gate")
        return "" if v is None else str(v)

    @property
    def tags(self) -> list[str]:
        v = self.frontmatter.get("tags")
        return v if isinstance(v, list) else []

    @property
    def created(self) -> str:
        v = self.frontmatter.get("created", "")
        return str(v)

    @property
    def closed_at(self):
        """ISO timestamp the card entered a terminal status (done, disproved,
        or superseded). Null on non-terminal cards. `status` disambiguates
        the outcome — `closed_at` is a single date per terminal exit, not a
        shipped-only marker."""
        return self.frontmatter.get("closed_at")

    @property
    def summary(self) -> str:
        return self.frontmatter.get("summary") or ""

    @property
    def worker(self) -> dict | None:
        """Normalize worker frontmatter to `{who, where?}` dict, or None."""
        v = self.frontmatter.get("worker")
        if v is None:
            return None
        if isinstance(v, str):
            return {"who": v}
        if isinstance(v, dict):
            return v
        return None

    @property
    def waiting_on(self) -> str | None:
        """Stored impediment reason: external, resource, deferred — or None."""
        v = self.frontmatter.get("waiting_on")
        return v if isinstance(v, str) and v else None

    @property
    def waiting_until(self):
        """Optional ISO date the wait is expected to clear. May be set without
        `waiting_on` — a bare `waiting_until` implies `deferred`."""
        return self.frontmatter.get("waiting_until")

    @property
    def draft(self) -> bool:
        """True iff the card carries the explicit `draft: true` flag — an
        unauthored scaffold not yet released to the deck. Stamped by `goc new`;
        cleared by `goc publish`, `goc status active`, or `goc done`. Absent =
        authored (the default for every card predating this flag). Orthogonal to
        `status`: a draft card is still `status: open`; the flag is a "not yet
        real" overlay, like `waiting_on`. `card_is_draft`, the predicate every
        draft-gated surface consults, reads this flag and nothing else."""
        v = self.frontmatter.get("draft")
        return v if isinstance(v, bool) else False


def _worker_who(raw) -> str:
    """Extract `who` string from a raw worker frontmatter value (str or dict)."""
    if raw is None:
        return ""
    if isinstance(raw, str):
        return raw
    if isinstance(raw, dict):
        return str(raw.get("who") or "")
    return ""


def count_dod_boxes(dod_field: str) -> tuple[int, int]:
    if not isinstance(dod_field, str):
        return 0, 0
    lines = dod_field.splitlines()
    fenced = _dod_fenced_mask(lines)
    open_n = done_n = 0
    for ln, in_fence in zip(lines, fenced):
        if in_fence:
            continue
        if DOD_DONE_BOX.match(ln):
            done_n += 1
        elif DOD_OPEN_BOX.match(ln):
            open_n += 1
    return open_n, done_n


def untagged_dod_items(dod_field: str) -> list[str]:
    """Return DoD checkbox lines (stripped) that lack a method-class tag.

    A tagged line carries one of DOD_METHOD_TAGS colon-suffixed right after
    the checkbox. Freeform (non-checkbox) DoD text yields no items.
    """
    if not isinstance(dod_field, str):
        return []
    lines = dod_field.splitlines()
    fenced = _dod_fenced_mask(lines)
    return [
        line.strip()
        for line, in_fence in zip(lines, fenced)
        if not in_fence and DOD_ANY_BOX.match(line) and not DOD_TAGGED_BOX.match(line)
    ]


def load_card(card_dir: Path) -> Card | None:
    """Load a card; return None if the directory has no card-shaped README.md.

    Raises `FrontmatterError` if README.md exists with an opening `---` but
    no matching closer (or YAML inside is unparseable), or if its bytes do
    not decode. Callers that want a uniform exit-with-diagnostic should use
    `load_card_or_exit` instead.
    """
    readme = card_dir / "README.md"
    if not readme.exists():
        return None
    fm, body = parse_frontmatter(read_card_text(readme))
    if not fm:
        return None
    dod_field = fm.get("definition_of_done", "")
    dod_open, dod_done = count_dod_boxes(dod_field)
    return Card(
        # Coerce None/empty to the dir name, mirroring the `status` /
        # `contribution` / `human_gate` properties above. A card with a bare
        # `title:` parses to a Python None with the key present, so a plain
        # `.get("title", card_dir.name)` returns None (the default only applies
        # when the key is absent) — which then crashes the table/board renderers
        # that iterate the title in `_display_width`. `goc validate` still flags
        # the bad title from the raw `fm["title"]`, so coercing here only
        # protects the renderers.
        title=fm.get("title") or card_dir.name,
        path=card_dir,
        frontmatter=fm,
        body=body,
        dod_open=dod_open,
        dod_done=dod_done,
    )


def load_all_cards() -> list[Card]:
    if not DECK_DIR.exists():
        return []
    cards: list[Card] = []
    for sub in sorted(DECK_DIR.iterdir()):
        if not sub.is_dir():
            continue
        try:
            t = load_card(sub)
        except FrontmatterError as exc:
            # Don't let one broken card blank the whole queue — surface a
            # warning per card and skip. `goc validate` reports authoritatively.
            print(f"WARNING: {sub.name}: {exc}", file=sys.stderr)
            continue
        if t is not None:
            cards.append(t)
    return cards


def load_card_or_exit(card_dir: Path, title: str) -> "Card":
    """Load a card or exit(2) with a precise diagnostic.

    Distinguishes four failure modes that previous code collapsed into
    "not found at <path>":
      1. card directory missing
      2. README.md missing
      3. README.md has no opening `---` at line 1 (not a card-shaped file)
      4. frontmatter malformed (opener present, closer missing/invalid YAML)
    """
    if not card_dir.exists():
        print(f"ERROR: {title}: not found at {card_dir}", file=sys.stderr)
        sys.exit(2)
    readme = card_dir / "README.md"
    if not readme.exists():
        print(f"ERROR: {title}: README.md not found at {readme}", file=sys.stderr)
        sys.exit(2)
    try:
        card = load_card(card_dir)
    except FrontmatterError as exc:
        print(
            f"ERROR: {title}: frontmatter parse failed at {readme}: {exc}",
            file=sys.stderr,
        )
        sys.exit(2)
    if card is None:
        print(
            f"ERROR: {title}: README.md at {readme} has no frontmatter "
            f"(missing opening '---' at line 1)",
            file=sys.stderr,
        )
        sys.exit(2)
    return card


def resolve_card_dir(title: str) -> Path:
    """Resolve a user-supplied <title> argument to its card directory.

    A bare `DECK_DIR / title` join with a path-shaped title silently leaves
    the deck: joining an absolute path REPLACES DECK_DIR entirely (pathlib
    semantics), and a `../` component walks out of the tree — letting read
    verbs dump, and mutation verbs rewrite, files that belong to no deck
    (after which `_git_auto_commit` crashes on the escaped path, tearing the
    mutate+commit atomic step). Titles are bare card-directory names; every
    verb that resolves a title argument must come through here. `new`/`move`
    additionally enforce the richer slug/antipattern rules on the titles
    they create.

    Staying inside the deck is necessary but not sufficient: the accepted
    set must also be *canonical*, because callers keep using the raw
    argument string as the card's identity long after this returns. They
    write it into frontmatter edge fields (`_mutate_pair`) and compare it
    to sibling arguments (`_cmd_advance`'s self-edge guard,
    `_cmd_done_bundle`'s duplicate-member guard). `Path` folds a trailing
    slash and a `./` prefix away — `Path("a/").parts == Path("./a").parts
    == ("a",)` — so those spellings resolve to the same card while reading
    as a *different* identity downstream, which is how one card acquires a
    self-edge or joins a bundle twice. Requiring `title == Path(title).name`
    keeps the typed identity and the stored identity the same string.
    """
    if (
        len(Path(title).parts) != 1
        or title != Path(title).name
        or title == ".."
        or (DECK_DIR / title).resolve().parent != DECK_DIR.resolve()
    ):
        print(
            f"ERROR: invalid card title {title!r} — a title is the bare card "
            f"directory name inside the deck, not a path",
            file=sys.stderr,
        )
        sys.exit(2)
    return DECK_DIR / title


# ────────────────────────────────────────────────────────────────────────────
# Validate


# \Z, not $: the $ anchor matches before a trailing newline, which would
# let a value like "2026-08-01\n" pass the shape check that every
# full-value consumer (date.fromisoformat / strptime) then rejects.
_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}\Z")
_ISO_DATETIME_UTC_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z\Z")


def _is_iso_date(value) -> bool:
    # Accepts the legacy date-only shape AND the current datetime shape.
    # Lexicographic order is preserved across both: "2026-05-10" sorts
    # before "2026-05-10T00:00:00Z" sorts before "2026-05-11".
    #
    # Shape alone is not enough: the consumers parse with the real calendar
    # (date.fromisoformat / strptime), so a calendar-impossible-but-ISO-shaped
    # value like "2026-13-45" or "2026-05-20T25:61:99Z" would pass a regex-only
    # check yet raise at read time. Match the predicate to the parser by
    # parsing with the SAME calendar the consumer uses — the full timestamp for
    # the datetime shape, not just the date prefix.
    if isinstance(value, date):
        return True
    if not isinstance(value, str):
        return False
    if not (_ISO_DATE_RE.match(value) or _ISO_DATETIME_UTC_RE.match(value)):
        return False
    try:
        if _ISO_DATETIME_UTC_RE.match(value):
            datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
        else:
            # The full value, not _date_part(value): truncating before the
            # calendar parse would re-open the gap between this predicate
            # and the consumers, which parse the whole string.
            date.fromisoformat(value)
    except ValueError:
        return False
    return True


def _is_date_only(value) -> bool:
    """True when an ISO timestamp carries only day granularity.

    A bare `date` (not its `datetime` subclass) or a `YYYY-MM-DD` string
    names a calendar day, not an instant — callers that compare such a
    value against a full datetime must compare at day granularity rather
    than promoting it to midnight UTC. Returns False for datetimes,
    datetime-shaped strings, and non-ISO values.
    """
    if isinstance(value, datetime):
        return False
    if isinstance(value, date):
        return True
    return isinstance(value, str) and bool(_ISO_DATE_RE.match(value))


def _utc_now_iso() -> str:
    return datetime.now(tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _utc_today() -> date:
    return datetime.now(tz=timezone.utc).date()


def _date_part(value) -> str:
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and len(value) >= 10:
        return value[:10]
    return str(value)


def _waiting_until_instant(value) -> datetime | None:
    """Parse an ISO date/datetime `waiting_until` into a UTC instant.

    A bare date `YYYY-MM-DD` becomes midnight UTC of that day, so a
    date-only deferral clears at the start of its named day exactly as
    before. A datetime `YYYY-MM-DDTHH:MM:SSZ` is honored at full
    precision — the read-time guard no longer rounds the time component
    away. Returns None for anything `_is_iso_date` rejects (the
    malformed-value backstop in `waiting_impedes`).

    `strptime` rather than `datetime.fromisoformat` because the latter
    only accepts the trailing `Z` on Python 3.11+, while this package
    supports 3.10.
    """
    if not _is_iso_date(value):
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, date):
        dt = datetime(value.year, value.month, value.day)
    elif _ISO_DATETIME_UTC_RE.match(value):
        dt = datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ")
    else:
        d = date.fromisoformat(value)
        dt = datetime(d.year, d.month, d.day)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def _now_instant(today: "date | datetime | None") -> datetime:
    """Resolve the comparison instant for the read-time wait guards.

    `None` → the live wall clock (`datetime.now(tz=utc)`), the production
    path. A `datetime` is used at full precision. A plain `date` (the
    legacy `today=` test hook) is interpreted as midnight UTC of that day,
    preserving the date-vs-date semantics every existing caller relies on.
    """
    if today is None:
        return datetime.now(tz=timezone.utc)
    if isinstance(today, datetime):
        return today if today.tzinfo is not None else today.replace(tzinfo=timezone.utc)
    return datetime(today.year, today.month, today.day, tzinfo=timezone.utc)


def _format_waiting_until_for_message(value) -> str:
    """Echo the stored `waiting_until` shape for operator-facing messages.

    Bare date (string `YYYY-MM-DD` or `date` instance) stays rendered as
    `YYYY-MM-DD`. Datetime (string `YYYY-MM-DDTHH:MM:SSZ` or `datetime`
    instance) is rendered as its stored UTC instant. The validator's
    rendered output thus agrees with the read guard's full-timestamp
    predicate, all the way through to what the operator reads.
    """
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, str) and _ISO_DATETIME_UTC_RE.match(value):
        return value
    return _date_part(value)


def _format_elapsed(delta: timedelta) -> str:
    """Render an elapsed wait at the coarsest precision that does not lie.

    Under one hour → minutes (`Nm`). Under one day → hours (`Nh`).
    Otherwise → days (`Nd`). Floors to the chosen unit. Matches the
    granularity the docstring at `validate_waiting_overlay` promises the
    read guard preserves: a sub-day overrun is reported as such, not
    collapsed to `0d ago`.
    """
    total = int(delta.total_seconds())
    if total < 3600:
        return f"{total // 60}m"
    if total < 86400:
        return f"{total // 3600}h"
    return f"{total // 86400}d"


def _plural(count: int, singular: str, plural: str | None = None) -> str:
    """Pluralize a count banner's noun: 1 → `singular`, otherwise `plural`.

    Every `{count} <noun>` banner the engine prints routes through here, so a
    one-result view reads "1 card" / "1 unchecked DoD box" rather than
    "1 cards" / "1 unchecked DoD boxes" and every surface agrees on the
    wording. `plural` defaults to `singular + "s"`; pass it explicitly for
    nouns that take anything else ("box" → "boxes", "summary" →
    "summaries"). The `card(s)` form used by the `migrate` paths is the other
    accepted convention; do not introduce a third.
    """
    if count == 1:
        return singular
    return plural if plural is not None else f"{singular}s"


LIST_REL_FIELDS = ("advances", "advanced_by", "supersedes", "superseded_by")
ADVANCE_REL_FIELDS = frozenset({"advances", "advanced_by"})
SUPERSEDE_REL_FIELDS = frozenset({"supersedes", "superseded_by"})
INVERSE_REL = {
    "advances": "advanced_by",
    "advanced_by": "advances",
    "supersedes": "superseded_by",
    "superseded_by": "supersedes",
}


@dataclass(frozen=True)
class HalfEdge:
    src: str
    field: str
    ref: str
    inverse: str

    @property
    def message(self) -> str:
        return (
            f"{self.src}: {self.field} contains '{self.ref}' but "
            f"{self.ref}.{self.inverse} is missing '{self.src}' (half-edge)"
        )

    @property
    def repair_title(self) -> str:
        return self.ref

    @property
    def repair_field(self) -> str:
        return self.inverse

    @property
    def repair_value(self) -> str:
        return self.src

    @property
    def is_advance(self) -> bool:
        return self.field in ADVANCE_REL_FIELDS

    @property
    def child_title(self) -> str:
        return self.ref if self.field == "advances" else self.src

    @property
    def parent_title(self) -> str:
        return self.src if self.field == "advances" else self.ref


def validate_deck_directories() -> list[str]:
    """Reject stale deck subdirectories that are not real card directories."""

    if not DECK_DIR.exists():
        return []

    errors: list[str] = []
    for sub in sorted(DECK_DIR.iterdir()):
        if not sub.is_dir():
            continue
        readme = sub / "README.md"
        if not readme.exists():
            if (sub / "REDIRECT.md").exists():
                errors.append(f"{sub.name}: stale card directory contains REDIRECT.md but no README.md")
            else:
                errors.append(f"{sub.name}: card directory missing README.md")
            continue
        try:
            fm, _body = parse_frontmatter(read_card_text(readme))
        except FrontmatterError as exc:
            errors.append(f"{sub.name}: {exc}")
            continue
        if not fm:
            errors.append(
                f"{sub.name}: README.md has no frontmatter "
                f"(missing opening '---' at line 1)"
            )
    return errors


def validate_skill_dir_parity() -> list[str]:
    """Flag consumer skill dirs (.claude/skills, .codex/skills) missing skills the
    installed goc templates ship. A drift here means the consumer copies were
    written by an older goc version than the one currently resolving templates;
    the fix is `goc upgrade --keep-local-skills`. Extras (user-added skills) are
    allowed and not reported.

    Per-agent filter: skills with another agent's prefix (e.g. `claude-*` for
    the codex tree) are excluded — they are agent-specific complements that
    only ship under their own harness.

    Skipped entirely when the repo's effective `skills_source` is `plugin` —
    in plugin mode `.claude/skills/` is user territory (the user may keep
    non-GoC skills there), and GoC's own skills live under
    `${CLAUDE_PLUGIN_ROOT}/skills/` which this check does not own.
    """
    from goc.install import skill_for_agent

    if effective_skills_source() == "plugin":
        return []

    template_skills = PACKAGE_DIR / "templates" / "skills"
    if not template_skills.exists():
        return []
    all_template = {p.name for p in template_skills.iterdir() if (p / "SKILL.md").is_file()}
    errors: list[str] = []
    for relative, agent in ((".claude/skills", "claude"), (".codex/skills", "codex")):
        consumer_dir = REPO_ROOT / relative
        if not consumer_dir.exists():
            continue
        expected = {s for s in all_template if skill_for_agent(s, agent)}
        actual = {p.name for p in consumer_dir.iterdir() if (p / "SKILL.md").is_file()}
        missing = expected - actual
        if missing:
            errors.append(
                f"{relative}: missing skills {sorted(missing)} that goc templates ship; "
                "run `goc upgrade --keep-local-skills` to resync, or set "
                "`skills_source: plugin` in .game-of-cards/config.yaml to skip this check"
            )
    return errors


def validate_hook_registration() -> list[str]:
    """Check `templates/hooks/*.py` and `GOC_CLAUDE_HOOKS` are in sync.

    The hook copy list and parity pairs are derived from `templates/hooks/`,
    but the event-to-script mapping in `GOC_CLAUDE_HOOKS` stays explicit so
    `'what fires on Stop?'` is answerable from one source-readable file.
    This validator is the tripwire that the explicit mapping requires: it
    catches the silent-failure mode where a hook script lands in
    `templates/hooks/` without an event registration (file copied but never
    invoked), and the inverse where a registration points at a file that
    no longer exists.
    """
    from goc.install import claude_hook_bindings, deck_hook_scripts

    templates = PACKAGE_DIR / "templates"
    if not (templates / "hooks").exists():
        return []

    scripts = set(deck_hook_scripts(templates))
    bindings, errors = claude_hook_bindings()

    for name, events in sorted(bindings.items()):
        if name not in scripts:
            errors.extend(
                f"hook registration: GOC_CLAUDE_HOOKS[{event!r}] points to "
                f"templates/hooks/{name} which does not exist"
                for event in sorted(events)
            )

    for name in sorted(scripts - set(bindings)):
        errors.append(
            f"hook registration: templates/hooks/{name} has no event entry in "
            "GOC_CLAUDE_HOOKS — file would be copied to .claude/hooks/ but never "
            "invoked. Add a mapping in goc/install.py."
        )

    return errors


#: Every `<name>.py` a plugin hook command refers to. Claude's command names
#: the script once (`python3 ${CLAUDE_PLUGIN_ROOT}/hooks/<name>.py`); Codex's
#: version-fallback shell wrapper names it three times. Collecting basenames
#: into a set collapses both shapes without either grammar being hard-coded, so
#: a host whose command form changes again does not need a parser change here.
_PLUGIN_HOOK_SCRIPT_RE = re.compile(r"[\w.-]+\.py")

#: Payload root → its hand-maintained hook registry, relative to REPO_ROOT.
#: OpenClaw is absent on purpose: it reimplements the deck hooks in TypeScript
#: inside `openclaw-plugin/index.ts` and ships no `hooks.json`.
PLUGIN_HOOK_REGISTRIES = ("claude-plugin", "codex-plugin")


def _plugin_registered_hook_bindings(registry: Path) -> tuple[set[tuple[str, str]], list[str]]:
    """Every `(event, script basename)` pair `registry`'s commands bind, plus shape errors.

    Both halves of the pair are part of the contract: which scripts a payload
    invokes, and which event each one fires on. Returning the pair rather than
    the basename alone is what lets the caller check the second half — a hook
    bound to the wrong event exits 0 forever, so nothing downstream notices.

    Parsed defensively at each level. `hooks.json` is authored by hand, so a
    malformed one is a plausible input, and this repo has a standing family of
    cards about loaders that trusted their input shape and turned a typo into a
    traceback. A shape that cannot be read is reported and skipped — the caller
    still gets whatever the well-formed entries yielded.
    """
    rel = _display_path(registry)
    try:
        data = json.loads(registry.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        return set(), [f"hook registration: {rel}: cannot be read as JSON: {exc}"]

    if not isinstance(data, dict) or not isinstance(data.get("hooks"), dict):
        return set(), [
            f"hook registration: {rel}: expected a JSON object with a 'hooks' "
            "object; nothing can be registered from this shape"
        ]

    bindings: set[tuple[str, str]] = set()
    errors: list[str] = []
    for event, groups in data["hooks"].items():
        if not isinstance(groups, list):
            errors.append(
                f"hook registration: {rel}: event {event!r} must map to a list "
                f"of hook groups (got {type(groups).__name__})"
            )
            continue
        for group in groups:
            entries = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(entries, list):
                errors.append(
                    f"hook registration: {rel}: event {event!r} has a group "
                    "without a 'hooks' list"
                )
                continue
            for entry in entries:
                command = entry.get("command") if isinstance(entry, dict) else None
                if not isinstance(command, str):
                    errors.append(
                        f"hook registration: {rel}: event {event!r} has an entry "
                        "without a string 'command'"
                    )
                    continue
                bindings.update(
                    (event, name) for name in _PLUGIN_HOOK_SCRIPT_RE.findall(command)
                )
    return bindings, errors


def _is_goc_source_tree() -> bool:
    """True when `REPO_ROOT` is the goc source tree the plugin payloads are built from.

    Both plugin checks below hold `claude-plugin/`, `codex-plugin/` and
    `openclaw-plugin/` against `goc/templates/` and `goc/`, so the tree the
    payloads are generated from is what tells this repo from a consuming one.
    A payload-named folder cannot: a consuming repo may keep its own Claude Code
    or Codex plugin under the conventional name. Gated on that folder, the
    mirror walk raised `FileNotFoundError` on the consumer's missing
    `goc/templates/skills`, and the hook check held the consumer's own
    `hooks.json` to GoC's one-script-per-hook layout.
    """
    return (REPO_ROOT / "goc" / "templates").is_dir()


def validate_plugin_hook_registration() -> list[str]:
    """Check each plugin payload's `hooks.json` against the scripts it ships
    and against the event every script is bound to.

    `validate_hook_registration` above enforces script ↔ registration parity for
    `GOC_CLAUDE_HOOKS`, which drives `.claude/settings.json` on the vendored
    `--local-skills` install. That is the opt-in minority path. The DEFAULT
    install writes `skills_source: plugin`, and there the registry is the
    payload's own `hooks.json` — hand-maintained, deliberately preserved by
    `scripts/sync_plugin_assets.py` and deliberately excluded from
    `validate_plugin_mirror_parity`'s byte comparison, so until this check
    existed no mechanism owned it.

    Both directions matter and fail silently in opposite ways. A script the
    payload ships but no command names is dead weight the host never invokes; a
    command naming a script the payload no longer ships ENOENTs on every fire of
    that event. The sync produces the second shape on its own, since retiring a
    template prunes the mirrored file while leaving the registry untouched.

    Which *event* a script fires on is the third silent failure, and the one
    the script-set difference above cannot see: a payload binding the session
    primer to `Stop` and the pattern check to `SessionStart` registers exactly
    the right scripts. Both keep exiting 0 — the primer just reprints the
    active-card reminder after every turn and the pattern check reminds nobody
    — so the mis-binding surfaces as behaviour nobody attributes to a registry
    typo. The event mapping is the half `AGENTS.md` says cannot be derived from
    a script name, which makes it the half most likely to drift and the one
    that has to be *compared* rather than generated.

    `GOC_CLAUDE_HOOKS` is the reference mapping for that comparison. It carries
    no more authority than the payloads do — a swap authored there surfaces as
    every payload disagreeing with it — but it is the registry written in
    Python rather than JSON, so it is the readable one to name in a diagnostic.
    The comparison assumes the hosts share an event vocabulary, which they do
    today (`SessionStart` / `UserPromptSubmit` / `Stop` in all three). A host
    that renames an event needs a per-host alias map here; that is a deliberate
    edit, which is the point — it is the silent drift this rules out.

    Gated on `_is_goc_source_tree()`, like the mirror-parity check, so this is
    inert in consuming repos, including one whose own plugin keeps a
    `hooks.json` under `claude-plugin/` or `codex-plugin/`.
    """
    from goc.install import claude_hook_bindings, deck_hook_scripts

    if not _is_goc_source_tree():
        return []
    templates = PACKAGE_DIR / "templates"
    if not (templates / "hooks").exists():
        return []
    shipped_by_source = set(deck_hook_scripts(templates))

    # Commands with no recognizable script path are `validate_hook_registration`'s
    # diagnostic to report; this caller wants the bindings it could read.
    reference, _ = claude_hook_bindings()

    errors: list[str] = []
    for plugin in PLUGIN_HOOK_REGISTRIES:
        hooks_dir = REPO_ROOT / plugin / "hooks"
        registry = hooks_dir / "hooks.json"
        if not registry.exists():
            continue
        bindings, shape_errors = _plugin_registered_hook_bindings(registry)
        errors.extend(shape_errors)
        registered = {name for _, name in bindings}
        rel = _display_path(registry)

        # Compare against what the payload actually ships where present, and
        # fall back to the template set otherwise: `--check` runs before the
        # sync has copied anything into a freshly cloned payload dir.
        shipped = (
            {p.name for p in hooks_dir.glob("*.py")}
            if hooks_dir.exists()
            else shipped_by_source
        )

        for name in sorted(shipped - registered):
            errors.append(
                f"hook registration: {plugin}/hooks/{name} is shipped in the "
                f"plugin payload but no command in {rel} names it — the file "
                "would be installed and never invoked. Add an event entry."
            )
        for name in sorted(registered - shipped):
            errors.append(
                f"hook registration: {rel} registers {name}, which "
                f"{plugin}/hooks/ does not ship — the hook would fail with "
                "'no such file' on every fire. Drop the entry or restore the script."
            )

        # The event half, compared only for scripts both registries name. A
        # script one side is missing entirely is the script half's finding,
        # reported above and by `validate_hook_registration`; restating it here
        # under a second diagnosis would only bury the one that names the fix.
        for name in sorted(registered & set(reference)):
            bound = {event for event, script in bindings if script == name}
            if bound != reference[name]:
                errors.append(
                    f"hook registration: {rel} binds {name} to "
                    f"{', '.join(sorted(bound))}, but GOC_CLAUDE_HOOKS binds it "
                    f"to {', '.join(sorted(reference[name]))} — the event is "
                    "hand-maintained in every registry and a hook on the wrong "
                    "event still exits 0, so the mismatch is silent at runtime. "
                    "Align the event in one registry or the other."
                )
    return errors


class _DeepDircmp(filecmp.dircmp):
    """`filecmp.dircmp` variant that compares file contents (`shallow=False`).

    The stdlib default declares two files identical when their size, mtime,
    and mode match; a same-length hand-edit to a plugin-mirror file then
    slips past the tripwire (a fresh `git checkout` stamps every working-tree
    file with the same mtime, so the false-same hit is routine on CI). The
    sibling `scripts/sync_plugin_assets.py` already passes `shallow=False`;
    this subclass aligns the engine's directory walk with that contract.
    Subdirectories propagate via `self.__class__` in `phase4`.
    """

    def phase3(self):
        same, diff, funny = filecmp.cmpfiles(
            self.left, self.right, self.common_files, shallow=False
        )
        self.same_files = same
        self.diff_files = diff
        self.funny_files = funny

    methodmap = dict(
        filecmp.dircmp.methodmap,
        same_files=phase3,
        diff_files=phase3,
        funny_files=phase3,
    )


def validate_plugin_mirror_parity() -> list[str]:
    """Check that plugin/ mirrors match their source-of-truth trees byte-for-byte.

    Covers `claude-plugin/`, `codex-plugin/`, and `openclaw-plugin/` when present,
    and only in the goc source tree (`_is_goc_source_tree()`): the source side of
    every pair lives under `goc/`, which a consuming repo does not have, while a
    payload-named folder it may — its own plugin. Within the source tree, only
    the pairs whose plugin root exists at REPO_ROOT are checked.

    Drift means a source-of-truth file was edited without updating the plugin
    mirror; fix is to run `python scripts/sync_plugin_assets.py` and commit
    the result. CI runs the same script with `--check`.

    The flat hook mirrors (`<plugin>/hooks/` ↔ source `goc/templates/hooks/`)
    are compared as whole directories — not per-file pairs enumerated from the
    current template set — so adding a hook updates the parity check
    automatically AND a stale dst-only copy of a renamed/retired hook
    registers as drift. The hand-maintained `hooks.json` is excluded from
    that comparison. Skills are excluded from the deep `goc/` mirror because
    plugin install paths refuse `--local-skills`, so the bundled engine
    never reads `templates/skills/`.

    The OpenClaw plugin's bundled engine reimplements all three deck hooks
    in TypeScript inside `openclaw-plugin/index.ts`, so its deep mirror also
    omits `templates/hooks/*.py`.
    """
    from goc.install import (
        CODEX_GOC_COMMAND_RESOLVER,
        _frontmatter_value,
        deck_hook_scripts,
        skill_for_agent,
    )
    if not _is_goc_source_tree():
        return []
    claude_plugin_root = REPO_ROOT / "claude-plugin"
    codex_plugin_root = REPO_ROOT / "codex-plugin"
    openclaw_plugin_root = REPO_ROOT / "openclaw-plugin"
    if (
        not claude_plugin_root.exists()
        and not codex_plugin_root.exists()
        and not openclaw_plugin_root.exists()
    ):
        return []

    def _is_inside_exclude(path: str, exclude: frozenset[str]) -> bool:
        """True if `path` is, or sits under, one of the excluded subpaths."""
        if path in exclude:
            return True
        return any(path.startswith(ex + "/") for ex in exclude)

    def _walk(
        cmp: filecmp.dircmp,
        src_rel: str,
        dst_rel: str,
        prefix: str = "",
        exclude: frozenset[str] = frozenset(),
    ) -> list[str]:
        out: list[str] = []
        out += [
            f"{prefix}{n} (only in {src_rel})"
            for n in cmp.left_only
            if not _is_inside_exclude(prefix + n, exclude)
        ]
        out += [
            f"{prefix}{n} (only in {dst_rel})"
            for n in cmp.right_only
            if not _is_inside_exclude(prefix + n, exclude)
        ]
        out += [
            f"{prefix}{n} (differs)"
            for n in cmp.diff_files
            if (prefix + n) not in exclude
        ]
        for sub_name, sub_cmp in cmp.subdirs.items():
            sub_prefix = prefix + sub_name + "/"
            if sub_prefix.rstrip("/") in exclude:
                continue
            out += _walk(sub_cmp, src_rel, dst_rel, prefix=sub_prefix, exclude=exclude)
        return out

    templates_root = REPO_ROOT / "goc" / "templates"
    hook_names = deck_hook_scripts(templates_root)

    # Skills live flat at `<plugin>/skills/`; the deep `goc/` copy never
    # reads them, so they are excluded from the `goc` ↔ `<plugin>/goc` mirror.
    claude_goc_excludes = frozenset({"templates/skills"})

    # OpenClaw reimplements every deck hook in TypeScript, so its deep mirror
    # also omits the Python hook scripts. Exclude both the directory itself
    # (when missing entirely from the mirror) and each hook file inside it
    # (so partial overlap still surfaces unexpected files as drift).
    openclaw_goc_excludes = claude_goc_excludes | {"templates/hooks"} | frozenset(
        f"templates/hooks/{name}" for name in hook_names
    )

    pairs: list[tuple[Path, Path, frozenset[str]]] = []

    if claude_plugin_root.exists():
        # Non-Claude host complements (e.g. `codex-kickoff`,
        # `openclaw-kickoff`) live in templates/skills/ as the source of truth
        # but must never ship in claude-plugin/skills/. Exclude them from the
        # parity walk so the intentional omission does not register as drift.
        skills_src = templates_root / "skills"
        non_claude_skills = frozenset(
            p.name
            for p in skills_src.iterdir()
            if p.is_dir() and not skill_for_agent(p.name, "claude")
        )
        pairs.append(
            (templates_root / "skills", claude_plugin_root / "skills", non_claude_skills)
        )
        # Whole-directory mirror (not per-file pairs from the current template
        # set) so a dst-only stale hook file registers as drift. `hooks.json`
        # is hand-maintained plugin config with no src counterpart — excluded.
        pairs.append(
            (
                templates_root / "hooks",
                claude_plugin_root / "hooks",
                frozenset({"hooks.json"}),
            )
        )
        pairs.append(
            (REPO_ROOT / "goc", claude_plugin_root / "goc", claude_goc_excludes)
        )

    if codex_plugin_root.exists():
        pairs.append(
            (
                templates_root / "hooks",
                codex_plugin_root / "hooks",
                frozenset({"hooks.json"}),
            )
        )
        pairs.append(
            (REPO_ROOT / "goc", codex_plugin_root / "goc", claude_goc_excludes)
        )

    if openclaw_plugin_root.exists():
        # Only the engine mirror is parity-tracked. Skills are hand-ported
        # (invocation-neutral edits) and hooks are TypeScript ports living
        # in openclaw-plugin/index.ts — neither is a byte-identical copy.
        pairs.append(
            (REPO_ROOT / "goc", openclaw_plugin_root / "goc", openclaw_goc_excludes)
        )

    errors: list[str] = []

    def _codex_skill_text(src: Path, *, skill_name: str) -> str:
        text = src.read_text()
        if not text.startswith("---\n"):
            return text
        try:
            _, frontmatter, body = text.split("---", 2)
        except ValueError:
            return text
        name = _frontmatter_value(frontmatter, "name") or skill_name
        description = _frontmatter_value(frontmatter, "description")
        codex_frontmatter = "\n".join(
            (
                "---",
                f"name: {name}",
                f"description: {json.dumps(description, ensure_ascii=False)}",
                "---",
            )
        )
        return codex_frontmatter + CODEX_GOC_COMMAND_RESOLVER + body

    def _validate_codex_skill_mirror(dst: Path) -> None:
        src = templates_root / "skills"
        eligible = {
            p.name for p in src.iterdir() if p.is_dir() and skill_for_agent(p.name, "codex")
        }
        src_rel = str(src.relative_to(REPO_ROOT))
        dst_rel = str(dst.relative_to(REPO_ROOT))
        if not dst.exists():
            errors.append(f"plugin mirror: {dst_rel} missing; copy from {src_rel}")
            return
        diffs: list[str] = []
        for src_item in sorted(src.rglob("*")):
            if "__pycache__" in src_item.parts or src_item.is_dir():
                continue
            rel = src_item.relative_to(src)
            if rel.parts[0] not in eligible:
                continue
            dst_item = dst / rel
            if not dst_item.exists():
                diffs.append(f"{rel.as_posix()} (missing)")
            elif src_item.name == "SKILL.md":
                expected = _codex_skill_text(src_item, skill_name=rel.parts[0])
                if dst_item.read_text() != expected:
                    diffs.append(f"{rel.as_posix()} (differs)")
            # Siblings compared by bytes so install-vs-mirror newline skew is
            # detectable here too. `read_text()` applies universal-newline
            # translation, which reads a CRLF mirror copy as identical to its
            # LF source — the blind spot `scripts/sync_plugin_assets.py --check`
            # already closed with the same byte comparison.
            elif dst_item.read_bytes() != src_item.read_bytes():
                diffs.append(f"{rel.as_posix()} (differs)")
        for dst_item in sorted(dst.rglob("*")):
            if "__pycache__" in dst_item.parts:
                continue
            rel = dst_item.relative_to(dst)
            if dst_item.is_dir():
                # An EMPTY dir with no source counterpart is an orphan nothing
                # else reports — git masks empty dirs, and the file walk above
                # only sees files, so it rots in the payload silently. A
                # non-empty orphan already surfaces through its own files.
                is_orphan = (
                    not rel.parts
                    or rel.parts[0] not in eligible
                    or not (src / rel).exists()
                )
                if is_orphan and not any(dst_item.iterdir()):
                    diffs.append(f"{rel.as_posix()} (only in {dst_rel})")
                continue
            if rel.as_posix() == "_goc-bootstrap.sh":
                bootstrap_src = templates_root / "bootstrap" / "_goc-bootstrap.sh"
                if not bootstrap_src.exists():
                    diffs.append(f"{rel.as_posix()} (only in {dst_rel})")
                elif dst_item.read_text() != bootstrap_src.read_text():
                    diffs.append(f"{rel.as_posix()} (differs)")
                continue
            if not rel.parts or rel.parts[0] not in eligible or not (src / rel).exists():
                diffs.append(f"{rel.as_posix()} (only in {dst_rel})")
        if diffs:
            errors.append(
                f"plugin mirror drift: {src_rel} vs {dst_rel}: " + ", ".join(diffs)
            )

    if codex_plugin_root.exists():
        _validate_codex_skill_mirror(codex_plugin_root / "skills")

    for src, dst, exclude in pairs:
        if not src.exists():
            continue
        src_rel = str(src.relative_to(REPO_ROOT))
        dst_rel = str(dst.relative_to(REPO_ROOT))
        if src.is_dir():
            if not dst.exists():
                errors.append(f"plugin mirror: {dst_rel} missing; copy from {src_rel}")
                continue
            diffs = _walk(_DeepDircmp(src, dst), src_rel, dst_rel, exclude=exclude)
            if diffs:
                errors.append(
                    f"plugin mirror drift: {src_rel} vs {dst_rel}: " + ", ".join(diffs)
                )
        else:
            if not dst.exists():
                errors.append(f"plugin mirror: {dst_rel} missing; copy from {src_rel}")
            elif not filecmp.cmp(src, dst, shallow=False):
                errors.append(
                    f"plugin mirror: {dst_rel} differs from {src_rel}; "
                    "re-sync the duplicated file"
                )
    return errors


def validate_card(t: Card, schema: Schema, all_titles: set[str]) -> list[str]:
    errors: list[str] = []
    fm = t.frontmatter

    for f in schema.required_fields:
        if f not in fm:
            errors.append(f"{t.title}: {f}: required field missing")

    if "title" in fm and fm["title"] != t.path.name:
        errors.append(f"{t.title}: title: '{fm['title']}' != dir name '{t.path.name}'")

    if "title" in fm and not re.match(schema.title_pattern, str(fm["title"])):
        errors.append(f"{t.title}: title: does not match {schema.title_pattern!r}")

    if "status" in fm and fm["status"] not in schema.status_values:
        errors.append(f"{t.title}: status: {fm['status']!r} not in {schema.status_values}")

    if "stage" in fm and fm["stage"] not in schema.stage_values:
        errors.append(f"{t.title}: stage: {fm['stage']!r} not in {schema.stage_values}")

    if "contribution" in fm and fm["contribution"] not in schema.contribution_values:
        errors.append(f"{t.title}: contribution: {fm['contribution']!r} not in {schema.contribution_values}")

    if "human_gate" in fm and fm["human_gate"] not in schema.human_gate_values:
        errors.append(f"{t.title}: human_gate: {fm['human_gate']!r} not in {schema.human_gate_values}")

    if "created" in fm and not _is_iso_date(fm["created"]):
        errors.append(f"{t.title}: created: {fm['created']!r} not a valid ISO YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ date")

    closed_at = fm.get("closed_at")
    if closed_at is not None and not _is_iso_date(closed_at):
        errors.append(f"{t.title}: closed_at: {closed_at!r} not null/ISO date/datetime")

    # Cross-field ordering: a card cannot enter a terminal status before it
    # was created. Compare instants (not lexically) so a date-only `created`
    # and a same-day datetime `closed_at` sort correctly. Both parses must
    # succeed — a value that already failed its shape check above is skipped
    # so the comparison never crashes. When either operand is a bare date,
    # only the calendar day is known: compare at day granularity so a
    # same-day close with a sub-day `created` datetime (whose bare-date
    # `closed_at` promotes to that day's midnight) isn't spuriously flagged.
    # Genuine inversions — an earlier `closed_at` day, or a both-datetime
    # intra-day reversal — still fire.
    created_value = fm.get("created")
    if created_value is not None and closed_at is not None:
        created_instant = _waiting_until_instant(created_value)
        closed_instant = _waiting_until_instant(closed_at)
        if created_instant is not None and closed_instant is not None:
            if _is_date_only(created_value) or _is_date_only(closed_at):
                predates = closed_instant.date() < created_instant.date()
            else:
                predates = closed_instant < created_instant
        else:
            predates = False
        if predates:
            errors.append(
                f"{t.title}: closed_at: {closed_at!r} predates created "
                f"{created_value!r} (a card cannot close before it was created)"
            )

    if "definition_of_done" in fm and not isinstance(fm["definition_of_done"], str):
        errors.append(f"{t.title}: definition_of_done: must be a string")

    tags = fm.get("tags") or []
    if not isinstance(tags, list):
        errors.append(f"{t.title}: tags: must be a list")
    else:
        for tag in tags:
            if tag not in schema.canonical_tags:
                errors.append(
                    f"{t.title}: tags: unknown tag '{tag}' — {_UNKNOWN_TAG_REMEDY}"
                )

    status_value = fm.get("status")
    if status_value in TERMINAL_STATUSES:
        if closed_at is None:
            errors.append(f"{t.title}: closed_at: must be set when status={status_value}")
        if status_value == "done" and t.dod_open > 0:
            errors.append(
                f"{t.title}: definition_of_done: status=done with "
                f"{t.dod_open} unchecked {_plural(t.dod_open, 'box', 'boxes')}"
            )
        gate_value = fm.get("human_gate")
        if gate_value not in (None, "none"):
            errors.append(
                f"{t.title}: human_gate: must be 'none' when status={status_value} "
                f"(got {gate_value!r}); run `goc decide` to resolve the gate before closing."
            )
    elif closed_at is not None:
        errors.append(
            f"{t.title}: closed_at: must be null when status is non-terminal"
            f" (status={status_value!r}, closed_at={closed_at!r})"
        )

    summary_error = summary_problem(fm)
    if summary_error is not None and (fm.get("summary") is not None or not t.draft):
        # Absent key is the same defect as present-but-blank, one door over:
        # triage views render a blank row either way. Draft scaffolds are
        # unauthored by definition — flagging an ABSENT summary on them would
        # make every fresh `goc new` red before authoring starts.
        errors.append(f"{t.title}: summary: {summary_error}")

    worker = fm.get("worker")
    if worker is not None:
        if isinstance(worker, str):
            if not worker.strip():
                errors.append(f"{t.title}: worker: must not be empty or whitespace-only")
        elif isinstance(worker, dict):
            if "who" not in worker:
                errors.append(f"{t.title}: worker: mapping must have a 'who' key")
            elif not isinstance(worker.get("who"), str) or not worker["who"].strip():
                errors.append(f"{t.title}: worker: 'who' must be a non-empty, non-whitespace string")
            if "where" in worker and (
                not isinstance(worker.get("where"), str) or not worker["where"].strip()
            ):
                errors.append(
                    f"{t.title}: worker: 'where' must be a non-empty, non-whitespace string"
                )
        else:
            errors.append(f"{t.title}: worker: must be a string or mapping with 'who'")

    if "waiting_on" in fm and fm["waiting_on"] is not None:
        if fm["waiting_on"] not in schema.waiting_on_values:
            errors.append(
                f"{t.title}: waiting_on: {fm['waiting_on']!r} not in {schema.waiting_on_values}"
            )
    if "waiting_until" in fm and fm["waiting_until"] is not None:
        if not _is_iso_date(fm["waiting_until"]):
            errors.append(
                f"{t.title}: waiting_until: {fm['waiting_until']!r} not a valid ISO YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ date"
            )

    if "draft" in fm and fm["draft"] is not None:
        if not isinstance(fm["draft"], bool):
            errors.append(
                f"{t.title}: draft: {fm['draft']!r} must be a boolean (true/false)"
            )
        elif fm["draft"] is True and status_value in TERMINAL_STATUSES:
            errors.append(
                f"{t.title}: draft: true is invalid on a terminal card "
                f"(status={status_value!r}); a closed card cannot be an unauthored scaffold"
            )

    for field in LIST_REL_FIELDS:
        v = fm.get(field) or []
        if v and not isinstance(v, list):
            errors.append(f"{t.title}: {field}: must be a list")
            continue
        for ref in v:
            if ref == t.title:
                errors.append(f"{t.title}: {field}: self-reference '{ref}'")
            elif ref not in all_titles:
                errors.append(f"{t.title}: {field}: references unknown title '{ref}'")

    superseded_by = fm.get("superseded_by") or []
    if isinstance(superseded_by, list) and superseded_by and status_value != "superseded":
        errors.append(
            f"{t.title}: superseded_by: non-empty requires status: superseded "
            f"(status={status_value!r})"
        )
    if status_value == "superseded" and not superseded_by:
        errors.append(
            f"{t.title}: status: superseded requires non-empty superseded_by "
            f"(forward routing pointer; set via `goc status {t.title} superseded --by <new>`)"
        )

    return errors


def validate_bidirectional_edges(cards: list[Card]) -> list[str]:
    """Enforce that advances↔advanced_by and supersedes↔superseded_by
    edges are mutually consistent.

    A.advances=[B] requires B.advanced_by to contain A; the inverse must
    also hold. The same invariant applies to supersedes/superseded_by:
    A.superseded_by=[B] requires B.supersedes to contain A. Half-edges
    are an integrity bug — surface them so they can be repaired.
    """
    return [edge.message for edge in find_half_edges(cards)]


def validate_supersedes_targets(cards: list[Card]) -> list[str]:
    """Enforce that every card in `supersedes` is itself `status: superseded`.

    The record axis treats `supersedes` as the typed forward pointer that
    replaces a closed card. A card cannot supersede something that is not
    actually closed-as-replaced; otherwise the link is meaningless. This
    check runs in `goc validate` and fires once per dangling-status pair.
    """
    by_title = {t.title: t for t in cards}
    errors: list[str] = []
    for t in cards:
        refs = t.frontmatter.get("supersedes") or []
        if not isinstance(refs, list):
            errors.append(
                f"{t.title}: supersedes: must be a list, got "
                f"{type(refs).__name__} value={refs!r}; a bare-string "
                f"scalar is iterated character-by-character and silently "
                f"matches single-character titles"
            )
            continue
        for ref in refs:
            target = by_title.get(ref)
            if target is None:
                continue
            if target.status != "superseded":
                errors.append(
                    f"{t.title}: supersedes: '{ref}' is not status: superseded "
                    f"(target.status={target.status!r}); a typed supersession "
                    f"pointer requires the replaced card to be marked superseded"
                )
    return errors


def validate_superseded_by_targets(cards: list[Card]) -> list[str]:
    """Type-guard `superseded_by`: it must be a list, not a bare string.

    A bare-string scalar is iterated character-by-character and silently
    matches single-character titles, so it earns a distinct diagnostic
    rather than the generic "must be a list" message — symmetric with the
    same guard in `validate_supersedes_targets`.

    The forward routing target may carry ANY status. A supersession's
    successor is the live work that replaces the old card, and that work
    is *meant to be completed* — so a `superseded_by` pointer legitimately
    lands on a `done` card (the replacement finished: the walk has reached
    the resolution, not a dead end), a `superseded` card (the chain routes
    onward through that card's own `superseded_by`), or a live
    `open`/`active` card. Requiring a *live* target would make the
    successor of every supersession permanently un-closeable and would
    contradict the record-axis contract (AGENTS.md: edges are walked and
    integrity enforced "regardless of either endpoint's status").
    Referential integrity — the target must *exist* — is enforced
    generically for every relationship field in `validate_card`.
    """
    errors: list[str] = []
    for t in cards:
        refs = t.frontmatter.get("superseded_by") or []
        if not isinstance(refs, list):
            errors.append(
                f"{t.title}: superseded_by: must be a list, got "
                f"{type(refs).__name__} value={refs!r}; a bare-string "
                f"scalar is iterated character-by-character and silently "
                f"matches single-character titles"
            )
    return errors


def find_half_edges(cards: list[Card]) -> list[HalfEdge]:
    """Return structured bidirectional-edge asymmetries (advances↔advanced_by, supersedes↔superseded_by)."""
    half_edges: list[HalfEdge] = []
    by_title = {t.title: t for t in cards}
    for t in cards:
        for field, inverse in INVERSE_REL.items():
            v = t.frontmatter.get(field) or []
            if not isinstance(v, list):
                continue
            for ref in v:
                other = by_title.get(ref)
                if other is None:
                    continue
                inverse_list = other.frontmatter.get(inverse) or []
                if not isinstance(inverse_list, list):
                    inverse_list = []
                if t.title not in inverse_list:
                    half_edges.append(HalfEdge(t.title, field, ref, inverse))
    return half_edges


def detect_advance_cycles(cards: list[Card]) -> list[str]:
    """Return cycle errors in the advances (value-flow) graph.

    Walks `advances`, the field read by `_would_create_advance_cycle` (the
    guard `goc advance`, `goc new` and `goc repair-edges` consult before
    writing an edge) and by the `compute_values` priority walk.
    `advanced_by` holds the same edges only on a deck without half-edges,
    so a gate walking it disagreed with the guard wherever a cycle's edges
    were recorded on one side only. A cycle recorded only in `advanced_by`
    is read by neither walker: its half-edges fail validation on their own,
    and `goc repair-edges` refuses the reverse half that would close it in
    `advances`.
    """
    by_title = {t.title: t for t in cards}
    errors: list[str] = []
    for start in cards:
        seen: set[str] = set()
        stack: list[str] = [start.title]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            t = by_title.get(cur)
            if t is None:
                continue
            advances = t.frontmatter.get("advances") or []
            if not isinstance(advances, list):
                continue
            for a in advances:
                if a == start.title and cur != start.title:
                    errors.append(f"{start.title}: advances: cycle detected through {cur} → {a}")
                stack.append(a)
    return errors


def _would_create_advance_cycle(cards: list[Card], title: str, advancer: str) -> bool:
    """Return True if adding `title.advanced_by += advancer` would create a cycle.

    The proposed edge is advancer→title in the advances direction.  A cycle
    exists when title can already reach advancer by following existing advances
    edges — closing that path back to advancer would form a loop.
    `detect_advance_cycles` walks the same field, so the guard and the
    `goc validate` gate cannot disagree about a cycle.
    """
    by_title = {c.title: c for c in cards}
    seen: set[str] = set()
    stack: list[str] = [title]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        card = by_title.get(cur)
        if card is None:
            continue
        advances = card.frontmatter.get("advances") or []
        if not isinstance(advances, list):
            continue
        for a in advances:
            if a == advancer:
                return True
            stack.append(a)
    return False


def detect_supersedes_cycles(cards: list[Card]) -> list[str]:
    """Return cycle errors in the supersession (superseded_by) routing graph.

    The forward routing pointer a cold reader follows is `superseded_by`
    (A.superseded_by=[B] means "A was replaced by B; go to B"). A cycle in
    that graph makes the forward walk non-terminating. Mirror of
    `detect_advance_cycles` over the supersession edge set.
    """
    by_title = {t.title: t for t in cards}
    errors: list[str] = []
    for start in cards:
        seen: set[str] = set()
        stack: list[str] = [start.title]
        while stack:
            cur = stack.pop()
            if cur in seen:
                continue
            seen.add(cur)
            t = by_title.get(cur)
            if t is None:
                continue
            superseded_by = t.frontmatter.get("superseded_by") or []
            if not isinstance(superseded_by, list):
                continue
            for b in superseded_by:
                if b == start.title and cur != start.title:
                    errors.append(f"{start.title}: superseded_by: cycle detected through {cur} → {b}")
                stack.append(b)
    return errors


def _would_create_supersedes_cycle(cards: list[Card], title: str, successor: str) -> bool:
    """Return True if adding `title.superseded_by += successor` would cycle.

    The proposed edge routes title→successor (title was replaced by
    successor). A cycle exists when successor can already reach title by
    following existing `superseded_by` edges — closing that path back to
    title would form a loop in the forward-routing graph. Analog of
    `_would_create_advance_cycle` for the supersession edge set.
    """
    by_title = {c.title: c for c in cards}
    seen: set[str] = set()
    stack: list[str] = [successor]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen.add(cur)
        card = by_title.get(cur)
        if card is None:
            continue
        succs = card.frontmatter.get("superseded_by") or []
        if not isinstance(succs, list):
            continue
        for s in succs:
            if s == title:
                return True
            stack.append(s)
    return False


@dataclass(frozen=True)
class BlockerWarning:
    klass: str
    card: str
    detail: str

    @property
    def message(self) -> str:
        return f"WARN {self.klass} {self.card}: {self.detail}"


def validate_waiting_overlay(cards: list[Card], *, today: "date | datetime | None" = None) -> list[BlockerWarning]:
    """Surface elapsed-wait impediments — the Kanban SLE escalation signal.

    A non-terminal card whose `waiting_until` is in the past has overrun
    its expected return; the wait is no longer plausibly self-clearing
    and should be re-triaged. Closed cards are exempt (the historical
    date is a record, not an SLE) — `goc wait` refuses closed cards, so
    the only overlay goc leaves on one is carried over from its live state.

    The elapsed test uses the same full-timestamp comparison as
    `waiting_impedes`: a datetime-form wait is not reported as overdue
    until its named instant actually passes, so the read guard and this
    validator agree on when a deferral has elapsed.
    """
    now = _now_instant(today)
    warnings: list[BlockerWarning] = []
    for c in cards:
        if c.status in TERMINAL_STATUSES:
            continue
        until = c.waiting_until
        if until is None:
            continue
        # Skip values the frontmatter validator already rejects rather than
        # parsing them by prefix-truncation: a garbage value like
        # "2026-05-20xx" would otherwise turn into a valid past date and emit
        # a spurious WAITING_OVERDUE. The invalid shape is surfaced by the
        # main frontmatter validation, not here.
        until_dt = _waiting_until_instant(until)
        if until_dt is None:
            continue
        if until_dt > now:
            continue
        reason = c.waiting_on or "deferred"
        warnings.append(BlockerWarning(
            "WAITING_OVERDUE",
            c.title,
            f"waiting_on={reason} waiting_until={_format_waiting_until_for_message(until)} "
            f"elapsed {_format_elapsed(now - until_dt)} ago — re-triage or clear",
        ))
    return warnings


CASCADE_ROOT_THRESHOLD = 3
BACKWARDS_EPIC_MIN_TARGETS = 2


def validate_epic_edge_direction(cards: list[Card]) -> list[BlockerWarning]:
    """Advisory hint for the backwards-aggregation-epic signature.

    Canonical aggregation: a child has `child.advances: [epic]`, so the
    epic aggregates upward via `advanced_by`. The intuitive-but-wrong
    shape is `epic.advances: [children]`, which (1) defeats the value
    law (children don't inherit the epic's value) and (2) trips a
    spurious `advanced-by-closed` FAIL on every child at attest time.
    See `Skill(card-schema)` "Coordinating cards — aggregation epic vs
    governing cluster" for the three-way fork and the fix options.

    Heuristic: a non-terminal card with at least
    BACKWARDS_EPIC_MIN_TARGETS resolved `advances` targets where the
    *majority* are strictly lower contribution (higher
    CONTRIBUTION_ORDER number) than the card itself. Uses the
    contribution gradient — not a bare `advances ≥ N` count — so
    legitimate hubs that advance equal-or-higher contribution targets
    pass clean.

    Fix suggestion is shape-sensitive:

    - `human_gate == "decision"` (governing cluster — closes on its own
      deliverable) → drop the edge, group with a shared tag.
    - otherwise (aggregation epic — closes when its children close) →
      flip to `child.advances:[card]`.

    Advisory only: the message is emitted but does not contribute to
    `validate`'s exit code.
    """
    by_title = {c.title: c for c in cards}
    warnings: list[BlockerWarning] = []
    for c in cards:
        if c.status in TERMINAL_STATUSES:
            continue
        targets = c.frontmatter.get("advances") or []
        if not isinstance(targets, list):
            continue
        resolved = [by_title[t] for t in targets if t in by_title]
        if len(resolved) < BACKWARDS_EPIC_MIN_TARGETS:
            continue
        own_rank = CONTRIBUTION_ORDER.get(c.contribution)
        if own_rank is None:
            continue
        lower = [
            t for t in resolved
            if CONTRIBUTION_ORDER.get(t.contribution, own_rank) > own_rank
        ]
        if len(lower) * 2 <= len(resolved):
            continue
        sample = ", ".join(f"{t.title}({t.contribution})" for t in lower[:3])
        if c.human_gate == "decision":
            fix = (
                "card looks like a governing cluster (human_gate: decision) — "
                "drop the edge and group via a shared tag"
            )
        else:
            fix = (
                "if closure waits on the work, flip to `child.advances:[card]` "
                "(`goc unadvance <card> --by <child>` then `goc advance <child> "
                "--by <card>`); if card closes on its own deliverable, drop the "
                "edge and use a shared tag"
            )
        warnings.append(BlockerWarning(
            "BACKWARDS_EPIC_EDGE",
            c.title,
            f"contribution={c.contribution} but advances targets are "
            f"predominantly lower: [{sample}] — likely backwards aggregation "
            f"epic. Fix: {fix}. See Skill(card-schema) 'Coordinating cards'.",
        ))
    return warnings


def validate_blocker_coherence(cards: list[Card]) -> list[BlockerWarning]:
    """Return the advisory warnings read off the `advanced_by` graph.

    Three warning classes; none contributes to `validate`'s exit code.

    The first two are migration aids for the retired `status: blocked`
    (`Skill(card-schema)` reference.md § Three-axis model) and fire only on
    a card still stored that way:

    - STALE_BLOCKED: `status: blocked` with `advanced_by` non-empty whose
      entries all sit in TERMINAL_STATUSES. No prereq is left to wait for,
      so the card should flip to `open`. A card never needs a status for an
      open prereq either: it stays `open` and pullable (`card_is_ready`
      does not read prereqs), and derived dependency-readiness
      (`dependency_blocked`) shows the prereq as an advisory "awaiting"
      line that clears itself when the last one closes.
    - ORPHAN_BLOCKED: `status: blocked` with empty `advanced_by` and
      `human_gate == "none"`. The real blocker is body-only and invisible
      to graph walkers. Suppressed for raised gates because the gate
      itself already names the bottleneck (Option B from the spec, extended
      from `decision` to any raised gate).

    The third does not depend on the legacy value and outlives the migration:

    - CASCADE_CHAIN_ROOT: a live card (not terminal, not a draft) with a
      raised `human_gate` whose closure holds up at least
      CASCADE_ROOT_THRESHOLD other live cards. It is a closure-gate signal:
      the `advanced-by-closed` check keeps a card from closing while any
      `advanced_by` entry is non-terminal, and a gated card cannot close
      until a human lowers its gate, so every live card reachable down
      `advanced_by` edges from the root waits on that one human action
      (Lean Andon — surface the cord, not the leaf). `active`, gated,
      waiting and legacy `blocked` descendants all count; none of them can
      close first. The walk neither counts nor passes through a terminal
      card (a closed prereq holds nothing up) or a draft (an unauthored
      scaffold is not yet real work, the rule `card_is_draft` sets for
      every queue surface), and a terminal or draft card is never a root.
    """
    by_title = {c.title: c for c in cards}
    warnings: list[BlockerWarning] = []

    # Reverse adjacency: title -> [cards that list title in their advanced_by].
    # A card is "downstream of X" when X advances it; equivalently, X.title
    # appears in card.advanced_by.
    unblocks: dict[str, list[str]] = {c.title: [] for c in cards}
    for c in cards:
        prereqs = c.frontmatter.get("advanced_by") or []
        if not isinstance(prereqs, list):
            continue
        for prereq in prereqs:
            if prereq in unblocks:
                unblocks[prereq].append(c.title)

    for c in cards:
        if c.status != "blocked":
            continue
        blockers = c.frontmatter.get("advanced_by") or []
        if not isinstance(blockers, list):
            blockers = []
        if not blockers:
            if c.human_gate == "none":
                warnings.append(BlockerWarning(
                    "ORPHAN_BLOCKED",
                    c.title,
                    "status: blocked with empty advanced_by and human_gate: none "
                    "(hoist blocker into advanced_by, raise the gate, or unblock)",
                ))
            continue
        blocker_statuses = [(b, by_title[b].status) for b in blockers if b in by_title]
        if blocker_statuses and all(s in TERMINAL_STATUSES for _, s in blocker_statuses):
            detail = ", ".join(f"{b}={s}" for b, s in blocker_statuses)
            warnings.append(BlockerWarning(
                "STALE_BLOCKED",
                c.title,
                f"all advanced_by entries inactive: [{detail}]",
            ))

    def live(card: Card) -> bool:
        return card.status not in TERMINAL_STATUSES and not card_is_draft(card)

    for root in cards:
        if root.human_gate == "none" or not live(root):
            continue
        cluster: set[str] = set()
        stack = list(unblocks.get(root.title, []))
        while stack:
            title = stack.pop()
            # A cycle back to the root is already a validate ERROR
            # (`detect_advance_cycles`); it must not count the root as
            # one of the cards it holds up.
            if title in cluster or title == root.title:
                continue
            descendant = by_title.get(title)
            if descendant is None or not live(descendant):
                continue
            cluster.add(title)
            stack.extend(unblocks.get(title, []))
        if len(cluster) >= CASCADE_ROOT_THRESHOLD:
            warnings.append(BlockerWarning(
                "CASCADE_CHAIN_ROOT",
                root.title,
                f"{len(cluster)} {_plural(len(cluster), 'card')} cannot close "
                f"until this one does (gate={root.human_gate})",
            ))

    return warnings


def validate_dod_method_tags(cards: list[Card]) -> list[BlockerWarning]:
    """Surface DoD checkboxes that lack a method-class tag prefix.

    Each DoD item should declare its closure semantic with a one-token
    colon-suffixed prefix — TDD / EMPIRICAL / MECHANICAL / PROCESS — so a
    cold reader can tell a must-pass assertion from a must-run-and-record
    experiment without parsing prose. Warning-only and migration-safe:
    legacy untagged cards stay valid; the warning only nudges new
    authorship. Closed cards are exempt (historical record, not live
    authoring). See Skill(card-schema) "DoD method tags".
    """
    warnings: list[BlockerWarning] = []
    for c in cards:
        if c.status in TERMINAL_STATUSES:
            continue
        untagged = untagged_dod_items(c.frontmatter.get("definition_of_done") or "")
        if not untagged:
            continue
        sample = "; ".join(item[:50] for item in untagged[:3])
        more = f" (+{len(untagged) - 3} more)" if len(untagged) > 3 else ""
        warnings.append(BlockerWarning(
            "UNTAGGED_DOD_ITEM",
            c.title,
            f"{len(untagged)} DoD item(s) lack a method tag "
            f"(TDD:/EMPIRICAL:/MECHANICAL:/PROCESS:): [{sample}]{more}",
        ))
    return warnings


def validate_decision_verdict_coherence(cards: list[Card]) -> list[BlockerWarning]:
    """Surface the self-contradiction `goc decide` leaves behind on an in-place
    re-scope: a resolved `## Decision` that re-scopes/reverses a prior verdict
    while the card's summary or a body banner still asserts that (negative)
    verdict.

    Advisory only — never contributes to `validate`'s exit code. The trigger is
    deliberately narrow to stay low-false-positive: the recorded decision must
    *literally* contain re-scope/reversal language (`rescope_marker`), AND a
    strong negative-verdict token (`negative_verdict`) must survive in the
    summary or a `> …` banner. Both skip a token that only names something — a
    status in a list or after a status cue, a code span, a card slug — so a
    summary that names the `disproved` status states no verdict. Terminal cards
    are exempt — a `disproved` card legitimately states a negative verdict. The
    decide-time reconciliation reminder is the point-of-action guard; this
    validator is the safety net for the record (a re-scope recorded before the
    reminder existed, or one whose operator skipped the reconciliation). See
    goc-decide-leaves-stale-verdict-content-when-recording-a-rescope.
    """
    warnings: list[BlockerWarning] = []
    for c in cards:
        if c.status in TERMINAL_STATUSES:
            continue
        decision_text = extract_resolved_decision_text(c.body)
        if not decision_text or not rescope_marker(decision_text):
            continue
        surfaces = [c.summary or "", *_body_banner_lines(c.body)]
        hit = next((m for m in map(negative_verdict, surfaces) if m), None)
        if hit is None:
            continue
        warnings.append(BlockerWarning(
            "DECISION_CONTRADICTS_VERDICT",
            c.title,
            f"resolved ## Decision re-scopes/reverses a prior verdict, but the "
            f"summary/banner still asserts it (token: {hit.group(0)!r}) — "
            f"reconcile the summary/banner, or supersede+create instead",
        ))
    return warnings


# Body lines only a copy of card text produces. A rewrite that locates its edit
# in the whole README instead of in the body splices the frontmatter into the
# body: a 2026-08-24 hygiene pass searched for `## Decision required`, matched
# the DoD line quoting it first, and left a DoD fragment, the `---` closer and a
# stale second body behind the new one — which `goc validate` passed for two
# months (goc-validate-accepts-a-card-body-that-carries-a-second-copy-of-the-frontmatter).
# Each shape is one that wrapped prose does not produce: a key line holds a
# single value token (a block-scalar header for the DoD), and a DoD item sits at
# the two-space block indent `_emit_block_field` writes, with a method tag — a
# body's own checklist sits at column 0. `status:` and `waiting_until:` stay out:
# both open wrapped prose lines in this repo's deck.
BODY_FRONTMATTER_KEY_LINE = re.compile(
    r"^(?:(?:title|human_gate): \S+"
    r"|definition_of_done: [|>](?:[1-9][-+]?|[-+][1-9]?)?)[ \t]*$"
)
BODY_DOD_ITEM_LINE = re.compile(
    r"^  - \[[ xX]\] (?:" + "|".join(DOD_METHOD_TAGS) + r"): "
)
BODY_H1_LINE = re.compile(r"^# ")


def frontmatter_copy_lines(body: str) -> list[str]:
    """Body lines, outside fenced code blocks, that repeat card text: a
    frontmatter key line, a DoD item at the frontmatter's block indent, or an
    H1 repeating the body's first H1 (the head of a second body copy).

    A second H1 with different text is a legitimate, if unusual, body layout
    and is not reported. Fenced lines are skipped through `_dod_fenced_mask`,
    so a card that shows frontmatter inside a code block stays silent.
    """
    lines = body.splitlines()
    fenced = _dod_fenced_mask(lines)
    hits: list[str] = []
    first_h1: str | None = None
    for line, in_fence in zip(lines, fenced):
        if in_fence:
            continue
        if BODY_FRONTMATTER_KEY_LINE.match(line) or BODY_DOD_ITEM_LINE.match(line):
            hits.append(line)
        elif BODY_H1_LINE.match(line):
            if first_h1 is None:
                first_h1 = line.strip()
            elif line.strip() == first_h1:
                hits.append(line)
    return hits


def validate_body_repeats_frontmatter(cards: list[Card]) -> list[BlockerWarning]:
    """Surface a card body that carries a copy of card text outside a code fence.

    Advisory only — never contributes to `validate`'s exit code: a card may
    show frontmatter on purpose, and fencing it is how it says so. Unlike the
    other advisory classes, terminal cards are checked too: this one guards the
    record itself, and a closed card's body is that record. The first deck-wide
    run found a closed card whose H1 and leading sections a frontmatter re-emit
    had dropped.
    """
    warnings: list[BlockerWarning] = []
    for c in cards:
        hits = frontmatter_copy_lines(c.body)
        if not hits:
            continue
        sample = "; ".join(line.strip()[:50] for line in hits[:3])
        more = f" (+{len(hits) - 3} more)" if len(hits) > 3 else ""
        warnings.append(BlockerWarning(
            "BODY_REPEATS_FRONTMATTER",
            c.title,
            f"{len(hits)} body line(s) outside a code fence repeat the "
            f"frontmatter or the H1: [{sample}]{more} — a rewrite likely "
            f"spliced card text into the body; repair it from the README's "
            f"git history, or fence the lines if they are an example",
        ))
    return warnings


# ────────────────────────────────────────────────────────────────────────────
# Filtering + sorting

# Enum membership/order constants derive from schema.yaml — the documented
# single source of truth — so a value added to (or reordered in) the schema
# flows here without a parallel literal edit. Hardcoding these is the drift
# family closed by `schema-enum-surfaces-keep-drifting-into-hardcoded-literals`;
# `tests/test_schema_enum_surface_parity.py` guards against re-introducing one.
# TERMINAL_STATUSES is NOT a schema enum: "terminal" is a semantic subset
# (closure-bearing statuses) the schema does not declare, so it stays a literal.
_ENUM_SCHEMA = load_schema()
STATUS_VALUES = tuple(_ENUM_SCHEMA.status_values)
STATUS_FILTER_VALUES = (*STATUS_VALUES, "all")
MUTABLE_STATUS_VALUES = tuple(status for status in STATUS_VALUES if status != "done")
TERMINAL_STATUSES = frozenset({"done", "disproved", "superseded"})
CONTRIBUTION_ORDER = {c: i for i, c in enumerate(_ENUM_SCHEMA.contribution_values)}
# schema stage_values carries a YAML `null` first entry (the "no stage" state);
# STAGE_ORDER renders it as the string "null" the CLI/filters compare against.
STAGE_ORDER = ["null" if v is None else v for v in _ENUM_SCHEMA.stage_values]


def dependency_blockers(card: Card, by_title: dict[str, Card]) -> list[str]:
    """Return the subset of `card.advanced_by` whose status is non-terminal.

    A non-empty list means the card is dependency-blocked: at least one
    upstream prereq has not reached a terminal status yet. Unknown titles
    are treated as non-terminal (a dangling reference is conservatively
    a blocker until the validator reconciles it).
    """
    blockers: list[str] = []
    prereqs = card.frontmatter.get("advanced_by") or []
    if not isinstance(prereqs, list):
        return []
    for prereq in prereqs:
        upstream = by_title.get(prereq)
        if upstream is None or upstream.status not in TERMINAL_STATUSES:
            blockers.append(prereq)
    return blockers


def dependency_blocked(card: Card, by_title: dict[str, Card]) -> bool:
    """True iff the card has at least one non-terminal `advanced_by` prereq.

    Derived from the advances graph at read time — no stored `blocked`
    status required. A card self-clears the moment its last prereq closes.
    """
    return bool(dependency_blockers(card, by_title))


def dependency_advisory(
    card: Card, by_title: dict[str, Card], queue_only: bool = False
) -> tuple[list[str], bool]:
    """Liveness-gated dependency advisory for the renderers.

    The "awaiting: X — you may start" advisory is a *display* of
    `dependency_blockers` / `dependency_blocked` that is meaningless on
    a terminal card: a `done`/`disproved`/`superseded` card never
    "starts", so a leftover advisory is just stale noise (and shipped as
    a bug twice — once each in the table and JSON renderers). This helper
    applies the `status not in TERMINAL_STATUSES` gate once so every
    renderer consumes a pre-gated result instead of re-inlining it.

    The advisory is gated along two independent status dimensions:

    1. **Terminal gate** (default, `queue_only=False`) — never show it on
       a terminal card. The machine surface (`render_json`) consumes this
       form: it exposes the raw advisory plus a separate, status-gated
       `ready` field.
    2. **Open-only slice** (`queue_only=True`) — additionally suppress the
       advisory on `active` cards. "You may start" is a pull-queue hint
       with no audience once a card is claimed, so the two human-facing
       renderers (`render_table`, `render_board`'s `card_cell`) consume
       this stricter form. Centralized here so the slice cannot drift into
       a per-renderer copy again (it already shipped one bug per
       un-centralized dimension).

    Returns `([], False)` for terminal cards (and, when `queue_only`, for
    any non-open card), else `(blockers, bool(blockers))`.
    """
    if card.status in TERMINAL_STATUSES:
        return [], False
    if queue_only and card.status != "open":
        return [], False
    blockers = dependency_blockers(card, by_title)
    return blockers, bool(blockers)


# Generated by `goc new`; see `_cmd_new`. Each is a whole line of the scaffold:
# the DoD's only item and the body's only paragraph.
SCAFFOLD_DOD_PLACEHOLDER = "- [ ] (replace with real criteria)"
SCAFFOLD_BODY_PLACEHOLDER = "(write the design doc here)"


def scaffold_placeholders_left(card: Card) -> list[str]:
    """The parts of the card that still hold their `goc new` placeholder:
    `["DoD", "body"]` for an untouched scaffold, one of them for a card that
    is half authored, `[]` once both are written.

    A part counts as unwritten while one of its lines IS the placeholder
    line, so a card that quotes the placeholder inside a sentence (as cards
    about the scaffold do) is not mistaken for an unwritten one.

    Its one consumer is `goc publish` (`_cmd_publish`), which asks it only of a
    card `card_is_draft` has already flagged and refuses to release the draft
    while EITHER part is left: a published card with the placeholder DoD has no
    closure contract, one with the placeholder body no briefing, and both are
    pullable. It is not part of the draft gate: `card_is_draft` reads the flag
    alone (its docstring says why). So an unflagged card that still carries the
    placeholders — scaffolded before the flag existed, or with the flag
    stripped by hand — is ordinary queue work: listed, pullable and
    supersedable like any authored card."""

    def holds(text: str, placeholder: str) -> bool:
        return any(line.strip() == placeholder for line in text.splitlines())

    dod = card.frontmatter.get("definition_of_done", "")
    dod_str = dod if isinstance(dod, str) else ""
    left = []
    if holds(dod_str, SCAFFOLD_DOD_PLACEHOLDER):
        left.append("DoD")
    if holds(card.body, SCAFFOLD_BODY_PLACEHOLDER):
        left.append("body")
    return left


def card_is_draft(card: Card) -> bool:
    """True iff the card carries the explicit `draft: true` flag — an unauthored
    scaffold not yet released to the deck. `goc new` stamps it; it clears on
    `goc publish` / `goc status active` / `goc done`.

    The single "not yet real" predicate consulted by the terminal-transition
    guard (`_cmd_status`), the auto_commit filter (`_git_auto_commit`), and the
    queue / scheduler / table / board / json surfaces — so the rule is defined
    once and cannot drift per call site, exactly like `waiting_impedes`.

    Keyed on the flag ALONE, deliberately NOT on `scaffold_placeholders_left`: a
    card that is claimed (`active`) or closed before its body is filled in has
    already cleared the flag, and its claim/closure MUST stay visible and
    committable — a lingering placeholder body must not silently re-hide it. The
    placeholder check instead guards `goc publish` (refusing to release a card
    whose DoD or body is still the placeholder), which is a different question
    than "is this queue/commit visible."""
    return card.draft


# The mark a draft carries after its title in both human views: the table's
# TITLE cell and the board's card cell. Both key it on `card_is_draft` alone,
# the predicate behind the `--json` `draft` field, so a card is marked in one
# view iff it is marked in the other and flagged in JSON. `goc --status all`
# is the one table that lists drafts, and it is the view create-card dedups
# against with `grep`, so the mark sits on the row itself at every verbosity.
DRAFT_MARKER = "✎"


def summary_problem(frontmatter: dict) -> str | None:
    """Why `summary` fails the published-card contract, or None when it holds.

    The single rule behind `validate`'s summary errors AND the draft-release gate
    of `publish` / `status active` / `done` — defined once, so a verb can never
    release a card that the next `goc validate` rejects.
    """
    value = frontmatter.get("summary")
    if value is None:
        return "missing — required on published cards"
    if not isinstance(value, str):
        return "must be a string"
    if not value.strip():
        return "must not be empty or whitespace-only"
    return None


def summary_release_error(card: Card) -> str | None:
    """Refusal text when releasing this card from draft would leave it without a
    valid summary; None when the card is no draft or its summary holds.

    Only the draft → published transition is gated: the verb must not create a
    validate-red card. Cards that never were drafts (hand-written) keep
    `validate` as their net instead of becoming unclaimable here.
    """
    if not card_is_draft(card):
        return None
    problem = summary_problem(card.frontmatter)
    if problem is None:
        return None
    return (
        f"ERROR: {card.title}: summary: {problem}. Releasing the card from draft "
        f"would leave `goc validate` red — add a one-line `summary:` (what + why) "
        f"to the frontmatter first."
    )


def _dir_birth_time(path: Path) -> datetime | None:
    """When `path` was created, as its filesystem records it; None when unknown.

    `os.stat` exposes it as `st_birthtime` on macOS, the BSDs and Windows. On
    Linux Python does not, so ask coreutils `stat`, which reads it through
    statx; a filesystem that keeps no birth time answers 0.
    """
    try:
        birth = getattr(os.stat(path), "st_birthtime", None)
    except OSError:
        return None
    if birth:
        return datetime.fromtimestamp(birth, tz=timezone.utc)
    try:
        r = subprocess.run(["stat", "-c", "%W", str(path)], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    value = r.stdout.strip()
    if r.returncode != 0 or not value.isdigit() or int(value) == 0:
        return None
    return datetime.fromtimestamp(int(value), tz=timezone.utc)


def _first_commit_time(path: Path) -> datetime | None:
    """Author time of the commit that first added `path`, following renames;
    None outside git, for an untracked file, or when git does not answer."""
    try:
        r = subprocess.run(
            ["git", "log", "--follow", "--diff-filter=A", "--format=%aI", "--", path.name],
            capture_output=True, text=True, cwd=str(path.parent), timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    stamps = [line.strip() for line in r.stdout.splitlines() if line.strip()]
    if r.returncode != 0 or not stamps:
        return None
    try:
        return datetime.fromisoformat(stamps[-1]).astimezone(timezone.utc)
    except ValueError:
        return None


@dataclass(frozen=True)
class CreatedRestore:
    """A `created:` stamp recovered from evidence, ready to write back."""

    stamp: str
    source: str

    def apply(self, text: str) -> str:
        return mutate_frontmatter_field(text, "created", _yaml_inline(self.stamp))

    def note(self, title: str) -> str:
        return (
            f"{title}: created: restored {self.stamp} from {self.source} "
            f"(README.md had been rewritten without the stamp `goc new` wrote)"
        )


def created_restore(card: Card, card_dir: Path) -> tuple[CreatedRestore | None, str | None]:
    """`(restore, None)` when the card lost its `created:` stamp and evidence
    recovers it, `(None, refusal)` when nothing records when it was filed, and
    `(None, None)` when the card still carries the field.

    An agent that fills a `goc new` scaffold by rewriting README.md wholesale —
    easy with a write tool that needs no prior read — drops the generated stamp,
    and only `validate` would notice, long after the session that filed the card.
    The verbs that write a card back restore it from the card directory's birth
    time and the commit that first added README.md. Each bounds the filing time
    from above (a later checkout is born after the filing; a commit cannot
    predate its file), so the earlier one is kept. The current time is never
    written: it is not when the card was created.
    """
    if "created" in card.frontmatter:
        return None, None
    evidence = [
        (when, source)
        for when, source in (
            (_dir_birth_time(card_dir), "the card directory's birth time"),
            (_first_commit_time(card_dir / "README.md"), "the commit that first added README.md"),
        )
        if when is not None
    ]
    if not evidence:
        return None, (
            f"ERROR: {card.title}: created: required field missing — README.md was "
            f"rewritten without the stamp `goc new` wrote, and neither a directory "
            f"birth time nor a commit records when the card was filed. Set `created:` "
            f"only from a record of the filing and never from the current time; "
            f"without one, report the card instead of guessing."
        )
    when, source = min(evidence, key=lambda item: item[0])
    return CreatedRestore(when.strftime("%Y-%m-%dT%H:%M:%SZ"), source), None


def card_is_ready(card: Card, by_title: dict[str, Card], *, include_drafts: bool = False) -> bool:
    """Composite "ready-to-pull" predicate used by next-card / pull-card.

    Ready iff `status == open` AND not a draft scaffold (`card_is_draft`)
    AND `human_gate == none` AND no active impediment overlay (`waiting_on`
    unset, `waiting_until` absent or past).

    `include_drafts` suppresses the draft conjunct alone, leaving the other
    three intact — the readiness counterpart of `filter_cards`' flag of the
    same name, and threaded from it. It exists so the zero-match reporting
    path can ask "what would `--ready` have matched if drafts counted as
    authored?" without restating a predicate this docstring insists lives in
    one place. No production queue passes it: readiness itself is unchanged.

    Non-terminal `advanced_by` prereqs do NOT block readiness — an
    `advances` edge is a "should be done first" (value-flow + closure
    gate + soft priority bias), not a "must wait to start". The hard
    "must wait to start" signal is the explicit impediment overlay
    (`waiting_on` / `waiting_until`). See `dependency_blockers` /
    `dependency_blocked`, which remain as advisory display only.

    Paired with `card_is_workable_for_scheduler` — the queue axis vs.
    the scheduler axis. A future axis added here must be added there in
    the same edit; `tests/test_scheduler_workable_predicate_coupling.py`
    fails loud on drift.
    """
    if card.status != "open":
        return False
    if card_is_draft(card) and not include_drafts:
        return False
    if card.human_gate != "none":
        return False
    if waiting_impedes(card):
        return False
    return True


def card_is_workable_for_scheduler(card: Card) -> bool:
    """True iff a descendant may amplify an ancestor's GRPW value.

    Mirrors `card_is_ready` for the scheduler axis: `card_is_ready`
    minus the `status == "open"` clause. `active` descendants stay
    workable because the scheduler walks live work, not just queueable
    work; a terminal, impediment-hidden, or human-gate-parked descendant
    contributes zero to a live ancestor's priority and is pruned.

    Consulted by both descendant-walk sites — `value_for` in
    `compute_values` and `live_direct` in `sort_default` — so the
    live-AND-workable rule is defined once. A future axis added to
    `card_is_ready` must be added here in the same edit;
    `tests/test_scheduler_workable_predicate_coupling.py` enforces this
    invariant.
    """
    if card.status in TERMINAL_STATUSES:
        return False
    if card_is_draft(card):
        return False
    if card.human_gate != "none":
        return False
    if waiting_impedes(card):
        return False
    return True


def waiting_impedes(card: Card, *, today: "date | datetime | None" = None) -> bool:
    """True iff the card carries an active impediment overlay.

    Two stored signals contribute:

    - A `waiting_on` reason without an elapsed `waiting_until` means the
      block is ongoing (no expected return date, or the date is in the
      future) and the card is hidden from queues.
    - A `waiting_until` in the future implies a `deferred` wait and
      hides the card until that instant passes.

    When `waiting_until` is in the past (elapsed), the card RE-ENTERS the
    queue with no manual action — the elapsed-wait is then surfaced
    separately by `validate_waiting_overlay` as an SLE escalation signal.

    `waiting_until` is compared at full timestamp precision: a datetime
    shape (`YYYY-MM-DDTHH:MM:SSZ`) clears at its named instant, not at
    the start of its civil day. A bare date `YYYY-MM-DD` is midnight UTC,
    so date-only deferrals clear exactly as before. The `today=` hook
    accepts a `date` (the legacy form, read as midnight UTC) or a
    `datetime` (a precise instant) for tests; default is the live clock.
    """
    now = _now_instant(today)
    reason = card.waiting_on
    until = card.waiting_until
    until_dt: datetime | None = None
    until_unparseable = False
    if until is not None:
        until_dt = _waiting_until_instant(until)
        if until_dt is None:
            # Malformed date: a present-but-unparseable waiting_until signals
            # deferral intent we cannot evaluate. Err on the side of impeding
            # so the card is not silently un-deferred — for a bare deferral
            # (no reason) as well as alongside a waiting_on. `goc validate`
            # is the upstream net (rejects calendar-impossible shapes); this
            # is the read-time backstop for pre-validate / hand-edited decks.
            # `_waiting_until_instant` gates on _is_iso_date — not a bare
            # parse try/except — so garbage whose first 10 chars happen to be
            # a valid date ("2026-05-20xx") does not slip past the backstop.
            until_unparseable = True
    if reason is None and until_dt is None:
        return until_unparseable
    if until_dt is None:
        # Reason set, no date — open-ended wait; hide from queue.
        return True
    # Future instant hides; elapsed instant resurfaces the card.
    return until_dt > now


def live_impeded(
    card: Card, *, today: "date | datetime | None" = None, include_drafts: bool = False
) -> bool:
    """True iff the card is *actively* impeded — the "show ⏳" variant.

    `waiting_impedes` reads the overlay alone and deliberately ignores the
    card's own state, so a closed card keeps returning True (closing never
    clears `waiting_on` / `waiting_until`) and so does an unauthored draft
    scaffold. Neither is an actionable wait, so every surface that paints
    an impediment has to add the same two exclusions. Hand-inlining that
    gate has already drifted twice at one call site — once dropping the
    terminal half, once the draft half — so read surfaces route through
    here instead of restating it. See
    `deck/waiting-impedes-callers-reimplement-the-terminal-status-liveness-gate-and-drift/`
    for the wider consolidation (this helper covers the live variant; the
    stricter open-only variant used by `card_is_ready` is still inlined).

    `include_drafts` suppresses the draft conjunct alone, leaving the
    terminal-status and overlay clauses intact — the impediment counterpart
    of the flag `filter_cards` and `card_is_ready` already carry, and the
    third and last axis the draft gate is inlined on. Without it the
    `--waiting` conjunct cannot be evaluated counterfactually at all: it
    short-circuits on the flag before reading the overlay, so a draft that
    IS actively impeded and a draft carrying no overlay whatsoever are
    indistinguishable. Its one user is the zero-match draft recount in
    `_cmd_default`; no production read surface passes it, so what counts as
    impeded is unchanged.
    """
    return (
        card.status not in TERMINAL_STATUSES
        and (include_drafts or not card_is_draft(card))
        and waiting_impedes(card, today=today)
    )


def format_waiting_overlay(card: Card) -> str:
    """Render a live impediment overlay as an operator-facing detail line.

    Echoes the stored fields, matching what `goc wait` and
    `validate_waiting_overlay` already print, in the three shapes the
    overlay can take:

        waiting_on: external (until 2026-12-01)
        waiting_on: external
        waiting_until: 2026-12-01

    Returns `""` when the card carries no live overlay, so callers can
    treat an empty string as "nothing to show". A parseable date goes
    through `_format_waiting_until_for_message` so a datetime overlay is
    not flattened to a bare date. An unparseable one — which
    `waiting_impedes` still treats as impeding — is echoed verbatim and
    labelled, never run through `_date_part`'s 10-character slice: that
    would present `2026-05-20xx` as the clean date `2026-05-20`, the
    truncation
    `deck/waiting-impedes-truncates-malformed-waiting-until-to-a-valid-prefix-date/`
    removed from the read guard.
    """
    if not live_impeded(card):
        return ""
    reason = card.waiting_on
    until = card.waiting_until
    if until is None:
        until_str = ""
    elif _waiting_until_instant(until) is None:
        until_str = f"{until} — malformed"
    else:
        until_str = _format_waiting_until_for_message(until)
    if reason and until_str:
        return f"waiting_on: {reason} (until {until_str})"
    if reason:
        return f"waiting_on: {reason}"
    return f"waiting_until: {until_str}"


# GRPW sort: per-card contribution composes through the `advances` graph
# into a `value` score with Bellman discount γ per hop. See
# deck/goc-rename-blocks-to-advances-and-design-value-sort/ for the
# RCPSP literature precedent (Hartmann 1999) and the May 3 design
# discussion. log-spaced ranks are RICE-derived (Intercom): a `high`
# dominates three `medium`s when both reach the same downstream sink.
# Log-spaced (base-3) ranks derived from contribution order: each level
# dominates three of the next (a `high` outscores three `medium`s reaching
# the same sink). Position 0 is the strongest, so rank = 3^(N-1-index) —
# {high: 9.0, medium: 3.0, low: 1.0} for the shipped three-level enum.
CONTRIBUTION_RANK: dict[str, float] = {
    c: 3.0 ** (len(CONTRIBUTION_ORDER) - 1 - i) for c, i in CONTRIBUTION_ORDER.items()
}
GAMMA = 0.7


_DANGLING_ADVANCES_WARNED: set[tuple[str, str]] = set()


def compute_values(cards: list[Card]) -> dict[str, tuple[float, list[str]]]:
    """Compute (value, top_path) for each card via memoized DFS.

    `value(c) = rank(c) + γ · max(value(d) for d in advances(c))`

    Additive Bellman: a card's value is its own contribution PLUS the
    geometrically-discounted strongest-descendant chain. Chain depth
    is a curation signal — wiring an edge requires anchoring two card
    bodies, so longer chains reflect more validated value-flow. With
    γ=0.7, value is bounded asymptotically by `max_rank / (1 - γ)`
    (≈ 30 for our rank table), so growth is geometric not unbounded.

    Live-and-workable descendants: a descendant is skipped from the
    value walk when it is either (a) terminal in status
    (`done`/`disproved`/`superseded`), (b) carrying an active impediment
    overlay (`waiting_impedes` — a `waiting_on` reason or a future
    `waiting_until`), or (c) parked behind a `human_gate` of `decision`
    or `session`. The prune mirrors every gate in `card_is_ready` (the
    pull-queue predicate) except its `status == "open"` clause —
    `active` descendants stay workable for the scheduler axis. The
    scheduler axis walks `advances` across *live, workable* cards only
    (AGENTS.md "deck as scheduler vs record"). Completed work can no
    longer be unblocked, an impeded descendant cannot be pulled for the
    duration of its wait, and a gate-parked descendant cannot be pulled
    until the human lowers the gate — so none may amplify a live card's
    scheduling priority. Terminal edges belong to the record axis
    instead; the impediment and human-gate prunes are self-clearing (an
    elapsed `waiting_until`, a cleared `waiting_on`, or a `decide-card`
    invocation re-admits the descendant on the next recompute, no manual
    action).

    Switched from saturating-max (`max(own, γ·best)`) on 2026-05-03
    after the formula was identified as making native-high cards lose
    chain-distance signal: `γ × 9 = 6.3 < 9` always meant downstream
    chain depth was invisible past the first high. Additive preserves
    chain influence at all ranks (CPM-like, leaf-favoring) which is
    the right kanban-pull semantic.

    `top_path` traces the argmax descendant chain — used by `-v`
    rendering as the WHY column. For a leaf with no descendants,
    `top_path` is `["self"]`.

    Cycles cannot occur in a deck that passes `goc validate`:
    `detect_advance_cycles` is a gating ERROR and `goc advance` refuses
    cycle-creating edges. The in-progress guard below
    (`if title in in_progress`) is therefore unreachable defensive code
    on any valid deck; it returns the re-entered node's bare rank purely
    to break the recursion. It does NOT compute an order-independent
    per-card-rank fallback — on a (validate-failing) cyclic deck the
    cycle members get values that depend on `cards`/`advances` list
    order — so it must not be relied on as one.
    The `isinstance(..., list)` guard before the descendant walk
    mirrors `find_half_edges` / `validate_card`: a hand-edited bare-string
    `advances` value is treated as an empty edge set, not iterated
    character-by-character (which would emit phantom dangling-edge
    warnings and reach the cycle branch via a chance self-match).
    Unknown advances targets are skipped for the priority math AND
    surfaced once per (card, target) pair as a stderr warning — silent
    skipping let edge rot degrade the value walk unnoticed. Run
    `goc validate` to get the authoritative report.
    """
    by_title = {t.title: t for t in cards}
    cache: dict[str, tuple[float, list[str]]] = {}

    def value_for(title: str, in_progress: set[str]) -> tuple[float, list[str]]:
        if title in cache:
            return cache[title]
        t = by_title.get(title)
        if t is None:
            return (0.0, [])
        own = CONTRIBUTION_RANK.get(t.contribution, 0.0)
        if title in in_progress:
            return (own, ["cycle"])
        in_progress.add(title)
        best = (0.0, [])
        advances = t.frontmatter.get("advances") or []
        if not isinstance(advances, list):
            advances = []
        for dest in advances:
            if dest not in by_title:
                key = (title, dest)
                if key not in _DANGLING_ADVANCES_WARNED:
                    _DANGLING_ADVANCES_WARNED.add(key)
                    print(
                        f"WARN dangling advances edge: {title} → {dest!r} "
                        f"(target card not found; priority math drops the edge). "
                        f"Run 'goc validate' for the authoritative report.",
                        file=sys.stderr,
                    )
                continue
            dest_card = by_title[dest]
            if not card_is_workable_for_scheduler(dest_card):
                # Scheduler axis is live-AND-workable only (AGENTS.md "deck
                # as scheduler vs record"): the prune mirrors every gate in
                # `card_is_ready` except the `status == "open"` clause
                # (`active` descendants stay workable for the scheduler).
                # A terminal descendant can no longer be unblocked; an
                # impeded descendant (active `waiting_on` overlay) cannot be
                # pulled for the duration of its wait; a `human_gate`-parked
                # descendant (decision/session) cannot be pulled until the
                # human lowers the gate. None of the three may amplify a live
                # card's priority — `card_is_ready` already hides them from
                # the queue, and the value walk follows. Both the
                # impediment and human-gate prunes are self-clearing: when
                # `waiting_until` elapses, `waiting_on` is cleared, or the
                # gate is lowered via `decide-card`, the descendant re-enters
                # the walk on the next recompute with no manual action.
                # Terminal edges live on the record axis, walked elsewhere.
                continue
            d_value, d_path = value_for(dest, in_progress)
            if d_value > best[0]:
                best = (d_value, [dest, *d_path])
        in_progress.discard(title)
        if best[0] > 0:
            result = (own + GAMMA * best[0], best[1])
        else:
            result = (own, ["self"])
        cache[title] = result
        return result

    for t in cards:
        value_for(t.title, set())
    return cache


def filter_cards(
    cards: list[Card],
    *,
    status: str | None,
    statuses: list[str] | None = None,
    stages: list[str] | None = None,
    contribution: str | None = None,
    human_gate: str | None = None,
    tags: list[str] | None = None,
    since: str | None = None,
    advances: str | None = None,
    advanced_by: str | None = None,
    worker: str | None = None,
    ready: bool = False,
    by_title: dict[str, Card] | None = None,
    include_drafts: bool = False,
) -> list[Card]:
    out = list(cards)
    if statuses is not None:
        out = [t for t in out if t.status in statuses]
    elif status is not None and status != "all":
        out = [t for t in out if t.status == status]
    # Draft scaffolds (the explicit `draft: true` flag) are hidden from every
    # listing except `--status all`: a draft is not yet real work and must not
    # appear as queueable. The board marks the drafts it shows. `card_is_draft`
    # is the shared not-yet-real predicate (also enforced in `card_is_ready`);
    # it reads the flag alone, so a surviving placeholder body hides nothing.
    #
    # `include_drafts` suppresses only this conjunct, so a caller can recover
    # how many cards the draft filter alone removed without restating the rest
    # of the predicate. Its one user is the zero-match reporting path in
    # `_cmd_default`: the draft exclusion is the only conjunct no flag can
    # reveal, so a query emptied entirely by it used to render byte-identically
    # to a drained deck.
    if status != "all" and not include_drafts:
        out = [t for t in out if not card_is_draft(t)]
    if stages:
        out = [t for t in out if (str(t.stage) if t.stage is not None else "null") in stages]
    if contribution:
        out = [t for t in out if t.contribution == contribution]
    if human_gate:
        out = [t for t in out if t.human_gate == human_gate]
    if tags:
        out = [t for t in out if all(tag in t.tags for tag in tags)]
    if since:
        out = [t for t in out if t.closed_at and str(t.closed_at) >= since]
    if advances:
        out = [
            t
            for t in out
            if isinstance(t.frontmatter.get("advances"), list)
            and advances in t.frontmatter["advances"]
        ]
    if advanced_by:
        out = [
            t
            for t in out
            if isinstance(t.frontmatter.get("advanced_by"), list)
            and advanced_by in t.frontmatter["advanced_by"]
        ]
    if worker:
        needle = worker.lower()
        out = [t for t in out if needle in _worker_who(t.frontmatter.get("worker")).lower()]
    if ready:
        lookup = by_title if by_title is not None else {t.title: t for t in cards}
        out = [t for t in out if card_is_ready(t, lookup, include_drafts=include_drafts)]
    return out


def parse_stage_filter(stage_flag: str | None) -> list[str] | None:
    if not stage_flag:
        return None
    # Exact enum membership wins over the `a-b` range syntax: a hyphenated stage
    # value (`pre-alpha`) must stay addressable, and a literal enum member beats
    # a syntactic reading of the same string.
    if stage_flag in STAGE_ORDER:
        return [stage_flag]
    valid = ", ".join(STAGE_ORDER)
    # A hyphenated stage value can also be a range *endpoint*, so the split
    # position is resolved against the enum rather than fixed at the first
    # hyphen — otherwise `pre-alpha-stable` reads as ("pre", "alpha-stable") and
    # the span starting at `pre-alpha` cannot be spelled at all. An argument that
    # splits two ways is reported, never silently read as one of them.
    spans = [
        (stage_flag[:i], stage_flag[i + 1 :])
        for i, ch in enumerate(stage_flag)
        if ch == "-" and stage_flag[:i] in STAGE_ORDER and stage_flag[i + 1 :] in STAGE_ORDER
    ]
    if len(spans) > 1:
        readings = " and ".join(f"{a!r}..{b!r}" for a, b in spans)
        print(
            f"goc: error: --stage: {stage_flag!r} is an ambiguous range — it reads as {readings}",
            file=sys.stderr,
        )
        sys.exit(2)
    if spans:
        a, b = spans[0]
        ai, bi = STAGE_ORDER.index(a), STAGE_ORDER.index(b)
        return STAGE_ORDER[min(ai, bi) : max(ai, bi) + 1]
    print(f"goc: error: --stage: expected one of {valid}, or a range like alpha-stable", file=sys.stderr)
    sys.exit(2)


def parse_since_filter(value: str | None) -> str | None:
    if value is None:
        return None
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        print("goc: error: --since: expected YYYY-MM-DD", file=sys.stderr)
        sys.exit(2)
    try:
        date.fromisoformat(value)
    except ValueError:
        print("goc: error: --since: expected YYYY-MM-DD", file=sys.stderr)
        sys.exit(2)
    return value


_CLOSED_SINCE_WINDOW_RE = re.compile(r"^(\d+)([hdw])$")


def parse_closed_since(value: str | None, *, now: datetime | None = None) -> datetime | None:
    """Resolve --closed-since WINDOW to a UTC threshold datetime.

    Accepts `<N>h`, `<N>d`, `<N>w` relative windows, or an absolute
    `YYYY-MM-DD` ISO date (interpreted as midnight UTC). Returns the
    inclusive lower bound: cards whose `closed_at >= threshold` pass.
    """
    if value is None:
        return None
    base = now if now is not None else datetime.now(tz=timezone.utc)
    m = _CLOSED_SINCE_WINDOW_RE.match(value)
    if m:
        n = int(m.group(1))
        unit = m.group(2)
        if n <= 0:
            print(
                "goc: error: --closed-since: window must be a positive integer "
                "(e.g. 24h, 7d, 2w)",
                file=sys.stderr,
            )
            sys.exit(2)
        hours = {"h": n, "d": n * 24, "w": n * 24 * 7}[unit]
        try:
            return base - timedelta(hours=hours)
        except OverflowError:
            print(
                "goc: error: --closed-since: window too large",
                file=sys.stderr,
            )
            sys.exit(2)
    if re.match(r"^\d{4}-\d{2}-\d{2}$", value):
        try:
            d = date.fromisoformat(value)
        except ValueError:
            print(
                "goc: error: --closed-since: expected <N>[h|d|w] or YYYY-MM-DD",
                file=sys.stderr,
            )
            sys.exit(2)
        return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    print(
        "goc: error: --closed-since: expected <N>[h|d|w] or YYYY-MM-DD",
        file=sys.stderr,
    )
    sys.exit(2)


def _closed_at_instant(value: object) -> datetime | None:
    """Parse a card's `closed_at` (date or datetime) into a UTC datetime."""
    if not value:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    if isinstance(value, date):
        return datetime(value.year, value.month, value.day, tzinfo=timezone.utc)
    s = str(value).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        try:
            d = date.fromisoformat(s[:10])
        except ValueError:
            return None
        return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _closed_recency_key(t: Card) -> tuple[int, float, str]:
    """Sort key putting the most recently closed card first.

    `closed_at` descending, read through `_closed_at_instant` so a date-only
    legacy stamp and a `...Z` datetime compare on one timeline (the date-only
    stamp counts as that day's midnight UTC). A card whose `closed_at` is
    missing or unparseable — `goc validate` flags both on a terminal card —
    sorts after every dated one. The title breaks ties, so closures sharing
    an instant (a batch closed in one second, several date-only stamps on one
    day) keep an order that does not depend on the input order.
    """
    dt = _closed_at_instant(t.closed_at)
    if dt is None:
        return (1, 0.0, t.title)
    return (0, -dt.timestamp(), t.title)


def validate_tag_filters(tags: list[str]) -> list[str] | None:
    if not tags:
        return None
    schema = load_schema()
    unknown = [tag for tag in tags if tag not in schema.canonical_tags]
    if unknown:
        print(
            f"goc: error: --tag: unknown tag '{unknown[0]}' — {_UNKNOWN_TAG_REMEDY}",
            file=sys.stderr,
        )
        sys.exit(2)
    return list(tags)


def sort_default(
    cards: list[Card],
    values: dict[str, tuple[float, list[str]]] | None = None,
    by_title: dict[str, Card] | None = None,
) -> list[Card]:
    """Live cards by GRPW-computed value, then closed cards by recency.

    Live cards (status outside `TERMINAL_STATUSES`) come first, sorted by
    value with a ToC-style near-term-flow tiebreak.

    Key tuple: (-value, -live_direct_advances_count, age_days)
    - primary: highest computed value first (graph-amplified contribution)
    - tiebreak: more *live* direct downstream cards = unblock more flow now.
      Counts only `advances` targets the value walk would traverse — target
      exists in `by_title`, status not terminal, not impeded by an active
      `waiting_on` overlay, and not parked behind a non-`none` `human_gate`.
      A terminal, impeded, or gate-parked downstream unblocks zero flow now,
      so it contributes 0 — mirroring the prune `compute_values` applies in
      `value_for`. (Without this, a card whose downstream is fully un-pullable
      would out-rank an equal-value card that unblocks no less live flow,
      contradicting the tiebreak's own rationale.)
    - final: oldest-created first (kanban WIP-aging discipline)

    Both axes must see the FULL deck, not the filtered subset being sorted.
    `values` should be precomputed on the full deck so chains through
    filtered-out cards still amplify open cards; pass `by_title` (the full
    deck's title→Card lookup) for the same reason on the tiebreak axis — a
    downstream card the *display filter* hid (e.g. an `active` target while
    sorting the `open` column) is still live and still unblocks flow, so it
    must count. Only a genuinely dangling edge — target absent from the whole
    deck — counts 0, because `card_is_workable_for_scheduler` never sees it,
    matching the value walk's dangling-edge drop in `compute_values`'s
    `value_for`. When
    `by_title` is omitted it is built from `cards`, which is only correct
    when `cards` IS the full deck; callers that sort a subset must thread
    the full-deck lookup (every renderer already holds one as `full_by_title`).

    Terminal cards follow the live ones, most recently closed first
    (`_closed_recency_key`). Value is a scheduler-axis number — the walk
    prunes terminal descendants because completed work can no longer be
    unblocked — so it ranks nothing once a card is closed. Ranking closures
    by it froze every closed-card view on the oldest high-contribution
    closures: the board's DONE / DISPROVED / SUPERSEDED columns under their
    row cap, `--done`, and `--closed-since` all listed the newest closure
    last. Recency is the order those views are read in. Splitting here,
    not at each caller, keeps every listing on one rule: a single-status set
    (a board column, `--done`) is one partition, and `--status all` reads as
    the queue followed by the record.
    """
    if values is None:
        values = compute_values(cards)
    if by_title is None:
        by_title = {c.title: c for c in cards}

    def live_direct(t: Card) -> int:
        advances = t.frontmatter.get("advances") or []
        if not isinstance(advances, list):
            return 0
        # Count distinct workable downstream cards, not raw list elements:
        # a duplicated edge (`advances: [B, B]`) unblocks one card, not two.
        live = set()
        for dest in advances:
            dc = by_title.get(dest)
            if dc is None:
                continue
            if not card_is_workable_for_scheduler(dc):
                continue
            live.add(dest)
        return len(live)

    def key(t: Card):
        v, _ = values.get(t.title, (0.0, []))
        return (-v, -live_direct(t), t.created)

    live = [t for t in cards if t.status not in TERMINAL_STATUSES]
    closed = [t for t in cards if t.status in TERMINAL_STATUSES]
    return sorted(live, key=key) + sorted(closed, key=_closed_recency_key)


# ────────────────────────────────────────────────────────────────────────────
# Rendering

COLOR = {
    "high": "\033[31m",  # red (contribution=high)
    "medium": "\033[33m",  # yellow
    "low": "\033[37m",  # white
    "open": "\033[36m",  # cyan
    "active": "\033[32m",  # green
    "blocked": "\033[35m",  # magenta
    "done": "\033[90m",  # grey
    "disproved": "\033[90m",
    "superseded": "\033[90m",
    "none": "\033[32m",
    "decision": "\033[33m",
    "session": "\033[31m",
    "reset": "\033[0m",
}


def _color_enabled(no_color: bool) -> bool:
    if no_color or os.environ.get("NO_COLOR"):
        return False
    return sys.stdout.isatty()


def _wrap(text: str, key: str, enabled: bool) -> str:
    if not enabled:
        return text
    code = COLOR.get(key)
    return f"{code}{text}{COLOR['reset']}" if code else text


def _format_value(v: float) -> str:
    return f"{v:.1f}"


def _value_path_slugs(path: list[str]) -> list[str]:
    """The argmax descendant chain as real card slugs.

    `compute_values` terminates every path with an internal sentinel
    (`["self"]` for a leaf, `["cycle"]` on a validate-failing cyclic
    deck). Neither is a card title, so both presentation surfaces strip
    the trailing sentinel before rendering the chain: `_format_why` for
    the `-v` WHY column and `render_json` for the `value_path` field.
    Sharing one helper keeps the human and machine surfaces from drifting
    apart (see the two closed `why-trace-renders-spurious-*-hop` cards).
    """
    if path and path[-1] in ("self", "cycle"):
        return path[:-1]
    return path


def _format_why(path: list[str], by_title: dict[str, Card]) -> str:
    """Format the GRPW propagation trace: 'self' → '' (omit); chain → '→ A (high) → B (med)'."""
    if not path or path == ["self"]:
        return ""
    if path == ["cycle"]:
        return "(cycle)"
    suffix = " (cycle)" if path[-1] == "cycle" else ""
    path = _value_path_slugs(path)
    if not path:
        return suffix.strip()
    parts = []
    for slug in path:
        c = by_title.get(slug)
        contrib = c.contribution if c else "?"
        parts.append(f"→ {slug} ({contrib})")
    return " ".join(parts) + suffix


def render_table(
    cards: list[Card],
    *,
    verbose: int,
    no_color: bool,
    values: dict[str, tuple[float, list[str]]] | None = None,
    by_title: dict[str, Card] | None = None,
) -> str:
    if not cards:
        return ""
    enabled = _color_enabled(no_color)
    if values is None:
        values = compute_values(cards)
    if by_title is None:
        by_title = {t.title: t for t in cards}
    if verbose >= 1:
        headers = ["TITLE", "STATUS", "STAGE", "CONTR.", "VALUE", "GATE", "CREATED", "TAGS", "DOD"]
    else:
        headers = ["TITLE", "STATUS", "CONTR.", "VALUE", "GATE", "TAGS", "DOD"]
    rows: list[tuple[str, ...]] = []
    for t in cards:
        tags = ",".join(str(x) for x in t.tags[:4])
        if len(t.tags) > 4:
            tags += "+"
        dod = "prose" if t.dod_freeform else f"{t.dod_done}/{t.dod_done + t.dod_open}"
        v_score, _ = values.get(t.title, (0.0, []))
        value_str = _format_value(v_score)
        title = f"{t.title} {DRAFT_MARKER}" if card_is_draft(t) else t.title
        if verbose >= 1:
            stage = str(t.stage) if t.stage is not None else "-"
            rows.append((title, t.status, stage, t.contribution, value_str, t.human_gate, t.created, tags, dod))
        else:
            rows.append((title, t.status, t.contribution, value_str, t.human_gate, tags, dod))
    widths = [
        max(_display_width(h), max((_display_width(r[i]) for r in rows), default=0))
        for i, h in enumerate(headers)
    ]
    out_lines: list[str] = []
    out_lines.append("  ".join(_display_ljust(h, widths[i]) for i, h in enumerate(headers)))
    out_lines.append("  ".join("-" * widths[i] for i in range(len(headers))))
    for t, r in zip(cards, rows):
        if verbose >= 1:
            cells = [
                _display_ljust(r[0], widths[0]),
                _wrap(_display_ljust(r[1], widths[1]), t.status, enabled),
                _display_ljust(r[2], widths[2]),
                _wrap(_display_ljust(r[3], widths[3]), t.contribution, enabled),
                _display_rjust(r[4], widths[4]),
                _wrap(_display_ljust(r[5], widths[5]), t.human_gate, enabled),
                _display_ljust(r[6], widths[6]),
                _display_ljust(r[7], widths[7]),
                _display_ljust(r[8], widths[8]),
            ]
        else:
            cells = [
                _display_ljust(r[0], widths[0]),
                _wrap(_display_ljust(r[1], widths[1]), t.status, enabled),
                _wrap(_display_ljust(r[2], widths[2]), t.contribution, enabled),
                _display_rjust(r[3], widths[3]),
                _wrap(_display_ljust(r[4], widths[4]), t.human_gate, enabled),
                _display_ljust(r[5], widths[5]),
                _display_ljust(r[6], widths[6]),
            ]
        out_lines.append("  ".join(cells))
        if verbose >= 1:
            _, path = values.get(t.title, (0.0, []))
            why = _format_why(path, by_title)
            if why:
                out_lines.append(f"    why: {why}")
            if t.summary:
                # Every entry in this block is one `    key: value` line, and
                # the four-space indent is what marks a line as belonging to
                # the row above rather than being a new record. A summary is
                # a multi-line block scalar on 6% of this repo's own deck
                # (`emit_frontmatter` writes any multi-line string that way,
                # and `_apply_summary_rewrite` exists to produce them), so
                # interpolating it whole would emit continuation lines at
                # column zero. Clip to the first line and advertise the clip
                # with a `goc show` pointer — the same convention the summary
                # branch of `_cmd_triage` already follows.
                summary_lines = t.summary.splitlines()
                summary_text = (summary_lines[0] if summary_lines else "").rstrip()
                if len(summary_lines) > 1:
                    summary_text += f" … (see `goc show {t.title}`)"
                out_lines.append(f"    summary: {summary_text}")
            # The impediment overlay is the HARD "cannot pull" axis, so it
            # reads above the advisory `awaiting:` line below — which says
            # "(you may start)" and would otherwise be the only
            # waiting-shaped text on an impeded card. Same live gate as the
            # `--waiting` filter and the board's ⏳, via `live_impeded`, so
            # the three human surfaces cannot disagree about what counts as
            # actively impeded.
            overlay = format_waiting_overlay(t)
            if overlay:
                out_lines.append(f"    {overlay}")
            # Liveness-gated dependency advisory (see `dependency_advisory`):
            # the human-facing `queue_only=True` slice gates out terminal
            # *and* active cards, so "you may start" surfaces only on open
            # cards — the same stricter slice the board applies. Centralized
            # in the helper so table and board cannot drift apart again.
            blockers, _ = dependency_advisory(t, by_title, queue_only=True)
            if blockers:
                out_lines.append(f"    awaiting: {', '.join(blockers)} (you may start)")
            w = t.worker
            if w:
                who = w.get("who", "")
                where = w.get("where")
                worker_str = f"worker: {who}"
                if where:
                    worker_str += f" @ {where}"
                out_lines.append(f"    {worker_str}")
        if verbose >= 2:
            for field in LIST_REL_FIELDS:
                v = t.frontmatter.get(field) or []
                if v:
                    out_lines.append(f"    {field}: {list(v)}")
            dod = t.frontmatter.get("definition_of_done")
            if not isinstance(dod, str):
                dod = ""
            for line in dod.splitlines():
                out_lines.append(f"    {line.rstrip()}")
    return "\n".join(out_lines)


SLIM_JSON_KEYS = (
    "title",
    "status",
    "human_gate",
    "contribution",
    "value",
    "tags",
    "closed_at",
    "waiting_on",
    "waiting_until",
    "draft",
    "worker",
)


def render_json(
    cards: list[Card],
    values: dict[str, tuple[float, list[str]]] | None = None,
    by_title: dict[str, Card] | None = None,
    slim: bool = False,
) -> str:
    if values is None:
        values = compute_values(cards)
    if by_title is None:
        by_title = {t.title: t for t in cards}
    if slim:
        records = [
            {
                "title": t.title,
                "status": t.status,
                "human_gate": t.human_gate,
                "contribution": t.contribution,
                "value": values.get(t.title, (0.0, []))[0],
                "tags": t.tags,
                "closed_at": str(t.closed_at) if t.closed_at else None,
                "waiting_on": t.waiting_on,
                "waiting_until": t.waiting_until,
                "draft": card_is_draft(t),
                "worker": t.worker,
            }
            for t in cards
        ]
    else:
        records = [
            {
                "title": t.title,
                "summary": t.summary,
                "status": t.status,
                "stage": t.stage,
                "contribution": t.contribution,
                "value": values.get(t.title, (0.0, []))[0],
                "value_path": _value_path_slugs(values.get(t.title, (0.0, []))[1]),
                "human_gate": t.human_gate,
                "waiting_on": t.waiting_on,
                "waiting_until": t.waiting_until,
                "tags": t.tags,
                "created": t.created,
                "closed_at": str(t.closed_at) if t.closed_at else None,
                "advances": t.frontmatter.get("advances") or [],
                "advanced_by": t.frontmatter.get("advanced_by") or [],
                "supersedes": t.frontmatter.get("supersedes") or [],
                "superseded_by": t.frontmatter.get("superseded_by") or [],
                # Liveness-gated dependency advisory (see
                # `dependency_advisory`): the "you may start" hint is
                # meaningless on a terminal card. `ready` is already
                # status-gated by `card_is_ready` (open-only).
                "awaiting": advisory[0],
                "dependency_awaiting": advisory[1],
                "ready": card_is_ready(t, by_title),
                "draft": card_is_draft(t),
                "worker": t.worker,
                "dod_open": t.dod_open,
                "dod_done": t.dod_done,
                "dod_freeform": t.dod_freeform,
            }
            for t in cards
            for advisory in (dependency_advisory(t, by_title),)
        ]
    return json.dumps(records, indent=2, default=str)


def _display_width(text: str) -> int:
    """Terminal column count: East-Asian Wide/Fullwidth glyphs (e.g. the
    `⏳` impediment marker) render across 2 columns though `len()` counts
    them as 1 codepoint."""
    return sum(
        2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in text
    )


def _display_ljust(text: str, width: int) -> str:
    """Left-justify to a target display width (not codepoint count)."""
    pad = width - _display_width(text)
    return text + " " * pad if pad > 0 else text


def _display_rjust(text: str, width: int) -> str:
    """Right-justify to a target display width (not codepoint count)."""
    pad = width - _display_width(text)
    return " " * pad + text if pad > 0 else text


def render_board(
    cards: list[Card],
    *,
    max_rows: int,
    no_color: bool,
    values: dict[str, tuple[float, list[str]]] | None = None,
    by_title: dict[str, Card] | None = None,
) -> str:
    if values is None:
        values = compute_values(cards)
    # Columns derive from the schema's status enum — the single source of
    # truth — not a hardcoded literal. This keeps the board in lockstep with
    # `status_values` (custom workflows, enum migrations) and never silently
    # drops a card whose status the renderer "forgot" to list.
    columns = list(load_schema().status_values)
    by_status: dict[str, list[Card]] = {c: [] for c in columns}
    if by_title is None:
        by_title = {t.title: t for t in cards}
    # A card whose status is not in the schema enum (a legacy status left
    # over after an enum migration, a custom-workflow status the local
    # schema later dropped, or a hand-edit typo) still belongs on the
    # board: the table renderer shows every card, and the comment above
    # promises the board "never silently drops a card". Give each such
    # status its own trailing column, in first-seen order, so the board
    # surfaces the straggler under its real status label instead of
    # discarding it. `goc validate` is the channel that flags the status
    # as invalid; the read view's job is to show it, not hide it.
    for t in cards:
        if t.status not in by_status:
            columns.append(t.status)
            by_status[t.status] = []
    for t in cards:
        by_status[t.status].append(t)
    hidden_by_status: dict[str, int] = {}
    for c in columns:
        # A terminal column comes back most recently closed first, so the
        # row cap trims the oldest closures rather than the newest.
        sorted_col = sort_default(by_status[c], values=values, by_title=by_title)
        hidden_by_status[c] = max(0, len(sorted_col) - max_rows)
        by_status[c] = sorted_col[:max_rows]
    def card_cell(t: Card) -> str:
        c = t.contribution or ""
        marker = f" [{c[0] if c else '?'}]"
        live = t.status not in TERMINAL_STATUSES
        # A draft (unauthored scaffold) gets a distinct `DRAFT_MARKER` — the
        # board's "not yet real, do not pull" signal — shown instead of the ⏳
        # not-ready glyph. A draft is hidden from the queue for a different
        # reason than a gate/impediment, so a distinct mark reads clearer.
        # Not gated on `live`, so the board agrees with the table and `--json`
        # even on a terminal card still flagged draft (`goc validate` rejects
        # that), which `--done` hides as a draft too. `not_ready` below stays
        # live-gated on its own.
        is_draft = card_is_draft(t)
        if is_draft:
            marker += f" {DRAFT_MARKER}"
        # Mark a card not-pullable on the board whenever any queue-hiding
        # axis fires. This mirrors `card_is_ready` /
        # `card_is_workable_for_scheduler`: a human_gate parks an open card
        # out of the pull queue just as hard as an impediment overlay, so it
        # must carry the same ⏳. `dependency_blocked` stays included as an
        # advisory "has an open prereq" hint (it does not hide the card from
        # the queue, but the board flags it). The `queue_only=True` slice is
        # the board's own stricter gate — open cards only — shared with the
        # table so the two human-facing renderers cannot drift apart.
        not_ready = live and not is_draft and (
            t.human_gate != "none"
            or dependency_advisory(t, by_title, queue_only=True)[1]
            or waiting_impedes(t)
        )
        if not_ready:
            marker += " ⏳"
        who = _worker_who(t.frontmatter.get("worker"))
        if who:
            # Render the full worker identifier, not a fixed-width prefix.
            # Columns auto-size to their widest rendered cell (see
            # `col_widths` below), so a long `who` widens its column rather
            # than overflowing — the same contract the title already enjoys
            # (board-active-card-worker-label-not-truncated). A silent
            # `who[:8]` slice would mangle common values like `claude[bot]`
            # into `claude[b`, hiding coordination info the board exists to
            # surface.
            marker += f" @{who}"
        return f"{t.title}{marker}"

    rendered_by_status: dict[str, list[str]] = {
        c: [card_cell(t) for t in by_status[c]] for c in columns
    }
    # Surface the row cap rather than hiding it: every other capped list in
    # the tool (render_active_notice, the tag-sample renderer, the validate
    # report) advertises its overflow, so the board does too. The indicator
    # is appended before col_widths is computed below, so it participates in
    # width sizing and the grid stays aligned.
    for c in columns:
        if hidden_by_status[c] > 0:
            rendered_by_status[c].append(f"… +{hidden_by_status[c]} more")
    col_widths = [
        max(
            20,
            _display_width(c.upper()),
            max((_display_width(cell) for cell in rendered_by_status[c]), default=0),
        )
        for c in columns
    ]
    rows = max((len(rendered_by_status[c]) for c in columns), default=0)
    enabled = _color_enabled(no_color)
    out: list[str] = []
    header = " | ".join(
        _wrap(_display_ljust(c.upper(), col_widths[i]), c, enabled) for i, c in enumerate(columns)
    )
    out.append(header)
    out.append("-+-".join("-" * col_widths[i] for i in range(len(columns))))
    for i in range(rows):
        cells = []
        for col_index, c in enumerate(columns):
            if i < len(rendered_by_status[c]):
                cell = rendered_by_status[c][i]
            else:
                cell = ""
            cells.append(_display_ljust(cell, col_widths[col_index]))
        out.append(" | ".join(cells))
    return "\n".join(out)


def render_leverage_line(
    ready: list[Card],
    cards: list[Card],
    *,
    values: dict[str, tuple[float, list[str]]] | None = None,
    by_title: dict[str, Card] | None = None,
) -> str:
    """One-line leverage comparison after a pull-card pick.

    Format: `Pulling <title> (value <N>). Highest gated card: <title>
    (value <M>, gate <kind>).` Returns the empty string when no open
    gated card exists outside the ready set (per the spec, the line is
    omitted when there's nothing to compare against) or when the ready
    set is itself empty (no pick to announce).

    `cards` is the pool the gated half is drawn from. `_cmd_default` scopes
    it by the same query filters as `ready`, so both halves describe one
    queue. Thread `by_title` and `values` from the full deck, as
    `render_active_notice` does. When omitted they are built from `cards`,
    which is correct only when `cards` is the full deck.
    """
    if not ready:
        return ""
    if values is None:
        values = compute_values(cards)
    if by_title is None:
        by_title = {t.title: t for t in cards}
    open_gated = [
        t for t in cards
        if t.status == "open"
        and not card_is_draft(t)
        and t.human_gate in ("decision", "session")
        and not waiting_impedes(t)
    ]
    if not open_gated:
        return ""
    gated_top = sort_default(open_gated, values=values, by_title=by_title)[0]
    pulled = ready[0]
    pulled_value = values.get(pulled.title, (0.0, []))[0]
    gated_value = values.get(gated_top.title, (0.0, []))[0]
    return (
        f"Pulling {pulled.title} (value {pulled_value:.1f}). "
        f"Highest gated card: {gated_top.title} "
        f"(value {gated_value:.1f}, gate {gated_top.human_gate})."
    )


def render_active_notice(
    cards: list[Card],
    *,
    values: dict[str, tuple[float, list[str]]] | None = None,
    by_title: dict[str, Card] | None = None,
) -> str:
    """Warn open-queue readers about claimed cards outside the open filter.

    `cards` may be a worker-scoped subset (see `_cmd_default` under
    `--worker`). Thread `by_title` with the full-deck lookup so
    `sort_default`'s near-term-flow tiebreak counts live downstream cards
    that the worker filter hid — mirroring `render_leverage_line` /
    `render_table` / `render_board`, which all take a full-deck `by_title`
    for the same reason. When omitted it is built from `cards`, correct
    only when `cards` is the full deck.
    """

    if values is None:
        values = compute_values(cards)
    if by_title is None:
        by_title = {t.title: t for t in cards}
    active = sort_default(
        [t for t in cards if t.status == "active"],
        values=values,
        by_title=by_title,
    )
    if not active:
        return ""
    shown = ", ".join(t.title for t in active[:3])
    if len(active) > 3:
        shown += f", +{len(active) - 3} more"
    noun = _plural(len(active), "card")
    return (
        f"ACTIVE: {len(active)} claimed {noun} outside this open queue: {shown}. "
        "Check `goc --status active` or `goc --board` before claiming new work."
    )


def render_empty_query_line(args, status: str, *, hidden_drafts: int = 0) -> str:
    """State that a queue query matched nothing, naming the filters in effect.

    `render_table` returns "" for an empty card list, so without this the
    table path is the one read surface that cannot express "the query ran and
    matched nothing" — `goc triage` prints a sentence, `--json` prints `[]`
    and `--board` prints its column header, but a zero-match table query
    printed nothing at all and exited 0. Three different states then rendered
    byte-identically: a genuinely drained queue, a filter no card satisfies,
    and a mistyped `--worker` value.

    Printing *a* sentence was never sufficient, only necessary: `goc triage`
    printed a constant naming one of its four conjuncts and collapsed the same
    three states, which is why it now has its own
    `render_empty_triage_line` holding the identical contract. The two share
    `_hidden_drafts_clause` so the one conjunct a reader cannot derive from the
    command line reads the same on both.

    That last one is why the message enumerates the predicate rather than
    just saying "no cards". `--status` and `--tag` reject unknown values at
    parse time, but `worker` is deliberately unregistered (any person slug,
    machine name or capability tag is legal), so there is no enum to validate
    a typo against and echoing the filter back is the only available signal.

    `hidden_drafts` carries the one conjunct that cannot be read off `args`:
    `filter_cards` drops unauthored scaffolds from every status filter but
    `all`, with no flag asking it to. Left unstated, a deck whose only open
    cards are the ones `goc new` just wrote printed the drained-deck sentence
    verbatim — the shortest path through the tool (install → new → goc)
    ending in "nothing here". The count is what separates the two states; an
    unconditional "excludes drafts" clause would still render identically on
    a genuinely empty deck, so the clause appears only when drafts were
    actually dropped.
    """
    parts: list[str] = []
    # `--ready` ADDS a conjunct, it does not replace the status one:
    # `filter_cards` applies both, so a contradictory pair like
    # `--ready --status done` empties the result for a reason the ready
    # sentence alone would misattribute to a drained queue — and
    # `card_is_ready` requires `status == open`, so that pair can never match.
    # Naming only the ready clause there is a false statement, not just an
    # incomplete one: the same deck's plain `goc --ready` may well list cards.
    #
    # Mirrors `_cmd_default`'s own `status_filter_explicit`, recomputed here
    # so the signature stays `(args, status)` like every other filter this
    # function reads straight off `args`. The explicitness test is what keeps
    # plain `goc --ready` unchanged: `status` is then the auto-resolved "open"
    # default that the ready sentence already covers, so naming it again would
    # be redundant noise rather than information.
    status_explicit = bool(
        getattr(args, "done_flag", False)
        or getattr(args, "status_flag", None) is not None
    )
    if getattr(args, "ready", False):
        parts.append("ready: status open, gate none, no active impediment")
        if status_explicit:
            parts.append(f"status: {status}")
    else:
        parts.append(f"status: {status}")
    if getattr(args, "waiting", False):
        parts.append("waiting: active impediment overlay")
    for label, value in (
        ("stage", getattr(args, "stage_flag", None)),
        ("contribution", getattr(args, "contribution", None)),
        ("gate", getattr(args, "human_gate", None)),
        ("since", getattr(args, "since", None)),
        ("closed-since", getattr(args, "closed_since", None)),
        ("advances", getattr(args, "advances", None)),
        ("advanced-by", getattr(args, "advanced_by", None)),
    ):
        if value:
            parts.append(f"{label}: {value}")
    tags = getattr(args, "tags", None)
    if tags:
        parts.append(f"tag: {', '.join(tags)}")
    # Quoted: an unregistered free-form value is the one filter a reader
    # cannot check against a schema, so show exactly what was matched on.
    worker = getattr(args, "worker", None)
    if worker:
        parts.append(f"worker: {worker!r}")
    clause = _hidden_drafts_clause(hidden_drafts)
    if clause:
        parts.append(clause)
    return f"No cards match ({'; '.join(parts)})."


def _hidden_drafts_clause(hidden_drafts: int) -> str:
    """The "N drafts were dropped" conjunct, or "" when none were.

    Shared by every zero-match line so the count, the noun and the next step
    cannot drift between surfaces: a reader who learns what the clause means on
    the queue table must read it the same way under `goc triage`.
    """
    if hidden_drafts <= 0:
        return ""
    noun = _plural(hidden_drafts, "unauthored draft scaffold")
    return f"{hidden_drafts} {noun} hidden — author, then `goc publish <title>`"


def render_empty_triage_line(worker: str | None, hidden_drafts: int) -> str:
    """State that `goc triage` matched nothing, naming the filters in effect.

    `_cmd_triage` selects on four conjuncts — `status == "open"`,
    `human_gate != "none"`, `not card_is_draft`, and an optional `--worker`
    substring — but reported a zero match with a constant naming only the
    second. Three unrelated deck states then rendered byte-identically: an
    empty park queue, a mistyped `--worker` value, and a deck whose parked
    cards are all unauthored `goc new` scaffolds.

    That last one is the shortest path through the tool: `goc new --gate
    decision` files a card that is parked AND `draft: true`, so the very next
    `goc triage` answered "nothing is waiting on you" about the card just
    filed. And `worker` is deliberately unregistered — any person slug, machine
    name or capability tag is legal — so a typo cannot be rejected at parse
    time and echoing the filter back is the only signal available. Both are the
    arguments `render_empty_query_line` already makes for the queue table; this
    is the same contract on the surface a human reads to decide whether any
    card needs them.

    `status: open` is named rather than fixed: whether triage should surface
    cards parked at `active` is an open question tracked by
    `parked-active-cards-are-missing-from-goc-triage`. Until that is decided,
    stating the conjunct is what makes the current behaviour legible.
    """
    parts = ["status: open", "gate ≠ none"]
    # Quoted for the same reason the queue line quotes it: an unregistered
    # free-form value is the one filter a reader cannot check against a schema,
    # so a stray space or case difference has to be visible.
    if worker:
        parts.append(f"worker: {worker!r}")
    clause = _hidden_drafts_clause(hidden_drafts)
    if clause:
        parts.append(clause)
    return f"No parked cards ({'; '.join(parts)})."


# ────────────────────────────────────────────────────────────────────────────
# argparse app


def confirm(prompt: str, *, default: bool = False) -> bool:
    """Ask a yes/no question; return `default` for any answer that isn't one.

    The `isatty()` branch is about *prompt echo*, not about EOF: a terminal
    reader needs to see the question, and a piped caller must not have it
    interleaved into captured stdout. Both branches must survive EOF, and only
    the terminal one ever raises it — `readline()` signals end of input by
    returning `""`, while `input()` raises `EOFError`, which is exactly what
    Ctrl-D produces. So the TTY read goes through `_prompt_line`, the shared
    EOF-safe reader, and EOF folds into the same `if not ans` default a bare
    Enter already takes. (The `EOFError` in the non-TTY handler is kept for a
    substituted stdin object that raises rather than returning `""`.)
    """
    if sys.stdin.isatty():
        ans = _prompt_line(f"{prompt} [{'Y/n' if default else 'y/N'}]: ").lower()
    else:
        try:
            ans = sys.stdin.readline().strip().lower()
        except (EOFError, OSError):
            return default
    if not ans:
        return default
    return ans.startswith("y")


def _non_negative_int(value: str) -> int:
    n = int(value)
    if n < 0:
        raise argparse.ArgumentTypeError(f"{value!r} is not a non-negative integer")
    return n


def _build_parser() -> argparse.ArgumentParser:
    schema = load_schema()
    parser = argparse.ArgumentParser(
        prog="goc",
        description="Game of Cards deck CLI",
    )

    # --version / -V: a first-class argparse action so it works at any
    # top-level position (e.g. `goc --no-color --version`) and is listed
    # in `goc --help`. argparse handles it during parse_args — before the
    # dual-tree/legacy-tree guards in cli() — printing and exiting 0.
    from goc import __version__
    parser.add_argument("--version", "-V", action="version",
                        version=f"goc, version {__version__}")

    # Global options (used when no subcommand is given)
    parser.add_argument("--tag", dest="tags", action="append", default=[], metavar="TAG",
                        help="Filter by tag (repeatable; AND).")
    parser.add_argument("--contribution", choices=schema.contribution_values,
                        help="Filter by contribution level.")
    parser.add_argument("--status", dest="status_flag", choices=list(STATUS_FILTER_VALUES), default=None,
                        help="One status, or 'all'. Default: open.")
    parser.add_argument("--stage", dest="stage_flag", default=None,
                        help="Stage filter; supports range like 'alpha-beta'.")
    parser.add_argument("--human-gate", choices=schema.human_gate_values,
                        help="Filter by human gate value.")
    parser.add_argument("--done", dest="done_flag", action="store_true",
                        help="Shortcut for --status done.")
    parser.add_argument("--since", default=None,
                        help="With --done: filter on closed_at >= YYYY-MM-DD.")
    parser.add_argument("--closed-since", dest="closed_since", default=None,
                        metavar="WINDOW",
                        help="Filter to cards whose closed_at falls within "
                        "WINDOW (e.g. 24h, 7d, 2w) or since YYYY-MM-DD. "
                        "Auto-extends --status to 'all' when set.")
    parser.add_argument("--waiting", action="store_true",
                        help="Filter to cards with an active impediment overlay "
                             "(a waiting_on reason or an unelapsed waiting_until).")
    parser.add_argument("--slim", action="store_true",
                        help=f"With --json: emit only {', '.join(SLIM_JSON_KEYS)}.")
    parser.add_argument("--advances", default=None,
                        help="Filter to cards that advance this title.")
    parser.add_argument("--advanced-by", dest="advanced_by", default=None,
                        help="Filter to cards advanced by this title.")
    parser.add_argument("--worker", default=os.environ.get("GOC_WORKER"),
                        help="Filter by worker.who (substring match). Also read from GOC_WORKER env var.")
    parser.add_argument("--ready", action="store_true",
                        help="Filter to ready-to-pull cards (status open, human_gate none, "
                        "no active waiting_on impediment). Defaults --status to open.")
    parser.add_argument("-v", dest="verbose", action="count", default=0,
                        help="-v adds STAGE/CREATED columns + summary line; -vv inlines DoD checklist + cross-refs.")
    parser.add_argument("--json", dest="as_json", action="store_true",
                        help="Machine-readable JSON. Mutually exclusive with --board.")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--board", action="store_true",
                        help="ASCII multi-column kanban board. Mutually exclusive with --json.")
    parser.add_argument("--max-rows", type=_non_negative_int, default=20,
                        help="Cap rows per column in --board.")

    subparsers = parser.add_subparsers(dest="command")

    # validate
    p_validate = subparsers.add_parser("validate", help="Walk all cards and check schema conformance.")
    p_validate.add_argument("--quiet", action="store_true",
                            help="Only print errors; suppress per-todo OK lines.")

    # quality-pass
    p_qp = subparsers.add_parser("quality-pass", help="Surface engineer-jargon titles + missing summaries.")
    p_qp.add_argument("--status", dest="status_flag", choices=list(STATUS_FILTER_VALUES),
                      default=argparse.SUPPRESS,
                      help="Filter by status (overrides global --status; default: open).")
    p_qp.add_argument("--llm", action="store_true", default=False,
                      help="Also audit each selected live card's title, summary and DoD with Sonnet, "
                           "all in one `claude -p` call (closed cards are skipped).")
    p_qp.add_argument("--no-llm", dest="llm", action="store_false",
                      help="Disable LLM audit.")
    p_qp.add_argument("--limit", type=_non_negative_int, default=None,
                      help="With --llm: cap card count (testing/sampling).")
    p_qp.add_argument("--dry-run", action="store_true",
                      help="With --llm: print verdicts; skip the interactive accept/reject walk.")
    p_qp.add_argument("--yes", dest="auto_yes", action="store_true",
                      help="With --llm: auto-accept every proposed rewrite (use with care).")

    # done
    p_done = subparsers.add_parser("done", help="Flip status → done; set closed_at; enforce DoD-checkbox rule.")
    p_done.add_argument("titles", nargs="+",
                        help="One card title, or multiple titles with --bundle.")
    p_done.add_argument("--bundle", action="store_true",
                        help="Close multiple cards in one invocation: shared attestation "
                        "block + per-card Bundled-with cross-references. Preserves the "
                        "per-card unchecked-DoD refusal.")
    p_done.add_argument("--force", action="store_true",
                        help="Bypass DoD enforcement (free-form prose DoDs).")

    # attest
    p_attest = subparsers.add_parser("attest", help="Run a live card's layer-2 + layer-3 closure checks.")
    p_attest.add_argument("title")
    p_attest.add_argument("--skip", dest="skips", action="append", default=[],
                          help="Skip a configured check by name (an unknown name is "
                          "refused); recorded as SKIPPED in log.")
    p_attest.add_argument("--non-interactive", action="store_true",
                          help="Fail manual/agent checks instead of prompting.")

    # status
    p_status = subparsers.add_parser("status", help="Mutate any status except `done`.")
    p_status.add_argument("title")
    p_status.add_argument("new_status", choices=list(MUTABLE_STATUS_VALUES))
    p_status.add_argument("--by", dest="superseded_by", default=None,
                          help="Successor card title; only valid with new_status=superseded. "
                          "Sets bidirectional supersedes/superseded_by typed link.")
    p_status.add_argument("--commit", action="store_true",
                          help="Force auto-commit for this status flip.")
    p_status.add_argument("--no-commit", action="store_true",
                          help="Skip auto-commit for this status flip.")
    p_status.add_argument("--worker-who", default=None,
                          help="Override worker.who identity.")
    p_status.add_argument("--worker-where", default=None,
                          help="Override worker.where branch or path for this claim.")

    # new
    p_new = subparsers.add_parser(
        "new",
        help="Scaffold a new card dir with valid frontmatter and empty log.md.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""examples:
  goc new child-card --advances parent-card
  goc new child-card --advanced-by parent-card
  goc new child-card --advances parent-card --commit""",
    )
    p_new.add_argument("title")
    p_new.add_argument("--contribution", choices=schema.contribution_values,
                       default=argparse.SUPPRESS,
                       help="Contribution level (overrides global --contribution; default: medium).")
    p_new.add_argument("--gate", choices=schema.human_gate_values, default=schema.human_gate_default)
    p_new.add_argument("--summary", default=None,
                       help="Triage summary (≤ 3 sentences, what + why). Optional at scaffold "
                            "time; publish, status active and done refuse to release the "
                            "card from draft without it.")
    # --tag, --worker share `dest` with global filters; SUPPRESS lets the
    # parent value flow through when the subparser flag isn't passed.
    p_new.add_argument("--tag", dest="tags", action="append", default=argparse.SUPPRESS,
                       help="Card tag (repeatable; overrides global --tag).")
    # --advances and --advanced-by collide with global *filters* of the
    # same name but with incompatible types (global = single-value
    # filter; new = list of titles to wire). Use distinct dests so the
    # parent string can't silently coerce into the wiring list.
    p_new.add_argument("--advances", dest="advances_wire", action="append", default=[], metavar="TITLE",
                       help="Wire the new card as advancing TITLE (repeatable).")
    p_new.add_argument("--advanced-by", dest="advanced_by_wire", action="append", default=[], metavar="TITLE",
                       help="Wire TITLE as advancing the new card (repeatable).")
    p_new.add_argument("--worker", default=argparse.SUPPRESS,
                       help="Worker designation (overrides global --worker / $GOC_WORKER; "
                            "person, machine, or capability tag).")
    p_new.add_argument("--allow-jargon", action="store_true",
                       help="Bypass the title-antipattern check (rare; used by migration tools).")
    p_new.add_argument("--commit", action="store_true",
                       help="Commit the new card and any --advances/--advanced-by endpoints atomically "
                            "(recommended for wired filings; default is no-commit so the "
                            "scaffold-then-fill-in workflow is unchanged).")
    p_new.add_argument("--no-commit", action="store_true",
                       help="Skip auto-commit (the default for goc new).")

    # wait
    p_wait = subparsers.add_parser(
        "wait",
        help="Set or clear a live card's impediment overlay (waiting_on + waiting_until).",
    )
    p_wait.add_argument("title")
    p_wait.add_argument("--reason", choices=schema.waiting_on_values, default=None,
                        help="Exogenous wait reason. Composes with --until.")
    p_wait.add_argument("--until", default=None,
                        help="ISO date (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ; a bare date is midnight UTC) "
                        "the wait is expected to clear. It hides the card from next-card/pull-card until "
                        "it passes, then goc validate surfaces it as an SLE escalation; a date already "
                        "elapsed is refused.")
    p_wait.add_argument("--clear", action="store_true",
                        help="Drop both waiting_on and waiting_until.")
    p_wait.add_argument("--commit", action="store_true",
                        help="Force auto-commit for this overlay change.")
    p_wait.add_argument("--no-commit", action="store_true",
                        help="Skip auto-commit for this overlay change.")

    # advance
    p_advance = subparsers.add_parser("advance", help="Add bidirectional value-flow edge.")
    p_advance.add_argument("title")
    p_advance.add_argument("--by", dest="advancer", required=True,
                           help="Slug of the card that advances <title>.")
    p_advance.add_argument("--commit", action="store_true",
                           help="Force auto-commit for this edge mutation.")
    p_advance.add_argument("--no-commit", action="store_true",
                           help="Skip auto-commit for this edge mutation.")

    # unadvance
    p_unadvance = subparsers.add_parser("unadvance", help="Remove bidirectional value-flow edge.")
    p_unadvance.add_argument("title")
    p_unadvance.add_argument("--by", dest="advancer", required=True)
    p_unadvance.add_argument("--commit", action="store_true",
                             help="Force auto-commit for this edge mutation.")
    p_unadvance.add_argument("--no-commit", action="store_true",
                             help="Skip auto-commit for this edge mutation.")

    # repair-edges
    p_repair_edges = subparsers.add_parser(
        "repair-edges",
        help="Preview or repair asymmetric advances/advanced_by and supersedes/superseded_by edges.",
    )
    p_repair_edges.add_argument(
        "--apply",
        action="store_true",
        help="Write missing reverse edges. Default is preview-only.",
    )

    # move
    p_move = subparsers.add_parser("move", help="Rename a title and rewrite known cross-references.")
    p_move.add_argument("old_title")
    p_move.add_argument("new_title")
    p_move.add_argument("--allow-jargon", action="store_true",
                        help="Bypass the title-antipattern check (rare; used by migration tools).")
    p_move.add_argument("--dry-run", action="store_true",
                        help="Print sites that would be rewritten without making changes.")
    p_move.add_argument("--force", action="store_true",
                        help="Rename a closed (done/disproved/superseded) card, which move otherwise "
                             "refuses (rare; a deliberate correction of the record, e.g. a slug normalization).")

    # decide
    p_decide = subparsers.add_parser("decide", help="Record a decision in the body + log; lower the human gate to `none`.")
    p_decide.add_argument("title")
    p_decide.add_argument("--decision", required=True,
                          help="One-line decision (the WHAT).")
    p_decide.add_argument("--because", dest="reasoning", required=True,
                          help="One-line reasoning (the WHY).")
    p_decide.add_argument("--commit", action="store_true",
                          help="Force auto-commit for this decision record.")
    p_decide.add_argument("--no-commit", action="store_true",
                          help="Skip auto-commit for this decision record.")

    # publish
    p_publish = subparsers.add_parser(
        "publish",
        help="Release a draft card to the deck: clear its draft flag (refuses while its DoD or body is still the placeholder).",
    )
    p_publish.add_argument("title")
    p_publish.add_argument("--commit", action="store_true",
                           help="Force auto-commit for this publish.")
    p_publish.add_argument("--no-commit", action="store_true",
                           help="Skip auto-commit for this publish.")

    # triage
    p_triage = subparsers.add_parser("triage", help="List parked cards (gate ≠ none), grouped by gate, oldest-first.")
    p_triage.add_argument("--json", dest="as_json", action="store_true", default=argparse.SUPPRESS,
                          help="Emit JSON for Q&A consumers (overrides global --json).")
    p_triage.add_argument("--worker", default=argparse.SUPPRESS,
                          help="Filter parked cards by worker.who (substring match; "
                               "overrides global --worker / $GOC_WORKER).")

    # show
    p_show = subparsers.add_parser("show", help="Print full README.md to stdout.")
    p_show.add_argument("title")

    # migrate
    p_migrate = subparsers.add_parser("migrate", help="Merge legacy deck/ into .game-of-cards/deck/.")
    p_migrate.add_argument("--dry-run", action="store_true",
                           help="Show what would happen without making changes.")
    p_migrate.add_argument("--yes", dest="auto_yes", action="store_true",
                           help="Skip confirmation prompt.")

    # migrate-list-style
    p_mls = subparsers.add_parser("migrate-list-style",
                                  help="Re-emit every card into canonical form. Named for the relation-edge list "
                                       "(advances/advanced_by/supersedes/superseded_by) block-style migration, but "
                                       "normalises everything emit_frontmatter owns — scalar quoting, block scalars, "
                                       "the blank line before the body. Key order is carried over, not canonicalised. "
                                       "The report names the changed part.")
    p_mls.add_argument("--dry-run", action="store_true",
                       help="Show which cards would change without writing files.")

    return parser


def cli(argv=None):
    parser = _build_parser()
    args = parser.parse_args(argv)

    if _DUAL_TREE_CONFLICT and args.command != "migrate":
        _canonical = DECK_ROOT / ".game-of-cards" / "deck"
        _legacy = DECK_ROOT / "deck"
        print(
            f"ERROR: two deck trees found — cannot operate safely:\n"
            f"  canonical: {_canonical}\n"
            f"  legacy:    {_legacy}\n"
            f"\nRun `goc migrate` to merge legacy → canonical and remove the stale tree.",
            file=sys.stderr,
        )
        sys.exit(1)
    # Before any verb runs, the read views included: whichever verb a broken
    # config reaches would otherwise run on the defaults, and every verb
    # resolves its deck through the file in a linked worktree.
    config_error = _unreadable_config_error()
    if config_error is not None:
        refuse_unreadable_config(config_error)
    if _LEGACY_ONLY and args.command not in ("migrate", "install", "upgrade", None):
        print(
            "WARNING: using legacy deck/ location. Run `goc upgrade` to migrate to .game-of-cards/deck/.",
            file=sys.stderr,
        )
    # Only where the shared redirect is not in effect (the roots differ there
    # alone) can a shared-deck request have been turned down.
    if REPO_ROOT == DECK_ROOT:
        unshared = _unshareable_worktree_deck_warning(Path.cwd(), DECK_ROOT)
        if unshared is not None:
            print(f"WARNING: {unshared}", file=sys.stderr)

    if args.command is None:
        _cmd_default(args)
    elif args.command == "validate":
        _cmd_validate(args)
    elif args.command == "quality-pass":
        _cmd_quality_pass(args)
    elif args.command == "done":
        _cmd_done(args)
    elif args.command == "attest":
        _cmd_attest(args)
    elif args.command == "status":
        _cmd_status(args)
    elif args.command == "new":
        _cmd_new(args)
    elif args.command == "wait":
        _cmd_wait(args)
    elif args.command == "advance":
        _cmd_advance(args)
    elif args.command == "unadvance":
        _cmd_unadvance(args)
    elif args.command == "repair-edges":
        _cmd_repair_edges(args)
    elif args.command == "move":
        _cmd_move(args)
    elif args.command == "decide":
        _cmd_decide(args)
    elif args.command == "publish":
        _cmd_publish(args)
    elif args.command == "triage":
        _cmd_triage(args)
    elif args.command == "show":
        _cmd_show(args)
    elif args.command == "migrate":
        _cmd_migrate(args)
    elif args.command == "migrate-list-style":
        _cmd_migrate_list_style(args)
    else:
        parser.print_help()
        sys.exit(1)


# The phrase every skill Preflight matches to route a repo without a deck to
# Skill(kickoff). Without it a missing deck reads exactly like an empty queue
# ("No cards match"), and the skills' `!` preambles carry no other signal.
MISSING_DECK_PHRASE = "no such file or directory: .game-of-cards/deck/"


def _missing_deck_message() -> str:
    """The one wording for "no deck here": `goc new` errors with it, the read
    views print it as a notice. It names where goc looked. Under the shared
    worktree deck (`REPO_ROOT` differs from `DECK_ROOT` only there) that is the
    primary working tree alone. The linked worktree goc runs in is not
    searched and may hold a deck of its own."""
    if DECK_ROOT != REPO_ROOT:
        searched = f"in the primary working tree {DECK_ROOT} (worktree_deck: shared)"
        install_at = "in that primary working tree"
    else:
        searched = f"from {REPO_ROOT} upward"
        install_at = "at the intended project root"
    return (
        f"no Game of Cards deck found {searched} ({MISSING_DECK_PHRASE}). "
        f"Run `goc install` {install_at} first (agents: invoke Skill(kickoff))."
    )


def _note_missing_deck() -> None:
    """Name a missing deck on stderr. Every read view calls this before it
    loads the deck, because `load_all_cards()` returns `[]` for no deck and
    for an empty one alike, so without the notice a repo with no deck renders
    exactly like an empty queue.

    On stderr only: exit 0 and the `--json` stdout stay as they are, so a
    script counting the queue is unaffected. DECK_DIR is the resolved deck,
    so a legacy `deck/` or a shared worktree deck suppresses the notice."""
    if not DECK_DIR.exists():
        print(f"goc: {_missing_deck_message()}", file=sys.stderr)


def _cmd_default(args):
    # Flag conflicts are refused before `load_all_cards()`: a usage error must
    # not first pay for a full deck walk.
    if args.done_flag and args.status_flag is not None:
        print("goc: error: pass only one of --done / --status", file=sys.stderr)
        sys.exit(2)
    # `--board` and `--json` are alternative *renderers*, not a renderer plus a
    # modifier, so passing both is a usage error like `--done`/`--status` above.
    # Refusing beats the `if args.board: … elif args.as_json:` precedence this
    # replaced: that silently returned an ASCII table to a caller who asked for
    # machine-readable output, with exit 0 and nothing on stderr to explain the
    # jq parse error one hop downstream.
    if args.board and args.as_json:
        print(
            "goc: error: pass only one of --board / --json "
            "(alternative renderers)",
            file=sys.stderr,
        )
        sys.exit(2)
    _note_missing_deck()
    cards = load_all_cards()
    closed_since_threshold = parse_closed_since(getattr(args, "closed_since", None))
    if args.done_flag:
        status = "done"
    elif args.status_flag is None:
        # --waiting and --closed-since both surface cards beyond the open
        # queue (active-impeded cards, closed cards): auto-extend the default
        # status to "all" so the subsequent filter has something to narrow.
        # --board spans every status column by design; when it consumes the
        # filtered set (worker-scoped path), the open-only default would
        # otherwise hide the worker's active/closed cards, so extend here too.
        status = (
            "all"
            if (
                closed_since_threshold is not None
                or getattr(args, "waiting", False)
                or args.board
            )
            else "open"
        )
    else:
        status = args.status_flag
    status_filter_explicit = bool(args.done_flag or args.status_flag is not None)
    since = parse_since_filter(args.since)
    if since and status != "done":
        print("goc: error: --since requires --done (or --status done)", file=sys.stderr)
        sys.exit(2)
    stages = parse_stage_filter(args.stage_flag)
    tag_filters = validate_tag_filters(args.tags)
    full_by_title = {t.title: t for t in cards}
    # The query's scope: which cards the reader is looking at. It is kept
    # apart from the lifecycle conjuncts (status, gate, readiness, closure
    # date) because the `--ready` leverage line draws its gated half from this
    # same scope (see below). A scope filter added here reaches both halves.
    scope = {
        "stages": stages,
        "contribution": args.contribution,
        "tags": tag_filters,
        "advances": args.advances,
        "advanced_by": args.advanced_by,
        "worker": args.worker,
    }

    def run_query(*, include_drafts: bool = False) -> list[Card]:
        """Apply the whole query predicate, not just its first stage.

        `--closed-since` and `--waiting` narrow the result *after*
        `filter_cards`, because both read state (`closed_at` instants, the
        impediment overlay) that the generic filter deliberately does not.
        That makes the predicate three-staged, and anything replaying only
        `filter_cards` is answering a different question than the one asked.
        The zero-match draft recount below is the caller that made exactly
        that mistake — it reported drafts as withheld from queries those
        drafts failed on their own merits — so both callers route through
        here and a fourth stage cannot re-split them.

        `include_drafts` is threaded to every axis the draft gate is inlined
        on: `filter_cards`' own conjunct, `card_is_ready` (via it), and
        `live_impeded`. Only then does the recount ask "would this card
        appear here if its draft flag were cleared?" instead of getting
        `False` back from a helper that never looked past the flag.
        """
        rows = filter_cards(
            cards,
            status=status,
            human_gate=args.human_gate,
            since=since,
            ready=args.ready,
            by_title=full_by_title,
            include_drafts=include_drafts,
            **scope,
        )
        if closed_since_threshold is not None:
            rows = [
                t for t in rows
                if (dt := _closed_at_instant(t.closed_at)) is not None
                and dt >= closed_since_threshold
            ]
        if getattr(args, "waiting", False):
            # `--waiting` surfaces *active* impediments. A terminal card can
            # still carry an overlay (closing never clears `waiting_on` /
            # `waiting_until`), but that overlay is stale by definition and is
            # not an actionable wait. A draft scaffold (`card_is_draft`) is not
            # yet real work either — it is hidden from the queue and marked `✎`
            # (not `⏳`) on the board. `live_impeded` owns that rule so this
            # filter, the board's ⏳, and the table's overlay detail line cannot
            # disagree about what counts as impeded — the gate hand-inlined here
            # had already drifted twice.
            rows = [t for t in rows if live_impeded(t, include_drafts=include_drafts)]
        return rows

    filtered = run_query()
    full_values = compute_values(cards)
    filtered = sort_default(filtered, values=full_values, by_title=full_by_title)
    if args.board:
        board_cards = filtered if (status_filter_explicit or args.worker) else cards
        print(
            render_board(
                board_cards, max_rows=args.max_rows, no_color=args.no_color,
                values=full_values, by_title=full_by_title,
            )
        )
    elif args.as_json:
        print(render_json(
            filtered, values=full_values, by_title=full_by_title,
            slim=getattr(args, "slim", False),
        ))
    else:
        # An empty result gets an explicit statement rather than the empty
        # string `render_table` returns, so "matched nothing" stops reading
        # like "did not run" — `render_empty_query_line` carries the why.
        # Scoped to this arm on purpose: `--json` already says `[]` and
        # `--board` already prints its header, and a prose line in either
        # would break their machine-readable / grid shape.
        # The draft conjunct is recovered only on the empty path — the normal
        # query stays one pass. It re-runs the WHOLE query rather than
        # `filter_cards` alone: the count is a claim about what publishing
        # would reveal, so a draft the `--closed-since` window or the
        # `--waiting` overlay rejects on its own merits must not be counted —
        # publishing it reveals nothing, and the clause would send the reader
        # to `goc publish` for no effect.
        #
        # Deliberately unguarded on `status`. A `status != "all"` short-circuit
        # read the draft gate off `filter_cards` alone, where `--status all`
        # genuinely is inert — but `card_is_ready` and `live_impeded` drop
        # drafts without ever consulting the status filter, and the branch
        # above auto-extends an unset `--status` to `all` for `--waiting` /
        # `--closed-since` / `--board`. So the flagless `goc --waiting` took
        # the skipped branch every time and reported a deck of impeded
        # scaffolds as drained. No guard is needed: the recount runs only when
        # the query matched nothing, and with no draft-gated stage active the
        # replay returns that same empty set — count 0, clause absent.
        hidden_drafts = 0
        if not filtered:
            hidden_drafts = len(
                [t for t in run_query(include_drafts=True) if card_is_draft(t)]
            )
        out = (
            render_table(filtered, verbose=args.verbose, no_color=args.no_color, values=full_values, by_title=full_by_title)
            if filtered
            else render_empty_query_line(args, status, hidden_drafts=hidden_drafts)
        )
        # Scope the active-card banner to --worker, mirroring the board path
        # above: the banner is a per-queue "before you claim work" hint, so a
        # worker-scoped queue must see only that worker's claimed cards.
        notice_cards = (
            [t for t in cards
             if args.worker.lower() in _worker_who(t.frontmatter.get("worker")).lower()]
            if args.worker else cards
        )
        active_notice = render_active_notice(notice_cards, values=full_values, by_title=full_by_title) if status == "open" else ""
        # The leverage line's gated half asks the same query as its "Pulling"
        # half with the gate conjunct inverted: which card would this query
        # pull if a human lowered its gate? So it takes the whole `scope`, not
        # only --worker as the banner does. A gated card outside the scope is
        # one this puller could not pull even once ungated. Drawing from the
        # whole deck made a GOC_WORKER-scoped runner ping a human about
        # another worker's card. Only the scope is applied here
        # (`status=None`), not `run_query`: the lifecycle conjuncts are what
        # separate the two halves, and `render_leverage_line` applies the
        # gated half's own: open, gated, unimpeded.
        leverage = (
            render_leverage_line(
                filtered,
                filter_cards(cards, status=None, **scope),
                values=full_values,
                by_title=full_by_title,
            )
            if args.ready else ""
        )
        # `out` is now always non-empty (a table, or the empty-result line),
        # so the queue view always prints something; the banner and the
        # leverage line stay optional.
        lines = [part for part in (active_notice, out, leverage) if part]
        print("\n".join(lines))


def _cmd_validate(args):
    """Walk all cards, parse YAML, check schema conformance. Exit 1 on violations."""
    schema = load_schema()
    cards = load_all_cards()
    all_titles = {t.title for t in cards}
    errors: list[str] = []
    for e in validate_deck_directories():
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for e in validate_skill_dir_parity():
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for e in validate_plugin_mirror_parity():
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for e in validate_hook_registration():
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for e in validate_plugin_hook_registration():
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for t in cards:
        per = validate_card(t, schema, all_titles)
        errors.extend(per)
        if not per and not args.quiet:
            print(f"OK  {t.title}")
        else:
            for e in per:
                print(f"ERROR: {e}", file=sys.stderr)
    # Advisory warnings print first; the exit-gating errors and their
    # remediation hints come last so they stay the most prominent output.
    for w in validate_blocker_coherence(cards):
        print(w.message, file=sys.stderr)
    for w in validate_epic_edge_direction(cards):
        print(w.message, file=sys.stderr)
    for w in validate_waiting_overlay(cards):
        print(w.message, file=sys.stderr)
    for w in validate_dod_method_tags(cards):
        print(w.message, file=sys.stderr)
    for w in validate_decision_verdict_coherence(cards):
        print(w.message, file=sys.stderr)
    for w in validate_body_repeats_frontmatter(cards):
        print(w.message, file=sys.stderr)
    for w in validate_plugin_hook_double_fire():
        print(w.message, file=sys.stderr)
    for e in detect_advance_cycles(cards):
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for e in detect_supersedes_cycles(cards):
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    half_edge_errors = validate_bidirectional_edges(cards)
    for e in half_edge_errors:
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    if half_edge_errors:
        print("Run 'goc repair-edges --apply' to fix.", file=sys.stderr)
    for e in validate_supersedes_targets(cards):
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    for e in validate_superseded_by_targets(cards):
        print(f"ERROR: {e}", file=sys.stderr)
        errors.append(e)
    if not cards:
        # Every other signal this command emits is per-card, so a run that
        # walked zero cards writes nothing at all and exits 0 — identical to a
        # clean pass. That silence is a false green wherever the deck resolved
        # somewhere unintended: `goc install` writes a `pass_filenames: false`
        # pre-commit hook, so the hook (and the CI step) inherits whatever
        # DECK_DIR the cwd produced and never learns which deck it checked.
        # Naming the resolved path is the actionable half — it separates "the
        # deck is empty" from "I am standing in the wrong tree".
        #
        # stderr, and unconditional of --quiet: warnings already go to stderr,
        # and --quiet's contract is suppressing the per-card OK lines on
        # stdout. Under --quiet silence IS the success rendering, which is
        # exactly where the false green is most dangerous. Exit code stays 0 —
        # a freshly scaffolded repo legitimately has an empty deck, and
        # Skill(kickoff) walks new users straight from `goc install` into
        # `goc validate`.
        print(
            f"No cards found in {DECK_DIR} — validated 0 cards "
            f"(structural checks still ran).",
            file=sys.stderr,
        )
    if errors:
        sys.exit(1)


_QUALITY_PROMPT_TEMPLATE = """You are auditing card metadata quality on a project's GoC kanban deck.
Each card has a TITLE, a SUMMARY, and a DEFINITION_OF_DONE checklist.
Evaluate three dimensions per card:

1. TITLE — Is it PO-readable? A non-engineer reading the kanban should
   understand what the card is about WITHOUT opening the body.
   - Bad: "pong-late-hr-stuck-below-50-after-bug-140-path-2"
     (engineer's-jargon: rN refs, path-N, bug-N, math symbols, _md_/_py_,
     camelCase tokens — all rejected by `goc new`)
   - Good: "pong-cannot-recover-prior-task-performance"
   Verdict {{ok: true}} if PO-readable; {{ok: false, rewrite: "...", reason: "..."}} otherwise.

2. SUMMARY — Is it self-contained? Could a cold reader (human or AI agent
   walking into the project tomorrow) understand WHAT the card is and WHY
   it matters from the summary alone, without opening the body?
   - Bad: "Pong's late hit rate is too low" (just restates the title)
   - Good: "Pong's late hit rate ceilings at ~0.35 across every knob
     combination tried on R89 framework HEAD; R88 N=20 confirmed the
     original 10-seed measurement was a positive variance peak..."
   Verdict {{ok: true}} if self-contained; {{ok: false, rewrite: "...", reason: "..."}} otherwise.
   If summary is empty/missing entirely, output {{ok: false, rewrite: "<draft from title>", reason: "missing summary"}}.

3. DOD — Is each item verifiable (binary done/not-done) and concrete?
   - Bad: "- [ ] improve performance" (no metric)
   - Bad: "- [ ] investigate whether X" (hypothesis, not deliverable)
   - Good: "- [ ] reproduce R90's late_HR ≥ 0.50 mean with σ ≤ 0.20
     across 10 seeds × 1500s on current code path"
   For each item that's NOT verifiable, return {{idx: N (0-based), issue: "...", fix: "rewrite..."}}.
   Items that are fine are NOT listed.

Output a JSON ARRAY (one record per card, same order as input). Each record:
{{
  "title": "<card-title>",
  "title_verdict": {{"ok": true}}  OR  {{"ok": false, "rewrite": "...", "reason": "..."}},
  "summary_verdict": {{"ok": true}} OR {{"ok": false, "rewrite": "...", "reason": "..."}},
  "dod_issues": [{{"idx": N, "issue": "...", "fix": "..."}}, ...]   (empty array if all items fine)
}}

CRITICAL: respond with valid JSON ONLY. No prose before/after. No markdown fences.
You may wrap in ```json ... ``` if your tool requires fences; the parser strips them.

CARDS:

{cards_json}
"""


_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def _build_quality_prompt(cards: list[Card]) -> str:
    """Slim cards JSON dump (title, summary, definition_of_done) for the LLM."""
    slim = [
        {
            "title": c.title,
            "summary": c.summary,
            "definition_of_done": c.frontmatter.get("definition_of_done") or "",
        }
        for c in cards
    ]
    return _QUALITY_PROMPT_TEMPLATE.format(cards_json=json.dumps(slim, indent=2))


def _extract_json_payload(raw: str) -> str:
    """Strip optional ```json ... ``` fences; return the inner JSON text."""
    raw = raw.strip()
    m = _FENCED_JSON_RE.search(raw)
    return m.group(1).strip() if m else raw


def _run_sonnet_quality_pass(prompt: str) -> list[dict]:
    """Run `claude --model sonnet -p --output-format json` with `prompt` on stdin.

    The prompt carries every sampled card, so it must not travel as an argv
    element: Linux refuses any single argument over MAX_ARG_STRLEN (128 KiB),
    which a deck of about 80 cards outgrows. A pipe has no such cap, and print
    mode reads its prompt from stdin when none is given on the command line.
    UTF-8 both ways, not the locale's codec, which may lack the template's
    `≥` and `σ`.

    Returns the parsed list-of-verdicts. Raises OSError when `claude` cannot be
    started (FileNotFoundError when no `claude` is on PATH);
    subprocess.CalledProcessError when it exits non-zero; RuntimeError when it
    answers with an error envelope (e.g. not logged in); ValueError, which
    covers json.JSONDecodeError, when the response cannot be parsed.
    """
    cmd = ["claude", "--model", "sonnet", "-p", "--output-format", "json"]
    result = subprocess.run(cmd, input=prompt, capture_output=True, encoding="utf-8", check=True)
    envelope = json.loads(result.stdout)
    if isinstance(envelope, dict) and envelope.get("is_error"):
        raise RuntimeError(f"claude CLI reported error: {envelope.get('result', '')!r}")
    inner_text = envelope.get("result", "") if isinstance(envelope, dict) else str(envelope)
    payload = _extract_json_payload(inner_text)
    verdicts = json.loads(payload)
    if not isinstance(verdicts, list):
        raise ValueError(f"expected JSON array, got {type(verdicts).__name__}")
    return verdicts


def _render_verdict(verdict: dict) -> bool:
    """Print one verdict block to terminal. Returns True if any rewrite proposed."""
    has_rewrite = False
    title = verdict.get("title", "<unknown>")
    print(f"\n=== {title} ===")
    tv = verdict.get("title_verdict") or {}
    if tv.get("ok"):
        print("title:   OK")
    elif tv.get("rewrite"):
        # Mirror _apply_verdict_interactive's guard: only a verdict carrying a
        # rewrite string is an applicable rewrite, so only it counts.
        has_rewrite = True
        print(f"title:   REWRITE — {tv.get('reason', '?')}")
        print(f"  proposed: {tv['rewrite']}")
    else:
        print(f"title:   flagged, no rewrite offered — {tv.get('reason', '?')}")
    sv = verdict.get("summary_verdict") or {}
    if sv.get("ok"):
        print("summary: OK")
    elif sv.get("rewrite"):
        has_rewrite = True
        print(f"summary: REWRITE — {sv.get('reason', '?')}")
        print(f"  proposed: {sv['rewrite']}")
    else:
        print(f"summary: flagged, no rewrite offered — {sv.get('reason', '?')}")
    dod_issues = verdict.get("dod_issues") or []
    # Mirror _apply_dod_rewrite's guard exactly: an applicable rewrite carries
    # `idx`, `fix`, AND a non-whitespace `fix` (a whitespace-only `fix` means
    # "no rewrite offered" — the apply path preserves the original item). A
    # flagged-but-fixless issue prints for visibility but does NOT count toward
    # has_rewrite.
    def _is_fixable(issue: dict) -> bool:
        return "idx" in issue and "fix" in issue and bool(issue["fix"].strip())

    fixable = [issue for issue in dod_issues if _is_fixable(issue)]
    fixless = [issue for issue in dod_issues if not _is_fixable(issue)]
    if fixable:
        has_rewrite = True
        print(f"dod:     {len(fixable)} issue(s)")
        for issue in fixable:
            print(f"  [{issue['idx']}] {issue.get('issue', '?')}")
            print(f"      fix: {issue['fix']}")
    if fixless:
        print(f"dod:     {len(fixless)} flagged, no rewrite offered")
        for issue in fixless:
            print(f"  [{issue.get('idx', '?')}] {issue.get('issue', '?')}")
    if not dod_issues:
        print("dod:     OK")
    return has_rewrite


def _apply_summary_rewrite(card: Card, new_summary: str) -> None:
    """In-place YAML-safe rewrite of the `summary:` field on this card's README.md.

    Routes through `emit_frontmatter` (same pattern as `_apply_dod_rewrite`) so
    a multi-line LLM-authored summary emits as a `|-` block scalar instead of
    a bare unquoted value that would destroy every frontmatter field below it.

    A closed card is refused before anything is written. The guard re-reads
    the card instead of trusting `card`: `goc quality-pass` loads its sample
    before the LLM call and the accept/reject prompts, so a card closed in
    that window still reads as live in the caller's copy.
    """
    _refuse_terminal_mutation(load_card_or_exit(card.path, card.title), "quality-pass")
    readme = card.path / "README.md"
    text = readme.read_text()
    fm, body = parse_frontmatter(text)
    fm["summary"] = new_summary
    readme.write_text(emit_frontmatter(fm, body=body))


def _apply_dod_rewrite(card: Card, issues: list[dict]) -> None:
    """Replace specific DoD items by 0-based index. Other items preserved verbatim.

    Refuses a closed card exactly as `_apply_summary_rewrite` does.
    """
    _refuse_terminal_mutation(load_card_or_exit(card.path, card.title), "quality-pass")
    readme = card.path / "README.md"
    text = readme.read_text()
    fm, body = parse_frontmatter(text)
    dod_text = fm.get("definition_of_done") or ""
    lines = dod_text.splitlines()
    box_indices = _dod_box_indices(lines)
    # An empty/whitespace-only `fix` means "no rewrite offered" — keep the
    # original item verbatim (per this function's contract) rather than
    # blanking it to "- [ ] ". Mirrors the `fixless` (no-`fix`-key) path.
    fix_by_idx = {
        issue["idx"]: issue["fix"]
        for issue in issues
        if "idx" in issue and "fix" in issue and issue["fix"].strip()
    }
    for box_idx, line_idx in enumerate(box_indices):
        if box_idx in fix_by_idx:
            indent = re.match(r"[ \t]*", lines[line_idx]).group(0)
            # A DoD item is a single line; this function replaces ONE item by
            # index, it does not split one item into several. An LLM-authored
            # `fix` may arrive with embedded newlines (a wrapped rewrite, or an
            # accidental second `- [ ]` line). Collapse them to a single space
            # so the rewrite stays one physical line and cannot fabricate an
            # extra checkbox that inflates the box count.
            new_text = re.sub(r"\s*\n\s*", " ", fix_by_idx[box_idx])
            new_text = new_text.lstrip()
            if not new_text.startswith("- ["):
                new_text = f"- [ ] {new_text}"
            lines[line_idx] = indent + new_text
    fm["definition_of_done"] = "\n".join(lines) + ("\n" if not dod_text.endswith("\n") else "")
    readme.write_text(emit_frontmatter(fm, body=body))


def _apply_verdict_interactive(card: Card, verdict: dict, *, auto_yes: bool = False) -> dict:
    """Walk a verdict, prompting accept/reject per dimension. Returns counts of applied edits."""
    applied = {"title": False, "summary": False, "dod": 0}

    def ask(prompt: str) -> bool:
        if auto_yes:
            return True
        return confirm(prompt, default=False)

    tv = verdict.get("title_verdict") or {}
    if not tv.get("ok") and tv.get("rewrite"):
        if ask(f"  apply title rewrite → {tv['rewrite']!r}?"):
            move_cmd = [*_goc_command(), "move", card.title, tv["rewrite"]]
            r = subprocess.run(move_cmd, capture_output=True, text=True, check=False)
            if r.returncode == 0:
                applied["title"] = True
                print(f"    moved → {tv['rewrite']}")
            else:
                print(f"    move failed: {r.stderr.strip()}", file=sys.stderr)

    sv = verdict.get("summary_verdict") or {}
    if not sv.get("ok") and sv.get("rewrite"):
        if ask("  apply summary rewrite?"):
            target_card = card
            if applied["title"]:
                target_card = load_card(DECK_DIR / tv["rewrite"]) or card
            _apply_summary_rewrite(target_card, sv["rewrite"])
            applied["summary"] = True
            print("    summary rewritten")

    dod_issues = verdict.get("dod_issues") or []
    accepted_issues: list[dict] = []
    for issue in dod_issues:
        if ask(f"  apply DoD fix [{issue.get('idx')}] ({issue.get('issue', '?')})?"):
            accepted_issues.append(issue)
    if accepted_issues:
        target_card = card
        if applied["title"]:
            target_card = load_card(DECK_DIR / tv["rewrite"]) or card
        _apply_dod_rewrite(target_card, accepted_issues)
        applied["dod"] = len(accepted_issues)
        print(f"    DoD: {len(accepted_issues)} item(s) rewritten")

    return applied


def _cmd_quality_pass(args):
    """Surface engineer-jargon titles + missing summaries across the existing deck."""
    status_flag = getattr(args, "status_flag", None)
    if getattr(args, "done_flag", False) and status_flag is None:
        status_flag = "done"
    if status_flag is None:
        status_flag = "open"
    llm = args.llm
    limit = args.limit
    dry_run = args.dry_run
    auto_yes = args.auto_yes

    _note_missing_deck()
    cards = load_all_cards()
    if status_flag != "all":
        cards = [c for c in cards if c.status == status_flag]

    title_hits: list[tuple[str, list[str]]] = []
    missing_summary: list[str] = []
    for c in cards:
        antis = _check_title_antipatterns(c.title)
        if antis:
            title_hits.append((c.title, antis))
        summary = (c.summary or "").strip() if hasattr(c, "summary") else ""
        if not summary:
            missing_summary.append(c.title)

    print(f"\nQuality pass over {len(cards)} {_plural(len(cards), 'card')} (status={status_flag}):\n")

    if title_hits:
        print(f"Title antipatterns ({len(title_hits)} {_plural(len(title_hits), 'card')}):")
        for title, reasons in title_hits:
            print(f"  - {title}")
            for r in reasons:
                print(f"      → {r}")
        print("")
    else:
        print("Title antipatterns: clean.\n")

    if missing_summary:
        print(f"Missing summary ({len(missing_summary)} {_plural(len(missing_summary), 'card')}):")
        for title in missing_summary[:20]:
            print(f"  - {title}")
        if len(missing_summary) > 20:
            print(f"  ... and {len(missing_summary) - 20} more")
        print("")
    else:
        print("Missing summary: clean.\n")

    if not llm:
        return

    # Layer 2 rewrites what it audits, so closed cards never reach it, whatever
    # --status selected: a closed card is the deck's record of what it was held
    # to. Layer 1 above still reports on them, since it only reads.
    live = [c for c in cards if c.status not in TERMINAL_STATUSES]
    if len(live) < len(cards):
        closed = len(cards) - len(live)
        print(
            f"Layer-2 (Sonnet pass): skipping {closed} closed {_plural(closed, 'card')} — "
            f"a closed card is the deck's record, so Layer 2 never rewrites one."
        )
        if not live:
            return
    sample = live if limit is None else live[:limit]
    # The guard above covers only an all-closed selection. No deck, a filter
    # that matched nothing, or `--limit 0` leave the sample empty too, and
    # `claude` must not be started, or required, to audit no card.
    if not sample:
        print("Layer-2 (Sonnet pass): no live card selected, so there is nothing to audit.")
        return
    print(f"Layer-2 (Sonnet pass): auditing {len(sample)} {_plural(len(sample), 'card')} via `claude --model sonnet -p`…")
    prompt = _build_quality_prompt(sample)
    try:
        verdicts = _run_sonnet_quality_pass(prompt)
    except FileNotFoundError:
        print(
            "ERROR: cannot run claude: the `claude` CLI is not on PATH; --llm needs Claude Code installed and logged in.",
            file=sys.stderr,
        )
        sys.exit(1)
    except OSError as exc:
        # `claude` is there but could not be started: EACCES without the
        # executable bit, ENOEXEC without a shebang line, E2BIG when the
        # environment outgrows the exec limit. Same shape as
        # `_run_automated_check`.
        print(f"ERROR: cannot run claude: {exc.strerror or exc}", file=sys.stderr)
        sys.exit(1)
    except subprocess.CalledProcessError as e:
        print(f"ERROR: claude CLI failed (exit {e.returncode}): {e.stderr[:500] or e.stdout[:500]}", file=sys.stderr)
        sys.exit(1)
    except RuntimeError as e:
        # The error envelope: `claude` answered, and the answer is an error.
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
    except ValueError as e:
        print(f"ERROR: could not parse Sonnet response: {e}", file=sys.stderr)
        sys.exit(1)

    by_title = {c.title: c for c in sample}
    rewrite_count = 0
    applied_count = {"title": 0, "summary": 0, "dod": 0}
    for verdict in verdicts:
        if _render_verdict(verdict):
            rewrite_count += 1
            if not dry_run:
                card = by_title.get(verdict.get("title", ""))
                if card is None:
                    print("    (card not found in sample; skipping apply)", file=sys.stderr)
                    continue
                applied = _apply_verdict_interactive(card, verdict, auto_yes=auto_yes)
                applied_count["title"] += int(applied["title"])
                applied_count["summary"] += int(applied["summary"])
                applied_count["dod"] += applied["dod"]

    print(f"\nSonnet pass: {len(verdicts)} {_plural(len(verdicts), 'card')} audited, {rewrite_count} with proposed rewrites.")
    if not dry_run:
        print(
            f"Applied: {applied_count['title']} {_plural(applied_count['title'], 'title')}, "
            f"{applied_count['summary']} {_plural(applied_count['summary'], 'summary', 'summaries')}, "
            f"{applied_count['dod']} DoD {_plural(applied_count['dod'], 'item')}."
        )


def _cmd_done(args):
    """Flip status → done; set closed_at; enforce DoD-checkbox rule."""
    titles = args.titles
    force = args.force
    if args.bundle:
        if len(titles) < 2:
            print("goc: error: --bundle requires at least 2 titles", file=sys.stderr)
            sys.exit(2)
        _cmd_done_bundle(titles, force)
        return
    if len(titles) != 1:
        print(
            "goc: error: pass one title (or use --bundle with multiple titles)",
            file=sys.stderr,
        )
        sys.exit(2)
    title = titles[0]
    card_dir = resolve_card_dir(title)
    t = load_card_or_exit(card_dir, title)
    prior = t.status
    if prior == "done":
        print(f"{title}: already done; closed_at unchanged")
        return
    if prior in TERMINAL_STATUSES:
        print(
            f"ERROR: {title}: status is {prior!r} (terminal); "
            f"use the supersede/disprove workflow — 'done' cannot overwrite terminal states",
            file=sys.stderr,
        )
        sys.exit(2)
    if t.dod_freeform and not force:
        print(f"ERROR: {title}: free-form DoD; use --force to bypass enforcement", file=sys.stderr)
        sys.exit(2)
    if t.dod_open > 0:
        print(
            f"ERROR: {title}: {t.dod_open} unchecked DoD "
            f"{_plural(t.dod_open, 'box', 'boxes')}; will not mark done",
            file=sys.stderr,
        )
        sys.exit(2)
    if t.human_gate != "none":
        print(
            f"ERROR: {title}: human_gate is {t.human_gate!r}; "
            f"run `goc decide {title} --decision <choice> --because <reason>` "
            f"to lower the gate before closing.",
            file=sys.stderr,
        )
        sys.exit(2)
    release_error = summary_release_error(t)
    if release_error:
        print(release_error, file=sys.stderr)
        sys.exit(2)
    restore, created_error = created_restore(t, card_dir)
    if created_error:
        print(created_error, file=sys.stderr)
        sys.exit(2)
    _enforce_closure_on_integration_or_exit(title)
    now = _utc_now_iso()
    text = (card_dir / "README.md").read_text()
    if restore:
        text = restore.apply(text)
    text = mutate_frontmatter_field(text, "status", "done")
    text = mutate_frontmatter_field(text, "closed_at", _yaml_inline(now))
    # Closing proves the card is authored; clear any lingering draft flag so a
    # terminal card never carries `draft: true` (which `validate` rejects).
    text = remove_frontmatter_field(text, "draft")
    (card_dir / "README.md").write_text(text)
    print(f"{title}: {prior} → done")
    if restore:
        print(restore.note(title))
    print("Next: goc to see what's open, or ask your agent to \"drain the queue\" (pull-card).")


def _format_bundle_attestation_block(timestamp: str, titles: list[str]) -> str:
    members = "\n".join(f"  - {t}" for t in titles)
    return (
        f"## Closure verification ({timestamp}) — bundled\n"
        f"\n"
        f"- Bundle members:\n{members}\n"
        f"- DoD enforcement: PASS — per-card unchecked-box count was 0 for every member.\n"
        f"- Closed via: `goc done --bundle`\n"
    )


def _format_bundle_closure_entry(timestamp: str, others: list[str]) -> str:
    siblings = ", ".join(others) if others else "(none)"
    return (
        f"## {timestamp} — Closure (bundled)\n"
        f"\n"
        f"- **Bundled with**: {siblings}\n"
    )


def _cmd_done_bundle(titles: list[str], force: bool) -> None:
    """Atomically close a set of cards with shared attestation + cross-refs.

    Preserves per-card DoD enforcement: any unchecked box on any card aborts
    the bundle before mutating disk.
    """
    seen: set[str] = set()
    deduped: list[str] = []
    for title in titles:
        if title in seen:
            print(f"goc: error: --bundle: duplicate title {title!r}", file=sys.stderr)
            sys.exit(2)
        seen.add(title)
        deduped.append(title)
    plan: list[tuple[str, Path, str, "Card"]] = []
    restores: dict[str, CreatedRestore] = {}
    for title in deduped:
        card_dir = resolve_card_dir(title)
        t = load_card_or_exit(card_dir, title)
        if t.status == "done":
            print(
                f"ERROR: {title}: already done; --bundle refuses to re-close",
                file=sys.stderr,
            )
            sys.exit(2)
        if t.status in TERMINAL_STATUSES:
            print(
                f"ERROR: {title}: status is {t.status!r} (terminal); "
                f"use the supersede/disprove workflow — --bundle cannot overwrite terminal states",
                file=sys.stderr,
            )
            sys.exit(2)
        if t.dod_freeform and not force:
            print(
                f"ERROR: {title}: free-form DoD; use --force to bypass enforcement",
                file=sys.stderr,
            )
            sys.exit(2)
        if t.dod_open > 0:
            print(
                f"ERROR: {title}: {t.dod_open} unchecked DoD "
                f"{_plural(t.dod_open, 'box', 'boxes')}; refusing bundled close",
                file=sys.stderr,
            )
            sys.exit(2)
        if t.human_gate != "none":
            print(
                f"ERROR: {title}: human_gate is {t.human_gate!r}; "
                f"run `goc decide {title} --decision <choice> --because <reason>` "
                f"to lower the gate before closing.",
                file=sys.stderr,
            )
            sys.exit(2)
        release_error = summary_release_error(t)
        if release_error:
            print(f"{release_error} Refusing bundled close.", file=sys.stderr)
            sys.exit(2)
        restore, created_error = created_restore(t, card_dir)
        if created_error:
            print(f"{created_error} Refusing bundled close.", file=sys.stderr)
            sys.exit(2)
        if restore:
            restores[title] = restore
        plan.append((title, card_dir, t.status, t))
    for title, _, _, _ in plan:
        _enforce_closure_on_integration_or_exit(title)
    now = _utc_now_iso()
    bundle_titles = [title for title, _, _, _ in plan]
    attestation_block = _format_bundle_attestation_block(now, bundle_titles)
    for title, card_dir, prior, _ in plan:
        log_path = card_dir / "log.md"
        others = [other for other in bundle_titles if other != title]
        closure_entry = _format_bundle_closure_entry(now, others)
        existing = log_path.read_text() if log_path.exists() else ""
        appendix = attestation_block + "\n" + closure_entry
        log_path.write_text(
            (existing.rstrip() + "\n\n" + appendix) if existing.strip() else appendix
        )
        text = (card_dir / "README.md").read_text()
        restore = restores.get(title)
        if restore:
            text = restore.apply(text)
        text = mutate_frontmatter_field(text, "status", "done")
        text = mutate_frontmatter_field(text, "closed_at", _yaml_inline(now))
        text = remove_frontmatter_field(text, "draft")
        (card_dir / "README.md").write_text(text)
        print(f"{title}: {prior} → done")
        if restore:
            print(restore.note(title))
    print(f"\nBundled close: {len(plan)} {_plural(len(plan), 'card')}.")
    print("Next: commit the closures together.")


# ────────────────────────────────────────────────────────────────────────────
# Auto-commit policy — claim/decide/advance state changes can commit
# immediately so multi-branch deck work synchronizes via git rather than
# racing on uncommitted YAML. The default is configured in
# .game-of-cards/config.yaml; per-command flags override it.


def _git_head_texts(rel_paths: list[str], git_cwd: str) -> dict[str, str | None] | None:
    """Return HEAD's text for each path, relative to `git_cwd`.

    A path HEAD lacks maps to None; so does every path in a repository that
    has no commit yet. One `git cat-file --batch` round trip serves every
    path, rather than a `git show` each, because an epic's commit consults one
    counterpart per child. The `./` prefix resolves each path against
    `git_cwd` rather than the top of the repository, which matters when the
    deck lives below it. Returns None when git itself fails, so the caller
    falls back instead of guessing.
    """
    if not rel_paths:
        return {}
    proc = subprocess.run(
        ["git", "cat-file", "--batch"],
        input="".join(f"HEAD:./{p}\n" for p in rel_paths).encode(),
        capture_output=True,
        cwd=git_cwd,
        check=False,
    )
    if proc.returncode != 0:
        return None
    out = proc.stdout
    texts: dict[str, str | None] = {}
    pos = 0
    for p in rel_paths:
        end = out.find(b"\n", pos)
        if end < 0:
            return None
        fields = out[pos:end].split()
        pos = end + 1
        # A found object answers `<oid> <type> <size>` and then its content;
        # anything else (`<name> missing`, `<name> ambiguous`) has no content.
        if len(fields) != 3 or not fields[2].isdigit():
            texts[p] = None
            continue
        size = int(fields[2])
        content = out[pos:pos + size]
        pos += size + 1
        texts[p] = content.decode("utf-8", errors="replace") if fields[1] == b"blob" else None
    return texts


def _uncommitted_edge_counterparts(card_dirs: list[Path], git_cwd: str) -> list[tuple[Path, bool]]:
    """Return the edge counterparts a commit of `card_dirs` must carry along.

    A counterpart qualifies when a card in the commit records an edge to it,
    the counterpart's worktree README records the other half, and its
    committed README does not. Committing the card without it would give HEAD
    a half-edge that the worktree does not have, and a fresh clone would fail
    `goc validate` on it. `goc new <child> --advances <parent>` without
    `--commit` leaves exactly that state: it writes the parent's half and
    commits nothing.

    Returns `(card_dir, whole)` pairs. `whole` is True when HEAD lacks the
    counterpart card altogether, so the commit must take its log.md as well
    as the README that holds the edge. Each counterpart taken is checked the
    same way in turn, because git commits a README whole, and it would
    otherwise bring along its own edges to cards HEAD has not seen.

    A draft counterpart is never added. Whether a draft may join the commit
    for the sake of an edge is the open decision on
    `auto-commit-publishes-dangling-edges-when-counterpart-endpoint-is-a-draft`.
    A counterpart whose committed README already records the edge stays out,
    so its unrelated uncommitted edits are not swept along. Removals are not
    tracked: no default flow leaves a removal half-written (`goc unadvance`
    commits both endpoints).
    """
    taken = {d.name for d in card_dirs}
    queue = list(card_dirs)
    extra: list[tuple[Path, bool]] = []
    while queue:
        try:
            card = load_card(queue.pop(0))
        except FrontmatterError:
            continue
        if card is None:
            continue
        # counterpart dir -> the inverse fields whose worktree copy names `card`
        wanted: dict[Path, list[str]] = {}
        for field, inverse in INVERSE_REL.items():
            refs = card.frontmatter.get(field)
            if not isinstance(refs, list):
                continue
            for ref in refs:
                # Frontmatter is untrusted: only a bare card-directory name may
                # become a path (see resolve_card_dir), and never a dot entry.
                if not isinstance(ref, str) or ref in taken or ref != Path(ref).name or ref in {"", ".", ".."}:
                    continue
                ref_dir = DECK_DIR / ref
                try:
                    other = load_card(ref_dir)
                except FrontmatterError:
                    continue
                if other is None or card_is_draft(other) or not _edge_field_lists(other, inverse, card.title):
                    continue
                wanted.setdefault(ref_dir, []).append(inverse)
        if not wanted:
            continue
        rel = {d: (d / "README.md").relative_to(DECK_ROOT).as_posix() for d in wanted}
        head = _git_head_texts(list(rel.values()), git_cwd)
        if head is None:
            return extra
        for ref_dir, inverses in wanted.items():
            text = head.get(rel[ref_dir])
            if text is not None:
                try:
                    committed, _ = parse_frontmatter(text)
                except FrontmatterError:
                    committed = {}  # an unparseable committed copy records nothing
                if all(
                    isinstance(committed.get(inverse), list) and card.title in committed[inverse]
                    for inverse in inverses
                ):
                    continue
            taken.add(ref_dir.name)
            queue.append(ref_dir)
            extra.append((ref_dir, text is None))
    return extra


def _git_auto_commit(card_dirs: list[Path], message: str, *, exclude_draft: bool = True) -> bool:  # noqa: PLR0911
    """Stage README.md + log.md across the given card dirs and commit.

    Returns True if a commit landed; False if skipped (not a git repo,
    mid-merge/rebase/cherry-pick, no diff to commit, or git missing).
    Skipping is silent and non-fatal — the state mutation already wrote
    to disk; an autocommit failure shouldn't roll that back.

    With `exclude_draft` (the default), unauthored draft scaffolds
    (`card_is_draft`) are dropped from the commit set: a consumer with
    `workflow.auto_commit: true` must not publish a card that is still a
    placeholder — exactly the dedup/supersede race the draft state guards
    against. The verbs that release a freshly-authored card through here clear
    the draft flag first (`goc publish` and the `goc status active` claim), so
    the card is no longer a draft by the time it reaches here; `goc done` clears
    it too but leaves the commit to the caller. The lone caller that opts out is
    `goc new --commit`, an explicit user action that must commit the new card
    together with its edge writes to avoid a half-edge (one endpoint committed,
    the other left untracked). External auto-commit services bypass goc
    entirely and must filter drafts themselves — see
    `.game-of-cards/config.yaml`.

    The commit also carries every edge counterpart holding the uncommitted
    other half of an edge a committed card records
    (`_uncommitted_edge_counterparts`), so HEAD never gains a half-edge the
    worktree does not have. The release commit is the case that needs it:
    `goc new <child> --advances <parent>` without `--commit`, the default,
    writes the parent's `advanced_by` and leaves it uncommitted, so releasing
    the child commits the child's README.md + log.md plus the parent's
    README.md. Git commits that README whole, other uncommitted edits in it
    included. A counterpart whose committed README already records the edge
    stays out, and a draft counterpart is never added."""
    if not card_dirs:
        return False
    if exclude_draft:
        kept: list[Path] = []
        for d in card_dirs:
            try:
                c = load_card(d)
            except FrontmatterError:
                c = None  # unparseable: keep it — the mutation still needs committing
            if c is not None and card_is_draft(c):
                continue
            kept.append(d)
        card_dirs = kept
        if not card_dirs:
            return False
    # Deck files may live in the shared primary working tree (DECK_ROOT),
    # not the current worktree (REPO_ROOT). Git operations on deck files
    # must use DECK_ROOT so relative paths and staging work correctly.
    git_cwd = str(DECK_ROOT)
    try:
        repo_check = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            text=True,
            cwd=git_cwd,
            check=False,
        )
        if repo_check.returncode != 0:
            return False
        git_dir = Path(repo_check.stdout.strip())
        if not git_dir.is_absolute():
            git_dir = DECK_ROOT / git_dir
        # REBASE_HEAD alone is insufficient: it is absent at a paused
        # interactive-rebase stop (break/edit step). The rebase state
        # directory (rebase-merge for the merge backend, rebase-apply for
        # the apply backend) is present for the whole rebase, so check it too.
        if any(
            (git_dir / sf).exists()
            for sf in ("MERGE_HEAD", "REBASE_HEAD", "CHERRY_PICK_HEAD", "rebase-merge", "rebase-apply")
        ):
            print("  (auto-commit skipped: merge/rebase/cherry-pick in progress)", file=sys.stderr)
            return False
        counterparts = _uncommitted_edge_counterparts(card_dirs, git_cwd)
        card_files = [(d, ("README.md", "log.md")) for d in card_dirs]
        card_files += [(d, ("README.md", "log.md") if whole else ("README.md",)) for d, whole in counterparts]
        paths: list[str] = [
            str(p.relative_to(DECK_ROOT))
            for d, fnames in card_files
            for fname in fnames
            if (p := d / fname).exists()
        ]
        if not paths:
            return False
        # capture_output on both: an uncaptured child inherits goc's stdout and
        # writes to it immediately, while CPython block-buffers goc's own prints
        # whenever stdout is a pipe — so `git commit`'s porcelain summary landed
        # AHEAD of the verb line that announced the mutation everywhere output
        # is captured (agent tool calls, CI logs, `goc … | head`). goc already
        # reports the commit itself with its own `  committed` line; the summary
        # was redundant as well as misordered. Same fix the `git mv` call site
        # took in `move-fallback-leaks-git-fatal`, which is why every other
        # subprocess.run in this module already captures.
        subprocess.run(
            ["git", "add", "--", *paths],
            check=True, cwd=git_cwd, capture_output=True, text=True,
        )
        diff_check = subprocess.run(
            # `--quiet` already suppresses the diff, so this one never leaked
            # in practice; captured anyway so "no child writes to goc's stdout"
            # holds for every call in the module rather than for the two that
            # happened to be noisy.
            ["git", "diff", "--cached", "--quiet", "--", *paths],
            cwd=git_cwd,
            check=False,
            capture_output=True,
            text=True,
        )
        if diff_check.returncode == 0:
            return False
        subprocess.run(
            ["git", "commit", "-m", message, "--", *paths],
            check=True, cwd=git_cwd, capture_output=True, text=True,
        )
        if counterparts:
            names = ", ".join(d.name for d, _ in counterparts)
            holds = "it holds" if len(counterparts) == 1 else "they hold"
            print(f"  also committed {names}: {holds} the other half of an edge this commit records")
        return True
    except subprocess.CalledProcessError as e:
        # Capturing must not silence the failure path. git's own diagnostic
        # (a rejected commit on stderr, a refusing pre-commit hook usually on
        # stdout) used to reach the terminal only by virtue of being
        # uncaptured; it now lives on the exception, so replay it here rather
        # than trading a leak for a silent failure.
        print(f"  (auto-commit failed: {e})", file=sys.stderr)
        for stream in (e.stderr, e.stdout):
            if isinstance(stream, str) and stream.strip():
                for line in stream.rstrip().splitlines():
                    print(f"    {line}", file=sys.stderr)
        return False
    except FileNotFoundError:
        return False


def _coerce_config_bool(value, *, default: bool) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"1", "true", "yes", "on"}:
            return True
        if normalized in {"0", "false", "no", "off"}:
            return False
    return bool(value)


def _validate_commit_flags(commit: bool, no_commit: bool) -> None:
    """Exit 2 on mutually-exclusive --commit / --no-commit BEFORE any disk
    write. Mutating verbs must call this at entry so a flag-conflict error
    can never leave a card half-mutated on disk without an auto-commit."""
    if commit and no_commit:
        print("ERROR: pass only one of --commit / --no-commit", file=sys.stderr)
        sys.exit(2)


def _reject_invalid_worker_flag(flag: str, value: str | None) -> None:
    """Exit 2 on a worker-flag value the frontmatter contract cannot hold.

    Two independent constraints, both enforced by code that runs far downstream
    of the CLI:

    * `validate_card` refuses an empty or whitespace-only `worker` (and the same
      for its `who` / `where` sub-keys), so a blank value writes a card the
      engine's own validator then rejects — the writing verb having already
      printed a success line and exited 0.
    * `worker` has no block-scalar form — `_emit_worker` routes every scalar
      through `_yaml_inline` — so ANY line break is unemittable, LF included,
      and reaching the emitter raises a bare `FrontmatterError` traceback
      instead of the CLI's `ERROR:` + exit 2 contract.

    Callers invoke this at verb entry, before any card is read or created, so a
    refusal leaves the deck byte-identical. `None` means the flag was omitted.
    Both predicates are borrowed from the components that enforce them —
    `str.strip()` from `validate_card`, `_contains_line_break` from the emitter
    — so the boundary guard cannot drift from what actually round-trips.
    """
    if value is None:
        return
    if not value.strip():
        print(f"ERROR: {flag} must not be empty or whitespace-only", file=sys.stderr)
        sys.exit(2)
    if _contains_line_break(value):
        print(
            f"ERROR: {flag} must not contain a line break; the worker field "
            f"has no multi-line form",
            file=sys.stderr,
        )
        sys.exit(2)


def _refuse_terminal_mutation(card: Card, verb: str, *, override: str | None = None) -> None:
    """Exit 2 if `card` is closed, before `goc <verb>` writes anything to it.

    A `done` / `disproved` / `superseded` card is the deck's record of what was
    contracted and how it ended, so a verb that would layer fresh state onto it
    refuses instead. Callers invoke this right after `load_card_or_exit`, ahead
    of every disk write, so a refusal leaves the card byte-identical. It is the
    shared guard `terminal-status-guard-missing-across-mutation-verbs` decided
    on: each guarded verb calls it instead of inlining its own check, so their
    refusals cannot drift apart.

    The forward path the message names is `Skill(finish-card)` "After closure":
    file a new card and point to it from the closed card's log.md. It does not
    offer `goc status <title> superseded --by <new>` — `_cmd_status` refuses
    every terminal card, so that command cannot apply to any card stopped here.

    `override` is the flag that bypasses the refusal, for the one verb that has
    one: `goc move --force`, kept for a deliberate correction of the record such
    as a slug normalization. The message names it, so the escape hatch is found
    from the refusal itself; a verb without one is told of no flag it lacks.
    """
    if card.status not in TERMINAL_STATUSES:
        return
    bypass = (
        f" `{override}` overrides this refusal; keep it for a deliberate correction "
        f"of the record."
        if override else ""
    )
    print(
        f"ERROR: {card.title}: status is {card.status!r} (terminal); `goc {verb}` "
        f"does not modify closed cards — a closed card is the deck's record. If it "
        f"needs revisiting, file a new card for the work and point to it from "
        f"{card.title}'s log.md with a dated post-close amendment "
        f"(Skill(finish-card) 'After closure').{bypass}",
        file=sys.stderr,
    )
    sys.exit(2)


def _refuse_invalid_input(reason: str) -> None:
    """Exit 2 with `ERROR: <reason>`, before `goc <verb>` writes anything.

    The strict-refuse shape decided on by
    `mutation-verbs-accept-invalid-input-and-report-misleading-no-op-success`
    for input a mutation verb cannot act on as asked — an edge that is not
    there to remove or is already there to add, a self-edge, one that would
    close a cycle, a decision or its reasoning left blank, a `--skip` naming
    no configured check, a wait whose `--until` has already elapsed. Printing
    the success line anyway, over a no-op or an empty record, or over a wait
    that hides nothing, misleads every caller that trusts the exit code, the
    `--commit`-driven scripts and agents above all. What makes input invalid
    is verb-specific, so each verb keeps its predicate inline and calls this
    ahead of every disk write: a refusal leaves the deck byte-identical, and
    the family's refusals share one emission instead of drifting apart.
    """
    print(f"ERROR: {reason}", file=sys.stderr)
    sys.exit(2)


def _commit_override(commit: bool, no_commit: bool) -> bool | None:
    if commit and no_commit:
        print("ERROR: pass only one of --commit / --no-commit", file=sys.stderr)
        sys.exit(2)
    if commit:
        return True
    if no_commit:
        return False
    return None


def _deck_is_git_tracked() -> bool:
    """Return True if DECK_DIR sits inside a git repo and is not gitignored."""
    try:
        repo_check = subprocess.run(
            ["git", "rev-parse", "--git-dir"],
            capture_output=True,
            cwd=str(DECK_ROOT),
            check=False,
        )
        if repo_check.returncode != 0:
            return False
        # git check-ignore exits 0 if the path IS ignored, 1 if NOT ignored.
        ignore_check = subprocess.run(
            ["git", "check-ignore", "-q", str(DECK_DIR)],
            capture_output=True,
            cwd=str(DECK_ROOT),
            check=False,
        )
        return ignore_check.returncode != 0
    except FileNotFoundError:
        return False


_autocommit_warning_emitted: bool = False


def auto_commit_enabled(override: bool | None = None) -> bool:
    global _autocommit_warning_emitted
    if override is not None:
        return override
    if not _deck_is_git_tracked():
        return False
    config = load_deck_config()
    workflow = config.get("workflow") or {}
    enabled = _coerce_config_bool(workflow.get("auto_commit"), default=True)
    if not enabled and not _autocommit_warning_emitted:
        _autocommit_warning_emitted = True
        print(
            "  Warning: auto_commit is disabled but the deck is version-controlled."
            " Parallel agents will not see claim/progress state until you commit manually.",
            file=sys.stderr,
        )
    return enabled


def _enforce_closure_on_integration_or_exit(title: str) -> None:
    """When workflow.closure_on_integration is enabled, refuse closure unless
    HEAD is reachable from origin/main.

    Multi-team policy: a card cannot transition to `done` until its work is
    integrated to the canonical branch — `done` must mean "visible to every
    participant", not just "locally DoD-complete". Opt-in; default off.

    The HEAD tested is `REPO_ROOT`'s, the checkout holding the work being
    closed, where attest's automated checks run too. It differs from
    `DECK_ROOT` only under `worktree_deck: shared`, where the deck sits in the
    primary working tree but the work in the linked worktree goc runs from.
    Testing the primary's HEAD there closed unmerged worktree work, and refused
    integrated work whenever the primary held an unpushed commit (an
    auto-committed claim). Refs are shared between worktrees, so the fetch
    updates the same `origin/main` from either tree.
    """
    config = load_deck_config()
    workflow = config.get("workflow") or {}
    if not _coerce_config_bool(workflow.get("closure_on_integration"), default=False):
        return
    if not _deck_is_git_tracked():
        return
    git_cwd = str(REPO_ROOT)
    fetch = subprocess.run(
        ["git", "fetch", "--quiet", "origin", "main"],
        capture_output=True,
        text=True,
        cwd=git_cwd,
        check=False,
    )
    if fetch.returncode != 0:
        print(
            "  Warning: closure_on_integration is enabled but `git fetch origin main` failed; skipping check",
            file=sys.stderr,
        )
        return
    check = subprocess.run(
        ["git", "merge-base", "--is-ancestor", "HEAD", "origin/main"],
        capture_output=True,
        cwd=git_cwd,
        check=False,
    )
    if check.returncode == 1:
        print(
            f"ERROR: {title}: closure_on_integration is enabled and HEAD is not"
            " reachable from origin/main. Integrate the work (merge or push)"
            " before closing — `done` must be visible to every participant.",
            file=sys.stderr,
        )
        sys.exit(2)
    if check.returncode != 0:
        print(
            "  Warning: closure_on_integration is enabled but `git merge-base"
            " --is-ancestor` could not determine reachability (git error);"
            " skipping check",
            file=sys.stderr,
        )
        return


def claim_push_enabled() -> bool:
    """Return True when workflow.claim_push is set; default off.

    When enabled, `goc status <title> active` pushes the claim commit to the
    current branch's upstream (`@{u}`: the branch `branch.<name>.merge` names
    at the remote `branch.<name>.remote`) and retries once on non-fast-forward,
    aborting if a rebase conflict reveals a concurrent claim. The upstream is
    where the other workers read, whatever the local branch is called: a
    per-agent branch tracking `origin/main` claims on `origin/main`, and a
    clone whose remote is `upstream` claims on `upstream/main`. A branch with
    no remote upstream pushes to `origin/<branch>` instead, and the success
    line says so (`_claim_push_target`). Off by default to preserve the solo
    workflow where pushes are user-driven.
    """
    if not _deck_is_git_tracked():
        return False
    config = load_deck_config()
    workflow = config.get("workflow") or {}
    return _coerce_config_bool(workflow.get("claim_push"), default=False)


@dataclass(frozen=True)
class _ClaimPushTarget:
    """Where `_git_claim_push_with_retry` publishes a claim and compares it.

    `git push <remote> HEAD:<ref>` publishes the claim, `git fetch <remote>
    <ref>` refreshes `tracking` (the local remote-tracking ref of that
    branch), and the rebase and the racing-worker lookup read `tracking`.
    `shown` names the branch in every message (`origin/main`). `upstream` is
    False when the claim fell back to `origin/<branch>`.
    """

    remote: str
    ref: str
    tracking: str
    shown: str
    upstream: bool


def _claim_push_target(git_cwd: str, branch: str) -> _ClaimPushTarget:
    """Resolve where a claim made on `branch` goes: the branch's upstream.

    git-rev-parse(1) on `@{upstream}`: "A branch B may be set up to build on
    top of a branch X (configured with branch.<name>.merge) at a remote R
    (configured with branch.<name>.remote)". The claim must land on X at R,
    where the workers sharing that upstream read and race. Pushing to the
    remote branch named after the local one, as goc once did, made a per-agent
    branch tracking `origin/main` create a side branch nobody reads, and a
    remote not called `origin` fail every claim
    (`claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed`).
    `for-each-ref`'s `%(upstream)` maps X to its remote-tracking ref even
    before that ref exists locally; `rev-parse @{u}` fails until it does.

    A branch with no upstream, with a local one (remote `.`), or with one no
    fetch refspec maps has no remote branch to honour, so its claim keeps the
    older destination, `origin/<branch>`, with `upstream=False`.
    """

    def git_value(*argv: str) -> str:
        proc = subprocess.run(["git", *argv], capture_output=True, text=True, cwd=git_cwd, check=False)
        return proc.stdout.strip() if proc.returncode == 0 else ""

    remote = git_value("config", "--get", f"branch.{branch}.remote")
    ref = git_value("config", "--get", f"branch.{branch}.merge")
    # Ref names cannot contain a space, so it separates the two atoms safely.
    tracking, _, shown = git_value(
        "for-each-ref", "--format=%(upstream) %(upstream:short)", f"refs/heads/{branch}"
    ).partition(" ")
    if remote and remote != "." and ref and tracking:
        return _ClaimPushTarget(remote, ref, tracking, shown or tracking, upstream=True)
    return _ClaimPushTarget(
        "origin", f"refs/heads/{branch}", f"refs/remotes/origin/{branch}", f"origin/{branch}", upstream=False
    )


def _git_claim_push_with_retry(card_dir: Path, title: str) -> bool:
    """Push the just-committed claim to the branch's upstream and retry once on non-fast-forward.

    The destination comes from `_claim_push_target`: the current branch's
    upstream, so every worker whose branch tracks the same remote branch sees
    the claim and races on it, whatever their local branches are called.
    Conflict semantics (per the design-claim-protocol decision): re-fetch and
    rebase on top of that remote branch. If the rebase fails — meaning another
    worker modified the same card concurrently — abort cleanly with the racing
    worker's identity so the caller knows the claim did not stick. Every line
    names the remote branch the claim went to or was compared against.

    Returns True on a clean push; False when the claim could not be published
    (the local commit is preserved either way; the caller decides what to do).
    """
    git_cwd = str(DECK_ROOT)
    branch_proc = subprocess.run(
        ["git", "rev-parse", "--abbrev-ref", "HEAD"],
        capture_output=True,
        text=True,
        cwd=git_cwd,
        check=False,
    )
    branch = branch_proc.stdout.strip()
    if not branch or branch == "HEAD":
        print("  Warning: detached HEAD; claim was committed locally but not pushed", file=sys.stderr)
        return False

    target = _claim_push_target(git_cwd, branch)
    where = target.shown
    push_argv = ["git", "push", target.remote, f"HEAD:{target.ref}"]

    def report_pushed(after_rebase: bool) -> None:
        notes = ["after rebase"] if after_rebase else []
        if not target.upstream:
            # Workers on other branches do not read origin/<branch>; say why it went there.
            notes.append(f"{branch} has no remote upstream")
        print(f"  pushed to {where}" + (f" ({'; '.join(notes)})" if notes else ""))

    push = subprocess.run(
        push_argv,
        capture_output=True,
        text=True,
        cwd=git_cwd,
        check=False,
    )
    if push.returncode == 0:
        report_pushed(after_rebase=False)
        return True

    fetch = subprocess.run(
        ["git", "fetch", "--quiet", target.remote, target.ref],
        capture_output=True,
        text=True,
        cwd=git_cwd,
        check=False,
    )
    if fetch.returncode != 0:
        print(
            f"  push to {where} failed and fetch failed: {(push.stderr or push.stdout).strip()}",
            file=sys.stderr,
        )
        return False

    rebase = subprocess.run(
        ["git", "rebase", target.tracking],
        capture_output=True,
        text=True,
        cwd=git_cwd,
        check=False,
    )
    if rebase.returncode != 0:
        subprocess.run(["git", "rebase", "--abort"], cwd=git_cwd, check=False, capture_output=True)
        other = "<unknown>"
        try:
            rel = card_dir.relative_to(DECK_ROOT)
            remote_readme = subprocess.run(
                ["git", "show", f"{target.tracking}:{rel.as_posix()}/README.md"],
                capture_output=True,
                text=True,
                cwd=git_cwd,
                check=False,
            )
            if remote_readme.returncode == 0:
                fm, _body = parse_frontmatter(remote_readme.stdout)
                worker = fm.get("worker")
                if isinstance(worker, dict):
                    other = str(worker.get("who") or "<unknown>")
                elif isinstance(worker, str) and worker:
                    other = worker
        except Exception:
            pass
        print(
            f"ERROR: {title}: claim race — already claimed by {other!r} on {where}."
            f" Your local claim commit is unpushed; reset to {where} and pull a different card.",
            file=sys.stderr,
        )
        return False

    push2 = subprocess.run(
        push_argv,
        capture_output=True,
        text=True,
        cwd=git_cwd,
        check=False,
    )
    if push2.returncode == 0:
        report_pushed(after_rebase=True)
        return True
    print(
        f"  push to {where} failed after rebase: {(push2.stderr or push2.stdout).strip()}",
        file=sys.stderr,
    )
    return False


# ────────────────────────────────────────────────────────────────────────────
# Closure attestation — runs layer-2 (project) + layer-3 (GoC) DoD checks
# defined in .game-of-cards/config.yaml and records the result in log.md.


def load_deck_config() -> dict:
    """Return the deck's settings: `.game-of-cards/config.yaml`, else the
    legacy `.claude/config.yaml`, else an empty closure-check config.

    A file that is there but cannot be read raises `DeckConfigError`, naming
    the file, the line and the reason. It is never read as "no config": each
    caller then applies its own default, and those defaults can reverse the
    file — `auto_commit: false` starts committing, `closure_on_integration:
    true` stops guarding `goc done`, and attest finds no checks, all without a
    word (`unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on`).
    A non-mapping file raises too, rather than returning a list or str that
    crashes every caller's `.get()`. `cli()` refuses before any verb runs, so
    the CLI shows the error and never a traceback (`_unreadable_config_error`).
    """
    for path in (GAME_OF_CARDS_CONFIG_FILE, LEGACY_DECK_CONFIG_FILE):
        if path.exists():
            return _read_config_file(path)
    return {"layer_2_project_dod": [], "layer_3_goc_dod": []}


def _unreadable_config_error() -> DeckConfigError | None:
    """The config.yaml this run reads but cannot, or None when it reads them all.

    Two files can govern a run: the deck root's own (`load_deck_config`) and,
    in a linked worktree, the primary's, which decides `worktree_deck: shared`
    when the roots are resolved on import (`_ROOTS_CONFIG_ERROR`).
    """
    if _ROOTS_CONFIG_ERROR is not None:
        return _ROOTS_CONFIG_ERROR
    try:
        load_deck_config()
    except DeckConfigError as exc:
        return exc
    return None


def refuse_unreadable_config(exc: DeckConfigError) -> None:
    """Exit 2 naming the config.yaml goc cannot read: file, line, reason.

    `cli()` calls this before any verb runs. A mutating verb reads
    `auto_commit` only after its write, so failing there would leave the card
    changed on disk and uncommitted. The console script calls it as well, for
    `goc install` / `goc upgrade`, which do not pass through `cli()`.
    """
    print(
        f"ERROR: {exc}\n"
        "goc refuses to run on its defaults in place of this file: they could reverse "
        "what it sets (auto_commit, claim_push, closure_on_integration, worktree_deck, "
        "skills_source, the attest checks). Fix the file and re-run.",
        file=sys.stderr,
    )
    sys.exit(2)


SKILLS_SOURCE_VALUES = ("plugin", "vendored", "auto")
DEFAULT_SKILLS_SOURCE = "auto"


def get_skills_source() -> str:
    """Return the configured `skills_source` value, or 'auto' if absent/invalid.

    Reads `.game-of-cards/config.yaml` (or the legacy `.claude/config.yaml`).
    Invalid values fall back to 'auto' silently — the config is meant to be
    forward-compatible. A file that cannot be read is no value at all, and
    raises `DeckConfigError` (`load_deck_config`).
    """
    value = load_deck_config().get("skills_source")
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in SKILLS_SOURCE_VALUES:
            return normalized
    return DEFAULT_SKILLS_SOURCE


def _claude_plugin_present() -> bool:
    """True if the Claude Code GoC plugin appears installed on this host.

    Looks under `$CLAUDE_PLUGIN_ROOT` (if set) and the default Claude Code
    plugin directory (`~/.claude/plugins`) for a `game-of-cards*` plugin
    payload with a `skills/` subtree. Used only to resolve `skills_source: auto`.

    Accepted layouts (verified against live Claude Code installs):
      <root>/skills/                                          (root is the payload, e.g. CLAUDE_PLUGIN_ROOT)
      <root>/game-of-cards*/skills/                           (legacy direct)
      <root>/<marketplace>/game-of-cards*/skills/             (legacy 2-level)
      <root>/cache-or-data/<mkt>/game-of-cards*/<ver>/skills/ (modern versioned)

    The walk uses `rglob` to find any `game-of-cards*` directory and then
    accepts the payload if `skills/` is a direct child OR a grandchild
    (covering the `<plugin>/<version>/skills/` layout). `Path.rglob` does
    not follow symlinks in CPython 3.10+, so symlink loops can't hang it.
    """
    candidates: list[tuple[Path, bool]] = []
    env_root = os.environ.get("CLAUDE_PLUGIN_ROOT")
    if env_root:
        candidates.append((Path(env_root), True))
    candidates.append((Path.home() / ".claude" / "plugins", False))
    for root, is_env_root in candidates:
        try:
            if not root.exists() or not root.is_dir():
                continue
        except OSError:
            continue
        # CLAUDE_PLUGIN_ROOT is set only for the GoC plugin's own payload root,
        # so `<root>/skills/` alone confirms presence — its basename is the
        # version (e.g. `0.0.25`) on marketplace installs, not `game-of-cards`.
        # The `~/.claude/plugins` container holds many plugins, so there the
        # name guard still avoids a false positive from a non-GoC `skills/` dir.
        if (root / "skills").is_dir() and (
            is_env_root or root.name.startswith("game-of-cards")
        ):
            return True
        try:
            for plugin_dir in root.rglob("game-of-cards*"):
                if not plugin_dir.is_dir():
                    continue
                if (plugin_dir / "skills").is_dir():
                    return True
                try:
                    for version_dir in plugin_dir.iterdir():
                        if version_dir.is_dir() and (version_dir / "skills").is_dir():
                            return True
                except OSError:
                    continue
        except OSError:
            continue
    return False


def effective_skills_source() -> str:
    """Resolve the configured `skills_source` to a concrete 'plugin' or 'vendored'.

    'plugin' or 'vendored' configured → return as-is.
    'auto' (or unset/invalid) → detect Claude Code GoC plugin presence;
    return 'plugin' if found, else 'vendored'. The vendored fallback
    preserves the historical default for installs that predate this key.
    """
    configured = get_skills_source()
    if configured != "auto":
        return configured
    return "plugin" if _claude_plugin_present() else "vendored"


GOC_PLUGIN_NAME = "game-of-cards"


def _read_enabled_plugins(settings_path: Path) -> dict:
    """Return one settings file's `enabledPlugins` map, or {} on any problem.

    Tolerates a missing/unreadable file, non-JSON content, a non-dict root,
    or an `enabledPlugins` value that is not a dict — every such case yields
    {} so the caller can merge without special-casing.
    """
    try:
        data = json.loads(settings_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    enabled = data.get("enabledPlugins")
    return enabled if isinstance(enabled, dict) else {}


def _resolve_enabled_plugins(repo_root: Path, home: Path) -> dict:
    """Merge `enabledPlugins` across the settings cascade, most-specific last.

    Precedence (low → high): user `~/.claude/settings.json`, project
    `<repo>/.claude/settings.json`, project-local
    `<repo>/.claude/settings.local.json`. A later source overrides an earlier
    one per plugin key, matching Claude Code's own resolution.
    """
    merged: dict = {}
    for path in (
        home / ".claude" / "settings.json",
        repo_root / ".claude" / "settings.json",
        repo_root / ".claude" / "settings.local.json",
    ):
        merged.update(_read_enabled_plugins(path))
    return merged


def _enabled_goc_plugin_key(repo_root: Path, home: Path) -> str | None:
    """Return the enabled GoC plugin key (e.g. `game-of-cards@mkt`), or None.

    Matches by the plugin name before `@`, so any marketplace qualifier is
    accepted; truthiness follows the resolved cascade value.
    """
    for key, value in _resolve_enabled_plugins(repo_root, home).items():
        if value and isinstance(key, str) and key.split("@", 1)[0] == GOC_PLUGIN_NAME:
            return key
    return None


def _goc_hook_basenames() -> set[str]:
    """The GoC lifecycle-hook script basenames, derived from the registry.

    Read through `claude_hook_bindings`, the registry's one command-to-script
    walk, rather than a parse of its own. The split-on-"/" this replaced kept
    whatever followed the script name, so the shell-safe quoted command form
    (`python3 "${CLAUDE_PROJECT_DIR}/.claude/hooks/x.py"`) left a `"` on every
    name and the double-fire check matched nothing. A command with no
    recognizable script path is `validate_hook_registration`'s finding.
    """
    from goc.install import claude_hook_bindings

    bindings, _ = claude_hook_bindings()
    return set(bindings)


def _vendored_goc_hooks_registered(repo_root: Path) -> list[str]:
    """GoC hook basenames registered as vendored in the repo's settings.

    Scans `<repo>/.claude/settings.json`'s `hooks` block for `command`
    strings invoking `${CLAUDE_PROJECT_DIR}/.claude/hooks/<basename>` — the
    vendored form, distinct from the plugin's `${CLAUDE_PLUGIN_ROOT}`
    registration. Returns the sorted GoC hook basenames found.
    """
    try:
        data = json.loads((repo_root / ".claude" / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict):
        return []
    blob = json.dumps(data.get("hooks", {}))
    return sorted(n for n in _goc_hook_basenames() if f".claude/hooks/{n}" in blob)


def validate_plugin_hook_double_fire(
    repo_root: Path | None = None, home: Path | None = None
) -> list[BlockerWarning]:
    """Warn when GoC hooks will fire twice: enabled plugin AND vendored copy.

    Advisory only — the double-registration wastes tokens and doubles the
    interruption rate but does not break the deck. Gated on plugin
    *enablement* (resolved from the settings cascade), not mere payload
    presence, so disabling the plugin for the repo clears the warning even
    while the payload stays cached. Reads host config that is absent in CI,
    so the caller must not let it gate exit.
    """
    repo_root = REPO_ROOT if repo_root is None else repo_root
    home = Path.home() if home is None else home
    key = _enabled_goc_plugin_key(repo_root, home)
    if not key:
        return []
    vendored = _vendored_goc_hooks_registered(repo_root)
    if not vendored:
        return []
    return [BlockerWarning(
        "PLUGIN_AND_VENDORED_HOOKS_DOUBLE_FIRE",
        key,
        f"the Claude Code GoC plugin is enabled for this repo AND these hooks "
        f"are also vendored in .claude/ ({', '.join(vendored)}); each fires "
        f"twice per turn. Resolve by disabling the plugin for this repo "
        f"(set \"{key}\": false under enabledPlugins, or run /plugin) OR switch "
        f"the repo to the plugin: set skills_source: plugin in "
        f".game-of-cards/config.yaml, then run `goc upgrade` and accept its "
        f"cleanup, which removes only GoC's skills, hook scripts and settings "
        f"entries.",
    )]


DEFAULT_AUTOMATED_CHECK_TIMEOUT_SECONDS = 300
# The longest timeout `subprocess.run(..., capture_output=True)` takes on every
# host. POSIX waits for the check's output in `poll()`, which takes the timeout
# as milliseconds in a C int: 2147483 s, about 24.8 days; one second more
# raises `OverflowError` after the command has already been spawned. Windows
# joins reader threads instead, bounded by `threading.TIMEOUT_MAX` (about 49.7
# days there, 9.2e9 s on POSIX). The smaller limit applies everywhere, so a
# shared config.yaml attests the same on every host.
MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS = min(int(threading.TIMEOUT_MAX), (2**31 - 1) // 1000)


def _automated_check_timeout_seconds(check: dict) -> int | None:
    """Return a valid per-check timeout, or None for invalid config."""
    value = check.get("timeout_seconds", DEFAULT_AUTOMATED_CHECK_TIMEOUT_SECONDS)
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value <= 0
        or value > MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS
    ):
        return None
    return value


def _run_automated_check(check: dict) -> tuple[bool, str]:
    cmd = check["cmd"]
    timeout_seconds = _automated_check_timeout_seconds(check)
    if timeout_seconds is None:
        return False, (
            "invalid timeout_seconds: expected a positive integer no larger than "
            f"{MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS} (about "
            f"{MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS // 86400} days)"
        )
    try:
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            # A check prints arbitrary tool output; a strict decode raised
            # UnicodeDecodeError after the check had already finished, so the
            # exit code never got to decide the verdict. The escapes are ASCII:
            # the summary stays printable and writable to log.md under any host
            # codec, which "replace" (U+FFFD) would not guarantee.
            errors="backslashreplace",
            timeout=timeout_seconds,
            cwd=str(REPO_ROOT),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT (>{timeout_seconds}s)"
    except OverflowError as exc:
        # Backstop for a host whose subprocess wait takes less than the bound
        # above: `run` has already killed the command it spawned, and the
        # oversized timeout is a failed check, not a crash.
        return False, f"timeout_seconds {timeout_seconds} is too large for this host's subprocess wait ({exc})"
    except FileNotFoundError:
        return False, f"command not found: {cmd[0]}"
    except OSError as exc:
        # The command exists but could not be started: EACCES for a script
        # without the executable bit, ENOEXEC for one without a shebang line
        # (subprocess calls execve directly, with no /bin/sh fallback). Like a
        # missing command, that is a failed check, not a crash. `Popen` sets
        # `filename` to the executable it tried, so `cmd` is never indexed.
        program = exc.filename if exc.filename is not None else cmd
        return False, f"cannot run {program}: {exc.strerror or exc}"
    if result.returncode == 0:
        stdout_tail = (result.stdout or "").strip().split("\n")[-1]
        return True, (stdout_tail[:120] if stdout_tail else "OK")
    err_tail = ((result.stderr or result.stdout or "").strip().split("\n") or [""])[-1]
    return False, f"exit {result.returncode}: {err_tail[:120]}"


# A closure entry's heading in log.md: the `## YYYY-MM-DDTHH:MM:SSZ — Closure`
# form `Skill(finish-card)` Step 4 prescribes, or the legacy date-only
# `## YYYY-MM-DD — Closure`. Group 1 is the stamp. Anchored at a line start, so
# attest's own `## Closure verification (...)` block, and the summary lines it
# writes under it, can never satisfy the check that attest runs.
_CLOSURE_HEADING_RE = re.compile(
    r"^## (\d{4}-\d{2}-\d{2}(?:T\d{2}:\d{2}:\d{2}Z)?) — Closure",
    re.MULTILINE,
)


def _check_schema_validates(card: Card, all_cards: list) -> tuple[bool, str]:
    """The closing card passes `validate_card`, the per-card rules `goc validate` runs.

    Without this check a card `goc validate` rejects (an unknown tag, a
    malformed `worker`, an `advanced_by` title no card has) attested clean and
    closed, while the skills listed schema validity among the GoC-wide checks
    attest records (`attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check`).

    Per-card only. The deck-wide passes `goc validate` adds — half-edges,
    cycles, `supersedes` targets — judge pairs of cards, and a pair can be
    broken from either end, so they stay with `goc validate` rather than block
    one card's closure on another card's frontmatter. The card is judged as it
    stands before `goc done`, whose own refusals and writes cover the rules
    that apply only once it is terminal (`closed_at` set, gate `none`).

    A crash inside `validate_card` is a failed check, not a traceback. Some
    malformed shapes still crash it — a nested list inside `tags` or a
    relationship list raises `TypeError`, tracked on the decision-gated
    `goc-validate-crashes-with-typeerror-on-non-string-element-in-*` cards —
    and `goc validate` dies on such a card too, so it does not pass. Letting
    the exception escape would end attest before it writes any block.
    """
    try:
        errors = validate_card(card, load_schema(), {c.title for c in all_cards})
    except Exception as exc:  # noqa: BLE001 — any crash is a verdict: the card does not pass
        return False, f"goc validate's per-card rules crash on this card ({type(exc).__name__}: {exc})"
    if not errors:
        return True, "passes goc validate's per-card rules"
    prefix = f"{card.title}: "
    shown = "; ".join(e.removeprefix(prefix) for e in errors[:3])
    more = f" (+{len(errors) - 3} more)" if len(errors) > 3 else ""
    return False, f"{len(errors)} schema {_plural(len(errors), 'error')}: {shown}{more}"


def _check_advanced_by_closed(card: Card, all_cards: list) -> tuple[bool, str]:
    advanced_by = card.frontmatter.get("advanced_by") or []
    if not isinstance(advanced_by, list):
        advanced_by = []
    if not advanced_by:
        return True, "no advanced_by edges"
    by_title = {c.title: c for c in all_cards}
    unclosed = [t for t in advanced_by if t in by_title and by_title[t].status not in TERMINAL_STATUSES]
    if unclosed:
        sample = ", ".join(unclosed[:3])
        hint = (
            f"wait for them to close, or if an edge is false, "
            f"retract it: `goc unadvance {card.title} --by <upstream>` "
            f"(prefer over `--skip`)"
        )
        return False, f"{len(unclosed)} not done: {sample} — {hint}"
    return True, f"all {len(advanced_by)} closed"


def _check_dod_100_percent(card: Card, all_cards: list) -> tuple[bool, str]:
    if card.dod_freeform:
        return True, "freeform DoD"
    if card.dod_open > 0:
        return False, f"{card.dod_open} unchecked {_plural(card.dod_open, 'box', 'boxes')}"
    return True, f"{card.dod_done}/{card.dod_done} ticked"


def _check_log_md_closure_entry(card: Card, all_cards: list) -> tuple[bool, str]:
    log_path = DECK_DIR / card.title / "log.md"
    if not log_path.exists():
        return False, "log.md missing"
    # Any well-formed closure heading counts, whatever day it names. The
    # closer types the stamp by hand, so a date match would test the
    # closer's clock rather than the entry: one written before UTC midnight
    # would fail an attest run after it, as would any re-run on a later day
    # (an `advanced_by` prerequisite closing, say) — and log.md is
    # append-only, so the only way back to a pass would be a duplicate
    # entry. The summary names the latest heading.
    stamps = _CLOSURE_HEADING_RE.findall(log_path.read_text())
    if stamps:
        return True, f"'## {stamps[-1]} — Closure' present"
    return False, "no '## YYYY-MM-DDTHH:MM:SSZ — Closure' section"


# Every derived (card-state) closure check `goc attest` implements, keyed by the
# name a config's `layer_*` list gives it, in the order the shipped
# `templates/game_of_cards/config.yaml` lists them. This mapping is the single
# source of truth for that set: `tests/test_layer_3_closure_check_names.py`
# holds the shipped config and the skills' enumerations of the GoC-wide
# (layer-3) checks to it, so adding a check here turns that test red until the
# docs and the config name it too.
DERIVED_CHECKS = {
    "schema-validates": _check_schema_validates,
    "advanced-by-closed": _check_advanced_by_closed,
    "dod-100-percent": _check_dod_100_percent,
    "log-md-closure-entry": _check_log_md_closure_entry,
}


def _run_derived_check(check: dict, card: Card, all_cards: list, today: str) -> tuple[bool, str]:
    # No check reads `today` since `log-md-closure-entry` stopped matching the
    # heading's date. It stays in the signature because deck reproducers pass
    # it, two of them on open gated cards.
    name = check["name"]
    # A non-string name (a list typed into the config) is unknown, as it was
    # when this dispatch compared strings, rather than unhashable in `.get`.
    run = DERIVED_CHECKS.get(name) if isinstance(name, str) else None
    if run is None:
        return False, f"unknown derived check '{name}'"
    return run(card, all_cards)


def _prompt_line(prompt: str) -> str:
    """Read one interactive answer line, EOF-safe. The module's only `input()`.

    A piped answer is honoured, and EOF yields "" instead of raising
    `EOFError` out of the caller. Both ways of reaching EOF matter and neither
    is exotic: an agent harness runs `goc attest` with nothing on stdin (the
    check loop catches only `KeyboardInterrupt`), and a human presses Ctrl-D at
    a `confirm` prompt. "" then falls through to each caller's existing
    empty-answer path — the declined outcome `--non-interactive` already names
    for the attest checks, the `default` for `confirm` — so a refusal degrades
    to the documented result rather than a traceback.

    Deliberately has no `sys.stdin.isatty()` branch. `confirm` needs one to
    decide whether to *echo* the prompt, but EOF safety is not what that branch
    was ever about: `readline()` returns "" at end of input and cannot raise,
    so a guard placed there guards nothing while the terminal `input()` stays
    bare. `tests/test_confirm_prompt_eof.py` asserts by AST that this is the
    only `input()` call site in `goc/engine.py`, so a new prompt cannot
    reintroduce that split.
    """
    try:
        return input(prompt).strip()
    except EOFError:
        # input() echoed the prompt but consumed no newline; close the line so
        # the following result row starts at column 0.
        print()
        return ""


def _prompt_yes_no(prompt: str) -> str:
    return _prompt_line(f"  {prompt} ").lower()


def _prompt_manual(check: dict) -> tuple[bool, str]:
    answer = _prompt_yes_no(check.get("prompt", f"Did {check['name']} pass? (y/n)"))
    passed = answer in ("y", "yes")
    rationale_prompt = check.get("rationale_prompt", "")
    rationale = _prompt_line(f"    {rationale_prompt} ") if rationale_prompt else ""
    return passed, rationale or ("OK" if passed else "(declined)")


def _prompt_agent(check: dict) -> tuple[bool, str]:
    answer = _prompt_yes_no(check.get("prompt", f"Did {check['name']} report PASS? (y/n/n-a)"))
    if answer in ("n-a", "n/a", "na", "skip"):
        rationale = _prompt_line(f"    {check.get('rationale_prompt', 'Reason:')} ")
        return True, f"N/A — {rationale or 'no doc changes'}"
    passed = answer in ("y", "yes")
    rationale = _prompt_line(f"    {check.get('rationale_prompt', '')} ") if check.get("rationale_prompt") else ""
    return passed, rationale or ("OK" if passed else "(declined)")


def _format_attestation_block(today: str, results: list[dict]) -> str:
    lines = [f"## Closure verification ({today})", ""]
    for layer_num, label in [(2, "Layer-2 (project DoD)"), (3, "Layer-3 (GoC DoD)")]:
        layer_results = [r for r in results if r["layer"] == layer_num]
        if not layer_results:
            continue
        lines.append(f"### {label}")
        lines.append("")
        for r in layer_results:
            mark = "[~]" if r.get("skipped") else ("[x]" if r["passed"] else "[ ]")
            status = " SKIPPED —" if r.get("skipped") else (" FAIL —" if not r["passed"] else " —")
            lines.append(f"- {mark} {r['name']}{status} {r['summary']}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _cmd_attest(args):
    """Run layer-2 + layer-3 closure checks; append "Closure verification" block to log.md.

    Empty-config contract: when both ``layer_2_project_dod`` and ``layer_3_goc_dod``
    are empty/unset, refuse the call (non-zero exit, no log.md mutation). A bare
    ``## Closure verification`` header reads as an attestation while proving
    nothing — though not to the ``log-md-closure-entry`` check, which looks for
    the closer's ``## <stamp> — Closure`` entry and never matches attest's own
    block.

    All-skipped contract: the same refusal applies when checks ARE configured
    but every one of them is covered by ``--skip`` — no check actually runs, so
    the all-``[~] SKIPPED`` block proves exactly as little as the bare header.
    "No check ran" is refused regardless of why none ran.

    Unknown-skip contract: a ``--skip`` name that matches no configured check
    is refused before the all-skipped check and before any check runs, naming
    the configured checks — a typo must not pass for a skip.

    A closed card is refused before all three: its log.md is the record of how
    it closed, and a late block would re-litigate that closure — a check that
    fails on a later day (a project test suite that has since moved on, say)
    records a FAIL the card's real closure never had, and a clean run tells the
    caller to ``goc done`` a card that is already done.
    """
    title = args.title
    skips = args.skips
    non_interactive = args.non_interactive
    card_dir = resolve_card_dir(title)
    card = load_card_or_exit(card_dir, title)
    _refuse_terminal_mutation(card, "attest")
    config = load_deck_config()
    all_cards = load_all_cards()
    today = _utc_now_iso()
    skips_set = set(skips)
    results: list[dict] = []
    any_failed = False

    layer_2_checks = config.get("layer_2_project_dod") or []
    layer_3_checks = config.get("layer_3_goc_dod") or []
    if not layer_2_checks and not layer_3_checks:
        print(
            "ERROR: no closure checks configured (both layer_2_project_dod and "
            "layer_3_goc_dod are empty in .game-of-cards/config.yaml). "
            "goc attest refuses to run; configure at least one check or skip attestation.",
            file=sys.stderr,
        )
        sys.exit(2)

    all_check_names = {c["name"] for c in layer_2_checks} | {c["name"] for c in layer_3_checks}
    # argparse takes any string for --skip, and the run loop below only asks
    # whether each configured check was named — never whether each name is a
    # configured check. A typo was dropped without a word: the check it meant
    # to skip ran anyway while the caller believed it skipped.
    unknown = [name for name in dict.fromkeys(skips) if name not in all_check_names]
    if unknown:
        _refuse_invalid_input(
            f"{title}: unknown --skip {_plural(len(unknown), 'name')} "
            f"{', '.join(repr(name) for name in unknown)} — the configured closure "
            f"checks are: {', '.join(sorted(all_check_names))}"
        )
    if all_check_names and all_check_names <= skips_set:
        print(
            "ERROR: every configured closure check was skipped via --skip "
            f"({', '.join(sorted(all_check_names))}). goc attest refuses to write a "
            "Closure verification block when no check actually runs; un-skip at "
            "least one check.",
            file=sys.stderr,
        )
        sys.exit(2)

    for layer_key, layer_num in [("layer_2_project_dod", 2), ("layer_3_goc_dod", 3)]:
        layer_checks = config.get(layer_key) or []
        if not layer_checks:
            continue
        print(f"\nLayer-{layer_num} ({'project' if layer_num == 2 else 'GoC'}) checks:")
        for check in layer_checks:
            name = check["name"]
            if name in skips_set:
                results.append(
                    {
                        "layer": layer_num,
                        "name": name,
                        "passed": True,
                        "skipped": True,
                        "summary": f"SKIPPED ({(check.get('description') or '')[:60]})",
                    }
                )
                print(f"  [~] {name} — SKIPPED")
                continue
            kind = check["kind"]
            try:
                if kind == "automated":
                    print(f"  ... running {name}")
                    passed, summary = _run_automated_check(check)
                elif kind == "derived":
                    passed, summary = _run_derived_check(check, card, all_cards, today)
                elif kind == "manual":
                    if non_interactive:
                        passed, summary = False, "non-interactive: manual check declined"
                    else:
                        passed, summary = _prompt_manual(check)
                elif kind == "agent":
                    if non_interactive:
                        passed, summary = False, "non-interactive: agent check declined"
                    else:
                        passed, summary = _prompt_agent(check)
                else:
                    passed, summary = False, f"unknown check kind '{kind}'"
            except KeyboardInterrupt:
                print(f"\nABORTED on {name}", file=sys.stderr)
                sys.exit(130)
            results.append({"layer": layer_num, "name": name, "passed": passed, "summary": summary})
            mark = "[x]" if passed else "[ ]"
            print(f"  {mark} {name} — {summary}")
            if not passed:
                any_failed = True

    log_path = card_dir / "log.md"
    block = _format_attestation_block(today, results)
    existing = log_path.read_text() if log_path.exists() else ""
    log_path.write_text((existing.rstrip() + "\n\n" + block) if existing.strip() else block)
    print(f"\nWrote attestation to {log_path}")

    if any_failed:
        print("\nERROR: attestation has failures; finish-card will block closure.", file=sys.stderr)
        sys.exit(2)
    print("\nAttestation OK.")
    print(f"Next: goc done {title} to close once all DoD items are ticked.")


def _auto_populate_worker(text: str, card: "Card", worker_who: str | None, worker_where: str | None) -> str:
    """Populate the `worker` field on a card being claimed as active.

    If the card already has a worker.who (designation), preserve it and only
    add/update `where`. If no prior worker, resolve `who` from the
    `GOC_WORKER_WHO` environment variable and fall back to git config; `where`
    resolves from `GOC_WORKER_WHERE` and falls back to the current branch.
    Explicit --worker-who / --worker-where flags override both for either
    sub-field.
    """
    existing = card.frontmatter.get("worker")
    if isinstance(existing, str):
        existing_dict: dict = {"who": existing}
    elif isinstance(existing, dict):
        existing_dict = dict(existing)
    else:
        existing_dict = {}

    if worker_who is not None:
        who = worker_who
    elif "who" in existing_dict:
        who = existing_dict["who"]
    else:
        # `GOC_WORKER_WHO` makes the claim identity a property of the execution
        # environment instead of a flag the caller has to remember. Containerised
        # workers (CI images, agent sandboxes) routinely have no git identity at
        # all — no repo-local config, no ~/.gitconfig, no /etc/gitconfig — so
        # `git config user.name` is the last resort here, not the first. Without
        # either, `_cmd_status` refuses the claim.
        who = os.environ.get("GOC_WORKER_WHO", "").strip()
        if not who:
            try:
                r = subprocess.run(["git", "config", "user.name"], capture_output=True, text=True, timeout=5)
                who = r.stdout.strip() if r.returncode == 0 else ""
            except (FileNotFoundError, subprocess.TimeoutExpired):
                who = ""

    if worker_where is not None:
        where: str | None = worker_where
    else:
        # Same reasoning as GOC_WORKER_WHO: an execution context without a git
        # checkout can still name where the work runs (a sandbox or job id).
        where = os.environ.get("GOC_WORKER_WHERE", "").strip() or None
        if where is None:
            try:
                r = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True, timeout=5)
                where = r.stdout.strip() if r.returncode == 0 else None
            except (FileNotFoundError, subprocess.TimeoutExpired):
                where = None
            if where in ("", "HEAD"):
                where = None
        if where is None:
            # No detectable branch (detached HEAD / fresh checkout): preserve any
            # stored branch context rather than dropping it. A detectable branch
            # still updates `where` (the documented "add/update where" intent).
            where = existing_dict.get("where")

    # A worker mapping requires a non-empty `who`; a `where`-only worker is
    # rejected by validate_card. So if `who` is unknown (e.g. git user.name is
    # unset on a CI/container checkout) there is no valid worker to stamp — even
    # when a branch is known — and we leave the card untouched rather than write
    # an invalid `{who: "", where: <branch>}` that self-corrupts the card.
    if not who:
        return text

    # Render through `_emit_worker` — the same helper `emit_frontmatter` uses —
    # rather than restating its flat-vs-mapping branch here. This path used to
    # carry its own copy, which is how it kept emitting an unquoted flow mapping
    # after `_emit_worker` learned that flow context needs `_YAML_FLOW_HAZARDS`:
    # a claim by a git identity holding a `?` wrote frontmatter no strict YAML
    # reader accepts. One renderer means the next quoting rule lands on every
    # writer at once.
    worker: dict = {"who": who}
    if where:
        worker["where"] = where
    return mutate_frontmatter_field(text, "worker", _emit_worker(worker))


def _cmd_status(args):
    """Mutate any status except `done` (which has its own enforcement gate)."""
    title = args.title
    new_status = args.new_status
    commit = args.commit
    no_commit = args.no_commit
    _validate_commit_flags(commit, no_commit)
    worker_who = args.worker_who
    worker_where = args.worker_where
    # Both flags default to None when omitted, so any string here — "" included
    # — is explicit user input destined for the card's frontmatter. Validate at
    # entry, beside _validate_commit_flags and above every disk read, so a
    # refusal cannot leave a claimed-but-invalid card behind.
    _reject_invalid_worker_flag("--worker-who", worker_who)
    _reject_invalid_worker_flag("--worker-where", worker_where)
    if new_status == "active":
        # The environment is a second source of the same two values, so it gets
        # the same boundary check: a line break inside GOC_WORKER_WHO would
        # otherwise reach the emitter as a FrontmatterError traceback. An empty
        # or blank variable counts as unset (the claim falls back to git).
        for env_name in ("GOC_WORKER_WHO", "GOC_WORKER_WHERE"):
            env_value = os.environ.get(env_name, "").strip()
            if env_value:
                _reject_invalid_worker_flag(env_name, env_value)
    successor = args.superseded_by
    if successor is not None and new_status != "superseded":
        print(
            f"ERROR: --by is only valid with new_status=superseded "
            f"(got new_status={new_status!r})",
            file=sys.stderr,
        )
        sys.exit(2)
    if new_status == "superseded" and successor is None:
        print(
            f"ERROR: status superseded requires --by <successor> "
            f"(the typed forward routing pointer; without it a cold reader "
            f"landing on {title!r} has nowhere to go)",
            file=sys.stderr,
        )
        sys.exit(2)
    if successor is not None and successor == title:
        print(f"ERROR: --by {successor!r} cannot equal the card being superseded", file=sys.stderr)
        sys.exit(2)
    if successor is not None:
        successor_dir = resolve_card_dir(successor)
        # Existence/loadability check only — the successor may carry any
        # status. A supersession's successor is the work that replaces the
        # old card and is meant to be completed, so the typed forward
        # pointer may legitimately land on a terminal card (a `done`
        # resolution, or a `superseded` card that routes onward). See
        # `validate_superseded_by_targets` for the full rationale.
        load_card_or_exit(successor_dir, successor)
    card_dir = resolve_card_dir(title)
    t = load_card_or_exit(card_dir, title)
    prior = t.status
    if prior == new_status:
        if new_status == "active":
            print(
                f"WARNING: {title}: already active — possible racing claim;"
                f" check `goc --status active` before proceeding",
                file=sys.stderr,
            )
        else:
            print(f"{title}: already {new_status}; nothing to do")
        return
    if prior in TERMINAL_STATUSES:
        print(
            f"ERROR: {title}: status is {prior!r} (terminal);"
            f" terminal cards cannot be moved backward through `goc status`",
            file=sys.stderr,
        )
        sys.exit(2)
    if new_status in TERMINAL_STATUSES and t.human_gate != "none":
        print(
            f"ERROR: {title}: human_gate is {t.human_gate!r}; "
            f"run `goc decide {title} --decision <choice> --because <reason>` "
            f"to lower the gate before closing into {new_status!r}.",
            file=sys.stderr,
        )
        sys.exit(2)
    if new_status in {"superseded", "disproved"} and card_is_draft(t):
        print(
            f"ERROR: {title}: is an unauthored draft scaffold; refusing to mark it "
            f"{new_status!r}. A placeholder has no authored scope to judge as a duplicate "
            f"or to disprove — this is exactly the dedup/supersede automation race the "
            f"draft state guards against. Author it first (then `goc publish {title}` or "
            f"`goc status {title} active`), or delete it with `goc move`.",
            file=sys.stderr,
        )
        sys.exit(2)
    if successor is not None and _would_create_supersedes_cycle(load_all_cards(), title, successor):
        print(
            f"ERROR: superseding {title} by {successor} would create a cycle in "
            f"the supersession graph ({successor} already reaches {title} through "
            f"superseded_by); a forward walk would never terminate",
            file=sys.stderr,
        )
        sys.exit(2)
    if new_status == "active":
        release_error = summary_release_error(t)
        if release_error:
            print(release_error, file=sys.stderr)
            sys.exit(2)
    restore, created_error = created_restore(t, card_dir)
    if created_error:
        print(created_error, file=sys.stderr)
        sys.exit(2)
    text = (card_dir / "README.md").read_text()
    if restore:
        text = restore.apply(text)
    text = mutate_frontmatter_field(text, "status", new_status)
    if new_status in TERMINAL_STATUSES:
        text = mutate_frontmatter_field(text, "closed_at", _yaml_inline(_utc_now_iso()))
    if new_status == "active":
        text = _auto_populate_worker(text, t, worker_who, worker_where)
        # A claim nobody can be named for is refused before the write: an
        # active card without a worker is a claim no queue can attribute, and
        # `_auto_populate_worker` leaves the card untouched when no identity
        # resolves rather than stamping an invalid `{who: ""}`.
        if parse_frontmatter(text)[0].get("worker") is None:
            print(
                f"ERROR: {title}: cannot claim without a worker identity — the card has "
                f"no worker, GOC_WORKER_WHO is unset and git user.name is unavailable. "
                f"Pass --worker-who <identity> or set GOC_WORKER_WHO.",
                file=sys.stderr,
            )
            sys.exit(2)
        # Claiming a card proves it is authored: clear any draft flag so it
        # rejoins the queue and auto_commit will publish it (the guard above
        # already ensured we are not racing a terminal transition on a draft).
        text = remove_frontmatter_field(text, "draft")
    (card_dir / "README.md").write_text(text)
    if successor is not None:
        # Maintain typed bidirectional supersession link on both endpoints.
        _mutate_pair(title, successor, "superseded_by", "supersedes", add=True)
    print(f"{title}: {prior} → {new_status}")
    if restore:
        print(restore.note(title))
    if successor is not None:
        print(f"  superseded_by: {successor}; {successor}.supersedes += {title}")
    if new_status == "active":
        print(f"Next: implement the card; tick DoD items as you go; then goc done {title}.")
    commit_policy = _commit_override(commit, no_commit)
    if auto_commit_enabled(commit_policy):
        commit_targets = [card_dir]
        if successor is not None:
            commit_targets.append(resolve_card_dir(successor))
        if _git_auto_commit(commit_targets, f"deck: {title} {prior} → {new_status}"):
            print("  committed")
            if new_status == "active" and claim_push_enabled():
                if not _git_claim_push_with_retry(card_dir, title):
                    sys.exit(2)


def _cmd_publish(args):
    """Release a draft card to the deck by clearing its `draft` flag.

    The explicit counterpart to the implicit draft-clear that `goc status
    active` and `goc done` perform: it releases an *authored* card to the queue
    without claiming it for work. Refuses while the DoD or the body is still
    the generated placeholder (`scaffold_placeholders_left`) — there is nothing
    to publish until both are written. No-op (with a note) on a card that is
    already non-draft."""
    title = args.title
    commit = args.commit
    no_commit = args.no_commit
    _validate_commit_flags(commit, no_commit)
    card_dir = resolve_card_dir(title)
    t = load_card_or_exit(card_dir, title)
    if not card_is_draft(t):
        print(f"{title}: not a draft; nothing to publish")
        return
    left = scaffold_placeholders_left(t)
    if left:
        print(
            f"ERROR: {title}: is still an unauthored scaffold (placeholder {' and '.join(left)}). "
            f"Write the card's real DoD and body before publishing it — `goc publish` "
            f"releases authored work, it does not author it.",
            file=sys.stderr,
        )
        sys.exit(2)
    release_error = summary_release_error(t)
    if release_error:
        print(release_error, file=sys.stderr)
        sys.exit(2)
    restore, created_error = created_restore(t, card_dir)
    if created_error:
        print(created_error, file=sys.stderr)
        sys.exit(2)
    text = (card_dir / "README.md").read_text()
    if restore:
        text = restore.apply(text)
    text = remove_frontmatter_field(text, "draft")
    (card_dir / "README.md").write_text(text)
    print(f"{title}: published (draft flag cleared); now visible in the queue")
    if restore:
        print(restore.note(title))
    commit_policy = _commit_override(commit, no_commit)
    if auto_commit_enabled(commit_policy):
        if _git_auto_commit([card_dir], f"deck: publish {title}"):
            print("  committed")


TITLE_ANTIPATTERNS = [
    (re.compile(r"\br\d+\b"), "internal investigation-round reference (rN); describe the *observable problem* instead"),
    (re.compile(r"\bpath-\d+\b"), "sub-investigation step number; promote to a noun-phrase deliverable"),
    (re.compile(r"\bphase-\d+\b"), "internal sequence reference; name the deliverable instead"),
    (re.compile(r"\bbug-\d+\b"), "bug-tracker numbering; use the defect-shape clause"),
    (re.compile(r"_md_|_py_"), "source-file infix; describe the *concept*, not the file"),
    (re.compile(r"[a-z][A-Z]"), "camelCase token; lower-kebab the intent"),
    (re.compile(r"[^a-zA-Z0-9\s_-]"), "math/symbol or non-ASCII character; use words (gte, at-least) — the slug allows [a-z0-9-] only"),
    (re.compile(r"_"), "underscore in slug; lower-kebab the intent — underscores aren't allowed"),
]


def _check_title_antipatterns(title: str) -> list[str]:
    """Return the list of antipattern reason strings matched by `title`; empty if clean."""
    return [reason for pat, reason in TITLE_ANTIPATTERNS if pat.search(title)]


def _unique_preserving_order(values: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        out.append(value)
    return out


def _validate_new_edge_flags(
    title: str,
    card_dir: Path,
    advances: list[str],
    advanced_by: list[str],
) -> None:
    """Validate all requested `goc new` edge wiring before touching disk."""
    if not advances and not advanced_by:
        return

    cards = load_all_cards()
    by_title = {card.title: card for card in cards}
    missing = [ref for ref in [*advances, *advanced_by] if ref not in by_title]
    if missing:
        refs = ", ".join(_unique_preserving_order(missing))
        print(f"ERROR: cannot create {title}: referenced card(s) not found: {refs}", file=sys.stderr)
        sys.exit(2)

    # Outgoing edges from the new card are enough to check whether any
    # incoming edge would close an existing advances path back to its parent.
    simulated_new_card = Card(
        title=title,
        path=card_dir,
        frontmatter={"title": title, "advances": list(advances), "advanced_by": []},
        body="",
        dod_open=0,
        dod_done=0,
    )
    simulated_cards = [*cards, simulated_new_card]
    for advancer in advanced_by:
        if _would_create_advance_cycle(simulated_cards, title, advancer):
            print(
                f"ERROR: adding {advancer} → {title} would create a cycle in the advances graph",
                file=sys.stderr,
            )
            sys.exit(2)


def _cmd_new(args):
    """Scaffold a new card dir with valid frontmatter and empty log.md."""
    if not DECK_DIR.is_dir():
        print(f"ERROR: {_missing_deck_message()}", file=sys.stderr)
        sys.exit(2)
    title = args.title
    schema = load_schema()
    contribution = args.contribution or (
        "medium" if "medium" in schema.contribution_values else schema.contribution_values[0]
    )
    gate = args.gate
    summary = args.summary
    if summary is not None:
        if not summary.strip():
            print("ERROR: --summary must not be empty or whitespace-only", file=sys.stderr)
            sys.exit(2)
        # emit_frontmatter routes a pure-LF summary into a literal block scalar
        # that round-trips faithfully; any OTHER break character falls through
        # to _yaml_inline, which refuses it. That refusal is correct, but it
        # fires at the README write — 60 lines below card_dir.mkdir() — so it
        # would surface as a traceback and strand an empty card directory that
        # turns `goc validate` red. Reject here instead, beside the other
        # pre-mkdir guards, keeping the CLI's `ERROR:` + exit 2 contract. Same
        # expression emit_frontmatter uses for its block-routing decision, so
        # the two cannot disagree about which values are emittable.
        if _contains_line_break(summary.replace("\n", "")):
            print(
                "ERROR: --summary contains a line-break character the frontmatter "
                "parser splits on (CR/VT/FF/FS/GS/RS/NEL/U+2028/U+2029); only "
                "newline (LF) is supported",
                file=sys.stderr,
            )
            sys.exit(2)
    worker = args.worker
    # `new --worker` shares its argparse dest with the global `--worker` queue
    # filter, whose default is `$GOC_WORKER` — so an empty value here is the
    # "no worker supplied" sentinel that the `if worker:` write below already
    # treats as absent, not authored input, and stays a no-op. Anything
    # non-empty IS authored into the card and must satisfy the contract.
    if worker:
        _reject_invalid_worker_flag("--worker", worker)
    allow_jargon = args.allow_jargon
    commit = args.commit
    no_commit = args.no_commit
    _validate_commit_flags(commit, no_commit)
    # Every repeatable list flag is a set: a value passed twice lands once.
    tags = _unique_preserving_order(args.tags or [])
    advances = _unique_preserving_order(args.advances_wire or [])
    advanced_by = _unique_preserving_order(args.advanced_by_wire or [])
    if not allow_jargon:
        antipatterns_hit = _check_title_antipatterns(title)
        if antipatterns_hit:
            print(f"ERROR: title {title!r} contains engineer-jargon antipattern(s):", file=sys.stderr)
            for reason in antipatterns_hit:
                print(f"  - {reason}", file=sys.stderr)
            print(
                "\n  Titles are kanban labels; a non-engineer must understand the card from the title alone.", file=sys.stderr
            )
            print("  Rephrase to describe the *observable problem* (e.g.", file=sys.stderr)
            print("    `r88-csubstrate-replication` → `pong-cannot-recover-prior-task-performance`).", file=sys.stderr)
            print("  Pass --allow-jargon to bypass (rare; for migration tools).", file=sys.stderr)
            sys.exit(2)
    if not re.match(schema.title_pattern, title):
        print(f"ERROR: title {title!r} does not match {schema.title_pattern!r}", file=sys.stderr)
        sys.exit(2)
    card_dir = resolve_card_dir(title)
    if card_dir.exists():
        print(f"ERROR: {card_dir} already exists", file=sys.stderr)
        sys.exit(2)
    for tag in tags:
        if tag not in schema.canonical_tags:
            print(
                f"ERROR: unknown tag '{tag}' — {_UNKNOWN_TAG_REMEDY}",
                file=sys.stderr,
            )
            sys.exit(2)
    _validate_new_edge_flags(title, card_dir, advances, advanced_by)
    card_dir.mkdir(parents=True)
    now = _utc_now_iso()
    fm = {
        "title": title,
        # summary sits right after title, matching hand-authored cards; the
        # key is omitted (not null) when unset so the draft exemption in
        # validate's missing-summary rule keys on true absence.
        **({"summary": summary} if summary is not None else {}),
        "status": "open",
        "stage": None,
        "contribution": contribution,
        "created": now,
        "closed_at": None,
        "human_gate": gate,
        "advances": [],
        "advanced_by": [],
        "tags": list(tags),
        "draft": True,
        "definition_of_done": SCAFFOLD_DOD_PLACEHOLDER,
    }
    if worker:
        fm["worker"] = worker
    body = f"\n# {title}\n\n{SCAFFOLD_BODY_PLACEHOLDER}\n"
    (card_dir / "README.md").write_text(emit_frontmatter(fm, body=body))
    (card_dir / "log.md").write_text("")
    for target in advances:
        _mutate_pair(target, title, "advanced_by", "advances", add=True)
    for advancer in advanced_by:
        _mutate_pair(title, advancer, "advanced_by", "advances", add=True)
    # card_dir is always under DECK_DIR ⊆ DECK_ROOT, which is NOT REPO_ROOT in
    # shared-worktree-deck mode (DECK_ROOT is the primary tree, REPO_ROOT the
    # linked worktree). relative_to(DECK_ROOT) is crash-proof and matches the
    # deck-path display used elsewhere (e.g. the rebase-conflict path above).
    rel = card_dir.relative_to(DECK_ROOT)
    print(f"created {rel}/")
    # Without --summary the scaffold has no `summary:` key, and every verb that
    # releases the draft refuses it (summary_release_error). This hint is all a
    # reader gets between filing and claiming, so it must name the line —
    # "keep the generated frontmatter" alone reads as "the frontmatter is done".
    if summary is None:
        edit = (
            f"fill the body and DoD, and add a one-line `summary:` (what + why) to the "
            f"frontmatter — `goc status {title} active`, `goc publish` and `goc done` refuse "
            f"to release the draft without one;"
        )
    else:
        edit = "fill the body and DoD —"
    print(
        f"Next: edit {rel}/README.md in place to {edit} keep the generated frontmatter "
        f"(created, draft) rather than rewriting the file; then ask your agent to implement "
        f"the card."
    )
    # Default for `goc new` is NO commit so the scaffold-then-fill-in
    # workflow is unchanged; --commit is the opt-in for wired filings so
    # the new card's edge writes to existing endpoints don't linger as
    # ambient ` M` in the worktree (the half-edge defect).
    if _commit_override(commit, no_commit) is True:
        commit_targets = [card_dir, *(resolve_card_dir(t) for t in advances + advanced_by)]
        # exclude_draft=False: this is an explicit --commit on a just-created
        # (draft) card. Committing it together with its edge writes avoids a
        # half-edge (endpoint committed, new card left untracked). The default
        # draft filter applies to the *automatic* commit paths instead.
        if _git_auto_commit(commit_targets, f"deck: new {title}", exclude_draft=False):
            print("  committed")


def _add_to_list_field(text: str, field: str, title_to_add: str) -> str:
    """Add title_to_add to a frontmatter list field, idempotent."""
    fm, body = parse_frontmatter(text)
    cur = fm.get(field) or []
    if not isinstance(cur, list):
        raise ValueError(f"{field}: not a list")
    if title_to_add in cur:
        return text
    cur.append(title_to_add)
    fm[field] = cur
    return emit_frontmatter(fm, body=body)


def _remove_from_list_field(text: str, field: str, title_to_remove: str) -> str:
    fm, body = parse_frontmatter(text)
    cur = fm.get(field) or []
    if title_to_remove not in cur:
        return text
    fm[field] = [s for s in cur if s != title_to_remove]
    return emit_frontmatter(fm, body=body)


def _edge_field_lists(card: Card, field: str, ref: str) -> bool:
    """True iff `card`'s `field` edge list names `ref`.

    A non-list value names nothing, the way the graph walkers read it.
    """
    refs = card.frontmatter.get(field)
    return isinstance(refs, list) and ref in refs


def _mutate_pair(child_title: str, parent_title: str, field_on_child: str, field_on_parent: str, *, add: bool) -> None:
    """Add or remove a bidirectional edge between two cards."""
    child_dir = resolve_card_dir(child_title)
    parent_dir = resolve_card_dir(parent_title)
    # load_card_or_exit gates on parseable frontmatter so the subsequent
    # parse_frontmatter calls inside _add_to_list_field / _remove_from_list_field
    # never see malformed input.
    load_card_or_exit(child_dir, child_title)
    load_card_or_exit(parent_dir, parent_title)
    op = _add_to_list_field if add else _remove_from_list_field
    child_text = (child_dir / "README.md").read_text()
    parent_text = (parent_dir / "README.md").read_text()
    (child_dir / "README.md").write_text(op(child_text, field_on_child, parent_title))
    (parent_dir / "README.md").write_text(op(parent_text, field_on_parent, child_title))


def _display_path(path: Path) -> str:
    try:
        return str(path.relative_to(REPO_ROOT))
    except ValueError:
        return str(path)


def _repair_edge_diff(edge: HalfEdge) -> list[str]:
    readme = DECK_DIR / edge.repair_title / "README.md"
    original = readme.read_text()
    repaired = _add_to_list_field(original, edge.repair_field, edge.repair_value)
    if repaired == original:
        return []
    rel = _display_path(readme)
    return list(
        difflib.unified_diff(
            original.splitlines(),
            repaired.splitlines(),
            fromfile=f"a/{rel}",
            tofile=f"b/{rel}",
            lineterm="",
        )
    )


def _repair_edge_cycle_problem(edge: HalfEdge, cards: list[Card]) -> str | None:
    # Both edge sets can cycle: advances directly, and supersession because
    # `goc status … superseded` only makes the *holder* terminal, leaving the
    # successor free to be superseded back (see detect_supersedes_cycles).
    if edge.is_advance:
        if _would_create_advance_cycle(cards, edge.child_title, edge.parent_title):
            return (
                f"{edge.parent_title} → {edge.child_title} would create a cycle "
                "in the advances graph"
            )
        return None
    # Supersession half-edge: identify the `superseded_by` direction (holder→successor).
    if edge.field == "superseded_by":
        holder, successor = edge.src, edge.ref
    else:  # supersedes
        holder, successor = edge.ref, edge.src
    if _would_create_supersedes_cycle(cards, holder, successor):
        return (
            f"{holder} → {successor} would create a cycle in the supersession graph"
        )
    return None


def _print_structural_edge_problems(problems: list[tuple[HalfEdge, str]]) -> None:
    if not problems:
        return
    print("Structural problems requiring human review:", file=sys.stderr)
    for edge, problem in problems:
        print(f"  {edge.message}: {problem}", file=sys.stderr)


def _simulate_repair(by_title: dict[str, "Card"], edge: HalfEdge) -> None:
    """Mirror `_mutate_pair`'s on-disk effect in memory.

    A repair adds the missing reverse half (`edge.src` → `edge.ref.inverse`);
    the forward half already exists by construction, so it is a no-op. Applying
    just the reverse half to the shared in-memory `Card` objects lets later
    cycle checks in the same classification pass observe this repair — exactly
    as `--apply` would by re-loading from disk before each edge.
    """
    target = by_title.get(edge.ref)
    if target is None:
        return
    cur = target.frontmatter.get(edge.inverse) or []
    if not isinstance(cur, list):
        cur = []
    if edge.src not in cur:
        target.frontmatter[edge.inverse] = [*cur, edge.src]


def _classify_half_edges(
    half_edges: list[HalfEdge], cards: list["Card"]
) -> tuple[list[HalfEdge], list[tuple[HalfEdge, str]]]:
    """Split half-edges into (fixable, structural) against an evolving graph.

    Single source of truth for both the dry-run preview and `--apply`: each
    edge is classified, then — if fixable — its repair is simulated in memory
    so subsequent cycle checks see the forward edges earlier repairs add. This
    is what keeps the preview honest: when repairing one half-edge closes a
    cycle for a later one, both passes classify the later edge as structural.
    """
    by_title = {c.title: c for c in cards}
    fixable: list[HalfEdge] = []
    structural: list[tuple[HalfEdge, str]] = []
    for edge in half_edges:
        problem = _repair_edge_cycle_problem(edge, cards)
        if problem:
            structural.append((edge, problem))
            continue
        fixable.append(edge)
        _simulate_repair(by_title, edge)
    return fixable, structural


def _cmd_repair_edges(args):
    """Preview or repair asymmetric bidirectional half-edges (advances/advanced_by, supersedes/superseded_by)."""
    cards = load_all_cards()
    half_edges = find_half_edges(cards)
    if not half_edges:
        print("No half-edges found.")
        return

    fixable, structural = _classify_half_edges(half_edges, cards)

    if not args.apply:
        if fixable:
            print(f"Half-edges that would be repaired ({len(fixable)}):")
            for edge in fixable:
                print(f"\n# {edge.message}")
                diff = _repair_edge_diff(edge)
                if diff:
                    print("\n".join(diff))
                else:
                    print("(already repaired on disk)")
        _print_structural_edge_problems(structural)
        print("\nDry run — no changes made. Run 'goc repair-edges --apply' to write fixes.")
        if structural:
            sys.exit(1)
        return

    repaired = 0
    # `fixable` was classified against the same evolving graph `--apply` would
    # observe by reloading before each edge (see `_classify_half_edges`), so it
    # already excludes edges made structural by an earlier same-run repair.
    # Applying the missing reverse half is idempotent for any LIST_REL_FIELDS
    # pair, since the forward edge exists by construction.
    for edge in fixable:
        _mutate_pair(edge.ref, edge.src, edge.inverse, edge.field, add=True)
        print(f"repaired: {edge.message}")
        repaired += 1

    if repaired:
        print(f"Repaired {repaired} half-edge(s).")
    else:
        print("No half-edges repaired.")
    _print_structural_edge_problems(structural)
    if structural:
        sys.exit(1)


def _cmd_wait(args):
    """Set or clear the impediment overlay (`waiting_on` + `waiting_until`).

    The overlay is orthogonal to `status` — a card may be active AND
    impeded. `--clear` drops both fields; otherwise `--reason` and/or
    `--until` set the overlay.

    A closed card is refused, setters and `--clear` alike: the overlay is a
    live-card "cannot pull yet" signal, and one a card carried into its
    closure is part of the record, not a stale value to wipe.

    An `--until` that has already elapsed is refused too, before anything is
    written: `waiting_impedes` reads an elapsed date as no wait at all, so
    the card would stay in the queue under a success line. A bare date is
    midnight UTC, so `--until <today>` has elapsed all day.
    """
    _validate_commit_flags(args.commit, args.no_commit)
    title = args.title
    card_dir = resolve_card_dir(title)
    t = load_card_or_exit(card_dir, title)
    _refuse_terminal_mutation(t, "wait")
    schema = load_schema()
    text = (card_dir / "README.md").read_text()
    fm, body = parse_frontmatter(text)
    prior_reason = fm.get("waiting_on")
    prior_until = fm.get("waiting_until")
    if args.clear:
        if prior_reason is None and prior_until is None:
            print(f"{title}: no waiting overlay to clear; nothing to do")
            return
        fm.pop("waiting_on", None)
        fm.pop("waiting_until", None)
        new_reason: str | None = None
        new_until: str | None = None
    else:
        if not args.reason and not args.until:
            print(
                "ERROR: pass --reason and/or --until (or --clear to drop the overlay)",
                file=sys.stderr,
            )
            sys.exit(2)
        new_reason = args.reason
        new_until = args.until
        if new_reason is not None and new_reason not in schema.waiting_on_values:
            print(
                f"ERROR: --reason: {new_reason!r} not in {schema.waiting_on_values}",
                file=sys.stderr,
            )
            sys.exit(2)
        if new_until is not None and not _is_iso_date(new_until):
            print(
                f"ERROR: --until: {new_until!r} not a valid ISO YYYY-MM-DD or YYYY-MM-DDTHH:MM:SSZ date",
                file=sys.stderr,
            )
            sys.exit(2)
        if new_reason is not None:
            fm["waiting_on"] = new_reason
        if new_until is not None:
            fm["waiting_until"] = new_until
            # Asked of the read guard itself, on the card as it would be
            # written, not of a second copy of its comparison. Only this
            # call's --until is judged: whether a bare --reason should refresh
            # a stale date already on the card is a separate question.
            would_write = Card(
                title=title, path=card_dir, frontmatter=fm, body=body,
                dod_open=t.dod_open, dod_done=t.dod_done,
            )
            if not waiting_impedes(would_write):
                bare_date = (
                    " (a bare date is midnight UTC at the start of that day)"
                    if _is_date_only(new_until) else ""
                )
                _refuse_invalid_input(
                    f"{title}: --until {new_until!r} has already elapsed{bare_date}, so the wait "
                    f"would not hide {title} from the queue — pass a later --until, or --reason "
                    f"alone for an open-ended wait"
                )
    (card_dir / "README.md").write_text(emit_frontmatter(fm, body=body))
    effective_reason = fm.get("waiting_on") or ("deferred" if fm.get("waiting_until") else None)
    if args.clear:
        print(
            f"{title}: waiting overlay cleared "
            f"(was waiting_on={prior_reason!r}, waiting_until={prior_until!r})"
        )
    else:
        print(
            f"{title}: waiting_on={fm.get('waiting_on')!r} "
            f"waiting_until={fm.get('waiting_until')!r}"
            + (f" (no reason set; implied {effective_reason!r})"
               if fm.get("waiting_on") is None and effective_reason else "")
        )
    commit_policy = _commit_override(args.commit, args.no_commit)
    if auto_commit_enabled(commit_policy):
        msg = (
            f"deck: {title} clear waiting overlay"
            if args.clear
            else f"deck: {title} waiting_on {fm.get('waiting_on') or 'deferred'}"
        )
        if _git_auto_commit([card_dir], msg):
            print("  committed")


def _cmd_advance(args):
    """Add bidirectional value-flow edge: title.advanced_by += advancer, advancer.advances += title."""
    title = args.title
    advancer = args.advancer
    commit = args.commit
    no_commit = args.no_commit
    _validate_commit_flags(commit, no_commit)
    if title == advancer:
        _refuse_invalid_input("cannot advance a card with itself")
    child = load_card_or_exit(resolve_card_dir(title), title)
    parent = load_card_or_exit(resolve_card_dir(advancer), advancer)
    # Only both halves leave nothing to add: completing the half of an edge a
    # hand edit left dangling is a real addition. With both listed, reporting
    # an addition anyway is a misleading no-op success. Checked ahead of the
    # cycle guard, which would misname an edge already inside a cycle.
    if _edge_field_lists(child, "advanced_by", advancer) and _edge_field_lists(parent, "advances", title):
        _refuse_invalid_input(
            f"cannot add {advancer} → {title}: the edge already exists — {title}.advanced_by "
            f"lists {advancer} and {advancer}.advances lists {title}"
        )
    cards = load_all_cards()
    if _would_create_advance_cycle(cards, title, advancer):
        _refuse_invalid_input(f"adding {advancer} → {title} would create a cycle in the advances graph")
    _mutate_pair(title, advancer, "advanced_by", "advances", add=True)
    print(f"advance: {title}.advanced_by += {advancer}; {advancer}.advances += {title}")
    commit_policy = _commit_override(commit, no_commit)
    if auto_commit_enabled(commit_policy):
        if _git_auto_commit([resolve_card_dir(title), resolve_card_dir(advancer)], f"deck: {advancer} advances {title}"):
            print("  committed")


def _cmd_unadvance(args):
    """Remove bidirectional value-flow edge."""
    title = args.title
    advancer = args.advancer
    commit = args.commit
    no_commit = args.no_commit
    _validate_commit_flags(commit, no_commit)
    child = load_card_or_exit(resolve_card_dir(title), title)
    parent = load_card_or_exit(resolve_card_dir(advancer), advancer)
    # Either half is enough: removing the half of an edge a hand edit left
    # dangling is a real removal. With neither listed there is nothing to
    # remove, and reporting a removal anyway is a misleading no-op success.
    if not (
        _edge_field_lists(child, "advanced_by", advancer)
        or _edge_field_lists(parent, "advances", title)
    ):
        reason = (
            f"cannot remove {advancer} → {title}: no such edge — {title}.advanced_by "
            f"does not list {advancer} and {advancer}.advances does not list {title}"
        )
        if _edge_field_lists(child, "advances", advancer) or _edge_field_lists(parent, "advanced_by", title):
            reason += (
                f"; the edge runs the other way ({title} → {advancer}) — if that is "
                f"the one to remove, run `goc unadvance {advancer} --by {title}`"
            )
        _refuse_invalid_input(reason)
    _mutate_pair(title, advancer, "advanced_by", "advances", add=False)
    print(f"unadvance: {title}.advanced_by -= {advancer}; {advancer}.advances -= {title}")
    commit_policy = _commit_override(commit, no_commit)
    if auto_commit_enabled(commit_policy):
        if _git_auto_commit([resolve_card_dir(title), resolve_card_dir(advancer)], f"deck: {advancer} no longer advances {title}"):
            print("  committed")


def _move_text_rewrite(text: str, old: str, new: str) -> str:
    """Rewrite old slug to new in the four canonical text forms."""
    esc = re.escape(old)
    # H1 heading at line start
    text = re.sub(rf"^(# ){esc}$", rf"\g<1>{new}", text, flags=re.MULTILINE)
    # Markdown cross-link: [old](../old/)
    text = text.replace(f"[{old}](../{old}/)", f"[{new}](../{new}/)")
    # Path forms
    text = text.replace(f".game-of-cards/deck/{old}/", f".game-of-cards/deck/{new}/")
    text = text.replace(f"deck/{old}/", f"deck/{new}/")
    # Bare slug: not preceded/followed by [-\w] (slug-boundary anchoring)
    text = re.sub(rf"(?<![-\w]){esc}(?![-\w])", new, text)
    return text


def _move_iter_tracked_text_files():
    """Yield (Path, str) for in-repo text files; falls back to rglob outside git.

    Enumerates tracked AND untracked-but-not-ignored files (`--cached --others
    --exclude-standard`), not tracked files alone. A card filed with `goc new`
    is untracked until its first commit, so the routine file-then-rename flow
    (`goc new <slug>` → `goc move <slug> <better-slug>` before committing) would
    otherwise have the moved card's own README.md/log.md skipped by the rewrite
    — the directory gets renamed (via the `shutil.move` fallback, since `git mv`
    also refuses an untracked source) while the in-file `title:` field stays
    stale, leaving a card that fails `goc validate`. Ignored files (venv, build
    artifacts) stay excluded, matching the `.git`-pruning rglob fallback's intent.
    """
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=str(DECK_ROOT), capture_output=True, check=True, timeout=30,
        )
        seen: set[str] = set()
        paths = []
        for entry in result.stdout.split(b"\x00"):
            if not entry:
                continue
            rel = entry.decode("utf-8", errors="replace")
            # --cached and --others are disjoint, but dedupe defensively so a
            # path is never rewritten twice.
            if rel in seen:
                continue
            seen.add(rel)
            paths.append(DECK_ROOT / rel)
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        paths = [p for p in DECK_ROOT.rglob("*") if p.is_file() and ".git" not in p.parts]
    for path in paths:
        if not path.is_file():
            continue
        try:
            raw = path.read_bytes()
            if b"\x00" in raw:
                continue
            yield path, raw.decode("utf-8")
        except (OSError, UnicodeDecodeError):
            continue


def _move_rewrite_tracked_files(old: str, new: str) -> list[Path]:
    """Rewrite all tracked text files; return modified paths."""
    modified = []
    for path, original in _move_iter_tracked_text_files():
        rewritten = _move_text_rewrite(original, old, new)
        if rewritten != original:
            path.write_text(rewritten, encoding="utf-8")
            modified.append(path)
    return modified


def _move_preview_sites(old: str, new: str) -> list[str]:
    """Return 'file:line: ...' preview strings for --dry-run."""
    sites = []
    for path, original in _move_iter_tracked_text_files():
        rewritten = _move_text_rewrite(original, old, new)
        if rewritten == original:
            continue
        rel = str(path.relative_to(DECK_ROOT))
        orig_lines = original.splitlines()
        new_lines = rewritten.splitlines()
        for i, (ol, nl) in enumerate(zip(orig_lines, new_lines), 1):
            if ol != nl:
                sites.append(f"{rel}:{i}: {ol.strip()!r} → {nl.strip()!r}")
        if len(orig_lines) != len(new_lines):
            sites.append(f"{rel}: (line count changed {len(orig_lines)} → {len(new_lines)})")
    return sites


def _cmd_move(args):
    """Rename a title and rewrite known cross-references."""
    old_title = args.old_title
    new_title = args.new_title
    allow_jargon = args.allow_jargon
    dry_run = args.dry_run
    schema = load_schema()
    src = resolve_card_dir(old_title)
    if not src.exists():
        print(f"ERROR: {src} does not exist", file=sys.stderr)
        sys.exit(2)
    # A closed card's slug is part of the deck's record: every pointer to it
    # resolves through the directory name. It is refused ahead of the checks on
    # the new title, which no choice of title could get it past, and ahead of
    # --dry-run, so the preview never lists a rename the real run would refuse.
    if not args.force:
        _refuse_terminal_mutation(load_card_or_exit(src, old_title), "move", override="--force")
    if not allow_jargon:
        antipatterns_hit = _check_title_antipatterns(new_title)
        if antipatterns_hit:
            print(f"ERROR: title {new_title!r} contains engineer-jargon antipattern(s):", file=sys.stderr)
            for reason in antipatterns_hit:
                print(f"  - {reason}", file=sys.stderr)
            print(
                "\n  Titles are kanban labels; a non-engineer must understand the card from the title alone.", file=sys.stderr
            )
            print("  Rephrase to describe the *observable problem* (e.g.", file=sys.stderr)
            print("    `r88-csubstrate-replication` → `pong-cannot-recover-prior-task-performance`).", file=sys.stderr)
            print("  Pass --allow-jargon to bypass (rare; for migration tools).", file=sys.stderr)
            sys.exit(2)
    if not re.match(schema.title_pattern, new_title):
        print(f"ERROR: title {new_title!r} does not match {schema.title_pattern!r}", file=sys.stderr)
        sys.exit(2)
    if old_title == new_title:
        print(f"ERROR: cannot move a card to itself (old and new titles are both {new_title!r})", file=sys.stderr)
        sys.exit(2)
    dst = resolve_card_dir(new_title)
    if dst.exists():
        print(f"ERROR: {dst} already exists", file=sys.stderr)
        sys.exit(2)

    if dry_run:
        sites = _move_preview_sites(old_title, new_title)
        if sites:
            for site in sites:
                print(site)
        else:
            print("(no tracked text files would be modified)")
        print(f"(directory move: {src} → {dst})")
        return

    try:
        subprocess.run(["git", "mv", str(src), str(dst)], cwd=DECK_ROOT, check=True, capture_output=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        shutil.move(str(src), str(dst))

    # Repo-wide text rewrite: H1s, markdown links, path forms, bare slugs,
    # frontmatter title/advances/advanced_by fields.
    _move_rewrite_tracked_files(old_title, new_title)

    now = _utc_now_iso()
    log_path = dst / "log.md"
    existing = log_path.read_text() if log_path.exists() else ""
    sep = "\n\n" if existing.strip() else ""
    log_path.write_text(existing.rstrip("\n") + sep + f"## {now}: renamed from {old_title}\n")

    print(f"{old_title} → {new_title}")


def _rescope_reconciliation_notice(t: Card, persisted_body: str) -> str:
    """Build the post-`goc decide` reminder shown when a decision re-scopes or
    reverses a prior verdict.

    `goc decide` updates only the `## Decision` block and the gate. A re-scope
    leaves the card's *other* verdict-bearing surfaces — its `summary`, a body
    `> ⚠` banner, DoD wording — and any reference to the card in its
    `advances`/`advanced_by` neighbors asserting the *old* verdict. Those are
    not auto-updated; this notice names them so the operator reconciles by hand
    (or, for a true re-scope, supersedes + creates instead). See
    `Skill(decide-card)` "Reconcile a re-scope".
    """
    lines = [
        "⚠ This decision reads like a re-scope/reversal of a prior verdict.",
        "  goc decide updated only the ## Decision block and the gate. These "
        "verdict-bearing surfaces are NOT auto-updated — reconcile them so the "
        "card stops contradicting itself:",
    ]
    summary = (t.summary or "").strip()
    if summary:
        flag = " ← still asserts a negative verdict" if negative_verdict(summary) else ""
        snippet = summary if len(summary) <= 100 else summary[:99] + "…"
        lines.append(f"  • summary: {snippet!r}{flag}")
    else:
        lines.append("  • summary: (empty — add one stating the current verdict)")
    if _body_banner_lines(persisted_body):
        lines.append("  • a ⚠/verdict banner in the body still asserts the old verdict")
    lines.append("  • DoD wording that encodes the old verdict")
    neighbors: list[str] = []
    for field in ("advances", "advanced_by"):
        vals = t.frontmatter.get(field) or []
        if isinstance(vals, list):
            neighbors.extend(str(v) for v in vals)
    if neighbors:
        lines.append(
            "  • references to this card in its neighbors are NOT auto-updated: "
            + ", ".join(neighbors)
        )
    lines.append(
        f"  For a true re-scope, prefer: goc status {t.title} superseded --by <new-card> "
        "(records a typed forward link a reader can follow)."
    )
    return "\n".join(lines)


def _unclosed_prerequisite_notice(t: Card, by_title: dict[str, Card]) -> str | None:
    """Build the `goc decide` advisory naming each unclosed `advanced_by`
    prerequisite, or None when there is nothing to surface.

    Lowering a gate is the act that makes a card autonomously pullable — the
    success line says so outright ("any agent can now claim this card"). The
    queue and board carry a dependency advisory for the *work* moment
    (`awaiting: X`); this is the same advisory for the *decide* moment, which
    is the more consequential of the two because an unattended worker may act
    on the decision before any human sees the card again.

    Advisory, never blocking: an `advances` edge is ~80% loose value flow and
    ~20% strict prerequisite, and the field carries no strictness marker (see
    `advanced-by-treated-as-hard-prerequisite-but-documented-as-mostly-loose`),
    so the only way to know which kind a given edge is, is to open the
    prerequisite and read it. Refusing would break the loose majority; naming
    the prerequisite is what prompts the read.

    The liveness rule is *derived*, not reimplemented: it calls the same
    `dependency_advisory` helper the renderers consume, in the default
    terminal-gated form. Terminal-gated is the right slice here — on a
    terminal card `goc decide` is the record-axis gate repair, where
    prerequisites are moot — while the renderers' stricter `queue_only`
    slice would wrongly mute the advisory on an `active` card, which is
    exactly a card whose decision someone is about to act on.
    """
    blockers, _ = dependency_advisory(t, by_title)
    if not blockers:
        return None
    noun = _plural(len(blockers), "prerequisite")
    lines = [
        f"WARNING: {t.title}: {len(blockers)} unclosed {noun} — "
        f"read {'it' if len(blockers) == 1 else 'them'} before relying on this decision:"
    ]
    for prereq in blockers:
        upstream = by_title.get(prereq)
        state = upstream.status if upstream is not None else "card not found"
        lines.append(f"  - {prereq} ({state})")
    lines.append(
        "  An `advances` edge does not record whether it is strict, so whether "
        "a prerequisite reframes this card is knowable only by reading it. "
        "Advisory only: the gate lowers either way."
    )
    return "\n".join(lines)


def _cmd_decide(args):
    """Record a decision in the body + log; lower the human gate to `none`.

    On a non-terminal card this is the normal Andon-cord lowering — a
    parked card becomes pullable. A card parked while `active` is also
    returned to `open`. Pull-card claims before it can hit the judgement
    call that raises the gate, so lowering the gate alone would leave
    `active` + `none`, the shape of a live agent claim, and every queue
    view and pull-card's soft-lock rule would skip the decided card.

    On a *terminal* card with a still-raised gate it is the **repair** path
    for the `status: terminal` + `human_gate != none` contradiction the
    validator flags. A cleanly closed card always carries `gate: none` (the
    close-time verbs enforce it), so the only terminal cards that get past
    the "gate already none" guard below are the broken ones — older
    closures that predate the gate guard, hand-edits, or `goc migrate`
    imports — whose dangling gate must be cleared for `goc validate` to
    pass. The card stays closed; the decision block documents the
    resolution for the record axis.
    """
    title = args.title
    decision = args.decision
    reasoning = args.reasoning
    commit = args.commit
    no_commit = args.no_commit
    _validate_commit_flags(commit, no_commit)
    # argparse's `required=True` enforces presence only, so an empty string
    # passes. A blank value would still lower the gate while recording a
    # `## Decision` block and log entry with nothing in them — the record of
    # a decision nobody wrote down.
    blank = [
        flag
        for flag, value in (("--decision", decision), ("--because", reasoning))
        if not value.strip()
    ]
    if blank:
        _refuse_invalid_input(
            f"{title}: --decision and --because must be non-empty (blank: {', '.join(blank)})"
        )
    card_dir = resolve_card_dir(title)
    t = load_card_or_exit(card_dir, title)
    if t.human_gate == "none":
        print(
            f"ERROR: {title}: gate already 'none' (no decision pending)",
            file=sys.stderr,
        )
        sys.exit(2)
    is_terminal = t.status in TERMINAL_STATUSES
    releases_claim = t.status == "active"
    prior_gate = t.human_gate
    # Resolved from the pre-mutation card: the gate flip does not touch
    # `advanced_by`, but the notice belongs to the card as the deciding
    # human saw it.
    prereq_notice = _unclosed_prerequisite_notice(
        t, {c.title: c for c in load_all_cards()}
    )
    now = _utc_now_iso()
    text = (card_dir / "README.md").read_text()
    fm, body = parse_frontmatter(text)
    archived = extract_decision_required_section(body)
    body = replace_or_append_decision(body, decision, reasoning, now)
    text = emit_frontmatter(fm, body=body)
    text = mutate_frontmatter_field(text, "human_gate", "none")
    if releases_claim:
        # Same release as `goc status <title> open`: `worker` stays as the
        # designation, and the next claim re-stamps `where`.
        text = mutate_frontmatter_field(text, "status", "open")
    (card_dir / "README.md").write_text(text)
    log_path = card_dir / "log.md"
    existing = log_path.read_text() if log_path.exists() else ""
    entries = []
    if archived:
        filed = t.created or now
        entries.append(
            f"## {filed}: decision deliberation archived\n\n"
            "Archived from the README's `## Decision required` section by "
            "`goc decide` before it was replaced with the resolved `## Decision` "
            "block — README is the dashboard, log.md is the journal. This "
            "preserves the options and recommendation that produced the "
            "decision below.\n\n"
            f"{archived}\n"
        )
    recorded_note = f"{decision} — {reasoning}. Gate {prior_gate} → none."
    if releases_claim:
        recorded_note += (
            " Status active → open — the claim parked behind the gate is "
            "released, so the next pull-card claims the card per this decision."
        )
    if is_terminal:
        recorded_note += (
            f" (Post-closure gate repair on a {t.status} card — the card "
            f"stays closed; this clears the dangling gate so `goc validate` "
            f"passes.)"
        )
    entries.append(f"## {now}: decision recorded\n\n{recorded_note}\n")
    sep = "\n\n" if existing.strip() else ""
    log_path.write_text(existing.rstrip("\n") + sep + "\n\n".join(entries))
    if prereq_notice:
        print(prereq_notice, file=sys.stderr)
    print(f"{title}: decision recorded; gate {prior_gate} → none")
    if releases_claim:
        print(f"{title}: active → open (the claim parked behind the gate is released)")
    if is_terminal:
        print(
            f"Next: gate cleared on a {t.status} card — record-axis repair; "
            f"the card stays closed and `goc validate` now passes."
        )
    elif releases_claim:
        print(
            "Next: gate lowered to none — any agent can now claim this card. goc to see "
            f"the queue; to keep working it in this session, goc status {title} active."
        )
    else:
        print("Next: gate lowered to none — any agent can now claim this card. goc to see the queue.")
    if rescope_marker(decision):
        print(_rescope_reconciliation_notice(t, body), file=sys.stderr)
    commit_policy = _commit_override(commit, no_commit)
    if auto_commit_enabled(commit_policy):
        decision_short = decision[:60] + ("…" if len(decision) > 60 else "")
        if _git_auto_commit([card_dir], f"decide: {title} — {decision_short}"):
            print("  committed")


def _cmd_triage(args):
    """List parked cards (gate ≠ none), grouped by gate, oldest-first."""
    as_json = args.as_json
    worker = args.worker
    _note_missing_deck()
    parked = [
        t for t in load_all_cards() if t.status == "open" and t.human_gate != "none"
    ]
    if worker:
        needle = worker.lower()
        parked = [
            t for t in parked if needle in _worker_who(t.frontmatter.get("worker")).lower()
        ]
    cards = [t for t in parked if not card_is_draft(t)]
    # Counted AFTER every other conjunct, so the number is what `goc publish`
    # would actually surface here — a draft that the `--worker` filter also
    # excludes is not a card this view is hiding from this reader.
    hidden_drafts = len(parked) - len(cards)
    today = _utc_today()

    def aged_days(t: Card) -> int:
        try:
            return (today - date.fromisoformat(_date_part(t.created))).days
        except (TypeError, ValueError):
            return 0

    payload = []
    for t in sorted(cards, key=lambda c: c.created or ""):
        section = extract_decision_required_section(t.body)
        payload.append(
            {
                "title": t.title,
                "gate": t.human_gate,
                "contribution": t.contribution,
                "aged_days": aged_days(t),
                "decision_required": section,
                "summary": t.summary,
            }
        )

    if as_json:
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    if not payload:
        print(render_empty_triage_line(worker, hidden_drafts))
        return

    by_gate: dict[str, list[dict]] = {}
    for entry in payload:
        by_gate.setdefault(entry["gate"], []).append(entry)

    lines = [f"## Waiting on you (gate ≠ none) — {len(payload)} {_plural(len(payload), 'card')}", ""]
    for gate in sorted(by_gate.keys()):
        items = by_gate.get(gate, [])
        if not items:
            continue
        lines.append(f"### {gate} ({len(items)})")
        lines.append("")
        for entry in items:
            lines.append(f"- {entry['title']} · aged {entry['aged_days']}d · contribution:{entry['contribution']}")
            preview = entry["decision_required"]
            if preview:
                preview_lines = preview.splitlines()
                for ln in preview_lines[:6]:
                    lines.append(f"  > {ln}" if ln else "  >")
                if len(preview_lines) > 6:
                    hidden = len(preview_lines) - 6
                    lines.append(
                        f"  > … +{hidden} more {_plural(hidden, 'line')} "
                        f"(see `goc show {entry['title']}`)"
                    )
            elif entry["summary"]:
                summary_lines = entry["summary"].splitlines()
                first_line = summary_lines[0] if summary_lines else ""
                clipped = len(summary_lines) > 1 or len(first_line) > 140
                first = first_line[:140].rstrip()
                if clipped:
                    lines.append(f"  > {first} … (see `goc show {entry['title']}`)")
                else:
                    lines.append(f"  > {first}")
            lines.append("")
    lines.append("Next: ask your agent \"decisions to make\" (Skill(scan-deck)) to walk each card and record decisions via Skill(decide-card).")
    print("\n".join(lines))


def _cmd_show(args):
    """Print full README.md to stdout, followed by sibling artifact filenames."""
    title = args.title
    card_dir = resolve_card_dir(title)
    p = card_dir / "README.md"
    if not p.exists():
        print(f"ERROR: {p} not found", file=sys.stderr)
        sys.exit(2)
    problem: FrontmatterError | None = None
    try:
        text = read_card_text(p)
    except FrontmatterError as exc:
        # Print it anyway, U+FFFD marking each undecodable byte. `show` never
        # writes, so the replacement cannot destroy the card's bytes.
        text = p.read_text(errors="replace")
        problem = exc
    print(text)
    artifacts = sorted(
        f.name for f in card_dir.iterdir()
        if f.is_file() and f.name not in ("README.md", "log.md")
    )
    if artifacts:
        print("## Artifacts")
        print()
        for a in artifacts:
            print(f"- {a}")
    # `show` stays read-everything (the broken card is the one you most want
    # to inspect), but surface parse problems via stderr so the inconsistency
    # with `validate` / `done` becomes visible at the same call site.
    if problem is None:
        try:
            parse_frontmatter(text)
        except FrontmatterError as exc:
            problem = exc
    if problem is not None:
        print(f"WARNING: {title}: {problem}", file=sys.stderr)


def _cmd_migrate(args):
    """Merge legacy deck/ into .game-of-cards/deck/ and remove the stale tree."""
    dry_run = args.dry_run
    auto_yes = args.auto_yes
    # Resolve from DECK_ROOT, not REPO_ROOT: under shared-deck-worktree mode
    # the deck lives in the primary tree while cwd is a linked worktree, and
    # migrate must merge/remove the primary's trees (the ones _resolve_deck_dir
    # computed _DUAL_TREE_CONFLICT against), not the worktree's checkout copies.
    canonical = DECK_ROOT / ".game-of-cards" / "deck"
    legacy = DECK_ROOT / "deck"

    if not legacy.exists():
        print("No legacy deck/ found; nothing to migrate.")
        return

    if not canonical.exists():
        print(
            f"ERROR: canonical deck location {canonical} does not exist.\n"
            "Run `goc install` first to set up the canonical deck location.",
            file=sys.stderr,
        )
        sys.exit(1)

    legacy_dirs = {d.name: d for d in legacy.iterdir() if d.is_dir()}
    canonical_dirs = {d.name: d for d in canonical.iterdir() if d.is_dir()}

    conflicts: list[str] = []
    to_copy: list[str] = []
    identical: list[str] = []

    for name in sorted(legacy_dirs):
        if name not in canonical_dirs:
            to_copy.append(name)
            continue
        drifted = False
        for fname in ["README.md", "log.md"]:
            lf = legacy_dirs[name] / fname
            cf = canonical_dirs[name] / fname
            if lf.exists() and cf.exists() and lf.read_text() != cf.read_text():
                conflicts.append(f"  {name}/{fname}: content differs between trees")
                drifted = True
            elif lf.exists() and not cf.exists():
                conflicts.append(f"  {name}/{fname}: exists in legacy but missing in canonical")
                drifted = True
        if not drifted:
            identical.append(name)

    if conflicts:
        print(
            "ERROR: cards with content drift — cannot merge safely:",
            file=sys.stderr,
        )
        for c in conflicts:
            print(c, file=sys.stderr)
        print(
            "\nResolve the drifted cards manually (pick the authoritative version),\n"
            "then re-run `goc migrate`.",
            file=sys.stderr,
        )
        sys.exit(1)

    if to_copy:
        print("Cards to migrate (legacy-only):")
        for name in to_copy:
            print(f"  deck/{name}/  →  .game-of-cards/deck/{name}/")
    if identical:
        print(f"Cards already in canonical tree (identical, will skip): {len(identical)}")

    if not to_copy and not identical:
        print("Legacy deck/ contains no card directories; nothing to migrate.")
        if not dry_run and not _DUAL_TREE_CONFLICT:
            return

    if dry_run:
        # Mirror the real run: it reaches `rmtree(legacy)` whenever
        # `to_copy or identical` passes the confirm gate (or when the
        # legacy tree is empty and falls through). Announce the removal
        # in all of those cases so --dry-run never understates the
        # deletion — in particular the identical-only case.
        if to_copy or identical or not legacy_dirs:
            print(f"Would remove legacy tree: {legacy}")
        print("Dry run — no changes made.")
        return

    # Confirm before the destructive rmtree on EVERY non-dry-run path that
    # reaches it — including the empty-legacy_dirs fall-through, which only
    # gets here under a dual-tree conflict (the non-conflict empty case already
    # returned above). Nesting the gate inside `if to_copy or identical:` let
    # that fall-through delete loose legacy files (sentinel, notes) with no
    # prompt and without --auto-yes.
    if not auto_yes:
        if to_copy or identical:
            prompt = f"\nMigrate {len(to_copy)} card(s) and remove legacy deck/?"
        else:
            prompt = (
                "\nLegacy deck/ has no card directories but still contains files.\n"
                f"Remove legacy tree {legacy}?"
            )
        if not confirm(prompt):
            sys.exit(1)

    for name in to_copy:
        shutil.copytree(str(legacy_dirs[name]), str(canonical / name))
        print(f"  migrated: {name}")

    shutil.rmtree(legacy)
    print(f"\nRemoved legacy tree: {legacy}")
    print("Migration complete. Run `goc validate` to confirm.")
    print("Next: `goc validate` to verify card integrity after migration.")


def _split_card_file(text: str) -> tuple[dict[str, str], str]:
    """Split a card file into {frontmatter key: rendered block} plus the region after it.

    A key's block is its `key:` line together with every following
    continuation line (block-scalar content, block-style list items) up to the
    next top-level key. Used to report *which* part of a card a canonical
    re-emit would rewrite.
    """
    lines = text.split("\n")
    if not lines or lines[0].strip() != "---":
        return {}, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        return {}, text
    blocks: dict[str, str] = {}
    key = None
    for line in lines[1:end]:
        match = re.match(r"^([A-Za-z0-9_]+):", line)
        if match:
            key = match.group(1)
            blocks[key] = line
        elif key is not None:
            blocks[key] += "\n" + line
    return blocks, "\n".join(lines[end + 1:])


def _reemit_changes(original: str, rewritten: str) -> list[str]:
    """Name the parts of a card that a canonical re-emit would change.

    The migration's predicate is whole-card canonical equality, not just
    relation-edge list style, so the report has to say which part moved —
    otherwise a summary requote and an `advances` reflow look identical to
    the reader.
    """
    before, before_rest = _split_card_file(original)
    after, after_rest = _split_card_file(rewritten)
    changes = {key for key, block in after.items() if before.get(key) != block}
    changes |= {key for key in before if key not in after}
    named = sorted(changes)
    if before_rest != after_rest:
        named.append("body spacing")
    return named


def _cmd_migrate_list_style(args):
    """Re-emit every card into canonical form, rewriting whatever `emit_frontmatter` normalises.

    Named for the migration it was introduced for — converting relation-edge
    lists (advances/advanced_by/supersedes/superseded_by) to block style — but
    the predicate is whole-card canonical equality, so scalar quoting,
    block-scalar shape and the blank line before the body are normalised too.
    The report names the changed part per card.

    Key order is NOT in that set, and no string here may claim it is:
    `emit_frontmatter` walks `fm.items()`, i.e. the mapping `parse_frontmatter`
    filled top-down, so the authored file's own key order is carried straight
    through. A card whose only drift is a swapped key pair re-emits
    byte-identically and is correctly reported as already canonical. There is
    no reference order to normalise toward either — `schema.yaml` lists
    required and optional fields for validation, not for emission, and the only
    canonical order that exists is the dict literal in `_cmd_new`.
    """
    dry_run = args.dry_run
    if not DECK_DIR.exists():
        print(f"ERROR: {DECK_DIR} does not exist", file=sys.stderr)
        sys.exit(1)

    changed: list[tuple[str, list[str]]] = []
    for card_dir in sorted(DECK_DIR.iterdir()):
        readme = card_dir / "README.md"
        if not readme.exists():
            continue
        try:
            original = read_card_text(readme)
            fm, body = parse_frontmatter(original)
        except FrontmatterError as exc:
            print(f"WARNING: {card_dir.name}: {exc}", file=sys.stderr)
            continue
        if not fm:
            continue
        rewritten = emit_frontmatter(fm, body=body)
        if rewritten != original:
            changed.append((card_dir.name, _reemit_changes(original, rewritten)))
            if not dry_run:
                readme.write_text(rewritten)

    if not changed:
        print("Every card already matches its canonical re-emit — relation-edge lists "
              "(advances/advanced_by/supersedes/superseded_by) in block style, plus scalar "
              "quoting, block scalars and spacing — nothing to do.")
        return

    headline = "Would rewrite" if dry_run else "Rewrote"
    print(f"{headline} {len(changed)} card(s) — re-emit into canonical form, changed part per card:")
    for name, changes in changed:
        print(f"  {name} — {', '.join(changes) if changes else 'whitespace'}")
    if dry_run:
        print("Dry run — no changes made.")
    else:
        print("Done. Run `goc validate` to confirm.")


if __name__ == "__main__":
    cli()
