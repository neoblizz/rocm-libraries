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
  they exposed. ~~Exposure to a different edit, for example a Stream-K outcome on a kernel now used
  for USO1, is allowed if declared.~~ Withdrawn in T5.1: exposure follows the incumbent, not the
  edit.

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

## 2026-12-16 22:24 PST - T4: probe A2a review, panel B1 approval

### T4.0 codex-demand probe A2a (`c5afc074a87`): not approved [V, D]

* [V] I read the reader and reducer against the A2 text and they match it: 304 groups,
  burst 1 or 4, spread/aligned/padded arms, three sizes, pitches and intensities, XCC_ID and an
  in-kernel clock per block. There are no host names in the tools.
* O1 (blocking). `identify.py:admission` priced only the increment r4 - r1. A nonzero penalty at
  low demand would vanish, which is inconsistent with the probe's own calibration points. I asked
  for the two-endpoint form: b1 and b4 (median over pitches of the block medians, divided by dC),
  each behind its own gate, with b4 >= b1 >= 0, and a piecewise-linear excess through (0,0),
  (152 KiB, b1) and (608 KiB, b4) that saturates above.
* O2: add the read level, the DRAM credit stall and the per-channel maximum as registered
  diagnostics. O3: add a CPU self-consistency test. O4: report the panel's demand distribution.
* Item C: the 479-name MI300X inventory has no MALL or HBM event, so the counter branch is not met.
  C now depends only on the probe's 19 MiB L2 candidate.

### T4.1 codex-splitx panel B1 (`5ecb01fd1f7`): approved [V, D]

* `APPROVED panel 5ecb01fd1f7` (22:26). This covers the gate and the forecast build. The freeze
  needs its own approval.
* [V] My independent `admit` (ledger `0c703395...`) found 0 hits on both lists, exit 0:
  * gfx942: 25 UIDs on 25 problems, 21 macros;
  * gfx1201: 31 UIDs on 35 problems, at most 2 per UID, 15 macros.
* [V] The registered gate binds the serialized mapping to the packet (WGM, XCC/group, GSU and
  stagger), plus workspace and launches (`notes/codex-splitx.md:139-152`). The edit is on the same
  kernel against the USO1 clamp, with the `perf:SummationSplit->*` paths.
* Recommendations (not conditions):
  * R-a. STRUCT's signal sat in underfilled grids: under .09004 against zero .57747; full .17423
    against .21229, an interval through 0 (`notes/graph-origami.md` §10). The gfx942 frame has only
    4 under UIDs. Near grids get g = 2, where ceil(2T/S) = 2 = g x ceil(T/S), so the rounds
    baseline predicts no fill gain there. Either register an additive under-enrichment as its own
    stratum, or pre-declare a descriptive "under, both arches" analysis.
  * R-b. Record the environment class per case (no host names) and add a by-environment
    sensitivity.
  * R-c. The plain BF16 TN problem type is also claimed by
    `StreamK/gfx942_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml` and by
    `Experimental/MLPNet/aquavanjaram_Cijk_Alik_Bljk_BBS_BH_UserArgs.yaml` when Experimental logic
    is built. A scoped top-1 is therefore "the Equality library's pick" until the full library's
    pick is recorded at the gate.
* [H] Power. The gfx942 UID MDE is .254 and STRUCT's per-kernel gap is about .075. A null on the
  primary is weak evidence against transfer; a confirmation would be strong.

## 2026-12-16 22:32 PST - T5: probe approval, reviewer R4-R7, ledger v4

### T5.0 codex-demand A2b (`461c2e21081`): approved [V, D]

* `APPROVED probe 461c2e21081`, plan `9ca1f0c6bf0e...`. This covers the design, the endpoints, the
  gates and the diagnostics.
* [V] `identify.py:admission,excess` implements T4 O1 exactly:
  * b1 = 0 by exclusion unless at least 2 of 3 low pitches resolve positive and none is opposite;
  * the result is rejected unless b4 >= b1 >= 0;
  * the excess interpolates through 152 and 608 KiB and saturates above.
* [V] The service pass is diagnostics only (O2), and `test_knots` replays the rule (O3).
* Timing still needs `APPROVED acquisition <commit>`. That commit must first make
  `identify.py:service` fail closed (reviewer R7 item 14): waves equal to 1216 in both passes, a
  stall fraction in [0,1], `peak <= requests`. Its diff against `461c2e21081` must be limited to
  that function, its test, the regenerated digests, notes and STATUS.

### T5.1 Reviewer R4 and R7 item 8: exposure follows the incumbent [R, D, V]

* [D] Accepted. The T2.1 allowance is withdrawn. Any incumbent with a recorded outcome under any
  edit, whether timed or failed validation, is hard-excluded; a declaration never admits it. Both
  targets were told (demand T5, splitx T5).
* [V] Ledger schema 4 adds all 45 shipped P2 gfx942 incumbents. Each is resolved independently from
  its logic file, file-local source index and shape: ExactLogic must map the shape to the index,
  and exactly one Solutions item may carry that index. Tile and dtype must equal the frozen row.
* [V] Hard tier: UIDs 211 -> 232 (+21) and macros 150 -> 162 (+12). Problems (437), symbols (282)
  and tiles (150) are unchanged. These match the reviewer's counts of 21 UIDs and 12 macros.
* [V] Cell 21 `0uR2w6NE65Fh` is now a hard violation (test).

### T5.2 Reviewer R7 item 12: one-to-one crosswalk, screen scope [R, V]

* [V] Both `lookup` and `admit` now:
  * require index <-> UID <-> symbol to be one-to-one within each (arch, build);
  * allow one kernel on several problems;
  * reject a tile inconsistent with the macro or the kernel name, and a kernel-name ISA that
    differs from the arch.
