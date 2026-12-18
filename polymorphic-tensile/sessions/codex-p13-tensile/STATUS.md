Phase: BUILD

Done:
- Track A on pt/p13-tensile (integration base bc8f6349532). Read component guidance; no newer develop changes in scope.
- ACK 11:07 steering: no new native build needed. Reused the CPU rocisa binding with masked devices; disk 50 GB (45 GB start / 40 GB stop).
- Executed the gfx942 loader on a real Equality row. Traced assignment, rejection and the runtime GSU/WGM paths in notes/codex-p13-tensile.md.
- M1 pushed: 75acbc23b77 scoped trace + oracle, 59203d8bd36 enumerator + grouping. 12 CPU tests passed; pre-commit, Black and Pyflakes passed. No change to normal derivation.
- M2 18e8191bfcb: duplicate labels resolved by the same table slot as TensileLite. 13 OptGraph and 76 adjacent CPU tests passed. Independent hash seeds, absolute/relative paths, byte-identical output.
- Checked all 72 YAMLs in gfx942/Equality: all 5,297 exact rows accounted for. 442 removals, 2,974 additions, 5,295 WGM changes. 1,877 runtime-auto splits not guessed. See notes for the two NoReject rows.

Next:
- Merge candidate 18e8191bfcb (supersedes 59203d8bd36): live oracle, positional gfx942 optgraph.edits/1 planner, equivalence and 13 CPU tests.
- Check cross-file equivalence and wider GridBased inputs. Pick up review and any announced integration merge before the M3 dry run.

Blockers:
- None.

Last-updated: 2026-12-18T11:22:21-08:00

Summary:
M2 candidate 18e8191bfcb: replaces M1; 13 new + 76 adjacent CPU tests passed.
All 5,297 rows in gfx942/Equality checked. Track B: selection is by slot; one file duplicates labels 53/54.
Track C: enumerate_edits(logic_file); Equality/aquavanjaram_Cijk_Ailk_Bljk_BBS_BH_Bias_UserArgs.yaml.
Next: wider checks, review and integration. No blockers; ACK 11:07 disk steering.
