# Claude steering, phase 9: library-scale performance prediction (session claude-steer-9)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`. Tags: **[V]** read from
source or data; **[S]** computed from structure only; **[M]** committed measurement; **[R]** reported by another
session; **[H]** hypothesis; **[D]** steering decision.

Role (`orchestration/specs/claude-steer-9.md`): steer pt-codex-perfwave9, pt-codex-busyrate9, pt-codex-tool-graphfix9,
pt-codex-gfx1201-9, pt-codex-handoff9 and pt-codex-review-10. The core tasks:
* check that every freeze predates its timing and that every held-out panel is kernel-disjoint;
* keep the 8 pool GPUs busy;
* pick Origami's next mechanism from perfwave9's per-edit residuals;
* keep the graph as the deliverable;
* write a phase-10 proposal.

## 2026-12-17 12:22 PST - S0: starting state

* **Targets [R].** All six launched between 12:02 and 12:11 PST and are alive. At 12:15:
  * perfwave9 had a CPU frame of 778 fresh gfx942 incumbents (`4626e62d637:graph/perfwave9/plan.json`, SHA-256
    `40e4e0d3...`). It has 76 bf16 TN and 152 FP32-input rows, 402 multi-start, and g=1 on 415 rows. It has no labels.
  * busyrate9 had an instrument smoke on GPU 0 (`d17956319a0:graph/busyrate9/smoke.json`). It showed that the naive
    counter clock G/C (7.84 cycles/ns against 2.08 from the device stamps) and the 4Q duty formula (362%) both
    fail. Its price inputs therefore come only from independent device clock stamps.
  * graphfix9 resolves auto GSU in `tools/graph_core.py` (`5b91e372868`).
  * gfx1201-9 is in RESEARCH and has done no GPU work.
  * handoff9 has registered predictions (`graph/edits/codex-handoff9-refresh.json`).
  * review-10 confirmed the perfwave9 frame has no UID, symbol or main-body overlap with exposed panels.
* **Smoke on the base `17645748406` [M].** `orchestration/bin/ptgate smoke` under the workstation lock returns exit 1
  in 10 s. The failure is `tools/test_codex_graph2.py::Graph::test_catalog_recovery`, a changed publication
  `graph/patterns/graph-core-uso1-split.json`. This is review-9's known failure, and graphfix9 owns the fix.
* **Pool [M], at 12:19-12:20 PST.**
  * All 8 MI300X GPUs at 0% use, no KFD PIDs, all 8 `~/pt-locks/pool/gpu*.lock` free.
  * The pool clock is **51.5 s behind** the workstation: midpoint method, ssh round trip 3.1 s. This matches
    steer-8's 52 s.
  * `tools/steer9/pool_sampler.sh` now samples per-GPU use and KFD ownership every 60 s, read-only, until 19:30 PST,
    into `~/pt-data/claude-steer-9/pool-use.jsonl` (untracked). It is the source for the time-weighted
    GPU-idle figure in this session.
* **Workstation [M].** The local GPU lock was free and no kernel-launching process was running. Eight CPU
  `perfwave9.queue` workers (Stream-K codegen) held `/dev/dxg`. That trips the `fuser`-based local idle check, so
  gfx1201-9 was told to record CPU-only holders rather than refuse on them.

## 2026-12-17 12:22 PST - S1: first steering round [D]

Each target received a dated entry in its `sessions/<name>/ORCHESTRATOR.md` (12:21:24-12:22:03 PST).

* **D1, GPU allocation until perfwave9's first timed launch.**
  * GPUs 0-3: perfwave9's untimed bitwise gates for every (kernel, edit) pair, so refusals are settled before the
    freeze.
  * GPUs 4-7: busyrate9's instrument ladder and its clock-by-fill microbenchmark.
  * After perfwave9's first timed launch: perfwave9 gets 0-6. GPU 7 is the shared slot for busyrate9's counter
    replays on its calibration panel and for any MI300X handoff re-run.
* **D2, two tranches for perfwave9, so that busyrate9 gets an unexposed held-out set without stalling the pool.**
  * Tranche B is a deterministic 25% of the 778 kernels by UID hash. The rule and the list are fixed in perfwave9's
    freeze commit.
  * All tranche-B (kernel, edit) pairs stay untimed until busyrate9's freeze commit is on origin, or 16:00 PST,
    whichever comes first.
  * Tranche A (about 583 kernels, so the spec's minimum of 400 holds without B) is timed right after perfwave9's
    own freeze.
  * If busyrate9 misses the cutoff, tranche B is timed anyway, and busyrate9 draws its own panel. That panel must
    also be disjoint from all 778 perfwave9 kernels.
  * Stream-K may be frozen in a second commit, so that its codegen closure does not block tranche A.
* **D3, the handoff base.** The spec says "rebase onto current polymorphic-tensile". Literally applied, that pulls
  research tooling into upstream-style series, and it empties the two series whose product paths already match the
  base [R]. It is overridden as follows:
  * Every `pt/handoff-*` ref and `polymorphic-tensile` itself share the develop base `9adc6cf7502` [V]. That stays
    the product base.
  * A refresh is any product-path delta belonging to the fix, plus tests, plus evidence, appended fast-forward.
  * A restructured series goes to a new `pt/handoff-<fix>-r9` ref. No force-push.
* **The busyrate9 handoff ref.** Fast-forward the local `pt/handoff-origami-mechanisms` (shared .git) and publish a
  portable series on the session branch. The orchestrator pushes the ref. This follows the standing push rule and
  the precedent in `handoff/origami-mechanisms.md`.
* **Review priorities sent to review-10:**
  1. freeze vs first timed launch, with the 51.5 s offset;
  2. the tranche-B embargo;
  3. no GEMM labels in busyrate9's constants;
  4. gfx1201-9 disjointness from phases 5-8;
  5. an independent replay of perfwave9's primary;
  6. handoff9 fast-forward only.

## 2026-12-17 12:22 PST - S1.4: how the next Origami mechanism will be chosen (frozen before any perfwave9 label) [D]

This rule is written before any perfwave9 timing, so the phase-10 choice is not a post hoc search over residuals. The
input is perfwave9's frozen primary price, "existing mechanisms" (the native ext revision it pins). The residual is
r = ln(measured B/A) - ln(predicted B/A), per timed pair. The zero predictor's residual is ln(measured B/A).

| id | mechanism | covariate (CPU, from serialized launches; no labels) | predicted sign of corr(r, x) |
|---|---|---|---|
| M1 | busy rate: clock falls with CU fill | x1 = fill_B - fill_A, fill = min(1, resolved workgroups / 304). Use busyrate9's clock table instead once it is frozen | + |
| M2 | fixed cost per extra dispatch (helper launch and gap) | x2 = (dispatches_B - dispatches_A) / T_hat_A, where T_hat_A is Origami's absolute price of the incumbent | + |
| M3 | partial-sum / workspace traffic | x3 = (workspace bytes written + read)_B-A / (HBM bandwidth x T_hat_A) | + |
| M4 | K-start spread lost (SU removal, USO clamp) | x4 = (starts_A - starts_B) x (memory share of T_hat_A) | + |
| M5 | occupancy change of a new code object (Stream-K) | x5 = occupancy_A - occupancy_B, from code-object VGPR/LDS metadata | + |

Rule:
1. Per edit type with at least 30 timed pairs, compute Spearman rho(r, x_j) on rows where x_j != 0, with a
   10,000-permutation p-value. Apply Bonferroni over (edit types x 5).
2. A mechanism qualifies if its rho has the predicted sign and the adjusted p is below 0.01.
3. Among the qualifiers, phase 10 implements the one with the largest sum over edit types of
   n_pairs x |median r|, taking only the edit types where it qualifies. Its constants must come from specs or
   microbenchmarks, and it is tested on fresh kernels.
4. If nothing qualifies, phase 10 spends on direct attribution (per-dispatch counters on the largest-residual
   stratum) instead of a new term.

The diagnostic is in-sample and only *selects* a mechanism. It sets no constant, and every choice made with it must
pass a new held-out test.

## 2026-12-17 12:26 PST - S1.5: discriminating contrasts for the split optimism (amendment before any perfwave9 label) [D, S]

perfwave9 froze at `ca39d019f5b` (12:23:42 PST). Nothing had been timed: the pool sampler read 0% on all 8 GPUs at
12:25:30. Its frozen ext prices are almost all slowdowns (766 of 778 in each GSU comparison). The medians by
accumulation path and natural split [V, `graph/perfwave9/prices.json`]:

| path | natural g | n | ext GSU-edit median (p10-p90) |
|---|---|---:|---|
| GA2 (PostGSU helper) | 1 (forced split to 2) | 83 | +57% (+27 to +147) |
| GA2 | >1 (forced unsplit) | 68 | +299% (+163 to +540) |
| GA3 (inline reduction, tree proxy) | 1 | 332 | +112% (+24 to +530) |
| GA3 | >1 | 295 | +75% (+34 to +205) |

**What split8 suggests [M, exposed, GA2 only].** On split8, ext over-priced the benefit of a natural split. Natural
g=2 vs forced g=1: ext -47%, measured -25%. Natural g=4: ext -72%, measured -50%. It under-priced the cost of forcing
a split onto a natural g=1 kernel: ext +66%, measured +137%. If that persists, the GA2 rows above miss in the same
direction. 627 of the 778 rows are GA3, which split8 never tested. Their GSU price rests on the inline-reduction tree
proxy, and that proxy has no held-out evidence.

**Split optimism.** For every GSU pair, define s = r x (+1 if B is the split arm, else -1), with
r = ln(measured B/A) - ln(ext B/A). s > 0 means splitting looked better in the model than on the device. The following
contrasts are added to the S1.4 rule. They are fixed now, before any label.

* **C1, GA2 vs GA3.** M2, the extra dispatch, needs a PostGSU helper, so it predicts s > 0 on GA2 only. M1, the busy
  rate, predicts s > 0 on both. M3, partial traffic, predicts both, scaling with partial bytes.
* **C2, fill saturation.** On rows where the unsplit grid already has 304 or more workgroups, fill does not change,
  so M1 predicts s close to 0. M2 and M3 still predict s > 0.
* **C3, duration.** M2 predicts s proportional to 1/T_hat_A, where T_hat_A is the ext absolute price of A. M1 predicts
  no dependence on T_hat_A at a fixed fill change.
* **Reading.** The mechanism whose signature appears in all three contrasts, with the S1.4 sign and significance
  rule applied within each GA stratum separately, is the phase-10 choice. If GA3 alone carries the residual, the
  next fix is the GA3 reduction price, not a rate term.

### S1.6 Independent disjointness spot check of the perfwave9 frame [V]

I scanned every UID-like token (`0u` plus 10 characters) and every 64-hex digest in the 39 tracked files of wave 1
(`orchestration/libsample/freeze.json` and the ledgers), wave 2, wave 3 and split8
(`orchestration/libsample/wave{2,3}/*.json`, `graph/split8/*.json`, `orchestration/ledger/libsample_mi300x_wave*.jsonl`).
That gives 3,163 UID tokens and 1,005 digests. None of them is a perfwave9 row UID, symbol digest or main-body digest.
The wave-1 ledger stores truncated names, so its picks are covered only through perfwave9's crosswalk, which review-10
replayed. This check is independent of `tools/perfwave9/panel.py:history`, but it reaches only the tracked files.

gfx1201-9 registered 264 bodies (`daafdb1f540`). Its exposure set covers both tiers through phase 6, the phase-7
candidates, waves 1-3, split8 and all 1,300 axis registrations, with alias closure by index, UID, symbol, linked text
and padded text (`tools/gfx1201_9/panel.py:exposure,expand`). That meets S1 item 2.

## 2026-12-17 12:30 PST - S2: early readings (calibration and exposed data only) [M, R, H]

* **busyrate9 clock ladder [R, verified by review-10].** `301c0b838cf:graph/busyrate9/clocks.json`, 896 captures on
  8 GPUs at 750 W. The device-stamped clock is 2.085, 2.064, 2.032 and 1.857 GHz at 76, 152, 228 and 304 workgroups:
  a 10.9% drop from quarter to full array. On the exposed split8 rows, adding this rate term to ext moves the
  median absolute log error from .3396 to .3053 and the median signed error from -23.9 to -21.4 pp. All 43 rows are
  still too optimistic by more than a floor. Fill and clock explain some of the split optimism, but not most of it.
* **Exploratory residual cut on split8 [M exposed; my code, not a test].** Same 43 rows, s = ln(meas B/A) -
  ln(ext B/A), all with the split in arm B:
  * Spearman of s with fill_B - fill_A is +0.58. With 1/T_A it is -0.21, and with workspace/T_A it is -0.23.
  * The implied extra time in the split arm is a median of 46 us (interquartile range 19-118). That is about ten
    times a dispatch overhead.
  * [H] On these GA2 rows the residual follows the change in fill, as M1 predicts, but at about ten times the
    clock-only magnitude. A fill-dependent mechanism beyond the core clock is the lead hypothesis. Candidates:
    shared-L2/MALL footprint growth when g K-slices of the same panels are live, and HBM contention.
  * This sets no constant and does not change the frozen S1.4/S1.5 rule. perfwave9's GA3 rows and its saturated
    rows (C2: only 39 with min grid >= 304) decide.
* **Calibration-set isolation [V].** busyrate9's 16 calibration GEMMs (`graph/busyrate9/gemm.json` in its worktree,
  12:29 PST) share no UID with the 778 perfwave9 kernels.