* [V] `tools/steer5/test_exposure_ledger.py`: 7/7 pass.
* [D] `admit` is labelled an exclusion screen. A caller-supplied library hash cannot authenticate a
  device table, so identities stay bound by the targets' own frame checks
  (`tools/splitx/register.py:frame`; demand's release identity step).

### T5.3 B1 re-admitted on ledger 4 [V]

* [V] Ledger sha256 `f2459165af1a7c879fa8daf04d8913a2b4274d91a494da4fd74b8514a7137a29`.
* [V] Both committed B1 lists (byte-identical to `5ecb01fd1f7`) give 0 hits with a consistent
  crosswalk, exit 0. The B1 approval stands.

### T5.4 Reviewer R7 items 13 and 14 [R, D]

* 13: the gfx1201 replication has 31 UIDs but 28 code bodies. I endorse disclosure and a
  registered text-cluster sensitivity. The UID primary is unchanged. The gfx942 primary has 25/25
  distinct bodies.
* 14: the fail-closed service diagnostics are a condition of the acquisition approval (T5.0).

## 2026-12-16 22:38 PST - T6: demand acquisition approved; splitx B3 workspace approved

### T6.0 codex-demand acquisition (`59a2510d330`) [V, D]

* `APPROVED acquisition 59a2510d330` (22:38), plan `1d09c787...`.
* [V] The diff since `461c2e21081` is limited to `identify.py:service`, `test_probe.py`, the
  regenerated plan and edit digests, notes and STATUS.
* [V] In an extracted copy, 6/6 tests pass. The R7 witness (waves 1, stall 2 over 1 cycle) returns
  `quarantined: ['waves', 'stall']` with no derived numbers. Reviewer R8 marks item 14 resolved.
* [D] Scope:
  * windows 00-26 on the MI300X bare node, with counters collected there;
  * every window and attempt published with UTC, digests and the environment class;
  * no reruns of a timed window;
  * the registered reduction (b1, b4, exposure, 19 MiB L2 candidate, quarantined cells) published
    before any term, constant or panel work;
  * constants and panel each need their own approval.

### T6.1 codex-splitx B2 gate result and B3 workspace amendment [R, V, D]

* [R] Untimed gfx942 gate (`2e5294b14f5`, 13 bare + 12 scheduled):
  * 13/25 pass the bitwise and product gates;
  * 4 return status 3 on the split support path: 0uR2vphx4Lif, 0uR2vphy8CkV, 0uR2vphzl0dE and
    0uR2vphyxSab, all full grids;
  * 8 stop at the harness's own workspace assertion before any dispatch (`SPACE 1`, no `KERNEL`).

  All 9 full grids are among these 12. On the local track, the first case dispatched and passed
  both gates but was refused for a teardown warning on stderr. It is retained as refused.
* [V] Capacity for GA=2 with GSU > 1 is tiles x MT0 x MT1 x `workspaceSizePerElemC`, with tiles
  from `getNumTiles(sizeMapping, gsu)` (`ContractionSolution.cpp:6095-6135`). B1 used the dense
  4gMN for both allocation and eligibility.
  * The tile size is at least the dense size, so the corrected eligibility is a subset.
  * The only selected case above 256 MiB under it is 0uR2vphx4Lif (278.9 MB), which is already
    refused.
* [D] `APPROVED workspace a8dad317c11` (22:41). It covers one corrected untimed gate:
  * the 8 pre-dispatch stops on gfx942;
  * the 34 never-attempted gfx1201 cases, with the exact 71-byte teardown warning allowed on WSL only.

  The 4 status-3 refusals and the first local case stay in the denominator. Nothing dispatched is
  repeated.
* [D] Recommendations:
  * D1. Diagnose the status-3 predicate without dispatch and record it as a `req:` support fact.
    Three of the four need less than the 256 MiB budget, so the budget alone does not explain them.
  * D2. Cite whether the partial stores and PostGSU reads move dense or tile payload before pricing
    REDUCTION_TRAFFIC.
* [H] Power. The gfx942 full stratum can have at most 5 of its 9 cases. The pooled primary still
  stands, but the full-grid result will be descriptive at best.

## 2026-12-16 22:42 PST - T7: demand A2d replacement host approved; reviewer R10

### T7.0 codex-demand window 00 loader refusal and A2d (`a493078a3d0`) [R, V, D]

* [R] Under `59a2510d330`, window 00 failed in the dynamic loader before `main`: rc 1, empty stdout,
  `GLIBC_2.38` not found on the target's glibc 2.35. No reader code ran, nothing was dispatched to
  the GPU, and nothing was timed. The attempt is published as `graph/origami/demand/refused.json`,
  path-redacted and with no host name.
* [V] The replacement host binary was built on the target from the same source digest. Its device
  `.text`, `.rodata` and `.note` and the ISA digest are identical to the original. The plan changes
  only the `reader` and `image` digests.
* [D] `APPROVED acquisition a493078a3d0` covers all 27 windows in a fresh directory. The failed
  attempt is preserved and cited, the target toolchain version is recorded, and any further
  pre-`main` failure stops the run for a new approval.

### T7.1 codex-review-6 R10 [R]

* Items 8 and 12 RESOLVED on ledger 4 (`197e589ca2c`).
* Item 15 (splitx paired-attempt checks) resolved before retry; `validate_pair` must also run at
  reduction.
* Item 16 matches T6.1. Only primary 119 (278,921,216 B) exceeds the padded cap, so status 3 is not
  attributed to capacity. All four status-3 cases stay refused. Only the 8 workspace stops are
  re-gated, with proof that nothing was dispatched before, and missingness is reported by stratum.

## 2026-12-16 22:43 PST - T8: workspace approval pins reconciled (reviewer R11 item 17)

* [V] `a8dad317c11:tools/splitx/protocol.py:13,135` and `prepare.py:81` require the line
  `APPROVED workspace 1d8c067bffab8e82bdadf1a42483eff0c6009cdd`. That is the full design pin of the
  B3 request, and the tools check it with a line-start regex. T6 had named only the code pin
  `a8dad317c11`.
* [D] I appended that exact line, keeping T6 (22:41) unchanged above it:
  * design pin `1d8c067bffa...`;
  * code pin `a8dad317c11d02f6d0adc9318b8a3a861aed396e`, which the corrected gate must use as
    `--pin`, so the permit's `code_pin` records it;
  * any other code pin needs its own line.

  The scope is unchanged (8 + 34). The original permits and `initial.json` are preserved.
* [D] From now on, every approval uses the full 40-hex SHA at the start of a line, for example
  `APPROVED freeze <sha>`.

## 2026-12-16 22:50 PST - T9: demand probe result, constants approved, item C closed

### T9.0 MI300X demand probe result [R, V]

* [R] A2d acquisition (`2030b852aea`): 27/27 windows on the MI300X bare node, with no busy or
  interrupted window. The earlier pre-`main` loader failure is kept separately
  (`graph/origami/demand/refused.json`).
  * The parser was corrected after acquisition and before reduction: rocprofv3 reports kernel
    names with a `.kd` suffix. `tools/demand/descriptors.py` accepts only the exact 186-dispatch
    schedule, the 4 kernel IDs and fixed geometry, and checks the CSV hashes before parsing.
* [V] I replayed `descriptors.py check` and `reduce 2030b852aea...` on CPU from an extract of
  `15ac5d5179f`. The result reproduces `constants.json` byte for byte (sha256 `0ffc8e2c33f8...`).
* [R] Admitted: mall = hbm = exposure = null; `l2_candidate = false`.
  * Paired pressure at burst 4 vs 1, zero math (relative change and floor):
    * 1216 MiB: +.1016 (floor .0141, resolved), +.1244 (floor 4.235), +.0452 (floor .189);
    * 152 MiB: +.026, -.029, -.077, none resolved;
    * 19 MiB: none resolved.
  * One clean pitch is not a calibration, so the 2-of-3 rule admits nothing.
  * The exposure reference failed its own physical check: hot increment 8045.78 µs against
    6105.84 µs physical, ratio 1.318.
  * Diagnostics: the in-flight read level rose in 12/12 burst contrasts, the DRAM credit-stall
    fraction was 0 everywhere, and the A-S max/mean was about 0. Two wave-count quarantines.
* [H] On MI300X at these footprints, more outstanding demand deepens the read queue without a
  resolved time cost. The camping and exposure edges are not active in this regime.

### T9.1 Decisions [D]

* `APPROVED constants 15ac5d5179f...`. The constants are null and nothing was fitted. On gfx942,
  ext+demand is identical to ext by exclusion.
* **Item C is CLOSED for phase 5.** The counter branch fails (no MALL or HBM event in the MI300X
  inventory) and the probe branch fails (19 MiB L2 candidate false). Either of these would reopen
  it:
  * a counter source that exposes MALL or HBM hits on MI300X;
  * a probe that isolates L2-resident concentration with a floor below the 19 MiB gaps (now about
    .04-.09 relative).
* Item A continues as a prospective MI300X panel. Ext and stock are each scored against zero and
  against each other. Before timing, the target must publish the rows where ext and stock differ
  and say which mechanism causes it; if ext equals stock everywhere, the panel is a stock-vs-zero
  test. The panel follows the T0 a-i and T1 rules, ledger 4 plus the splitx B1 UIDs, and full-SHA
  approvals.

## 2026-12-16 22:53 PST - T10: approval ordering (reviewer R13 items 18-19); splitx D1/D2 accepted

### T10.0 Reviewer R13 item 18: A2d acquisition began before its approval [V, D]

* [V] T8 `APPROVED acquisition a493078a3d0` was written at 22:42 PST by the workstation clock. The
  minute comes from `date` at write time, and the notes commit `e3a45f13c43` (06:42:44 UTC) came
  after it. So it was issued in [06:42:00, 06:42:44) UTC.
* [V] At 06:52 UTC the workstation clock agreed with an external HTTP Date reference within about
  2.5 s.
* [V] Window 00 of A2d starts at 06:41:53.909 UTC by the receipt clock on the MI300X node
  (`2030b852aea:graph/origami/demand/windows.json`). Unless that clock ran at least 6 s ahead,
  acquisition began 6-50 s before the approval existed.
* [V] No earlier approval covers `a493078a3d0`. T7 approved `59a2510d330`, a different host binary
  and plan digest, and T8 said a second rebuild needs its own approval.
* [D] This is a protocol deviation, not a measurement defect.
  * The evidence stands and is not rerun: design, digests and reducer were published at 22:40:55,
    before the start, and the approval changed nothing.
  * It is disclosed in the phase verdict.
  * From now on the demand driver must check the exact full-SHA approval line before launching and
    record in its receipts the approval line's hash, the UTC of the check and the clock sources.
  * Every approval of mine now carries an `issued <UTC>` line.
* [R] Item 19 (strict descriptor metadata) was passed to demand as a reducer-only fix that must keep
  `constants.json` byte-identical.

### T10.1 splitx B4: D1/D2 [R, D]

* D1: all 4 status-3 refusals fail `WorkspaceCheck`'s 128 MiB **logical** cap
  (`ContractionTaskPredicates.hpp:138-165`). Only index 119 also exceeds the 256 MiB allocation.
  * Recorded as the graph support condition `req:SummationSplit->WORKSPACE` with two bounds.
* D2: partial stores and PostGSU reads use the dense extents. So REDUCTION_TRAFFIC is 4gMN + 4gMN,
  and the tile allocation is capacity only. This is consistent with the backend's `partial_bytes`.
* Accepted. Corrected gates are in progress: 4 bare cases done, 4 scheduled cases queued, 24 local
  cases done.

## 2026-12-16 22:54 PST - T11: T10 ordering finding corrected

* [R] Demand's later clock bracket (`85cede731c3:notes/codex-demand.md`, R13 chronology) puts the
  MI300X node about 52 s **behind** the workstation: local 06:51:33.17-.44 UTC, remote 06:50:41.03.
  Demand also states that it checked the approval before invoking the remote command.
* [D] Applying that offset, A2d window 00 (06:41:53.9 remote) began at about 06:42:46 workstation
  time. That is 2-46 s **after** T8's issuance window [06:42:00, 06:42:44).
  * **T10.0's "protocol deviation" is withdrawn.** The ordering is consistent with compliance but
    not independently verifiable: the offset was measured 9 minutes later, the approval second
    was not recorded, and clocks drift.
  * The safeguards stay: approval-line check before launch, approval hash and check UTC in
    receipts, clock source per timestamp, and an `issued <UTC>` line under each approval.
  * Added: a local/remote clock bracket around each acquisition.
* [H] A remote clock about 50 s behind real time also loosens the "acquisition before publication"
  checks that compare remote receipt times with workstation commit times by the same amount. The
  bracket makes that explicit.

## 2026-12-16 23:07 PST - T12: demand A6 MI300X panel approved (untimed gates)

* [R] A6 (`666e90adc6e`) is one edit: USO 0 -> 1 on fixed incumbents, in a scoped build of the
  FP16 TN bias-capable Equality family on MI300X.
  * 111 problems, each on its own UID, symbol and text body: 91 active (more than one actual K
    start in OFF mode) and 20 inactive (specificity).
  * Modelled OFF demand per XCD for the active rows: 53 between the knots, 38 at or above 608 KiB,
    none below.
  * Planning MDE .00411 log pooled and .00454 active.
  * Gates: OFF heuristic pick, packet words and exact outputs; USO1 rows and columns bitwise. Four
    forecasts are frozen after identity, and demand is an identity check only.
  * Timing (after the freeze): 10 ABBA/BAAB blocks on hot identical addresses.
  * Scoring: per-UID primary with a paired bootstrap (20,000 draws, seed 94205) for ext-zero,
    stock-zero and ext-stock.
* [V] My `admit` (ledger 4, release `2577e057...`) gives 111/111 clear with a one-to-one crosswalk,
  exit 0. There is no UID, symbol, macro or problem overlap with splitx B1. The panel's exposure
  record pins ledger 4 and the reviewer keys at `117843d9ae9`.
* [D] `APPROVED panel 666e90adc6eb3c51b1d9f2e98402123479daa4bd`, issued 2026-12-17T07:07:26Z, for
  the untimed gates only. Required before the freeze:
  1. a primary decision rule stated in advance (per-UID pooled paired CI upper bound below 0 for
     model minus zero; sign agreement with its CI), plus a specificity criterion for the inactive
     rows;
  2. the ext-stock difference table;
  3. the L2-label breakdown, descriptive only (hot timing);
  4. a separate USO1 row/column bitwise determinism table.
* [V] splitx B5 (`04b513bc276`): the forecast builder requires a complete published gate. Stock and
  disabled-mechanism prices must match `371a329f7b6` exactly. Prices are fixed-buffer `warm=True`
  on both arches, chosen before any price. Timed permits need `APPROVED freeze <sha>` plus `issued`
  and are bracketed by remote and workstation clocks. 58 CPU tests pass. 4 scheduled MI300X gates
  are queued in Slurm.

## 2026-12-16 23:13 PST - T13: demand A6b rules; splitx two-stage freeze

* [R] Demand A6b (`e7fe9b1a494`) fixes the inference before any price, which covers T12 condition 1.
  * The single primary is ext vs zero on pooled paired UIDs. It becomes stock vs zero if their
    frozen deltas are identical.
  * Win if the paired 95% CI upper bound is below 0, loss if the lower bound is above 0, otherwise
    inconclusive.
  * Sign and within-floor rates are reported with Wilson intervals.
  * Inactive specificity: at least 15 of 20 within one mirror floor.
  * Reviewer R16 item 20 (gate-output binding at reduction) is fixed in `tools/demand/validate.py`
    with 16 tests. I made it a freeze condition (T13 in demand's file).
  * The untimed MI300X gates are running.
* [D] splitx: the gfx1201 gate is complete (33/35), and only 4 scheduled gfx942 gates wait on Slurm.
  So the local GPU should not idle (north star). I recommended a two-stage freeze:
  * **L:** gfx1201 forecasts, plus every gfx942 rule, the code and the ~~21 final gfx942
    forecasts~~ **17 gfx942 forecasts for the gate passes; the 4 support refusals have no forecast
    and stay in the denominator** (corrected after reviewer R18 item 21). It authorizes gfx1201
    timing only.
  * **P:** the 4 scheduled gfx942 forecasts, computed by the frozen code, then gfx942 timing.

  Also: a Slurm deadline declared in L, after which the 4 cases are "not acquired: scheduler
  resources" and stay in the denominator. No lane substitution, no resubmission, and any late
  tranche is reported separately.

## 2026-12-16 23:21 PST - T14: MI300X USO1 determinism result (demand A6 untimed gates)

* [R] Demand A6's untimed gates (`0d1662e244a`) ran after the T12 approval on both clocks. All
  111/111 were acquired and verified with no retries (gate sha256 `21c5aaa7a68d...`).
* [V] Counted from `graph/origami/demand/bitwise.json`, per UID:

| Stratum | Planned | USO1 rows and columns bitwise-equal | OFF has differences | OFF row / column |
|---|---:|---:|---:|---:|
| active, low (152 to <608 KiB) | 53 | 53 | 47 | 18 / 29 |
| active, high (>=608 KiB) | 38 | 38 | 37 | 7 / 30 |
| inactive (1 K start) | 20 | 20 | 0 | 0 / 0 |
| **all** | **111** | **111** | **84** | 25 / 59 |

* [H] On MI300X at the tested shapes, USO1 gives row and column bitwise equivalence on every one of
  111 fresh FP16 incumbents. In OFF mode, differences appear only where more than one K start is
  possible (84/91 active, 0/20 inactive). That is consistent with K-start spread (StaggerU) being
  the source of the OFF non-equivalence that USO1 removes.
  * The row and column failures fall on disjoint UIDs (25 + 59 = 84).
  * This is a graph fact for the determinism target. It holds whatever the timing shows. There is
    no claim beyond the tested shapes.

## 2026-12-16 23:23 PST - T15: demand A8 zero contrast; freeze content

* [R] A8 (`f7c416488e3`): stock = ext = ext+demand = zero = 0% exactly on all 109 priced MI300X UIDs.
  Two high-stratum UIDs (`0uR2vpka0mDN`, `0uR2vpkbX4pN`) get stock DBL_MAX refusals.
  * Concentration changes on 67 pairs and modelled L2 misses on 30, but DRAM bytes on none, and no
    endpoint difference changes the USO delta.
* [R] A7 axis table. The stagger mapping selects the axis that loses equivalence in OFF mode:
  mapping 0 (M) gives unequal rows on 25/25, and mapping 1 (N) gives unequal columns on 59/66. The
  inactive rows show none, and USO1 is clean on both axes.
* [D] The A6b primary (stock vs zero) is a tie by construction, CI [0,0]. It is reported as such,
  never as a win or loss. Timing is still approved in principle, because Origami prices the USO
  edge on MI300X at 0. Measuring the ON/OFF delta gives the price of determinism and tests whether
  0 is an adequate graph weight. The freeze must declare before timing:
  1. median and IQR of the per-UID log ratio, with a bootstrap CI on the median |log ratio|, for
     the active and inactive strata;
  2. resolved fractions at one and two floors, with Wilson CIs, by sign;
  3. a missed-signal contrast, active minus inactive median |log ratio|, with a stratified
     bootstrap CI. A positive lower bound means a K-start time effect that the zero price misses,
     and makes a CDNA K-start price the next edge;
  4. inactive specificity of at least 15/20;
  5. descriptive breakdowns by mapping axis and L2 label.

  I also recommended timing all 111, since a measured delta does not need a price.
* [H] The phase-5 MI300X answer for item A is now a graph-weight question about USO's time price,
  not a model-preference question.

## 2026-12-16 23:26 PST - T16: both freezes approved (demand MI300X; splitx L gfx1201)

* [D] `APPROVED freeze 9ceb4d149623dfa6dbadf05515bdb44d078d9269`, issued 2026-12-17T07:26:57Z
  (demand A8b, MI300X).
  * It covers timing of 109 priced pairs: 89 active and 20 inactive.
  * [V] Since `0c1bce8daa9`, the forecasts (`b140239b...`), panel and acquisition code are unchanged.
    The amendment adds only the A8b descriptive outputs (T14 items 1-5) and the mapping-axis edges.
  * The 2 stock-refused UIDs stay untimed, because the registered driver excludes refusals. They are
    reported as model failures in the planned 111.
  * Reviewer R19 item 22 (different kernels and sizes, 39x median 2MNK) is a reporting condition:
    group floors and resolved fractions, and a non-causal reading of item 3.
* [D] `APPROVED freeze af105a91dcc9dc9aa3bb5818fb4004ab7e7aa6ff`, issued 2026-12-17T07:27:52Z
  (splitx L). It covers **gfx1201 timing only**: 33 problems on 29 UIDs and 26 bodies.
  * [V] Inference as in B1 (seed 5105, 10,000 samples, sensitivities: floor, text and environment).
    Arches are never pooled. The primary stays `gfx942.overall.uid.all-minus-zero`.
  * The 4 pending, the 6 refused, the deadline 09:30 UTC and the late-tranche rule are all frozen.
  * gfx942 timing needs freeze P.
* [R] Frozen median predictions (percent, negative is faster). Stock ties everywhere
  (`dp_gsu_unmodeled`).

| Track | Problems | fixup | all | P3 | rounds |
|---|---:|---:|---:|---:|---:|
| gfx1201 | 33 | +16.94 | +9.49 | +4.12 | -12.50 |
| gfx942 (17 available) | 17 | +22.33 | +20.95 | -1.11 | 0 |

* [H] On gfx1201, "all" and "rounds" predict opposite signs, so the timing discriminates them. On
  gfx942, "all" predicts that the split is mostly slower outside the underfilled stratum.

## 2026-12-16 23:48 PST - T17: demand MI300X result checked; splitx L acquisition and gate P

### T17.0 codex-demand A8b result (raw `3e821ca664a`, scores `22434c1bc11`) [V, R, D]

* [V] Receipts in `graph/origami/demand/measure.json` (SHA-256 `70d63671967a5818...`, as named in
  the score receipt):
  * 109 attempts, one per UID, all `complete` with rc 0, no retries.
  * Every receipt carries exactly `APPROVED freeze 9ceb4d14962...` with
    `issued 2026-12-17T07:26:57Z`. The earliest approval check is 07:29:53.73Z (workstation).
  * The earliest remote start is 07:29:02.06Z. With that attempt's bracketed lag (the range over
    all attempts is 51.4-52.4 s), it is 07:29:54.28Z on the workstation clock, after the approval.
    *Per R49 #40 (T45): that conversion is illustrative only. The order rests on the
    workstation-recorded approval checks (earliest 07:29:53.73Z, after the 07:26:57Z issue).*
* [V] I recomputed from the score rows without their code:
  * The log ratio is the log of the median of the 10 block ratios on all 109 rows (0 mismatches).
  * Median |log ratio| is .005192 (active) and .001986 (inactive), a gap of +.003207.
  * My own stratified bootstrap (different seed, 20,000 draws) gives [.001007, .004897]. The
    frozen evaluator gives [.000966, .004897].
  * Resolved counts are identical. Above 1 floor: 10/89 (6 faster, 4 slower). Above 2 floors:
    3/89 (1 faster, 2 slower). Inactive: 0/20 (largest |delta|/floor .504).
* [R] Graph result for the USO 0->1 edge on MI300X. The panel is FP16 with N=2048 on 101/109 and K
  from 32 to 19536 (55 distinct values; only 8/109 have K=2048). This was corrected in T19.0.
  * Primary, stock vs zero: tie by construction (0 [0,0]). stock = ext = ext+demand = zero on
    all 109 priced UIDs, so there is no demand increment to measure.
  * The time price of determinism is near zero at the median: the active median log ratio is
    -.0006, with IQR .010.
  * The tail is real. +14.30% at 2048x2048x2048 (floor .99%) and +11.41% at 1536x2048x2048 (floor
    3.25%). The other resolved changes are at most 3.3%, and the six faster ones are all under 2%.
  * The missed signal has a positive lower bound: the active stratum shows excess variation that a
    zero weight misses. It does not identify a K-start mechanism (corrected in T19.0). It is
    non-causal, because the strata differ in kernels and size (median work 39x, floors 1.98% vs
    1.40%).
* [D] Item A for phase 5:
  * The demand term is not supported on MI300X: the probe is null, the constants are null, and the
    forecasts are all zero.
  * The graph weight for USO1 on gfx942 stays 0 at the median, with a recorded tail (2/89 above
    10%) and the bitwise result from T14.
  * The next edge is a CDNA K-start (StaggerU) price. Its constants come only from specs or a
    registered, disjoint microprobe. They are never fitted on evaluation data, legacy or new
    (corrected in T19.0).
  * There is no library change, so no handoff.

### T17.1 codex-splitx L acquisition (`d04d7e9ee1e`) and gate P (`4fdb3c77844`) [R, V, D]

* [V] L ran from 07:30:16Z to 07:39:12Z, after the T16 approval (07:27:52Z) and the permit
  `bf8dca063d4`.
  * 34 bracketed attempts: one empty prelaunch busy and 33 dispatched. No case was repeated.
  * Four idle refusals stay unscored, and the 6 earlier refusals stay in the denominator.
  * Complete: 29/35 problems, 26/31 UIDs, 25/28 bodies.
* [R] Reviewer R22 replay (not yet the official score):
  * All 26 resolved signs are slower. "all" gets 17/26 signs and 2/25 magnitudes.
  * UID loss gap is -.0691 [-.1243, +.0770], rank .448. There is no resolved local win.
  * I will record the official numbers from `splitx.score --track L`.
* [V] Gate P finished in time: four scheduled passes, 07:42:04Z-07:42:21Z, before the 09:30 cutoff.
  * 21/25 primary UIDs are eligible: under 4/4, near 12/12, full 5/9; bare 12/13, scheduled 9/12.
  * The four B4 status-3 refusals stay in the planned denominator.
* [D] Freeze P comes next. Its requirements:
  * The four newly admitted problems get prices from the frozen L forecast code, with no refit.
  * The 17 existing gfx942 prices must stay byte-identical (reviewer item 21).
  * The primary stays `gfx942.overall.uid.all-minus-zero` over the 21 eligible, with the 4
    refusals reported in the planned 25.
  * No gfx942 timing without its own `APPROVED freeze <full sha>` and `issued` line.

## 2026-12-16 23:56 PST - T18: splitx freeze P approved after an independent replay; official L score

### T18.0 Freeze P (`83247f9094f`) [V, D]

* [D] `APPROVED freeze 83247f9094f731d62d6a3e2ec4dc44195244d88a`, issued 2026-12-17T07:56:26Z.
  * It covers gfx942 timing of the 21 gate-eligible cases only (12 bare, 9 scheduled), each in the
    lane its gate passed in.
  * Conditions, as frozen: permit first; one attempt; no lane swap or replacement; late starts
    separate under the 09:30 UTC rule; launch identity from the serialized mapping and the packet;
    frozen scorer only.
* [V] Code. From the model pin `382475790f9` to `83247f9094f`, only `tools/splitx/check.py` and its
  test changed, and no forecasting module imports `check.py`.
  * `forecast.document` enforces the rest in code:
    * the model pin must equal L's;
    * L's pending list must equal the additions;
    * it refuses to reprice an existing forecast;
    * every non-varying field must equal L's ("rule drift").
* [V] Forecasts. All 50 L forecasts and all 6 refusals are byte-identical. The 4 additions are
  exactly L's 4 pending IDs. Support is 21/25 (under 4/4, near 12/12, full 5/9), with the 4 status-3
  refusals in the planned 25.
* [V] Independent replay. I built stock `e10dc962140` and native `371a329f7b6` with
  `tools/graph_origami/build.sh` into my own directories; the git trees in `trees` match.
  * I ran `forecast.document` at gate pin `4fdb3c77844` from a detached, no-checkout copy of
    `83247f9094f` (the pins must be ancestors of HEAD).
  * Result: **54/54 forecasts are byte-identical.** Every other field matches except the two
    binding .so SHA-256 values (`native`, `stock`), which come from different build directories.
  * The admission screen (ledger 4 admit plus the reviewer's history tool, both pinned) passed in
    the replay.
  * The four new "all" prices are +18.98%, +20.85%, +16.20% and +63.56%. "rounds" gives 0 on three
    and -50% on the underfilled one.
  * Procedure, for reuse: the stock binding is found through `$HOME/pt-data/codex-splitx`, so I
    pointed HOME at a directory that links to my own stock build. I added PYTHONUSERBASE for
    msgpack. The temporary worktree was removed afterwards.

### T18.1 splitx official L score (`86ce461e8e5`, gfx1201, descriptive) [R]

* No resolved speedup. All 26 direction-resolved problems (of 29) got slower, including 4/5
  underfilled.
* The median split over clamp was **+34.38%**. "all" predicted +9.49% and "rounds" -12.50%.
  "rounds" misses every resolved direction.
* B1 median absolute log error (zero vs all), with the paired 95% CI on all-minus-zero:

| unit | n | zero | all | gap [CI] | rho (all) | sign / magnitude mass (all) |
|---|---:|---:|---:|---|---:|---:|
| UID | 26 | .29993 | .23087 | -.06906 [-.12431, +.07700] | .448 | 14/23, 1/22 |
| problem | 29 | .29550 | .20963 | -.08587 [-.13412, +.05868] | .496 | 17/26, 2/25 |
| body | 25 | .29550 | .25211 | -.04339 [-.11894, +.07649] | .445 | 14/22, 1/21 |

* Both magnitude hits are on one kernel (index 4157, floors 33.7 and 23.4 pp). The median floor is
  2.53 pp.
* Fixup beats zero per problem (CI [-.20457, -.00235]), but its UID interval crosses zero.
  Exploratory only.
* [D] The gfx1201 result is inconclusive for the model: "all" has the lower point error, but every
  CI crosses zero. The split is a slowdown on this BF16 panel. The STRUCT underfilled benefit did not recur. There is no recovery or
  handoff. It matches reviewer R22.

## 2026-12-17 00:02 PST - T19: orchestrator 23:54 (codex-kstart is a target); reviewer R26 items 23-25

### T19.0 Reviewer R26 item 23: T17.0 corrected in place [R, D]

Three statements in T17.0 were wrong or too strong. Each is now marked "corrected in T19.0".
1. It is **not a 2048-K panel.** N=2048 on 101/109, and K runs from 32 to 19536 (55 distinct
   values). Only 8/109 have K=2048, including both tails (+14.30% at 2048x2048x2048 and +11.41% at
   1536x2048x2048, M x N x K). I checked this from the score rows.
2. The positive missed-signal CI identifies **excess variation** in the active stratum that the
   zero weight misses. It does not identify a K-start mechanism.
3. A K-start price may take constants **only from specs or a registered, disjoint microprobe**. It
   is never fitted on evaluation data, legacy or new.

My T18 steering file for demand had the third error ("fitted on a new kernel-disjoint MI300X
panel"). demand was already DONE, and the kstart steering (T19.1) states the rule correctly.

### T19.1 Orchestrator 23:54: codex-kstart [D]

* The orchestrator merged demand, origami-ext and review-5 (`3e83152e5f5`), and I merged it
  (`c68b47d9521`). It also launched pt-codex-kstart (specs/codex-kstart.md): a CDNA K-start price
  from a matched, disjoint microprobe, then a new prospective panel.
* I wrote kstart's steering file, T0 at 08:01:45Z. It covers:
  * the approval protocol (full SHA plus issued UTC, steps probe, acquisition, constants, panel
    and freeze, nothing on silence);
  * the probe conditions from reviewer R26 item 24:
    * matched work and kernels;
    * effective-start and no-change controls;
    * the mapping axis as a declared factor;
    * a signed transfer law and a null rule;
    * declared floors, noise and repeat logic;
    * no sign, threshold or regime taken from A;
    * launch identity from the mapping and the packet;
  * disjointness from reviewer R26 item 25: all 111 A and all 60 B registrations including
    refusals, aliases and historical sets. The registration is the exposure set.
* Completion now needs four targets: demand (DONE), splitx, kstart and the reviewer.

## 2026-12-17 00:05 PST - T20: exposure ledger 5 (phase-5 registrations, aliases, kernel bodies) [V, D]

* [D] For kstart's admission (reviewer R26 item 25), `tools/steer5/exposure_ledger.py` now builds
  schema 5, `graph/steer5/exposure-ledger.json`, SHA-256
  `c54c647960987de8ee4b6756f6de14ab10080c617820358c22711e86e1739438`. It was built from base
  `3e83152e5f5`, ext `14ccb8ecc1a` and split `5ecb01fd1f7`, and a rebuild is byte-identical.
* Everything in ledger 4 stays hard. Phase-5 registrations are added as hard keys **as registered**
  (the registration is the exposure set, not the survivors):
  * demand A6: `graph/origami/demand/panel.json` on base, SHA-256-pinned (`36b76b69...`).
    * All 111 rows, including the two unpriced `0uR2vpka0mDN` and `0uR2vpkbX4pN`.
    * Every declared alias: 191 UIDs and their symbols. Each row's (uid, index, symbol) must be
      among its kernel's declared aliases.
    * All 111 kernel bodies.
  * splitx B1: `graph/splitx/plan.json` at `5ecb01fd1f7`, SHA-256-pinned (`b730e78f...`) and
    required to be unchanged at the tip of origin/pt/codex-splitx.
    * All 60 rows, including the refusals: 56 UIDs and 53 bodies.
    * gfx1201 indices.
  * Each row's problem and macro keys must match its cell, or the build dies.
* [D] There is a new key kind, `body`: the SHA-256 of the kernel symbol's .text bytes, extracted
  as `tools/codex_review_library.py:bodies` does (demand and splitx `abi.text_sha256`).
  * `admit` now requires `body`.
  * A matching body is a hard hit. This catches aliases under a new UID or symbol.
  * B declares no alias list, so B aliases are caught by body only. The reviewer's
    `tools/codex_review_kstart6.py --keys` covers release-table aliases.
* [V] Hard counts went from ledger 4 to ledger 5 as follows:

| key | ledger 4 | ledger 5 | added | made up of |
|---|---:|---:|---:|---|
| uid | 232 | 479 | 247 | 191 A aliases + 56 B |
| symbol | 282 | 457 | 175 | 119 A + 56 B |
| problem | 437 | 608 | 171 | 111 + 60 |
| index | 97 | 128 | 31 | B gfx1201 |
| body | (new) | 164 | 164 | 111 + 53 |

  There was no overlap with ledger 4, consistent with the clean phase-5 admissions.
* [V] `lookup` on the registered candidate files now gives VIOLATION on every row: B gfx942 25/25,
  B gfx1201 35/35, A 111/111.
* [V] Tests: 8/8 pass. The new test covers an A row, the unpriced UID, a declared alias that is not
  a row, an alias symbol, A and B problems, a B gfx942 UID, a B gfx1201 index and symbol, and A
  and B bodies under a new identity. `admit` without `body`, or with a malformed one, fails.
  The default fixture moved to an unexposed macro (`gfx942|f16|160|224|64`), because 256x128x64
  f16 is now exposed.
* Scope is unchanged: `admit` is an exclusion screen, not an authentication of identities against
  a device table.

## 2026-12-17 00:07 PST - T21: splitx B15/B16 transport refusal approved; kstart ledger handoff; reviewer R27

### T21.0 splitx B15/B16 [V, D]

* [R] The first P bare launch was index 42, `gfx942-809892f51f2e`, under stratum, attempt 0.
  * On the compute clock it ran from 07:57:27Z to 07:57:31Z: begin, launch, end, rc 0, complete.
  * Then the transport exited 255 with empty output, and the receipt has no `clock_brackets`.
  * Receipt bytes: `6fe2a9973a1:graph/splitx/primary/interrupted/`. Attempt digest:
    `4c22540fd8ae...`.
* [D] `APPROVED quarantine 00b833e26a79c720229b160390c54b5837e46769`, issued 2026-12-17T08:07:07Z.
  * The attempt is an irrevocable transport refusal with a null outcome, kept in the planned 25.
    There is no retry, no reconstructed bracket, no slot use and no repricing.
  * This is what the frozen rule (one attempt, no replacement) implies for an attempt that cannot
    be validated. It matches reviewer R27 item 26.
  * Overlay B16 (`tools/splitx/primary.py`) is a reader only. It reclassifies exactly that digest,
    and every other ID goes through the original validate_pair, validate_clock and gates. Scoring
    uses the unchanged `score.py` functions.
  * The 11 never-attempted bare cases continue in order with the original lock, command and
    permit. The pending scheduled job is not resubmitted.
  * If another bracket is lost, it gets the same disposition, bound by exact digest. The overlay
    amendment may change only the digest list and must be published before scoring.
  * Support is now at most 20/25 overall and 3/4 under.

### T21.1 kstart [D]

* T1 (08:05Z) gave kstart the ledger 5 pin (`6f4c58062bb`, `c54c6479...`), the admit command, the
  `body` definition and the reviewer's release-table alias tool.
* [V] The reviewer's `codex_review_history6.py --steering 6f4c58062bb` reports 0 missing keys on
  both arches. I ran it from an untracked extract, then deleted the extract.
* kstart's state at `f0eac465d35`: BUILD. The probe has matched spread and one-start controls on the
  same MI300X bodies. The probe approval request will follow ledger 5 admission.

### T21.2 Reviewer R27

* Item 23 (T17.0 K scope): fixed in T19.0 at `14406007961`.
* Items 24 and 25 (kstart preflight): in kstart's T0, with ledger 5 for item 25.
* Item 26 (B15): decided in T21.0, as the reviewer framed it.

## 2026-12-17 00:08 PST - T22: reviewer R28 item 27, identity determines body and macro [R, V]

* [R] The reviewer showed that `admit` at `6f4c58062bb` accepted the same build, arch, index, UID
  and symbol twice with two different bodies, or with two different macros. That is an internal
  contradiction even for an exclusion screen.
* [V] Fix (`crosswalk`): within each (arch, build), each identity key (index, UID, symbol) now
  determines one `body` and one `macro`. The inverse is not enforced, because real aliases share
  a body and different kernels can share a macro.
* [V] Tests: 9/9 pass. The new test covers:
  * the reviewer's two counterexamples, which now fail with "an identity determines one ...";
  * the positive repeated-identity control (same facts on two problems), which passes;
  * the alias control (two identities with the same body and macro), which passes.
* The ledger bytes are unchanged (`c54c6479...`); only the tool changed. kstart must use the tool
  at this commit.

## 2026-12-17 00:13 PST - T23: kstart K1 probe design approved [V, D]

* [D] `APPROVED probe 0330df99ac398b5870c4d3315de698b911578586`, issued 2026-12-17T08:13:11Z.
  * It covers the design only. Timing needs its own `APPROVED acquisition` on the tested driver.
* [R] Design (`notes/codex-kstart.md` K1):
  * Eight BF16 TN incumbents from the B1 gfx942 release (scoped Equality, static GSU1), selected
    in SHA-256 order, one body per macro family.
  * Four roles on the same body, grid, shape and buffers, on both mapping axes:
    * S: OFF spread with the axis mapping;
    * A: USO1;
    * C: S with count 1, same shift and driver;
    * R: the A packet replayed in the control slot.
  * Contrasts: u = log(A/S), v = log(R/C) (the null), d = u - v, and r = d - log(ext_A/ext_S).
  * Floors: max(1%, block SD, mirror ratio). Resolved means beyond one floor with at least 10/12
    blocks agreeing.
  * Law: ext_cycles exp(-rate_axis Q), where Q is the full-loop fraction times one minus the sum
    of p_j^2. rate_axis = median over UIDs of median_block(r)/Q_S.
  * Admission: a 95% CI by UID resampling that excludes 0, at least 6/8 UIDs resolved the same way
    on u, d and r, none opposite, and no resolved v. Otherwise null.
  * 12 mirrored blocks, one attempt per UID, refusals kept, no repeats.
* [V] Checks:
  * `probe.json` SHA-256 is `dcfcd5db...`.
  * My own ledger 5 admit of the 8 candidates is clean (0 hits of any tier). The build is
    `20170ea1...`, the B1 gfx942 release.
  * Every spread arm has 2, 4, 8 or 16 actual starts on both axes, and C and A have one. This
    meets reviewer R28's condition.
  * The work ratio across roles is 1 by construction, and no A number enters the design.
* [D] Conditions:
  * Report every UID unfiltered, including the bitwise validations. A failed validation is a
    refusal, which nulls both axes.
  * The constant's regime is BF16 TN, static GSU1, gfx942 scoped Equality. Transfer or
    non-transfer must be declared at panel registration.
  * The probe's UIDs, aliases, bodies, macro families and problems are excluded from the panel.
  * The Origami term stays behind a default-off switch, with no selector.

## 2026-12-17 00:15 PST - T24: splitx bare lane acquired; conditional scheduled reallocation [V, D]

* [V] B18 (`d9b517295fb`): the 11 remaining bare attempts ran 08:08:21Z-08:11:07Z (workstation),
  after the T21.0 quarantine approval at 08:07:07Z.
  * All passed validate, idle and trace checks. No repeats.
  * Index 42 stays a refusal, so bare support is at most 11/13.
* [D] `APPROVED reallocation d9b517295fbc6533ca48d8c51c3341aeb45a6b24`, issued 2026-12-17T08:15:44Z.
  It applies only if the 07:57:44 scheduled request is terminal **and** the scheduled directory
  has zero files (no attempt). Then:
  * one new allocation for the nine never-attempted cases, with identical permit, resources,
    collector, lock, clock exchanges and transport;
  * one attempt each;
  * a stop after a second pre-begin failure;
  * ~~the frozen 09:30Z late-tranche rule unchanged~~ (withdrawn in T25.0: that deadline governed
    only the untimed gate start).

  This is not a retry, because no scheduled case has an attempt.

## 2026-12-17 00:19 PST - T25: deadline scope corrected (reviewer R29); kstart acquisition approved

### T25.0 Reviewer R29: the B7 deadline was untimed [R, D]

* T24 (and splitx T15) wrongly applied B7's 09:30Z late-tranche rule to timed starts. B7 fixes
  the deadline for the start of the **untimed** gate acquisition
  (`382475790f9:notes/codex-splitx.md:516`), which was met at 07:42:04Z.
* The frozen timed frame has no start deadline, and steering does not add one retroactively.
  splitx T16 (08:19:00Z) withdraws the bullet.
* The nine scheduled timings enter the primary under the frozen P rules whenever they start.
  Cases never acquired stay in the planned 25 as not acquired, with the reason. The rest of the
  conditional reallocation is unchanged.

### T25.1 kstart K2 acquisition [V, D]

* [D] `APPROVED acquisition 6607b168161caf96bf9c3833f327dadba30424c6`, issued 2026-12-17T08:19:39Z.
  It covers timing of the eight K1 cases on the bare MI300X lane only.
* [V] Code:
  * Only the driver, worker and tests changed since the design pin.
  * `worker.authorize` needs unique approval lines with their issued lines, in order (probe before
    acquisition), checked after issuance.
  * `revision_time` requires each pin to predate its approval.
  * Clock exchanges bracket both boundaries of every attempt.
  * kstart declares that no constant transfers beyond BF16 TN, static GSU1, gfx942 and release
    `20170ea1...`.
* [D] Conditions:
  * The single-case first window is that case's only attempt. Continuation depends on integration,
    never on timing values. Any integration failure stops the run until steering.
  * Raw evidence is published before reduction.
  * Constants need their own approval.

## 2026-12-17 00:23 PST - T26: kstart probe receipts checked; splitx B19 alias disclosure (ledger limitation) [V, R, D]

* [V] kstart raw (`4e96cf4b690:graph/origami/kstart/probe-raw.json`):
  * 8 attempts, one per K1 case, all complete with rc 0.
  * The first workstation opening exchange is 08:20:35.97Z, 57 s after the 08:19:39Z acquisition
    approval. Device starts are also past it on the device clock (bracketed lag 52.1-52.6 s).
    *Per R49 #40 (T45): that device-clock comparison crosses clocks and is not evidence. The
    workstation opening exchange decides.*
  * The integration case (index 66) ran first, then the other seven, with no repeats.
* [R] splitx B19 (`7947f1040f6`): an older local selection-check timing exists behind an alias.
  * It is BF16 TN 16x1216x512 at gfx1201 index 4034, a stagger-conversion edit, recorded in
    `graph/codex/measurements.csv` and the derived bench CSV with an index but no UID.
  * In the B1 release, index 4034 shares symbol and body with 4119. That body appears on two
    measured near cases, and the macro `gfx1201|bf16|64|16|128` covers four measured cases on
    three UIDs.
  * Ledger 4 held 4034 only as a soft gfx1201 index key, which cannot reach an alias at another
    index.
* [D] Consequences:
  * The gfx1201 L result is not fully kernel-disjoint from earlier measurements. The frozen
    scores stand, and splitx adds a separate, explicitly post-hoc sensitivity that excludes the
    affected macro. The verdict carries this caveat.
  * The gfx942 primary has no such collision.
  * Ledger limitation, recorded as a fact: index-only historical keys need a join to the
    release's UID, symbol and body tables before exclusion. I cannot do that join without the
    release images.
  * kstart T5 requires the join, plus exclusion by body and macro, for its panel admission.

## 2026-12-17 00:27 PST - T27: kstart constants approved (null); panel endpoints to freeze [V, R, D]

* [D] `APPROVED constants a52657ebc6dbdb7f070ecc067525eeb8d4a65996`, issued 2026-12-17T08:26:40Z.
  rate_M = rate_N = null, so ext+kstart = ext exactly.
* [V] `tools/kstart/identify.py` is a driver. It verifies the acquisition and calls the unchanged
  K1 `contrast.py` (`contrast`, `identify`); no estimator file changed since `0330df99ac3`.
* [R] Results in `graph/origami/kstart/constants.json` (SHA-256 `5c84a3a1...`):
  * No UID resolves on u, d or r on either axis (0/8 concordant), and no sham resolves.
  * |u| is at most about 1% on 7/8 UIDs. Index 64 (640^3) reads about -13% against floors of
    31-35%.
  * The signed rate is the median of r/Q over UIDs:

| axis | median r/Q | 95% CI | outcome |
|---|---:|---|---|
| M | -.0087 | [-.0383, +.0122] | CI contains 0: null |
| N | -.0130 | [-.0367, -.0016] | CI excludes 0, but 0/8 jointly resolved (6 needed): null by rule |

  * Bitwise: USO1 and the one-start control are clean on both duplicate axes for all 8 BF16 UIDs.
    The incumbent's original OFF fails duplicate-axis equality on 4/8 (100, 29, 58, 120). An
    experimental S mapping on either axis differs on 5/8; index 31 is clean on its original M and
    differs only under N (distinction added per reviewer R33 item 30). This replicates T14's FP16
    fact on BF16, for the tested inputs only.
* [D] Graph edge (probe level): K-start spread on MI300X BF16 TN, static GSU1 has no identified
  price on 8 matched bodies. This is not proof that K-start is free, and A's tails remain
  unexplained.
  * Corrected per reviewer R33 item 30: this was **not** a test at a common 1-2% floor. The
    active (u) floors, in 100 x log units, range 1.301-35.479 (median 2.294; 6/16 at or below 2).
    The adjusted (d, r) floors range 1.301-62.222 (median 3.039; 2/16 at or below 2).
* [D] kstart's registered kernel-disjoint panel still follows. With null constants, ext+kstart
  equals ext by construction. Only that is forced: whether stock, ext and zero also tie must be
  read from the priced endpoints (corrected per reviewer R34 item 31). I asked for these
  descriptive endpoints to be frozen:
  * the USO1/OFF log-ratio distribution and resolved fractions;
  * a tail rate P(|delta| > 10%) with a Wilson CI, as a replication check of A's 2/89;
  * USO1 bitwise equivalence;
  * effective-start versus one-start controls with matched work.

  The panel stays in the declared no-transfer regime (BF16 TN, static GSU1, gfx942, release
  `20170ea1...`), with the release join for index-only keys and the probe excluded.

## 2026-12-17 00:34 PST - T28: kstart K5 panel approved for untimed gates; reviewer R33 item 30 [V, R, D]

* [R] Reviewer R33 item 30: T27 conflated the 1% floor minimum with the measured resolution, and
  did not separate original-OFF failures (4/8) from experimental S-driver differences (5/8). I
  corrected T27 in place and verified the floor ranges from `constants.json`.
* [D] `APPROVED panel a2e253e85ea02c9543be480745e585ba735ebb71`, issued 2026-12-17T08:34:01Z, for
  untimed gates only: 19 cases, 10 bare and 9 scheduled.
* [V] Checks:
  * `panel.json` SHA-256 is `f90742a1...`.
  * My ledger 5 admit is 19/19 clean (no tier), on release `20170ea1...`.
  * No overlap with the K1 probe on UID (aliases included), symbol, body, macro or problem.
  * 19 bodies, 19 problems, 11 macros, all BF16 GSU1, each with 2, 4 or 8 actual starts.
  * The constants are bound to the null K4 (`a52657ebc6d`).
* [R] Design: each UID carries its own matched sham (R vs C), with the same body, work and
  buffers as the active comparison (original driver vs USO1).
  * Frozen endpoints: u, v and d distributions; resolved fractions at one and two floors (planned
    and complete denominators); the tail rate |exp(u)-1| > .10 with a Wilson CI against A's 2/89
    (descriptive); bitwise USO1 and original-OFF results per UID; four-arm errors against zero.
  * With null constants, only ext+kstart = ext is forced. ext still models stagger
    (`gemm_extensions.cpp:217-246`), so any wider tie must be shown from the frozen priced
    endpoints, not assumed (corrected per reviewer R34 item 31).
  * Reviewer R31 item 29 (numeric launch UID) is fixed in `admission.py:preflight` and closed by
    the reviewer.

## 2026-12-17 00:38 PST - T29: reviewer R34 item 31, only ext+kstart = ext is forced [R]

* T27 and T28 said the kstart panel's four arms tie by construction once the constants are null.
  Only ext+kstart = ext is forced. ext still prices stagger (`gemm_extensions.cpp:217-246`), and
  stock can differ.
* Both entries are corrected in place. kstart T9 asks for any wider tie to be shown from the
  frozen priced endpoints. No protocol change.
* The demand A result (stock = ext = ext+demand = zero = 0) was a measured property of its 109
  priced endpoints, not a consequence of constants, so it stands.

## 2026-12-17 00:56 PST - T30: queue deadline for kstart's scheduled untimed gates [D]

* kstart's K5 execution rule hands the decision to steering if the scheduled allocation is still
  pending after 20 minutes. At 08:54:54Z it had been pending for 20m23s (PENDING (Priority); 13
  pending and 2 running in the partition), with zero scheduled files.
* [D] kstart T10, issued 08:56:17Z before any scheduled outcome exists:
  * The 9 scheduled untimed gates must start by 2026-12-17T10:00:00Z.
  * If they have not started by then, kstart cancels its own request and records the 9 as not
    acquired (scheduler resources), inside the planned 19. It then freezes and times only the 10
    bare-gated cases.
  * No reallocation, lane change or substitution. A start after the deadline is not admitted.
* T10a: nothing is declared before 10:00Z. The combined raw gates are published only once the
  lane resolves. Until then, only CPU-side preparation from the published bare gates.
* This is not the retroactive change reviewer R29 rejected:
  * kstart's scheduled lane is untimed gates under a panel approval, with no freeze yet, and its
    frame refers the queue decision to steering.
  * splitx P's scheduled lane is timed under the T13 freeze, which has no start deadline. That
    lane keeps waiting, with only the T15 conditional reallocation.
* Consequence, fixed in advance: under kstart's frozen full-coverage and planned-denominator
  rules, a 10/19 panel cannot show evidence for an extension. K4 already forces
  ext+kstart = ext, so the incremental result does not depend on the 9.
  * Corrected per reviewer R36 #32 (T31): the descriptive endpoints do depend on the 9. These
    are the u, v and d distributions, the resolved fractions, the tail rate, USO1 bitwise
    coverage and the stock/ext errors against zero. A 10/19 panel reports them over the
    planned 19.

## 2026-12-17 01:02 PST - T31: reviewer R36 #32, the cutoff's event, clock and unit fixed before 10:00Z [R, D]

*Times corrected per reviewer R37 #33. The heading and the T10b time were typed estimates (01:04 PST and
09:04Z). They are now the T10b header time (09:02:13Z) and this entry's commit time (71bd93ff9c0, 09:02:29Z).*

* [R] R36 #32: T30/T10 left "start" ambiguous. It could mean the scheduler allocation, the first
  workstation exchange, or all nine cases, and the device clock lags by about 52 s. T30 also
  overstated what does not depend on the 9.
* [D] kstart T10b, written 09:02:13Z (its header), before 10:00Z and before any scheduled outcome:
  * Unit: the one allocation for all nine.
  * Event: the first scheduled case's opening clock exchange (left bracket of `begin.opening`).
  * Clock: workstation UTC. Slurm times are recorded but do not decide.
  * In time (<= 10:00:00Z): all nine run in that allocation under the existing one-attempt rules.
  * Otherwise:
    * cancel that job only;
    * publish terminal/zero-attempt proof: squeue/sacct before and after, with workstation
      brackets, a terminal state with no start, and zero receipt files;
    * count the 9 as not acquired within the planned 19.
  * Late or partial records are quarantined: published verbatim, never gates, prices or
    timings, and no resubmission.
* T30 corrected in place. splitx P still has no timed deadline (R29, R36).

## 2026-12-17 01:07 PST - T32: kstart's scheduled transport was lost before any exchange; the lane stops now [V, D]

*Times corrected per reviewer R37 #33. The heading (01:10 PST) and the check time (09:10Z) were typed estimates.
This entry was committed at 09:07:34Z (3d4113527cd). The read-only process check ran at 09:06:18Z, computed from the
listing's process start time plus elapsed time. kstart T11's header (09:07:11Z) is when T11 was written. My check is
supporting context only. The transport-stop evidence is kstart's own bracketed record.*

* [V] kstart reported (K6b, e3a684d261e) that no local dispatch client was visible after its
  session rollover at 08:58:09Z, while the 08:34:31Z job was still PENDING (Resources) with zero
  files. I checked the workstation process table myself, read-only, at 09:06:18Z:
  * kstart's runner holds only its new session;
  * there is no kstart dispatch or transport process.
  With no client, the request can never produce a `begin.opening` exchange, so an allocation
  would be an allocation without an exchange.
* [D] kstart T11, outcome-independent (zero scheduled files, no exchange ever):
  * kstart's own frame applies (stop on transport/integration errors; no repeats or
    replacements).
  * Record the evidence, then cancel that one job.
  * The nine are not acquired (transport lost before the first exchange), within the planned 19.
  * No resubmission. The lane would compete with splitx's primary P timing on the same MI300X
    partition, and the only fixed result (ext+kstart = ext) does not depend on the nine.
  * Then: combined raw gates (10 bare byte-identical plus 9 not-acquired records with proof),
    four-endpoint freeze over the 10, and my replay before `APPROVED freeze`.
  * T10b no longer applies.
* [V] splitx: the same read-only listing shows a new scheduled transport, started at 09:04:23Z
  under a folder labeled for T15. That suggests splitx is using the T15 one identical
  allocation. This is to be checked when splitx publishes:
  * the original job's terminal state, and how it became terminal;
  * zero files;
  * a single identical request.

## 2026-12-17 01:10 PST - T33: splitx B24 accepted as the single T15 reallocation [V]

*Heading time corrected per reviewer R37 #33. It was a typed estimate (01:15 PST); the entry was committed at
09:10:37Z (684ccb0d44d). The read-only check of splitx's transport ran at 09:10:07Z (computed from the listing).*

* [V] `45eb9e4e1f3:graph/splitx/primary/reallocation.json` satisfies T15:
  * The original 07:57:44Z request was FAILED 1:0, started 08:59:27Z and ended 08:59:28Z
    (scheduler UTC).
  * Zero entries and no active request at 09:04:26Z.
  * One identical request (same srun command, permit and nine IDs in plan order) at 09:04:28Z,
    still pending at 09:04:59Z.
  * It is a pre-begin failure with no outcome information.
* [hypothesis] The original job looks like an orphaned request. srun stays pending once its
  non-interactive ssh client is gone, then fails within a second of allocation. kstart's
  request is in the same state (T32).
  * splitx's new transport runs under the tmux server, not its Codex session (I checked
    read-only), so a rollover cannot orphan it.
