## 2026-11-30T01:07:38Z — Parked by audit-deck (unverified)

A hunter agent in the same audit round surfaced this. It was parked under the
park-or-disprove rule beside the round's filed card,
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/).
The filing pass re-read `load_deck_config` and confirmed that `yaml_lite`
rejects both triggers (a leading `---`, a folded `>` scalar). The
end-to-end symptoms come from the hunter's scratch-deck run. Dedup: no open,
done or disproved card covers a parse failure discarding the whole config.
