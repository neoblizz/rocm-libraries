Phase: BUILD

Done
- Track B on pt/p13-origami, from bc8f6349532. Read the contract and component guidance. Baseline: standalone Origami Release, masked CTest 253/253 passed.
- Acknowledged 11:07 disk steering: only targeted builds in own data area, start at >=45 GB, stop below 40 GB, clean up at close. Baseline build 61 MiB.
- M1 native API: masked Release CTest 258/258 passed. CPU medians per pair 0.001193 ms analytical, 0.017728 ms simulation. Stock gfx942 estimation projects both edits to zero; simulation changes both predictions. See notes/codex-p13-origami.md.
- M2 adapter and contract fixtures: 259/259 masked CTests passed. Separate processes on two shipped gfx942 ExactLogic rows gave identical bytes. No GPU verification.
- Static Debug OLC-off 233/233, shared Release 259/259; same adapter bytes. Guarded malformed wave geometry after a CPU probe stalled. C mock run twice accepted all four hand-constructed edits, identical reports, three queued. Live A integration remains separate.
- Matched Track A's positional solution lookup, including both shipped duplicate-label rows. Canonical edit IDs, exact ordinals, optional UIDs and CU counts guarded. Release 259/259, four-edit C report unchanged.
- ACK 11:31 steering (one review tip, same disk limits, merge only on announcement) and 11:33 R183/R184. Fixed the wave, duplicate-key and empty-plan issues with regressions. 259/259 masked CTests. Pre-merge live A/B/C rehearsal on BBS: identical reports across two seeds, four candidates, three queued.
- All 72 gfx942 Equality plans, 8,711 actual A edits, 17,422 scores, zero errors; identical bytes after R183/R184. Unsupported is not a tie. See notes for coverage, not accuracy.

Next
- Merge candidate cb4209010c7: M1/M2 including positional incumbents, R183 wave invariants and R184 duplicate-key/empty-source checks.
- Track C: configure shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON, run <build>/origami-score [--backend all|origami-analytical|formocast] [--repo-root DIR], JSON stdin -> stdout. Requires Python development headers, nanobind and PyYAML.
- Check operand mapping and coverage gaps. Merge the integration branch on steering's announcement and repeat the dry run there.

Blockers
- None.

Last-updated: 2026-12-18T11:36:44-08:00

Summary:
Merge candidate cb4209010c7: R183/R184 fixed; ACK 11:31/11:33. Release 259/259 passed.
Pre-merge A/B/C mock rehearsal: two byte-identical reports on the two-row BBS YAML.
All 8,711 A edits scored both ways; 5,255 OK stock (all zero), 5,542 OK simulation.
No blockers. Next: operand checks and announced integration merge.