* Unchanged: no timed deadline on P, and no further submission. A second pre-begin failure
  comes back to steering. Next check: every P opening after the 07:56:26Z freeze approval, then
  a replay of `splitx.check --track P`.

## 2026-12-17 01:11 PST - T34: reviewer R37 #33, steering times must come from records [R]

* [R] R37 #33 is correct. T31 and T32 carried typed estimates: 09:04Z and 09:10Z, against
  commits at 09:02:29Z and 09:07:34Z. T33's heading was also an estimate.
* Fixed in place, with a note on each entry:
  * T31 now gives the T10b header time, 09:02:13Z.
  * T32 now gives the computed check time, 09:06:18Z.
  * T33 now gives its commit and check times, 09:10:37Z and 09:10:07Z.
* Appended corrections to the target files: kstart T11a, splitx T17a.
* No approval was reconstructed and no protocol changed.
* Rule from here on:
  * Every heading and every stated time is computed when written, with `date`, or taken from
    a record (commit, header, listing).
  * My checks are context. A target's own bracketed receipts are the evidence.

## 2026-12-17 01:18 PST - T35: kstart K6c verified (10 bare gates unchanged; 9 not acquired with proof) [V]

* [V] My replay ran in a detached checkout on my own base Origami build (3e83152e5f5 trees),
  with copies of the hash-pinned release inputs and keys.
  * `kstart.gates cd0366ab542` reproduces `panel.json` (f90742a1...) and the combined
    `gate-raw.json` (83174f60...).
  * The 10 bare attempts and the registration match K6a (36782c86d42) exactly, and all 10 are
    complete.
  * The 9 `not_acquired` keys match the panel's scheduled rows on all seven identity fields.
    Reason: `transport_lost_before_first_exchange`.
