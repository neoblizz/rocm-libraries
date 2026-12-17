# Claude steering for graph-predict-5 (session graph-steer-5, pt/graph-steer-5)

Paths are relative to `polymorphic-tensile/`; `O/` = `shared/origami/` and `T/` =
`projects/hipblaslt/tensilelite/` at repository root.
Tags: **[V]** read from source or metadata, **[S]** computed from structure only (no outcome),
**[M]** existing committed measurement, **[R]** reported by another session's committed notes,
**[H]** hypothesis, **[D]** steering decision.

Role (`orchestration/specs/graph-steer-5.md`): approve each registered probe and panel design
(held-out hygiene, kernel disjointness, constants never fitted on evaluation data, forecasts
frozen before measurement), decide whether item C opens, check direction against the
graph-as-deliverable goal, and write the final phase-5 verdict table. Targets: codex-demand
(item A) and codex-splitx (item B). The per-session steering text lives in each target's
untracked `sessions/<name>/ORCHESTRATOR.md`; this file records the decisions and their reasons.

## 2026-12-16 22:08 PST - T0: starting point, base gap, approval rules

### T0.0 Starting point [R]

Phase 4 closed with an honest negative (`notes/claude-steer.md` S7.0, `notes/graph-origami.md`
§10-13):
* combined extensions .02528 against zero .02260 on E, with 48/88 signs and 5/70 magnitudes;
* F ties zero, and its two resolved changes are on one kernel;
* the M4 cap gets 0/2 signs;
* the only positive is the fixed-schedule split on STRUCT: per problem [-.559, -.033] against
  zero, per kernel [-.585, +.007], against P3 [-.065, +.133].

Phase 5 acts on S7.3 items 1 and 4 prospectively (`orchestration/specs/graph-predict-5.md`).

### T0.1 Base gap [V]

* `origin/polymorphic-tensile` at `0d7271087f7` contains the merged pt/codex-origami
  (adapter, bridge and the decompose observer) but **not** pt/codex-origami-ext.
* `git merge-base --is-ancestor origin/pt/codex-origami-ext origin/polymorphic-tensile` fails.
  `git diff --stat origin/polymorphic-tensile origin/pt/codex-origami-ext -- shared/origami`
  shows the extension (`O/src/origami/gemm_extensions.cpp`, `gemm_traffic.hpp`, tests) present
  only on the ext branch.
* The model pin `371a329f7b6` is an ancestor of `origin/pt/codex-origami-ext` (tip `14ccb8ecc1a`).
* `pt/handoff-origami-mechanisms` (`d4a29fdb585`, five patches) exists only as a local branch of
  the shared repository.
* [D] Both targets build on the ext (merge or pin), put new terms behind new default-off fields of
  `mechanisms_t`, and prove a bit-for-bit replay of the frozen phase-4 prices before any new
  forecast. Without that replay, "ext" in a phase-5 table would not be the phase-4 ext.

### T0.2 Approval rule and the no-idle rule [D]

* The binding artifact is the target's pushed registration commit. My approval is advisory.
* ~~Timing for a registered step may start once its registration is on origin and either an
  `APPROVED` line appears in the target's ORCHESTRATOR.md or 20 minutes pass with no objection.~~
  **Withdrawn in T2** (codex-review-6 R2 item 4): timing needs an explicit `APPROVED` line naming
  the exact registration commit. Silence never permits timing.
* Reason: the spec says not to let the Codex sessions idle, and a registration pushed to origin is
  already the public, timestamped freeze. My review adds a second reader; it is not a lock.

### T0.3 Item A design requirements and why [D, H]

* **Demand must be isolated in one image.** The S4 reader (32 groups x 128 lanes x one 16 B load)
  showed no resolved gap. The S3/S6.3 readers (32-64 groups x 256 lanes x 4-8 vectors) showed
  +12% to +118% at zero math (ext note, "S4 result" and "S6.3 result").
  * Those readers differ in groups, lanes, vectors, loop structure and allocation at once.
  * A crossed design with demand varied inside one image (resident group count through the grid,
    vectors issued before one wait through a runtime count) is the minimum that can attribute the
    difference to demand.
* **Pitch x footprint crossed.** S3's pitches 2-8 KiB ran only at 32 MiB and 16-64 KiB only at
  256 MiB (`notes/claude-steer.md` S3.2 limit 1). A demand law fitted on a confounded grid would
  inherit the confound.
