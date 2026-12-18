Phase: BUILD

Done
- Track B on pt/p13-origami, from bc8f6349532. Read the contract and component guidance. Baseline: standalone Origami Release, masked CTest 253/253 passed.
- Acknowledged 11:07 disk steering: only targeted builds in own data area, start at >=45 GB, stop below 40 GB, clean up at close. Baseline build 61 MiB.
- M1 native API: masked Release CTest 258/258 passed. CPU medians per pair 0.001193 ms analytical, 0.017728 ms simulation. Stock gfx942 estimation projects both edits to zero; simulation changes both predictions. See notes/codex-p13-origami.md.
- M2 adapter and contract fixtures: 259/259 masked CTests passed. Separate processes on two shipped gfx942 ExactLogic rows gave identical bytes. No GPU verification.
- Static Debug OLC-off 233/233, shared Release 259/259; same adapter bytes. Guarded malformed wave geometry after a CPU probe stalled. C mock run twice accepted all four hand-constructed edits, identical reports, three queued. Live A integration remains separate.
- Matched Track A's positional solution lookup, including both shipped duplicate-label rows. Canonical edit IDs, exact ordinals, optional UIDs and CU counts guarded. Release 259/259, four-edit C report unchanged.

Next
- M1 merge candidate 403ca8b6678: opt-in C++ registry, analytical/simulation scoring and native CPU tests.
- M2 merge candidate 65d9fcf787b: JSON adapter + tests, includes M1. Track C: configure shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON, run <build>/origami-score [--backend all|origami-analytical|formocast] [--repo-root DIR], JSON stdin -> stdout or --input FILE --output FILE. Requires Python development headers, nanobind and PyYAML. Non-ok scores have null times/delta.
- Updated review candidate 8608a3ec478 includes M1 and M2, pathological input guards and Track A positional identity checks. Next: exercise CPU compatibility across shipped operand types and integrate on steering's announcement.

Blockers
- None.

Last-updated: 2026-12-18T11:29:42-08:00

Summary:
Review candidate 8608a3ec478: scorer and adapter now match Track A's positional lookup.
Release 259/259 passed; duplicate-label rows bound to slot 53. C mock output unchanged.
Track C: stock gfx942 projects GSU/WGM to zero. Request --backend formocast for a responsive delta.
No blockers. Next: operand checks and integration; disk steering acknowledged.