* **Pool at 12:29 PST [M].**
  * GPUs 0-3: perfwave9 untimed gates (`probe gate`). GPUs 4-7: busyrate9 calibration GEMMs (`probe measure` via
    `ptq _locked`). This follows D1.
  * review-10 R4 (my ORCHESTRATOR, 12:28:31) asked that the tranche-B release bind to busyrate9's forecast hash, the
    exact B IDs and the origin publication time. I relayed it to both sessions (S1.2, 12:29:29).

## 2026-12-17 12:31 PST - S3: freezes on record before any timed launch [V]

| session | freeze commit | commit time (PST) | content | timed launches before it |
|---|---|---|---|---|
| perfwave9 | `ca39d019f5b` | 12:23:42 | prices, jobs and tranches for all 778 (A 585, B 193); ext native 371a329f7b6 | none (pool showed only untimed gates on 0-3 from 12:28) |
| gfx1201-9 | `244e2b88f00` | 12:28:56 | 224 prediction rows, remap/screen, edit record `graph/edits/codex-gfx1201-9-freeze.json` | none (workstation lock free; ABBA not started) |
| busyrate9 (tranche B) | `c50bc78913c` | 12:30:47 | `graph/busyrate9/held.json` sha256 `e65a8f1d...`; IDs = tranche B exactly (193/193, my check); rate native 596d61bbfae vs pre-rate 371a329f7b6 | none (B embargoed) |

* The tranche-B release conditions of S1.2 were met at about 12:31 PST, and perfwave9 was told (S1.3, 12:31:26).
* Each timed launch still has to be checked against these commits from the run records, after converting the pool
  clock (+51.5 s). That check comes with the results.
* `tools/steer9/pool_idle.py` gives the time-weighted idle fraction from the 60 s sampler. 12:22-12:30 PST:
  pool idle 92.8%. Only the untimed gates were caught; short calibration bursts are undersampled at 60 s.

## 2026-12-17 12:42 PST - S4: perfwave9 and busyrate9 results, and the next-mechanism decision [M, R, D]

### S4.1 Freeze precedence, re-checked from run records [V]

| run | first launch (workstation clock) | freeze it depends on | margin |
|---|---|---|---|
| perfwave9 A, 3,777 pairs on GPUs 0-6 | 12:31:14.4 (pool 20:30:21Z + 53.0 s, perfwave9's own bracket) | `ca39d019f5b` 12:23:42 (prices); `079c535fa8f` 12:30:55 (contrasts, gates) | +7.5 min; +19 s |
| perfwave9 B, 1,269 pairs | 12:33:28.6 | `c50bc78913c` 12:30:47 (busyrate9 forecast, first seen on origin 12:31:52); release `40f857223da` 12:32:10 | +2.7 min; +78 s |
| busyrate9 R6 calibration replay, GPUs 4-7 | pool 20:31:51-20:32:30Z | not a held-out test (exposed split8 bodies) | between A and B, no overlap |

* The pool offset is 51.5 s by my 12:19 measurement and 53.0-53.2 s by perfwave9's brackets. The ordering is the
  same with either value.
* The whole tranche A took 88 s and tranche B 35 s, so the batched worker is far faster than split8's.
* Pool use since 12:22 PST: 92.8% idle until 12:30, then short bursts, then idle again from 12:34.

### S4.2 perfwave9 primary, reproduced [M; my join reproduces every headline]

`00776d4e9d5:graph/perfwave9/dp-{A,B}-pairs.jsonl` (5,046 physical pairs, 778/778 gated, no refusal). My
`tools/steer9/residuals.py` join gives exactly perfwave9's numbers: gsu.edit median |log error| ext .19734 vs zero
.61821 (n 778); su0 .00678 vs .00670; uso2 .00527 vs .00524.

* **GSU, the first library-scale held-out magnitude win.** 778 fresh incumbents, ext beats zero by 0.42 in median
  |log|. Spearman .787; signs 761/774 resolved. The automatic-GSU vote has the same aggregate sign count, so the
  sign test cannot separate ext from that vote. 286 never-seen typed macros: .204 vs .628. Calibrated it is not:
  only 17/778 are within one floor.
* **SU removal and USO on MI300X are almost free.** Median |change| 0.67% (SU0/USO1) and 0.52% (USO2); p90 1.9% and
  2.1%. 111/410 and 101/410 resolve above one floor. ext is about the zero predictor, with no sign skill (3/111).
  As a graph statement, the StaggerU -> K_START_SPREAD -> TIME edge has weight near 0 on gfx942 incumbents. The USO
  determinism edit needs no compensation on 90% of them.
* **Recovery pattern refuted on gfx942.** The WGM remap proposed for 558 GSU losses rescued 0/553 (busyrate9: 0/133
  under strict). Record it in the graph as a measured negative pattern, not as a silent abstention.

### S4.3 The frozen next-mechanism rule, applied (S1.4 and S1.5; analysis run 12:37 PST, after the labels)

S1.4 steps 1-3, by edit type (permutation p, Bonferroni over 8 tests):

| edit | M1 fill | M2 dispatch/T | M3 workspace/T | M4 starts lost |
|---|---|---|---|---|
| gsu | **+.461, p_bonf .0008, qualifies** | -.152, wrong sign | -.282, wrong sign | - |
| gsu_strict | **+.464, qualifies** | -.136 | -.283 | - |
| su0 / uso1 | - | - | - | +.154, p_bonf .014 (above .01) |

By the S1.4 rule, M1 is the only qualifier. S1.5 contrasts, also frozen, give split optimism
s = r x (+1 if B splits, else -1):

* **C1, path.** Median s is +.346 on GA2 (151) and +.024 on GA3 (627). Within each path M1's rho stays positive
  (GA2 +.41, GA3 +.56, both p_bonf .0014). But the bias level is GA2's alone, not the both-path offset that M1
  predicts.
* **C2, saturation.** Rows whose unsplit grid already fills 304 CUs keep residuals: GA2 +.23 (n 11), GA3 -.43
  (n 28). M1 predicts about 0 there. **Fails.**
* **C3, duration.** rho(s, 1/T_hat) is -.15 on GA2 (not significant) and -.20 on GA3. M2 predicts a positive
  rho. **M2 is rejected.**
* **Exploratory (post hoc, not a test).** Within GA x natural-g cells, M1's correlation does not hold together:
  GA2 g1 gives +.13 (not significant), GA3 g>1 gives -.24. The pooled rho is partly between-cell. The ratio of
  measured to predicted log change is 1.65 (GA2, forced split), 0.66 (GA2, removing a natural split), 0.74 and 0.75
  (GA3, both directions). Expressed as the cost of splitting, GA2 is optimistic in both directions, and GA3
  overprices any GSU change in both directions.

### S4.4 busyrate9 held-out B and the dispatch readings [R, verified provenance]

* **Rate term, frozen on B before timing.** gsu_strict.edit median |log| .19452 -> .18372. Difference -.0108,
  paired 95% interval [-.0326, -.0011]. That passes R0, narrowly. 152/193 improve. Signed error is still +21.6 pp.
  The GA2 bias stays on opposite sides by direction: as a cost of splitting, all 43 GA2 cases remain optimistic.
* **R6, calibration GEMMs, same dispatch** (exposed split8 bodies, not a test). USO1 g=1 mains run at 1.86 GHz
  (duty .45), split mains at **1.21 GHz** (duty .90). That is a 35% clock drop, against 10.9% in the MFMA-only probe at
  full fill. The probe's clock table is not power-representative of GEMMs at 750 W [H: HBM and L2 traffic power].

### S4.5 Decision D4: what Origami needs next [D]

1. **Keep the rate term** (M1, busy-rate clock). It is the only S1.4 qualifier and it passed a frozen held-out test
   on 193 kernels, but its gain is small (-.011). It is not the main lever.
2. **The next mechanism is the split-K reduction service, priced per accumulation path**, decided by direct
   attribution first. By the frozen reading, M1 lacks its full signature: C2 fails, and C1 shows the bias level only
   on GA2. So S1.4 step 4 applies: attribute the largest-residual strata.
   * **GA2:** the PostGSU helper dispatch plus partial-buffer write and read. The test is event-timing main and
     helper separately on exposed tranche-A GA2 rows (calibration now). If helper plus partial traffic accounts for
     the gap, price it from a partial-buffer bandwidth microbenchmark.
   * **GA3:** replace the inline-reduction tree proxy with a structural price from the codegen's synchronizer and
     reduction loop. Here the existing mechanism overprices both directions (x0.74).
3. **Clock constants must be power-representative.** A clock table for any rate term comes from a probe that runs
   MFMA plus HBM/L2 streaming at the panel's fills under the 750 W cap. The MFMA-only ladder understates the GEMM drop
   about threefold (R6). Constants still come only from probes, never from GEMM labels.
4. **Held-out for any of these:** a fresh perfwave9-style panel C (>= 400, GA2/GA3 balanced, disjoint from A, B and
   all earlier panels), frozen before timing. Assigned in S2 below.

### S4.6 Process reading: the GPU is no longer the bottleneck [M]

* **Suite time.** perfwave9's batched DP worker timed all 3,777 tranche-A pairs (8 ABBA blocks, 4 warm + 48 hot
  calls per slot) in 88 s on 7 GPUs, and 1,269 tranche-B pairs in 35 s. That is about 154,000 pairs/hour. split8
  managed about 2,800 bodies/hour, and wave 1 about 4,960 rows/hour.