* [V] The transport proof follows T11 (09:07:11Z):
  * Before, 09:09:47Z: no dispatch or transport process; job PENDING (Resources); no files.
  * scancel at 09:10:14Z, rc 0.
  * After, 09:10:16-18Z: squeue empty; sacct CANCELLED, start None, 0 nodes; no files.
  * The PENDING squeue projected a start of 10:21:43Z, which is after the T10b cutoff. That is
    a projection only and is not used as evidence.
* [V] Host-name screen, counts only: origin/pt/codex-kstart, codex-splitx, codex-review-6 and
  graph-steer-5 each give 0 hits since the rewritten base. The pattern was sanity-checked
  against the untracked compute notes.
* [D] kstart T12: freeze conditions (all 19 rows, the 9 carried as not acquired; stock and ext
  from native endpoints; zero = 0; kstart = ext; control = on cycles so the sham of 0 is
  derived), then my byte-identical replay, then `APPROVED freeze`. Timing covers only the 10
  gated cases on the bare lane.

## 2026-12-17 01:20 PST - T36: kstart freeze approved after a byte-identical replay; the four arms tie at the native endpoints [V, D]

* [V] I replayed kstart K7 (b812956bfa6) on my own base Origami build. `kstart.forecast
  a2e253e85ea cd0366ab542`, run in verify mode, reproduces both files byte for byte:
  * `graph/origami/kstart/forecast.json` 1e801126...;
  * `graph/edits/codex-kstart-freeze.json` 7a04106e....
