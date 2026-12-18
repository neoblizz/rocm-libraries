Phase: BUILD

Done:
- Track A on pt/p13-tensile (integration base bc8f6349532). Read component guidance; no newer develop changes in scope.
- ACK 11:07 steering: no new native build needed. Reused the CPU rocisa binding with masked devices; disk 50 GB (45 GB start / 40 GB stop).
- Executed the gfx942 loader on a real Equality row. Traced assignment, rejection and the runtime GSU/WGM paths in notes/codex-p13-tensile.md.
- M1 pushed: 75acbc23b77 scoped trace + oracle, 59203d8bd36 enumerator + grouping. 12 CPU tests passed; pre-commit, Black and Pyflakes passed. No change to normal derivation.
- Smoke: two-row BBS Equality fixture yields a 2→1 removal, a 1→2 addition, and two WGM changes. Three auto-GSU rows in the MX fixture report unresolved rather than an invented split.

Next:
- Merge candidate 59203d8bd36: live gfx942 trace, oracle, optgraph.edits/1 planner, equivalence and 12 CPU tests.
- M2: check wider CPU corpus, nonstandard inputs and adjacent existing suites. Integrate steering and review fixes.

Blockers:
- None.

Last-updated: 2026-12-18T11:17:29-08:00

Summary:
M1 candidate 59203d8bd36: review requested, 12 CPU tests green.
Track C: tensilelite.OptGraph.enumerate_edits(logic_file) -> dict; python -m tensilelite.OptGraph LOGIC.yaml.
Use Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml for removal + addition + WGM.
Indices are YAML-local, not verified bench indices. No blockers; ACK 11:07 disk steering.