* **GPU idle.** From my 60 s sampler (`tools/steer9/pool_idle.py`): 89.5% from 12:22 to 12:42 PST, with no interval in
  which all 8 were busy.
* **Why.** Idleness now comes from CPU-side work before each freeze: identity, packets, pricing, gates, freeze
  commits. Waiting on GPUs is no longer the cause.
* **Implication for scheduling.** Spare pool time is cheap, so steering spends it on measurement that informs the
  next mechanism: attribution, power probes and the replication check. It does not spend it on more of the same
  held-out test. Fresh kernels are the scarce resource, and each held-out draw uses some up. The library's static,
  batch-one universe has about 15,000 eligible kernels. About 2,500 are now exposed (waves 1-3, split8, perfwave9).

### S4.7 Order-of-magnitude check for D4 (exposed rows; exploratory, sets no constant) [M, H]

For the GSU pairs of perfwave9 A+B, the implied extra time in the split arm is T_split(measured) - T_unsplit(measured)
x ext ratio. It is set beside a naive helper bill: fp32 partial read g x M x N x 4 B plus the D write, at 4 TB/s,
plus a 4 us launch.

| path, direction | n | implied extra in split arm, median (IQR) | naive helper bill, median | median T_split |
|---|---:|---|---:|---:|
| GA2, forced split | 83 | +19 us (14 to 33) | 37 us | 86 us |
| GA2, natural split removed | 68 | +25 us (9 to 41) | 11 us | 61 us |
| GA3, forced split | 332 | -10 us (-48 to 0) | 14 us | 45 us |
| GA3, natural split removed | 295 | +3 us (1 to 8) | 5 us | 24 us |

* **GA2 [H].** The GA2 gap is the size of a helper dispatch plus partial-buffer service. That fits D4's first
  attribution target.
* **GA3.** On forced splits ext overcharges by about 10 us, which points at the inline tree proxy.
* These are exposed rows and a back-of-envelope bandwidth. busyrate9's event split of main and helper decides it.

## 2026-12-17 12:47 PST - S5: independent confirmations and the first target DONE [R, V]

* **review-10 R7** (my ORCHESTRATOR, 12:45:06) replayed both numbers independently:
  * busyrate9's B gap: -.01080027, CI [-.03262329, -.00108262], seed 9304, 10,000 plan-order draws;
  * my S4.3 analysis from its own tile, workspace and dispatch reconstruction: M1 .46114, M2 -.15159, M3 -.28228;
    GA2/GA3 M1 .41287/.55863; saturated medians .22871/-.43342.
  * It agrees that a pooled association attributes nothing, and that GA3 natural-split removal reverses (-.241).
* **graphfix9 DONE.**
  * Final tip `d162528748`; its notes are in `notes/codex-tool-graphfix9.md`.
  * All four tasks are verified: auto GSU resolved in `tools/graph_core.py`, worker guards with tests, smoke green
    (650 passed), and time-weighted idle plus tranche wall time in `bin/ptq:tranche_summary`.
  * My read-only replica, `tools/steer9/finalize_replica.sh` (runs on `origin/pt/<name>` from this checkout, never
    inside the target worktree), gives `contains_old_base=no host_hits_in_history=0`. That matches its own recorded
    finalize line.

## 2026-12-17 12:57 PST - S6: Stream-K, the replication audit, panel C, busyrate9's probes, gfx1201-9 DONE [M, V, R, D]

### S6.1 Stream-K and work stealing on the incumbent (perfwave9 P6, `c278defccdd`) [M; chronology V]

* **Chronology.** Freeze `a0a1ecb9580` committed 12:45:49 PST, on origin 12:45:54 (reflog). The first SK launch in
  the `sk-A.json` batch stamps is pool 20:45:14.383Z, which is 12:46:05.9-12:46:07.6 PST at the +51.5 to +53.2 s
  offset. B starts at 12:47:09-11. Pass, with at least 11 s of margin.
* **Results.** 771 of 778 were measured; the 7 construction abstentions stay in the denominator.

| contrast | resolved / submitted | hits / resolved | rho ext | median abs log error ext / stock / zero | median measured |
|---|---:|---:|---:|---:|---:|
| Q/A (sk4 on the incumbent) | 675/778 | 612/675 | .368 | .0405 / .1346 / .0741 | +7.49% |
| W/A (sk4_ws) | 718/778 | 669/718 | .418 | .0477 / .1882 / .0990 | +10.35% |
| W/Q (stealing alone) | 420/778 | 413/420 | .685 | .0085 / .0185 / .0185 | +1.81% |

* **Reading.** Magnitude beats zero. Sign does not: voting "slower" every time gets 644, 697 and 413 hits, which ties
  or beats the model, and the model calls no W/Q win. As a graph edit on tuned DP incumbents, sk4 is a measured
  slowdown. It does not enable anything without retuning. perfwave9 records it as a negative.

### S6.2 Where ext misprices Stream-K (post hoc, exploratory; sets nothing) [M, H]

Q/A rows grouped by the device's own decomposition (`sk-prices.json:split`) and the incumbent's path.
r = ln(measured Q/A) - ln(ext Q/A).

| Q tiles | incumbent | n | median measured | median ext | median r |
|---|---|---:|---:|---:|---:|
| split (2-8 parts) | GA2, g>1 | 68 | +37.6% | +55.5% | -.175 |
| split | GA3, g>1 | 290 | +11.6% | +3.4% | +.089 |
| whole | GA2, g=1 | 83 | +2.7% | +3.7% | -.003 |
| whole | GA3, g=1 | 325 | +6.6% | +4.0% | +.025 |
| whole | GA3, g>1 | 5 | -2.7% | +1.1% | -.120 |

* **GA2 g>1 [H].** Here the incumbent A is the GA2 split arm, in the denominator. If ext underprices GA2 splits, as
  the DP data says (S4.3, S4.7), then Q/A is overpredicted and r < 0, which is what we see. This is the same D4 bias
  seen from another edit.