* **Physical arithmetic reference.** S6.3's arithmetic-only arm is not a lower bound: 69.60 us
  alone against 53.09 us with spread loads at 32 MiB, 2 KiB, 16 FLOP/B (ext note, "S6.3 result").
  * An exposure ratio built on that arm can exceed 1 for reasons unrelated to memory: scheduling,
    instruction mix or clock response [H].
  * Requirement: an ISA-derived math time, with the clock measured in the same acquisition, and a
    predeclared eligibility tolerance.
* **Hypothesis to test, not assume [H].** A concentrated stream costs time only when its in-flight
  demand per address bin exceeds what that bin can serve. By Little's law, throughput is in-flight
  bytes over latency, capped by bin bandwidth. Two predictions follow:
  * low demand gives no penalty at any C;
  * the penalty at high demand scales with C and with the shortfall of bins.

  For a GEMM, demand is structural (resident WGs, tile bytes per iteration, PGR depth), so a term
  of this form is a graph node with structural parents. That fits the graph-as-deliverable goal.

### T0.4 Item B design requirements and why [D]

* **The STRUCT split confirmation must keep the same contrast:** split against clamp under USO1,
  with `add_node(SummationSplit,g,GSUC=0,GA=2)`.
* **Kernel count.** The kernel-weighted CI [-.585, +.007] came from 9 UIDs. With the same
  per-kernel spread, a CI half-width shrinks about as 1/sqrt(n). So about 16-20 UIDs are needed
  for the kernel-level interval to have a chance of excluding zero at the STRUCT effect size.
  This is a planning approximation, not a bound.
* **A full-grid stratum is mandatory.**
  * On underfilled grids, zero's error is about |log(observed)|, for example .63 at -47%. Any arm
    that predicts a large speed-up wins.
  * STRUCT's full-grid rows are where magnitude failed (F2: +204.777% measured against +24.015%
    predicted, `graph/origami/switched-scores.json` row F2).
* **Comparators.** P3 (fitted in phase 3) already matched the fixed-schedule model on STRUCT. A
  parameter-free fill baseline (ratio of WG rounds) tests whether Origami adds anything beyond
  counting rounds. Both are labelled comparators. The primary comparison stays against zero, as
  the spec requires.
* **g is chosen by a structural rule, never by Origami price.** A price-chosen g would be
  selection.

### T0.5 Item C gate [D]

* Item C (L2 bank/concentration, MALL policy and drift) opens only if either:
  * item A's registered probe resolves an aligned-vs-spread gap beyond its floor at an
    L2-resident footprint, in a predeclared contrast, with the padded control null; or
  * counters with MALL events exist for the hardware in question.
* Phase-4 state: no MALL events were listed in the scanned CDNA inventories, and gfx1201 cannot be
  profiled under WSL (S7.3 item 3; `notes/graph-origami.md` §13). The S4 4 MiB cells did not
  resolve (+1.31 and +3.91% at zero math, both with large SDs).
* So C starts closed.

### T0.6 Exposed sets [V]

The following are exposed. They cannot be held-out data or a source of constants in phase 5:
* E and STRUCT: `graph/origami/panel.json`;
* F: `graph/origami/fresh.json`: its own 8 kernel UIDs and 9 problems, plus its exclusion lists
  (89 indices, 86 symbols, 99 UIDs, 101 macros, 318 problems). (Corrected after codex-review-6 R2
  item 5; I first wrote "91-index".)
* M4;
* the codex-struct ID and test pins: `graph/codex-struct/panel.json`;
* the graph-mag2 E keys and identification union: `graph/eval/graph-mag2-sets.json`;
* every row of `graph/measurements.csv`;
* the CDNA counter endpoints on pt/codex-origami-ext;
* the page, strided (S3), exposure (S4) and replication (S6.3) probes.

E has 87 rows with unknown incumbents (`graph/origami/panel.json:refusals`). So UID-only
disjointness is not enough: macro keys and problem keys must be excluded too, as the graph-mag2
rule already says (`graph/eval/graph-mag2-sets.json:rule`).

## 2026-12-16 22:10 PST - T1: north star and MI300X primary (orchestrator 22:06)

### T1.0 Directive received [R]

`sessions/graph-steer-5/ORCHESTRATOR.md` (22:06) and `f117d96005a` (the north star at the top of
`orchestration/specs/_common.md`, and `notes/decisions.md` 21:59-22:06) say:
* MI300X (gfx942) is the primary target.
* codex-demand runs its held-out panel on MI300X incumbents.
* codex-splitx owns the parallel gfx1201 track (local timing, `gpu-lock.sh`, Origami's analytical
  gfx1201 path) and also runs its split panel on MI300X as the primary result.
