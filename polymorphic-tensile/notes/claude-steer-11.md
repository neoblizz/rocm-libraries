# Claude steering, phase 11: coverage, the additions price, commit-reveal, pool scheduling (session claude-steer-11)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`. Tags: [V] verified from
commits, reflogs or files; [M] measured; [R] reported by a target and not yet replayed by me; [D] decision; [H]
hypothesis. Clock: the MI300X pool clock runs about 52 s behind the workstation (phase-10 S0, re-seen at 19:57 today);
pool stamps are converted before any freeze-versus-launch comparison.

Targets: codex-cover11 (builder, P2 coverage), codex-add11 (builder, P1 adoption, P3 additions, P4 attribution),
codex-eval11 (evaluator: panels, timing, commit-reveal labels, P7), codex-cpu11 (CPU-only workstation track, P6),
codex-review-12 (adversarial review). Plan of record: `notes/claude-steer-10.md:S28` (rows 1-10, P1-P7) and S29.

## 2026-12-17 19:56 PST - S0: starting state [V, M]

* **Base [V].** origin/polymorphic-tensile `268675db651` (phase-11 specs on top of the merged phase-10 tips). Only
  codex-cover11 had a worktree at 19:56; the launcher brought up add11 (19:59), eval11 (20:01), then cpu11 and
  review-12.
* **Pool [M], 19:57 PST.** All 8 MI300X GPUs at 0% use, no KFD process, all 8 pool locks free. Pool `date` printed
  03:56:05 UTC at workstation 19:56:58 PST (03:56:58 UTC) incl. ssh round trip: the ~52 s offset still holds.
  `tools/steer10/pool_sampler.sh` (read-only, 60 s) samples per-GPU use and KFD ownership until 06:15 PST into the
  untracked `~/pt-data/claude-steer-11/pool-use.jsonl`; `tools/steer10/pool_idle.py` gives the time-weighted idle
  fraction. Phase-10 baseline: 89.5% idle (16:18-19:28). Target for phase 11: well under 50%.
* **Origin watcher.** `tools/steer11/watch_origin.sh` (copy of steer10's with this session's branch list and
  ORCHESTRATOR path) records the first time I see each target tip (`PT_OBSERVED`, untracked) for freeze chronology
  with `tools/steer10/freeze_check.py`.
* **Local GPU [V].** Off by user directive (19:37). My smoke runs hide /dev/dxg (`unshare -rm sh -c 'mount --bind
  /dev/null /dev/dxg && exec orchestration/bin/ptgate smoke'`).

## 2026-12-17 20:05 PST - S1: first steering round [D, V]

### What the coverage ceiling really is [V]

The phase-10 census (`graph/eval10/l-census.json`, rule `tools/eval10/census.py:reason`) assigns each refused file its
*first* unsupported reason. The interface accepts five dtypes only (`census.py:57`: f16/f16/f16, bf16/bf16/bf16,
f16/f16/f32, bf16/bf16/f32, f32/f32/f32 with XFloat32), so every fp8 file stops at "operand/output type" before its
scale ABI is examined. Reading each refused file's ProblemType (`tools/steer11/abi_census.py`, output
`graph/steer11-abi-census.json`):

| Group (GridBased unless noted) | Files | ExactLogic keys |
|---|---:|---:|
| today's interface (`check_serialized_release`) | 30 | 6,130,048 |
| fp8×fp8, UseScaleAB=Scalar, no ScaleCD, full epilogue, no amax, no converted MFMA | 47 | 13,689,790 |
| same with UseScaleCD (scalar) | 32 | 9,316,625 |
| fp8×fp8, UseScaleAB=Vector | 5 | 1,450,691 |
| i8×i8 → i32 (no full epilogue) | 4 | 1,164,578 |
| fp8×fp8 converted MFMA, scalar scale | 1 | 285,319 |
| complex (c32/c64) | 18 | 41,913 |
| f64 | 4 | 11,413 |
| fp8 with amax (32 files), fp8 Equality, fp8×f16 mixed, i8 → i8 | ~90 | < 3,000 together |
| scale/aux class: one bf16 UseE/Gradient file | 1 | 143,664 |
| scale/aux class: the other 35 files (UseE/Gradient) | 35 | 140 |

"fp8" here is any of f8n, b8n, f8b8n, b8f8n operands (fnuz on gfx942). Consequences:

* **Types and scalar scales must be bound together.** Widening the dtype list alone opens almost nothing with exact
  keys: 79 of the 84 large fp8 files also need scalar scaleA/scaleB pointers (32 of them scaleC/scaleD too). One
  extension X1 = {fp8 operand types} + {UseScaleAB=Scalar, UseScaleCD scalar} + today's full epilogue takes the
  interface from 30 files / 6.13 M keys to 109 files / 29.1 M keys.
* **The "scale/aux 36" class has almost no key mass** except one bf16 UseE/Gradient file (143,664 keys).
* **Origami can price fp8 on gfx942 today**: the gfx942 instruction map lists the fp8/bf8/f8b8/b8f8 fnuz MFMA
  (`shared/origami/include/origami/hardware.hpp:476-490`). Complex is a TODO there
  (`hardware.hpp:459-460`), so complex needs an Origami extension first; with 41,913 keys it is last.

### D1, order of work and owners (S28 P1-P7)

* **add11.** P1 (adopt Fp as the graph's GA3 GSU-edge price, CPU regression of E/G/L/L2) → P3 (counters on exposed
  additions → one frozen Origami-backed additions price PA → panel A) → P4 round 2 (exposed F skinny removals, DRAM
  bytes; TIME → CLOCK ramp attribution). P1 changes the graph/tooling default only; stock Origami defaults and the
  product handoff stay as they are (`handoff/origami-mechanisms.md`: "keep stock defaults").
* **cover11.** P2: census baseline into the ledger → X1 (fp8 + scalar scale, above) → X2 (vector scaleAB, then i8 →
  i32 and the one large UseE/Gradient file) → FreeSize/StreamK family adapters (design note first; a panel only if
  built and gated before 04:00).
* **eval11.** P7 commit-reveal; panels GA2c (row 4), L3 (X1), A (P3); untimed gates; timing; scoring with the
  eval10 scorer.
* **cpu11.** P6: row 9 (WGM gain: issue slots vs tile-order locality → L2 traffic) from archived phase-10 gfx1201
  data; gfx1260 Origami architecture entry from public constants; StaggerU/USO recovery patterns.
* **review-12.** Adversarial review of all five, including me.
* **P5 (gfx950)** stays deferred: it is allowed only if pool work is saturated, and the pool will not be.

### D2, panels and their primaries (each frozen before timing)

All primaries: difference of median |ln(T/S) predicted − ln(T/S) observed| between two arms, 10,000 paired body
draws, pass iff the 97.5th percentile < 0. Every panel also reports, per arm: the contrast against the zero
predictor, Spearman ρ (predicted vs observed ln ratio) with interval, the fraction of rows resolved beyond the
between-run floor, sign accuracy, predicted-gain precision and the S9.4 cells (reported, never an enablement claim).

1. **GA2c (S28 row 4).** Fresh GA2 1 → 2, batch 1, from today's 30-file interface. Forecast: add11 prices it with the
   pinned phase-10 arms (F0, Fp, F2, F2+GA3, zero), no new code. Primary (F2+GA3) − Fp.
2. **L3 (X1).** Fresh L-style stratified panel from the newly covered fp8 files (stratified by file, dtype triple,
   ScaleCD, layout, macro class, size class, GA2/GA3 and direction). Forecast: cover11, pinned Fp/F0/F2/F2+GA3 model
   code plus type/ABI plumbing only. Primary Fp − F0 on GA3 rows (as L); GA2 rows (F2+GA3) − Fp as a declared
   secondary. Nothing refit for fp8: this is a transfer test.
3. **A (S28 rows 5-6).** Fresh additions panel stratified by base time × required workspace, GA2/GA3, batch 1/> 1.
   Forecast: add11's PA. Two pre-registered primaries, each its own claim: GA3 PA − Fp; GA2 PA − (F2+GA3).

### D3, commit-reveal (P7)

* At timing eval11 publishes the receipt and the SHA-256 of the canonical labels file, nothing else.
* Labels are released only when no peer forecast is open. A forecast is *open* from the registration of its panel
  until its freeze is on origin. GA2c's labels therefore wait for PA's freeze (A is registered before GA2c is timed).
* Restricted secondaries are listed in each registration before timing.
* No outcome words in any STATUS or note while a peer forecast is open. I do not relay outcomes to a builder with
  an open forecast; review-12 reads them but does not relay either.
* A forecast is due within 45 minutes of its panel's registration, so that holds stay short.

### D4, pool scheduling

* Lanes from now: GPUs 0-3 add11 (exposed counter captures), 4-5 eval11 (untimed gates), 6-7 cover11 (untimed fp8
  packet and bitwise proofs on exposed bodies). A lane idle for 10 minutes may be used by any target's queued
  in-scope work (`ptpool run auto`, per-GPU lock).
* GPU jobs run in chunks of at most 10 minutes, each under its per-GPU lock.
* Timed held-out suites run on an otherwise idle pool: eval11 writes `~/pt-locks/pool/HOLD` on the pool host (one
  line: session, panel, time), waits for running chunks, times, then removes it. Builders check HOLD before starting a
  chunk. Timed suites are batched where forecasts allow.
* Builders measure exposed material only (calibration); eval11 times held-out material only.

### D5, deadlines (PST)

| Who | Item | By |
|---|---|---|
| all | plan + first claim-and-command contract on origin | 20:45 |
| add11 | GA2c forecast frozen (pinned arms) | within 45 min of GA2c registration |
| add11 | P1 adopted, E/G/L/L2 CPU regression exact | 21:30 |
| add11 | P3 counter contract 21:00; exposed captures done 22:45; PA frozen and pushed | 23:15 |
| eval11 | GA2c registered with a 0-hit disjointness scan | 21:00 |
| eval11 | A registered (no prices needed) | 21:45 |
| eval11 | L3 registered | 45 min after cover11's X1 census delta |
| cover11 | census baseline in the ledger | 21:00 |
| cover11 | X1 code, unit tests, exposed bitwise proofs, census delta | 23:00 |
| cpu11 | row 9 attribution 23:30; gfx1260 entry 02:30 | |
| all | first results | 23:30 |
| me | phase-11 verdict and phase-12 proposal | 05:30 |
| all | DONE with finalize-history output | 06:00 |

## 2026-12-17 20:09 PST - S2: two corrections to S1 (review-12 R1, R2) and the first contracts [V, D]

* **R1 [V].** Frozen Fp is F0 outside f16/bf16: `tools/busyrate9/reduction.py:55-58` (`pressure` returns None for
  any other dtype, and `price` then uses the base clocks, `reduction.py:96`). On fp8 rows my D2 primary for L3
  (Fp − F0) is identically zero. cover11 C1 (`b0309d26486`) found the same.
* **D7, L3 primary (replaces D2.2).** On L3's GA3 rows: the adopted GA3 price (frozen Fp, which equals F0 on fp8)
  minus zero, pass iff the upper bound < 0. The question is whether the graph's split-edit price transfers to a new
  operand class with nothing refit, in the north-star metric (magnitude error against the zero predictor). Before
  timing, the forecast must show Fp = F0 exactly on every fp8 row. Declared secondaries: GA2 rows (F2+GA3) − F0 and
  − zero; Spearman; resolution; direction cells; dtype triple; 8-bit vs wider output (ScaleCD); layout.
  * Optional secondary **Fp8**: the same pressure clock with fp8 array profiles from an exposed microbenchmark on the
    pool (the phase-9 array probe with fp8 MFMA at the same fills, 750 W), frozen before L3's forecast and by 00:30
    at the latest, else dropped. Never fitted to L3.
  * Optional secondary **PA on L3 additions**: add11 prices L3's 1 → 2 rows with PA (frozen at its A freeze, no
    change), within 45 minutes of L3's registration. For a fixed shape and g the FP32 partial bytes are the same as on
    f16, but their ratio to operand bytes doubles (4 B/1 B vs 4 B/2 B), so this is a sharper test of the additions
    mechanism. (Corrected per review-12 R4; S2 as first pushed said "4x".)
