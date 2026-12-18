Phase: BUILD

Done
- Track B on pt/p13-origami, from bc8f6349532. Read the contract and component guidance. Baseline: standalone Origami Release, masked CTest 253/253 passed.
- Acknowledged 11:07 disk steering: only targeted builds in own data area, start at >=45 GB, stop below 40 GB, clean up at close. Baseline build 61 MiB.
- Verified the simulation adapter forwards both fields. Stock gfx942 estimation projects them away (shared/origami/src/origami/gemm.cpp:compute_launch_parameters, predict_workgroup_mapping, compute_formocast_latency). Label that limitation, never substitute a kernel.

Next
- Implement opt-in API + tests, then JSON. Proposed Track C invocation: configure shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON, run <build>/origami-score [--backend all|origami-analytical|formocast] [--repo-root DIR] from repo root, JSON stdin -> stdout, both by default. Resolve exact incumbent from source.logic_file and logic_sha256; no invented tiles.

Blockers
- None.

Last-updated: 2026-12-18T11:07:55-08:00

Summary:
Baseline 253/253 passed; 11:07 disk rules acknowledged.
Track C: -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON -> <build>/origami-score, stdin/stdout from repo root.
Stock gfx942 estimation ignores DP GSU/WGM; simulation forwards both. No GPU work.
Next: C++ scorer and tests; no blockers or merge candidate yet.
