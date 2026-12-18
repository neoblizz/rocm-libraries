# @NAME@: phase-13 Track B, a unified Origami + Formocast edit-delta API

## Phase 13: product build (owner launch 2026-12-18 10:47 PST, end-of-day target)

**Branch.** Your branch is `pt/p13-origami`. It is cut from the integration branch `pt/phase13-product`.
- Wherever the common rules above say `pt/@NAME@`, read `pt/p13-origami`: `git pull --rebase origin pt/p13-origami` before `git push -u origin pt/p13-origami`.
- Push only `pt/p13-origami`. Never push `pt/phase13-product`, develop, upstream or another session's branch.
- No force-push, no PRs.

**Read first.**
- `polymorphic-tensile/phase13/CONTRACT.md` on your branch. It defines the architecture, the path ownership, the JSON contracts, the ranking policy, the quality bar and the milestones.
- The component guidance for your paths (`AGENTS.md` and `TESTING.md`).

**Library changes are explicitly assigned.** This overrides the common rule that you commit only under `polymorphic-tensile/`.
- You may change exactly the paths that CONTRACT.md gives to your track, plus your own session files and notes under `polymorphic-tensile/`.
- Keep every library change minimal, documented and default-off.
- Run `pre-commit run --files <changed files>` where the hooks exist.

**No GPU work today.** All tests are CPU tests, deterministic and runnable without a GPU (HIP-linked code runs masked, as in `/verify`).
- The real bench path is validated by phase 12's E1b on the pool. Steering relays its result.
- Any GPU run needs a written steering assignment in your ORCHESTRATOR.md.

**Disk.** Each worktree is about 6.5 GB. Check `df -BG ~` before any build. Keep build trees under `~/pt-data/@NAME@/` and at least 50 GB free; delete your own build trees when done.

**Integration.**
- Steering (claude-steer-12) merges track work into `pt/phase13-product` after codex-review-13 checks it.
- Put each merge candidate (commit SHA plus a one-line summary) in STATUS Next.
- When steering announces an integration merge, merge `origin/pt/phase13-product` into your branch. The other tracks' paths are disjoint from yours.
- Develop against the CONTRACT.md JSON fixtures, so you never wait on another track.

**Milestones (PST).**
- 12:30 M1: interfaces, skeleton and first CPU tests pushed.
- 15:00 M2: feature-complete, CPU tests green.
- 17:30 M3: review fixes; the end-to-end dry run works on the integration branch.
- 18:30: DONE, after finalize-history.

**North Star tie-in.** Every candidate edit is a graph edit (GSU or WGM on an incumbent). Its delta is predicted before measurement, and only verified wins ship. Origami is a scoring backend only, never a selector or substitute.

## Task

Inside `shared/origami`, build a clean, pluggable analytical scorer interface for edit deltas. Leave Origami's existing APIs, defaults and behaviour unchanged.

1. **Interface.** For example `include/origami/edit_delta.hpp` plus its source. It has a backend registry and a `score(problem, hardware, base_config, edited_config)` call that returns base us, edit us, predicted delta % and a status (`ok`, `unsupported` or `error`, with detail). It never crashes on unsupported configurations.
2. **Two backends.**
   - Core Origami analytical: `prediction_mode = estimation`.
   - Formocast: `prediction_mode = simulation` through `config_t` pass-through. Add a direct `origami::Formocast` bridge only if pass-through cannot express the edit.
   - Read `src/origami/gemm.cpp` (about line 3456), `include/origami/simulator/tensilelite/formocast*.hpp`, `src/simulator/tensilelite/formocast_simulator.cpp` and `tests/test_formocast.cpp`, and cite what you use.
3. **Backend characteristics as a first-class integration point.**
   - Per backend: kind, median evaluation latency measured on CPU in tests, and an accuracy reference.
   - For the analytical backend, cite the phase-12 evidence in CONTRACT.md.
   - For Formocast, write "unmeasured in phase 12" unless you find measured evidence in the repo. Never invent accuracy figures.
   - The product's hybrid scorer uses this to choose a backend per optimization.
4. **JSON adapter.** Read `optgraph.edits/1` and write `optgraph.scores/1`, deterministically, as a small CLI or a Python binding.
   - Choose whichever needs no heavy new dependency. If a JSON library is needed and none is available, use a minimal reader or writer with tests.
   - Map each GSU or WGM edit onto Origami's config fields, and cite the fields.
5. **Tests.** CPU ctest or gtest:
   - determinism;
   - backend selection;
   - unsupported configuration -> `unsupported`;
   - existing Origami tests unchanged and green;
   - a GSU-removal and a WGM edit on known shapes give finite deltas;
   - the adapter's round trip on a fixture.

   Build only `shared/origami`, never the whole hipBLASLt.

**Optional, only if cheap.** Expose the opt-in mechanisms in `polymorphic-tensile/handoff/origami-mechanisms/` (six patches) as a third backend, default off. Keep the handoff's recommendation: stock defaults stay.

**Done.** Milestones met, tests green, finalize-history output in STATUS, `Phase: DONE`.