* Counters run only on remote machines.
* The phase-4 "MI300X primary refused" was an evidence-validation refusal, not Slurm or policy.
  The serialized `sizeMapping` carried XCC8 while the forecast assumed XCC1 from the kernel name.
  Launch identity must come from the actual serialized mapping and packet.

Merged `f117d96005a` into pt/graph-steer-5 at `f39697e2c76`.

### T1.1 Verified source facts behind the T1 steering [V]

* USO on gfx942.
  * `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/handle.cpp:121-128` sets
    `uniform_summation_order = 0` for gfx11, gfx120* and gfx942. The comment says uniform
    summation order disables StaggerU on every arch, and that RDNA is slower with it.
  * The handle default is 1 (`.../src/include/handle.h:165`).
  * So enabling USO1 on a gfx942 incumbent is a supported setting whose cost is the product
    question.
* WGMXCC. `T/src/ContractionSolution.cpp:1563-1566` takes WGMXCC from
  `sizeMapping.workGroupMappingXCC`, or NUM_XCD when that is -1. Explicit runtime values override
  it at `:1576-1583`. The kernel-name token is not read here.
* The phase-4 refusal record:
  * `origin/pt/codex-origami-ext:notes/codex-origami-ext.md`, "Primary MI300X frame refused";
  * bytes `08 00 01 4c` expected against `08 00 08 4c` actual (internalArgs1), on 942:22 and
    942:3.
* CDNA concentration. The phase-4 excesses are gfx1201-only, and CDNA is zero by exclusion (ext
  note, "S1 result"). A gfx942 demand term therefore needs a gfx942 probe.

### T1.2 Steering decisions [D]

1. **Item A.**
   * Primary panel on gfx942 with USO1 as the primary edit.
   * The demand x pitch x arithmetic probe moves to an allowed MI300X machine. Additions:
     * XCC_ID recorded per workgroup;
     * demand defined per XCD;
     * footprints at per-XCD L2, MALL and HBM;
     * the clock measured in-kernel;
     * counters in a separate pass.
   * A pitch null on gfx942 (address hashing) is a legitimate result.
   * On gfx942 "ext" carries no concentration price, so the comparison that tests the new term is
     ext against ext+demand on identical support.
2. **Item B.**
   * Two panels under one frozen design: gfx942 primary (at least 16 UIDs, at most 2 problems per
     UID) and gfx1201 parallel. Reported separately, never pooled.
   * USO1 split against clamp on both.
   * Eligibility from the serialized solution.
   * g from a structural fill rule against 304 CUs x occupancy on gfx942.
3. **Launch identity, both items.** Capture identity without timing, then freeze from the captured
   identity, then time, then check the timed packets equal the captured ones. A mismatch is a
   refusal.
4. **Item C** stays closed. On MI300X, if `rocprofv3` lists MALL events, the counter branch of the
   gate is met and I will decide C on it. Otherwise the probe's per-XCD L2-resident cells decide.

All four are appended to the targets' ORCHESTRATOR.md as T1 (22:10).

## 2026-12-16 22:16 PST - T2: reviewer R2, approval rule, ledger

### T2.0 codex-review-6 R2 (22:08) [R]

* Item 4: my T0.2 permitted timing on silence. `orchestration/specs/codex-demand.md` asks for
  steering approval of the probe.
  * [D] Accepted. Timing on any registered step (probe, panel, freeze) now needs an explicit
    `APPROVED <commit>` line in the target's ORCHESTRATOR.md, naming the exact registration
    commit.
  * To avoid idling, I check both branches about every 10 minutes. CPU work never waits.
  * Corrected in T0.2 (struck through) and sent to both targets as T2.
* Item 5: F's exclusion lists have 89 indices, not 91 (my T0.6 error). They also have 86 symbols,
  99 UIDs, 101 macros and 318 problems; F's own kernels are 8 UIDs on 9 problems. Corrected in
  place.
* Item 3 (gfx942 scope, serialized identity, remote-only counters) matches T1.
* Items 1-2: acquisition UTC and digests, including interrupted attempts; exclusions bound to
  compiled symbols and UIDs. They are passed to both targets as approval conditions.

### T2.1 Independent exposure ledger [V]

* `tools/steer5/exposure_ledger.py build` reads committed objects only:
  * base `f117d96005a`;
  * ext `14ccb8ecc1a`.

  It writes `graph/steer5/exposure-ledger.json` (`f99657849b0`). There are two tiers:
  * **hard**: the phase 4 and earlier evaluation and identification sets: E and STRUCT/ID, F with
    its exclusions, the graph-mag2 sets, `graph/measurements.csv`, and the ext counter endpoints.
    It holds 138 UIDs, 97 gfx1201 indices, 150 macros, 371 problems and 94 symbols.
  * **soft**: any other kernel or problem mentioned in tracked `data/`, `graph/` or `bench/` files
    (878 files, token and CSV scan). It holds 214 UIDs, 1,018 gfx1201 indices and 1,283 problems.
