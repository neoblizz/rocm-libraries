# @NAME@: phase-13 Track A, the TensileLite OptGraph submodule, the live legality oracle and solution equivalence

## Phase 13: product build (owner launch 2026-12-18 10:47 PST, end-of-day target)

**Branch.** Your branch is `pt/p13-tensile`. It is cut from the integration branch `pt/phase13-product`.
- Wherever the common rules above say `pt/@NAME@`, read `pt/p13-tensile`: `git pull --rebase origin pt/p13-tensile` before `git push -u origin pt/p13-tensile`.
- Push only `pt/p13-tensile`. Never push `pt/phase13-product`, develop, upstream or another session's branch.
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

Build `projects/hipblaslt/tensilelite/tensilelite/OptGraph/`, an isolated, importable submodule. No string or AST parsing of TensileLite source: execute TensileLite itself.

1. **Tracking proxy.** Add a tiny opt-in state-dict tracking proxy, about 30 lines, in `SolutionStructs/Solution.py`. It is enabled only by an explicit context manager or flag in `OptGraph`, and has zero overhead and identical behaviour when off.
   - It records:
     - read -> write derivation edges;
     - read -> `reject()` legality edges;
     - which `Component` parameters are actually consumed.
   - Prove "off" is unchanged with a test that compares solution state and rejection results with the proxy off against the untouched code path.
2. **Live legality and closure oracle.** Clone a `Solution`, apply one edit (`GlobalSplitU` or `WorkGroupMapping`), run `assignDerivedParameters`, and return:
   - legality, with the reject reasons;
   - the derived-parameter changes;
   - the active parameter signature.
   - Keep no duplicated JSON rule tables.
3. **Enumerator.** From a gfx942 logic YAML, list each exact-size entry and its incumbent solution, and emit `optgraph.edits/1`.
   - Edits: GSU removal (natural > 1 -> 1), GSU addition (1 -> 2, flagged as `addition`), and WGM changes allowed by `SupportCustomWGM`.
   - Set `runtime_expressible` from `SupportUserGSU` and `SupportCustomWGM`.
   - Determine "natural GSU" from source, cite path:line, and document any case you cannot resolve. Where TensileLite or hipBLASLt computes GSU at run time, never guess: say so.
4. **Equivalence and deduplication.** Group shipped MI300X solutions at three levels:
   1. compiled code-object hash, when code objects are available (otherwise null, with a reason);
   2. canonical active-parameter signature from the proxy;
   3. an optional dominance hook (scorer or A/B), which today is an interface only.
5. **Tests.** Fast deterministic CPU unit and contract tests in `OptGraph/tests/`:
   - proxy off is unchanged;
   - proxy on records the expected edges on a small solution;
   - oracle legality on known cases;
   - the enumerator on one real gfx942 logic file from the repo gives schema-valid, byte-identical output on repeated runs;
   - equivalence groups are deterministic.

   Document the test command in `OptGraph/README.md`.

**Inputs.** The phase-12 facts in CONTRACT.md. TensileLite's own `SolutionStructs/`, `Common/` and the logic loaders, discovered through execution and cited.

**Done.** Milestones met, tests green, finalize-history output in STATUS, `Phase: DONE`.