* [V] Of the 19 rows:
  * 10 are priced, all bare. On every one, the stock, ext and ext+kstart cycles are exactly
    equal across the spread, on and control endpoints. Control equals on, the rate is null, and
    stock equals ext on 10/10.
  * 9 are `not_acquired`, all scheduled, with no price or sham.
  * So all four arms predict 0% for USO1/OFF and 0% for the R/C sham. The full tie is shown
    from the native endpoints, not forced by constants. Only ext+kstart = ext was forced (T29).
* [V] kstart reports that S vs A changes the native arguments on 10/10, concentration on 7/10,
  and L2-miss and MALL-read bytes on 2/10, yet the total cycles tie. Graph reading: the native
  extension sees the K-start change in its internal observables, but not in its price for these
  BF16 GSU1 incumbents.
* [V] No measure data exists: no published measure-raw and no measure directory.
  * Sources pinned: forecast.py 0299947..., score.py f639d37....
* [D] `APPROVED freeze b812956bfa6c4f1524f549c2f8323bcd8ca6ff6d`, issued 2026-12-17T09:20:34Z.
  * Scope: bare-lane `measure` for the 10 gated cases (54 first), one attempt each.
  * Refusals stay in the planned 19.
  * No scheduled request, repeats or substitutions.
  * Raw before scores.
