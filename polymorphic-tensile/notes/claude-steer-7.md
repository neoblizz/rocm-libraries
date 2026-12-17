# Claude steering for graph-predict-7 (session graph-steer-7, pt/graph-steer-7)

Paths are relative to `polymorphic-tensile/`. `O/` = `shared/origami/` at repository root.

Tags:
* **[V]** read from source or metadata;
* **[S]** computed from structure only (no outcome);
* **[M]** committed measurement;
* **[R]** reported by another session's committed notes;
* **[H]** hypothesis;
* **[D]** steering decision.

**Role** (`orchestration/specs/graph-steer-7.md`): build ledger 7; approve each registered probe, constant set and
panel with explicit `APPROVED <step> <full SHA>` lines and an issued UTC; choose what mechanism comes next; check
direction against the graph-as-deliverable goal; write the final phase-7 verdict table.

**Targets** (`orchestration/specs/graph-predict-7.md`):
* pt-codex-underfill: items 1+2, the underfill cap and which arm carries the absolute error;
* pt-codex-chanphase: item 3, the per-page channel phase reader, then (only on a pass) the USO1 -> TIME price;
* pt-codex-detaxis: item 4, the preserved determinism axis from the graph, and the MI300X column-mode check.

Per-target steering text lives in each target's untracked `sessions/<name>/ORCHESTRATOR.md` (append-only). This file
records the decisions and their reasons. Approval ordering uses workstation clocks only; every heading time is the
workstation clock when the section is written.

## 2026-12-17 06:13 PST - T0: starting point, ledger 7, first decisions

### T0.0 Starting point [R]

Phase 6 closed in `notes/claude-steer-6.md` T16-T17 (merged at `14c50db3e9f`; phase-7 specs at `6cec8bbf141`).
* **Split magnitude.** ext+cost - zero = -.0452 [-.1387, +.0820] on 25 MI300X transfer UIDs: a gain over zero was not
  established. Signs 66/73; 1/73 within one floor.
