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
- ACK R188/R190 and 11:40 steering: merged A/B. E1b no verdict, E1c replaces it. Merged A BBS row replay 8/8 OK; duplicate-label file 246/252 OK, six simulator refusals.
- ACK 11:43: the pre-push pull replayed unpublished merged commits. Left duplicates intact and merged 85552ad114e at 7848f6d366c with its exact contract. Verified ancestry; only B differs. From here: direct fast-forward pushes, no rebase. Fresh default-off masked CTest 253/253, no header, CLI or exports.

Next
- Merge candidate 7848f6d366c: mixed inputs and UID-bound legacy names, 790 additional OK scores with no previously OK numerical change. Review diff vs 85552ad114e; code commit 0d9379520b3.
- Track C: configure shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON, run <build>/origami-score [--backend all|origami-analytical|formocast] [--repo-root DIR], JSON stdin -> stdout. Requires Python development headers, nanobind and PyYAML.
- Recheck static and masked sanitizer cases. Pick up C when steering announces its merge and repeat the full dry run.

Blockers
- None.

Last-updated: 2026-12-18T11:45:26-08:00

Summary:
Merge candidate 7848f6d366c: review vs 85552ad114e. Legacy UID and mixed FP8 coverage.
ACK 11:43: merged 85552ad114e, retained duplicates, direct fast-forward pushes only.
Release 259/259 and fresh default-off 253/253 passed. E1b no verdict, no device work here.
No blockers. Next: masked sanitizer checks and integrated A/B/C mock run after C lands.