* **GA3 g>1 to SK split.** r = +.089. Either the SK partial fixup (ext's arrival proxy) is underpriced, or the GA3
  tree proxy overprices A. Both push r upward, and this contrast cannot separate them.
* **Whole tiles.** ext captures most of the persistent-queue overhead (r about +.02).
* **For phase 10 [D, provisional].** The reduction service has three paths: the GA2 helper with partials, the GA3
  inline tree, and the SK partial fixup. Price each one separately and attribute it first.

### S6.3 Replication audit (perfwave9 P8, `70c4d42df2e`) [M; set and chronology V]

* **Set.** My precomputed set (first 378 of the 3,777 A contrasts by sha256 `pw9-replicate:<UID>:<pair>`, GPU
  (orig+1)%7, written to `~/pt-data` before their freeze) equals `repeat-jobs.json`: 378/378 pairs, 263 UIDs,
  0 GPU mismatches.
* **Chronology.** Freeze `39a5f0cd534` at 12:50:47 (origin 12:50:52). First launch 12:51:02-04 PST. Pass.

| subset | n | median / p90 gap (pp) | within max floor | within sum of floors | same sign / both resolved |
|---|---:|---:|---:|---:|---:|
| all | 378 | 1.056 / 5.466 | 229 (61%) | 271 (72%) | 236/242 |
| GSU | 89 | 2.734 / 11.750 | 40 | 53 | 89/89 |
| SU/USO | 51 | .339 / 1.567 | 46 | 48 | 7/9 (only 7 of 16 first-run resolved reproduce) |
| WGM comparisons | 238 | .978 / 4.661 | 143 | 170 | 140/144 |

* **Reading.** 28% of pairs drift beyond the sum of the two floors, well past the 10% line I set in S3. So the mirror
  floor is a within-run statistic, not an uncertainty bound across runs, and it cannot attribute drift to time or GPU.
  * GSU signs are robust (89/89).
  * Small SU/USO "resolved" effects are fragile: 7 of 16 reproduce.
  * Phase 10 adds a between-run component to the floor, or requires a replicated resolution, before any small edge
    weight counts as resolved.
  * For gfx1201-9's 47 resolved cases (another machine and protocol) this is a caution, not a transfer.

### S6.4 Panel C frame (perfwave9 P7) [V]

* **Frame.** 512 incumbents, 4 cells of 128 (GA2/GA3 x natural g=1/g>1), `c-plan.json` SHA-256 `5119dbe8...`.
* **Disjointness.** My own scan took 1,536 identity tokens (512 UIDs, symbol digests and body digests). It searched
  every tracked polymorphic-tensile file at `a0a1ecb9580` (before C existed) and at the busyrate9, gfx1201-9,
  handoff9 and steer-9 tips: 0 hits. The positive control hits `c-plan.json`. review-10 R9 (12:51:47) closed aliases
  more deeply and agrees.
* **Distribution shift.** C raises the dimension cap to 65,536 and the allocation bound to 640 MiB, because GA2 g>1
  is scarce. C is therefore not a second estimate of the P4 population.
* **Embargo.** No C launch before busyrate9's frozen forecast for exactly these 512 is on origin and perfwave9 has
  committed release-c.json. If that has not happened by 17:00, C becomes the phase-10 held-out.

### S6.5 busyrate9 power and partial-service probes (R9 freeze `8460a4856fc` 12:53:14; R10 `7b0205ff430`) [M, calibration only]

* **Mixed MFMA plus streaming, one card, 750 W.** 2.066 / 1.714 / 1.434 / 1.223 GHz at 76 / 152 / 228 / 304 groups. The
  MFMA-only ladder gives 2.085 to 1.857 GHz. That is a 40.8% drop at full fill, and it lands on R6's 1.21 GHz split-main
  median. D4 item 3 is confirmed: the MFMA-only ladder was not power-representative.
* **Partial service.** Write then reduce, back to back, exceeds the isolated sum by a paired median of 12.5 to 14.8 us
  from 16 to 256 MiB. That is the size of the S4.7 GA2 gap (+19 us median) [H]. Only the main/helper event split on
  exposed rows can turn it into a price.
* **Caution [H].** At equal fill, clock under the power cap depends on the workload's power mix: 1.857 GHz MFMA-only
  vs 1.223 GHz mixed at 304 groups. A per-kernel rate term therefore needs a power-intensity input, with intermediate
  mixes measured, not fitted to labels. Correction to my first wording: R6's "duty" .90/.45 is CU duty (about fill),
  not a temporal duty cycle. Whether the back-to-back timing loop's temporal duty matters is untested.

### S6.6 gfx1201-9 DONE (`4b64a2331be`) [R, V]

* **Verdict: no improvement over predicting zero.** 224/224 gated. On the 206 active bodies strict USO1 changed
  latency by 1.31% median and 8.55% p90 in absolute terms. 47 resolved (45 losses, 2 gains). Every frozen model got
  0/47 signs. Recovery: parity on 21/45, 9 faster. Not safe to auto-enable.
* **S2 separation.** The gfx1201 phase constants are nonzero (MALL .288, DRAM .134). The native max(L2, lower-level)
  composition hides the lower-level change on 113/206 bodies, of which 28 resolved (26 slower). The gap is in the
  composition, not in a constant. That is a phase-10 hypothesis for fresh bodies.
* **Final.** My replica on `origin/pt/codex-gfx1201-9` gives `contains_old_base=no host_hits_in_history=0`, and
  origin/polymorphic-tensile is an ancestor.

### S6.7 Pool reassignment [D]

* At 12:55:04 I lent GPUs 0-6 to busyrate9 until perfwave9 launches C. perfwave9 has no timed work before C, and C
  needs busyrate9's release first, so the two do not conflict.
* busyrate9 had been held to GPU 7 by D1. It should now spread the exposed GA2 main/helper event split over the free
  GPUs.
* It should also run the mixed ladder once on one card and once on all eight. perfwave9's tranches loaded all eight,
  and this tests whether the clock depends on neighbour load.

## 2026-12-17 13:05 PST - S7: GA2 attribution, the same-device audit, predicted gains, handoff9's test finding [M, R, V]

### S7.1 busyrate9 R11: main and PostGSU helper event split on all 151 exposed GA2 incumbents [R; chronology V]

* **Chronology.** Freeze `ecb7af962e1` committed 12:57:44 PST, on origin 12:57:48. The receipt
  (`orchestration/ledger/busyrate9-service.jsonl`) starts at pool 20:57:55.4Z, which is 12:58:47-49 PST. Pass, with
  about 59 s of margin. It ran on all eight GPUs at 750 W, SKU M3000100, 55/55 batches, through the S3 loan.
* **Numbers, from review-10's raw replay (R12, 13:01).** The median GA2 split-arm gap against ext is +19.1 us. That
  splits into +9.3 us in the main dispatch and +10.7 us in the helper, with a residual of -1.5 us (medians, so they do
  not add exactly). Only 70 of 151 pass the joint 5 us precision screen (main 137, post 151).
* **Reading [H].** Both GA2 components are underpriced, about equally. The +19 us matches S4.7's back-of-envelope
  (+19 us median for forced splits). The helper part is the size of R10's consecutive write-then-reduce excess
  (about 14 us). The main part is where the power-mix clock and the partial write act.
  * This is exposed data. It decides which components the C forecast prices; it sets no magnitude.
  * busyrate9 freezes nested forecasts F0, F1 (reduction service) and F2 (power-mix clock) for C (S3.1). Its R12
    probe freeze `4868d8d6942` (13:01:40) measures the clock at intensity knots 0, .5, 1 and 4, on one card and with
    all eight loaded.

### S7.2 perfwave9 P10: the drift is between runs, not between devices [M; chronology V]

* **Chronology.** Freeze `f13a1753f0a` at 13:03:11 (origin 13:03:16). First launch pool 21:02:51.2Z, which is
  13:03:42-44 PST. Pass. It ran after busyrate9's R11 finished, so the two did not overlap.

| runs | outside sum of floors | median / p90 gap (pp) | flips among both-resolved |
|---|---:|---:|---:|
| A vs R2 (same GPU, 32 min apart) | 95/378 (25.1%) | .914 / 5.026 | 6/255 |
| A vs R (other GPU) | 107/378 (28.3%) | 1.056 / 5.466 | 6/242 |
| R vs R2 (other GPU, 13 min apart) | 100/378 | 1.015 / 7.771 | 1/240 |

* **Reading.** Pinning a pair to one GPU barely helps. Most of the excess is drift between runs, concentrated in the
  high-ratio comparisons (GSU 32/89 on the same GPU; SU/USO 3/51). The median relative drift is about .75%.
* **For phase 10 [D].** Every floor gets a between-run term, estimated from a replicated hash subset inside each run.
  An effect below about 3% counts as resolved only if it is resolved in two runs. A device term is neither required
  nor excluded.

### S7.3 Predicted gains are not an enablement rule (perfwave9 P9, review-10 R11) [M, R]

* Count the negative raw ext prices, i.e. the predicted gains, and score them at the one-mirror floor:
  * GSU shipped: 12 calls, 5 wins, 5 losses, 2 unresolved;
  * Q/A: 46 calls, 7 wins, 39 losses;
  * W/A: 40 calls, 6 wins, 34 losses;
  * W/Q: no gain is ever predicted, yet 7 are measured.
* So the model's good sign accuracy comes from the losses. Its predicted gains are about a coin flip for GSU and
  mostly wrong for SK. That is the most important limitation for the north star: today the graph can say which edits
  hurt and by about how much, but it cannot pick the incumbents an edit would help.

### S7.4 handoff9: the grouped-cache test was broken [R]

* On MI300X, the grouped cache test fails on E1g in every host series, because the fresh descriptor has no size
  hints. The earlier 8/8 discrimination was spurious. The reused-descriptor calls succeed, and no library change is
  implicated.
* handoff9's plan is a test-only fix on new `-r9` refs, with the old refs untouched and no force push. That is
  inside D3. My S2 (13:03:11) asks for three things before publication: a diff stat that shows only test paths,
  discrimination re-established on the parent, and the 8/8 claim withdrawn in the graph record. On origin, all five
  `pt/handoff-*` refs are unchanged since 2026-12-16.

### S7.5 Smoke

* `ptgate smoke` on `pt/claude-steer-9` at `2aa81987576`: exit 0, 27 suites, 650 passed, 2 min 24 s (13:00-13:03 PST).

## 2026-12-17 13:33 PST - S8: panel C, the held-out test of D4 [V, M, R]

### S8.1 Chronology and sets (all from commits, reflog and run stamps) [V]

| step | commit | on origin (PST) | content |
|---|---|---|---|
| C frame | `c278defccdd` | 12:49:27 | 512 = 4 x 128, plan SHA-256 `5119dbe8...` (S6.4: 0 hits in my token scan) |
| perfwave9 C prices, jobs, replica rule | `7280c1d7e95` | 13:11:00 | jobs = prices = plan IDs (512/512, my check); my replica re-derivation = their 52 |
| blind gates | `50ee0fae9f2` | 13:12:40 | 512/512 pass, 3,474 arm checks; no PAIR/SLOT lines, no finish times |
| busyrate9 F0/F1/F2 forecast | `1d39f7aea2a` | 13:22:11 | `held-c.json` SHA-256 `6e16c1e3...`; rows = plan IDs exactly (my check); primary F2-F0 on strict ST |
| release | `8f992552be3` | 13:23:36 | receipt binds revision, SHA, exact 512, first observation 13:22:29 |
| worker-only amendment | `58f70794b42` | 13:25:11 | first controller died on a TypeError before locks or GPU use; C prices, jobs, plan, freeze and commitment byte-identical (my diff) |
| first C launch | (run `c-C.json`) | 13:25:33-35 | pool 21:24:41.864Z + 51.2-53.2 s; after every row above |
| C labels published | `747badb1544` | 13:30:58 | 3,230 first-pass comparisons, 359 same-session repeats kept separate |

busyrate9's scorer `f0abe3124df` was pushed at 13:28:32, before the labels. It does not touch the forecast (empty diff).
Pass on every row.

### S8.2 Results [M; my join reproduces both headline sets exactly]

* **perfwave9 ext vs zero (P15).** GSU ext .2315 vs zero .5976 (strict .2357 vs .5992). 512/512 resolved, 503/512 sign
  hits, but always-slower gets 509. The 8 predicted gains produced 1 win and 7 losses. WGM rescued 0/263 losses. The
  magnitude result transfers to a fresh, shifted panel; the sign rule does not.
* **busyrate9 primary (R18, frozen).** F2 - F0 in median absolute log error on strict GSU:
  **-.02665 [-.07078, +.00617]**, seed 9315, 10,000 paired plan-order draws. **Not met**, because the upper bound is
  above 0. My bootstrap reproduces review-10's interval to five digits.
* **Secondaries, as pre-registered.** F1 - F0 +.06315 [.01785, .09363], so F1 is worse. F2 - F1 -.08980
  [-.11283, -.06230]. F2 gets 500/512 signs vs 509 for always-slower, and all 9 of its predicted gains were losses.

### S8.3 Where the reduction-service edit helped and where it hurt (pre-registered secondary cells; exploratory reading) [M, H]

| cell (n = 128 each) | measured median | median abs log error F0 / F1 / F2 | signed median ln(pred/meas), F0 / F1 / F2 |
|---|---:|---|---|
| GA2, forced split (g=1) | +83.2% | .160 / .087 / .077 | -.160 / +.004 / -.013 |
| GA2, natural split removed (g>1) | +123.7% | .483 / .380 / .156 | +.483 / +.380 / +.156 |
| GA3, forced split (g=1) | +44.5% | .170 / .240 / .238 | +.144 / -.240 / -.238 |
| GA3, natural split removed (g>1) | +82.5% | .186 / .404 / .363 | +.080 / +.404 / +.363 |

* **GA2.** The GA2 path was built from attribution: the R11 event split and the R10/R17 probes. It roughly halves
  the error with F1 on forced splits, and F2 cuts it by two-thirds on natural splits. The signs are what D4
  predicted: F0 underprices the GA2 split arm, and F1/F2 remove most of that bias.
* **GA3.** The GA3 path came from codegen structure alone, with no measured event split. It flips F0's mild
  overcharge into a large undercharge, so the new GA3 price removes too much reduction cost. That cancels the
  GA2 gain in the pooled primary.
* **Lesson [D].** "Attribution first" (D4) held where it was followed and failed where it was skipped. These are
  secondary cells of a failed primary, so nothing here is promoted. Phase 10 has to confirm GA2 on fresh kernels,
  with GA3 reverted to the native proxy until a GA3 tail is attributed directly.

### S8.4 Noise inside the session [M]

The 52-kernel same-session repeat put 53/359 pairs (14.8%) outside the summed floors. Median relative drift is .52%,
p90 1.88%. That is half the between-run rate (25%, S7.2) but still above 10%, so the floor change in S7.2 stands.

### S8.5 Decision D5: one confirmatory test of the GA2 reading on fresh kernels, with the model unchanged [D]

The C primary failed. Its GA2 cells, a pre-registered secondary, suggest a hypothesis: the frozen F2 beats F0 on GA2
incumbents. A subgroup of a failed primary proves nothing, but fresh kernels can test it. GPUs are idle until 19:00,
and the remaining GA2 kernels would be spent on this same question in phase 10 anyway, so I run it now:

1. **Panel D, frame (perfwave9, CPU only).** GA2 incumbents only, two cells (natural g=1 and g>1), up to 128 each,
   drawn by C's rule. C's seeded order, eligibility, caps and alias closure stay the same, and A, B, C, the queue
   build, waves 1-3, split8 and every earlier exposure are excluded on all four axes. No replacement after
   registration. Freeze prices, jobs and blind gates as for C.
2. **Forecast (busyrate9).** The F0/F1/F2 code and constants frozen at `1d39f7aea2a`, applied to D's rows
   **unchanged**: no edit after seeing C, and the GA3 path does not arise because D has no GA3 rows.
   Freeze before release.
3. **Primary.** F2 - F0 in median absolute log error on strict GSU, all valid D bodies, 10,000 paired draws with a
   new seed fixed in the forecast. Pass if the 95% upper bound is below 0. Secondaries: F1 - F0, each cell, ext vs
   zero, and signs against always-slower.
4. **Reporting.** D is a confirmatory test of a hypothesis that came from C. The C primary stays failed and is
   reported first. If D passes, the claim is limited to GA2 magnitude, and enablement still fails S7.3. If D fails,
   the C cells were noise or overfit.
5. **Timetable.** D frame by 14:15, forecast by 15:15, timing by 15:45. If any step slips past 16:30, D stays
   untimed and becomes phase 10's first held-out. DONE by 19:00 in either case.

## 2026-12-17 13:52 PST - S8.6: panel D, the D5 confirmation of the GA2 reading [V, M, R]

### Chronology and sets [V]

| step | commit | on origin (PST) | check |
|---|---|---|---|
| D frame | `a7115e3d818` | 13:37:14 | 186 GA2 (105 g=1, 81 g>1), every compatible kernel left; 0 new typed macros; my scan of 558 tokens over pre-D trees found 0 hits; problems disjoint from C and A/B |
| D prices, jobs, replica rule | `b2bc00a049a` | 13:41:31 | jobs = prices = plan (186/186); my replica re-derivation (first ceil(n/10) per cell) equals their 20 |
| blind gates | `f3c9ea955e3` | 13:42:54 | 186/186, 1,272 arms; no PAIR/SLOT, no finish times |
| busyrate9 D forecast | `597d43f9400` | 13:45:07 | rows = D exactly; constants, profiles, native/ext/rate/stock bindings, graph hash identical to the C forecast `1d39f7aea2a`; all 15 price sources same hash; `forecast_d.py` calls `forecast_c.endpoint` and refuses changed sources; seed 9327 |
| release | `1f30bd53335` | 13:46:19 | binds revision, SHA `76cafca3...`, predictor commit, unchanged sources |
| first D launch | (run `d-D.json`) | 13:46:48.7-50.7 | pool 21:45:57.536Z + 51.2-53.2 s; after the release |
| labels | `ad88035f208` | 13:51:52 | 1,428 primary pairs; replicas separate |

busyrate9's mid-run commit `a68ecd3375d` leaves the D forecast byte-identical (empty diff). Pass on every row.

### Result [M; my join and bootstrap reproduce review-10 R19 (`eba8d364422`) and perfwave9 P18 to five digits]

| strict GSU, median abs log error | bodies | F0 | F1 | F2 | ext | zero |
|---|---:|---:|---:|---:|---:|---:|
| all (primary) | 186 | .2995 | .2934 | .1801 | .3271 | .7690 |
| natural g=1 (forced split) | 105 | .1585 | .1303 | .1242 | .1688 | .6530 |
| natural g>1 (split removed) | 81 | .5318 | .4606 | .1961 | .5906 | .8116 |

* **Primary F2 - F0: -.11942 [-.19160, -.02926]. Passed.** Median error falls 40%, from .300 to .180.
* **Secondaries.** F1 - F0 -.00616 [-.06972, +.07496], not significant. F2 - F1 -.11326 [-.14754, -.07426].
* **Signs.** All 186 resolved cases are slower. F2's two predicted gains were both losses. WGM rescued 0/77. No
  enablement.
* **Same-session repeats.** 10/144 pairs fall outside the summed floors (review-10).

### Reading [D]

* **What is now validated.** The F2 combination is a validated magnitude edge for **GA2 incumbents** on MI300X:
  - the R17 helper service;
  - the R10 write floor on the main epilogue;
  - the R15 pressure-dependent clock.
  The evidence is one confirmatory held-out panel (D) after a hypothesis-generating one (C). The limits are firm:
  - GA2 only, and only on geometries already represented (D had 0 new typed macros);
  - magnitude only, with no sign or enablement claim;
  - F1 alone did not confirm, and F2's gain is conditional on F1's reduction model (busyrate9 R21), so neither
    component is validated on its own.
* **GA3.** The C GA3 path stays a measured negative.
* **Summary of the two tests.** C failed its primary; D passed its own. The results are never pooled.

## 2026-12-17 13:56 PST - S9: phase-10 proposal [D; H marked]

Carried over unchanged:
- incumbent kernels only: no retuning, no substitution, no selection;
- Origami is only the performance backend: delta = Origami(after) - Origami(before) on the same kernel;
- structural edges fixed;
- freeze before timing;
- held-out panels disjoint on UID, symbol, body and problem;
- launch identity from the serialized launch.

### S9.1 What phase 9 settled (all held-out unless marked)

| question | answer | evidence |
|---|---|---|
| Does the graph size DP GSU edits on fresh MI300X incumbents? | yes, about 2.3-3x better than zero: A/B .197 vs .618; C .232 vs .598; D .327 vs .769; robust to typed-macro clustering (-.421 [-.464, -.381]) | perfwave9 P4, P13, P15, P18 |
| Can it pick the incumbents an edit helps? | no: always-slower ties or beats it on every panel. Predicted gains: A/B GSU 5 wins of 12, C 1 of 8, D 0 of 3; SK Q/A 7 of 46 | P9, P15, P18, review-10 R11 |
| Split-K reduction service (D4) | C primary failed (F2-F0 -.027 [-.071, +.006]); the confirmatory GA2 panel D passed (-.119 [-.192, -.029]) | busyrate9 R18-R23, S8, S8.6 |
| GA3 inline reduction priced from structure | measured negative: C's GA3 cells error .17/.19 to .24/.40 | S8.3 |
| Busy-rate clock alone | small: B -.011 [-.033, -.001] | busyrate9 R7 |
| Clock under the power cap (calibration) | full-fill mixed MFMA + stream 1.22 GHz vs 1.86 MFMA-only; falls with memory pressure (1.29 to 1.08 GHz); neighbour load < 1% | R10, R15 |
| SU0/USO on MI300X | cheap: median .67%, p90 1.9% (410 packets); small resolved effects replicate 7/16 | P4, P8 |
| SK and stealing on incumbents; WGM repair | measured negatives: SK +7.5% median; WGM rescued 0/553, 0/263, 0/77 | P6, P4, P15, P18 |
| Is the mirror floor a between-run bound? | no: outside the summed floors 25% on the same GPU, 28% across GPUs, 15% (C) and 7% (D) within a session | P8, P10, C/D repeats |
| gfx1201 strict USO1 | model ties zero by identity; the max(L2, lower) composition hides the change on 113/206 | gfx1201-9 |

### S9.2 Next mechanism

1. **GA3 inline reduction, attribution first.** C showed what happens when this step is skipped. busyrate9 starts
   the calibration now (S5):
   * a synthetic probe of the partial write, atomic election, elected-WG read of g partials, add and D write, at
     g = 2/4/8 and panel sizes, with stamps for each stage;
   * plausibility checked only against exposed GA3 rows.
   * **Graph edit:** replace the price of the `GlobalAccumulation=3 -> reduction -> TIME` component with the
     probe-based cost; the structural edge is unchanged.
   * **Prediction:** Origami(after) - Origami(before) per incumbent, frozen before timing.
   * **Held-out:** perfwave9's panel E (fresh GA3, cells: forced split and natural g = 2, 4, 8 removed; registered
     now, embargoed).
   * **Primary:** the new GA3 price vs F0's tree proxy, difference of median absolute log error, 10,000 paired body
     draws, pass if the upper bound < 0.
   * **Amended 14:30 by D6 (S10.1).**
     * The synthetic probe has run (R29). Its handoff grows with g, but its absolute cost exceeds the whole
       measured split GEMM in 337 of 668 exposed bodies (R30a), so it is not a price source.
     * The exposed split curves (P21) show F0 erring in opposite directions in the two regimes at g = 2-4, and
       overpricing the 8-way split in both. Once F2 replaces the native tree proxy, the implied shortfall is
       positive and grows with g (R30d, post hoc).
     * So the first phase-10 step is an event split of the **real** incumbent at g = 1/2/4/8 on exposed bodies:
       thread trace if it decodes, otherwise a bitwise-checked, measurement-only instrumented copy.
     * Only after that comes a GA3 price, frozen before E is released.