* **Where the error is.** The clock-invariant before/after quotient is 1.380 (long4), 1.308 (bridge2), 1.103 (near2):
  the unsplit underfilled base is overpriced *relative to* the split endpoint. Which arm carries the absolute error is
  not identified (review-7 R16 #27; review-8 R1 #2).
* **USO1 -> TIME** is unpriced: the channel reader failed its zero-error falsifier (1,432 / 7,680 labels; errors start
  at 2 MiB in one allocation and 24 MiB in the other).
* **Determinism.** OFF never broke both axes on 175 gated bodies; USO1 passed both axes on all 46 natural bodies.

### T0.1 Ledger 7 [V]

* Tool `tools/steer7/exposure_ledger.py` (build, lookup, admit, disjoint); tests `tools/steer7/test_exposure_ledger.py`
  (10/10 pass). Ledger `graph/steer7/exposure-ledger.json`, sha256
  `d8415bec0cb5d692ff89814706ae48cc2b6ab530e6205702e3abdcf9db624907`, built from committed objects at base
  `6cec8bbf141`; a rebuild is byte-identical (tested).
* **Rule.** Ledger 7 = ledger 6 (sha256-pinned `918d7ca3...`, same admission rules, crosswalk and fail-closed parsing,
  loaded from `tools/steer6/exposure_ledger.py`) plus every phase-6 frame as HARD, registration = exposure:
  * splitcost C2 (`graph/splitcost/plan.json`, registered `d6719b7c22e`, 175 rows) and S1
    (`graph/splitcost/supplement.json`, `f15c794dc0a`, 12 rows): uid, symbol, body, macro, problem, tile and gfx1201
    index of all 187 rows; all 51 SOURCE problem keys (41 not run keys); all 51 kernels with their 57 declared alias
    UIDs. C16 (the test archive), C17 and C21 (the pattern) only score these rows.
  * usotail U2 (`graph/origami/usotail/{local,probe,panel}.json`, all registered `619fe78f46d`; 6 + 8 + 32 rows): the
    same keys, kernel bodies and all declared aliases (13 + 17 + 67 alias UIDs). U4, U6, U11 and U17 only gate or
    score these rows.
  * Each file is checked byte-identical to its registration commit.
* **Review-8 R1 #1 cross-check.** 187 C rows on 51 bodies, 41 source-only problems, 46 U rows. Across both studies
  97 bodies and 274 problem keys, exactly the reviewer's count; all 97 bodies and 274 problems are new hard keys
  relative to ledger 6 (tested).
* **No phase-6 outcome outside the frames.** Every UID in every phase-6 splitcost, usotail, edit and pattern file is a
  registered row or alias or already ledger-6 hard. The only exception is `graph/splitcost/inventory.json` (the C1
  candidate pool, 220 further UIDs, no outcomes): soft.
* **Soft tier.** Ledger 6 soft plus a JSON-aware scan of every tracked `data/`, `graph/`, `bench/` file at base
  (identity values under uid/symbol/body keys, problem and macro strings anywhere, gfx1201 indices), minus hard. Ledger
  6's soft tier overlapped its hard tier (508 of 511 soft UIDs were also hard); ledger 7 keeps the tiers disjoint.
  Every ledger-6 key, hard or soft, is in ledger 7, and ledger-6 hard is a subset of ledger-7 hard (tested).
* **Counts, hard tier, ledger 6 -> 7:** UIDs 529 -> 683, bodies 191 -> 288, symbols 489 -> 594, macros 267 -> 343,
  problems 635 -> 909, gfx1201 indices 138 -> 176. Soft (disjoint from hard): UIDs 175, bodies 125, symbols 605,
  problems 881, macros 77, indices 296.
* **[D] Reserved tier for item 3.** The 40 U2 probe and panel rows were gate-exposed (bitwise) but never timed.
  graph-predict-7 item 3 resumes the T13 tree "on still-untimed bodies", so `admit --reserved item3` admits exactly
  those rows (same id and full identity tuple) and only for keys that no other source makes hard. Any other use, a
  changed problem, a new id, or a U6 local row (timed) is a violation (tested).
* **[D] Admission policy, unchanged from phase 6.** Zero hard hits and zero declared soft hits; every target's
  registration also passes `disjoint` against the other targets' registrations on uid, symbol, body, macro, problem
  and index.

### T0.2 Approval protocol [D]

As in phase 6 (steer-6 T0.2): an exact plain line `APPROVED <step> <full SHA>` followed directly by
`issued <UTC>` (`tools/kstart/worker.py:authorize` parses them; each line must be unique). Silence never permits.
Steps: `probe`, `panel` (untimed gates), `acquisition` (probe timing or counters), `constants`, `freeze`. Remote
transport detached from the agent session, clock brackets on both clocks, never converted.

### T0.3 chanphase P1: the reader approved [V, D]

* **[V] Checks** on an archive of `origin/pt/codex-chanphase`: `chanphase.test_phase` 8/8; `run.plan()` and
  `run.projection()` re-encode byte-identically to `graph/origami/chanphase/reader.json` (sha256 `d5201b8d...`) and
  `graph/edits/codex-chanphase-reader.json`; 5,824 sites, 5,254 distinct nonzero challenges. P2 (`d46d4beb259`) adds
  a descriptive comparator and tests only.
* **[S] Why the falsifier is informative.** The law is channel = anchor(page, XCD) XOR L(offset in page), with L the
  19 frozen U13 columns for byte bits 2-20 (bits 8-11 and 15-18 carry them). The 16 stripes per page set bits 8-11 and
  17-20 from the lane index; through L that is a rank-4 GF(2) map, so a correct law shows all 16 labels per page and
  XCD. Anchors are never scored. A fresh allocation makes the page phases out-of-sample.
* **[D] `APPROVED probe` and `APPROVED acquisition 6dc7bf9ac42c00d5f6d32d1e7c1673358a4b66c0`, issued
  2026-12-17T14:06:58Z.** File birth and mtime 06:06:58 PST. Scope: the single registered reader run on bare MI300X
  GPU 1; no GEMM, no timing. Conditions: permit published before launch; one attempt (a pre-data failure needs a new
  line; once a counter record exists the outcome stands); raw before decode; a failure stops item 3 with
  "unpriced: per-page phase not identified"; a pass leads to a GEMM registration with live per-buffer phase reads,
  the phase-6 price law (relative after-only multiplier, T15), the pad rule, the 2x2 counter probe and four frozen
  forecasts. The ORCHESTRATOR heading first read 06:15; a correction line was appended at 06:07:04.

### T0.4 underfill: the mechanism to register [V, H, D]

* **[V] Where stock Origami prices underfill.**
  * DRAM: `O/src/origami/gemm.cpp:compute_mem_bw_from_occupancy` returns min(1, a CU^2 + b CU + c). gfx942 uses
    (0, .015, 0) and gfx1201 (0, .17, 0) (`O/include/origami/hardware.hpp:get_arch_constants`). The DRAM fraction
    saturates at 67 active CUs on gfx942 (of 304) and at 6 on gfx1201.
  * L2: the GEMM memory latency uses `l2_bw = mem1_perf_ratio * active_cus / N_CU` while loads scale with
    active_cus (`O/src/origami/gemm.cpp`, the "L2 latency (bandwidth-limited by CU occupancy ratio)" block).
  * Below saturation, both laws give each active CU a fixed share of the device peak however idle the rest is.
* **[H]** A per-CU ceiling (Little's law: outstanding lines per CU x line bytes / latency) lets a sparse grid draw more
  per CU than its 1/N share. If so, Origami overprices the underfilled base, and the predicted split gain is too large,
  which is the sign and the strata of the C16 error.
* **[D] Required registration** (underfill T0): one constant per arch, b_cu, with bw(active) = min(peak, active b_cu)
  on the roof(s) named before data from Origami's own per-row roof activity; term-off identity; a probe of unsplit
  incumbents at fixed K and body with T/S from about .03 to 1 plus a full-fill reference per body in the same blocks;
  the clock-invariant probe quotient q = (pred/obs)_level / (pred/obs)_reference; the stop rule evaluated **out of
  fold** (leave one body out), because a fitted constant always shrinks its own in-sample quotient; arm
  identification from same-block busy cycles on MI300X, never by changing clocks on the shared node; H1 =
  ext+cost+cap - zero, then H2 = ext+cost+cap - ext+cost in fixed sequence. Endorsing the cap needs H1 and H2.
* **[V] Pool warning.** `graph/splitcost/inventory.json` lists 33 available gfx942 BF16 Equality kernels; 29 are C2/S1
  bodies and the rest are inventory-exposed (soft). A new split panel probably needs another dtype or layout; then the
  transfer of F, R and W (fitted on BF16 TN/NN probe kernels, constants in cycles per FP32 partial byte) is an
  assumption to state, with the stratum labelled.

### T0.5 detaxis: the prospective test must break the confound [R, D]

* **[R]** D0 (`55fcc9a9d6b`) registered the rule before the replay: mapping 0 (M driver) predicts columns invariant;
  mapping 1 (N driver) predicts rows invariant; a single effective start predicts both; the driver axis is at risk,
  not required to fail. D1 (`445458900f9`): no failure of a predicted invariant axis in 129 usable cases; 91/109
  active cases differ on the driver axis, 18 on neither, 20 single-start; 9 K8 cases have no observation.
* **[D]** Accepted as a retrospective consistency check only (all A6/K1/K8 inputs are TN with known outcomes); I will
  replay it before citing it. The prospective test (detaxis T0) crosses layout (TN, TT, NN, NT as available) with
  driver (M, N), adds a single-start stratum, chooses bodies by a pre-declared rule over the release inventory, freezes
  each body's predicted invariant axis from its serialized solution and actual packet, and gates both OFF and USO1
  arms. Any mismatch on a predicted invariant axis falsifies the rule. Priority cells are the ones history lacks: TT
  with an M driver, NN and NT with both drivers.
* **[D] Column mode.** After the axis registration: MI300X bitwise gates and a frozen-forecast timing check for
  `pt/handoff-uso2-start-count` (tip `5ecc792883c`, E1g) against OFF and USO1 on the same bodies; the handoff note
  `handoff/uso2-start-count.md` is updated on pt/codex-detaxis, the handoff branch only fast-forwarded if the patch
  changes.

### T0.6 GPUs [D]

* Local gfx1201 (gpu-lock, short batches): underfill's gfx1201 probe first, detaxis local gates (new N-driven bodies, a
  separate pre-declared stratum) interleaved.
* Bare MI300X node: underfill GPU 0, chanphase GPU 1 (as registered), detaxis GPU 2; one visible, attested GPU per
  process; no clock or power changes on the shared node.

### T0.7 Direction against the goal [D]

* Item 1 targets the base-time term that phase 6 located (relatively) in the split edge's error; a cap that passes H1
  and H2 becomes a priced `GRID_FILL -> MEM_BW -> TIME` modifier on every edge whose edit changes the active CU count
  (split, Stream-K, tile changes), not only the split.
* Item 3 is an input-identification step: a pass reopens the `K_START_SPREAD -> POW2_K_ALIAS -> L2_SERVICE -> TIME`
  price; a fail closes it for MI300X with an explicit reason.
* Item 4 is the cheapest route to determinism without USO1's cost: if the preserved axis is predictable from the
  graph's own derivation edge, row-only or column-only callers keep stagger.

## 2026-12-17 06:17 PST - T1: chanphase P5 re-approval, detaxis D2, review-8 R2-R3, ledger 7 announced [V, R, D]

* **Ledger 7 announced** to all three targets (T1 in each ORCHESTRATOR.md, 06:14:07 PST) with commit
  `22a3ab2d44c`, the sha256, the admit and disjoint commands, and the reserved-tier rule.
* **[V] chanphase P5 (`2ed0010eb4b`).** The T0 transport ended before READY: the reader binary needed GLIBC_2.38 on
  a glibc 2.35 node (`graph/origami/chanphase/reader-prelaunch.json`: zero dispatches, no counter record, no clock
  exchange). That is T0 condition 2. The ABI rebuild compiles identical source to identical assembly; on an archive of
  the pin, `chanphase.test_phase` + `test_readout` pass 10/10, `reader-abi.json` and its edit re-encode
  byte-identically, and `run.original()` confirms the plan differs from P1 only in `binary`.
  **[D] `APPROVED probe` and `APPROVED acquisition 2ed0010eb4bd8fdcdabece915233b145b0685306`, issued
  2026-12-17T14:15:10Z** (file mtime 06:15:10.98 PST). Same scope and conditions as T0; the T0 lines are spent.
* **[R, D] Review-8 R2 #4 (rank limit).** Only 16/256 pages span the 19 low address bits; on 136 pages byte bits 8 and
  17 never differ among the challenges. Accepted as an identification limit: P1/P5 stay frozen, and a pass supports
  predictions on sampled sites only, under a common low-bit law. For the GEMM step after a pass, steering prefers to
  MEASURE the channel of every address the price uses on the live buffers, with the law only as a cross-check.
* **[V] detaxis D1 replayed** on an archive of `origin/pt/codex-detaxis` (`detaxis.retro`, `detaxis.test_axis`
  4/4): 129 tested, 9 missing, 0 violations; the edit record digest `cc582728b660...` equals the reviewer's (R3).
  Counts: A6 M-rows 25, N-cols 59, N-neither 7, single-start 20; K1 M-rows 3, M-neither 4, N-cols 1; K8 M-rows 2,
  M-neither 5, N-cols 1, N-neither 2, missing 9. Retrospective only.
* **[D] detaxis D2 (`20de24cbd8d`) accepted as the selection rule.** The bit-29 flip is a controlled rewire of
  StaggerUMapping on the same body (bit 29 is mapping bit 0: `(staggerUMapping & 7) << 13` in the StaggerU field,
  shifted by `kInternalArg0StaggerUShift = 16`, `projects/hipblaslt/tensilelite/include/Tensile/ContractionSolution.hpp:904`),
  so the crossed arms test the derivation edge causally, separately from the natural OFF frequency (review-8 R2 #3).
  Panel-grant conditions (detaxis T2): screened cohort with per-cell counts; per-arm frozen predictions with the
  effective start count after the clamp; CPU packet A/B (natural = release, flip = bit 29 only, USO1 zeroes the
  field); D2's gate rule; bare GPU 2.
* **[R, D] Review-8 R3 #5 adopted for underfill** (underfill T2): record T/S over resident slots and the active-CU
  fraction per arm, Origami roof activity before timing, a registered minimum of cap-sensitive points (else "not
  identifiable"), the cap stated as additional per-CU service. [V] Origami's ext path prices grids just above C as two
  waves (`num_timesteps = ceil(grid / n_cu)`, `O/src/origami/gemm_extensions.cpp` near line 470); such rows are
  flagged as their own stratum so b_cu does not absorb a wave-quantization error.
* **[R] underfill** is building the FP16 NN Equality gfx942 table on CPU (27 preliminary candidates) and screening
  against ledger 7; no registration yet.

## 2026-12-17 06:20 PST - T2: chanphase P7 invalid capture; one outcome-blind replacement [V, D]

* **[V]** P7 (`8edbb1d3770`, `graph/origami/chanphase/reader-rejected.json`): the P5 run exited 1 with
  "REJECT dispatch sequence" at ordinal 423 of 5,824 (422 CHECK lines; an unbound counter file with 421 DISPATCH
  headers, 774,144 bytes, kept as `orphaned_bytes`); status 1, null pmc. Device-clock window 14:15:14.996-14:15:17.536.
  Under the frozen validator it is an invalid capture. chanphase stopped and quarantined without decoding labels,
  which was correct under T0/T2 as written.
* **[D] Clarification of T0 condition 2** (chanphase T3, 06:20 PST). The rule "once any counter record exists, the
  outcome stands" forbids outcome-driven retries. P7 has no hypothesis outcome: the refusal comes from dispatch
  metadata and no label was decoded. One replacement attempt is allowed after (1) a metadata-only diagnosis (CHECK
  lines and DISPATCH header fields, never counter matrices), (2) a registered harness-only fix on a new pin with a CPU
  test reproducing the failure mode (sites, masks, thresholds, falsifier, forecast and scoring unchanged), (3) a fresh
  allocation in a new process; a second invalid capture stops item 3 ("two invalid captures"). (4) The orphaned P7
  bytes stay undecoded until the replacement is scored, then are decoded once with the frozen scorer on sites whose
  anchor and challenge were both captured, reported descriptively, never used to rescue or replace.
* **Why** [D]: stopping item 3 on a harness fault would end the only route to an MI300X USO1 -> TIME price at the cost
  of about 35 s of device time; the decision is made before anyone has seen a label, so it cannot select on outcome.

## 2026-12-17 06:30 PST - T3: ledger 7 revision 2, the FP16 NN pool, the replacement as an amendment [V, D]

### T3.1 Ledger 7 revision 2 (review-8 R4 #7-#8) [V]

* R4 #7 accepted: the reservation is withdrawn. graph-predict-7 asks for fresh kernel-disjoint timing bodies AND all
  U17 exclusions. The 40 U2 probe/panel rows were gate-exposed and named in a phase-6 frame, so they are hard with no
  exemption. If the reader passes, item 3 times only a fresh disjoint cohort. chanphase never used the reservation.
* R4 #8 fixed in `tools/steer7/exposure_ledger.py`:
  1. `--reserved` is removed, and argparse rejects it.
  2. `admit` fails on any soft hit, declared or not (`SOFT`). `lookup` only warns.
  3. `disjoint` validates each file the way `admit` does: complete tuple, 64-hex build, unique ids, ledger-6
     crosswalk. It needs at least two distinct files and keys an index by (arch, build, index), because indices are
     release-local.
* Rebuilt `graph/steer7/exposure-ledger.json`:
  * schema 7.2, sha256 `55a3897b33e23a0090f60c2a351c6f4a2b7511f9017acfda289c617033d38e3b`, base 6cec8bbf141, 664 files.
  * The hard and soft key sets are byte-identical to revision 1 (`d8415bec...`). Only the `reserved` section and the
    tier/rule text change.
  * Tests: 11/11 in 46 s. New cases: no reservation; a declared soft hit still fails; `disjoint` rejects `[{}]`,
    id-only, partial, duplicate-id, single-file and same-file input; an equal index matches only within one build.
* Review-8 R5 #1's executable comparison (`--ledger 22a3ab2d44c`) counts both tiers together. Each total equals
  hard+soft here:

  | key | R5 #1 total | hard + soft here |
  |---|---|---|
  | bodies | 413 | 288+125 |
  | UIDs | 858 | 683+175 |
  | symbols | 1,199 | 594+605 |
  | typed macros | 420 | 343+77 |
  | problems | 1,790 | 909+881 |
  | tiles | 265 | 259+6 |
  | local indices | 472 | 176+296 |

  MI300X indices are not keys here. `admit` requires the complete tuple, so uid, symbol and body carry the screen on
  MI300X. The reviewer's release-qualified MI300X indices add a cross-check, not a missing exclusion.

### T3.2 The FP16 NN pool [D]

* Underfill F1 (`2bbbbea84ce`) asked steering to keep its candidates and aliases out of detaxis D2. Decision: two
  pools go to underfill, as its frozen cohorts:
  * MI300X FP16 NN plain Equality.
  * local gfx1201 BF16 TT GridBased.
* Detaxis D2 excludes every underfill frame as a whole frame: every row of `graph/underfill/CANDIDATES-*.json` and
  every plan alias, by uid, symbol, body, macro and problem. D2 fills NN cells from other in-scope families or reports
  them empty. An empty cell is a reported gap. It is never filled by relaxing a rule.
* The joint frame (R5 #1, "check the joint frame next"): before any timing grant, `tools/steer7/exposure_ledger.py
  disjoint` must pass over the complete candidate files of every target that times kernels. Each file must also pass
  `admit` against revision 2.

### T3.3 The chanphase replacement is an amendment (review-8 R5 #11) [D]

* P8 (`94b6d19df87`) stays the outcome of the P1/P5 registration: invalid capture, zero labels, USO1->TIME unpriced.
  The replacement is an explicit amendment. It does not complete the original attempt, and its result is reported
  beside P8, never instead of it.
* The replacement must meet T2's conditions and R5 #11's:
  * a new registration with exact grants, and a CPU fault test;
  * identical sites, masks, thresholds, falsifier, forecast and scoring;
  * no label looked at before the replacement;
  * a new process and allocation;
  * raw bytes and sha256 published before decode.
* No rescue from the partial P7 file. `phase.decode` rejects it, and any later partial diagnostic gets its own name
  and never counts as a frozen full replay. A second invalid capture stops item 3.

### T3.4 Correction to T0.7 (review-8 R4 #9) [D]

* T0.7 claimed too much. It said a cap passing H1 and H2 becomes a priced modifier on every edge whose edit changes
  the active CU count.
* A passing cap is priced for the split edge it was tested on. Transfer to Stream-K, tile changes or any other
  active-CU edit is a hypothesis. It needs its own frozen forecast and its own test.

### T3.5 STATUS currency (review-8 R5 #11, last sentence) [D]

* At the reviewer's fetch, STATUS lagged T2 by one commit. From now on, every notes round updates STATUS.md in the
  same commit.

## 2026-12-17 06:47 PST - T4: chanphase P10 approved and P13 accepted; underfill gates and the MI300X leverage gap; detaxis D3 approved; ledger tool 2.1 [V, D]

### T4.1 chanphase: P10 approved, then P13 ends item 3 unpriced [V, D]

* P10 (`4c6e09ffbaf`) was checked on CPU from a git archive:
  * 13/13 `chanphase.test_fence`, `test_readout` and `test_phase` pass.
  * `fenced.json` differs from P5's `reader-abi.json` only in `compiled` and `binary`. `fence.source()` hashes to
    `compiled` (`3781dcb6...`).
  * The edit differs from P5's only in its evidence pointer.
  * The fence is host-only. It arms one ordinal, claims dispatch 3i-2 once, flushes, and waits for completion before
    `stop_context`, with a 2 s deadline.
  * `receipt()` enforces raw-before-decode. `replacement.projection()` keeps `predicted_delta` unchanged.
* Grant: `APPROVED probe` and `APPROVED acquisition` on `4c6e09ffbafef45a0a49cbdf6a9eeb35bca282e3`, issued
  2026-12-17T14:33:46Z. It was an amendment beside P8 (T3.3), with a second invalid capture stopping item 3.
  Review-8 R7 #11 independently confirmed the device assembly (`83aed9f1430c...`).
* The run went in this order: grants published at `640f4a1743f`, raw bytes at `c757f3efc25`, then P13
  (`e288d1b1890`, test `d2d90ce4af1`).
* P13: all 5,824 tags were checked. One matrix of 11,648 is below the frozen floor of 155,648 events per metric:
  * TCC_REQ at ordinal 5,436 (stripe, C, page 120): 480 events on XCD 7 against 19,954 on each of XCDs 0-6.
  * TCC_READ is normal on all eight XCDs.
  * Steering's CPU replay of `chanphase.invalid` reproduces `fenced-invalid.json` (`13b2a115...`) and the stop edit
    (`aa15f431...`). 14/14 tests pass.
* [D] Item 3 verdict: "USO1 -> TIME unpriced on MI300X: per-page channel phase not identified (two invalid
  captures)". There is no third attempt. PAGE_PHASE is not installed and the T13 gates stay closed.
* [D] One separately named, support-restricted descriptive decode of P10 is allowed. It excludes C page 120 and
  cannot price or change P13. Its only purpose is to tell the next phase whether the law or only the reader failed.
  P7 stays sealed.
* chanphase closes after review-8 verifies P13 and its verdict. GPU 1 is released.

### T4.2 underfill F2: gates approved; the registered L2 cap has no leverage on MI300X [V, D]

* F2 (`ba0e51b3f13`), checked on CPU:
  * `underfill.design` reproduces `codex-underfill-probe-freeze.json` byte-identically (`62c91001...`).
  * `roof.cpp:Roof::price` implements min(P, A*b_cu) in a copy.
  * Admit on ledger 7 revision 2: 138 and 114 candidates, 0 VIOLATION, 0 SOFT. The joint disjoint check passes.
* [V] Leverage. F2's own frozen peak-service bound (b_cu = P) moves the 72 underfilled probe prices by these |log|
  ranges:

  | arch | min |log| | max |log| | tiles compute-bound per K iteration at fair share |
  |---|---|---|---|
  | gfx942 | 0.00010 | 0.00265 | 72/72 |
  | gfx1201 | 0.0449 | 0.5806 | 12/72 |

  * Review-8 R6 #14 reached the same numbers independently.
  * Steering's estimate from the per-iteration roofs terms puts every gfx942 panel arm's leverage at about zero.
  * So the L2-only cap cannot explain the phase-6 base quotients (1.10-1.38) on MI300X in Origami's own terms.
  * F2's "sensitive" threshold of 1e-10 lets a noise-level pass through the strict stop.
* Grant: `APPROVED probe` and `APPROVED panel` on `ba0e51b3f138cc642c39656fae5872a5964f22c6`, issued
  2026-12-17T14:38:54Z. It covers untimed bitwise gates only: gfx1201 locally under gpu-lock, gfx942 on bare GPU 0.
* [D] Before any acquisition grant, F3 must register:
  1. A leverage floor of |log| >= 0.02 on the peak-bound change. Any floor in [0.003, 0.044] classifies the points
     the same way. gfx942 then has 0/72 sensitive points, and item 1 on MI300X is "not identifiable" on CPU.
  2. A stop at either boundary.
  3. Panel bounds computed on CPU.
  4. Item 2 as the MI300X deliverable, independent of item 1's stop. Per-arm predicted cycles are frozen for every
     probe level and both arms of every panel pair. The report gives cycles, time and effective clock per arm, and
     the panel score is descriptive only.
  5. Any gfx1201 b_cu labelled "service-or-clock", because local runs have no counters.
  6. The estimator committed with a synthetic test before timing.
* The leverage floor only makes the predeclared strict stop stricter, and it is fixed before any data. Review-8 R6
  #14 asked to keep the strict stop and noted that a tiny pass is not identification; this does both.
* Review-8 R6 #13 limits the wording: probe folds are body-held-out, not macro-held-out.

### T4.3 detaxis D3: axis panel approved for bitwise gates [V, D]

* D3 (`8c3216f0dac`) and D4 (`ea38693af14`), checked on CPU:
  * `detaxis.test_axis` + `test_frame`: 11/11.
  * `detaxis.cpu axis` reproduces `cpu-axis.json` (`2c7dd20e...`).
  * Admit on revision 2: 34 candidates, 0 VIOLATION, 0 SOFT.
  * Joint disjoint with underfill's two files: 0 shared keys.
  * The worker binds physical GPU 2.
* Every T2 panel condition is on origin: cell counts, per-arm predictions, CPU packet A/B (68/68 identical on three
  builds; the flip is a bit-29 XOR), and the gate rule.
* Grant: `APPROVED panel 8c3216f0dac3f1f2ec6fc3a640061dda46648447`, issued 2026-12-17T14:42:05Z. It covers 94 arms
  of bitwise gates, with no timing.
* [D] A discrimination rule is fixed before any data. A pass supports the driver-axis mechanism only if at least one
  multi-start arm breaks its unprotected axis under each driver. Without that, the driver is recorded as "held,
  non-discriminating" and gets no recovery pattern.
* Flips are a mechanism probe, not a product mode. NN is a thin cell.

### T4.4 Ledger tool revision 2.1 (review-8 R6 #12, R7 #15) [V]

* The ledger bytes are unchanged (sha256 `55a3897b...`). Only `tools/steer7/exposure_ledger.py` changes.
* R6 #12: lookup, joint checks and counts normalize the soft tier's Tensile spellings, HHS to f16 and BBS to bf16.
  * The R6 fixture (`gfx1201|f16|128|128|16`) now fails as SOFT.
  * Normalized macros: 343 hard and 24 soft-only, which matches review-8's 367 = 343 + 24.
* R7 #15: in `disjoint`, an index shared by different identities prints INDEX-ONLY (compare the device mapping
  digests) and does not fail. The same kernel in two files still fails on uid, symbol and body.
  * `admit` still fails closed on an index hit, with a hint when the index is the only hard key.
* Tests 12/12. All three cohorts re-admit with 0 VIOLATION and 0 SOFT. Joint check: 0 shared keys, 0 index-only
  collisions.

### T4.5 Direction [D]

* Item 1 on MI300X: the registered mechanism, a per-CU L2 share, is not what limits underfilled FP16 tiles in
  Origami's own terms. The base quotients must come from elsewhere. Candidates, all hypotheses:
  * the engine clock under underfill;
  * the compute term's issue efficiency at low residency;
  * split-arm underpricing.
* Item 2's per-arm cycles against time separates the clock from the other two. That is the MI300X deliverable now.
* gfx1201 can identify a cap, but only as "service-or-clock".
* Item 3 is closed unpriced. The next step is a support-robust reader or direct per-address channel measurement.
* Item 4: D3 gates are approved. Column mode (E1g) comes next.
* GPUs:

  | GPU | user |
  |---|---|
  | 0 | underfill gates |
  | 1 | free (chanphase done) |
  | 2 | detaxis gates |
  | local gfx1201 | underfill gates, under gpu-lock |

## 2026-12-17 06:54 PST - T5: chanphase DONE verified on CPU; detaxis E1g column panel approved [V, D]

### T5.1 chanphase closed (`fa6fd7232fd`, Phase: DONE) [V]

* Review-8 R8 #16 (`b40a361ee4a`) independently verified P13 with its own decoder: exactly one short matrix out of
  11,648, TCC_REQ 7 x 19,954 + 480 = 140,158, and both digests.
* P16 (`ba04e36be21`) fixed the restriction before the one look: keep a page only if its anchor and every site
  meet the floor on both metrics. That excludes C page 120, 20 dispatches.
* P17 (`7b4d050057f`) is the descriptive result on 255 pages:
  * 0/41,888 challenge labels wrong and 0/2,504 anchor rechecks wrong.
  * Minimum peak shares are 0.9767 (TCC_READ) and 0.9748 (TCC_REQ).
* Steering's replay: from an archive of `fa6fd7232fd`, without writing to the target's data directory,
  `fenced.receipt` plus `descriptive.describe(phase.decode(pmc))` equals the published `p10-descriptive.json` scorer
  output and first errors.
* Interpretation (descriptive, post-refusal, not a pass):
  * On every fully supported page, the frozen page-anchor law labelled all challenges correctly. What failed was
    counter capture, not the law.
  * That moves the next attempt toward a support-robust reader on a fresh allocation, not a new law.
  * It says nothing about other allocations, unsampled offsets or time.
* Item 3 verdict stands: "USO1 -> TIME unpriced on MI300X (two invalid captures)". 1 of 3 targets DONE.

### T5.2 detaxis: D3 gated, E1g column panel approved [V, D]

* D3 receipts are on origin before decode (`a1e5b0495dd`, `axis-raw.json` `14a8692e...`).
  * Brackets on December 17: workstation 14:42:43-14:50:40, device 14:41:51-14:49:49 UTC.
  * Six detached batches; no retries, no timing.
* D5 (`d86a15c8791`) registers the E1g column-mode panel:
  * 16 texts: TT and NT, each with 2 exact, 2 rounded and 4 re-aim-only controls.
  * The real mode-2 API arm on the handoff build.
  * Predictions: every OFF arm is N/mapping 1/rows, every USO1 arm has one start and both axes, every E1g arm is
    M/mapping 0/columns. E1g starts go 8 -> 8 (exact) and 7 -> 8 (rounded).
* Steering's CPU check:
  * The tests pass. `detaxis.cpu column` reproduces `cpu-column.json` (`4a24abf5...`).
  * Admit with tool 2.1: 16 candidates, 0 VIOLATION, 0 SOFT.
  * Joint disjoint over the column, axis and both F1 files: 0 shared keys, 0 index-only collisions.
* Grant: `APPROVED panel d86a15c8791da199b0d04f933e6abf7a7be04ac9`, issued 2026-12-17T14:54:00Z. It covers
  bitwise gates only, on bare GPU 2.
* [D] Conditions:
  * D3 is decoded and its verdict published before E1g is decoded.
  * Zero protected column breaks on all 16 E1g arms is the bitwise acceptance for `pt/handoff-uso2-start-count`.
  * Row breaks are reported per stratum. If there are none, the result is "held, non-discriminating", with no
    mechanism credit.
  * E1g timing needs its own registration.

### T5.3 GPUs and waiting [D]

* GPU 1 is free (chanphase DONE), and GPU 2 now runs the E1g gates.
* Underfill has not pushed since F2 (06:26:56), and the local GPU is idle. The underfill gates and F3 are the next
  underfill deliverables. If underfill is still silent next round, steering asks for the gate batches first.

## 2026-12-17 06:59 PST - T6: detaxis D7 accepted, recovery pattern authorized; E1g gated; underfill asked to run its gates [V, D]

* D7 (`618a3e10325`) is the D3 prospective verdict. Review-8 R10 #19 (`f343502096b`) reproduced it from raw.
  * 0/136 protected axes broke, over 94 arms on 34 texts, with none missing.
  * Discrimination under both drivers: M broke rows on 23/26 multi-start arms, N broke columns on 18/26. Natural
    arms only: 1/2 M and 18/24 N.
  * In 17 matched pairs, flipping bit 29 moved the difference from columns to rows.
  * NN is non-discriminating.
* [D] The T3 condition 4 requirement is met for TT, NT and TN. Detaxis T5 authorizes one driver-conditioned
  recovery pattern, in both forms (graph pattern plus handoff note), scoped to:
  * MI300X, FP16/BF16, TT/NT/TN, the D2 shape range;
  * OFF preserving the non-driver axis, with the natural driver read from the solution's own parameters;
  * NN excluded;
  * the M side stated as resting mostly on within-body flips;
  * no time claim, and no claim that the other axis must fail (R10 #19).
* E1g column gates ran (16 envelopes, `column-raw.json` `2c84f4e9...`). Steering requires two things, in order:
  1. the review-8 R9 #17 offline consistency check (equal same-pattern digests must have equal counts);
  2. the D5 verdict, before any freeze or acquisition request for the D8 timing check.
* Underfill: no push since F2 (06:26:56), and the local GPU and GPU 0 sit idle. Underfill T4 asks it to run the
  approved gates now, local first, and to register F3, keeping the item 2 arm-cycle study separate (review-8 R9).
  It states the folds as body-held-out (R6 #13), pins tool 2.1, and asks before using the free GPU 1.

## 2026-12-17 07:06 PST - T7: detaxis E1g accepted; the underfill session has stopped; item 1 on MI300X is decided on CPU [V, D]

### T7.1 detaxis D9: the E1g column gate passes [V]

* D9 is `286ee3b3583`. Review-8 R11 #17/#20 (`202206a66c7`) verified it. Steering replayed `detaxis.gates column`
  and `detaxis.gates axis` from an archive of `286ee3b3583`; both reproduce the edits:
  * `codex-detaxis-column.json` `cb4e3b48...`
  * `codex-detaxis-axis.json` `9284a637...`
* The R9 #17 decoder hole (equal digests with unequal counts) is closed, and D7 still reproduces byte for byte.
* E1g results, on the real mode-2 API on the handoff build `5ecc792883c`:
  * 0/64 protected checks broke.
  * Columns held on 16/16 E1g arms, and rows differed on all 16.
  * USO1 held both axes on 16/16. OFF held rows on 16/16 and broke columns on 15/16.
  * Handoff acceptance and discrimination both pass.
* No cap claim: there is no same-body plain re-aim comparator (R11 #20).
* Next for detaxis:
  * the driver-conditioned pattern and handoff note (T5);
  * the E1g timing freeze, then acquisition (D8).

### T7.2 The underfill runner has stopped [blocker]

* `codex-underfill.runner.log` records 12 rounds. The runner finished at 06:32:54 with Phase BUILD.
* Rounds 2, 4, 5 and 8 each lasted under 30 s, and rounds 1-10 all ended by 06:10. The session spent its rounds
  waiting for grants: steering T0 arrived at 06:07 and the gate grants at 06:38.
* Its last push is F2 at 06:26:56. The gates are approved but have not run, and F3 is not registered.
* Review-8 R11 #22 records the stale tip.
* Steering cannot restart another session: that needs `orchestration/stop.sh codex-underfill --kill` and then a
  launch. This is a blocker for the orchestrator.
* A relaunch brief (underfill T5) lists the order of work: gates, F3, acquisition requests. It also tells the
  session not to end a round only to wait for steering.

### T7.3 Item 1 on MI300X is decided on CPU [V, D]

* Two independent computations on F2's frozen inputs agree: steering's T4.2 and review-8 R6 #14 and R11 #21.

  | quantity | bound | review-8 R11 #21, gfx942 panel |
  |---|---|---|
  | largest movement of any underfilled probe price | \|log\| 0.00265 | |
  | tiles compute-bound per K iteration at fair share | 72/72 | |
  | largest bound on any panel pair's log ratio | 0.00613 | 0/36 pairs >= 0.02 |

* Under the registered stop rule with the T3 leverage floor (0.02), item 1 on MI300X stops before any timing:
  "not identifiable". The per-CU L2 share is not what Origami says limits these FP16 tiles, so the cap cannot
  explain the phase-6 base quotients (1.10-1.38).
* What remains open in items 1+2 needs a running underfill session:
  * the gfx1201 cap. Its tiles are L2-bound, with |log| leverage 0.045-0.58, and 6/18 panel pairs reach >= 0.02.
    The result would be descriptive and "service-or-clock".
  * the MI300X arm identification (item 2). Per-arm busy cycles against time would separate clock from cycle
    errors.

## 2026-12-17 07:10 PST - T8: detaxis E1g timing approved; the forecasts tie at 0% [V, D]

* D10 (`e0185f5936c`) freezes E1g, OFF and USO1 forecasts on the 16 accepted E1g bodies:
  * freeze `31338cf2...`, projection `codex-detaxis-forecast.json`;
  * stock, extended and zero all give 0% for E1g/OFF and E1g/USO1;
  * the extended trace changes L2 miss bytes on 12/16 bodies, but not the price.
* D11 (`d0792b6b29d`) binds the request. Steering's CPU check, from an archive of `d0792b6b29d`:
  * the tests pass, 20/20;
  * the permits are ordered panel, freeze, acquisition;
  * `approved_gates` binds D9 and the frozen forecast.
* Grant: `APPROVED freeze` and `APPROVED acquisition` on `e0185f5936cde3a022deb5325022e218e4f48326`, issued
  2026-12-17T15:10:10Z. Bare GPU 2, under the D8 protocol.
* [D] Because the forecasts tie exactly, the run cannot rank the models. It is the measured perf evidence for
  `pt/handoff-uso2-start-count`: E1g/OFF and E1g/USO1 costs with floors, and USO1/OFF as context.
* [D] Then detaxis closes out:
  * the driver-conditioned pattern;
  * the handoff note in both forms;
  * the item 4 verdict;
  * finalize-history, then DONE after review-8.
* Underfill is still stopped. It has had no push since 06:26:56, and its runner finished at 06:32:54 (T7.2).

## 2026-12-17 07:17 PST - T9: correction to T7.3 (review-8 R12 #23); detaxis E1g timing captured [V, D]

### T9.1 Correction to T7.3 [D]

* T7.3 extrapolated the F1 bound (phase-7 FP16 NN Equality) to the phase-6 C16 bodies (BF16 NN/TN) and said the
  cap "cannot explain the phase-6 base quotients". That claim is wider than the evidence.
* Review-8 R12 #23 replayed F2's same L2-share term directly on C14/C16. It is retrospective and fits no labels.
  * It cannot remove any of the three **median** discrepancies:

    | transfer | median Q | median interval |
    |---|---|---|
    | long4 | 1.380 | 1.3795-1.3800 |
    | bridge2 | 1.308 | 1.2999-1.3079 |
    | near2 | 1.103 | 1.0759-1.1032 |

  * On individual bodies its leverage is much larger: largest |log| bounds .338, .392 and .164. 7/75 per-body
    intervals contain 1.
* Corrected statements:
  * The L2-only cap cannot account for the median phase-6 discrepancies.
  * Item 1 on MI300X is "not identifiable with the registered F1 probe", because that cohort has no leverage. It is
    not "no effect on MI300X".
* A leverage-screened fresh probe, selected on CPU by a fixed |log| >= 0.02 rule before any timing, would make the
  MI300X cap testable. Underfill T6 records that option for a relaunch.

### T9.2 detaxis E1g timing [V]

* Review-8 R12 #24 reproduced D10, including the freeze `31338cf2...` and the projection.
* D12 (`f9cf8b7b104`) captured the 16 E1g timing receipts and published them before scoring:
  * `time-raw.json` `aa01bf40...`
  * bare GPU 2, batches of 6, 6 and 4, no retries
  * device brackets 15:10:12-15:12:14 UTC
* Detaxis re-ran ledger tool 2.1 admit and the joint disjoint check: 0 hits, 0 shared, 0 index-only.
* Scoring is next.

## 2026-12-17 07:24 PST - T10: detaxis D13 (E1g cost) and D14 (preserved-axis pattern) accepted; optional local column-mode run [V, D]

* D13 (`17c09c41638`): review-8 R13 #25 independently reconstructed it from D12. The runs are hot replay on MI300X
  bare GPU 2, 16 UIDs, 9,216 timed calls.

  | contrast | median | floor | signs | magnitudes |
  |---|---|---|---|---|
  | E1g/OFF | -0.213% | 2.52 pp | 15/16 unresolved | 0/16 resolved |
  | E1g/USO1 | -0.193% | 2.29 pp | 15/16 unresolved | 0/16 resolved |
  | USO1/OFF (context) | +0.095% | 2.44 pp | 15/16 unresolved | 0/16 resolved |

  * The three forecasts tie, so there is no model ranking and no parity claim.
  * USO1 costs nothing measurable on these MI300X keys. Column mode's MI300X value is the bitwise column guarantee
    (D9), not speed.
* D14 (`8722da80f41`) adds `graph-core-uso1-preserved-axis.json` and `handoff/preserved-axis.md`.
  * The pattern is correctness-only and unpriced, and uses the natural driver only.
  * NN is excluded. Without NN: 0/120 protected breaks on 85 correlated arms, 30 bodies.
  * The M side rests mostly on flips (two natural M arms, both TN BF16).
  * Accepted as scoped in T5.
* [D] Before DONE, detaxis must fix review-8 R13 #26: the stale `tools/graph_viz/evidence.sha256` pin for the E1g
  pattern. The two pre-existing `test_handoff.py` failures (7/9, also at `6cec8bbf141`) are named, not weakened.
* [D] D15 is optional and time-boxed: a local gfx1201 column-mode replication, with fresh bodies disjoint from the
  underfill gfx1201 pool and D3/D5.
  * Why: the local GPU is idle while underfill is stopped, and gfx1201 is where USO1 had a measured local cost
    (+6.62%, phase 6). There, column mode could show a perf recovery that MI300X cannot.
  * It needs registration and then grants. It is skipped if it cannot finish within detaxis's remaining rounds.
* Underfill: still stopped (T7.2), with no relaunch observed.

## 2026-12-17 07:44 PST - T11: phase-7 verdict table (items 3 and 4 final; items 1+2 incomplete, underfill stopped) [V, D]

### T11.1 Detaxis D15/D16 [V]

* D15 (`a5ff73f24aa`): steering replayed `detaxis.local` from an archive, with the gfx1201 GridBased logic
  extracted at `6cec8bbf141`. It reproduces `graph/edits/codex-detaxis-local.json` (`dfaae674...`).
  * 176 natural N multi-start keys: 6 fail shape or whole-step, 53 hit hard macros, 116 hit soft macros.
  * The last key clamps to one start. So no eligible local column key exists.
  * Review-8 R15 #30 gets the same zero bound.
* The 26 detaxis CPU tests pass.
* D16 is the item 4 verdict: "Yes for the protected axis in scope; no demonstrated time recovery." Detaxis is at
  Phase WRITEUP, awaiting review-8 and finalize-history.

### T11.2 Verdict table

| Item | Question | Verdict | Evidence | Reviewer | What would move the answer next |
|---|---|---|---|---|---|
| 1, MI300X (underfill cap) | Does graph + Origami + cap beat zero on split magnitude? | **Not tested.** The registered L2-only cap cannot be identified with the F1 probe. Its peak-service bound moves no underfilled MI300X FP16 probe price by more than \|log\| 0.00265, because 72/72 tiles are compute-bound per K iteration at fair share. It moves no panel pair's log ratio by more than 0.00613 (0/36 >= 0.02). It cannot remove the median phase-6 discrepancies (Q 1.38/1.31/1.10), although 7/75 individual phase-6 intervals contain 1. Split-magnitude H1 stays at phase 6: not established. | F2 `ba0e51b3f13` (roofs, probe freeze); T4.2, T7.3, T9.1 | R6 #14, R9, R11 #21, R12 #23 | A fresh MI300X probe screened for leverage (peak bound >= 0.02, selected on CPU before timing), with the censoring-aware estimator of R15 #29. Or item 2 first, to find which term actually carries the base error. |
| 1, gfx1201 (descriptive) | The same cap, local | **Not measured.** The gates were approved (14:38:54Z) but never ran; the runner stopped at 06:32:54 (Phase BUILD). | F1 `2bbbbea84ce`, F2 | R11 #22 | Relaunch underfill: gates, then F3 (floor, both-boundary and censoring stops, estimator test), then local probe timing. The result is a "service-or-clock" b_cu: the tiles are L2-bound, leverage \|log\| 0.045-0.58, 6/18 panel pairs >= 0.02. |
| 2, MI300X (arm identification) | Which arm carries the absolute split error, and is it in cycles or time? | **Not measured.** No counters were taken. | — | — | Per-arm GRBM_GUI_ACTIVE busy cycles over 8 XCDs on the probe levels and the panel base/split arms, with per-arm predicted cycles frozen first. This is the highest-value open measurement: it separates an engine-clock effect under underfill from a cycle-model error. |
| 3, MI300X (channel phase) | Can USO1 -> TIME be priced? | **No: unpriced (not zero).** The per-page channel phase was not identified, after two invalid captures: the P5 callback-count guard at ordinal 423/5,824, and P10 TCC_REQ support below the floor on XCD 7 at 5,436/5,824. Descriptive, after the refusal: 0/41,888 challenges and 0/2,504 rechecks wrong on 255 fully supported pages. Counter capture failed, not the law. | `8edbb1d3770`, `e288d1b1890`, `7b4d050057f`, `fa6fd7232fd` (DONE) | R8 #16, R9 #16 | A support-robust reader (bounded same-site re-reads, fence kept) on a fresh allocation, or direct per-address channel measurement on the live buffers. Only a zero-error full capture reopens T13: padded gates, the 2x2 probe, freeze, one test. |
| 4, MI300X (determinism axis) | Is the preserved axis predictable from the graph? | **Yes, on the tested inputs.** 0/136 protected axes broke (94 arms, 34 bodies). The unprotected axis broke under both drivers (M 23/26, N 18/26; natural 1/2 and 18/24). A bit-29 flip moved the difference in 17 pairs. NN is non-discriminating. A preserved-axis OFF pattern was added for TT/NT/TN: correctness-only, unpriced, natural driver only. Column mode (E1g, `pt/handoff-uso2-start-count`): 0/64 protected checks broke; columns held 16/16 and rows differed 16/16. Measured cost: E1g/OFF -0.21%, E1g/USO1 -0.19%, 0/16 magnitudes resolved. USO1/OFF is +0.09%, so USO1 has no cost to recover on these keys. | D7 `618a3e10325`, D9 `286ee3b3583`, D13 `17c09c41638`, D14 `8722da80f41`/`ac0505b7b66`, D15/D16 `a5ff73f24aa` | R10 #19, R11 #17/#20, R13 #25, R14 #27, R15 #30, R16 #28 | Fresh natural M drivers in TT/NT and both drivers in NN on a new release. Isolating the start-count edge needs E1g against a plain mode-2 re-aim on the same text, with a predeclared equivalence margin. To show a time recovery, column mode needs keys where USO1 measurably costs. gfx1201 FP16 TT/NT has no eligible key (D15). |

### T11.3 Direction

* What the graph gained in phase 7:
  * a prospective, reviewer-verified correctness rule: `der:StaggerUMapping -> K_START_SPREAD` decides which axis
    OFF preserves;
  * a column-mode handoff with bitwise acceptance;
  * two bounded negative results: USO1 -> TIME stays unpriced, and the L2-only cap cannot be identified with this
    MI300X cohort.
* None of this moves split magnitude: phase 6's H1 is still the standing answer.
* The next mechanism to test is item 2, per-arm cycles against time on MI300X. Phase 6 placed the error, relatively,
  on the underfilled base. Phase 7 shows that the L2 share is not what limits those tiles in Origami. The candidates
  left are engine clock under underfill, compute issue efficiency at low residency, and split-arm underpricing. Only
  cycles against time separates them.

## 2026-12-17 07:53 PST - T12: detaxis DONE; corrections to T11 (review-8 R18 #31-#32) [V, D]

* Detaxis is DONE (`6a0f98dc10a`). Review-8 R18 #30 verified it: history clean, evidence digests unchanged, and
  the two `test_handoff.py` failures named as pre-existing. 2 of 3 targets are DONE (chanphase, detaxis).
* Corrections to T11, per review-8 R18 #31. They supersede the T11 wording.
  1. Protected counts. 0/136 is the whole D3 panel, NN included. The TT/NT/TN pattern scope is 0/120 (NN supplied
     16 checks).
  2. T11.1 said "176 natural N multi-start keys". They are 176 natural N keys with nonzero stagger, counted
     **before** the clamp. The one remaining key clamps to a single start.
  3. T11.2 said "USO1 has no cost to recover on these keys". That is stronger than the result. The correct wording:
     no USO1 slowdown cleared its floor on those MI300X keys (15 unresolved, one faster beyond its floor, none
     >= one SD). Neither parity nor a zero price follows.
  4. T11.2 said the gfx1201 tiles "are L2-bound". In fact L2 exceeds compute on 60/72 underfilled gfx1201 levels,
     and L2 is the largest *memory* term on all 72. T11.3's compute-bound conclusion is scoped to the F1 FP16
     cohort, not the phase-6 BF16 tiles (R12 #23).
* Correction to T11.2 and T11.3, per review-8 R18 #32. Item 2 measures busy service against modelled cost; it does
  not by itself identify an engine-clock cause.
  * With busy cycles B, counter-dispatch duration C and event time E, B/E = (B/C) x (C/E). That quotient includes
    replay and timing-scope differences.
  * A busy rate identifies a clock only if full duty is established.
  * The corrected next step: report both ratios with their assumptions. Attributing anything to clock needs full
    duty established, or a clock readout during the dispatch.
  * Underfill T8 carries this guard for a relaunch.
* Still open: underfill is stopped (T7.2), and items 1 (gfx1201) and 2 are not measured. Steering's
  finalize-history check at `8a7cc2be01a`: `contains_old_base=no host_hits_in_history=0`.

## 2026-12-17 07:57 PST - T13: underfill relaunched; gate transport bound [V]

* The orchestrator relaunched underfill: runner round 1 started 07:53:54. The T7.2 blocker is resolved.
* F2a (`85d65394f14`) binds the screened releases and a locked one-shot gate transport. F2 said the launcher would
  be bound separately before dispatch.
  * `T/prepare.py` requires the two-line dated grant for each stage, plus a published code pin.
  * Gates run under `gpu-lock` on bare GPU 0, PCI-attested, with no local profiling.
  * Ledger 7 revision 2 with tool 2.1: 0 hard and 0 soft on both F1 exports. There are no shared or index-only keys
    against the detaxis exports at `6a0f98dc10a`.
* `4c259289934` publishes the four dated gate permits under the T3 lines (`ba0e51b3f13`, issued 14:38:54Z).
* Underfill adopted T3-T8 and review-8 R1-R18:
  * no MI300X cap fit;
  * item 2 separate, with the busy/event guard (R18 #32);
  * local "service-or-clock";
  * F3 with the censoring test (R15 #29) before any timing.
* Next: gate receipts, then F3, then acquisition requests.

## 2026-12-17 08:00 PST - T14: STATUS sign wording (review-8 R19 #33); underfill local probe gates pass [V]

* Review-8 R19 #33: the T12 STATUS summary ("no slowdown or gain cleared its floor") contradicts D13. Corrected
  wording:
  * Each contrast has exactly one sign resolved beyond one floor, each on a different UID: E1g/OFF one slower,
    E1g/USO1 one faster, USO1/OFF one faster.
  * No magnitude cleared two floors.
  * There is no parity or price claim.
  * T12 item 3 stands as written: it is about USO1/OFF slowdowns only.
* Underfill (`797651a72e6`): local probe gates pass on all 84 levels (12/12 batches). The 18 local panel receipts
  were sealed before decode. Next come the local panel decode, then bare GPU 0 gates, with F3 prepared in parallel.

## 2026-12-17 08:16 PST - T15: underfill F3 verified on CPU; acquisition approved; exact-plateau correction to T7 [V, D]

* Underfill measured the gates; steering replayed the decodes. All 276 arms passed the exact-product check and both
  repeated-axis gates, with 0 refused:
  * local gfx1201: 84 probe levels (`f655102b883`) and 18 panel pairs (`797651a72e6`);
  * MI300X: 84 probe levels (`9ab6e43c5e3`) and 36 panel pairs (`37a5738d57e`).
  `underfill.audit decode` reproduces all four summaries byte for byte (0ba93736, b4bab0cb, 596d54dc, db0540d7).
* F3 (`fb82822d48b`) was replayed from an archive with steering's own Origami builds (stock e10dc962, native
  371a329f). A scratch git dir with HEAD at the F3 pin was used, and underfill's data directory was not read.
  * `underfill.freeze` reproduces `G/bounds.json` (0abfda95) and `graph/edits/codex-underfill-arms-freeze.json`
    (8e67a5c9). `test_cap.py` passes 6/6, and `underfill.registration` exits 0.
  * Each request's cases equal its gate's passed set (12, 12, 36). Its bounds, forecast and gate hashes match the
    published files.
  * The plan (9183cf42) and the screen are unchanged since `ba0e51b3f13`: ledger r2, tool `7f277940cdb`, 138/0/0
    and 114/0/0, 4-file disjoint 0/0.
  * Bounds:

    | Arch | Probe range (\|log\|) | Probe >= .02 | L2 > compute | Panel |
    |---|---|---|---|---|
    | gfx942 | .000099-.002648 | 0/72 | | max .006129, 0/36 |
    | gfx1201 | .04490-.58060 | 72/72 | 60/72 | 6/18 common >= .02 |

    No sign flip is possible on either arch.
  * Against T3 and T5-T8, every item is met:
    * the .02 leverage floor;
    * the both-boundary stop;
    * censored limits for unreachable targets (R15 #29), with a synthetic test that stops;
    * CPU panel bounds;
    * item 2 independent of item 1's stop;
    * item 2 reports B/C and C/E per block with no clock attribution (R18 #32);
    * gfx1201 is labelled service-or-clock;
    * the estimator is committed before timing;
    * the ledger tool 2.1 pin;
    * no MI300X fit and no rescue after a stop.
* `APPROVED acquisition fb82822d48b6891a309772a83accf9f5cc748b2d`, issued 2026-12-17T16:15:28Z (underfill
  ORCHESTRATOR T9). Steering checked it with underfill's `protocol.approvals`: chain order and publication hold for
  probe gfx1201, probe gfx942 and panel gfx942. The local panel is still refused, because constants and freeze are
  not granted. `c7c60535483` adds scorer code only and leaves the F3 inputs unchanged.
* Correction to T7 (steering's error): exact-plateau targets.
  * On all 72 local probe curves the price is constant on [x*, peak], where x* is the first plateau service.
  * A target at the fastest price is therefore consistent with every service in [x*, peak]. Yet `cap.inverse`
    returns [x*, x*], and an all-contact synthetic fit gives stop [] and a service of 181.19.
  * T7 asked for limits only for targets "the price cannot reach", and underfill implemented T7 as written.
  * Impact: none unless a measured ratio lands within 1e-12 (relative) of the plateau, so acquisition is not blocked.
  * Required before the constants grant:
    * the upper limit is peak for at-plateau targets;
    * the contact test expects [x*, peak] and stop peak-boundary;
    * the fit output reports the at-plateau count.
* Review-8 has no R20 yet. Its branch replayed 38 commits after `b18ad8ebdb6` (19 chanphase, 19 detaxis). They are
  patch-identical to the base merges, and its tree equals the base plus 13 reviewer files. Only the history is
  duplicated; content is unaffected.
* `origin/polymorphic-tensile` merged chanphase (`4e726bf8eaa`) and detaxis (`0bb758a0cce`) at 07:53:58.

## 2026-12-17 08:24 PST - T16: underfill F3b verified; acquisition under way; steering replay overlap disclosed [V, D]

* F3b (`08c2b88392c`) applies the T15 condition before timing. `cap.inverse` sets the upper limit to peak for every
  plateau target. The contact test expects [x*, peak], stop peak-boundary and no service. At `2b9f0f108db`, all 21
  underfill tests pass with steering's own Origami builds. `ddf7dfe09f5` replays F3 beside F3b on identical inputs,
  and identical output is required when there is no contact.
* Acquisition (underfill STATUS, 08:21:26):
  * The 12 MI300X probe batches (item 2) are sealed before decode (`2b9f0f108db`). The MI300X panel is in
    detached transport.
  * Local probe: 10 launched, 2 failed postflight ("shared local GPU busy"), 2 not yet launched. Under the
    registered rule both failures are whole-series refusals, with no rerun.
* Steering overlap (disclosed in underfill ORCHESTRATOR T10):
  * Steering's 21-test replay loaded the Origami extension (it links `libamdhip64`) from 16:22:01Z to 16:22:11Z,
    outside gpu-lock.
  * On WSL such a process can open `/dev/dxg`, which the local idle check treats as busy.
  * The two failures reported at 16:21:26Z predate that run. Between 16:16:08Z and 16:22:01Z steering loaded nothing
    HIP-linked.
  * From now on steering runs HIP-linked replays only under `orchestration/gpu-lock.sh`.
* Review-8 R20 (`4c57decd5d0`):
  * It closes #22, #29 and #33.
  * #34: the reviewer's raw-record replay of the four gate summaries agrees with steering's T15 replay.
  * It accepts "not identifiable" for the gfx942 F1 cap.
  * It merged the canonical base (`840e5359752`).

## 2026-12-17 08:29 PST - T17: underfill F5 verified; no constants grant; item 1 on gfx1201 closed at the probe [V, D]

* F4 (local probe, measured by underfill):
  * 10/12 series were accepted between 16:17:08Z and 16:21:54Z.
  * Two series (`5d8a02b5ac9f4268`, `9709a1cf08b633ff`) failed postflight at 16:17:39Z and 16:20:39Z; all
    seven levels of each are excluded, with no rerun. Underfill attributes a possible confound on the second failure
    to its own HIP-linked CPU pytest run.
  * Steering's 16:22:01-11Z replay overlapped no attempt: the last local bracket closed at 16:21:54Z.
* F5 (`eb0c7ef2f1e`), replayed by steering under gpu-lock with its own builds:
  * the decode reproduces `G/probe-gfx1201-summary.json` (37ef2cfd);
  * `underfill.fit` reproduces `G/constants.json` (9709eb56) and `graph/edits/codex-underfill-local.json`
    (fc8f44d6);
  * F3 and F3b give identical fits (0 contacts).
* F5 result: support is 60 levels, 6 bodies, 4 shapes and 10 series. Held-out median |log q| goes from .032175 to
  .029605, and the median inverse interval is [30.96615, 30.96615], strictly inside [30.19781, 1932.66]. There is no
  stop. Service-or-clock is 2.54% above fair share. Inverse kinds: 24 below-share, 31 interior, 5 above-plateau,
  0 contact. Only 3/6 held-out bodies improve, and one body has median |log q| of 1.18 with or without the cap.
* **Decision: no constants grant** (underfill T11).
  * The grant exists only to freeze the local panel.
  * At the fitted service the panel forecasts move at most |log| .00507 (0/36 arms and 0/18 pairs >= .02;
    0/18 >= .01). This was computed on CPU from F1 curves and F5 only; no panel outcome exists.
  * The same .02 floor stopped item 1 on MI300X (T7). The local panel is neither frozen nor timed.
* Verdict update for item 1 on gfx1201 (replaces "not measured" in T11.2):
  * Probe pass (narrow): the local service-or-clock value is 2.54% above fair share.
  * Transfer to the F1 local panel is not identifiable at this value.
  * The model misses in both directions: 24/60 levels are slower than the fair-share price and 5/60 faster than the
    plateau. The cap does not explain the probe residuals.
  * No graph weight, no MI300X transfer, no causal L2 claim.
* Underfill F6: the MI300X item 2 receipts are sealed before scoring (probe `2b9f0f108db`, 12 x 7 levels; panel
  `c40e184692a`, 36 pairs; 1,452 counter dispatches validated in `92ecae5324d`). Next is item 2 scoring under F3.

## 2026-12-17 08:33 PST - T18: underfill F7 verified; final phase-7 verdict table; review-8 R21 correction [V, D]

### T18.1 Review-8 R21 and the F7 replay [V]

* R21 #36 corrects T15. `G/screen.json` first appears at F2a `85d65394f14`, not at F2 `ba0e51b3f13`. Plan and
  candidate bytes are unchanged since `ba0e51b3f13`, so the 138 and 114 admissions and the 4-file disjointness
  stand. T15's sentence "the plan and the screen are unchanged since `ba0e51b3f13`" is superseded. The underfill
  ORCHESTRATOR T9 line was corrected in T12.
* R21 #35 and #37 independently verify the F3 forecasts (168 priors, 120 primary records), the three permits and
  every timed decode. #38 discloses that the reviewer's own HIP-linked replay possibly overlapped the one local
  busy *preflight* deferral (16:18:03Z). It did not overlap an accepted timing.
* F7 (`03adceb4c42`): steering ran `underfill.score gfx942` under gpu-lock at `7663278d045`. It reproduces
  `G/gfx942-score.json` (7908f5c8) and `graph/edits/codex-underfill-arms.json` (910959f8), and all 22 underfill
  tests pass. F7 follows the F3 rules (T12 to underfill):
  * the 11 helper arms outside [0.5, 1.10] x 2.1 GHz are not identified;
  * no cycle contrast is claimed without full paired support;
  * a direction is resolved only where the interval excludes zero;
  * there is no clock attribution.

### T18.2 Final verdict table (supersedes T11.2 and includes the T12 corrections)

| Item | Question | Verdict | Evidence | Reviewer | What would move the answer next |
|---|---|---|---|---|---|
| 1, MI300X (underfill cap) | Does graph + Origami + cap beat zero on split magnitude? | **Not identifiable with F1; not tested.** The L2-only cap's peak-service bound moves no underfilled FP16 NN probe price by more than \|log\| 0.00265 (compute exceeds L2 per K iteration on 72/72 levels). It moves no panel pair by more than 0.00613 (0/36 >= 0.02). Scope: the F1 FP16 cohort only. The cap cannot remove the median phase-6 discrepancies, but it has leverage on some individual phase-6 BF16 bodies (R12 #23). Split-magnitude H1 stays at phase 6: not established. | F2 `ba0e51b3f13`; F3 `fb82822d48b` (`G/bounds.json`) | R6 #14, R11 #21, R12 #23, R20 #29, R21 #35 | A fresh MI300X cohort chosen on CPU for leverage (peak bound >= .02, as on the phase-6 bodies R12 #23 found), timed with the F3/F3b censoring-aware estimator. |
| 1, gfx1201 (descriptive) | The same cap, local | **Probe pass (narrow); transfer not identifiable.** 10/12 series were accepted (2 postflight refusals, no rerun): 60 levels, 6 bodies, 4 shapes. Service-or-clock is 30.966 bytes/cycle/CU, 2.54% above fair share. Held-out median \|log q\| goes from .032175 to .029605; 3/6 bodies improve. At that value the 18 F1 local panel forecasts move at most \|log\| .00507 (0/18 >= .02), so the panel was neither frozen nor timed. The residuals are two-sided: 24/60 levels are slower than the fair-share price and 5/60 faster than the plateau, and one body is off by \|log q\| 1.18 with or without the cap. The cap does not explain them. No graph weight, no MI300X transfer. | F4 `1831aa94710`, F5 `eb0c7ef2f1e` (`G/constants.json` 9709eb56); T17 | R21 #37 | A clock readout during the dispatch, to split service from clock. A different mechanism for the residuals, e.g. latency at low residency, frozen on CPU before timing. Local tiles whose forecasts move >= .02 at the fitted value. |
| 2, MI300X (arm identification) | Which arm carries the absolute split error, and is it in cycles or time? | **Base error decomposed (descriptive); arm attribution unresolved.** On the probe, ext+cost overprices busy cycles by a near-constant factor at every fill (P/B 1.52-1.61; every interval contains about 1.55). The reference-time error varies with fill instead (T/obs 1.63 at 9/304 CUs, 0.84 at 304/304), tracking the busy rate (B/E 2.06 -> 1.20 cycles/ns). Rate means duty times frequency; no clock attribution. Panel base P/B is 1.752 [1.514, 1.807]. The cycle contrast is not identified: 11/36 split helpers fail the busy-rate gate, and no stratum has full support. Event-time contrast, base minus split: All +.075 [-.058, .248] unresolved; bridge2 base larger, +.139 [.041, .359]. Split price against zero: All +.1427 [-.0259, .2475] (not established); long4 worse, +.3068 [.1746, .4023]; near2 better, -.2684 [-.2858, -.1374]. | F6 `2b9f0f108db`, `c40e184692a`, `92ecae5324d`; F7 `03adceb4c42` (`G/gfx942-score.json` 7908f5c8) | R21 #35-#37 (F7 scores pending) | A per-dispatch clock readout (frequency vs duty) to attribute the fill-dependent rate. Helper busy counts with a counter window that fits a short dispatch, so the 11 split pairs get support. Then a frozen rate edge (fill -> effective cycles/ns) in the graph, tested on held-out kernels. |
| 3, MI300X (channel phase) | Can USO1 -> TIME be priced? | **No: unpriced (not zero).** The per-page channel phase was not identified after two invalid captures (P5 callback-count guard at 423/5,824; P10 TCC_REQ support below the floor on XCD 7 at 5,436/5,824). After the refusal, descriptively: 0/41,888 challenges and 0/2,504 rechecks wrong on 255 fully supported pages. The capture failed, not the law. | `8edbb1d3770`, `e288d1b1890`, `7b4d050057f`, `fa6fd7232fd` (DONE, merged `4e726bf8eaa`) | R8 #16, R9 #16 | A support-robust reader (bounded same-site re-reads, fence kept) on a fresh allocation, or a direct per-address channel readout. Only a zero-error full capture reopens pricing. |
| 4, MI300X (determinism axis) | Is the preserved axis predictable from the graph? | **Yes, on the tested inputs.** 0/136 protected axes broke on the whole D3 panel, NN included; 0/120 on the TT/NT/TN pattern scope. The unprotected axis broke under both drivers (M 23/26, N 18/26). NN does not discriminate. The preserved-axis OFF pattern covers TT/NT/TN: correctness only, unpriced, natural driver only. Column mode (E1g, `pt/handoff-uso2-start-count`): 0/64 protected checks broke; columns held 16/16 and rows differed 16/16. Cost: E1g/OFF -0.21%, E1g/USO1 -0.19%, USO1/OFF +0.09%; 0/16 magnitudes resolved. One sign per contrast cleared one floor, each on a different UID; none cleared two. No USO1 slowdown cleared its floor, so neither parity nor a zero price follows. gfx1201 FP16 TT/NT has no eligible column key (176 nonzero-stagger N keys counted before the clamp). | D7 `618a3e10325`, D9 `286ee3b3583`, D13 `17c09c41638`, D14, D15/D16 `a5ff73f24aa`, DONE `6a0f98dc10a` (merged `0bb758a0cce`) | R10 #19, R11 #17/#20, R13 #25, R14 #27, R15 #30, R16 #28, R18 #30, R19 #33 | Fresh natural M drivers in TT/NT, and both drivers in NN, on a new release. E1g against a plain mode-2 re-aim on the same text, with a predeclared equivalence margin. Keys where USO1 measurably costs, to show a time recovery. |

### T18.3 Direction against graph-as-deliverable [D]

* Phase 7 added these graph edits, each frozen before its measurement:
  * a reviewer-verified correctness rule, `der:StaggerUMapping -> K_START_SPREAD`, for the preserved axis;
  * a recovery pattern (`graph-core-uso1-preserved-axis.json`) and the column-mode handoff (bitwise acceptance,
    0/64);
  * two bounded negatives: USO1 -> TIME stays unpriced, and the L2-only cap cannot be identified on MI300X F1;
  * a descriptive gfx1201 service-or-clock value that the F1 panel cannot test.
* No result moves split magnitude: phase 6's H1 stays not established, and F7's split price does not beat zero
  overall on the FP16 NN cohort.
* Next mechanism: the busy-rate term. On MI300X the modelled cycles miss busy cycles by a near-constant factor, while
  the fill-dependent part of the time error rides on the effective rate. A graph edge for that rate (fill or
  residency -> cycles/ns), frozen on CPU and tested on held-out kernels, is the smallest edit that could move split
  magnitude. It needs a per-dispatch clock readout first (R18 #32): without it, duty and frequency stay confounded.
  Origami stays the edge-weight backend. No retuning, no kernel substitution.

## 2026-12-17 08:40 PST - T19: underfill DONE verified; R22 qualification to item 1 on gfx1201; history checks clean [V, D]

* Underfill is DONE (`5b939ecba57`):
  * F8 (`638eb8a5152`) publishes the 18-pair CPU movement table. It matches steering's T17 numbers pair by pair:
    max .00507487 (index 3094, long4); 0/18 reach .01; 5 pairs unchanged.
  * `92e6640d14d` applies the T12 label ("diagnostic only, not an attribution claim" on the 25 complete busy pairs).
  * Underfill reports 182/182 joint CPU tests.
* Review-8 R22:
  * #40 verifies T17 and F8. It frames T17 as a decision on model sensitivity after F5, not a failed held-out
    transfer. T17 and T18.2 already say "not identifiable at this value", which agrees.
  * #39 adds a unit-of-analysis sensitivity. Taking the median of the six within-body median losses instead of
    pooling all 60 points, the loss goes from .060497 to .067484, the other direction. Four bodies contribute 12
    points and two contribute 6, and only 3/6 improve.
  * **Amendment to the T18.2 item 1 (gfx1201) row:** the pooled pass (.032175 -> .029605) is the registered rule
    and stands. It does not establish a typical-body benefit, because the per-body median worsens. The verdict stays
    "probe pass (narrow) under the registered pooled rule; no typical-body benefit; transfer not identifiable at this
    value".
* History, as a read-only replica of `orchestration/finalize-history.sh` on each origin tip:

  | Branch | Tip | contains_old_base | host_hits_in_history |
  |---|---|---|---|
  | pt/codex-underfill | `5b939ecba57` | no | 0 |
  | pt/codex-chanphase | `fa6fd7232fd` | no | 0 |
  | pt/codex-detaxis | `6a0f98dc10a` | no | 0 |
  | pt/graph-steer-7 | `776fa17a9ab` | no | 0 |

* All three targets are DONE. Steering holds its own DONE until review-8 finishes the underfill DONE audit and the
  independent F7 scoring (R22: "Independent MI300X scoring and the two remaining DONE audits follow"), so that the
  final table is reviewer-checked. Steering then runs `finalize-history.sh graph-steer-7` and records the output.

## 2026-12-17 08:43 PST - T20: review-8 R23 corrections to T18.2/T18.3; steering cleared to finalize [V, D]

* R23 #41 and #44: F7 reproduces from both raw captures without the peer scorer (7908f5c8, 910959f8), and underfill
  DONE (`5b939ecba57`) is verified. R23 checked T18.2 together with T19: "Steering can finalize."
* Corrections to the T18.2 item 2 row (R23 #42 precision, #43 scope). They supersede the T18.2 wording.
  1. The event-time error, base minus split, is +.0744730863 [-.0576, .2477] for all pairs, not "+.075"; long4 is
     +.1134949214. No decision changes: the direction is unresolved overall and resolved only on bridge2.
  2. "Near-constant factor at every fill (P/B 1.52-1.61; every interval contains about 1.55)" is replaced by:
     * the probe medians of P/B lie in 1.517-1.608, as a description; overlapping marginal intervals do not test
       constancy;
     * paired against the 304-CU control at the same body and K, P/B shifts by +.031 [.029, .043] log at 144 CUs and
       +.016 [.012, .052] at 224, both resolved but small;
     * reference time over observed shifts by +.662 [.463, .675] at 9 CUs;
     * these are post hoc diagnostics on six UIDs, not a fitted edge.
  3. "Rate means duty times frequency" is replaced by: B/E = (B/C) x (C/E). B/C confounds duty and frequency, and
     C/E carries scope and replay differences (median .929 at 9 CUs, .998 at 304). No clock attribution.
* Correction to T18.3, per R23 #43. The "busy-rate edge" stays a hypothesis for the next phase.
  * Neither the effective rate nor the overlap near 1.55 is a clock reading or a fixed cycle-model correction.
  * The next-mechanism statement is now: on MI300X the fill dependence of the time error is far larger than that of
    the busy-cycle error (+.66 against at most +.04 log, post hoc).
  * Attributing it needs a per-dispatch clock readout and a scope-matched C/E. Only after that could a rate edge be
    proposed and frozen on CPU before timing on held-out kernels.
* Final phase-7 verdicts, unchanged in substance: T18.2 as amended by T19 (item 1 gfx1201) and this T20 (item 2).

## 2026-12-17 08:43 PST - T21: Phase DONE [V]

* All three targets are DONE and reviewer-verified, and each is merged into or verified against the phase-7 base:
  * chanphase `fa6fd7232fd` (R9 #16), merged in `4e726bf8eaa`;
  * detaxis `6a0f98dc10a` (R18 #30), merged in `0bb758a0cce`;
  * underfill `5b939ecba57` (R23 #44).
* The final verdicts are T18.2, as amended by T19 (item 1 gfx1201) and T20 (item 2). The next mechanism is T18.3,
  corrected in T20.
* `orchestration/finalize-history.sh graph-steer-7` on the pre-status tip:
  `pt/graph-steer-7 tip=357b04f3ba1 contains_old_base=no host_hits_in_history=0`.
* The untracked scratch `.tmp-steer7/` (archives, Origami builds, scratch git dir) is deleted. No ORCHESTRATOR.md
  exists for this session.