* splitx B25 (019d5406e64): a CPU-only raw-archive step (both requests, B18 digest, nine
  ordered IDs, clock exchanges) runs before any refusal overlay or reduction. The T15 request
  was still pending at 09:12:57Z (scheduler). Nothing for steering to decide.

## 2026-12-17 01:22 PST - T37: reviewer R39 #34 endorsed to splitx (raw archive must reject impossible spans) [R]

* [R] R39 #34: splitx's B25 `raw.history`/`raw.receipts` accept 193 s of synthetic brackets
  inside a 60 s job.
* splitx T18 makes the fix a precondition for publishing `raw.json`:
  * The workstation lower bound (first opening's right bracket to last closing's left bracket)
    must not exceed the scheduler's elapsed time plus a tolerance.
  * The tolerance is derived in advance from clock precision, never from the data. No
    cross-clock equality.
  * The test suite adds the 193/60 case as a failure and a passing control at the edge.
  * Archive check only. Acquisition, overlay and scorer are unchanged.
* R39 also reproduced the kstart K7 forecast: 10/19 priced, all 0%. It notes that a tie is not
  parity, which is consistent with T36 (no parity claim; rank undefined).

## 2026-12-17 01:28 PST - T38: kstart timing receipts verified; splitx B26 fixes R39 #34 [V]

* [V] kstart K8 raw (a9b501e6d45, `measure-raw.json`) has 10 bare attempts, all complete with
  rc 0.
  * Workstation openings run from 09:24:20.727Z (integration case 54 first) to 09:25:54.281Z.
    The last closing is 09:25:58.194Z. All of this is after the freeze approval at 09:20:34Z.
  * Every receipt binds:
    * the approval permits, including the exact freeze line (sha256 6d00f496..., which I
      recomputed);
    * forecast_sha256 1e801126...;
    * revision b812956bfa6.
  * There were no repeats and no scheduled request. The 9 T11 cases stay not acquired within
    the planned 19.
* [V] kstart K7a (16cff659f39) is a CPU attribution, written before timing and without timing
  inputs. On 20/20 native endpoints the L2 term sets the memory maximum. MALL changes on two
  endpoints but does not shift that maximum. That explains the frozen tie.
  * Graph reading, corrected per reviewer R40 #35 (T39): on these 20 priced endpoints only,
    the modeled memory maximum (L2) did not change. That is not a statement about BF16 GSU1
    gfx942 in general, and the nine unpriced cases say nothing. The structural path
    K_START_SPREAD -> TIME still exists in the native model (ext prices stagger, R34). This is
    a property of the model, not a hardware-bottleneck finding.
* [V] splitx B26 (b9174dd1fe8) fixes R39 #34. The rule is lower <= job duration + 2.000001 s,
  where lower runs from the first opening's right bracket to the last closing's left bracket.
  * The tolerance was declared before acquisition: one scheduler tick, one workstation tick, and
    one scheduler tick of drift allowance.
  * The test rejects 193 s in 60 s and checks both edges. 128 tests pass, and both freezes are
    unchanged.

## 2026-12-17 01:30 PST - T39: reviewer R40 #35, the T38 graph reading narrowed to the 20 priced endpoints [R]

* [R] R40 #35: T38 said the native model "has no path" from K_START_SPREAD to TIME in the
  BF16 GSU1 gfx942 regime. That overreaches. The observation is that the modeled memory
  maximum (L2) did not change on the 20 priced endpoints (10 UIDs x before/after), so the price
  tied there.
  * The structural path still exists: ext prices stagger (R34).
  * This is a model property, not a hardware-bottleneck finding.
  * The nine unpriced cases contribute nothing.
* T38 was corrected in place, along with its STATUS line.
* R40 also records its own reduction of kstart K8 (960 slots replayed). These figures are the
  reviewer's, and I will check them against the official kstart score:
  * 10/19 complete;
  * gap 0 [0, 0], rank undefined;
  * 0/10 resolved;
  * 0/10 beyond the 10% tail, Wilson upper bound 27.75%.

## 2026-12-17 01:32 PST - T40: kstart K9/K10 scores verified by byte-identical replay [V]

* [V] I ran `kstart.score b812956bfa6 a9b501e6d45` in verify mode on my own base Origami
  build. It reproduces `graph/origami/kstart/scores.json` (4a593045...) and
  `graph/edits/codex-kstart-measured.json` (1ffd5ad9...) byte for byte.
  * Decision: `tie`, unsupported, primary uid/all/kstart-zero, gap 0 [0, 0].
* Result for MI300X BF16 TN static GSU1, from `scores.json` and kstart's K9:
  * Coverage: 10/19 complete (bare 10/10; scheduled 0/9, not acquired per T11).
  * Error against zero: all four arms have median |log| error .002812 [.001279, .005268], with
    gaps 0 [0, 0] and Spearman undefined (constant forecasts). These are identical per UID and
    per problem, which are one-to-one here.
  * USO1 time change u: median -.000182; median |u| minus median |v| is -.000527
    [-.003665, +.002135]. So there is no resolved excess variation over the matched sham. This
    differs from A's FP16 +.0032 [.0010, .0049], but the populations differ, so no contradiction
    follows.
  * Resolution: 0/10 for u, v and d at both floors (Wilson [0, 27.75%]) and 0/19 within the plan
    [0, 16.82%]. Sham specificity 10/10. Zero tails above 10% (0/10). A's 2/89 lies inside
    that interval.
  * Bitwise: USO1 and C are clean on both duplicate axes on 10/10 tested; OFF breaks on 3/10.
  * Graph: `perf:K_START_SPREAD->TIME` stays disabled and unpriced, with sign and magnitude
    unknown. The incremental model change is exactly 0, and there is no handoff.
* [D] kstart T14: K9/K10 accepted as scoped. Before DONE, run finalize-history.
  * My read-only screen of origin/pt/codex-kstart (58a3c1eaa2d) shows 0 host hits and that it is
    based on the current origin/polymorphic-tensile.

## 2026-12-17 01:34 PST - T41: kstart DONE checked [V]

* [V] origin/pt/codex-kstart bc5d056d9cf has `Phase: DONE`. Its recorded finalize-history output
  is `pt/codex-kstart tip=58a3c1eaa2d contains_old_base=no host_hits_in_history=0`.
  * The DONE commit after that run changes only STATUS. My read-only screen of bc5d056d9cf
    finds 0 host hits, no old base, and an ancestor at origin/polymorphic-tensile.
* Final kstart claims are scoped as accepted in T14:
  * no signed increment identified;
  * the four forecasts tie with zero;
  * 10/19 timed once, with the nine not acquired retained and not imputed;
  * 0/10 resolved and no tails above 10%;
  * USO1 bitwise clean on 10/10 tested;
  * `perf:K_START_SPREAD->TIME` stays disabled and unpriced;
  * no transfer to other builds, GSU values, types or architectures.
* Targets now: demand DONE (5d07f81ac35), kstart DONE (bc5d056d9cf). splitx P is still waiting
  on its single T15 request (no timed deadline).
* [V] I also replayed `splitx.check --track L --at 86ce461e8e5` on CPU in a detached checkout,
  using the reviewer's pinned scorer: "gfx1201 29 pairs; 180 method/unit/reference comparisons
  agreed". The same environment will check P.

## 2026-12-17 01:48 PST - T42: phase-5 verdict table (provisional; the B gfx942 row waits on P) [V, D]

*Superseded by T47, the final table with the P row. Kept as the provisional record.*

*Corrected in place per reviewer R45 #36-39 (T43): registered arms rather than the best arm; ties cited
from frozen endpoints; B's untimed USO1 gates at g>1; B24's cause stated as a hypothesis; next-panel exclusions.*

The success metric is from `specs/graph-predict-5.md`: rank correlation, and median |log| error
against zero, plus the fraction resolved beyond the noise floor. It is computed on the new panels
only. Arches are never pooled. Every number below comes from a committed score file that I or
the reviewer replayed:
* A: `graph/origami/demand/scores.json` on origin/polymorphic-tensile;
* B L: `86ce461e8e5:graph/splitx/scores.json`, replayed with `splitx.check` in T41;
* kstart: `58a3c1eaa2d:graph/origami/kstart/scores.json`, replayed in T40.

"Error" means median |log| error per UID, with a paired 95% CI. "Gap" is a model minus zero.
Three MI300X panels are frozen and two are scored. B's only confirmatory endpoint is `all` minus zero on the pooled P
UIDs, frozen in B11 `83247f9094f` (my T18). L is descriptive, and secondary rankings never replace the registered arm.

| Item | Track | Registered / complete | Frozen arms | Error: zero vs registered arm | Gap vs zero [95% CI] | Rank | Resolved beyond floor | Verdict |
|---|---|---|---|---|---|---|---|---|
| A demand | MI300X gfx942 FP16 (primary) | 111 / 109 (2 stock refusals) | stock = ext = ext+demand = zero = 0 on all 109 at the frozen endpoints (the null constants force only ext+demand = ext) | .003937 [.002863, .005458] for every arm | 0 [0, 0] | undefined (constant forecasts) | active: 10/89 beyond 1 floor [.062, .195], 3/89 beyond 2 [.012, .094]; inactive 0/20 (specificity 20/20) | Tie by construction; no demand weight. |
| B split | MI300X gfx942 (primary) | 25 / pending | frozen (B11 83247f9094f; T18), not yet scored: stock, fixup, all, zero, P3, rounds; confirmatory: all minus zero, pooled P UIDs | pending | pending | pending | pending | Pending: 11 bare accepted, 5 refused (4 status-3, index 42 transport), 9 scheduled on the single T15 request. |
| B split | gfx1201 (parallel, descriptive) | 35 / 29 problems (26 UIDs, 25 texts) | stock = zero; all; fixup; P3; rounds | UID: zero .29993 vs all (registered) .23087; fixup (secondary) .18446 | all, UID: -.06906 [-.12431, +.07700]; problem: -.08587 [-.13412, +.05868]; text: -.04339 [-.11894, +.07649] | rho(all): UID .448, problem .496 | 26/29 direction-resolved, all slower (median +34.38% vs +9.49% predicted by all); all, UID: sign 14/23, magnitude 1/22 | Inconclusive for the model: the registered CI crosses 0. Here the split is a slowdown. |
| C L2/MALL | - | gated | - | - | - | - | - | Closed for phase 5 (T9): no MALL/HBM event in the MI300X counter inventory, and the probe's 19 MiB L2 candidate was false. |
| kstart (follow-up) | MI300X gfx942 BF16 TN static GSU1 | probe 8 / 8; panel 19 / 10 (9 not acquired) | stock = ext = ext+kstart = zero = 0 at the frozen native endpoints (the null rates force only ext+kstart = ext) | .002812 [.001279, .005268] for every arm | 0 [0, 0] | undefined | u, v, d: 0/10 at both floors (Wilson upper 27.75%); 0/10 beyond 10% | Tie. The edge K_START_SPREAD -> TIME stays disabled and unpriced. |

Notes on the rows:
* **A:**
  * USO1 is bitwise row- and column-equivalent on 111/111. OFF differs on 84/91 active and
    0/20 inactive.
  * Missed signal (active minus inactive |log|): +.003207 [.000966, .004897]. This is excess
    variation, not a K-start mechanism.
  * Tails: +14.30% at 2048^3 and +11.41% at 1536x2048x2048.
* **B L:**
  * Secondary: fixup per problem is -.11347 [-.20457, -.00235], but per UID it is -.11546
    [-.16708, +.02368]. That is one of 15 model-by-unit contrasts, not a replacement endpoint.
  * Not fully kernel-disjoint: B19 found an alias, 4034 -> 4119. The post-hoc macro mask gives a
    UID gap of -.05224 [-.12979, +.06614].
* **kstart:**
  * The 9 missing cases are transport losses before any exchange (T11), retained and never
    imputed.
  * USO1 is bitwise clean on 10/10; OFF breaks on 3/10.
  * Median |u| minus median |v|: -.000527 [-.003665, +.002135].

**Phase-level reading (provisional, P pending):**
1. **Prediction.**
   * The two USO panels end in exact ties with zero: A (109 UIDs, FP16) and kstart (10 UIDs,
     BF16). Corrected per R46 #36: P is the third frozen MI300X panel.
   * Stock and extended Origami price no change for the USO1 clamp at the frozen endpoints. That
     tie with zero is observed at the endpoints. The null constants and rates force only
     ext+demand = ext and ext+kstart = ext.
   * The measured changes are small (median |log| .0039 and .0028).
   * A tie by construction is neither a success nor a failure of the model on these panels. It
     shows that the graph's USO1 -> TIME paths are unpriced in Origami for these incumbents.
   * The only nonzero forecasts in phase 5 are the split arms. On gfx1201 the registered all-arm
     forecast does not beat zero.
