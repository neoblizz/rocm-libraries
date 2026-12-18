Phase: BUILD

Done
- Track B on pt/p13-origami, from bc8f6349532. Read the contract and component guidance. Baseline: standalone Origami Release, masked CTest 253/253 passed.
- Acknowledged 11:07 disk steering: only targeted builds in own data area, start at >=45 GB, stop below 40 GB, clean up at close. Baseline build 61 MiB.
- M1 native API: masked Release CTest 258/258 passed. CPU medians per pair 0.001193 ms analytical, 0.017728 ms simulation. Stock gfx942 estimation projects both edits to zero; simulation changes both predictions. See notes/codex-p13-origami.md.
- M2 adapter and contract fixtures: 259/259 masked CTests passed. Separate processes on two shipped gfx942 ExactLogic rows gave identical bytes. No GPU verification.

Next
- M1 merge candidate 403ca8b6678: opt-in C++ registry, analytical/simulation scoring and native CPU tests.
- M2 merge candidate 65d9fcf787b: JSON adapter + tests, includes M1. Track C: configure shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON, run <build>/origami-score [--backend all|origami-analytical|formocast] [--repo-root DIR], JSON stdin -> stdout or --input FILE --output FILE. Requires Python development headers, nanobind and PyYAML. Non-ok scores have null times/delta.
- Exercise failure boundaries, static build and integration handoff with the live A/C payloads when available.

Blockers
- None.

Last-updated: 2026-12-18T11:18:15-08:00

Summary:
M2 merge candidate 65d9fcf787b: both native backends + adapter, 259/259 masked CTests passed.
Track C: -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON -> <build>/origami-score, stdin/stdout from repo root.
Stock gfx942 estimation ignores DP GSU/WGM; simulation forwards both. No GPU work.
Next: refusal checks, static build, A/C integration. No blockers; disk guidance acknowledged.