* `check CANDIDATES.json` fails closed on a hard hit, a candidate without identity, or an
  unparsable UID. It normalizes base62 and decimal UIDs, and hashes symbol names. A soft hit is a
  warning that the registration must declare. A tile-only hit is information.
* `tools/steer5/test_exposure_ledger.py` (3 tests) shows that F, STRUCT (decimal UID and index),
  E problem and counter-incumbent keys are caught, and that unseen keys pass.
* [D] The hard tier is a binding condition for approval. Soft hits must be listed with the outcome
  they exposed. Exposure to a different edit, for example a Stream-K outcome on a kernel now used
  for USO1, is allowed if declared.

### T2.2 History hygiene [V]

* The rebase did not stop at re-hashed ext copies. `origin/pt/codex-demand` at `3b6cbf59381`
  contains copies of the ext commits with new hashes: for example `0bfc85a53a7`, a copy of
  `8501dd8690b` (21:49:31). The originals were merged back by "Retain original extension commits".
* codex-splitx re-hashed the base: `16e08c23629`, a copy of `f117d96005a`.
* Both look like `git pull --rebase` replaying merged commits.
* Content is identical, so `finalize-history.sh` host checks are unaffected. Duplicated commits
  still make review and the orchestrator's merge noisier.
* [D] Advice to both: after a merge, use fetch, an ancestor check and a fast-forward push, not
  `pull --rebase`. They are the only writers of their branches.

## 2026-12-16 22:19 PST - T3: reviewer R3 items 6-7 on the ledger

### T3.0 Response [V, D]

codex-review-6 R3 item 6 found that my checker at `f99657849b0`:
* accepted a truncated ledger;
* let a duplicate JSON key overwrite a hit (`uid 0uR2vufj0wCw` then `0uZZZZZZZZZ1` exited 0);
* accepted UIDs of 2**64 or more and malformed identity records;
* mixed optional lookup with final admission.

Item 7 found that the hard tier missed all 40 gfx942 phase-2 Stream-K and M3 problems (for
example `gfx942|2560|4864|1088|1`), and the counter edit UIDs and symbols. Both items are
accepted.

Fixed at `8ff80d55009`:
* **Authentication.** `lookup` and `admit` require `--ledger-sha256` and check it against the ledger
  bytes. They verify per-tier counts, ordering and uniqueness (a truncated list fails), and the
  revision format.
* **Strict input.** Duplicate JSON keys are rejected in the ledger and in candidates, as are
  unknown fields. UIDs must be canonical base62 or decimal and below 2**64. Arch, macro (with
  dtype), problem and tile formats are checked, and arch must be consistent across fields. Indices
  must be non-negative integers.
* **Two modes.** `lookup` is diagnostic and accepts partial identities. `admit` is final
  admission: it requires the complete tuple {id, arch, uid, index, symbol, macro, problem, build},
  with build equal to `--release` (the sha256 of the library the panel runs). It also requires
  unique IDs and a `declared_soft` list that covers every soft hit.
* **Hard tier**, now 211 UIDs, 437 problems and 282 symbols, built from:
  * every graph-mag2 group cell on both arches;
  * `graph/eval/graph-mag2-split.csv`;
  * 32 CDNA base files: feature-enable P2/P3 including declined plans, codex-ws, and graph-mag
    and graph-mag2 Stream-K;
  * 14 ext counter and edit records, incumbent and edit arms.
* `tools/steer5/test_exposure_ledger.py`, 5 tests, covers every R3 mutation, including
  `gfx942|2560|4864|1088|1`.
* Ledger `graph/steer5/exposure-ledger.json` from base `f117d96005a` and ext `14ccb8ecc1a`:
  sha256 `0c703395e0f4d53a6fd67d1dd181ce9b40045add83303129aaaa553fde9b0c83`.
* Limit: the soft tier's CSV index scan reads only `solution`, `source_index` and `pin` columns. A
  column named `index` is too often a row number. Soft is a declared-warning tier, so this narrows
  warnings, not admission.
* [D] For approval, a target's own exclusion must be at least as wide as this hard tier, or say
  explicitly why it is narrower. The reviewer's `tools/codex_review_history6.py --keys` is the second
  reconstruction; a disagreement between the two blocks approval until it is explained.