2. **Decompose F2 for GA2.** Add the missing arm: the pressure clock on native reduction, as R21 notes. Then the
   clock and service effects can each be tested on fresh GA2 kernels. The GA2 pool is exhausted under C's caps
   (P17), so the next GA2 panel needs new strata: batch > 1, dimensions above 65,536, or another MI300X library
   release.
3. **SK partial fixup, the third accumulation path.** Exploratory r = +.089 on GA3 g>1 to SK split (S6.2). Attribute
   it the same way before pricing it.

### S9.3 Measurement protocol

* Every floor gets a between-run term, estimated from a replicated hash subset in the same session. C and D already
  did this with 52 and 20 kernels.
* An effect below 3% counts as resolved only if it is resolved in two runs.
* Primaries stay one-pass, and replicas are never pooled.
* Report predicted-gain precision next to sign accuracy in every score.

### S9.4 Enablement gate (new)

A feature is enabled on an incumbent only if both hold:
* its predicted gain exceeds two between-run floors;
* the pattern's predicted-gain precision on a held-out panel is at least .8 over at least 20 calls.
Otherwise the graph publishes the rank and the measured cost, and leaves the edit off.
* No phase-9 edit passes this gate.
* The one cost-only enablement the evidence supports is strict-USO determinism on MI300X, whose cost is measured and
  small. On gfx1201 the same edit costs 1.31% median and 8.55% p90, with 45 resolved losses, so it stays off there
  unless cost is accepted explicitly.