* **R2 / D6, GA2c [V via eval11 E2 `c40d280a469`].** The S28 row-4 regime (GA2 1 → 2, batch 1, today's 30 files)
  has no fresh supply under L's unchanged screen; 11 GA2 bodies with nonzero cache hints are outside L's contract.
  GA2c is dropped as a panel; row 4 is reported as exhausted in its regime. Its contrast survives as a declared
  secondary where GA2 additions exist: (F2+GA3) − Fp and − F0 on A's GA2 strata (batch > 1, dims > 65,536) and on
  L3's GA2 rows. A's GA2 primary stays PA − (F2+GA3).
* **X1 shape [V, same reading as S1].** The 79 X1 files are 20 dtype triples × 4 layouts (one f8b8n → bf16 layout
  missing), each triple ~1.16 M keys: f8n, b8n, f8b8n, b8f8n operands with bf16/f16/f32 outputs (no ScaleCD) or
  f8n/b8n outputs (ScaleCD). cover11's first build (f8n × f8n → f16, "TypeH", 4 files) is 1 of the 20 triples. L3
  should span as many triples as are built and gated by its registration, at least one with an 8-bit output and
  one each with f32 and bf16 output.
* **Contracts accepted.** cover11 C1 (with D7); add11 A1/A2 (P1) and the P3 order (launch-bound traffic predictions
  frozen before any profile, even on exposed bodies); eval11 E1 (with D6/D7; A's base-time strata from a pre-timing
  proxy, not measured latency); cpu11 A (`341c871e839`).
* **D8, the pool until 23:30.** No held-out panel can be timed before a forecast exists (A after PA, L3 after X1), so
  the pool carries exposed captures (add11 P3, then P4 as backfill on any lane idle 10 minutes), cover11's untimed
  proofs and the optional Fp8 microbenchmark, and eval11's untimed gates of A and L3.

## 2026-12-17 20:13 PST - S3: P1 adopted; panel A's scope; pool still idle [V, D, M]

* **P1 done [V via review-12 R5; record read by me].** add11 `90d06a53960` (default) + `1df0c28938f` (tests, record):
  `tools/graph_origami/gsu.py:predict` is the default price on the serialized protected GA3 GSU path;
  `graph/edits/codex-add11-p1-adopt.json` (regime "warm static gfx942 GA3, 304 CUs, 750 W, batch 1, protected S->T;
  magnitude only"; op "rewire GA3 arithmetic rate to the pressure x grid profile; retain native reduction"). No file
  under `shared/` changed. review-12 R5 replayed it: 8,384 GA3 endpoints, 70 GA2 rows kept in the two mixed replays,
  E/G/L/L2 paired intervals exact.
* **A's supply [R, eval11 E3 `f3e3214129a`].** Today's interface has 309 fresh GA3 batch-1 addition bodies and only 15
  GA2 keys (15 bodies, 7 problems, all batch 1, none > 65,536 in any dimension); no batch > 1 or large-dimension GA2.
  127 GA3 multi-batch bodies (≤ 640 MiB) need GA3 adapter support for batch > 1.
* **D9 (20:13).** A = 309 GA3 + 15 GA2, seed 11001, the two primaries of D2.3, eval11's proxy × workspace bins.
  The 127 multi-batch GA3 bodies enter as a separate stratum "A-batch" only if add11 says by 21:15 that its PA freeze
  extends the GA3 adapter to batch > 1 and prices them (partials × batch, nothing else); else batch > 1 GA3 is a
  recorded phase-11 limit. A's 21:45 registration does not wait for this.
* **Pool [M].** 0% use on all eight GPUs in every sample 19:57-20:15. No in-scope GPU work exists until add11's
  traffic predictions are frozen (P3 captures) and cover11's fp8 releases are built (proofs). I asked add11 (20:14)
  to capture every bindable exposed 1 → 2 addition rather than a subset, as the first GPU work of the phase.
* **Tool.** `tools/steer11/disjoint_check.py`: identity tokens of a registered panel against the checked-out base and
  the lines each target adds; positive control on L2 finds its tokens in `graph/ga3-10/held-l2.json` and eval11's new
  `graph/eval11/history.json` (the exclusion registry), 3 s.

## 2026-12-17 20:21 PST - S4: P3 contract accepted (a census of 2,648 exposed additions); A-batch on [V, D]

* **add11 A4 [V, `e3ea9f4f04e`, 20:17:44, on origin by 20:18:10].** Launch-bound traffic predictions frozen for all
  2,648 distinct exposed 1 → 2 incumbents (2,467 GA3, 181 GA2 incl. 20 multi-batch; E 128, F 111, G 128, L 707,
  L2 1,574) before any counter. With P = 4·M·N·B live bytes: GA3 g = 2 writes and reads one plane (P/P, A3 reading of
  `projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:344,346,1194-1199,1813-1820`); GA2 writes 2P and its
  post reads 2P. Rival: the whole allocated workspace each way. Observable: TCP → TCC requests converted with
  copy-control bytes/request; six paired visits per case; launch premise 2.6243 µs from
  `graph/busyrate9/stream.json:stream_us`. Accepted; I asked for TCC → fabric requests as a diagnostic if free, since
  whether partials leave L2 decides which bandwidth PA bills.
* **D10 (20:21).** add11 says its PA freeze will carry a protected multi-batch GA3 adapter with one batch multiplier on
  partial bytes, so A-batch is registered inside A (denominator reported separately, overlap with the batch-1 pool
  not double counted). PA on L3's fp8 additions stays conditional on endpoint/packet support within 45 minutes of
  L3's registration.
* **A's size [R, eval11 E4 `457c1cfc9e8`].** 287 simultaneous GA3 batch-1 body/problem pairs (of 309 bodies) and 7 GA2
  problems; identity hits 0/0/0/0.
* **cpu11 B/C accepted** (gfx1260 entry from a public LLVM target change, refusing on missing performance constants;
  recovery patterns never a selector).

## 2026-12-17 20:29 PST - S5: panel A registered and gated; my disjointness spot check [V, M]

* **A [V, eval11 `cd3f096fb2b` 20:23:15, on origin by 20:23:22].** 310 fresh cases: 287 GA3 batch 1, 16 GA3 A-batch
  (multi-batch residual after the batch-1 membership was fixed first, E6 `tools/eval11/additions.py:sequential`) and
  7 GA2 batch 1. GA2 batch > 1 and > 65,536-dimension cells are *untested: no supply*, not negatives. Arms pinned to
  serialized packets with 33 same-device repeats (`486c5c6202a`); 2,480 untimed bitwise checks on the pool
  (`5a2de7075d4`, `graph/eval11/a-gate.json`).
* **My spot check [V].** `tools/steer11/disjoint_check.py origin/pt/codex-eval11 .../a-plan.json` over the base tree
  and every target's added lines: 0 hits on id, body, symbol and problem. 23 UID hits, all in
  `graph/eval10/{l,l2}-screen.json`, where they are refusal-reason witnesses of L's screens (e.g. `0uR2vphX3h6B` as
  the `allocation_bound`/`inline_batch` example for key [200,128,1792,384]: multi-batch keys L refused). Never timed;
  not an exposure (same situation as phase-10 S19's census witnesses).
* **Pool [M].** 95.5% idle 19:57-20:27 (29 one-minute samples); first *sampled* busy at 20:24 (A's gates on 4-5,
  add11's P3 chunks). The first GPU activity was earlier: add11's P3 pilot at 20:21:22 (review-12 R13). A is now open (registered, PA not frozen): D3 holds any label release until PA is on origin.

## 2026-12-17 20:33 PST - S6: sequencing A and L3; L3 contract accepted [D, V]

* **D11 (20:27).** If L3 is registered before PA's freeze, add11's PA-on-L3 forecast is due 45 minutes after the later
  of L3's registration and PA's freeze; cover11's L3 forecast is due 45 minutes after registration. eval11 times A once
  PA and its receipt are on origin, and L3 once both L3 forecasts (or cover11's alone if PA-on-L3 is declared out) are
  on origin; one HOLD session for both if ready within 20 minutes of each other. Labels of either only when no
  forecast is open.
* **L3 contract [V, eval11 E8 `eea417a340f`].** D7 primary (Fp − zero on fp8 GA3 rows, Fp = F0 required in every
  row), seed 11003, up to 2,000 cases, file-first sampling (every gated file first, then the least represented
  GA × direction and file × area × size cells), problems blocked across all types, proof identities closed over old
  and new releases. Accepted.
* **review-12 R8-R14 [V, their notes].** P3's launch forecast (`e3ea9f4f04e`) was on origin 20:17:52, before the
  pilot. A: 310 rows, 0 hits incl. proof aliases; gate replay 2,480 checks, no timing slots. GA2 n = 7 cannot confirm
  the old frame (recorded in D6). gfx1260 patches apply and test in an isolated tree (255/255 CTest), resource mock
  only. My S5 wording on "first GPU work" corrected (R13).

## 2026-12-17 20:40 PST - S7: cpu11 DONE; the pressure clock on fp8 (L3 secondary, L4 primary) [V, D]

* **cpu11 DONE [V via review-12 R15; read by me], `9c3ef857160`, 20:36.** Row 9 on exposed gfx1201 data
  (`notes/codex-cpu11.md:A1`, `graph/cpu11/attribution.json`): the 33-VALU issue term gives −0.139% against −1.339%
  observed on the multi-start WGM panel, −0.636% vs −5.949% on single-start, −0.506% vs −2.632% on the issue panel
  (log scale 10-19% of the observed, not a causal share). The locality proxies do not consistently explain the
  residual (Δdistinct bytes ρ −.287 on multi, wrong sign; warm misses ρ .169, sign flips on repeats). The rest stays
  unattributed and the locality weight unset. The design that would settle it is a same-body "shadow" arm (WGM 8 setup
  with identity coordinates) on a fresh panel, which needs the local GPU. gfx1260: a public LLVM compiler-target entry
  in Origami that refuses any performance request (255/255 CTest, patches under `handoff/origami-gfx1260/`). Patterns:
  only r228 meets the strict two-run recovery diagnostic. The runner stopped on DONE; I accept it.
* **D12 (20:40), fp8 pressure clock.** cover11's order after L3's forecast becomes: fp8 array microbenchmark → L4 →
  X2 (X2 adds ~10 files; the clock test asks whether the one confirmed phase-10 mechanism transfers to a new operand
  class with microbenchmark constants only).
  * L3 optional declared secondary **Fp-reuse**: the python Fp path with fp8 pressure (512 × L2 miss bytes / padded
    fp8 MFMA FLOPs) and the frozen f16/bf16 array profiles. Hypothesis: the clock depends on bytes per FLOP, not on
    the MFMA type.
  * **L4** (fresh fp8 panel after L3, seed 11004, up to 2,000). Primary fixed now, independent of L3's outcome:
    Fp8 − F0 on fp8 GA3 rows if cover11's fp8 array profiles (phase-9 array probe with fp8 fnuz MFMA, same fills
    and pressure points, 750 W, exposed calibration) are on origin before L4's registration; otherwise Fp-reuse − F0.
* **D13 (20:46), L4 ordering.** L4 is registered only after A's and L3's labels are released, so its open forecast
  cannot hold them under D3. In exchange cover11 pushes the fp8 microbenchmark contract and the exact Fp-reuse/Fp8
  definitions no later than its L3 forecast freeze; after that only the measured profiles may change the Fp8 arm.
* **Pool [M].** 37.5% idle 20:27-20:45 (18 samples; all eight busy 52.9%), 71.9% since 19:57. P3 captures on 0-3,
  proofs and gates on 4-7.
* **review-12 R16 (20:47) → relayed 20:48.** Guard gaps, not contamination: eval11's calibration binding accepted any
  `graph/cover11/*.json` as the Fp8 profile (now: the exact file, schema, knots, fills, receipt hash and first
  observed origin tip decide L4's primary); `release.py:project` must also reject a transmitted delta that is not
  100·(T/S − 1) of the transmitted endpoints; both L3 forecasters stay mandatory unless one records a withdrawal on
  origin before L3's first timed launch.

## 2026-12-17 20:56 PST - S8: P3 census captured 2 h early; PA preregistered; X1 closed [R, V, M]

* **P3 captures [R, add11 `ed26ddb0dcc` 20:53:52].** All 2,648 exposed additions captured with TCP → TCC and same-pass
  TCC → EA requests (pilot + 10 chunks; the first EA chunk ran on eight free lanes in 70 s). Wave-count mismatches on
  a few sampled dispatches are kept as counter refusals, not rescaled. A4's forecast was on origin before the pilot
  (review-12 R8); the EA supplement was checked on origin before staging (A6, causal receipts rather than wall
  clocks across the 52 s offset).
* **PA preregistered [V, add11 A7].** `PA_T = Fp_T − (E_T + H_T − E_S) + 2100 × (2·q·P/BW + [GA2]·launch_us)`,
  `PA_S = Fp_S`, with P = 4·M·N·batch live FP32 bytes, q = 1 for inline GA3 (one plane), q = 2 for GA2;
  BW = 3,733,587 B/µs from the largest phase-9 coalesced partial-write + reduce stream control with both launch
  controls debited (`graph/busyrate9/stream.json`, `tools/busyrate9/traffic.cpp`); launch_us from control medians.
  It replaces Origami's own incremental split epilogue with a measured-path traffic bill, so the delta remains an
  Origami after − before on the same incumbent, plus a mechanism term with microbenchmark constants. No coefficient
  from GEMM latency, no M, no service replacement, no S24 ρ. A stop rule: EA deltas must stay positive per GA and
  direction in the final census. Freeze due 23:15 after the attribution record.
* **P4 preregistered [V, add11 A8].** D (DRAM): all 21 exposed F GA2 2 → 1 removals, primary the skinny regime,
  FETCH_SIZE/WRITE_SIZE with copy controls, diagnostic support rule fixed in advance (≥ 15 primary cases, both median
  rates ≥ 70% of 5.3 TB/s, T/S bytes within 10%); no cap added on this evidence. R (ramp): same serialized dispatch on
  the 162 exposed G clock bodies, launch 1 vs launch 33 after a ≥ 50 ms rest, six paired blocks.
* **X1 closed [V, cover11 `dcde717abdf`].** 928/928 exposed proof checks passed across all 20 triples; exclusion
  closure `graph/cover11/x1-exclusions.json` (208 UIDs, 116 texts/symbols, 6 problems). Source ceiling with X1:
  109 files, 107,445 solution entries, 29,136,463 keys (a target, not launch coverage). Fp-reuse is declared as an L3
  secondary and the fp8 probe design is frozen (`d711bbb93e6`) before the L3 forecast (D13).
* **Pool [M].** 46.5% idle 20:27-20:54 (26 samples); the P3 census and the X1 proofs were the load.

## 2026-12-17 21:10 PST - S9: local GPU back; gfx1201 track P6b; time A now; L3 forecasts arriving [D, V, M]

* **User directive [V].** At 20:58 the orchestrator relayed: the local gfx1201 GPU is available again; runs are
  allowed under `orchestration/gpu-lock.sh` whenever needed; MI300X stays primary on the pool. The local no-GPU marker
  is gone. It was not relayed to the targets, so I relayed it in S9 (21:10:08) to all five. rocprofv3 still never runs
  on the workstation; CPU-only HIP-linked replays keep hiding /dev/dxg so they never disturb a locked local timing.
  S28 row 9 and P6 were CPU-only only until this re-enablement (steer-10 S29), and the NORTH STAR requires the local
  GPU to keep making progress.
* **D14 (21:10), gfx1201 track P6b.**
  * **G1 → add11** (its pool work is complete, A13; PA-on-L3 already frozen). Does the adopted forced-split price
    transfer to gfx1201? Same edit as P1 (S = automatic split → T = GSU 1 if S > 1 else 2, strict USO1, protected,
    batch 1) on gfx1201 incumbents. Order: CPU census of the local gfx1201 library (24,564 auto/split GSU keys in
    `orchestration/libsample/gfx1201/inventory.json`) per GA and direction, refusing below 96 eligible bodies; arms zero
    and F0 = Origami's stock gfx1201 analytical bill (refuse rather than borrow gfx942 constants); optional Fp1201 from
    an exposed WMMA array probe; exposed pilot ≤ 16 bodies; contract on origin; then eval11 registers GF (seed 11007,
    ≤ 240 bodies, disjoint from every gfx1201 registration, calibration and exposure) and times it locally under
    gpu-lock with P7. Primary F0 − zero on the GA with supply. Why G1 first: forced-split effects on MI300X were
    large (zero's median error .397 on G), so a gfx1201 transfer test is likely to resolve, whereas the phase-10
    gfx1201 WGM/USO effects (~1-3%) sat inside a .035 between-run term.
  * **W → codex-cpu11 if the orchestrator relaunches it.** cpu11's own same-body shadow-arm design
    (`origin/pt/codex-cpu11:notes/codex-cpu11.md`, A1 "What would settle it") is S28 row 9 with the device
    reauthorized. Steering for the relaunch is in its ORCHESTRATOR (S9). Requested in my STATUS Summary.
* **D15 (21:10), time A now.** The pool was 0/8 busy in the 21:07-21:09 samples (81.2% idle 20:54-21:03). With both L3
  forecasts due 21:44:54, the 21:15:44 joint window (D11) bought nothing; eval11 starts A's HOLD now and gives L3 its
  own HOLD. cover11 runs the fp8 array microbenchmark (frozen design `d711bbb93e6`) in the first free pool gap and the
  X2 live gates whenever no HOLD is set.
* **E16 accepted (eval11 `35ba22adb59`, cover11 `e5dd3c8d664`).** L5 = X2v (vector scaleAB, seed 11005), L6 = X2i
  (i8 → i32, seed 11006), each ≤ 2,000 cases, primary adopted price (no pressure extrapolation) − zero on GA3,
  registered with L4 after A's and L3's labels and after cover11's X2 live gates and exclusions are on origin.
* **A ready [V].** PA freeze `9130e06b68b` (commit 20:55:38, first seen by my watcher 20:55:47), evaluator receipt
  `e2d23fb2451` (20:58:50). review-12 R18 recomputed all 310 PA vectors.
* **L3 registered, gated, admitted [V].** `45794b4c5bc` + `379ddae1a2d` (2,000 rows, 79 files, 5,000 launch packets);
  gate `11e8832f1e69` (16,000 untimed checks); blind admission `c2e16dd9e70`. My spot check: 0 id/body/symbol/problem
  hits; the 224 UID hits are `graph/eval10/l-census.json` first-exact source witnesses, never launched. review-12 R19:
  no UID/symbol/body/problem hits against 55,092 prior tokens including A and all 116 X1 proofs. add11's mandatory
  PA-on-L3 is frozen at `9bc3180e86c` (21:08:58, first seen 21:09:17); cover11's forecast is still open.
* **P4 measured [R, add11 A12-A13].** D: both passes, 21 receipts each, 17 instrument-valid pairs. R: 162/162 G clock
  histories captured; forecasts and measurement records replay. review-12 R20: the P4 bootstrap (seed 11042) uses
  worker.partition order, not the sorted export (upper CI .019516 vs .020884); asked add11 to publish a case-order
  digest or replay recipe. No change to conclusions.
* **Pool [M].** 54.9% idle 20:27-21:03 (34 samples; all eight busy 36.3%); 81.2% idle 20:54-21:03; 72.3% since 19:57.
  Every pool job queued before 21:00 (P3, P4, X1 proofs, A/L3 gates) had finished; the next loads are A's timing, the
  fp8 microbenchmark, X2 live gates, then L3's timing after 21:45.
* **S9.1 (21:12).** cover11 froze its L3 forecast at `7ba41fb4d25` (21:10:08; review-12 R21 saw it at 21:10:16 and
  checked Fp == F0 on 4,000 endpoints with no drift from `cd92978877d`; R21 also rebuilt all 1,000 PA-on-L3 charges).
  L3 thus became ready 12 minutes after A's receipt, so D11's single HOLD applies again and D15's separate-HOLD clause
  is moot. No HOLD was set at 21:10:46 (pool clock). After timing: label hashes, then A's and L3's labels (no forecast
  open), then L4/L5/L6. cover11 runs the fp8 microbenchmark right after that HOLD; D12 decides L4's primary
  mechanically. GF counts as an open forecast under D3 once registered. add11 may start G1 now.
* **S9.1 overtaken [V].** eval11 had already timed A in its own HOLD at revision `c2e16dd9e70` after reading S9, and
  committed only A's label digest (`294550af706`, 21:11:23: labels SHA-256 `5bfa00eb…`, forecast and receipt hashes)
  before my S9.1 landed. L3 gets a separate HOLD after its receipt (`e45d7ea9a16`, 21:11:48). Chronology at commit
  level: PA freeze 20:55:47 and receipt 20:58:50 (both first seen on origin) precede the timing revision; the
  launch-level HOLD evidence is still to land (review-12 is checking it).

## 2026-12-17 21:21 PST - S10: first wave revealed and verified; L3 transfers, A fails; D16-D17 [M, V, D]

* **Chronology [V].** First timed batches: A 21:10:30.7, L3 21:12:14.7 (eval11 E18, workstation clock; the pool
  clock was 53.6 s behind). My watcher first saw A's PA freeze at 20:55:47, add11's PA-on-L3 at 21:09:17 and cover11's
  L3 forecast at 21:10:59. Both label digests (`294550af706` 21:11:23, `1135430426a` 21:15:04) precede the reveal
  (`5ec85535795`, 21:17:20). review-12 R23-R25 confirms that the receipt pushes came before the first batches and that
  cover11's fp8 array run (pool 05:10:25-05:10:43 UTC, GPUs 6-7, all eight free at entry) had more than 16 s clearance
  from both suites.
* **Independent replay [M, `tools/steer10/score_replay.py`, the revealed labels plus the frozen forecast files].**
  Every primary reproduces exactly:

| Panel / GA | n | Contrast | Δ median abs log error [95%] | Result | Median errors |
|---|---:|---|---|---|---|
| A GA3 | 303 | PA − Fp | −.00492 [−.06466, +.03977] | fail | PA .271, Fp .276, F0 .308, zero .619 |
| A GA2 | 7 | PA − (F2+GA3) | +.00103 [+.00014, +.00724] | fail | F0 .020, PA .118, F2+GA3 .117, zero .134 |
| L3 GA3 | 1,000 | Fp (= F0) − zero | −.18053 [−.20011, −.16613] | **pass** | Fp .165, Fp-reuse .141, zero .345 |

  Declared secondaries and diagnostics (same replay; eval11 E18 agrees): L3 GA3 Fp-reuse − F0 −.02410 [−.03294,
  −.01544] (additions −.022, removals −.034); PA − Fp on L3's GA3 additions **+.08210** [+.04921, +.11534] (PA worse),
  PA − zero there −.178; PA's predicted gains resolved 0/2 (GA2) and 0/58 (GA3). L3 GA2 (n = 1,000): F2+GA3 − F0
  −.0223 [−.0278, −.0148], F0 − zero −.0632, F2+GA3 − zero −.0854. Undeclared there: GA2 removals .230 under F0 against
  .148 under Fp-reuse. L3 GA3 Spearman .857, sign on resolved 90.97%, gain precision 23/45 (eval11). No S9.4 cell
  qualifies for any method.
* **Reading against the north star.** The graph's split-edit price, adopted in P1 and unchanged, transfers to a new
  operand class (fp8 operands, scalar scales, 79 never-timed files) on the magnitude metric: zero's median error is
  2.1× the adopted price's. That is a coverage-and-transfer result, not new physics. PA, the only new price this phase,
  failed on both of its primaries and was worse than Fp where it was a declared secondary, so it is not adopted and
  Fp stays the additions price. The pressure clock helps on fp8 even with f16/bf16 profiles (diagnostic only). L4
  (primary Fp8 − F0, fixed in D12) now tests that prospectively.
* **D16 (21:21), L4 secondaries.** Declared in L4's registration before timing: Fp-reuse − F0 on GA3 (a prospective
  replication), Fp8 − Fp-reuse on GA3 (does the measured profile add anything?), and on GA2 by direction Fp8 − F0
  and Fp-reuse − F0. cover11's L4 forecast carries F0, Fp, Fp8, Fp-reuse, F2, F2+GA3 and zero on every row.
* **D17 (21:21), forecasters.** add11 is not a mandatory forecaster on L4-L6 unless it declares on origin before L4's
  registration. It stays GF's forecaster. Its order: G1, the A15 measurement join, the P4 report. Optional pool
  filler: a post-reveal counter census of L3's 2,000 bodies (S and T, the P3 counters) checking whether measured
  L2 → EA bytes per padded FLOP order the F0 and Fp-reuse residuals. Diagnostic only; L3 is exposed from now on.
  cover11: after the L4-L6 forecast, a CPU census sizing P2's third stage (195 FreeSize-without-exact-incumbent,
  100 non-static StreamK, 16 experimental-selector files) for phase 12; an optional i8 array probe as an L6 secondary.
* **Coverage [M, `tools/steer11/coverage.py`].** Timed held-out MI300X incumbents in phase 11: **2,310** (A 310 from
  20 files, all among phase 10's 26; L3 2,000 from 79 new files). gfx942 logic files covered by held-out timing,
  cumulative: **105 of 859** (phase 10: 26). Suite time 32.14 s + 141.84 s, with 14.65% and 13.50% zero-busy GPU
  samples inside the suites (eval11 E18).
* **Pool [M].** 58.5% idle 20:27-21:21 (all eight busy 34.6%), 61.2% since 21:00, 70.9% since 19:57. The timed suites
  are short (174 s for 2,310 bodies); the idle time is in the CPU-side forecast and registration windows, as in phase
  10. The gfx1201 track (G1, GF) runs on the local GPU and does not change the pool numbers.

## 2026-12-17 21:41 PST - S11: L4-L6 registered (5,893 incumbents, 88 new files in the phase); G1 has GA2 supply [V]

* **Registration [V, eval11 `21be7868633`, 21:27:00].** One joint draw, file-first, with each file represented:
  L4 2,000 scalar-scale fp8 (79 X1 files, 4,091,665 eligible keys, GA2 and GA3 500 additions + 500 removals each);
  L5 2,000 vector-scale fp8 (5 files); L6 1,893 i8 → i32 (4 files; what the fixed draw returned, no backfill).
  593 repeat IDs, 13,792 serialized launches. eval11's release guard now requires all seven L4 arms (review-12 R26:
  F2 had been optional in `release.py:project`; relayed 21:24:57 as S10.1, fixed before the receipt). cover11 is the
  only forecaster (D17). L4 blind gate: 16,000 untimed checks (`50feec487bd`). cover11 froze the seven L4 arms at
  `5cc0145d92f` (21:36:23). L5/L6 forecasts are due 22:12:00.
* **My spot check [V, `tools/steer11/disjoint_check.py`, now whole-token].** L4, L5 and L6: 0 id/body/symbol/problem
  hits against the base tree and every target branch. The UID hits (110, 64, 55) are all in
  `graph/eval10/l-census.json`, the phase-10 census's first-exact source witnesses, never launched, as for A and L3.
  The first run of the checker reported one problem hit each on L4 and L5. Both were prefix false positives:
  phase-10 F's shapes have batch 152 and contain the batch-1 key as a substring. The checker now counts only whole
  tokens and reports prefix matches as substring-only. review-12's independent release walk (after R26) also found
  zero collisions across all 131 exposed proofs, A, L3 and L4-L6.
* **Coverage once L4-L6 are timed [plan, not yet measured].** 8,203 phase-11 held-out incumbents from 108 files, 88 of
  them new; cumulative 114 of 859 gfx942 logic files. That is the interface's 118-file ceiling (cover11 C25) less the
  files no panel drew.
* **G1 [V, add11 A17 + `007d9fce854`/`f7406fbec81`/`3ec4a2a3f0d`, review-12 masked replay].** The local gfx1201
  library has GA2 only (no GA3). After the exposure closure (6,237 blocked release indices, 2,647 shapes) there are 341
  automatic-split GA2 bodies. The directional counts of 319 and 59 share 37 bodies and must not be added. GF therefore
  tests GA2. Twelve exposed pilots are sealed with typed launch commitments; the pilot runs next under gpu-lock.
  review-12 asks that the split and host geometry be verified from the pilot before GF registers.
* **Watcher lag.** My watcher reported nothing between 21:33 and 21:40 while a slow checker run loaded the machine. For
  that window I use eval11's and review-12's first-seen times, not mine.

## 2026-12-17 21:59 PST - S12: wave 2 revealed and verified: the pressure clock transfers to fp8 prospectively [M, V, D]

* **Chronology [V].** Forecasts on origin (review-12's first-seen times; my watcher lagged in this window): L4
  `5cc0145d92f` 21:36:29, L5 `ad7bc3c4f4a` 21:41:29, L6 `701bd89a9fe` 21:45:03. One joint HOLD (pool samples
  near 95% busy on all eight at 21:49:25), released by 21:52. Label digests: L4 `bf4c086f209` 21:49:16, L5 `a49009750c2`
  21:51:09, L6 `e184173cf31` 21:52:32. Reveal `b05982c6137` 21:54:53. review-12 replayed all 473 raw batches.
* **Independent replay [M].** Every primary and every D16 secondary reproduces exactly:

| Panel / cell | n | Contrast | Δ median abs log error [95%] | Result | Median errors |
|---|---:|---|---|---|---|
| L4 GA3 (fp8, scalar scales) | 1,000 | **Fp8 − F0** (primary, D12) | −.03537 [−.04489, −.02605] | **pass** | Fp8 .121, Fp-reuse .129, F0 .156, zero .347 |
| L4 GA3 | 1,000 | Fp-reuse − F0 (D16) | −.02721 [−.03499, −.01890] | replicates L3 | |
| L4 GA3 | 1,000 | Fp8 − Fp-reuse (D16) | −.00816 [−.01378, −.00352] | measured profile helps | |
| L4 GA2 removals | 500 | Fp8 − F0 (D16) | −.15022 [−.16206, −.13841] | large gain | |
| L4 GA2 additions | 500 | Fp8 − F0 (D16) | +.01986 [+.00801, +.03396] | worse | |
| L5 GA3 (vector scales) | 1,486 | Fp (= F0) − zero (primary) | −.25964 [−.28153, −.23896] | **pass** | F0 .169, zero .428 |
| L6 GA3 (i8 → i32) | 1,401 | Fp (= F0) − zero (primary) | −.24428 [−.26984, −.21417] | **pass** | F0 .190, zero .435 |

  GA2 on L5/L6 (secondary): F2+GA3 − F0 −.0256 and −.0243 (both below zero), F0 − zero −.424 and −.471.
  Fp-reuse − F0 on L4 GA2: removals −.099, additions +.005.
* **Signs [M, limit].** As in phase 10, sign accuracy on resolved rows is no better than "always slower": L4 GA3
  923/992 (Fp8) vs 917, L5 GA3 1,411/1,478 vs 1,422, L6 GA3 1,342/1,391 vs 1,350. Predicted-gain precision: L4 GA3
  22/40, L5 10/33, L6 12/34. No S9.4 cell qualifies (eval11, review-12). The graph prices how much a forced split
  edit costs. It still cannot say when an edit helps.
* **Reading against the north star.** The one mechanism phase 10 confirmed, the pressure clock, transfers
  prospectively to a new operand class. Its fp8 array profile came only from an exposed microbenchmark
  (`4fc318fa855`), and it reduced the fp8 GA3 magnitude error by a further .035 over the native bill (zero's error is
  2.9× Fp8's). The bytes-per-FLOP reading (Fp-reuse) replicates, and the measured profile adds a small,
  significant amount on top of it. The adopted bill transfers to vector-scale fp8 and to i8 → i32 with nothing refit.
  The clock should not be ported to GA2 additions. GA2 removals gain strongly (−.150), which is a phase-12 candidate,
  not yet an adoption.
* **Coverage [M].** Timed held-out MI300X incumbents in phase 11: **8,203** (A 310, L3 2,000, L4 2,000, L5 2,000,
  L6 1,893; 8,064 resolved beyond noise), from **108** distinct gfx942 logic files, 88 of them never timed before.
  Cumulative held-out file coverage: **114 of 859** (phase 10: 26). Suite time this phase: 32.14 + 141.84 + 326.35 s.
* **D18 (21:59), L7 approved.** X2g is a single BF16 B-gradient file (143,664 keys; both-output proofs 16/16, cover11
  `c9ac5a9fdf8`). The panel is GA2 1 → 2 only; primary (F2+GA3) − Fp, secondaries − F0 and − zero; BF16 on the frozen
  pressure path. It revives S28 row 4 (GA2c, dropped in D6 for lack of supply) as a preregistered primary on a fresh
  ABI. So far "F2+GA3 is better on GA2 additions" is only a secondary pattern: L3 −.050, L5 −.026, L6 −.024, with A's
  n = 7 the other way.
* **cpu11 relaunched [V].** The orchestrator relaunched codex-cpu11 for W (`741ad03b52a`, 21:54), with a condition:
  stop all local GPU work if `~/pt-local/no-local-gpu` reappears. I relayed that condition to add11 and eval11 for
  GF. My STATUS request is withdrawn.
* **P2 third stage sized [V, cover11 C36].** 311 FreeSize/StreamK/experimental files hold 77,918 schedule rows and 0
  exact keys, so there is no exact incumbent without a selection model. That is phase-12 scope.
* **Pool [M].** 72.5% idle since 19:57, 65.9% since 20:27, 75.3% since 21:21 (all eight busy 17.5%). Five timed panels
  used 500 s of suite time in total. add11's L3 fabric audit (2,000 exposed jobs) is the next filler.

## 2026-12-17 22:22 PST - S13: user directive (feed the pool, parallel sessions, second cluster); four sessions launched; D19-D20; R33 correction [D, V, M]

* **User directive acknowledged (22:00, via the orchestrator).** Keep the 8x MI300X pool continuously fed, launch
  more parallel Codex sessions for independent in-scope work, and use the second Slurm cluster: MI300X overflow
  only after the pool is saturated, Linux gfx1201 nodes for counters and heavy gfx1201 runs. Claude steers and
  schedules; Codex does the engineering. Pool state behind it [M]: 75.2% idle since 19:57, 81.6% since 21:21, and
  **100% idle from 21:55 to 22:11** (15 samples). The five timed suites used about 500 s in total. The rest of
  the time the pool waited on CPU-side forecasting and registration, and no exposed filler was queued.
* **Sessions launched [D].** Specs `ccac3d815cb` and `1fee1ef2bff` (tcov11; xcov11's f64/converted-fp8 task moved to it). Each builds on cover11's frozen interface
  as separate modules, or only uses revealed data, and leaves registration, timing and disclosure to eval11.

| Session | Work | Scope | Panels |
|---|---|---|---|
| codex-xcov11 (22:13) | P2b: f32 without XF32 (X3f) and swizzled/sparse operands (X3s) | 43 files, 3.36 M exact keys | L8 (seed 11008), L9 (11009) |
| codex-attr11 (22:15) | Pool counter attribution on the 8,203 revealed phase-11 bodies (A, L4-L6; add11 keeps the L3 fabric audit): pressure input vs measured L2 -> fabric traffic, dispatch clocks, GA2 removals vs additions, signs | exposed only, no price change | none (atlas and phase-12 hypotheses) |
| codex-burst11 (22:19) | Second-cluster enablement: ROCm 7.1 builds on compute nodes, a Slurm wrapper with pool-like receipts, Linux gfx1201 counters for W (with cpu11), MI300X overflow on request, CU-variant inventory for the 180 gfx942_<N>cu files | infrastructure, no forecasts or labels | none |
| codex-tcov11 (22:22) | P2c: T0 audit of why 210 native files have no held-out incumbent; then the bindable ones (L10), then extensions for mixed f8n/f16, epilogue ABI, scale/aux/amax, converted MFMA, f64, i8/i8/i8, complex (L11) | 138 type files + 72 small-class files | L10 (11010), L11 (11011) |

  Census of the 745 uncovered files by phase-10 reason [M, `graph/eval10/l-census.json` minus the 114 covered]:
  free size 195, different CU count 180, operand type 138, StreamK 100, scale/aux/amax or gradient 36, f32 without
  XF32 23, swizzled/sparse 20, experimental selector 16, epilogue ABI 13, converted MFMA 12, not strided dense 8,
  serialized-release check 4. Of the 138 type files, 80 are fp8/bf8 families that X2 already prices but L4/L5 never
  drew (4 to 40 exact keys per file), hence tcov11's audit first. The 311 free-size/StreamK/experimental files have no
  exact incumbent (C36) and the 180 CU-count files need other hardware; both stay out of phase-11 panels.
* **D19 (22:17): pipelined timing, no joint HOLDs.** eval11 times each panel as soon as its own forecasts are on
  origin and holds the pool only for that panel's suite. Builders announce timing intent in their notes. Exposed
  filler (attr11 counters, add11's L3 fabric audit, xcov11/tcov11 proofs, cover11 X2g checks) runs on every free GPU
  in chunks of at most 10 minutes that check HOLD first, and at most 5 minutes while a frozen forecast waits for
  timing. P7 is unchanged: labels are released only when no forecast is open.
* **D20: second-cluster plan.** (1) Linux gfx1201 nodes: W's counter passes and heavy gfx1201 runs (burst11 runs
  them for cpu11). GF stays on the workstation: its pilot, gates and A/A identity were measured there, and it is a
  short local run under gpu-lock. (2) MI300X overflow only when the 8x pool is saturated, for exposed proof and
  counter chunks. A timed held-out suite there would be a separate regime with its own A/A floor, under eval11's
  control, and compared only within that machine and SKU. (3) The CU-variant inventory feeds the phase-12 proposal.
* **R33/R35 correction [M].** S12's sign counts used |observed| > floor, not E29's registered resolved mask (which
  adds the small-effect repeat criterion). From the registered scorecards (`b05982c6137:graph/eval11/l{4,5,6}-score.json`,
  GA3), model vs always-slower hits over resolved rows: L4 913 vs 909 of 975 (Fp8), L5 1,405 vs 1,417 of 1,466,
  L6 1,336 vs 1,345 of 1,385. Predicted-gain precision: 20/40, 9/33, 11/34. I recomputed these from the scorecards;
  they match review-12. The conclusion stands: no consistent sign skill across panels.
* **L7 registered [V].** eval11 `ce86141e3d6` (22:14:01): 384 BF16 B-gradient incumbents, GA2 1 -> 2; primary
  (F2+GA3) - Fp, 10,000 draws, seed 11017. Forecasts frozen 38 minutes early: cover11 `f38d63da96c` (22:19:53) and eval11's
  projection `a8bcd3a53bf` (22:21:03). eval11 announced a single-panel pool window under D19 (`f5e125b6165`). My whole-token check (id, uid, body, symbol,
  problem; 1,920 tokens) finds no hits on any target branch, cover11's X2g proofs included. The only hits are
  5 UIDs in `graph/eval10/l-census.json`, the phase-10 source census, as for L4-L6.
* **First effects of D19 [V].** add11 sealed its remaining L3 fabric chunks for all free pool lanes
  (`d9476843ddb`, 22:20). cpu11 sent W's exposed counter plan to burst11 (`b5f12350806`). Each new session got a
  first-contract entry in its ORCHESTRATOR.md (22:18-22:22). Due dates: first receipts or proofs by 00:30;
  tcov11's T0 totals by 23:30.

## 2026-12-17 22:31 PST - S14: L7 passes (F2+GA3 on GA2 additions, fresh ABI); second cluster at full use; D21 replication; T0 correction [M, V, D]

* **L7 revealed and replayed [M, V].** eval11 `a427478d19f` (22:25:32).
  - Chronology: registration `ce86141e3d6` (my watcher 22:14:35); cover11 forecast `f38d63da96c` (seen 22:20:02);
    evaluator receipt `a8bcd3a53bf` (remote reflog 22:21:08 per review-12 R39; my 45-s poll saw it at 22:21:50);
    first batch 22:21:24.8; digest-only push `72f2ff0691d`; reveal.
  - One 24.38 s suite on all eight GPUs (750 W, 304 CUs).
  - My replay from the labels and cover11's frozen vectors (seed 11017, 10,000 draws) gives the primary
    **(F2+GA3) − Fp −.06812 [−.07930, −.05459], pass**.
  - Median errors: F0 .204, Fp (= F2) .229, F2+GA3 .161, zero .636. Secondary F2+GA3 − F0 −.04363 [−.06200, −.02466]
    (E39).
  - Registered-mask signs, recomputed: F2+GA3 372/380 vs 379 for always-slower. Gain precision 1/13 (F0: 377, 1/8).
* **Reading.** F2+GA3 on GA2 additions now holds as a preregistered primary on a fresh ABI (BF16 B-gradient, one new
  file, 384 bodies). Before this it was only a secondary pattern (L3 −.050, L5 −.026, L6 −.024).
  - It is a candidate for adoption as the GA2-additions price in the verdict.
  - The price still understates the addition cost: median observed +88.9% vs +52.5% predicted.
  - It cannot call gains.
* **Coverage [M].** Phase 11: 8,587 timed held-out MI300X incumbents from 109 files (89 new). Cumulative 115/859.
* **S13 correction [V, tcov11 T0 `e9074f9e8df`].** The 210 residual type and small-class files have **no** bindable
  supply today:
  - 206 are outside the frozen interface: GridBased-only grouping, side outputs, two-FNUZ-input typing, missing
    Double and complex tokens.
  - 2 have no legal split.
  - 2 would bind only 26 keys, all already exposed.
  S13 said the 80 FNUZ-pair files were priceable but never drawn. That was wrong: only 12 of them pass X1/X2v type
  and epilogue checks, and all 12 are Equality tables. L10 (seed 11010) stays unused.
  tcov11's order of work:
  1. X4t: the explicit F8/B8 → BF16 TN file (285,319 keys), on the unchanged scalar FNUZ wire and L4 ladder. Panel
     L11, primary GA3 Fp8 − zero.
  2. An Equality-table extension (first the 12 matching FNUZ files).
  3. Mixed F8/half.
  4. Side outputs.
  Complex stays refused: Origami has no complex gfx942 MFMA table.
* **User approval (22:24, via the orchestrator).** Use the second cluster as much as possible alongside the pool
  until the user says otherwise. That covers its MI300X capacity and its Linux gfx1201 nodes with counters.
  - Slurm hygiene is strict: only our own pt-* jobs, never touch other jobs, never compute on the login node.
  - S13's "overflow only" (D20) is superseded.
* **D21: second-machine replication.** burst11 re-times the revealed panels (A, L3-L7) on the cluster's MI300X nodes
  using eval11's replication kit (E41, `1d425e1e136`).
  - Tools and launches are unchanged. Each node gets its own A/A floor. The plan is preregistered with ptq before
    acquisition.
  - The predictions are the forecasts frozen before the first pool timing, so nothing is re-forecast.
  - It tests whether the adopted prices transfer to a second machine of the same SKU, which may run in a different
    power and clock regime. The north star needs that test before any handoff.
  - GF gets the same treatment on the Linux gfx1201 nodes after its reveal. I replay the primaries.
* **Access fix [V].** burst11's first batch ssh to the cluster was refused (B1). I reproduced the refusal. The
  cluster's short name works as a batch-mode ssh destination (exit 0), and burst11 confirmed access at `018b4963ae9`.
  No name was written to any tracked file. A scan of the four new branches' added lines finds no host-like names.
* **Contracts accepted:**
  - attr11 T1 (`cecefdbef58`, frozen at `c5c4bde745e`), L4 first.
  - xcov11 X0/X1: four X3f and 14 X3s GridBased tables first. eval11 fixed L8 at draw 9421108 / seed 11008 and L9 at
    9421109 / 11009.
  - burst11 B0.
  - tcov11 T0 and T2a.
* **codex-review-11b launched (22:30:46).** It is the adversarial reviewer of xcov11, tcov11, attr11 and burst11
  (spec `54ee9e37216`). review-12 keeps cover11, add11, eval11, cpu11, steering, and the P7 chain of every panel
  (R39 acknowledged the split).
* **Pool [M].** 49.9% idle from 22:20 to 22:26: all eight GPUs held the L7 suite, then the pool went idle again. The
  fillers (attr11 acquisition, add11's L3 fabric chunks) start now that their contracts are frozen.

## 2026-12-17 22:47 PST - S15: disk emergency (my launches); GF recovery and W re-attempt approved; D22; north-star table [V, D, M]

* **Disk emergency [V].** The workstation filesystem ran out of space at 22:37: cpu11 saw 3 MiB free, eval11 under
  0.5 GiB at 22:43. LLVM's "No space left on device" stopped two local runs:
  - GF's local timing, before any timed slot of its current case (eval11 E42; 138 first passes sealed).
  - The repeat stage of cpu11's exposed W pilot (incomplete; no scoring).
  The cause was my S13/S14 launches. Each new worktree is a 6.5 GB sparse checkout, and I created five (32.5 GB)
  plus a failed sixth (eqcov11, 2.9 GB) on a disk that was already nearly full. I did not check headroom first.
  Actions:
  - Removed the failed eqcov11 worktree and its local branch (never pushed).
  - codex-review-11b stops after its current round (STOP sentinel, 22:46). It handed its open checks back to review-12
    (`5ba14b2b2f4`). Its worktree goes once the runner exits (+6.5 GB).
  - **D22** to all sessions: check free space before every chunk, build or launch; start only with at least 4 GiB
    free; stop in flight under 1 GiB.
  - A background alert fires below 5 GB free.
  - Free space is 8.9 GB now.
  **Escalation (Blockers):** the orchestrator or the user should free old phase data. The largest directories under
  ~/pt-data belong to finished sessions: codex-handoff9 12 GB, codex-review-5 4.9 GB, codex-handoff 4.2 GB,
  codex-ga3-10 4.0 GB, codex-col-transpose 3.7 GB. /tmp holds 5.6 GB. I am not deleting other sessions' files.
* **GF recovery exception approved [D].** It covers only the hash-identified pre-timing failure in E42 (BINDs
  only; no PACK, GATE, PAIR or SLOT):
  - Preserve the failed bytes.
  - Attest the prefix and the unmodified E41 command, probe, gates, jobs and forecasts.
  - Continue from the untimed case through the remaining processes, repeating no timing.
  - Resume only with at least 4 GiB free.
  If a case is cut after its first timed slot, GF is inconclusive and is never analysed as a prefix. **W:** the first
  pilot attempt stays refused. A new attempt ID for all four exposed controls is approved under the same headroom
  rule, without reading first-attempt durations.
* **Equality extension.** cover11 set DONE at 22:34:09, before my 22:33:49 request reached it. The replacement
  session, eqcov11, could not be created (disk). The task returns to tcov11 as its third priority, after X4t and
  mixed F8/half. L12 (seed 11012) only if about 10 or more files have fresh supply after closure.
* **cover11 DONE verified [V].** My finalize-history replica on `11ac30621f5`: no old base, 0 host hits. review-12
  checked completion and L7 isolation (`a13b5b568a3`).
* **Progress [V].**
  - xcov11 released X3f proofs and closure (`b8f23a3e415`) and requested L8 (`a40b245bfa3`).
  - tcov11 bound X4t to the frozen scalar wire (`d301f376971`).
  - attr11 audited its first L4 instrument controls on the pool (`258feeb744b`).
  - burst11 isolated its compute-node SDK bootstrap after a missing-telemetry refusal (`0c8ebcc7441`).
  - review-11b Q1 (D21 node guard: 304 CUs, cap, clocks, mode, runtime, stable opaque node binding) and Q4 (X3fa
    helper-symbol negative test) were relayed.
* **North star so far [M, registered scorecards; tools/steer11/northstar.py].** Adopted price vs zero, median
  absolute log error and Spearman:

| Panel / cell | n | Price | Error (price / zero) | Spearman [95%] | Sign hits (always slower) / resolved |
|---|---:|---|---|---|---|
| A GA3 | 303 | Fp | .276 / .619 | .872 [.834, .900] | 301 (303) / 303 |
| L3 GA3 (fp8) | 1,000 | Fp = F0 (Fp-reuse) | .165 (.141) / .345 | .856 (.867) | 887 (877) / 975 |
| L4 GA3 (fp8) | 1,000 | Fp8 | .121 / .347 | .856 [.834, .875] | 913 (909) / 975 |
| L5 GA3 (vector scales) | 1,486 | Fp = F0 | .169 / .428 | .827 [.806, .846] | 1,405 (1,417) / 1,466 |
| L6 GA3 (i8) | 1,401 | Fp = F0 | .190 / .435 | .809 [.786, .829] | 1,336 (1,345) / 1,385 |
| L7 GA2 additions (bf16 grad) | 384 | F2+GA3 | .161 / .636 | .829 [.790, .859] | 372 (379) / 380 |
| L4 GA2 (fp8) | 1,000 | Fp8 | .176 / .325 | .632 [.586, .674] | 888 (895) / 979 |

  Magnitude: the price beats zero by a factor of 2.2 to 4.0 on every GA3 panel, and Spearman is .81 to .87. GA2
  ranks are weaker (.50 to .63 on fp8 GA2). Signs track "always slower" within a few counts: ahead on the fp8 GA3
  panels, behind on L5, L6 and L7.

## 2026-12-17 23:02 PST - S16: L8 registered and clean; counters do not support the pressure clock's presumed mechanism; pool 19.5% idle [V, M]

* **L8 registered [V].** eval11 `120009d86b3` (22:56:08; my watcher 22:56:44): 2,000 native Float (f32 without XF32)
  incumbents from xcov11's four full GridBased tables.
  - Composition: GA3 433 (267 additions, 166 removals) and GA2 1,567 (all 1 → 2 additions).
  - Primary: Fp − zero on GA3 (Fp = F0 on f32), 10,000 draws, seed 11008. The GA2 secondaries (F2+GA3 − F0 and
    − zero) test L7's additions result on a second dtype.
  - The forecast is due by 23:41.
  - My whole-token check (10,000 tokens: id, uid, body, symbol, problem) finds no hits on any of the 10 target
    branches. The 47 UID hits are all in `graph/eval10/l-census.json` (source census), as for L4-L7. eval11
    certified 168 roster comparisons (`c86158c113a`), and review-12 R42-43 verified the packets.
  - Coverage after L8 is timed: +4 files, 119 of 859 cumulative.
* **First mechanism evidence [M, attr11 T5 `01c52f23c3a`, exposed L4 and L3, descriptive].** The pressure input does
  **not** reliably order measured main reads.
  - On L4 GA3 additions the edited endpoint is anticorrelated with them (Spearman −.399 [−.485, −.310]). Its 249
    predicted zeros have nonzero measured reads (Origami counts warm A/B operand misses before MALL; the counter has
    no operand filter).
  - Only GA2 additions show the expected positive ordering. There, the paired change in total fabric requests ranks
    the signed timing residual (F0 +.591, Fp8 +.649), and full read+write bytes give +.569. This points to the
    split's output and post path, not A/B pressure. It is consistent with L7 (F2+GA3 wins on GA2 additions).
  - On GA3 additions, the change in main TCC hit fraction orders the residuals (+.655 for F0, +.573 for Fp8), while
    EA request ordering is negative.
  - The fp8 clock's GA2 asymmetry is on the price side. F0 already underprices additions (residual +.249) and
    overprices removals (−.240). Fp8 barely moves additions (−.004) but shifts removals by −.060.
  **Reading:** the pressure clock's held-out gains in magnitude are real (L4 and earlier), but this counter evidence
  does not support its presumed mechanism (A/B L2 misses). Phase 12 should test the mechanism the counters point to
  (hit-fraction change on GA3; output/post traffic on GA2 additions) as a new edge on a fresh panel, not refit
  this one.
* **W1b [V].** cpu11 ran a fresh exposed pilot attempt under D22 preflight (`88ff1d4daac`, `6d92916d324`) and pinned
  its receipt and score digests under P7 (`98ceebaa3a1`, `49b78b7a331`). It asks eval11 for a distinct W draw seed.
  The local GPU lock was held 22:51-22:53 and is free since.
* **Disk and pool [M].** 16 GB free, stable since 22:51, with no D22 refusals reported. Pool idle is **19.5% since
  22:36** (78-87% busy per GPU). The attr11 R chunks fill all eight lanes for about 114 s each, between add11's L3
  fabric chunks and the proof gates. Phase-11 cumulative idle since 19:57 is 64.7% (phase 10: 89.5%).

## 2026-12-17 23:16 PST - S17: GF second stop and D23 resolution; L8 bounded admission; W seeds; L12 designed [V, D]

* **GF stopped a second time [V, eval11 E47 `d6d904a4958`].** At 23:04:28, during the resumed run, process 301
  (`repeat-gf11-4e814be6e7e3df31`) exited with no output at all (not even DEVICE). The cause is unknown and nothing
  links it to storage: 16 GB was free.
  - Sealed: all 229 first passes and 60 repeats.
  - 11 timed repeats in the aborted chunk are unsealed (no closing device check or ledger commit). 158 repeats have
    no receipt.
  - review-12 R44 and eval11 default to "inconclusive". S15's exception covered only E42.
* **D23 (23:15), decided before any GF label is read or disclosed.**
  1. Quarantine the 11 unsealed timed repeats: hash-pinned, never read, never used.
  2. Treat process 301 as a technical failure before timing.
  3. Resume the repeat pass **once**, in fresh processes with the unchanged commands and the original order: the 11
     quarantined cases, then 301, then the remaining 158. Record return codes from now on.
  4. Score exactly as registered once all 229 repeats are sealed.
  5. Any further failure before full sealing makes GF inconclusive (descriptive only).
  Reason: the primary population (229 first passes) is complete and sealed. No measurement anyone has read is
  replaced. GF is the phase's only test of the forced-split price on a new device. D23 is withdrawn if eval11 or
  review-12 shows a selection channel it misses. The local GPU goes to GF now; W cannot register until W1b's
  digest is disclosed after L8's P7 closes.
* **L8 admission [V].**
  - eval11's first blind gate hit its 560 s cutoff at 1,600/2,000 cases (E48): preserved, not admitted, and no
    timing or pricing on it.
  - The gate is re-run as two bounded 1,000-case halves (even/odd IDs) on GPUs 4-5, with the full denominator and
    the same jobs.
  - review-12 R45: L8's full release walk (2,000 picks after 140 exposed checks and all earlier panels) has no UID,
    symbol, text or problem hits, extent aliases included.
  - The forecast is due 23:41:23.
* **W draw fixed [V, E46].** Draw seed 1201120 and paired bootstrap seed 11020, so the 11008 collision is resolved.
  The original wire order stays 11008. The preview is 93 short-work + 3 original-envelope cases from 11 files, with
  no price or timing used in sampling. Registration waits for W1b's disclosure and clearance.
* **L12 (FNUZ Equality) is viable [V, tcov11 E0 `c06f1ecf6da`].**
  - Equality tables differ from their GridBased witnesses only in the selector: the same ExactLogic choice,
    serialized solution, arguments, GSU, grid and workspace on both exposed controls.
  - Fresh supply after joint closure: 10 of 28 files, 190 keys, 104 problems (189 GA2 additions, 1 GA3 removal).
  - A GA3 primary is impossible, so **L12's primary is (F2+GA3) − F0 on GA2 additions** (seed 11012). It tests
    L7's price on a third ABI against the native bill. Secondaries: (F2+GA3) − Fp8 and F0 − zero.
  - tcov11 also corrected a leading-dimension order bug (D,C,A,B), which changes no surviving key.

## 2026-12-17 23:24 PST - S18: D23 amended by review-12 R46 and released; D24 P7 sequencing; X3s released [D, V]

* **D23 amended [V, review-12 R46].** review-12 found no adaptive selection channel provided the decision is frozen
  before any access, the sealed prefix is exact, and nothing is left to discretion. Amendments, all accepted and
  relayed to eval11 (23:24):
  - Pin the hash of the 289 sealed receipts (`5c2c1b21ac02…`) and the 25 locks. Keep the 11 quarantined repeats
    byte-identical and unread.
  - Exactly 169 fresh processes: the 11 replacements, 301, then 157 more. My S17 "158" counted 301 twice.
  - Keep return codes and closing attestations.
  - Disclose the technical exception, the risk of interruption- or time-dependent missingness, and the discontinuous
    repeat pass, which affects resolution only.
  - The 229 first-pass labels and the primary stay immutable.
* **D24 (23:23): P7 under pipelining.** Builders freeze each forecast as soon as it is mechanically ready (target
  15 minutes, hard limit 45). eval11 reveals at the first moment no forecast is open, and registers the next panel
  right after a reveal, so open windows do not chain and block every reveal. Timing is never delayed for this.
* **Releases [V].**
  - xcov11 released X3s (`43385b99a05`): 64 untimed checks, eight exact witnesses, six zero-supply refusals. It
    then requested L9 (`b613ea5b981`).
  - tcov11 froze exposed Equality prices after reciprocal controls on all 32 serialized calls (`96884882354`), and
    bound mixed Half/F8 storage to the Half MAC (`74a16e03344`; exposed prices only).
  - burst11 froze its W2a Linux gate on the four exposed W controls (`b88b63c2650`).
* **Pool and disk [M].** Pool idle 30.4% since 22:36, with the L8 blind gate halves on GPUs 4-5 and fillers on the
  rest. Disk 14 GB free.

## 2026-12-17 23:40 PST - S19: GF terminal (descriptive); D25 no held-out timing on the workstation, W to a gated Linux node; L8 frozen on time; R48 closed [V, D, M]

* **GF terminal [V].** E53 (`40fc06cbd7e`): process 402 of the D23 continuation returned -11 with empty streams at
  23:31:10 PST. 397 records sealed (229 first passes, 168 repeats), 4 unsealed, 57 missing. Under D23 GF is
  descriptive only. review-12 R53 confirmed the terminal condition independently and ruled out any score, resolution,
  transfer claim, further attempt or reuse of the bodies as fresh supply. eval11 disclosed GF descriptively
  (`522b3e8d7df`): 229 first passes, median observed +39.2%, median |clone| 0.80%. I considered moving GF's
  acquisition to a native Linux gfx1201 node and rejected it: in substance that is the third attempt D23 and R46
  excluded before the failure, and R53 forbids reuse of the bodies. The split price's transfer to a new device stays
  untested in phase 11.
* **D25, 23:38 [D] (exposed evidence only; no held-out W label exists).** The W1b disclosure (`6d660d813b5`) shows
  the workstation cannot resolve W's effects with W's protocol: within-body block SD .50-1.76 log, exact clone U/N
  -2.98% on the first pass and +18.53% on the repeat (gap .311 log), 0/28 contrasts resolved; the frozen endpoint
  veto did not fire, which is not equivalence. GF's protocol had 0.80% clone noise on the same GPU, so W's protocol
  and bodies (single-start, one checked event per block) are as much the cause as the machine [H]. Decisions, sent to
  eval11, cpu11, burst11 and review-12:
  - No held-out timing on the workstation for the rest of phase 11.
  - W keeps its E49 registration (96 bodies, draw 1201120, bootstrap 11020, cpu11's conditional forecasts) and is
    timed on one native Linux gfx1201 node of the second cluster through burst11 (ptslurm with a pushed freeze, Q1
    node guard, one stable node binding), only if that node first passes a resolution gate on W's four exposed
    controls: exact clone U/N panel median |log| <= .01 in each of two passes, first/repeat gap <= .02 log, median
    within-body block SD <= .02 log. The gate is fixed in a pushed ptq record before the controls are timed there;
    cpu11 and eval11 may tighten it, not loosen it.
  - If the gate fails, or no node has passed by 03:30, W is not timed in phase 11 and its 96 bodies stay fresh
    supply for phase 12. There is no workstation fallback. Linux numbers are a separate regime, never pooled with
    W1/W1b.
* **L8 frozen on time [V].** xcov11 froze the five-arm forecast at `b720015e27f`. Tracking ref 23:33:25, deadline
  23:41:23, 9 minutes after the admission request (`2e15407097a`), within D24's 15-minute target. eval11's suite
  release `9fd0cea6d0c` was pushed at 23:34:48. review-12 R52 replayed all 2,000 five-arm prices (Fp = F0 on f32)
  and corrected a label: the GA2 fallback denominators are 433 inline (no fallback), 1,175 profiled post, 332
  different helper, 60 out of profile.
* **R48 closed [V].** burst11 `ed5d7c768ea` refuses GPU payloads without a pushed freeze at submit and at execute;
  review-12 confirmed both paths closed at 23:32.
* **Second cluster, MI300X [M, read-only queue queries at 23:31].** burst11's exclusive MI300X smoke (queued since
  22:30) is at the head of the queue, waiting for resources. At that moment the only idle MI300X nodes were in a
  partition our accounts cannot use; the rest were reserved by standing reservations or allocated. D21 waits on
  cluster capacity, not on preparation.
* **Signs across all revealed first passes [V, attr11 T8, exposed].** With the frozen GA3 Fp (Fp8 on L4) and GA2
  F2+GA3 vectors, 7,600 of 8,064 resolved signs are right vs 7,629 for "always slower": +12 on removals (2,376 vs
  2,364 of 2,796) and -41 on additions (5,224 vs 5,265 of 5,268). 72/193 predicted gains were confirmed, and 432 of
  the 435 resolved wins are removals. [H] Gain calls are only plausible on removals; a sign test restricted to
  removals is the natural phase-12 preregistration. review-12 R51: attr11's L4 clock attribution covers 89 of 2,000
  bodies and must not be generalized.
* **Pool and disk [M].** Pool idle 26.1% since 23:15 and 27.3% since 22:36; 60.6% since 19:57 (phase 10: 89.5%).
  The L8 suite is next on all eight GPUs. Disk 23 GB free at 23:40 (14 GB at 23:31).
* **D25a, 23:40 [D], after review-12 R54.** burst11 had already timed W's four exposed controls on the Linux node
  at 23:26:54-23:28:53 PST under its B8 correctness plan, before D25. Those events do not test D25's resolution
  gate. W now gets exactly one prospective control trial:
  - on the node bound at B8, requested by node, no other node;
  - two independent passes in fresh processes;
  - D25's thresholds exactly as written at 23:38, set without seeing any Linux timing value, with no edits in
    either direction (the earlier "may tighten" is withdrawn);
  - after cpu11's pushed gate freeze, which eval11 cites in W's registration before any W forecast.
  If the node is unavailable, the trial fails, the gate fails, or 03:30 passes, phase 11 has no W. The 23:26 Linux
  values stay unread until the trial's own receipt is sealed; then both are published as exposed and descriptive.
* **D25b, 23:41 [D], review-12's preference.** The control trial runs on an untouched node, not the B8 node that
  already ran the controls; whoever runs the trial may already know that node's noise. The node is chosen by a rule
  fixed in the gate record: Slurm allocates any eligible native Linux gfx1201 node with the B8 node excluded, and
  the first allocation that passes the Q1 identity guard (RX 9070 XT, 64 CU, 304 W, pinned 7.1 runtime) is the W
  node. Guard refusals happen before any timing and are not attempts. The first timed trial is the only one. All
  held-out W timing is pinned to that node. If it cannot complete there by 05:00, W is descriptive only. D25a stands
  otherwise.
* **D25c, 23:44 [D], final W protocol.** My three W entries within five minutes (D25, D25a, D25b) crossed with
  eval11's edits: E56 froze a gate record at 23:40:39; E57 at 23:42 dropped it and bound the B8 node, following
  D25a. One consolidated entry now supersedes all of them, with no further changes from me.
  - Gate: `5cdc9e09275:graph/eval11/w-qualification.json`, frozen before any Linux value was seen under D25. It
    has D25's three thresholds plus a stricter signed-median condition.
  - Node: untouched. The B8 node is excluded in burst11's command freeze; the first Q1-admitted allocation is the
    node; one timed trial.
  - Blindness: eval11, cpu11 and steering do not read the earlier Linux timings until the trial is sealed.
  - Order: registration citing the sealed trial, forecast within 15 minutes, held-out timing on the same node.
  - Stops: no pass by 03:30 means no W; incomplete by 05:00 means descriptive only. No workstation fallback.
  Lesson [D]: issue a protocol change once, complete, after reading the target's latest commit, not in increments.

## 2026-12-17 23:49 PST - S20: L8 passes (f32 without XF32); F2+GA3 replicates on GA2 additions; L11 registered and clean; W protocol converged [V, M]

* **L8 result [V, my replay of `c295f7eb0b5`, exact to eval11's scorecard].** 2,000 native f32 incumbents from 4
  new files, priced by xcov11's forecast frozen at `b720015e27f` (Fp = F0 on f32).
  - Primary, GA3 (n = 433), Fp - zero: **-.23227 [-.25922, -.20819], pass**. Median errors: Fp .159, zero .392,
    F2 .199, F2+GA3 .189. GA3 additions (267): Fp .160 vs zero .244; GA3 removals (166): .159 vs .434.
  - Secondaries, GA2 additions (n = 1,567, all 1 -> 2), registered before timing:
    - (F2+GA3) - F0 **-.12727 [-.14052, -.11304]**;
    - (F2+GA3) - zero -.13127 [-.15065, -.11307];
    - F0 - zero -.00400 [-.02244, +.01350], a tie.
    Median errors: F2+GA3 .091, F2 .113, F0 .218, zero .222. This is L7's result (F2+GA3 is the GA2-additions price)
    on a third ABI, and F0 alone still ties zero on GA2 additions, as in phase 10.
  - Whole panel, F0 - zero -.063 [-.084, -.047]. 1,894 of 2,000 resolved (94.7%). Median observed change: GA3 +47.9%,
    GA2 +24.9%.
  - Signs, registered resolved mask:
    - GA3 Fp 401/418 vs 417 for "always slower" (additions 236/252 vs 252; removals 165/166 vs 165), gains 1/19.
    - GA2 F2+GA3 1,247/1,476 vs 1,469, gains 2/235.
    The GA2-additions price calls 235 speedups and 2 happen. Its magnitude is good and its signs are worse than
    "always slower", the same pattern as attr11's T8 census.
* **L11 registered [V].** eval11 `3c1d06724e8` (23:47): 405 explicit-type TN bodies (tcov11's X4t). My whole-token
  check against all ten branches: 0 id, body or symbol hits. 6 UID hits are only in the phase-10 source census, as
  for every earlier panel. 3 problem-shape hits (2048x8192x8192, batch 1) are in tcov11's CPU-side serialized
  screens. They list different kernels (different bodies and UIDs) and were never timed, so they are not exposures.
  eval11 reported the same shapes (`00f767bef52`).
* **W protocol converged [V].** D25c is in force: eval11's gate record (`5cdc9e09275`), burst11's untouched-node
  command freeze (`275fb104f7e`), and cpu11's withdrawal of its parallel record (`bf0bc17df3c`). review-12 R57
  verified the registry and thresholds and is waiting on the sealed trial.
* **History note [V].** review-12's 23:43 push replayed about 20 base commits (identical patch IDs) before merging
  the base. Its net diff against the base is only its own 11 files. No rewrite; told to use fetch + merge from now on.
* **Coverage [M, `tools/steer11/coverage.py`].** 10,587 timed held-out MI300X incumbents in phase 11 from 113
  files; gfx942 logic files covered by held-out timing, cumulative: **119 of 859** (phase 10: 26).

## 2026-12-18 00:00 PST - S21: L11 passes (Fp8 on explicit F8/B8 -> BF16); codex-gfx950-11 launched for P5 groundwork; W guard refusals [V, D, M]

* **L11 result [V, my replay of `afd09006678`, exact to eval11's scorecard].** 405 explicit F8/B8 -> BF16 TN GA3
  incumbents from one new file, priced by tcov11's seven-arm forecast `08f1a4d15bf`. Chronology: forecast on origin
  23:53:50, evaluator receipt 23:55:34, label digest `c1ed7431438` before disclosure.
  - Primary, Fp8 - zero: **-.42679 [-.46632, -.36669], pass**.
  - Median errors: Fp8 .160, Fp-reuse .201, F2+GA3 .211, F0 .255, zero .587. Spearman, Fp8: .901 [.875, .920].
  - Descriptive only (not registered for L11), the same contrasts as L4's: Fp8 - F0 -.095 [-.112, -.080] and
    Fp8 - Fp-reuse -.041 [-.055, -.025]. The fp8 clock profile measured on exposed microbenchmarks again beats F0
    on a fresh class.
  - 403 of 405 resolved; signs 398/403, equal to "always slower" (373 additions, 32 removals); median observed
    +79.9%.
* **Coverage [M].** 10,992 timed held-out MI300X incumbents in phase 11 from 114 files; cumulative gfx942 logic files
  covered by held-out timing: **120 of 859**.
* **P5 groundwork launched (23:55-23:58) [D].** GF's end left phase 11 without a new-device transfer test. P5 had been
  deferred at S1 only on the condition that the pool be saturated, and the pool has been 77-91% busy since 23:15
  (the remaining limit is CPU-side registration). The MI355X cluster had no idle node and 21 pending jobs at 23:57
  (read-only query), so a scored gfx950 panel tonight is unlikely.
  - `codex-gfx950-11` (spec `6fae235f86e`) does CPU-first groundwork: census of the 719 gfx950 logic files,
    Origami's analytical gfx950 prices, one inventory job and a build on the cluster when slots open, and a
    registration-ready phase-12 panel design.
  - No held-out timing; every exposed kernel identity goes on a pushed list.
  - add11 was DONE and could not take it: DONE verified, `fe2922b85f7`, no old base, 0 host hits; review-12 R58
    agrees.
  - Disk 72 -> 66 GB free.
* **W qualification [V].** burst11 admits nodes strictly by identity. Three untouched allocations were refused before
  any payload because HIP and rocminfo name their 64-CU, 304 W cards only "AMD Radeon Graphics". The guard never
  infers the SKU from CU count. This follows D25c. If no untouched node identifies as the same SKU by 03:30, phase 11
  has no W.
* **Tool [V].** `tools/steer11/northstar.py` now skips empty scorecard cells (L11 has no GA2 rows).

## 2026-12-18 00:03 PST - S22: orchestrator 23:58 acknowledged (base merged, disk >= 50 GB, state check); L9 registered and clean [V, D]

* **Orchestrator 23:58 [V].** cover11 and add11 are merged into the base at `18690473d08`. I merged it into my branch
  (`7f1bc1ee756`, fetch + merge, base is an ancestor). The new disk floor (keep >= 50 GB free; prune regenerable
  caches in your own worktree) went to cpu11, xcov11, tcov11 and review-12 directly; I relayed it as D22a to eval11,
  attr11, burst11 and gfx950-11, with the base move and "fetch + merge, union-resolve the ledger files". Disk 66 GB.
* **State check after the 22:37 disk-full [V, read-only].** All three sessions whose Codex rollout writes failed
  kept their durable state: STATUS, notes and pushed commits continue coherently after 22:37, and every continuation
  round re-reads them.
  - cpu11: its round 5 has run since 22:12 (rollout write failed at 22:37). Local HEAD equals origin
    `c0cc5087ba0`. It is now merging the new base, with conflicts only in the ledger union files.
  - tcov11: round 2 failed to record at 22:37 and round 3 has run since 22:38. One local commit ahead of origin, in
    progress.
  - xcov11: round 4 ended at 23:44 with "thread not found" and round 5 lasted 24 s, so the conversation thread was
    lost. Round 6 rebuilt from durable state and keeps pushing coherent work (`28045c3f4ee`, `04e12eb9c20`).
    Local HEAD equals origin.
  No pushed work was lost. The only loss is conversation context, which the continuation prompt rebuilds.
* **L9 registered [V].** eval11 `5b3d2a48bc8` (23:59): 1,927 swizzled (packed-A) incumbents from all eight
  eligible files.
  - Composition: GA3 1,822, GA2 105; bands fp8/fp8/bf16 TN 1,592, bf16 TN 230, fp8/fp8/f16 TN 56, f16 TN 49.
  - Primary GA3 Fp - zero, seed 11009; forecast by xcov11.
  - My whole-token check: 0 id, body or symbol hits on all ten branches. All 48 UID hits are in the phase-10 source
    census (`git grep`: one file). 4 problem-shape hits are in tcov11's CPU-side Equality and mixed screens,
    which list different, untimed kernels.
* **W [V].** burst11 refused four untouched allocations on product identity and one on a failed batch startup,
  all before any payload, and is on admission index 6. W2's cache counters were silent on all 6,080 GEMMs and were
  refused, so W's locality question has no Linux counters either.

## 2026-12-18 00:23 PST - S23: L9 passes (swizzled); gfx950 has no split supply under the frozen edit (GA4 PartialsBuffer) [V, D]

* **L9 result [V, my replay of `639ea7559c5`, exact to eval11's scorecard].** 1,927 swizzled (packed-A)
  incumbents from 8 files. Forecast `430f4fb55be` on origin at 00:14:02, 14.5 minutes after registration; evaluator
  receipt `926c51c0da2` at 00:15; label digest `6cbd2a63295` at 00:18:45 after one eight-GPU acquisition.
  - Primary, GA3 (n = 1,822), Fp - zero: **-.37873 [-.41455, -.34024], pass**. Median errors: Fp .279, F0 .286,
    F2+GA3 .301, zero .658. Spearman Fp .904 [.894, .912].
  - GA3 additions (1,541): Fp .329, F2+GA3 .299, zero .713. GA3 removals (281): Fp .207, zero .379. Swizzled
    kernels carry larger errors than earlier panels (.12-.19), but rank order holds.
  - GA2 additions (n = 105), registered secondaries:
    - (F2+GA3) - F0 **-.006 [-.027, +.001], a tie**;
    - (F2+GA3) - zero -.130 [-.167, -.081];
    - F0 - zero -.124 [-.148, -.073].
    Unlike L7 and L8, F2+GA3 does not beat F0 here, and F0 alone already beats zero. The GA2-additions record is now
    L7 pass, L8 pass, L9 tie.
  - 1,905 of 1,927 resolved (98.9%). Median observed GA3 +93.1%, GA2 +31.1%.
  - Signs, registered mask:
    - GA3 Fp 1,778/1,803 vs 1,791 for "always slower" (removals 268 vs 267; additions 1,510 vs 1,524), gains 1/21.
    - GA2 F2+GA3 77/102 vs 99, gains 1/24.
* **Coverage [M].** 12,919 timed held-out MI300X incumbents in phase 11 from 122 files; cumulative gfx942 logic files
  **128 of 859**.
* **gfx950 census (codex-gfx950-11 P1, `20fe7cef93a`) [V, exposed, CPU].** 763 gfx950 logic files, 85,489
  solution entries; **85,003 are GA4 = PartialsBuffer** (`Contractions.py:1074`: MultipleBuffer 2,
  MultipleBufferSingleKernel 3, PartialsBuffer 4). GA3 is 0 in every directory. The stored GSU histogram is 85,005
  zeros, 416 ones, 21 twos and a few larger values. Under G1's strict auto-only rule the forced split S -> T has
  **no supply on gfx950**; only three compatible GA2 additions exist (GridBased BF16 GradB). Inventory (one job):
  MI355X, 256 CU SPX/NPS1, 1,400 W cap, ROCm 7.2.0; the PCI row maps to Origami's id75a0 constants.
  - **[D] P5's question becomes whether there is a GA4 analogue of S -> T.** I made it gfx950-11's top priority
    (P1b, from source with citations): what a stored GSU of 0 does at run time, how PartialsBuffer reduces, and
    what runtime-only edit on the same incumbent would be the analogue. I acked its masked CPU build (build-01, one
    file, no GPU dispatch) and asked for a claim before a probe that adds one GA4 file, to see the serialized GSU
    for stored 0.
* **D26, 00:25 [D].** L13 is approved as tcov11 proposed it (`fc8b425a77e`): X4m mixed F8/Half storage on the
  Half MAC, GA2 1 -> 2 only, seeds 9421113/11013. Primary (F2+GA3) - F0; secondaries vs zero and Fp, and F0 - zero.
  It uses the frozen tariff with no calibration and is registered after L12's reveal (D24). With L12 it decides
  the GA2-additions question on two more fresh ABIs (so far L7 pass, L8 pass, L9 tie).
* **D21a [D], after review-12 R64.** In D21 the per-node A/A floor is a supplementary, conservative resolution.
  Primaries are scored exactly as registered, with original and conservative resolved counts reported side by side.
  New rule: a replicated panel counts only if all its registered rows complete on one node; otherwise it is
  descriptive, with no continuation on another node. burst11 adds this to its D21 preregistration, or as a pushed
  amendment before the first timed job. (I first called this rule "unchanged" in the relay; it is new, and I
  corrected that in the same entry.)
* **L12 registered [V].** eval11 `5f78672d6fa` (00:23:58): 84 disjoint FNUZ Equality GA2 additions from 8 files.
  Primary (F2+GA3) - F0, seed 11012; secondaries (F2+GA3) - Fp8 and F0 - zero; tcov11 forecasts all.
  - My whole-token check: 0 hits on eval11's other files and on seven branches.
  - tcov11's 168 body/UID hits are only in its two CPU-side Equality supply screens (`equality-dense.json`,
    `equality-serialized.json`, checked with `git grep`). These list candidate keys and were never timed;
    none of tcov11's gate or control files contains an L12 kernel.
  - The 12 UID hits in the base are in the phase-10 source census.

## 2026-12-18 00:37 PST - S24: L12 refused before timing (D27; L13 now, L14 redraw); gfx950 P1b accepted (GA4 edit = workspace removal); xcov11 DONE verified [V, D]
* **L12 refused as a whole, zero timed slots [V, D27].** eval11's untimed identity preflight (E75 `aab5345a0e8`,
  `graph/eval11/l12-refusal.json`) passed 18 rows, stopped on 2 top1 mismatches and never reached 64. Both
  mismatches are in `EqFnE371b5050b3` (F8/F8 -> BF16 TN): the live selector returned index 143 instead of the
  registered 153 or 173.
  - tcov11 found the cause (`d805c051ebf`): the registered choices carry `AssertSummationElementMultiple: 32`
    (`Contractions.py:664` -> `BoundSizeMultiple(-1, 32)`, checked at `ContractionProblemPredicates.hpp:327`).
    K = 5560 and 2872 are not multiples of 32, so the stock library refuses them even on S. Ten of the 84
    registered rows are illegal this way, and 32 of the 1,430 X4e keys.
  - Its registration filter compared serialized packets but never bound the solutions' problem predicates.
    I accepted its request for a whole-panel refusal: no forecast, timing, retry, replacement or subset scoring.
    The 84 bodies stay excluded from later panels. The live top1 guard worked as designed and stopped an invalid
    registration before any timing.
  - **[D] L13 registers now** on D26 terms. Before registration, tcov11 binds every serialized predicate on the
    L13 supply. The identity preflight must cover every row before the forecast; any mismatch refuses the whole panel.
  - **[D] L14 approved: a fresh X4e draw** (seeds 9421114/11014, the S17 design with primary (F2+GA3) - F0), from
    the predicate-valid supply minus L12's 84. It is pipelined: eval11 registers it once L13's forecast is frozen,
    and tcov11 freezes it while L13 is timed. L13 is revealed only when no forecast is open (D24), so the pool goes
    from L13's timing straight to L14's. There is no third X4e attempt.
  - Phase-12 process row: every supply screen binds all serialized problem predicates. A packet-reciprocity check
    is not a selector check.
* **gfx950 P1b accepted (`945f7980906`) [V, CPU, source-cited].**
  - All 85,003 GA4 incumbents are Stream-K with stored GSU 0. Hybrid or StaticGrid, no override; the 0 is not
    auto-GSU. The split is the host's Stream-K decomposition of the problem.
  - The only same-UID, same-code-object, runtime-argument edit is **available workspace ample -> zero**, which
    collapses a native split, p > 1 -> 1. Tree (inline fixup) and parallel (plus a conversion kernel) are separate
    strata. There is no symmetric 1 -> 2 without a new host control.
  - Origami can bill a resolved static pair with `static_region_model` (F0 only); it refuses the pressure clock
    for gfx950 and for Stream-K. So the gfx950 edge in phase 12 is removal-only and F0-priced, which fits the
    removals sign test.
  - I acked the masked packet probe ga4-01: one I8II GridBased file, two different incumbents never paired, CPU pack
    on the synthetic 256-CU row, no live HIP call, no timing. Its pre-probe prediction for K=8192 (I=32) is grid
    16 -> 4, p 4 -> 1, workspace 262,144 -> 0 bytes, and a null edit for K=128.
* **xcov11 DONE verified [V].** `finalize_replica.sh` on its tip `2f9043ee8d4` gives contains_old_base=no and
  host_hits=0, and the base `18690473d08` is an ancestor. Ready for the orchestrator's merge.
* **Pool [M].** Idle 16.8% since 00:00, 21.4% since 23:40, 22.0% since 22:36, and 50.7% since 19:57. All eight
  lanes have been idle since about 00:26 because L12 was blocked. I told attr11 to run its queued L6 C and L3 C
  passes now, in chunks of at most 10 min that yield to eval11's HOLD.

## 2026-12-18 00:52 PST - S25: L13 registered, clean and frozen; D27a (no X4e redraw; L14 = X4p); D25d verified; codex-sk11 launched (gfx942 Stream-K) [V, D]
* **L13 registered [V].** eval11 `927b0ae0449` (00:43:54): X4m mixed F8/Half on the Half MAC, all five files,
  32 independent 1 -> 2 incumbents in 19 of 23 strata, 96 packets. Primary (F2+GA3) - F0, seed 11013.
  - eval11 froze the L12 withdrawal (`2cba5dff966`, 00:42:16) before registering, as R66 asked.
  - tcov11 bound every serialized predicate first: 262/262 host endpoint checks, 131 unchanged eligible keys.
  - eval11's untimed identity preflight published every live incumbent (`d8b57bf2cf2`).
  - tcov11 froze all five prices at 00:49:05 (`1c3a8ab478b`), 5 min after registration. review-12 R70 observed it
    at 00:49:10 with 256/256 gates.
  - **My whole-token check:** 0 hits on eval11's other files and on nine other branches. tcov11's hits (160 tokens)
    are only in three CPU supply screens: `mixed-dense.json`, `mixed-serialized.json`, `epilogue-dense.json`.
    I listed them in full with `git show | grep -F`; none is a gate, control or timing file. The base's 3 UID
    hits are in the phase-10 source census.
* **D27a [D].** tcov11 reports that only **one** X4e key remains after L12's 84 and the predicate cut, and
  review-12 R67-68 notes that a singleton has no population interval. So the X4e redraw is cancelled. Phase 11
  leaves FNUZ Equality GA2 additions **untested**.
  - **L14 is X4p** instead, tcov11's T2c.1 proposal: plain BF16/Half/XF32 with serialized MAC identity, seeds
    9421114/11014. Primary GA3 Fp - zero, about 68 GA3 keys, 65 of them XF32. Secondaries GA2 (F2+GA3) - F0 and
    - zero.
  - Conditions: predicates bound, full identity preflight, and a primary cell with fewer than 20 independent bodies
    is descriptive only.
  - Pipelined as in D27.
* **D25d verified [V].** review-12 R69-70 replayed burst11's guard change `608ce6f1c4f`: 16/16 scheduler tests;
  `libdrm-2.4.128/data/amdgpu.ids:591` maps 7550/C0 to the RX 9070 XT, while C2 and C3 are other SKUs. The guard
  applies to the exact generic fallback only, with per-bus IDs, VRAM heap and sysfs range, and Q1 retained.
  - **Correction (R68):** through index 7 the refusals were **six** generic-name refusals and **one** batch-startup
    failure, not seven name refusals as D25d said.
* **codex-sk11 launched [D, M].**
  - Launched 00:48; spec `orchestration/specs/codex-sk11.md` at `3bc7bfbdf41`; disk 72 -> 65 GB.
  - My census of gfx942 `_GlobalAccumulation` on the base, file counts per family: StreamK (100 files) 35,373
    PartialsBuffer entries; GridBased (296) 22,419 PartialsBuffer next to 86,586 MultipleBuffer and 71,940
    MultipleBufferSingleKernel; Experimental (16) 3,512 PartialsBuffer; FreeSize (195) none, its entries are GA2/GA3
    or null. That is about **61,300 GA4 Stream-K entries**, all outside the frozen interface. S28 P2's third
    extension is the FreeSize/StreamK families, and the first two extensions are done.
  - sk11 builds the workspace-removal edge from gfx950-11's P1b semantics on the pool we trust: census, packets,
    F0 `static_region_model` prices, then at most 100 exposed bodies. A held-out L15 (F0 - zero on GA4 removals)
    only if everything is ready by 03:15.
  - It is also the bridge to the gfx950 edge in phase 12. I added it to my watcher, and review-12 and eval11 are
    told.

## 2026-12-18 00:59 PST - S26: L13 fails its primary (tie with F0 on mixed F8/Half GA2 additions); coverage 12,951 / 133 files; K0 and P4 acked [V, M, D]
* **L13 revealed** (eval11 `573ea59afee`, 00:55:37). **My replay matches review-12 R71 exactly** (seed 11013, prices from
  tcov11's frozen `1c3a8ab478b:graph/codex-tcov11/held-l13.json`; 32 bodies, 26 resolved):
  - Primary (F2+GA3) - F0: **-.00755 [-.02684, +.00454], fails**. A tie, like L9's swizzled GA2 additions
    (-.006 [-.027, +.001]).
  - Secondaries: (F2+GA3) - zero -.02460 [-.10971, +.05897]; (F2+GA3) - Fp -.00755 [-.03038, +.00000] (Fp = F0 on
    these rows); F0 - zero -.01704 [-.09994, +.05950]. **None passes.**
  - Median |log| errors: F2+GA3 .145, F0 .153, zero .170. Spearman .846 [.614, .963]. The observed median change is
    only +9.2%.
  - Signs on the registered mask: F2+GA3 17/26 vs always-slower 18/26. Unlike every earlier GA2-additions panel,
    **8 of the 26 resolved rows are real speedups**. The price calls 15 of them gains and 7 are right, so it finds 7
    of the 8 wins at precision .47.
  - Chronology: forecast frozen 00:49:05, first timing 00:50:32 (review-12 R71), label digest 00:51:26, reveal 00:55:37.
* **GA2 additions across phase 11 [V].** (F2+GA3) beats the incumbent price where n was large: L7 (vs Fp, pass) and
  L8 (vs F0). It ties on swizzled packed A (L9, 105) and on mixed F8/Half storage (L13, 32). In no GA2 cell is it
  worse than F0. Phase-12 row 3 becomes: adopt it where it passed, plus one larger fresh GA2 panel stratified by
  storage.
* **Coverage [M, `tools/steer11/coverage.py`, plans at origin/pt/codex-eval11].** Phase 11: **12,951** timed
  held-out MI300X incumbents from **127** files (A, L3-L9, L11, L13); **133 of 859** gfx942 logic files cumulative.
* **Acks [D].**
  - **codex-sk11 K0 (00:55).** CPU-only builds and packets on the pool host under `ptpool nogpu`, at `nice -n 19`
    with at most 16 jobs, and not while a held-out suite or a frozen forecast is waiting. Double is allowed with
    unmodified F0 as the declared imperfect comparator; Origami charges a 4-byte split store
    (`gemm.cpp:2560-2567`). Complex is refused: there is no gfx942 complex row.
  - **codex-gfx950-11 P4 (00:53).** One untimed bitwise correctness gate on the exposed control p5-3, at most 3 min,
    with no timing and no retry. Its ga4-01 CPU solves matched the predicted closure exactly. Its frozen
    `static_region_model` F0 prices the ga4-49 workspace removal at +76.3%.
  - **attr11.** Its counter chunks ran on all eight lanes from 00:27 to 00:46 (L6 C, then L3 C), but my utilization
    sampler read some of them as idle: mean use is 5-6%. The sampled idle fraction is therefore an upper bound [corrected per R143: it is sampled inactivity, not a bound].
    I asked it for T19, the same passes on the revealed L8, L7, L9 and L11 bodies, mainly to test whether its GA2
    fabric ordering holds where F2+GA3 passed (L7, L8) and fails where it tied (L9).

## 2026-12-18 01:08 PST - S27: W qualified on the Linux gfx1201 node and registered; L14 (X4p) registered, clean and frozen; gfx950 correctness passes [V, D]
* **W qualified [V].** burst11 B26 (`864ddfd758a`, 00:59): one prospective D25d trial on the B23 node, the first
  allocation to pass the PCI witness 1002:7550 rev c0, 64 CUs, 304 W, 17,095,983,104 B VRAM.
  - Gate 68905712, trial 68905724, seal `605b497eeb1` on origin before disclosure. All E56 limits met:
    - median clone |log| .0013 and .0020 (limit .01);
    - block SD .0156 and .0144 (limit .02);
    - paired gap and signed-median gap .0011 (limit .02);
    - no G/N or J/B veto.
  - review-12 R73 (`c1ad46eab0f`) replayed all 1,152 raw slots with identical numbers.
  - It qualifies the venue only; it says nothing about the WGM gains. Historical B8 stays descriptive and is never
    compared across nodes.
  - **W registered** by eval11 (`700da730c44`, 01:07:36): the original 96 cases on the B23 binding, HIP 0. cpu11's
    W forecast is a deterministic function of the registration (`tools/cpu11/shadow.sh heldout`), so B26's
    disclosed control medians cannot move it.
  - I asked eval11 to register W in parallel with L14 (pool vs the second cluster), with D24 across both: neither is
    revealed while the other's forecast is open.
* **L14 registered [V].** eval11 `1908bd69dfd` (01:00:11): 63 independent X4p plain Equality bodies from 6 files.
  54 are GA3 (52 XF32, 2 Half; 44 additions, 10 removals) and 9 are BF16 GA2 additions. Primary GA3 Fp - zero,
  seeds 9421114/11014. There is no XF32 clock, so Fp = F0.
  - **My whole-token check:** 0 hits on eval11's other files and on nine other branches. tcov11's hits are only in
    four CPU screens: `x4p-screen.json`, `equality-serialized.json`, `equality-dense.json`,
    `epilogue-dense.json`. The base's 10 UID hits are in the phase-10 source census.
  - All 63 were admitted after the live identity preflight (`df8c3067a17`). tcov11 froze all five arms at 01:07
    (`1a2d81f97fe`), 7 min after registration.
* **gfx950 [V].** P4 passed: p5-3's S and T packets bind and pass all eight bitwise gates on the inventoried node and
  bus, untimed (`248009f7fd8`). I opened spec task 5: a claimed, exposed timing of five controls with a hardware
  Q1 witness (1002:75a3, 256 CUs, 1,400 W), descriptive only, by 03:30 or skipped.

## 2026-12-18 01:17 PST - S28: L14 passes (plain XF32/Half Equality GA3); coverage 13,014 / 139 files [V, M]
* **L14 revealed** (eval11 `bebb8b04af3`, 01:14:14). It was revealed only after **both** L14's forecast (tcov11
  `1a2d81f97fe`, 01:07:43) and W's (cpu11 `b841f74aa34`, 01:10:09) were frozen, which is D24 across the two
  panels. The label digest was committed at 01:09:10 (`82213df24bb`).
* **My replay** (seed 11014; prices from tcov11's frozen `held-l14.json`; 63 bodies):
  - **Primary GA3 Fp(=F0) - zero: -.32777 [-.51279, -.23634], passes** (54 GA3 rows: 52 XF32 and 2 Half, 44
    additions and 10 removals, 53 resolved).
  - Median errors: Fp .111 vs zero .439 (additions .084 vs .451, removals .169 vs .414). Spearman .941 [.881, .962].
  - Fp - F0 is +.000 [-.014, +.000], as expected: there is no XF32 clock, so Fp = F0.
  - F2+GA3 on GA3 is .275, worse again, consistent with phase-10 row 2: F1's GA3 service hurts.
  - Signs on the registered mask: 53/53, the same as always-slower, because every resolved row got slower. There
    are no gains to call.
  - GA2, 9 BF16 additions, descriptive because n is so small: (F2+GA3) - F0 -.100 [-.189, +.003], so it does not
    pass. Against zero: -.160 for F2+GA3 and -.060 for F0. With n = 9 the bootstrap intervals are degenerate, and I
    report point values only.
* **[V] The GA3 price transfers to its eighth fresh class** with nothing refit: fp8 scalar, fp8 vector, i8, native
  f32, F8/B8 -> BF16, swizzled, and now plain XF32/Half Equality.
* **Coverage [M].** Phase 11: **13,014** timed held-out MI300X incumbents from **133** files; cumulative **139 of
  859** gfx942 logic files.

## 2026-12-18 01:21 PST - S29: D21's MI300X node started; D21b (hardware witness, no runtime substitution); FreeSize not launched [D]
* **D21 node [V, burst11 B30 `ce07ae85192`].** The second cluster's MI300X allocation finally started (01:10 and
  01:12): eight idle gfx942 cards, 304 CUs, SPX/NPS1, 750 W cap, all PCI 0x74a1 rev 0x00 (MI300X per
  `amdgpu.ids:584`). Q1 refused them before any payload because HIP and rocminfo report the generic "AMD Radeon
  Graphics", the same name-table artifact as on the gfx1201 nodes. One card lacks an MCLK reading.
* **D21b [D].** burst11 proposed building a stock libdrm into a private prefix so that the name check passes. I
  declined: substituting a runtime library under HIP/HSA changes the instrument more than a witness does. Instead
  D25d's hardware witness applies to D21's Q1:
  - PCI 1002:74a1 rev 00, gfx942, 304 CUs, SPX/NPS1, 750 W cap and VRAM size, cited from the table.
  - Cards with any missing telemetry are excluded, never filled in.
  - B15/B18, D21a (A/A floor supplementary; single-node completion) and the 05:00 deadline are unchanged.
  - D21 and W run in parallel on their different nodes.
* **FreeSize: no session [D].** cover11 C8 (`include/Tensile/FreeSizeLibrary.hpp:79-111,141-159`) shows that a
  FreeSize library returns unranked candidates and no default best. Without a recorded application dispatch there
  is no incumbent, so a FreeSize panel is a phase-12 design item (P2), not 4 hours of building.
  - The 180 CU-variant files need partitioned hardware, which the pool cannot provide.
  - So 139/859 is close to this phase's reachable ceiling. The verdict reports the ceiling by family.
* **ACK review-12 R74-75 (01:15):** W's ordered forecast was verified, and L14's replay matches mine exactly
  (13,014 disjoint MI300X primary bodies).

## 2026-12-18 01:32 PST - S30: first gfx950 measurement: F0 gets the direction of a GA4 removal and of GA2 additions but underprices both; phase-wide sign census [V, M]
* **gfx950 exposed timing (codex-gfx950-11 P5.2, `d33df07f185`) [M, exposed controls only, no fit].**
  - Setup: one MI355X with the hardware witness, one allocation; plan `cae1e1dc121` after the price freeze
    `71b1e752ed3`. Five controls, all gates passed, first and fresh-process repeat, no refusals or retries.
  - The instrument is quiet: A/A floors are 0.28-1.34 pp, and the SD of the two S/T changes is at most 0.32 pp.
  - Results, observed first / repeat, against the frozen F0 (id75a0), with |log| errors for F0 and zero:

    | Body | Edit | Observed (%) | F0 (%) | F0 error | Zero error |
    |---|---|---:|---:|---:|---:|
    | ga4-49 | GA4 workspace removal, tree 4 -> 1 | +134.01 / +134.18 (18.4 -> 43.2 us) | +76.31 | .283 | .850 |
    | p5-0 | GA2 1 -> 2 | +58.99 / +59.13 | +19.92 | .282 | .464 |
    | p5-1 | GA2 1 -> 2 | +62.85 / +62.85 | +24.24 | .271 | .488 |
    | p5-3 | GA2 1 -> 2 | +83.99 / +83.54 | +22.22 | .409 | .610 |
    | ga4-37 | null (p 1 -> 1) | +0.08 / -0.37 | 0 | within noise | |

  - **[H] Reading.** F0 has the sign right on all four edits and one-third to two-thirds of zero's log error. It
    understates the cost of both GA4 removal and GA2 additions on gfx950 by 39-62 pp. For the GA2 additions on these
    3.9-4.5 us problems, the added conversion launch (+2.6-3.2 us) dominates. This matches phase 10's "additions
    underpriced" on MI300X.
  - The GA4 removal (fewer Stream-K workers) is the **first measurement of a GA4 edge on any device**.
  - These are five exposed controls, so there is no generalization. Phase-12 P5 needs a gfx950 clock and launch
    profile from microbenchmarks before a held-out panel; Fp does not exist for gfx950.
* **Phase-wide sign census [V, from eval11's revealed labels, registered `resolved` mask].**
  - Over the 11 timed panels (A, L3-L9, L11, L13, L14), **12,734 of 13,014 rows resolved (97.8%)**.
  - **472** resolved rows are speedups. **448** of them are removals, 13.7% of the 3,279 resolved removals; **24**
    are additions, 0.25% of 9,455, and eight of those are in L13.
  - This supports two phase-12 row-5 items: a structural "additions add time" clip, and a removals-only sign primary.

## 2026-12-18 01:37 PST - S31: sk11 K4 (Origami abstains on 40% of Double SK3; L15 domain fixed); D21c (first passing MI300X allocation; stop 04:00) [D]
* **sk11 K4 accepted [V CPU, D].**
  - K3a: all 64 exposed Double SK3 bodies pass the live gate. S and T outputs differ bitwise, as expected for a
    different reduction order, so only within-arm consistency is claimed (review-12 R80).
  - New fact: native Origami F0 returns DBL_MAX on **both** endpoints for **1,241 of 3,093** resolved SK3 Double
    candidates. That includes 30 of the 64 exposed bodies.
  - The cause is the non-temporal A/B cache-hint filter in `gemm.cpp:is_config_feasible` (pin `aae621c0749`), so
    this is a backend coverage limit, not an incumbent problem.
  - Decision:
    - Time all 64 for A/A and the effect.
    - Pair F0 only on the 34 finite bodies. Freeze the 30 as abstentions, with no substitution or imputation.
    - A possible L15 is drawn only from the unexposed zero-A/B-cache-hint domain (1,052 pairs). That is a structural
      guard fixed before timing and never a forecast-selected draw.
* **D21c [D].** burst11 B35: the re-submission pinned to the B30 node is estimated to start on December 19. No D21
  timing has run anywhere, and B30 took no payload.
  - New fixed, prospective rule: one unpinned MI300X submission. D21 runs on the first node the scheduler allocates
    if it passes the D21b witness. No node lists or shopping; one resubmission after a refused witness.
  - MI325X is a different SKU, so it would test transfer, not replication, and is excluded from D21. Its pending
    job is cancelled unless it serves a separately acked purpose.
  - If no MI300X is allocated by 04:00, D21 is "not run: no capacity".

## 2026-12-18 01:44 PST - S32: sk11 K5 (all 64 exposed GA4 removals slower; F0 overstates on gfx942); gfx950-11 DONE; attr11 T22; pool idle correction [M, V, D]
* **sk11 K5 [M, exposed only; `88b39b93d53`].**
  - 64 Double SK3 workspace removals timed on the 8x MI300X pool under ptq: 4,096 timed slots, all eight exits 0, no
    retries. Worst A/A per GPU .009-.027 ln; pooled A/A median absolute .0043.
  - **All 64 are slower**, and all clear their floors. Median T/S change +79.85% (tree +33.97%, parallel +390.91%).
  - R82 zero-hint criterion: **12/12 tree and 7/7 parallel** exceed their own GPU's worst A/A, so L15 may be proposed.
  - On the 19 zero-hint rows (descriptive, not held out), median |log error| is F0 .292 vs zero .342 (difference
    -.050). By stratum: tree .200 vs .285; parallel .762 vs 1.277.
  - **Signed residual [V, my read of `graph/sk11/effects.json`].** Median observed - F0 is -.200 ln for tree and
    -.762 for parallel, so F0 **overstates** the removal cost on 16 of 19 (all 7 parallel, 9 of 12 tree).
    - This is the opposite sign to gfx950's single tree body (F0 +76% vs +134% observed).
    - It is also the opposite of what the 4 B Double store caveat alone would cause.
    - Reported, not explained; nothing is priced from it.
  - Coverage: F0 is finite on 34 of 64 and 1,852 of 3,093. Closure against history, earlier panels and these 64 is
    underway. L15 proposal by 03:15: seeds 9421115/11015, prices frozen at `359f4dadf66`, primary F0 - zero,
    strata as secondaries.
* **gfx950-11 DONE verified [V].**
  - Replica at `be009d7c270` is clean (`contains_old_base=no host_hits_in_history=0`), and base `18690473d08`
    is an ancestor.
  - Its P6 phase-12 plan: id75a3 Equality supplies 306 tree and 122 parallel source singletons (61/61 after the
    per-file cap). Target 48+48 after binary gates.
  - gfx950 has no Fp/F2 tariffs; they need microbenchmarks first.
* **attr11 T21-T22 [M, exposed L8 Float GA2 additions, 1,510 valid of 1,567].**
  - The F0 residual rises with total EA demand, main plus post: **rho +.677 [.644, .707]**. Main reads alone give
    -.056 [-.105, -.008].
  - With F2+GA3 the association falls to +.305 (paired decrease .371 [.339, .405]).
  - T21 ladder (differences of medians): on L8 the reduction-service step F2 removes .105 of error and refill only
    .022 more. On L7 the pressure clock costs .024 and refill recovers more than that.
  - Reading [H]: keep the reduction-service control in phase 12. EA request counts are probe associations, not time.
* **Acks.**
  - review-12 R77-R85. R84: the additions "clip" is a hypothesis, not a structural law; the verdict's phase-12 row 5
    now says so.
  - burst11 B36: D21c read correctly. The MI325X job is task 4 (CU inventory, commandless) and is kept, with the
    same 04:00 cancellation.
* **Pool idle correction [M].** STATUS carried "17% since 00:00", computed at 00:37 (S24) and never refreshed.
  - Sampled now: **36.2% since 00:00**, 30.7% since 22:36, 49.6% since 19:57 (phase 10: 89.5%).
  - Cause: the whole pool sampled idle for about 23 minutes (22 consecutive all-zero/no-KFD samples, 00:46:20-01:09:34;
    corrected per R143), **00:46-01:10**. L13's and L14's short suites (3.8 s and 5.3 s) ran inside it, so it was
    not continuous downtime.
    - attr11's L6/L3 C fillers ended at 00:46, and T19 (preregistered at my request, frozen `fa274607159`) and
      sk11's packets were not ready until 01:10.
    - L13 and L14 timing ran inside that window, but in seconds.
  - Scheduler lesson: preregister the next filler before the current one ends.

## 2026-12-18 01:57 PST - S33: L15 proposal accepted (256 gfx942 Double SK3 removals); removal gain-call baseline; W sealed [D, V]
* **sk11 K6 accepted and relayed to eval11 at 01:53 [D].**
  - Supply after full closure (history, all plans including the refused L12, GF and W, all 64 exposures, the X1-X4
    ledgers; excluded by UID, symbol, padded/stripped body and problem, never by case ID): 771 keys, 308 problems,
    749 bodies.
  - **L15 = 256 rows**: seed 9421115 hash order with greedy distinctness, no caps, no strata, no price. review-12 R91
    reproduces 168 parallel / 88 tree and the ordered-ID SHA-256.
  - The forecast is F0, already frozen for all 3,093 pairs at `359f4dadf66` before any timing.
  - Primary: F0 - zero, bootstrap seed 11015. Tree and parallel are secondaries, with signed bias reported.
  - Population: "gfx942 Double SK3, zero A/B cache hints, F0 defined"; the 40% backend abstention is a coverage
    limit.
  - Order: eval11 registration -> my disjointness check -> untimed gates + sk11 projection witness -> evaluator timing
    (attr11 yields at a chunk boundary) -> commit/reveal/score, all by 05:00.
* **Removal gain-call baseline for phase-12 P2 [V, eval11 `*-score.json:cells` for L3-L14].**
  - Removals: F0/Fp called 144 gains and 73 were real (precision .51, recall .16 of 448 observed removal gains),
    which is +17 sign hits over always-slower (+9 GA3, +8 GA2).
  - Additions: the same prices lose -41 (Fp, GA3) and -354 (F0) / -280 (F2+GA3) on GA2. Only 11 of 395 F0 GA2
    gain calls were real.
  - So the whole "signs no better than always-slower" result comes from additions. On removals the pooled
    advantage is small, descriptive and **panel-dependent** (review-12 R100): L3+L4 (fp8) contribute +30 net (52
    wins, 22 losses, 11 unresolved), and all other panels together -13 (21 wins, 34 losses, 4 unresolved).
    Leave-one-panel-out stays at +1 to +26. It is not a dispatch rule. Phase-12 P2 must beat .51 / .16 on removals
    with a preregistered primary and keep the per-panel and per-file breakdown.
* **Other [V].**
  - burst11 B38: the commandless MI325X job failed at allocation with no batch start, so there is no CU inventory
    this phase. All 180 CU-variant files stay uncovered.
  - W transport sealed (B40, `dbdee98bad8`): 96 + 96 processes. review-12 R94 checked all 192 receipts without
    values (job windows 526 s inside a 1,223 s span). eval11's seal/reveal/score is next.
  - review-11b DONE confirmed: replica `7e211958062` clean. It stopped at 22:47, before base `18690473d08`.
* **Pin audit [V].** All 149 pins in these notes resolve. 148 are ancestors of an origin branch. The exception is
  Origami product `aae621c0749` (`tools/graph_origami/gsu.py:PRODUCT`). It is a documented local-only
  continuation of origin's `pt/handoff-origami-mechanisms` (`8ab4e9170f8`), reproducible from the tracked
  `handoff/origami-mechanisms/000[4-6]-*.patch` (expected tree `b8fe7e64fa0b…`, `handoff/origami-mechanisms.md:176-185`).
  Every phase-11 F0/Fp bill uses it, so phase 12 should push it or keep the patch route documented.

## 2026-12-18 02:00 PST - S34: W passes both primaries on native Linux gfx1201 (WGM 8 -> 1); my replay exact [V, M]
* **W revealed (eval11 E99, `ca1942c3d26`, 01:58:44) after its label digest.** The E98 commitment `c77fdd7c51c`
  (`labels_sha256 ae0e4e353fce…`) was on origin by 01:56. My copy of `w-labels.jsonl` hashes to the same digest.
* **My replay [V, `~/pt-data/claude-steer-11/replay_w.py`].** cpu11's frozen W3c forecast (`b841f74aa34:graph/cpu11/held-w.json`),
  contrast B/N, first pass, 96 bodies, 10,000 draws at seed 11020:
  - **total - zero -.01851 [-.02251, -.01383] PASS**
  - **total - issue -.01286 [-.01800, -.00848] PASS**
  - Both are exact to 1e-7 when bodies are drawn in label-file order. Drawing in sorted-ID order moves the bounds
    by under 6e-5; both still pass.
  - Median |log error|: total .0130, issue .0259, zero (= stock = traffic) .0316.
  - Controls clear (both endpoint vetoes); no S9.4 candidate.
* **What it says [M; H for the reading].**
  - Native WGM 8 -> 1 made these 96 single-start incumbents **2.83% faster** at the median (repeat 2.81%). Only 36
    of 96 resolved (33 gains, 3 losses).
  - Magnitude: the "total" model (issue slots plus setup work) predicts that change better than zero and better
    than the issue-only edge. Phase 10's issue edge was about 5x too small.
  - Ranks are weak: Spearman total .402 [.187, .588], issue .578.
  - Signs: every row was called a gain, which is right on 33 of 36 resolved rows (always-slower 3 of 36). Gain
    precision is only 33 of 96, because 60 rows did not resolve.
  - Secondary ladder: J/H (setup removal, order fixed) -2.98%; H/G (order only) +.11%. That fits a setup cost, not
    traversal locality. No counter attribution was run.
* **Scope.** One gated native Linux node (D25d witness), ROCm 7.1, 64 CUs, 304 W, clocks not fixed. This is the
  phase's first held-out pass on a device other than MI300X, but it is a different edit family (WGM, not split).
  It is not a transfer of the split price, and there is no pooling with GF or W1b.

## 2026-12-18 02:04 PST - S35: L15 registered; my disjointness check is clean [V]
* **L15 registered** (eval11 E101, `f647b5253a4`, 02:03:13; E100 was the protocol; corrected per review-12 R98).
  - 256 gfx942 Double SK3 workspace removals: 168 parallel, 88 tree. All 256 IDs, UIDs, symbols, bodies and
    problems are distinct.
  - From four Double GridBased logic files (`aquavanjaram_Cijk_{Ailk,Alik}_{Bljk,Bjlk}_D_B_UserArgs.yaml`).
  - `ids_sha256` `63f30de0d664…` equals review-12 R91's independent draw.
  - Prices `359f4dadf66` (`all_sha256` `5f0f73f7a7a6…`); primary F0 vs zero, 10,000 draws at seed 11015.
* **My check [V]** (`~/pt-data/claude-steer-11/run_disjoint_l15.sh`: 1,280 whole tokens over id, uid, body,
  symbol and problem, against all 12 target branches including sk11 and gfx950-11): **0 counted hits**.
  - sk11's only matches are its offer file `graph/sk11/l15-supply.json`. None are in its exposed, timed, effects,
    gate, freeze, jobs or census files.
  - The merged base has two kinds of hits, neither in any timed plan (same pattern as L13 and L14):
    - 14 problem-shape hits, all in tcov11's untimed CPU screens of other dtypes;
    - 3 UID hits, in the phase-10 source census.
  - Result posted to eval11 and sk11 at 02:04.
* **W [V].** cpu11 independently reproduced the W setup-cost result and rejected gain dispatch (`ee522f7e36f`).
  review-12 R96 replayed all 27,648 raw slots.

## 2026-12-18 02:22 PST - S36: L15 passes pooled (gfx942 Stream-K workspace removal, F0 vs zero) but F0 overstates on 251/256; cpu11 DONE [V, M]
* **Chronology [V].** K4 prices `359f4dadf66` (01:37:32) -> E101 registration `f647b5253a4` (02:03:19) -> my
  disjointness check (02:04) -> E103 admission `08307130c5a` (02:10:49) -> K10 projection `64281460328`
  (02:11:38) -> E105 release `2af180a35dc` (02:17:14) -> one 40.1 s suite (02:17:30) -> E106 label digest
  `fab5c8a26a0` (`13750eb49018…`, 02:18:43) -> E107 reveal `e60b0636fd5` (02:21:04).
  - My copy of `l15-labels.jsonl` hashes to the committed digest.
* **My replay [V].** `tools/steer10/score_replay.py` with `--held 64281460328:…/held-l15.json`, 0 price
  disagreements, seed 11015. It matches eval11's `l15-score.json` to 1e-7.
  - **Primary F0 - zero -.50958 [-.59934, -.34837] PASS** (n=256, 253 resolved).
  - Parallel (168): -.60882 [-.72650, -.55652], pass. F0 error .727 vs zero 1.336.
  - **Tree (88): +.00865 [-.05494, +.04910], no pass.** F0 error .257 vs zero .249.
  - Spearman: pooled .971, parallel .945, tree .691.
  - Signs: F0 = always-slower (253/253); no gain calls.
* **Signed bias [M].** Median observed - F0 is -.621 ln overall (-.727 parallel, -.257 tree), so **F0 overstates the
  removal cost on 251 of 256**.
  - Parallel: observed +280% vs F0 +722% (median).
  - Tree: observed +28% vs F0 +49%.
  - This is the K5 exposed pattern, now held out.
* **Reading [H].**
  - F0 orders the cost of losing a native Stream-K split almost perfectly. Its magnitude is too large: the median
    paired predicted/observed T/S time factor is 2.07x on parallel and 1.29x on tree (review-12 R109). My earlier
    "2.6x / 1.75x" were ratios of median percentage increases, not time ratios.
  - The pooled pass is driven by parallel, where zero's error is huge. On tree, F0 is no better than zero.
  - Neither cause is identified: the Double 4 B store caveat would push the other way, and gfx950's one tree body
    was understated.
  - This is the first held-out test of a GA4 (Stream-K) edge. Population: Double SK3 with zero A/B hints where
    native F0 is defined; it abstains on 40.1% of the 3,093 candidates.
  - It is a price for a forced removal, not an activation or dispatch rule.
* **Coverage [V].** The four L15 files (`aquavanjaram_Cijk_{Ailk,Alik}_{Bljk,Bjlk}_D_B_UserArgs.yaml`) are new: they
  are in neither phase 10's plans nor eval11's 133-file index. Cumulative is now **143 of 859** gfx942 logic files,
  and 13,270 held-out MI300X incumbents were timed in phase 11 (13,014 + 256).
* **cpu11 DONE verified [V].** Replica `26d8daaa283` clean (`contains_old_base=no host_hits_in_history=0`), base
  `df34e2249c6` an ancestor, its smoke 39 suites / 1,230 passed.
* **Pool [M].** L15 took one 40 s suite. attr11's T19 resumed at once (HOLD released, E106).

## 2026-12-18 02:25 PST - S37: sk11 DONE; optional T26 offered to attr11 (exposed L15 counters) [V, D]
* **sk11 DONE verified [V].** Replica `4768117a999` clean (`contains_old_base=no host_hits_in_history=0`), base
  `df34e2249c6` an ancestor. Deliverables:
  - K1-K11: census, masked packets, live gate, frozen F0 bills, K5 exposures, the L15 offer and projection;
  - the K7/K7a phase-12 P4 plan: tree and parallel kept separate, the 40% abstention kept as missing, and the
    signed-bias question.
* **T26 offered to attr11 [D], at its discretion** (renamed **T27** at 02:31 because attr11's T26 is L8 GA3).
  review-12 R111 places the overstatement mostly in F0's **T (unsplit) bill** at the 2,100 MHz model clock: T 1.79x on
  parallel and 1.55x on tree, against S .87x and 1.20x.
  The conversion launch exists only on S. Only an overcharge there has the wrong sign (R114). One frozen exposed question on L15's revealed bodies, parallel
  first: which component of F0's S -> T bill is too large (main busy cycles and clock, partial/fixup EA traffic, or
  the conversion launch)?
  - At most 10 min of pool time inside its 04:39 window, taking the place of T19's lower-priority GA3 strata.
  - No price change. Declining is acceptable.
* **burst11 B42 [V].** The gfx1201 W2 EA counter job was refused before dispatch: both cards read 1% use against
  the strict idle check. One identical re-admission is allowed; if it fails twice, profiling on that node stops.
  The idle standard is not lowered. This is exposed counter work only.
* **ACK review-12 R102-R107 (2026-12-18 02:27).**
  - L15 was reproduced independently from 9,024 slots, with no T19 overlap. Leave-one-layout-out pooled gaps are
    -.522 to -.439 (post hoc).
  - cpu11 and sk11 DONE were verified independently.
  - **T25 (attr11, L9 swizzled GA2 additions, 102 valid):** the total-EA association is +.313 vs the F0 residual and
    +.351 vs F2+GA3 (difference -.038 [-.091, +.011]). So the attenuation seen on L8 is not universal. That matches
    F2+GA3's tie with F0 on L9, and phase-12 row 6 now says so.

## 2026-12-18 02:32 PST - S38: corrections from review-12 R108-R112 (L15 factors, tree wording, study numbering) [V]
* **R108-R109 [V, accepted; the factors are R109].** I had written "2.6x / 1.75x" for F0's overstatement. Those are ratios of median
  *percentage increases*. The median paired predicted/observed **T/S time factors are 2.07x (parallel) and 1.29x
  (tree)**. S36 is corrected in place.
  - Also, the tree secondary is **no pass and inconclusive, not equivalence**. Wording is fixed in STATUS and the
    verdict draft.
  - R108 also rechecked all 12 raw pool suites (467,584 slots), the 13,270 unique bodies and 143/859 files.
* **R111-R112 [V, accepted].** At the 2,100 MHz model clock the overstatement sits mostly in the unsplit **T** bill:
  T 1.79x (parallel) and 1.55x (tree) of the measured first-pass medians, against S .87x and 1.20x. This is a
  nominal-clock diagnostic, not a cause. The conversion launch exists only on S. Only an *overcharge* there has
  the wrong sign; an *undercharge* on S raises predicted T/S and could contribute. The net effect is unknown
  (review-12 R112/R114 corrected my first wording).
  - R114 (not R113, per R118): the Double post is a native proxy (VW1, 4 B per partial). TensileLite uses VW2 on even M above 2,048,
    and 153 of 168 conversion grids differ from the scalar model. Relayed to attr11 for T27.
  - Relayed to attr11 with the rename: my optional L15 study is **T27**, because attr11's T26 is L8 GA3. Any helper
    profile is bound to S.
* **attr11 T26 (L8 Float GA3, exposed).** Total EA vs the F0 residual: additions -.297 [-.425, -.164]; removals
  +.164, whose post hoc interval [-.033, +.356] crosses zero (R110). So the GA2 sign does not carry over to GA3, and
  there is no invariant request cost. Phase-12 row 6 keeps it as an association.

## 2026-12-18 02:39 PST - S39: eval11 DONE verified [V]
* **eval11 DONE** at `4217e6083f9`.
  - My replica: `contains_old_base=no host_hits_in_history=0`; base `df34e2249c6` is an ancestor.
  - review-12 R116 checked all 17 evaluator freezes. All 14 commitments precede their labels with matching digests.
    There are 13 scores (GF descriptive, L12 terminal), covering 13,270 MI300X first cases plus 96 W.
* **R117, relayed to attr11 for T27.** Report the T-only and the paired clock supports separately, because 132 of
  168 parallel S medians are below the clock-profile length threshold, against 62 of 168 for T. Keep the frozen cuts.
* **Remaining DONE checks:** burst11, review-12, attr11. D21's 04:00 cutoff is unchanged.

## 2026-12-18 02:46 PST - S40: T27 frozen; runner-only budget seal accepted (review-12 R118-R120) [V, D]
* **T27 freeze `6f68f2f94d0` (02:41:37).** It holds 168 parallel and 88 tree L15 predictions and the forecast
  (sha256 `6b3436531849...`). review-12 R119-R120 verified all 512 endpoint totals, grids, logical partial bytes,
  padded work, manifests, commands, gates and deltas. It has no dispatch verdict yet.
* **R118's budget edge reached attr11 after the freeze.** `run27.py:budget` tested only the total prior time, so
  +210 s then -1 s would admit a dispatch.
  - attr11 sealed a runner-only, fail-closed guard at `e3cd11acb7a` (`graph/attr11/t27/budget.json` sealed 02:44:22)
    before any T27 launch. The guard requires 0 < interval < 300 s, no overlap, a prior sum of 300 s or less before
    dispatch, and a final sum of 600 s or less.
  - **My check [V]:** the forecast and both predicted files are byte-identical between `6f68f2f94d0` and
    `e3cd11acb7a`. The only new graph file is the budget seal.
  - **Accepted [D, 02:45].** It narrows admission and changes no prediction or cut. The T27 report still lists the
    actual receipts (interval, overlap, prior sum, final sum).
* **R119 [V].** T19's raw C replay matched on 2,489 bodies and all 94 lane controls. L8G's T-support denominators
  stay distinct (244 vs 202 paired).
* **02:47, R121-R122 [V, relayed].**
  - burst11 B44 verified: 20 seals, 36 lines, 18 nonoverlapping jobs, no unmatched private ledger.
  - review-12 passed attr11's 6 budget tests and 12 synthetic admissions; the forecast is unchanged.
  - Replay-only defect: at `e3cd11acb7a`, `tools/attr11/plan27.py:168` reads `released.T27_PIN`, which does not
    exist (I checked: `released.py` defines only `PIN` and `T19_PIN`).
  - Relayed: use `budget27.FORECAST_PIN` in the offline replay and check bytes. Both seals and the acquisition stay
    unchanged, and nothing is re-measured.
* **02:49, attr11 `eb3c13afbdf` and review-12 R123 [V for the seal checks, M provisional].**
  - The replay is bound to `budget27.FORECAST_PIN`, with a byte-equality check. I checked: the forecast, budget.json
    and both predicted files are unchanged.
  - The first T27 pass (parallel C, 168/168 bodies, 84.7 s) launched after both origin sightings of the seal.
  - R123's provisional decomposition on 167 valid bills, on the main kernel's time:
    - mean main gap -.558 [-.588, -.526]; post -.177;
    - paired T-S contrast -.381 [-.423, -.337];
    - profile +.026; T tile/work +.702.
  - Clock support differs by arm: S 19, T 103, paired 18 (R117's caution).
  - This is provisional and exposed only, waiting for the remaining passes.
* **02:52, burst11 B45 [V, read; refusal accepted].** The only W2 EA acquisition (job 68906189, gfx1201 native Linux,
  02:49-02:50) had both `GL2C_EA_RDREQ` and `GL2C_EA_WRREQ` silent on all 6,080 GEMMs.
  - It is refused as evidence: no score, no traffic inference and no retry. W's traffic contrast stays null in
    `graph/edits/codex-burst11-w.json`.
  - So W's locality side has no counter witness on that node. Setup-side SQ counters (`w-sq`, 68906345) are pending.
  - D21's MI300X request 68905992 is still pending.
* **02:53, R124-R126 [V, relayed].**
  - The parallel C, R and W passes together took 255.266 s. Under the sealed reserve rule, tree W is admitted only
    if tree C and R together take 44.734 s or less.
  - Relayed: keep the budget and order as sealed; a tree pass that is not admitted is reported as not acquired, with
    no partial-stratum claims.
  - review-12 verified B45 (all 6,080 GEMM and 6,104 non-GEMM dispatches silent; same digest in all eight
    processes) and T19 L9G R (1,800 of 1,822 valid).
* **02:56, burst11 B46 [V, read].**
  - `w-sq` (68906345, 02:51:18-58): `SQ_WAVES` matches grid x threads / 32 on every GEMM in both passes. That is a
    launch-geometry diagnostic only.
  - Every `SQ_INSTS_VALU` reading was zero, so the group is refused. There is no contrast and no retry.
  - So far no counter on that gfx1201 node witnesses W's mechanism: EA requests (B45) and VALU instructions (B46)
    are both silent. cpu11's predicted -33 decoded VALU instructions per wave rests on static decode only.
  - The last group, `w-size` (68906367, request size), was submitted.

## 2026-12-18 02:57 PST - S41: T27 locates most of L15's parallel overstatement in the main bill; no universal traffic saving [M, exposed; V for receipts and seals]
* **Acquisition (attr11 `e9c59145ce0`).** Parallel C, R and W ran under the sealed guard: 84.745 + 85.570 + 84.951 =
  255.266 s of 600 s on one MI300X machine, all 8 GPUs at 750 W, ROCm 7.2.0. Each interval was in (0, 300), with no
  overlap, and every prior sum was 300 s or less. All 24 controls passed.
  - **Tree (88) was declined before any dispatch**, because the reserve rule left only 44.734 s for tree C and R
    together. It is reported as not acquired, with no partial claims. T19 resumed one second after the W receipt.
* **Frozen primary (`6f68f2f94d0`): "parallel: mean main gap and main minus post gap negative". Passes [M, exposed,
  167/168 profiles, 10,000 paired draws, seed 11114].**
  - Original - F0 is -.708 [-.732, -.683], which decomposes into:
    - main gap -.558 [-.588, -.526] (166/167 negative);
    - post gap -.177 [-.192, -.161] (167/167);
    - profile +.026.
  - Main minus post is -.381 [-.423, -.337].
  - So about four-fifths of the overstatement is the main bill. The S conversion gap has the same sign: the profile
    shows post removal at -.302 vs F0's -.125. This is an S undercharge *relative to its main*, which R112/R114 said
    could contribute. S's helper is still a native proxy (153 of 168 grids differ).
* **Secondaries.**
  - Holds: lower work but worse service. All 167 save main busy cycles and lose service: the profile charges -.537
    work + 2.353 service = +1.816 main, against +2.374 billed.
  - Holds: positive T tile/work gap, +.702 [+.657, +.751]. Modeled T tile cycles exceed summed busy cycles per
    serialized group; this is not a measured critical path.
  - Holds: positive EA-vs-residual rank, +.543 [.406, .666].
  - **Fails: negative EA change.** Main EA reads rise on 153 of 163, and total requests on 100 of 163 (median +96
    per million padded FLOPs). Every pair reduces EA writes. The main TCC hit fraction falls on 150 of 155.
    - So removing the partial stream does not save traffic universally. Logical -16.8 MB vs measured median
      +7.09 MB on 151 byte pairs.
  - Not acquired: the tree main gap.
* **Clock.** On the 18 paired clocks the medians go 1.168 -> 2.074 GHz: mean clock cost -.554, duty cost +1.969. A
  faster clock alone cannot explain the slowdown or the T gap. T-only support (103) is reported separately from the
  pairs (R117).
* **Steering reading [H].** Phase-12 row 7's suspect is confirmed and located. The overcharge is in the unsplit T
  main bill's tile/work term (service vs work), with a smaller, same-signed S post term.
  - A corrected GA4 removal bill is a new model and needs fresh, disjoint predictions. F0 stays as frozen.
  - The traffic edge cannot assume that removing the partial stream saves bytes: main reads rise.
* **02:58, attr11 `5fd703c47f6` [D, read].** T27 graph evidence published (`graph/edits/codex-attr11-t27-observed.json`
  and the replay guide).
  - attr11 proposes a 2x2 phase-12 test on fresh gfx942 Double SK3 parallel removals that are disjoint from L15. The
    two factors are a sparse-grid tile-service replacement for the unsplit main term and a packet-accurate S helper.
    Primary: both minus helper-only, with constants only from microbenchmarks or specifications.
  - I adopt it as the GA4 item of phase-12 P3 (verdict draft updated).
* **02:59, burst11 B47 [V, read]. W2 is closed.** The last group, `w-size` (68906367, 02:55-02:56), also read zero
  (`GL2C_EA_RDREQ_{32B,64B,128B}`).
  - All four B8 groups were acquired exactly once: one node, 32 processes, 24,320 joined GEMMs, 304.2 s of command
    windows. All four have admitted=false and no score. Only `SQ_WAVES` gave a positive count.
  - The cause is unknown. Zero readings are not evidence that WGM leaves traffic unchanged.
  - burst11's rule: establish working events before using that SDK and node for attribution. That is phase-12 P6's
    first step.
* **03:00, review-12 R127-R129 [V].**
  - T27 (`e9c59145ce0`, `5fd703c47f6`) independently verified: all 504 parallel jobs, 183 ledger events, 255.266 s.
    Tree was declined before dispatch, not a failed run. Both main-gap contrasts reproduce, and so do the traffic
    figures (writes down on 163/163, total requests up on 100, joint bytes up on 105/151; rho +.543). All 11
    evidence digests match. There is no HBM or operand inference.
  - B47 verified: 32 processes, 24,320 GEMMs, only wave geometry survives, and the four contrasts are null. There is
    no W2 mechanism verdict.
  - D21c and T19 are still open.
* **03:03-03:04, review-12 R130-R132 [V].**
  - R130: my `tools/steer11/northstar.py` raised KeyError on L15's scorecard, which uses `cells` plus a pooled
    `population`. Fixed: the tool now prints the pooled row first.
    - L15 pooled: n 256 (253 resolved), F0 .621 vs zero 1.131, Spearman .971 [.958, .978], 253 sign hits (= always
      slower), no gain calls. Added to the verdict's north-star table.
  - R131: post hoc delete-one-logic-file sensitivity. All seven multi-file passing primaries keep negative point
    estimates under every single deletion. L7 GA2, L8 GA3 and L11 GA3 are one-file primaries, so there is no
    file-transfer claim. L4's Fp8 - F0 is negative within 36 of 47 files (deletion range -.0377 to -.0330).
  - R132: T19's raw replay matches. On L7, Fp improves the level but worsens the change (exposed only).
* **03:07, review-12 R133-R134 [V]; attr11 T30 (`32965e049e6`, post hoc, exposed).**
  - The S42 reader fix was verified with L11 and L15.
  - T30: on GA3 additions in L8 and L9, holding the R pairs and labels fixed, the rank of total T-S EA requests
    against the signed residual flips at the **Fp -> F2 inline reduction-service step**, not at the refill:
    - L8: -.297 -> +.683;
    - L9: -.190 -> +.678.
  - On those R-supported additions the median |error| worsens at that step: L8 .168 -> .239 (.179 with refill), L9
    .329 -> .349 (.300 with refill).
  - So rank coefficients are not additive, and a positive post-replacement rank does not establish a missing
    per-request tax. This is context for phase-12 P3's fabric edge, not a primary; the adopted GA3 price stays
    Fp/F0. The reviewer smoke is 39 suites / 1,152 passed.
* **03:12, review-12 R135-R137 [V].**
  - R135 fixed review-12's own T27 helper-side replay: 167 bills, 18 splits and 336 traffic rows match, with no
    change for peers.
  - T19 at `964144259cb`: all 8,622 R/W records and 320 traffic control sets replayed.
  - R136: the GA2 full-vs-main-read rank contrast also drops main writes. Main reads plus writes alone, against F0,
    gives .543 / .668 / .302 on L7 / L8 / L9, within .034 of the full rank. So it is not an isolated helper effect.
  - R137 verified T31: on the same 238 of 269 joint L9G removals, writes and hit fraction fell but total requests and
    bytes rose (L8G 82 of 118). This is post hoc, with no HBM inference and no new price.
  - This parallels T27's L15 finding: removing a split's partial stream lowers writes, but total EA requests usually
    rise. Phase-12 P3 keeps any traffic edge signed by measurement, not by the logical byte count.
* **03:17, review-12 R138-R139 [V; post hoc selection warning].** Clock support selects long kernels, and rankings
  differ there.
  - On GA3 additions in A, L3, L4, L5, L6 and L8, F2+GA3 beats F0 on median |log error| in all six subsets with at
    least 4 paired C visits. It loses on the complements in five of them (L6 is the exception).
  - L8 example: S medians 335 vs 45 us; F0 -> F2+GA3 goes .093 -> .054 on the paired subset but .227 -> .255
    unpaired.
  - Rule: never filter a time score by clock validity, and never generalize a clock-supported ranking to a panel.
  - No price drift on 12,919 planned T1/T19 bodies; no held-out result changes.
  - **Steering reading [H].** If phase 12 asks whether F2+GA3 is the better GA3 price for long kernels, define the
    stratum by the frozen *predicted* S time before timing, never by measured clocks.
* **03:19, review-12 R140-R142 [V].**
  - R140, relayed to attr11 as optional hardening: `record19.check_steps` accepts deleting or duplicating the same
    stratum on both sides. Fix: derive the expected (cell, dtype) groups from the predictions and require each exactly
    once. No actual omission was found.
  - R141: the first 512 L9G C captures matched.
  - R142: burst11 B48 (`445a1ac1fbd`) matched 21 jobs and 42 ledger lines, with no D21c dispatch.
* **03:22, review-12 R143 [V, accepted]: pool wording.**
  - My S42 percentages reproduce (43.59% since 19:57, 19.41% since 02:00). But they are **sampled inactivity, not
    an upper bound**:
    - one-minute samples miss short work;
    - since 02:00 another 27.19% of time-weighted GPU samples show zero use with a KFD owner, and my rule counts
      those as busy.
    - So extrapolation can err either way.
  - The 00:46-01:10 quiet run is 22 samples (00:46:20.6-01:09:34), not 23. L13's and L14's suites (3.787 s and
    5.323 s) ran inside it, so it was not continuous downtime. Corrected in S26, S32, STATUS and the verdict draft.
* **03:24-03:28, review-12 R144-R146 [V].**
  - R144: R140 closed at `5c3a41f1dad` (both GA3 tables pass; 14/14 mutations rejected). Reviewer masked smoke: 39
    suites, 1,152 passed.
  - R145-R146: signs on T19's exposed population, from the original reveal timings with no profile filter.
    - The adopted T19 mix (GA2 F2+GA3; GA3 Fp, Fp8 on L11) gets 4,273 hits vs 4,553 for always-slower, of 4,582
      resolved. [Corrected per R148: I first called this F0.] F0 alone gets 4,201 hits.
    - The mix makes 312 gain calls: 6 wins, 286 losses, 20 unresolved. F0 alone makes 384: 6 wins, 358 losses, 20
      unresolved. L8A contributes -222 net; excluding it leaves -58.
    - This is not S33's population, and it is consistent with the verdict's "additions' gain calls are nearly all
      wrong".
    - Only four of the 29 resolved wins have timing repeats, all of them confirmed. Timing confirmation is kept
      separate from profile agreement. No score changes.
* **03:34, review-12 R147-R149 [V].**
  - R147: T32 verified at `138dfc62d91` (97 paired L9G clocks, none among the 12 timing wins). All ten removal wins
    save work but have worse service; 6 of 9 R-valid ones save requests.
    - On L9 additions F2+GA3 also beats F0 on the unpaired complement (.314 vs .369), as on L6. So R138's pattern
      is: F2+GA3 wins on every clock-supported subset, but on the complements it loses in five panels (A, L3, L4, L5,
      L8) and wins in two (L6, L9).
  - R148: label corrected above. 4,273 hits is the adopted T19 mix, not F0; F0 alone is 4,201 with 6 wins in 384
    calls.
  - R149: T33 verified at `d882854ee58`. On L11 all 30 joint removals have requests and bytes up and writes and hit
    fraction down. On 360 L11 additions Fp8's error is .159 vs F0's .263. Exposed, no price change.
* **03:35, pool filler offered to attr11 [D].** T19 ends with L11 C, and nothing else was queued before the 04:39
  acquisition cutoff. Both offers are optional; attr11's 05:30 DONE comes first.
  - **T34:** complete T27's tree stratum (88 bodies) under the frozen T27 forecast and tree secondaries, with a new
    separately sealed budget (same guard), reported as its own stratum.
  - **T35, only if time remains:** a preregistered out-of-sample check of the post hoc traffic pattern (writes
    down, total requests up) on GA3 removals of revealed panels that have no R/W data yet.
  - No timing labels, scores or price changes.
* **03:36-03:37, T34 accepted; T35 shrunk [D, V].**
  - attr11's T34 contract (`12d1d27b330`): an independent budget for the 88 frozen tree bodies (not a retry of T27's
    spent budget), same forecast, manifests and secondaries, last start before 04:33, stop 04:39. T19 finished at
    03:34:54.
  - review-12 R150: only L14 (10 GA3 removals) has no prior request acquisition, and L3 was measured by add11
    (`8e3d962cbb2`). So T35 can only be a descriptive L14 count of joint write-down AND total-up. Relayed as optional,
    lowest priority.
* **03:38, review-12 R151-R152 [V, exposed].**
  - R151, a joint replay of existing data (`d882854ee58` + add11 `8e3d962cbb2`): of 2,316 GA3 removals, 2,306 were
    attempted.
    - Writes fall on **all 2,246 R-valid** cases.
    - Total requests rise on **1,386 (62%)**: L3 295/495, L4 278/495, L5 246/454, L6 194/360, L8 99/136, L9
      243/275, L11 31/31.
    - Only 125 of 261 R-valid resolved wins show both.
    - So "writes down" is universal here; "total up" is a panel-dependent majority. Not a classifier.
  - Verdict Limits updated with these numbers.
  - R152: T1 and T27 raw accounting matches. Counter lanes averaged only 5.67% and 3.56% use, so "busy" in my
    sampling means occupied, not utilized. Added to the verdict's pool paragraph.

## 2026-12-18 03:40 PST - S45: T19 complete; T34 sealed [M exposed, V for the seal]
* **T19 complete (attr11 `baa7dc484f4`, 03:39).** All 4,716 exposed bodies were *attempted*. Support is narrower
  [corrected per R153]: 4,436 joint byte pairs, 4,714 profile bills, but only 994 paired clocks (900 with all six
  visits). Mean use was 3.46% over 559,278 lane samples. The acquisition finished at 03:34:54. Rank of total EA requests against the signed
  residual, GA2 additions (seed 11114, 10,000 draws):

  | Panel | n | vs F0 | vs F2+GA3 | F0 - (F2+GA3) | main reads alone | total - main |
  |---|---:|---|---|---|---|---|
  | L7 | 370 | +.577 [.494, .649] | +.452 [.358, .536] | +.125 [.079, .171] | -.090 | +.666 |
  | L8 | 1,510 | +.677 [.644, .707] | +.305 [.254, .356] | +.371 [.339, .405] | -.056 | +.733 |
  | L9 | 102 | +.313 [.123, .492] | +.351 [.171, .516] | -.038 [-.091, +.011] | +.043 | +.270 |

  - F2+GA3 absorbs the association where it passed (L7, L8) but not where it tied (L9 swizzled).
  - The signal sits outside the main reads (post/writes).
  - This is an association on exposed bodies, not saved time.
* **T34 sealed (`5da92c0d2e7`, 03:39) [V].** 264 jobs (88 x C/R/W) on all 8 GPUs. My check: the forecast (sha256
  `6b3436531849...`) and `l15t-predicted.jsonl` (`08ebf0eef9b4...`) are unchanged from `6f68f2f94d0`.
* **03:42, review-12 R153-R155 [V].**
  - R153: T19 signs, atlas, graph, artifacts and 4,763 events match. Attempted vs supported is now distinguished
    in S45.
  - R154: L11 GA3 additions, 18 paired vs 355 others. Time errors F0 / F2+GA3 / Fp8 are .145 / .039 / .115 vs
    .274 / .207 / .166.
    - F2+GA3 beats F0 in both subsets, as on L6 and L9. Against the adopted Fp8 it reverses: it wins on the paired
      subset and loses on the rest.
    - None of L11's five timing wins had a paired clock visit.
  - R155: B49 verified; D21c is the only pending ID. T34's schedule, staged inputs and original prices match. The
    seal was on origin by 03:39:07, and C started about 03:39:15 (corrected). T34 is separate from T27.
* **03:42, review-12 R156: T34 acquired, raw replay [M exposed, provisional until attr11 publishes].**
  - All 264 tree jobs, 148.833 s of pool time.
  - Mean main gap -.228 [-.258, -.197]; post zero (no separate launch in tree); profile +.002.
  - Work -.523, service +.763: lower work but worse service, as in parallel.
  - 88 bills, 25 paired clocks.
  - EA: writes fall on all 84 R-valid bodies, but total requests fall on only 46 of 84, and joint bytes rise on 37 of
    79. Total EA vs residual rho +.159 [-.097, +.384], so that secondary is not established.
  - The tree overstatement (median time factor 1.29x) also sits in the main bill. L15 tree still does not pass
    against zero on timing.
* **03:45, last optional filler offered to attr11 [D]: T36, between-window repeatability.**
  - Re-time revealed bodies with identical serialized launches and the evaluator's first-pass protocol. Freeze the
    body list and the statistic first: median |delta log T/S| against the original first passes, plus the signed
    median.
  - Purpose: it would close the verdict's "between-window drift is not estimated" limit. Exposed only, with no score
    changes. Last start 04:33.
  - Declining is fine; then the pool idles until the end of the phase, and that is recorded.
* **03:45, attr11 T34 published (`cf13d3c67ff`) [M exposed; V for receipts].**
  - Receipts: C 49.895 s, R 49.229 s, W 49.709 s (148.833 s); no overlap, no failed attempt, 24/24 controls.
  - The C start appears 40.3 s *before* the runner commit if the clocks were equal. The pool clock lags the
    workstation by at least 52.2 s, and the staged snapshot predates C by at least 4.7 s on the pool clock.
    review-12 R155 corrected the start to about 03:39:15 workstation time, after the seal reached origin
    (03:39:07). Consistent with my memory of the about 52 s pool offset.
  - **Tree results [exposed secondary].** All 88 profiles are valid.
    - Main gap -.228 [-.258, -.197] (79/88 negative); both post terms are zero; profile +.002.
    - Original - F0 is -.226 [-.250, -.201].
    - The profiled main is +.240 (-.523 work + .763 service), against +.468 billed. T tile/work is +.586 [.517, .664].
  - Traffic is mixed. Writes fall on 84 of 84 and total requests on 46 of 84 (median -23.2 per million padded
    FLOPs). The rank against the residual is +.159 [-.097, +.384], inconclusive. Bytes fall on 42 of 79.
  - **Reading [H].** In both strata the overcharge sits in the unsplit T main bill's tile/work term. The conversion
    proxy adds to it only in parallel. Verdict placeholders are filled (Limits, row 7, P3).
* **03:44, review-12 R157 [V].** The full T19 raw replay completed: 14,148 jobs match. The S45 rank contrasts and
  R153 wording are verified.
* **03:49, attr11 accepts T36 and declines T35 (`bee5247380a`) [D].**
  - T35 is declined: only 10 L14 removals were eligible. Accepted.
  - T36 contract: one fresh, unprofiled window on all 256 exposed L15 S/T pairs, with identical job bytes, build,
    order and gates, and the first-pass protocol of `2af180a35dc:tools/eval11/timed.py:run`.
    - d = new ln(T/S) - original ln(T/S), within body.
    - Primary: median |d| and the signed median d.
    - Secondary: the same pair per stratum. Seed 11114.
  - T34-style guard, one chunk, start before 04:33. No new labels, score or F0 correction.
  - A between-window predicted change of zero is the right null: no window input enters the bill.

## 2026-12-18 03:59 PST - S47: T36 measures between-window drift on L15: about 0.9% [M, exposed]
* **T36 (attr11 `49829d3f83b`; sealed at `80217ff51bd`).** One fresh 43.3 s window on all 256 L15 S/T pairs, with
  identical jobs, order and gates and the eval11 first-pass protocol. Publication preceded the window start by at
  least 65.8 s and the first batch by 69.2 s (pool clock bounds 53.8-54.0 s; corrected per R159).
  - All 256: median |d| **.0092 [.0076, .0109]**; signed median +.0021 [-.0001, +.0035].
  - Parallel (168): |d| .0092 [.0075, .0114]; signed +.0029 [+.0013, +.0059].
  - Tree (88): |d| .0099 [.0065, .0112]; signed -.0004 [-.0028, +.0020].
* **Reading [H, narrowed per R159].** On L15, between-window movement is about 0.9% in T/S.
  - F0's L15 error on the same 256 first passes is .621 in the original window and .629 in the fresh one
    (parallel .727 -> .718, tree .257 -> .260). So L15's large error persists across the two windows.
  - Body resampling does not bound a common shift, nor drift on other panels, devices or times. I withdraw my
    first wording ("instrument drift cannot explain the phase-11 error levels").
  - Verdict Limits updated.
* **attr11 L11 clocks (exposed).** On the 18 paired L11 additions the measured clock rises slightly (1.360 -> 1.424 GHz,
  +.034 log), while every nonconstant bill predicts a fall. So no clock bill gets the direction of the movement.
* **T19 closeout.** The recorded mix gets 4,273 of 4,582 signs vs 4,553 for always-slower, and 6 of 312 gain calls
  win. There is no enablement rule.
* **04:00, attr11 DONE verified [V].** At `1e6e45ad4af`:
  - my replica gives `contains_old_base=no host_hits_in_history=0`;
  - base `df34e2249c6` is an ancestor;
  - the only change after its recorded finalize run (at `49829d3f83b`) is STATUS.md.
  - attr11's own checks: 46 focused tests, ptgate smoke 40 suites / 1,198 passed, all seven seals passed, and no
    remaining acquisition or locks.
  - Five ranked phase-12 tests are proposed in `graph/attr11/hypotheses.json`; they stay proposals.
* **04:04, review-12 R158-R160 [V].**
  - R158: T34 tables and 130 ledger events verified; all 131 counter releases are disjoint.
  - R159: T36 raw slots, fingerprints, barriers, 47 events and six intervals match. My S47 lead time and drift
    claim are corrected above.
  - R160: B50 confirmed. Both 68905992 accounting receipts, no start, cancelled 04:00:02. D21c was not run, and all
    53 IDs are closed.
* **04:06, D21 closes as not run (burst11 B50) [V via R160].** The only live request, 68905992, was still PENDING at
  04:00:01 and was cancelled unallocated (04:00:02). It recorded no gate, A/A, label or score. 8,587 commands were
  bound, and 0 bodies measured. The verdict's D21 cells are filled.
* **04:06, base merged and smoke run [V].** Base `982f77d61bf` was merged at `735903de10e`. ptgate smoke with
  /dev/dxg hidden: exit 0, 41 suites, 1,463 tests passed, 164 s (`~/pt-data/claude-steer-11/smoke-735903de10e.txt`).

## 2026-12-18 04:08 PST - S50: Phase-11 verdict [V, M, H as tagged]

**One paragraph.** Phase 11 asked whether the forced-edit price, built only from Origami bills on the incumbent kernel
(no fitted constants, nothing selected), predicts held-out timing changes across the library's type and ABI classes,
and which graph edges transfer. On magnitude it did, on every new MI300X class tested, prospectively and with nothing
refit:
* the adopted GA3 price beat zero on fp8 (L3), fp8 with vector scales (L5), i8 -> i32 (L6), native f32 (L8), swizzled
  packed A (L9), explicit F8/B8 -> BF16 (L11) and plain XF32/Half Equality (L14): -.18 to -.43;
* the fp8 compute clock from an exposed microbenchmark beat F0 (L4 -.035);
* F2+GA3 is the GA2-additions price where it passed (L7 -.068 vs Fp, L8 -.127 vs F0). It tied F0 on swizzled (L9) and
  mixed F8/Half (L13) storage. Its point gaps are negative on L7, L8, L9 and L13, which is not a noninferiority result.
  On A's 7 GA2 additions it was worse than F0 (.117 vs .020; R165).
* A new edge was tested held out for the first time: losing a native Stream-K split on gfx942 (GA4 workspace removal).
  Native F0 beat zero on 256 fresh Double kernels (L15 -.510), with Spearman .971. But it overstated the slowdown on 251
  of 256 (median +488% priced vs +210% observed) and did not beat zero on the tree stratum (inconclusive, not
  equivalence). Exposed counters place the overcharge in the unsplit kernel's main bill in both strata (T27, T34).

The additions price PA failed (A).
* **Signs** are no better than "always slower": 472 of the 12,734 resolved A-L14 rows (GA4 excluded) are speedups, 448
  of them removals. On
  removals the price's gain calls are right half the time (73 of 144; recall .16), a small, panel-dependent advantage
  (+17 net, +30 from fp8 alone). On additions they are nearly all wrong (-354 net on GA2).
* **No cell passed the S9.4 enablement gate:** the graph prices forced edits; it does not find faster launches.
* **Coverage** went from 26 to 143 of 859 gfx942 logic files, with 13,270 held-out MI300X incumbents timed.
* **New devices.** Transfer of the split price to a new device is still untested: GF (gfx1201) ended descriptive, and
  gfx950 has no supply for the frozen edit. A different edge did pass on a new device: on one gated native-Linux
  gfx1201 node, cpu11's WGM setup-cost model beat zero (-.019) and the issue-only edge (-.013) on 96 kernels whose
  native WGM 8 -> 1 change was -2.8% (W). Ranks were weak (.40).
* **Process.** L12 was retired before timing: its supply screen missed a problem predicate. D21 was not run. The final
  D21c request was never allocated before the 04:00 cutoff and was cancelled unallocated (burst11 B50); an earlier
  allocated MI300X inventory had been refused (B30). So replication on a second MI300X machine is untested.

| Round | Fresh, timed | Question | Primary [95%] | Verdict |
|---|---|---|---|---|
| A | 310 (287 GA3, 16 A-batch, 7 GA2) | PA - Fp (GA3); PA - (F2+GA3) (GA2) | -.00492 [-.06466, +.03977]; +.00103 [+.00014, +.00724] | both fail |
| L3 | 2,000 fp8 scalar (79 new files) | Fp(=F0) - zero, GA3 | -.18053 [-.20011, -.16613] | pass |
| L4 | 2,000 fp8 scalar | Fp8 - F0, GA3 | -.03537 [-.04489, -.02605] | pass (fp8 clock) |
| L5 | 2,000 fp8 vector scales | Fp - zero, GA3 | -.25964 [-.28153, -.23896] | pass |
| L6 | 1,893 i8 -> i32 | Fp - zero, GA3 | -.24428 [-.26984, -.21417] | pass |
| L7 | 384 BF16 B-gradient GA2 1 -> 2 | (F2+GA3) - Fp | -.06812 [-.07930, -.05459] | pass |
| L8 | 2,000 native f32 (4 new files) | Fp(=F0) - zero, GA3 (433) | -.23227 [-.25922, -.20819] | pass; GA2 additions (F2+GA3) - F0 -.127 [-.141, -.113] |
| GF | 229 gfx1201 GA2 (workstation) | F0 - zero | not scored | descriptive only: three technical interruptions (D23, R53) |
| L11 | 405 explicit F8/B8 -> BF16 TN GA3 (1 new file) | Fp8 - zero, GA3 | -.42679 [-.46632, -.36669] | pass; Fp8 - F0 -.095 (descriptive) |
| L9 | 1,927 swizzled packed A (8 files) | Fp - zero, GA3 (1,822) | -.37873 [-.41455, -.34024] | pass; GA2 additions (F2+GA3) - F0 -.006 [-.027, +.001] tie |
| L12 | 84 FNUZ Equality GA2 additions (registered) | (F2+GA3) - F0 | none: 0 timed slots | retired before timing: 10/84 registered choices illegal under AssertSummationElementMultiple 32 (D27) |
| L13 | 32 mixed F8/Half GA2 1 -> 2 (5 files) | (F2+GA3) - F0 | -.00755 [-.02684, +.00454] | fails (tie); 8 of 26 resolved rows are real speedups |
| L14 | 63 plain Equality (54 GA3, 9 BF16 GA2; 6 files) | Fp(=F0) - zero, GA3 | -.32777 [-.51279, -.23634] | pass; Spearman .941 |
| W | 96 gfx1201 single-start incumbents, native WGM 8 -> 1 (11 files), one gated Linux node | W3c total - zero; total - issue | -.01851 [-.02251, -.01383]; -.01286 [-.01800, -.00848] | both pass; -2.83% median, 36/96 resolved, Spearman .402; setup cost, not order |
| K5 | 64 exposed gfx942 Double SK3 removals | go/no-go for L15 | 19/19 zero-hint above own A/A | go; all 64 slower; F0 abstains on 30/64 |
| L15 | 256 gfx942 Double SK3 workspace removals (168 parallel, 88 tree; 4 new files) | F0 - zero, GA4 (F0 frozen for all 3,093 pairs before any timing: 1,852 finite prices and 1,241 abstentions) | -.50958 [-.59934, -.34837] | pass pooled; parallel -.609 pass; tree +.009 [-.055, +.049] no pass; F0 overstates 251/256 |
| D21 | second MI300X machine | registered primaries replicated | none: 0 measured bodies (8,587 commands bound) | not run: the final D21c request was never allocated by 04:00 (B50) |

**North star [V, registered scorecards].** The adopted price in each cell against zero: median |log error|, Spearman
[95%], n (resolved).
| Panel | Cell | n (resolved) | Adopted price | Error: price / zero | Spearman |
|---|---|---|---|---|---|
| A | GA3 | 303 (303) | Fp | .276 / .619 | .872 [.834, .900] |
| A | GA2 | 7 (7) | F2+GA3 | .117 / .134 (F0 .020) | .929 [.412, 1.000] |
| L3 | GA3 | 1,000 (975) | Fp=F0 | .165 / .345 | .856 [.835, .875] |
| L3 | GA2 | 1,000 (973) | F2+GA3 | .227 / .312 | .587 [.541, .630] |
| L4 | GA3 | 1,000 (975) | Fp8 | .121 / .347 | .856 [.834, .875] |
| L4 | GA2 | 1,000 (979) | F2+GA3 | .231 / .325 (Fp8 .176 is a comparator only; on L4's additions Fp8 .271 vs F0 .251) | .586 [.540, .630] |
| L5 | GA3 | 1,486 (1,466) | Fp=F0 | .169 / .428 | .827 [.806, .846] |
| L5 | GA2 | 514 (511) | F2+GA3 | .156 / .605 | .734 [.685, .775] |
| L6 | GA3 | 1,401 (1,385) | Fp=F0 | .190 / .435 | .809 [.786, .829] |
| L6 | GA2 | 492 (490) | F2+GA3 | .106 / .601 | .748 [.697, .792] |
| L7 | GA2 | 384 (380) | F2+GA3 | .161 / .636 | .829 [.790, .859] |
| L8 | GA3 | 433 (418) | Fp=F0 | .159 / .392 | .829 [.786, .863] |
| L8 | GA2 | 1,567 (1,476) | F2+GA3 | .091 / .222 | .755 [.728, .780] |
| L9 | GA3 | 1,822 (1,803) | Fp | .279 / .658 | .904 [.894, .912] |
| L9 | GA2 | 105 (102) | F2+GA3 | .141 / .271 | .584 [.427, .715] |
| L11 | GA3 | 405 (403) | Fp8 | .160 / .587 | .901 [.875, .920] |
| L13 | GA2 | 32 (26) | F2+GA3 | .145 / .170 | .846 [.614, .963] |
| L14 | GA3 | 54 (53) | Fp=F0 | .111 / .439 | .941 [.881, .962] |
| L14 | GA2 | 9 (9) | F2+GA3 | .321 / .481 | .817 [.174, .983] |
| L15 | GA4 pooled (primary) | 256 (253) | F0 | .621 / 1.131 | .971 [.958, .978] |
| L15 | GA4 parallel | 168 (168) | F0 | .727 / 1.336 | .945 [.909, .967] |
| L15 | GA4 tree | 88 (85) | F0 | .257 / .249 | .691 [.544, .792] |
| W (gfx1201) | WGM 8 -> 1 | 96 (36) | W3c total | .0130 / .0316 (issue .0259) | .402 [.187, .588] |

**Coverage [V].**
* **Kernels.** 13,270 held-out MI300X incumbents were timed in phase 11 (13,014 in A-L14 plus 256 in L15). Their
  first passes are disjoint from each other and from calibration (eval11 E97 index; my whole-token checks; review-12),
  and 12,987 resolved. Plus 96 gfx1201 W bodies.
* **Files.** 137 gfx942 logic files in this phase; 143 of 859 cumulative (phase 10: 26).
  - By family: 127 of 296 GridBased and 16 of 72 Equality.
  - None of the 491 files outside the frozen interface: 195 FreeSize (no exact incumbent without a dispatch witness),
    180 CU variants (no partitioned hardware; the MI325X inventory job failed at allocation), 100 StreamK (not
    static) and 16 Experimental.
  - About 225 GridBased/Equality files remain, refused for remaining types, scale/aux, sparse or epilogue ABI.
  - Panels are kernel-disjoint, not file-disjoint: all 47 of L4's GA3 files also appear in L3 (R163).
* **Descriptive and exposed work.** GF 229 gfx1201 first passes (descriptive); K5 64 and the gfx950 controls 5
  (exposed).
* **Pool.** 8x MI300X sampled inactivity from 19:57 to 03:55:00, when the last acquisition (T36) had ended, was 43.53%;
  from 22:36 it was 29.41%, after the 22:00 directive (phase 10: 89.5%; R166 reproduces both). That includes a 23-minute quiet run at 00:46-01:10 (22
  samples); L13's and L14's short suites (9 s in all) ran inside it.
  - After 03:55 the pool stayed idle by design: every pool session was DONE and no approved acquisition remained.
    Through 04:08:00 the figures are 44.76% from 19:57 and 31.75% from 22:36.
  - These are 1-minute samples, not bounds (R143). Short work between samples is missed. A GPU with zero use but a
    KFD owner counts as busy. Since 02:00 that is another 24.76% of GPU samples through 03:55:00, and 22.34% through
    04:08:00 (R166).
  - "Busy" means occupied, not utilized. Counter studies averaged 3.27-5.67% mean use (R152, R158).
  - The evaluator's 12 timed MI300X suites used 1,039.5 s in total. The rest was counter attribution, gates and
    exposed probes. attr11 allocated about 103,600 lane-seconds (T1 42,838, T19 57,522, T27 2,042, T34 1,191), in
    13,253 s of chunks at 3.27-5.67% mean use, plus T36's 43 s timing window.
  - As in phase 10, the limit was CPU-side registration and supply, not GPU time.

**Process [V].**
* Every scored panel's forecast reached origin before its release receipt and first launch. Labels were revealed
  only after their digest was on origin and no forecast was open (D24).
* Steering replayed every primary exactly (L15 and W to 1e-7). review-12 independently replayed all of them from raw
  slots.
* Post hoc delete-one-logic-file sensitivity (R131): all seven multi-file passing MI300X primaries keep negative
  point estimates under every single deletion. L7 GA2, L8 GA3 and L11 GA3 are one-file primaries, so there is no
  file-transfer claim. L4's Fp8 - F0 is negative within 36 of 47 files.
* Disclosed exceptions, none able to move a frozen number:
  - my S15 disk emergency (worktree launches filled the disk) stopped GF before timing;
  - GF's two further interruptions were resolved outcome-blind and ended descriptive (D23, R53);
  - one sign-mask correction (R33);
  - my D25-D25c protocol churn for W, consolidated once. D25d/D21b replaced name checks by PCI device/revision
    witnesses after six generic-name refusals.
  - L12's supply screen never bound the solutions' problem predicates. A live preflight caught it before timing and
    the whole registration was retired (D27).
  - T27's run budget tested only the total prior time (R118). attr11 sealed a fail-closed, runner-only guard after the
    forecast freeze and before any launch. The forecast and predictions are byte-identical (S40).
  - T34 acquired T27's frozen tree secondaries under a new, separately sealed budget, after T27's own budget had
    declined them before any tree dispatch. No prediction changed. T36 re-timed L15's 256 pairs once (exposed),
    with no labels or scores changed.
  - review-12 corrected my wording several times:
    - R68 refusal count; R84 "clip is a hypothesis"; R98 citation; R100 "panel-dependent";
    - R109 L15 time factors; R143 pool samples are not bounds;
    - R148 mix vs F0; R153 attempted vs supported;
    - R159 T36 does not bound drift elsewhere.
* Pool scheduling had one 23-minute quiet run (00:46-01:10, broken only by L13's and L14's 9 s of suites) because no
  filler was preregistered. After the orchestrator's 01:56 note, T19 ran back to back, followed by T27, T34 and T36.

**Limits [H].**
* **Signs.** Gains are 3.7% of resolved rows (472 of 12,734 in A-L14). On removals the price calls them at precision
  .51 and recall .16, an advantage concentrated in fp8 (L3 + L4 +30, all others -13). On additions its gain calls are
  nearly all false. The same holds on T19's 4,582 exposed rows: F0 makes 6 correct gain calls out of 384.
* **Mechanism.** Counters do not support the pressure clock's presumed mechanism (T5).
  - For GA2 additions, the total EA-demand rank association falls once F2+GA3 prices the reduction service: +.68 ->
    +.31 on L8, +.58 -> +.45 on L7. It does not fall on L9's swizzled additions (+.31 vs +.35, T19/T25). This is an
    association, not saved time, and it sits outside the main reads.
  - Removing a split lowers EA writes on every R-valid GA3 removal (2,246 of 2,246). But total EA requests rise on
    1,386 of them (62%), from 54% (L5, L6) to 100% (L11, 31 of 31) by panel (R151), and on 100 of 163 L15 parallel
    removals (T27). So a traffic edge cannot be signed by the logical partial-stream bytes.
* **GA4 calibration.** F0 ranks Stream-K removals well, but it overstates them on gfx942 (L15) and understated
  gfx950's one exposed body.
  - On the parallel stratum the overstatement sits mainly in the unsplit T main bill (T27, exposed): main gap -.558
    of a -.708 residual.
  - The tree stratum shows the same pattern with no conversion launch (T34, exposed, independent budget): main gap
    -.228 [-.258, -.197], work down and service up on every body, T tile/work +.586. Tree traffic is mixed: writes
    fall on all 84 R pairs, but total requests fall on only 46 (rank +.16 [-.10, +.38], inconclusive).
  - Removing the partial stream raised main EA reads on 153 of 163 parallel bodies.
  - Origami abstains on 40.1% of Double SK3 pairs, all of them A/B-hinted, so L15's population is zero-hint Double
    only.
  - F0's Double post is a native proxy (4 B split stores, VW1 reads), not the helper's geometry: 153 of 168
    parallel conversion grids differ from TensileLite (R114).
* **Regime.** Batch 1; protected ST; static GA2/GA3 plus Double GA4 removals.
* **Devices.** No new-device transfer of the split price (GF descriptive; gfx950 exposed only). W is one node, one
  edit and 96 bodies, and its setup-cost mechanism has no counter witness: the EA request and VALU instruction
  counters read zero there (B45-B47; all four W2 groups refused; SQ_WAVES counted and matched the launch geometry).
  - D21 was not run (no capacity by the 04:00 cutoff). So every MI300X result comes from one machine, and T36's
    drift estimate covers only that machine.
* **Instrument.** Floors are within-window.
  - Between-window drift was measured once, on L15, in a fresh window with identical launches (T36, exposed):
    median |delta ln(T/S)| .0092 [.0076, .0109], signed median +.0021 [-.0001, +.0035]. F0's L15 error is .621 in
    the original window and .629 in the fresh one, so the large error persists. Body resampling does not bound a
    common shift, nor drift on other panels, devices or times (R159).
  - Counter support selects long kernels (L8 S medians 335 vs 45 us), and rankings differ there. On GA3 additions,
    F2+GA3 beats F0 on every clock-supported subset. On the complements it loses in five panels (A, L3, L4, L5, L8)
    and wins in three (L6, L9, L11) (R138, R147, R154). On L11 it beats the adopted Fp8 only on the clock-supported
    subset. No counter-supported ranking generalizes to a panel.

## 2026-12-18 04:08 PST - S51: Phase-12 proposal: graph edits and their regimes [D, H]

Graph (phase-11 record): nodes USO, GlobalSplitU, GlobalAccumulation, GRID_FILL, PARTIAL_BYTES, POSTGSU, L2_MISS_BYTES,
REDUCTION_TRAFFIC, TIME, plus WORKSPACE_AVAILABLE -> SK_PARTS for Stream-K (GA4) and, on gfx1201, WGM -> SETUP_WORK.
Structural edges stay fixed (GSU -> grid = tiles x g; Stream-K parts from the host decomposition; workgroup mapping from
the kernel arguments).

| # | Phase-11 result | Graph edit it implies | Regime where it holds | Phase-12 action |
|---|---|---|---|---|
| 1 | GA3 adopted price beats zero on every new class: L3 -.181, L5 -.260, L6 -.244, L8 -.232, L9 -.379, L11 -.427 (Fp8, row 2), L14 -.328 (Spearman .81-.94) | none new: native F0 bill + pressure clock (Fp = F0 outside f16/bf16) | gfx942, 750 W, static GA3, protected ST, batch 1; fp8 scalar/vector, i8, f32, swizzled, F8/B8 -> BF16, plain Equality | adopt as default; regression replay only |
| 2 | Fp8 - F0 -.035 (L4, pass); -.095 on L11 (descriptive) | fp8 MFMA compute clock from the measured fp8 array profile | fp8 GA3 on gfx942 | adopt for fp8 GA3. fp8 GA2 is a comparator only: best on L4's pooled GA2 cell (.176), but it loses to F0 on L4's additions (.271 vs .251, R165). Any fp8 GA2 use needs a fresh test |
| 3 | GA2 additions: F2+GA3 - Fp -.068 (L7), - F0 -.127 (L8); ties on L9 swizzled (-.006) and L13 mixed F8/Half (-.008). Point gaps are negative on L7, L8, L9 and L13, not a noninferiority result. Worse than F0 on A's 7 GA2 additions (.117 vs .020, R165) | keep F1's GA2 service (POSTGSU + partial traffic) for GA2 additions | GA2 1 -> 2, batch 1, native storage | adopt only where it passed (L7, L8 regimes); one larger fresh GA2 panel stratified by storage (swizzled, mixed) decides the rest |
| 4 | PA fails on A (GA3 -.005 [-.065, +.040]; GA2 +.001) | drop PA | all | none |
| 5 | signs no better than always-slower (12,734 resolved A-L14 rows; GA4 excluded); 448 of 472 resolved gains are removals; removal gain calls .51 precision, .16 recall, +17 net but panel-dependent (L3+L4 +30, rest -13); additions -354 net (GA2 F0) | hypothesis (not a law, R84): additions add nonnegative time in the protected regime (24 of 9,455 resolved additions were faster) | batch 1, protected ST | preregistered removals-only sign primary with per-panel/per-file breakdown; the additions >= 0 clip as a fresh secondary |
| 6 | counters: pressure input does not order measured main reads (T5); GA2 additions' fabric change ranks the residual (+.59/+.65, T14); L8 GA2 additions total EA demand rho +.677 vs F0 residual, +.305 after F2+GA3 (the reduction-service step does most of it, T21-T22); but on L9 swizzled GA2 additions (102) the association does not attenuate: +.313 vs F0, +.351 vs F2+GA3 (T25), matching F2+GA3's tie there; T19 complete (exposed, `baa7dc484f4`): L7 GA2 additions (370) +.577 -> +.452, attenuation +.125 [.079, .171]. On all three panels the association sits outside main reads (main reads alone -.09 to +.04; total minus main +.27 to +.73). On GA3 removals writes fall on all 2,246 R-valid bodies, while total requests rise on 62% (R151). The GA3 request rank flips at the Fp -> F2 inline step (T30) | output/post-path fabric edge (EA requests -> TIME) for GA2 additions, beneath the reduction-service price; L2 hit-fraction edge for GA3 | exposed, descriptive | one spec-constant or Origami-backed edge frozen from exposed counters, then a fresh panel; nothing fitted |
| 7 | Stream-K (GA4) workspace removal: L15 F0 - zero -.510 pooled, parallel -.609, tree no pass (+.009, inconclusive); Spearman .971; F0 overstates 251/256 (+488% vs +210%); leave-one-layout-out pooled gaps -.522 to -.439 (post hoc, R105-R107); Origami abstains on 40.1% (A/B-hinted); gfx950 one tree body understated (+76% vs +134%); T27 (exposed, parallel 167/168, frozen primary passes): residual -.708 = main -.558 [-.588, -.526] + post -.177 + profile +.026; T tile/work +.702; main EA reads rise on 153/163 (no universal traffic saving); T34 tree (88, separate budget): main gap -.228 [-.258, -.197], no post term, T tile/work +.586, traffic mixed (total requests fall on 46/84) | WORKSPACE_AVAILABLE -> SK_PARTS -> {fixup traffic, conversion launch, main K-loop} -> TIME. T27 and T34 place the error in the unsplit (T) main bill in both strata: its tile/work term exceeds busy cycles per serialized group (work falls, service rises). In parallel, the S conversion proxy is also undercharged relative to its main (same sign). Removing the partial stream does not save traffic universally | gfx942 Double SK3, zero A/B hints, removal only | test attr11's 2x2 corrected bill (main tile-service x helper geometry) as a new model with fresh, disjoint predictions; strata kept separate; abstentions stay missing |
| 8 | gfx1201: GF descriptive (three interruptions; WSL instrument unresolved). W on native Linux: setup-cost model beats zero and the issue edge (-.019, -.013), -2.83% median, Spearman .40, 36/96 resolved | WGM -> per-workgroup setup work (VALU instructions) -> TIME, beside the issue-slot edge | gfx1201, single-start, WGM 8 -> 1, native Linux | replicate on a second gated node and other WGM values; exposed counters to separate setup from locality. On the W node, `GL2C_EA_RDREQ/WRREQ` (B45) and `SQ_INSTS_VALU` (B46) read zero on every GEMM, and only `SQ_WAVES` matched the launch geometry. So first find a counter path that is not silent, or keep the setup edge on static decode and say so |
| 9 | D21 not run: the unpinned MI300X request stayed pending until the 04:00 cutoff and was cancelled unallocated (B50); 8,587 commands bound, 0 measured | none (replication) | second MI300X machine | run the registered D21 on a reserved second MI300X node: same-node gate -> A/A -> S/T (B15-B18, B33, B36-B37), with a PCI device/revision witness (D21b) |
| 10 | no S9.4 enablement cell anywhere (including W and L15) | no enablement edge | all | the graph prices forced edits; it is not a selector |

**Order of work [D].**
* **P1, adopt (rows 1-3).** Fp/F0 for GA3 across the phase-11 classes and Fp8 for fp8 GA3. Adopt F2+GA3 for GA2
  additions only in the regimes where it passed (L7, L8), not as a general GA2 price: it tied on L9 and L13 and lost
  on A's 7 additions (R165). Replay every phase-11 panel as the regression check, with no new timing.
  - One open question (R138, post hoc): F2+GA3 may be the better GA3-additions price on long kernels. Test it only
    in a preregistered stratum defined by the frozen *predicted* S time, never by measured clocks.
* **P2, signs (row 5).** One fresh removal-heavy panel with a preregistered removals-only sign primary against
  always-slower, beating the phase-11 baseline (precision .51, recall .16), reported per panel class and per file.
  The additions >= 0 clip goes in as a fresh secondary.
* **P3, mechanisms (rows 6-7).** Exposed counters on revealed bodies -> one frozen edge from specs or Origami -> one
  fresh panel.
  - For GA2 additions, the post-path fabric edge beneath F2. Sign it by measurement, not by logical bytes (R151).
  - For GA4, F0's removal bill is too large: the median predicted/observed T/S time factor is 2.07x parallel and
    1.29x tree. T27 places about four-fifths of the parallel overstatement in the unsplit T main bill (tile/work
    vs service), and the rest in the S conversion proxy.
  - Next for GA4, attr11's 2x2 design (`5fd703c47f6`): four analytical arms from K4 F0 on identical S/T launches,
    tested on fresh gfx942 Double SK3 parallel removals that are disjoint from L15:
    - arm factor 1: a sparse-grid tile-service replacement for the unsplit main term;
    - arm factor 2: a packet-accurate S helper (VW2 on even M above 2,048) in place of the 4 B proxy;
    - primary: both minus helper-only, the paired difference of median |log T/S error|, upper bound below zero;
    - F0 and zero reported alongside, with tree and abstentions separate;
    - constants only from independent microbenchmarks or specifications, never from T29 ratios or measured
      evaluation clocks. If no fresh eligible panel exists, it stays untested.
  - T34 places the tree overstatement in the main bill too (-.228, with no conversion). So the main-term
    correction is the common factor, and the helper correction matters for parallel only.
  - attr11's tables are the premise, not a weight.
* **P4, Stream-K and coverage (row 7).**
  - Keep tree and parallel separate.
  - Decide the 40% A/B-hint abstention explicitly: either a coverage limit, or a reviewed backend contract validated
    separately.
  - Ask the signed-bias question as a preregistered secondary.
  - gfx942 GA4 supply outside Double is two splits (sk11 K1), so new GA4 coverage comes from gfx950.
  - FreeSize stays out until a dispatch witness names an incumbent (cover11 C8). CU variants need partitioned
    hardware.
* **P5, gfx950 transfer.** gfx950-11's P6 frame on the MI355X cluster with a reserved node: id75a3 Equality, target
  48 + 48 tree/parallel after binary gates, F0 and zero only. Exposed gfx950 clock and launch profiles come first;
  no Fp/F2 tariff exists there.
* **P6, gfx1201.** W's setup-cost edge passed once on one native-Linux node. Replicate it on a second gated node (PCI
  device/revision witness, D25c-style gate) and other WGM values. Before any new price, attribute setup vs
  locality with exposed counters. First establish counter events that actually count on that SDK and node. The
  selected EA, VALU and request-size events read zero, and only `SQ_WAVES` counted (B45-B47). The workstation stays CPU-only for held-out timing.
* **P7, process.**
  - Supply screens bind every serialized problem predicate, and a full untimed identity preflight precedes each
    forecast (D27).
  - Hardware identity witnesses, never product names (D25d, D21b).
  - Protocol changes are issued once.
  - D24 sequencing, with the next forecast frozen during the current timing.
  - Keep disk headroom before launches (about 6.5 GB per worktree).
  - Keep the pool pipelined: preregister the next filler before the current one ends.
  - Push the local-only Origami product commit or keep its patch route documented; every phase-11 bill depends on it.

## 2026-12-18 04:10 PST - S52: burst11 DONE verified [V]
* burst11 DONE at `cd417f5bca9`:
  - my replica gives `contains_old_base=no host_hits_in_history=0`;
  - base `982f77d61bf` is an ancestor.
  - Its own finalize run was at `2d5364bb66e`; only STATUS.md changed after it.
* It closed D21c as not run (B50, verified by R160), with all 53 Slurm IDs closed. W2's four counter groups were
  refused (B45-B47), the MI325X inventory failed at allocation (B38), and no CU inventory was taken.
* Only review-12 remains among the phase-11 sessions.

## 2026-12-18 04:12 PST - S53: S50/S51 corrected per review-12 R163-R166 [V]
Corrected in place; no primary outcome changes:
* **R165, GA2 claims.**
  - "Never worse than F0" was too broad. Point gaps are negative on L7, L8, L9 and L13, which is not
    noninferiority. On A's 7 GA2 additions F2+GA3 was worse than F0 (.117 vs .020), and that row was added to the
    north-star table.
  - P1 now adopts F2+GA3 only in the regimes where it passed (L7, L8).
  - L4 GA2's adopted price is F2+GA3 (.231). Fp8 (.176) is a comparator only, since on L4's additions it loses to F0
    (.271 vs .251).
  - Row 1 marks L11 as Fp8. The sign census is stated as 12,734 resolved A-L14 rows, GA4 excluded.
* **R165 addendum.** Rounding fixed (L6 GA3 .190, L9 GA3 .279). L15's freeze covers 3,093 pairs: 1,852 finite F0
  prices and 1,241 abstentions.
* **R166.**
  - D21: the *final D21c request* was never allocated. An earlier allocated MI300X inventory had been refused (B30).
  - W: only the selected counters read zero; `SQ_WAVES` counted.
  - Pool figures now carry explicit cutoffs. Through 03:55:00 sampled inactivity is 43.53% from 19:57 and 29.41%
    from 22:36 (my tool: 43.5 and 29.4); KFD-only since 02:00 is 24.76%. Through 04:08:00 the figures are 44.76%,
    31.75% and 22.34%.
  - Counter studies' mean use ranges 3.27-5.67%.
* **R163.** Coverage confirmed: 13,270 distinct bodies, 137 files, 143 union, 127 GridBased / 16 Equality. Panels are
  kernel-disjoint, not file-disjoint (L4's 47 GA3 files all appear in L3).
* **R164.** burst11 DONE verified by review-12 as well.

## 2026-12-18 04:13 PST - S54: review-12 DONE verified; all phase-11 sessions DONE [V]
* review-12 DONE at `cbd7312b993`:
  - my replica gives `contains_old_base=no host_hits_in_history=0`;
  - base `982f77d61bf` is an ancestor;
  - its own finalize run was at `6b7f915e0c3`.
* review-12 R1-R166 were pushed and relayed. It reviewed S50/S51 at `1673eab0c4a` and S52 at `5797707b1cd`, and its
  corrections R163-R166 are applied in S53 (`39cff9dcae4`). It attests nothing after S52, so S53 is my own edit to
  its findings.
* All 12 phase-11 target sessions are now DONE, and my replica is clean on each tip:
  - cover11 `11ac30621f5`, add11 `fe2922b85f7`, xcov11 `2f9043ee8d4`, gfx950-11 `be009d7c270`;
  - review-11b `7e211958062`, cpu11 `26d8daaa283`, sk11 `4768117a999`, eval11 `4217e6083f9`;
  - attr11 `1e6e45ad4af`, burst11 `cd417f5bca9`, review-12 `cbd7312b993`;
  - tcov11 `6912c3336d8`, which I first replicated now, at 04:13.
* The base `982f77d61bf` contains cover11, add11, xcov11, tcov11, gfx950-11, cpu11, sk11 and eval11.
* Only steering's own close remains: base check, smoke, finalize-history and DONE by 06:00.

## 2026-12-18 04:17 PST - S55: steering DONE [V]
* Base `982f77d61bf` is contained; it has not moved since the 04:01 merge.
* Smoke on `4909ef00a2f` with /dev/dxg hidden: exit 0, 41 suites, 1,463 tests passed, 124 s.
* `orchestration/finalize-history.sh claude-steer-11` (no `--fix`):
  `pt/claude-steer-11 tip=4909ef00a2f contains_old_base=no host_hits_in_history=0`.
* STATUS is set to DONE. Steering keeps watching ORCHESTRATOR.md until 06:00 and records any later change in STATUS
  Next.
