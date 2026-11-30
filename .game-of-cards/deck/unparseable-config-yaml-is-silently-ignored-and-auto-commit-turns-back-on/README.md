---
title: unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on
summary: "load_deck_config() turns any parse failure of .game-of-cards/config.yaml into {} without a word, so a file the vendored parser rejects (a leading --- marker, a folded > scalar — both valid YAML) silently restores every default: auto_commit: false starts committing, closure_on_integration: true is switched off, and goc attest reports that no closure checks are configured. UNVERIFIED: a hunter reproduced it in a scratch deck; no reproduce.py yet."
status: active
stage: null
contribution: high
created: "2026-11-30T01:05:56Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract, unverified]
definition_of_done: |
  - [ ] TDD: reproduce.py writes the shipped config template with a leading `---` and `workflow.auto_commit: false` into a scratch git deck, then shows `load_deck_config()` returning `{}`, `goc status <t> active` committing, and `goc attest` reporting empty check lists. It exits 1 before the fix (drop `unverified` then), or the recipe disproves the hypothesis and the card flips to `disproved`.
  - [ ] TDD: a config.yaml the parser rejects is reported (file, line, reason) instead of being replaced by defaults, on every verb whose behaviour it changes (auto-commit, closure_on_integration, attest, worktree_deck)
  - [ ] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# An unparseable config.yaml is silently ignored and auto-commit turns back on

## Location

- `goc/engine.py:6427-6431` (`load_deck_config`, defined at `goc/engine.py:6416`).
- Consumers of the `{}` it returns: `goc/engine.py:6232` (auto-commit),
  `goc/engine.py:6253` (closure_on_integration), and the attest refusal at
  `goc/engine.py:6863`. `_shared_deck_request` (`goc/engine.py:134-139`)
  swallows the same error for `worktree_deck: shared`.

## Hypothesis (verbatim quote)

```python
            try:
                data = yaml.safe_load(path.read_text())
            except Exception:
                return {}
            return data if isinstance(data, dict) else {}
```

The comment above it calls this deliberate: "A parse error is likewise
coerced to {} so a malformed config surfaces as "no config" rather than a raw
traceback." But "no config" is not inert. Each consumer applies its own
default. `_coerce_config_bool(workflow.get("auto_commit"), default=True)` turns
auto-commit back on, `closure_on_integration` falls back to off, and attest
finds both check lists empty. Nothing is printed.

`yaml` here is the vendored `yaml_lite`, which rejects valid YAML outside its
subset. Confirmed in isolation on `3edc7e7e`: a config starting with `---`
raises `ParseError: line 1: '---' is not a valid 'key: value' mapping entry`.
A folded `description: >` in a `layer_2_project_dod` entry raises
`ParseError: line 6: folded scalars (>) not supported`. A strict YAML parser
accepts both files.

## Why it matters

Take a user who turned auto-commit off or closure_on_integration on, and
then edited config.yaml in a way the vendored parser rejects. They get the
opposite behaviour with no signal. `goc validate` stays green. The attest
refusal says the check lists are empty, which points away from the parse
error. The closed card
[load-deck-config-crashes-on-non-mapping-config-yaml](../load-deck-config-crashes-on-non-mapping-config-yaml/)
introduced the swallow to stop tracebacks and did not weigh what the
defaults do downstream. Related:
[misspelled-workflow-config-boolean-silently-turns-the-feature-on](../misspelled-workflow-config-boolean-silently-turns-the-feature-on/)
(one key misread, where here the whole file is lost) and
[unguarded-loader-callsites-keep-spawning-non-dict-shape-guard-fixes](../unguarded-loader-callsites-keep-spawning-non-dict-shape-guard-fixes/)
(its Approach A, a warning loader, would cover this callsite).

## Why deferred (unverified)

An audit-deck hunter agent (general-purpose) surfaced this and reproduced
it end to end in a scratch deck. It used the shipped template plus a
leading `---` and `auto_commit: false`. `goc status alpha-card active`
committed (2 → 3 commits). `goc attest alpha-card --non-interactive` exited
2 with "no closure checks configured (both layer_2_project_dod and
layer_3_goc_dod are empty …)". `goc validate --quiet` exited 0 with no
diagnostic. The filing pass confirmed the parser half; it had no budget
for a reproduce.py this round.

## Falsification recipe

1. In a scratch git repo, copy `goc/templates/game_of_cards/config.yaml` to
   `.game-of-cards/config.yaml`, set `workflow.auto_commit: false`, and
   prepend a `---` line.
2. `goc new alpha-card --gate none --summary x`, author it, then
   `goc status alpha-card active`. The hypothesis holds if a commit is made
   and no message names config.yaml.
3. `goc attest alpha-card --non-interactive`. It holds if attest reports
   empty check lists.
4. Control: drop the `---` line. The "auto_commit is disabled" note appears
   and no commit is made.

If step 2 prints a parse warning or makes no commit, flip the card to
`disproved`.