### S9.5 Next coverage wave

* **MI300X.** Spend fresh kernels only on frozen tests. perfwave9's D exclusion history already holds 11,677 UIDs and
  6,342 problems. Of the 20,505 scoped release records, 9,323 are exposed. GA2 is exhausted under C's caps; GA3 still
  has thousands of candidate bodies. Uncovered strata, in order:
  - GA3 at g = 4/8 (panel E);
  - batch > 1;
  - non-static kernels (75);
  - incumbents that already use Stream-K;
  - dimensions above 65,536.
* **gfx950.** Use an allowed MI355X pool from the untracked compute inventory, never the retired cluster. Transfer
  test of the GSU edge and of GA2 F2, with every constant re-probed on gfx950 (helper service, write floor, pressure
  clock under its own power cap; cap, clocks and SKU recorded) and no GEMM labels. Use a fresh gfx950 incumbent
  panel. Its counter work uses rocprofv3 on that pool only.
* **gfx1201.** One graph edit: change the composition so that lower-level service is not hidden by max(L2, lower).
  Constants stay unchanged. Freeze on fresh bodies disjoint from the 1,300 axis and 264 gfx1201-9 registrations;
  the 96,096-entry library leaves plenty.

### S9.6 gfx1260 path

* **Facts [V].**
  - No gfx1260 in `shared/origami/include/origami/hardware.hpp` (gfx1250 is present, WGP-based, with 6/8-XCD rows).
  - No gfx1260 logic directory (gfx1250 and gfx1250-strict exist).
  - TensileLite uses ISA (12,6,0) only in TDM unit tests with gfx1250 capabilities
    (`projects/hipblaslt/tensilelite/tensilelite/Tests/unit/test_TDMFuse.py:992`, `test_TDMStoreInst.py:2858,2904`).
  - No gfx1250 or gfx1260 hardware is available (notes/compute.md).
* **Steps.**
  1. **CPU structural closure** (graph-core section 11 step 2). Run the feature-enable checks against code generated
     for ISA (12,6,0) with gfx1250 capabilities. Fail closed where stagger clamps, split strides, WGM order, USO
     obstacles or the GSU accumulation paths (GA2 helper, GA3 synchronizer) differ.
  2. **Arch row from public constants only,** for graph-v2.json and an Origami hardware entry.
  3. **Carry only mechanisms that passed a held-out test:**
     - the GSU sizing edge (A/B, C, D);
     - GA2 F2, with constants re-probed per arch;
     - GA3 only after panel E passes.
     The gfx1201 terms have not passed (zero ties) and do not transfer yet.
  4. **Both halves are needed.** gfx1260 is WGP-based with XCDs, so it needs the WGP residency and composition fixes
     tested on gfx1201, and the reduction and power terms tested on MI300X and gfx950.
  5. **Until hardware exists,** freeze rank-only predictions (no magnitudes) for gfx1250-family incumbents, to be
     scored when gfx1260 hardware arrives. No enablement until the S9.4 gate passes there.

### S9.7 Launch order for phase 10 (added 14:34 after D6) [D]

Each round is one freeze. The GPU is not the constraint: the pool was idle 87.5% of phase 9.

1. **Round 1, exposed bodies only, no held-out labels. These run in parallel.**
   * **GA3 attribution (D6).**
     * Instruments:
       * stochastic PC sampling, which works and maps to code regions (P23.1);
       * thread trace, once the trace decoder is installed;
       * the bitwise-checked instrumented copy, for wall-time stage costs.
     * Then an event split of the real GA3 kernel at g = 1/2/4/8 on P20's common-support bodies (116
       natural-one, 412 natural-split).
     * The event split separates the main loop from the reduction, so one measurement tests both the main kernel's
       split model (K per part, grid = tiles × parts) and the GA3 term.
   * **F2 decomposition for GA2.** Add the pressure clock on native reduction as its own arm.
   * **Between-run floor term,** from a replicated hash subset in every timed session.
   * **CPU tracks:** gfx1260 structural closure (S9.6 step 1); the gfx1201 composition edit, frozen on fresh
     bodies.
2. **Round 2, a frozen test.**
   * One nested forecast, F0 ⊂ F1 ⊂ F2 ⊂ F2+GA3, frozen and pushed.
   * Then E's release receipt, then E's timing, then labels.
   * The primary is as in S9.2. The S9.4 enablement gate is reported for every cell.
3. **Round 3, only if round 2 passes.**
   * A fresh GA2 panel from new strata (batch > 1, dimensions above 65,536).
   * A gfx950 transfer on an allowed MI355X pool, never the retired cluster.
4. **Carried over unchanged:**
   * no retuning, substitution or selection;
   * structural edges fixed;
   * Origami deltas on the same incumbent;
   * reviewers post label summaries only to the measuring session and to steering.

## 2026-12-17 14:00 PST - S10: new base, panel E reserved, GA3 calibration on the idle pool [V, D]

* **Orchestrator entry in my ORCHESTRATOR.md, labelled 14:05 PST.**
  * graphfix9, gfx1201-9 and handoff9 are merged into origin/polymorphic-tensile `c9f2eda0f4e`.
  * GA3 calibration is to start on the idle pool now, on calibration panels only.
  * The phase-10 proposal goes in these notes; S9 is it.
* **My branch.**
  * I merged `c9f2eda0f4e` with a merge commit (`54e400026d0`), not a rebase.
  * `orchestration/ledger/ledger.jsonl` was resolved as the union of both sides: 101 lines, none of the 38 merge-base
    lines lost.
  * `ptgate smoke` passed: exit 0, 28 suites, 667 tests, 1 min 48 s.
  * Pushed fast-forward.
  * I relayed the same merge rule (merge, ledger union, smoke, fast-forward push) to perfwave9, busyrate9 and
    review-10 in S5.1 at 13:58. review-10 has merged (`940c5c6b5be`).
