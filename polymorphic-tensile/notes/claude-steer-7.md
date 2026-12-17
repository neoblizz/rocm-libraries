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
