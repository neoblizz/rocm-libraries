Phase: BUILD

Done
- Track B on pt/p13-origami, from bc8f6349532. Read the contract and component guidance. Baseline: standalone Origami Release, masked CTest 253/253 passed.
- Acknowledged 11:07 disk steering: only targeted builds in own data area, start at >=45 GB, stop below 40 GB, clean up at close. Baseline build 61 MiB.
- M1 native API: masked Release CTest 258/258 passed. CPU medians per pair 0.001193 ms analytical, 0.017728 ms simulation. Stock gfx942 estimation projects both edits to zero; simulation changes both predictions. See notes/codex-p13-origami.md.

Next
- M1 merge candidate 403ca8b6678: opt-in C++ registry, analytical/simulation scoring and native CPU tests.
- JSON for Track C: configure shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON, run <build>/origami-score [--backend all|origami-analytical|formocast] [--repo-root DIR] from repo root, JSON stdin -> stdout, both by default. Resolve exact incumbent from source.logic_file and logic_sha256; no invented tiles.

Blockers
- None.

Last-updated: 2026-12-18T11:12:29-08:00

Summary:
M1 candidate 403ca8b6678: registry + both native backends, CPU 258/258 passed.
Track C: -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON -> <build>/origami-score, stdin/stdout from repo root.
Stock gfx942 estimation ignores DP GSU/WGM; simulation forwards both. No GPU work.
Next: JSON adapter and round-trip tests. No blockers; 11:07 disk guidance acknowledged.