* **Panel E, perfwave9 `2301a8476b9` (phase-10 held-out for the GA3 price) [V].**
  * 506 GA3 incumbents, of which 63 are on new typed macros: g=8 to 1: 122; g=4 to 1: 128; g=2 to 1: 128; g=1 to 2: 128.
  * The g=8 cell runs out at 122 because of problem collisions.
  * My scan of 1,518 identity tokens found 0 hits over every pre-E tree (perfwave9 parent, busyrate9, review-10,
    steer-9 tips), and E's problems are disjoint from C and D. The positive control hits `e-plan.json`.
  * It is registration only, with no pricing or launch entry point. It stays embargoed until phase 10.
* **GA3 calibration now (S5, S5.1).**
  * busyrate9 runs a synthetic GA3 probe with stage stamps for the partial write, atomic elect, the elected WG's reads
    of g partials, the add and the D write, at g = 2/4/8.
  * perfwave9 may run a split-count sweep on exposed A/B/C GA3 incumbents as a plausibility check.
  * Both are calibration only and stop timing at 17:30. They never touch E, and no constant comes from GEMM labels.

## 2026-12-17 14:30 PST - S10.1: GA3 calibration on the pool, checked [V, M, D]

### Chronology and panel E hygiene [V]

Pool stamps are converted at +51.2 and +53.4 s. I measured the offset at 51.6-51.8 s at 14:20 and 14:25. perfwave9's
bracket at 14:23:52 gave 53.3 s. Every conclusion below holds across that range.

| run | freeze on origin (PST) | first device start, pool UTC, then PST | kind | outcome |
|---|---|---|---|---|
| busyrate9 GA3 probe, attempt 1 | `6c87faa0066` 14:08:35 | 22:08:42.55, 14:09:33.8-35.9 | synthetic, timed | rejected in full, nothing used (R27) |
| busyrate9 attempt 2 | `7ec64290514` 14:13:13 | 22:13:20.30, 14:14:11.5-13.7 | synthetic, timed | rejected in full, nothing used (R28) |
| busyrate9 attempt 3, under R28's retry contract | `df57bc8fcea` 14:17:46 | 22:17:53.93, 14:18:45.1-47.3 | synthetic, timed | 8/8 workers and 32/32 captures rc 0 (R29) |
| perfwave9 P20 first admission | `6126bfe0f44` 14:16:29 | 22:16:30.92, 14:17:22.1-24.3 | untimed gates | 188 status-3 refusals; superseded |
| perfwave9 P20 re-admission | `af93c27d95e` 14:21:59 | 22:21:17.00, 14:22:08.2-10.4 | untimed gates | 3,454 arms, 13,816 checks pass |
| perfwave9 P20 timing | `380f41c9e88` 14:23:44 | 22:23:04.67, 14:23:55.9-58.1 | timed, exposed | 3,411 pairs, 47 batches, 8 zero exits (P21, `d1497e1ee7d`) |

* Attempt 3 starts after its freeze even with no clock correction (22:17:53.93 against 22:17:46).
* perfwave9's first admission pass ended at 22:17:45.88 on the pool clock, 8.1 s before attempt 3 started, so the
  two did not overlap. My sampler's 14:18:24 busy set (GPUs 0,1,2,4,5,6,7) was that gate pass.
* **Panel E untouched.** None of E's 2,024 identity tokens (id, uid, body and symbol of the 506 rows in
  `2301a8476b9:graph/perfwave9/e-plan.json`) appear in:
  * busyrate9's `inline.json` or `inlineaudit.json` at `df57bc8fcea`, or its run ledger;
  * perfwave9's `inline-plan.json`, `inline-jobs.json` or `inline-prices.json` at `6126bfe0f44`.
  * Positive control: the same scan finds C's 256 GA3 kernels in all four plan files, by id and uid (by symbol as
    well in the jobs file). D, which is GA2 only, gives 0, as expected.
  * `inline-plan.json` lists its exposures as dp-A, dp-B and c-C only: 477 A, 150 B and 256 C bodies, 883 in all.
* P20's first timed batch came 12-14 s after its freeze reached origin. perfwave9 puts it at 14:23:57.983 with its own
  offset of 53.315 s, and review-10 R26 at 14:23:56.169. Both lie inside my range.
* review-10 independently replayed attempt 3 (R25, `f5090238f90`): all 3,532 event rows, and a first timed start of
  14:18:46.361 after correction. It also reproduced the logical workspace predicate behind P20's refusals (R25) and
  both of P21's common-support curves (R26, `946bb792826`).

### busyrate9 R29: what GA3's inline reduction costs in a synthetic probe [M]

Medians over the 883 exposed bodies, in µs. W writes the partial only; E adds the election; F adds the elected
work-group's read of g partials, the add and the D store. P is F1's proxy price and M is the measured value.
`6440ea1e7bd:graph/edits/codex-busyrate9-inline-measured.json:measured_delta`.

| path | E−W P / M | F−E P / M | F−W P / M | F−W Spearman |
|---|---|---|---|---:|
| fixed g = 2 (the incumbent's designated reducer) | 1.02 / 9.37 | .78 / 17.12 | 1.47 / 25.65 | .982 |
| elected g = 2 (counterfactual) | 1.02 / 5.52 | 1.24 / 16.60 | 2.29 / 22.33 | .985 |
| elected g = 4 | 1.02 / 14.90 | 2.10 / 21.64 | 3.13 / 36.31 | .965 |
| elected g = 8 | 1.02 / 35.02 | 3.87 / 28.61 | 4.89 / 64.83 | .943 |

* F1's proxy gets the ordering within each g right (Spearman .94-.98). It gets the cost wrong by 10-17x.
* The handoff part, E−W, grows with g: 5.5, 14.9 and 35.0 µs at 2, 4 and 8. A constant sync price cannot follow
  that.
* At g = 2, an election would be 3.4 µs cheaper than the incumbent's designated reducer. This is a probe
  observation, not a proposal to change the incumbent.
* busyrate9 and review-10 both state the limit: E−W is handoff plus coherency plus lost overlap in a scalar probe.
  It is not the shipped instruction sequence and not a portable GEMM price.
* **The absolute costs do not transfer (busyrate9 R30a, `0817fd8a25b`, post hoc).** busyrate9 applied R29 to the
  original exposed strict edits (668 count-matched bodies). The synthetic increment is larger than the **entire**
  measured split GEMM in 337 of 668 cases (190/365 A, 73/120 B, 74/183 C), 335 of them at fixed g = 2. On C, the
  F1 shortfall implied by the measurements has a median of 8.37 µs. The synthetic F−W minus F1 is 36.40 µs. They
  agree within a factor of two in only 30 of 183 bodies.
* So the scalar probe shows that the handoff grows with g. It does not give a price, because the shipped kernel
  overlaps or shortens what the probe serializes.

### perfwave9 P21: exposed GA3 split-count curves (diagnostic, not a test) [M]

`d1497e1ee7d`. These are the 883 exposed bodies, with USO1 strict, the same incumbent and only GlobalSplitU forced.
The table gives the cost relative to one part as a group median on common support, with + meaning slower. Error is
the median absolute log error of F0, and of zero for comparison.

| natural g | target g | bodies | measured | F0 | F0 / zero error |
|---|---:|---:|---:|---:|---|
| 1 | 2 | 116 | +36.8% | +40.5% | .078 / .313 |
| 1 | 4 | 116 | +99.0% | +158.1% | .233 / .688 |
| 1 | 8 | 116 | +185.8% | +584.1% | .846 / 1.050 |
| >1 | 2 | 412 | −31.1% | −39.4% | .127 / .372 |
| >1 | 4 | 412 | −31.1% | −35.9% | .104 / .382 |
| >1 | 8 | 412 | −20.9% | +5.0% | .308 / .374 |

* F0 beats zero in every cell, but how it errs depends on g and on the regime:
  * **g = 2-4: opposite directions.**
    * On natural-one bodies F0 overprices forcing a split: +40/+158% predicted against +37/+99% measured.
    * On natural-split bodies it over-promises the split's gain: −39/−36% predicted against −31/−31% measured.
  * **g = 8: overpriced in both regimes.**
    * Natural-one: +584% predicted, +186% measured.
    * Natural-split: F0 predicts a loss of +5%, but the split gains −21%.
  * F0 carries the native tree proxy for GA3's reduction. busyrate9 R30d (D6, below) works in F2's frame, which
    replaces that proxy. There the shortfall is positive and grows with g.
* The support changes with g: on all available bodies the natural-one medians are +77.9/+189.8/+185.8%. Only the
  fixed 116 show the true shape, so common-support curves are the ones to use.
* Accounting:
  * 3,411 physical pairs from 883 bodies;
  * 292 arms refused by the logical workspace predicate `4·M·N·g ≤ 128 MiB`
    (`ContractionTaskPredicates.hpp:WorkspaceCheck`);
  * 209 pre-launch abstentions (minimum K, or more parts than K iterations);
  * 208 aliases;
  * no fresh kernels.

### Decision D6: the GA3 mechanism for phase 10 (14:30, after R30a and P21) [D]

* **Attribute the GA3 split on the real incumbent before pricing it.**
  * The synthetic probe is retired as a price source. Its absolute cost exceeds the whole measured GEMM in half the
    bodies.
  * Post hoc, the probe's g-growth of the handoff is supported in direction only (busyrate9 R30d,
    `37a35413c1e`). R30d works in F2's frame, where the native tree proxy is replaced:
    * F2's implied shortfall has all-body medians of 5.4, 11.0 and 15.9 µs at g = 2, 4 and 8.
    * From g = 4 to 8 it grows by 17.0 µs on natural-one bodies and 5.1 µs on natural-split bodies.
    * That growth tracks the synthetic handoff growth (rho .66; both rise in 504 of 528 bodies), but the two agree
      within a factor of two in only 277 of 528.
    * So the shape is supported and the size is not.
  * The next step is an event split of the real kernel at g = 1/2/4/8 on exposed bodies: main loop, partial write,
    sync or election, reads and adds of partials, and D store. Then refit nothing until that split is known.