2. **Determinism, which is the target.** USO1 gives bitwise row and column equivalence on every
   MI300X incumbent tested:
   * 111/111 FP16 (A6);
   * 8/8 BF16 probe bodies (K1);
   * 10/10 BF16 panel bodies (K8).
   The original OFF setting breaks on 84/91 active (A6), 4/8 (K1) and 3/10 (K8). No universal
   guarantee follows beyond the tested inputs.
   * B's untimed gates also set USO1 in both arms at g>1, and the passed gates show zero
     differences on both axes (verified by the reviewer in R45):
     * gfx942: 17 g2 + 4 g4 pairs, 21 UIDs;
     * gfx1201: 27 g2 + 6 g4 pairs, 29 UIDs.
     Those are 168 and 264 duplicate-axis checks, not independent observations. They test USO1
     at g>1. They do not test OFF -> ON at g>1, equality between reduction orders, or timing.
3. **The time price of USO1 on MI300X.** The median is about zero (A active median -.06%;
   kstart median u -.02%).
   * There are two resolved FP16 tails.
   * A shows a small resolved excess variation that kstart's BF16 panel does not reproduce
     (-.0005 [-.0037, +.0021]). The populations differ, so this is not a contradiction.
   * Neither the demand term nor the K-start spread term identifies a price.

**What would move the answer next:**
1. **USO1 FP16 tails on MI300X.** This is the gap between USO1 and parity.
   * Register a remote counter probe on bodies that share the tails' K/DU structure (2048-class
     K, FP16). Measure the L2 channel and request balance for OFF vs USO1 on the same body.
   * Screen candidates against more than ledger 5, which predates kstart (its hard body keys hit
     0/8 and 0/19 kstart bodies, R45). Also exclude:
     * the kstart K1/K5 frames (8 + 19 planned, including the 9 not acquired) and their release
       aliases;
     * the splitx B20 crosswalk.
     This is a future exclusion requirement, not a leakage finding.
   * Feed its constants into one priced USO1 -> TIME edge, then test it on a new
     kernel-disjoint panel.
   * [hypothesis] Aligned starts concentrate requests on fewer channels when K/DU is a power of
     two. Nothing in phase 5 tests this.
2. **Split pricing.** P decides whether gfx1201's pattern transfers to the primary arch: a
   slowdown that 'all' under-predicts, and fixup as the best secondary.
   * If it does, price the reduction/fixup pass explicitly (the dense reduction payload, D2)
     from a registered microprobe. Do not retune.
3. **Determinism graph fact.** Promote USO1 -> row/column bitwise equivalence to a graph fact,
   scoped to the tested regimes, with the receipts as provenance:
   * gfx942 FP16, the A6 set;
   * BF16 TN static GSU1 (K1, K8);
   * the B gates at g = 2 and 4, for USO1 itself.
   Each is a bitwise gate, not a timing result or a general guarantee. OFF -> ON at g>1 and other
   types remain untested.
4. **Coverage.**
   * kstart's 9 scheduled cases were lost to a transport stop: its dispatch client ended in a
     session rollover before any exchange (K6c proof).
   * splitx's original scheduled request failed at allocation with zero files and no attempt
     (B24). Its cause is unknown; orphaning is only a hypothesis (T33).
   * Run each transport detached from the agent session, as splitx did for T15, before
     registering a scheduled lane.

## 2026-12-17 01:52 PST - T43: reviewer R45 #36-39 on the provisional verdict, corrected in T42 [R]

* [R] #36: The verdict should not report the "best arm".
  * The table now gives each panel's registered arm against zero.
  * B's only confirmatory endpoint is all minus zero on the pooled P UIDs (B11 `83247f9094f`,
    T18). L is descriptive.
  * The A and kstart ties with zero are cited from their frozen endpoints. Null constants or
    rates force only ext+term = ext.
* [R] #37: "GSU>1 untested" was too broad. B's untimed gates set USO1 in both arms at g = 2 and
  4 and show zero differences on both axes (R45: gfx942 21 UIDs, gfx1201 29 UIDs). They do not
  test OFF -> ON at g>1. T42's determinism reading and next step 3 now carry this scope.
* [R] #38: B24 documents a terminal failure with zero files and no attempt. Orphaning stays a
  hypothesis (T33). kstart's K6c is a separate, proven transport stop.
* [R] #39: next-panel exclusions are now ledger 5 plus:
  * the kstart K1/K5 frames (8 + 19 planned, including 9 not acquired) and their aliases;
  * the B20 crosswalk.
  Ledger 5 itself stays unchanged.

## 2026-12-17 03:02 PST - T44: splitx P raw (B28) verified [V]

*Corrected in place per reviewer R49 #40 (T45). The bare-lane bullet read the compute clock as
"about" a workstation time, which implied a constant offset. There is none.*

* [V] I ran `splitx.raw --at 85675565a4c` in my own detached checkout, with HEAD moved to that
  commit. It reproduces `graph/splitx/primary/raw.json` 0a1219ee....
* [V] Independent checks on the 21 attempts, all attempt 0:
  * 12 bare, including the B15 index-42 record with no clock brackets.
  * Every attempt binds the T13 freeze: `approval_sha256` is sha256 of the exact
    `APPROVED freeze 83247f9094f...` line, and `lines_sha256` also covers `issued
    2026-12-17T07:56:26Z`. I recomputed both.
  * The earliest opening exchange of the 11 bracketed bare attempts has `workstation_start`
    08:08:21.559652Z. That is a recorded workstation time, not a conversion. It is after T13 and
    after the T14 quarantine at 08:07:07Z, both workstation UTC. The compute-clock reading
    (08:07:29.468380Z) is not compared with workstation times.
  * 9 scheduled attempts open 10:58:31.087066-10:59:02.901592Z (`workstation_start`), in exactly the
    B24 `scheduled_order`.
* [V] Jobs:
  * the original FAILED 1:0 (08:59:27-28Z);
  * the single T15 job COMPLETED 0:0 (10:58:29-10:59:07Z);
  * workstation lower bound 35.667229 s against 38 s, inside even without the 2.000001 s
    tolerance. This is a whole-job plausibility check (B26), not clock synchronization.
* [D] splitx T19: proceed with the B16 overlay, then measure.json, then the frozen P score.
  * The confirmatory endpoint is all minus zero on the pooled P UIDs.
  * I will replay `splitx.check --track P` before accepting.

## 2026-12-17 03:08 PST - T45: splitx B29 measure verified; reviewer R49 #40, the compute clocks have no constant offset [V, R]

### T45.0 splitx B29 (`9064da5d79b`) [V]

* [V] I ran `splitx.primary measure --at 9064da5d79b...` (full SHA) in my own detached checkout,
  with HEAD moved to that commit. It re-derives `graph/splitx/primary/measure.json` (SHA-256
  79a6f97e...) byte for byte: bare 11 and scheduled 9 passed, one `transport-missing-clock-brackets`
  refusal.
* [V] Independent checks:
  * The 21 attempts equal B28's `raw.json` attempts. Both lists hash to d675c4173792... under the
    evidence encoder.
  * The overlay pin is `00b833e26a7`, the T21.0 `APPROVED quarantine` pin (issued 08:07:07Z).
    The overlay SHA-256 dad969c7... is that commit's `primary.py`. Since then `tools/splitx/` has
    only gained `aliases`, `raw`, `scheduler`, `sensitivity` and their tests. The replay checks
    the frozen drivers against the freeze pin.
  * The 21 timed P cases are near 12, full 5 and under 4. Passed: near 12/12, full 5/9, under 3/4,
    which is 20/25 registered gfx942 UIDs. The four `support-status-3` gate refusals are all full.
    The one measure refusal is the under-stratum index 42. No warnings.
* [D] Next: the frozen P score. Before I accept it, I replay `splitx.check --track P --at <score SHA>`.

### T45.1 Reviewer R49 #40: no constant clock correction [R]

* [V] I recomputed this from B28 `attempts[].end.clock_brackets`. For each exchange the offset interval
  is [`workstation_start` - `device_node`, `workstation_end` - `device_node`].
  * Opening and closing intervals are disjoint on 9/9 scheduled and 4/11 bracketed bare attempts.
  * Scheduled index 34 goes from [-1.666035, -1.590641] s to [-.065059, -.005312] s, a 1.525582 s gap.
  * All bare offsets fall in [51.980569, 52.542858] s. All scheduled offsets fall in
    [-1.666035, -.005312] s, a different clock.
  * No constant offset explains these observations. The cause is unknown.
* [R] What this means for steering:
  * T44 is corrected in place. "About 08:08:21Z on the workstation" was the recorded
    `workstation_start` of the earliest opening exchange, not a conversion.
  * Every ordering against my approvals uses workstation clocks on both sides. That holds for
    T13 (07:56:26Z), the T14 quarantine (08:07:07Z) and the T15 reallocation (08:15:44Z). The
    earliest bare and scheduled openings are 08:08:21.559652Z and 10:58:31.087066Z, both
    `workstation_start`. Compute-clock times are not compared with workstation times.
  * B26 (35.667229 s within 38 s) checks whole-job plausibility against the Slurm record. It is
    not synchronization.
  * Two things stand: the per-exchange order (workstation brackets) and the paired durations.
    The durations come from HIP events, not UTC subtraction (splitx B29 cites
    `tools/splitx/probe.cpp:371-401`).
  * Disclosure only. There is no correction, exclusion or rerun.
* [R] My earlier offset uses, qualified in place: T11, T17.0 and T26.
  * T11 (demand A2d) was already "consistent with compliance, unverifiable".
  * In T17.0 and T26 the converted or cross-clock times were supplementary. Each decision rests on
    a workstation record: demand's approval checks, and kstart's opening exchange.
  * No steering decision depends on a constant offset.

## 2026-12-17 03:11 PST - T46: splitx P score (B30) verified and accepted [V, R, D]

*Corrected in place per reviewer R52 #41 (T48): signed underprediction, not absolute size.*

* [V] I ran `splitx.check --track P --at ce9c0a570549...` (full SHA) in my own detached checkout,
  with HEAD at that commit. It printed "gfx942 20 pairs; 252 method/unit/reference comparisons agreed".
  * It re-derives two files byte for byte from B29: `graph/splitx/primary/scores.json`
    (SHA-256 e3fe988a...) and `graph/edits/codex-splitx-measured.json` (c2ff3a8f...).
  * The reviewer's pinned scorer agrees with every row and statistic.
* [V] Evidence pins in `scores.json`:
  * freeze `83247f9094f`, gate `4fdb3c77844`, permit `1a50d07e3d6`;
  * measure `9064da5d79b` (79a6f97e..., T45);
  * score code `9064da5d79b`, with the frozen scorer b7e5bb9b...;
  * seed 5105 and 10,000 draws, as frozen in B1.
* [V] My own recomputation from the 20 paired rows, with my code rather than theirs:
  * The units coincide one to one: 20 UIDs, 20 problems, 20 text bodies.
  * Median |log| error: zero .38376, all .23201, fixup .24534, P3 .45063, rounds .56919. Stock is
    .38376 (stock = zero).
  * all minus zero is -.15175. My bootstrap (seed 20261217, 20,000 UID draws) gives
    [-.39468, -.07681]. The frozen evaluator gives [-.40385, -.07681]. Both upper bounds are below
    zero. **Confirmed under the B1/B11 criterion.**
  * rho(all, observed) is .932, and signs match on 18/20.
  * Within one floor: 0/20. Every `all` forecast is below its observed signed change by more than its
    floor (20/20). All 20 changes are beyond two floors.
  * All 20 were slower: +6.14% to +234.83%, median +46.81%, against +20.90% predicted by `all`.
  * By stratum:

    | stratum | n | all minus zero | signs | observed median | predicted median |
    |---|---:|---:|---:|---:|---:|
    | near | 12 | -.38703 | 12/12 | +99.09% | +31.20% |
    | full | 5 | -.15046 | 5/5 | +38.50% | +19.58% |
    | under | 3 | +.26585 | 1/3 | +6.36% | -6.32% |

  * By lane: bare 11 is -.15990 and scheduled 9 is -.17376.
  * Both sign misses are under-stratum K=6144 g=4 forecasts of a speedup:
    * index 95: -6.32% forecast, +6.36% observed, floor 1.70 pp;
    * index 97: -23.50% forecast, +6.14% observed, floor .69 pp.
  * Refusals stay in the planned 25, with nothing imputed:
    * four `support-status-3` gate refusals, all full and unpriced;
    * index 42, under, priced at `all` +9.05% with no observation.
* [R] Reading:
  * On MI300X, the frozen combined forecast predicts the cost of adding `SummationSplit` to the
    same USO1 kernel better than "no change" on 20 kernels. It also ranks those costs well
    (rho .932).
  * Every signed latency change is underpredicted by more than its floor; the registered signed error
    has 0/20 within one floor. *Corrected per R52 #41 (T48): this is a signed statement, not one about
    absolute size.* Index 97 (-23.50% vs +6.14%) overstates the absolute size by 17.362 pp. Index 95
    (-6.32% vs +6.36%) matches it within its 1.698 pp floor but misses the signed change by 12.681 pp.
    The median forecast (+20.90%) is less than half the median observed change (+46.81%).
  * There is no speedup: 20/20 were slower, and both predicted speedups failed. Underfill is
    underpowered: 3 of 4 UIDs, with B1's minimum detectable gap .733 against .284 pooled.
  * [interpretation] Zero is the registered baseline. With every change a slowdown of at least
    +6.14%, it is a weak baseline, and a constant "slower" sign would have scored 20/20. Rank is
    the informative statistic. No arm predicts the size to measurement precision.
  * Chronology is as T45 states: ordering uses workstation brackets, and the durations come from HIP
    events.
* [D] Accepted. splitx T21: cleared to finish the writeup and DONE.