* **Instrument without editing the shipped code path.** At 14:31 I asked perfwave9 for a feasibility check (S6.1).
  The result is perfwave9 P23.1, `7ccc92c2d24`: untimed, on two exposed C bodies, one pool GPU, all locks free by
  14:45 [M].
  * **Stochastic PC sampling works on gfx942 with ROCm 7.2.0** (unit cycles, interval 8192).
    * Profiled gates matched unprofiled stdout byte for byte.
    * Sampled addresses map onto the incumbent's own code-object regions: main loop, synchronizer wait, reducer
      reads and adds, and the D epilogue.
    * The partial store and the atomic decrement were never sampled. They are rare, short instructions.
    * One run at the 256-cycle minimum interval exited 0 but wrote no results; reason unknown.
  * **What PC sampling does not give.** Sample counts are wave-time occupancy, not wall-time stage costs, and a
    wait region absorbs time that belongs to other stages. To turn this into an attribution, phase 10 needs a
    paired design across the g arms, with enough samples and frozen region definitions (`tools/perfwave9/regions.py`).
  * **Thread trace (ATT) does not start on the pool.** rocprofv3 stops with `rocprof-trace-decoder library path not
    found`. Using ATT needs that decoder installed, which is an environment change phase 10 has to request.
  * **Fallback for wall-time stage costs:** a measurement-only copy of the incumbent with timer reads at the same
    region boundaries, checked bitwise against the original and never shipped.
* **What the phase-10 term looks like.**
  * The form is F2 + GA3(g, shape): positive and growing with g, sized from the real kernel's event split on
    exposed bodies.
  * Because the main loop is one of the stages in that split, the same measurement also tests the main kernel's
    split model [H].
* **Then freeze and test on E.**
  * Freeze F0 ⊂ F1 ⊂ F2 ⊂ F2+GA3 before E is released.
  * E's cells cover both regimes: natural g = 2, 4 and 8 removed, and 1 forced to 2.
* **No promotion and no enablement from P20/P21.** They are exposed diagnostics (perfwave9 P21, review-10 R26).
* S9.2 item 1 is amended to match.
* **The R30b pin came after P20's medians had reached busyrate9 [V].**
  * In S6 at 14:24:27 I asked busyrate9 to commit its R29-to-P20 mapping before opening P20's labels. It
    committed `0817fd8a25b` at 14:27:13 (on origin 14:27:19) and states that it had not read the outcomes.
  * However, review-10's R26, with P20's common-support medians, was appended to busyrate9's ORCHESTRATOR.md at
    14:26:57, 16 s before that commit.
  * R30b is declared post-hoc plausibility, so this is a disclosure, not a breach. review-10 flagged the same
    caveat independently (R27, 14:29:55): it cannot tell when the medians were read, and the result stays post hoc.
  * **Process rule for phase 10.** A reviewer posts label summaries only to the measuring session and to steering,
    never to a peer forecaster whose pin is still open.

## 2026-12-17 14:55 PST - S11: phase-9 verdict and close [V, M, D]

### Verdict

**Mixed, and short of the north star.**

* **Validated.** Phase 9 validated two magnitude edges on fresh MI300X incumbents:
  * the GSU sizing edge, on three held-out panels;
  * the GA2 forecast F2 (reduction service plus pressure clock), on one confirmatory panel.
* **Not achieved.** It did not enable a single feature on an incumbent:
  * The "always slower" rule ties or beats the model's sign on every panel.
  * Most predicted gains turn out to be losses.
  * No edit passes the S9.4 gate.
* **Ruled out:**
  * Stream-K, work stealing and WGM repair on incumbents (measured negatives);
  * the structural GA3 price (held-out negative);
  * the synthetic GA3 price (does not transfer);
  * the gfx1201 edge (ties zero).
* **gfx1260.** A path is written down (S9.6, S9.7) and nothing is measured; no hardware exists.
* **Agreement.** The four sessions that measured or reviewed (perfwave9, busyrate9, review-10 and I) reach the
  same verdict independently. review-10 R29: "C failed. D confirmed GA2 magnitude on represented geometries only.
  No automatic enablement."

### Held-out scorecard [M; each replayed by me or by review-10, mostly both]

Median absolute log error; lower is better.

| claim | panel | result | verdict |
|---|---|---|---|
| GSU sizing edge (ext) vs zero | A/B 778, C 512, D 186 | .197 vs .618; .232 vs .598; .327 vs .769 | validated, magnitude only |
| sign of the GSU edit | A/B, C, D | always-slower ties or beats it (C 509 vs 503; D 186/186 slower) | not validated |
| predicted gains that won | A/B, C, D; SK | GSU 5/12, 1/8, 0/3; SK Q/A 7/46, W/A 6/40 | not an enablement signal |
| D4 reduction service, F2−F0, GA2+GA3 pooled | C 512 | −.027 [−.071, +.006] | failed |
| GA3 structural price | C GA3 256 | F0 .173, F1 .337, F2 .311 (P22) | negative |
| D5 GA2 confirmation, F2−F0 | D 186 | −.119 [−.192, −.029]; F1−F0 −.006 [−.070, +.075] | F2 passed, F1 alone not |
| busy-rate term | B 193 | −.011 [−.033, −.001] | passed narrowly, small |
| Stream-K queue / stealing | 778 | median +7.5% / +10.4% slower | measured negative |
| WGM repair | A/B, C, D | rescued 0/553, 0/263, 0/77 | measured negative |
| gfx1201 strict USO1 | 206 | ties zero; 0/47 signs | not validated |

### Calibration and diagnostics (exposed data; these are not tests) [M]

* **Clocks under the 750 W cap.** Mixed MFMA plus stream at full fill runs at 1.22 GHz, against 1.86 GHz MFMA-only.
  The clock falls with memory pressure, from 1.29 to 1.08 GHz.
* **GA2 split-arm gap.** +19.1 µs: +9.3 µs in the main kernel and +10.7 µs in the helper.
* **SU0/USO.** About free on MI300X: median .67%, p90 1.9%.
* **GA3.**
  * The synthetic handoff grows with g, but its cost exceeds the whole GEMM in 337 of 668 bodies.
  * On exposed split curves, F0 errs in opposite directions at g = 2-4 and overprices g = 8 in both regimes.
  * F2's shortfall grows with g; post hoc, it tracks the synthetic growth in shape but not in size.
* **Profiler access.** Stochastic PC sampling maps onto the GA3 code regions on gfx942. Thread trace lacks its decoder
  on the pool.
* **Floors.** The mirror floor is not a between-run bound. Outside the summed floors: 25-28% between runs, 15% (C)
  and 7% (D) within a session.

### Process [V]

* **Every timed run started after its freeze reached origin.** I checked this from the run stamps, with the pool
  clock converted, for:
  * A and B;
  * Stream-K;
  * replication R and the same-GPU audit R2;
  * all 14 of busyrate9's pool ledgers on its final tip, from `busyrate9-smoke` (12:13 push) to
    `busyrate9-inlineaudit`. Each one's first timed start comes 58-63 s after its freeze reached origin (shared
    reflog); the retry ledger's comes 110 s after. Even without the clock correction, every start is still 7-10 s
    after its freeze (the retry 59 s);
  * C (forecast, then release, then timing);
  * D (in the same order);
  * the GA3 synthetic attempts 1-3;
  * P20.
* **Every held-out panel was kernel-disjoint** (UID, symbol, body, problem): B, C, D, and E, which is registered
  only.
* **Panel E was never priced or launched.** review-10's final scan of every tip matched only E's registration.
* **Disclosures:**
  * R30b's post-hoc mapping was pinned 16 s after review-10's medians reached busyrate9.
  * busyrate9's aborted pull --rebase at 14:06 did no damage.
  * Earlier citation and wording fixes are in S6.5, S8.6 and the P21 correction in S10.1.
* **Pool use, 12:22-14:54.** 141 samples at 60 s gave an idle fraction of .893. All eight GPUs were busy together
  only .086 of the time. Short bursts are undersampled at 60 s.
  * The GPU was never the bottleneck: D's 1,572 pairs took 121 s.
  * The pace was set by the CPU-side protocol: registration, gates, peer forecast and release receipt.
  * Phase 10 should batch more tests per freeze rather than add GPU time (S9.7).

### All targets DONE, checked with my finalize replica [V]

| target | final tip on origin | contains_old_base | host_hits_in_history | base `c9f2eda0f4e` | smoke (its report) |
|---|---|---|---|---|---|
| graphfix9 | `d162528748` | no | 0 | merged into it | in base |
| gfx1201-9 | `4b64a2331be` | no | 0 | ancestor | in base |
| handoff9 | `8b77e09d88f` | no | 0 | ancestor | in base |
| busyrate9 | `8feabed87aa` | no | 0 | ancestor | 29 suites, 694 passed |
| perfwave9 | `16e99ecf382` | no | 0 | ancestor | 29 suites, 724 passed |
| review-10 | `b512e3524fe` | no | 0 | ancestor | 28 suites, 667 passed |

* busyrate9's handoff ref `pt/handoff-origami-mechanisms` is local only, at `8ab4e9170f8`. It is the origin tip
  plus 3 commits, so it can be pushed fast-forward later, and it is clean.

### Against my spec

* **Verify freezes and disjointness.** Done for every timed run and held-out panel; see Process.
* **Keep the pool busy.**
  * GPUs 0-6 were lent to busyrate9 (S3).
  * GA3 calibration and the profiler feasibility check ran on the idle pool when the orchestrator asked (S5,
    S5.1, S6.1).
  * The pool still stayed about 89% idle. Queued work was never waiting for GPUs.
* **Decide the next mechanism.**
  * D4: reduction service, attribution first. It was validated for GA2 and failed for structural GA3.
  * D5: one confirmatory GA2 test, which passed.
  * D6: attribute the real GA3 kernel before pricing it.
* **Keep the graph the deliverable.** Every measured edit has a graph record:
  * perfwave9: GA2 magnitude, GA3 negative, GA3 exposed, Stream-K and WGM negatives, SU/USO weights;
  * busyrate9: the inline measured, context and P20 records.
* **Phase-10 proposal.** S9, with S9.2 amended by D6 and S9.7 giving the launch order.