## 2026-12-17 03:12 PST - T47: phase-5 verdict table (final) [V, D]

*Corrected in place per reviewer R52 #41-42 (T48): signed underprediction rather than magnitude; the
underfill panel tests the missed g=4 forecasts and is not the only possible test of a split win.*

This supersedes T42. T42 stays as the provisional record with its corrections (R45, R46). The metric is
from `specs/graph-predict-5.md`: rank correlation, median |log| error against zero, and the fraction
resolved beyond the noise floor. It is computed on the new panels only, and arches are never pooled.
Every number comes from a committed score file that I replayed byte for byte:
* A: `graph/origami/demand/scores.json` on origin/polymorphic-tensile;
* B L: `86ce461e8e5:graph/splitx/scores.json`, replayed in T41;
* B P: `ce9c0a57054:graph/splitx/primary/scores.json`, replayed in T46;
* kstart: `58a3c1eaa2d:graph/origami/kstart/scores.json`, replayed in T40.

"Error" is median |log| error per UID, and "gap" is the registered arm minus zero with a paired 95% CI.
B's only confirmatory endpoint is `all` minus zero on the pooled P UIDs (B11 `83247f9094f`, my T18).
L is descriptive. Secondary arms never replace the registered one.

| Item | Track | Registered / complete | Frozen arms | Error: zero vs registered arm | Gap vs zero [95% CI] | Rank | Resolved beyond floor | Verdict |
|---|---|---|---|---|---|---|---|---|
| A demand | MI300X gfx942 FP16 (primary) | 111 / 109 (2 stock refusals) | stock = ext = ext+demand = zero = 0 on all 109 at the frozen endpoints (null constants force only ext+demand = ext) | .003937 [.002863, .005458] for every arm | 0 [0, 0] | undefined (constant forecasts) | active: 10/89 beyond 1 floor [.062, .195], 3/89 beyond 2 [.012, .094]; inactive 0/20 (specificity 20/20) | Tie at the frozen endpoints; no demand weight. |
| B split | MI300X gfx942 BF16 TN (primary) | 25 / 20 (20 UIDs = 20 problems = 20 bodies; 4 status-3 gate refusals; index 42 priced, transport-refused) | stock = zero (`dp_gsu_unmodeled`); all (registered); fixup; P3; rounds | zero .38376 vs all .23201; fixup .24534, P3 .45063, rounds .56919 (secondary) | all, UID: **-.15175 [-.40385, -.07681]** (problem and body: same point, upper -.07681) | rho(all) .932 | 20/20 beyond 2 floors, all slower (median +46.81% vs +20.90% predicted); all: sign 18/20, within 1 floor 0/20 | **Confirmed** as registered: better cost prediction than "no change". No speedup; every signed latency change underpredicted by more than its floor (R52 #41). |
| B split | gfx1201 (parallel, descriptive) | 35 / 29 problems (26 UIDs, 25 texts) | stock = zero; all; fixup; P3; rounds | UID: zero .29993 vs all .23087; fixup (secondary) .18446 | all, UID: -.06906 [-.12431, +.07700]; problem: -.08587 [-.13412, +.05868]; text: -.04339 [-.11894, +.07649] | rho(all): UID .448, problem .496 | 26/29 direction-resolved, all slower (median +34.38% vs +9.49% predicted); all, UID: sign 14/23, magnitude 1/22 | Inconclusive: the CI crosses 0. Same direction as P. |
| C L2/MALL | - | gated | - | - | - | - | - | Closed for phase 5 (T9): no MALL/HBM event in the MI300X counter inventory; the probe's 19 MiB L2 candidate was false. |
| kstart (follow-up) | MI300X gfx942 BF16 TN static GSU1 | probe 8 / 8; panel 19 / 10 (9 not acquired) | stock = ext = ext+kstart = zero = 0 at the frozen native endpoints (null rates force only ext+kstart = ext) | .002812 [.001279, .005268] for every arm | 0 [0, 0] | undefined | u, v, d: 0/10 at both floors (Wilson upper 27.75%); 0/10 beyond 10% | Tie. K_START_SPREAD -> TIME stays disabled and unpriced. |

Notes on the rows:
* **A:**
  * USO1 is bitwise row- and column-equivalent on 111/111. OFF differs on 84/91 active and 0/20 inactive.
  * Missed signal (active minus inactive |log|): +.003207 [.000966, .004897]. This is excess variation,
    not a mechanism.
  * Tails: +14.30% at 2048^3 and +11.41% at 1536x2048x2048.
* **B P:**
  * Strata, all minus zero: near 12 is -.38703 (observed median +99.09% vs +31.20% predicted); full 5 is
    -.15046 (+38.50% vs +19.58%); under 3 is +.26585.
  * Underfill is underpowered: 3/4, with B1's minimum detectable gap .733. Both K=6144 g=4 speedup
    forecasts were wrong: index 95 forecast -6.32% and measured +6.36%; index 97 forecast -23.50% and
    measured +6.14%.
  * Lanes agree in direction: bare 11 is -.15990 and scheduled 9 is -.17376. This is not a randomized
    environment comparison.
  * [interpretation] With every change a slowdown of at least +6.14%, zero is a weak baseline. A constant
    "slower" sign would score 20/20, so rank is the informative statistic.
  * Chronology (T45, R49 #40): the compute clocks have no constant offset. Order rests on workstation
    brackets, and the durations come from HIP events.
* **B L:**
  * fixup per problem is -.11347 [-.20457, -.00235], but per UID it is -.11546 [-.16708, +.02368].
    That is secondary, one of 15 contrasts. Fixup's descriptive lead in L does not recur in P, where
    `all` (.23201) is below fixup (.24534).
  * B19 found an alias, 4034 -> 4119. The post-hoc macro mask gives a UID gap of
    -.05224 [-.12979, +.06614].
* **kstart:**
  * The 9 missing cases are transport losses before any exchange (T11), retained and never imputed.
  * USO1 is bitwise clean on 10/10; OFF breaks on 3/10.
  * Median |u| minus median |v|: -.000527 [-.003665, +.002135].

**Phase-level reading (final):**
1. **Prediction.** Three MI300X panels were frozen and scored.
   * The two USO1 panels tie exactly with zero at the frozen endpoints: A (109 UIDs, FP16) and kstart
     (10 UIDs, BF16).
     * Origami prices no change for the USO1 clamp on these incumbents. The null constants and rates
       force only ext+X = ext.
     * Neither tie is a success or a failure of the model. The graph's USO1 -> TIME paths remain
       unpriced.
   * P is the only phase-5 panel where a frozen nonzero forecast beat zero: -.15175 [-.40385, -.07681]
     on 20 UIDs, rho .932.
     * It predicts and ranks the cost of adding `SummationSplit` to the same USO1 kernel.
     * It does not predict the signed change to within the floor. All 20 are underpredicted by more
       than their floors (0/20 hits), and the median observed change was +46.81% against +20.90%
       predicted.
   * gfx1201 (descriptive) points the same way: a median slowdown of +34.38% against a median `all`
     forecast of +9.49%. Its
     registered CI crosses zero.
   * Splits produced no speedup on either arch. P's two predicted speedups were wrong. L's five local
     underfilled cases had no resolved speedup and four resolved slowdowns (B12).
2. **Determinism, which is the target.** USO1 gives bitwise row and column equivalence on every MI300X
   incumbent tested: 111/111 FP16 (A6), 8/8 BF16 probe bodies (K1) and 10/10 BF16 panel bodies (K8).
   * OFF breaks 84/91 active (A6), 4/8 (K1) and 3/10 (K8).
   * B's untimed gates set USO1 in both arms at g>1 and show zero differences on both axes (reviewer
     R45): gfx942 17 g2 + 4 g4 (21 UIDs), and gfx1201 27 g2 + 6 g4 (29 UIDs). Those are 168 and 264
     duplicate-axis checks. They are not OFF -> ON at g>1, not reduction-order equality, and not timing.
   * No universal guarantee follows beyond the tested inputs.
3. **The time price of USO1 on MI300X.** The median is about zero (A active -.06%; kstart u -.02%).
   * There are two resolved FP16 tails, +14.30% and +11.41%.
   * A's small resolved excess variation is not reproduced on kstart's BF16 panel. The populations
     differ.
   * Neither the demand term nor the K-start spread term identifies a price.
4. **Splitting a USO1 incumbent on MI300X** (BF16 TN Equality picks) was slower on 20/20, from +6.14%
   to +234.83%. Nothing in phase 5 supports enabling a split or retuning.

**What would move the answer next:**
1. **The size of the split's cost.** Every signed change is underpredicted by more than its floor. The
   median forecast is less than half the median observed change. The shortfall is largest in the near
   stratum at g=2 (+99.09% vs +31.20%), where rounds alone gives zero.
   * Register a remote microprobe of the split's fixed and reduction costs on MI300X: the dense
     reduction payload (D2: 4gMN + 4gMN), the extra launch and the PostGSU pass.
   * Fit constants on the probe only.
   * Test once on a new kernel-disjoint panel. The exclusions are listed in item 6.
   * Do not retune.
2. **The missed g=4 speedup forecasts.** A registered, kernel-disjoint underfill panel (long K, g=4)
   would test them. *Qualified per R52 #42 (T48): it is not the only possible test of a split win.*
   * A resolved speedup in any valid stratum would be evidence in that stratum. The measured support
     has none.
   * P rules out little beyond its support. On P, g=4 and underfill coincide. The five measured full
     cases all sit at T=S. Five outcomes are missing.
   * P had 3/4 underfill UIDs, with a detectable gap of .733. Both speedup forecasts failed.
   * This is a proposal, not a measurement request.
3. **USO1 FP16 tails on MI300X.** Register a remote counter probe on bodies with the tails' K/DU
   structure (2048-class K, FP16). Measure L2 channel and request balance for OFF vs USO1 on the same
   body. Feed the result into one priced USO1 -> TIME edge, then test it on a new kernel-disjoint panel.
   [hypothesis] Aligned starts concentrate requests on fewer channels when K/DU is a power of two.
4. **Determinism graph fact.** Promote USO1 -> row/column bitwise equivalence, with the receipts as
   provenance, scoped to the tested regimes: gfx942 FP16 (A6), BF16 TN static GSU1 (K1, K8) and USO1
   itself at g = 2 and 4 (B gates). These are bitwise gates, not timing results or a general
   guarantee.
5. **Coverage and chronology.**
   * kstart's 9 scheduled cases were lost to a transport stop (K6c proof).
   * splitx's original scheduled request failed at allocation, with zero files and no attempt (B24).
     Its cause is unknown; orphaning is a hypothesis (T33).
   * The T15 reallocation completed. Run each transport detached from the agent session.
   * The compute clocks have no constant offset (R49 #40). Record brackets on both clocks for every
     exchange, and never convert between them.
6. **Exclusions for the next panels.** Screen against ledger 5, plus kstart's K1/K5 frames (8 + 19
   planned, including the 9 not acquired), the release aliases and the splitx B20 crosswalk (R45 #39).

## 2026-12-17 03:16 PST - T48: splitx DONE checked; reviewer R52 #41-42 applied; all targets closed [V, R, D]

* [V] splitx DONE at `e8ba747ad7d` (B31 at `cfa6e9d97ad`; the DONE commit changes only STATUS).
  * Its finalize-history line: `pt/codex-splitx tip=cfa6e9d97ad contains_old_base=no host_hits_in_history=0`.
  * My own read-only host screen of origin/pt/codex-splitx since the old base: 0 hits. The current
    base `bc5d056d9cf` is an ancestor, and the old base is not.
  * At the DONE tip, in my detached checkout:
    * `splitx.check --track P --at ce9c0a57054...` gives "gfx942 20 pairs; 252 ... agreed";
    * `splitx.check --track L --at 86ce461e8e5...` gives "gfx1201 29 pairs; 180 ... agreed".
* [R] Reviewer R52 #41 (`6800c25ba66`): "every magnitude understated" was wrong for absolute size.
  I recomputed from `ce9c0a57054:graph/splitx/primary/scores.json`:
  * Index 97 overstates the absolute size by 17.362 pp and misses the signed change by 29.644 pp.
  * Index 95 matches the absolute size within its floor (-.041 pp against 1.698) but misses the
    signed change by 12.681 pp.
  * Signed underprediction beyond the floor holds on 20/20. The registered score
    (`abs(predicted - observed) <= floor`) stays at 0/20.
  * T46 and T47 now say "every signed latency change underpredicted by more than its floor". My T21
    to splitx gets the same correction (T21a). Splitx's own B30 wording was already signed.
* [R] Reviewer R52 #42: T47's next-step 2 is qualified.
  * An underfill panel (long K, g=4) tests the missed g=4 speedup forecasts. It is not the only
    possible test of a split win.
  * On P, g=4 and underfill coincide: under is g=4, and near and full are g=2. The five measured full
    cases sit at T=S (304 = 304). Five outcomes are missing.
  * A resolved speedup in any valid stratum would be evidence there. The measured support has none.
  * No measurement is requested.
* [D] All steering targets are closed:
  * pt-codex-demand (item A): DONE at `5d07f81ac35`;
  * pt-codex-splitx (item B): DONE at `e8ba747ad7d`;
  * pt-codex-kstart: DONE at `bc5d056d9cf`, in the base.
  * Item C was closed in T9. The final verdict is T47, as corrected here.
  * Steering is DONE after finalize-history. Nothing is left to approve, and no device work is
    pending.
