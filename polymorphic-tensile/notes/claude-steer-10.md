# Claude steering, phase 10: GA3 on the real incumbent, panel E, gfx1201 composition (session claude-steer-10)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`. Tags: [V] verified from
commits, reflogs or files; [M] measured; [R] reported by a target and not yet replayed by me; [D] decision; [H]
hypothesis. Clock: the MI300X pool clock runs about 52.8 s behind the workstation (S0); pool stamps are converted
before any freeze-versus-launch comparison.

Targets: codex-ga3-10 (builder: GA3 attribution, F2 decomposition, E forecast), codex-eval10 (independent evaluator:
E gates and timing, S9.3/S9.4, Round 3 registration), codex-gfx1201-10 (workstation GPU: composition edit; gfx1260 CPU
closure), codex-review-11 (adversarial review).

## 2026-12-17 16:17 PST - S0: starting state

* **Base [V].** All five phase-10 branches start from origin/polymorphic-tensile `117f0c31d76` (phase-10 specs on top
  of the merged phase-9 tips).
* **Targets at 16:17-16:20 [R; tips V].**
  * ga3-10 `eb724354855`: BUILD. Adds the pressure-only arm Fp for GA2 (post hoc on C and D: Fp beats F0 mainly on
    split removal; F2 beyond Fp gives C −.070 [−.102, −.049], D −.026 [−.057, +.009]; predicted-gain precision 0/3,
    0/5 for Fp and 0/2, 0/2 for F2, so no enablement). Bound all 2,112 exposed P20 launches: 528 bodies (116
    natural-one, 412 natural-split) × g = 1/2/4/8. ATT decoder absent.
  * eval10 `76482539b31`: BUILD. E1 contract (S → T at strict USO1, 506 incumbents, primary F2+GA3 vs F0, seed 10030,
    52 hash replicas, S9.3 floor rule, S9.4 gate); E2 CPU launch proof (1,012 packets). First blind GPU attempt
    discarded in full (two non-idle checks, no timing), all-device barrier added.
  * gfx1201-10 `43941be1dd5`: BUILD. Registered 264 fresh bodies (240 active, 24 controls, 83 strata) and 92
    replicas; the composition edit is `L_mem = L2 + max(MALL, DRAM)` instead of `max(L2, MALL, DRAM)`, opt-in and
    gated to static single-part gfx1201 (`shared/origami/src/origami/gemm.cpp:memory_latency_impl`,
    `shared/origami/src/origami/gemm_extensions.cpp:estimate_with_serial_l2`). One edit, no new constants.
  * review-11 `81afc359220`: RESEARCH, origin watcher started.
* **E embargo scan [V], 16:20.** `tools/review9_embargo.py` on ga3-10, gfx1201-10 and review-11 tips: only E's
  registration (`2301a8476b9:graph/perfwave9/e-plan.json`) matches. On eval10 the extra matches are
  `graph/eval10/e-jobs.json` and `graph/eval10/e-packets.tsv`: CPU packets (case, arm, natural, gsu, post, workspace
  bytes, groups, width, symbol digest, image hex), no prices or durations. Expected for the evaluator.
* **Pool [M], 16:18 PST.** All 8 MI300X GPUs at 0% use, all 8 pool locks free. Pool clock 52.8 s behind the
  workstation (midpoint method, RTT 0.5 s), in line with phase 9's 51.5-53.4 s. `tools/steer10/pool_sampler.sh`
  (copied from steer9) samples per-GPU use and KFD ownership every 60 s until 22:30 PST into
  `~/pt-data/claude-steer-10/pool-use.jsonl` (untracked); `tools/steer10/pool_idle.py` gives the time-weighted idle
  fraction.
* **Workstation [M], 16:21 PST.** Local GPU lock free; no kernel-launching process.

## 2026-12-17 16:22 PST - S1: first steering round [D]

Each target received a dated entry in its `sessions/<name>/ORCHESTRATOR.md` (16:22:26-16:23:00 PST).

* **D1, pool allocation for Round 1.** eval10 finishes its blind untimed E gate pass; then GPUs 0-5 go to ga3-10's
  real-kernel GA3 attribution on exposed P20 bodies until 17:45 PST and 6-7 to eval10 (S9.3/S9.4 harness dry run on
  exposed bodies only). From ga3-10's E freeze on, all eight go to eval10 for E timing.
* **Order and sizing of the GA3 term (ga3-10).**
  * Attribution contract frozen and pushed before profiling (regions, paired design across g, sample counts, bitwise
    check of the measurement-only copy).
  * Attribution record on origin before any E price is computed; E is priced once, from the pushed term, as the freeze.
  * The term's form follows the stage that the event split shows growing with g; its constants come from stage-level
    measurements or specs, not from a regression of P20/P21 total latency ratios. If the shortfall is in the split
    main loop, that is priced instead; still one term.
  * If attribution is inconclusive at 17:40, freeze what it supports; if nothing is justified, F2+GA3 := F2, stated.
  * ATT decoder install not approved this phase (a machine change on a shared node).
* **D2, Round 3 preparation (decision on timing deferred until Round 2 settles).**
  * eval10 registers, CPU only, a fresh MI300X GA2 panel from the uncovered strata (batch > 1 and/or
    max(M, N, K) > 65,536), disjoint from the prior 11,677 UIDs / 6,342 problems and from E, cells as in D.
  * ga3-10 freezes its F0/Fp/F1/F2 forecast for it in the same push as E, so no forecast of its own is open when E's
    labels come out (R28/S6). This batches two tests into one freeze (S9.7: the CPU-side protocol, not the GPU, set
    phase 9's pace).
  * gfx950 transfer deferred to phase 11: every constant must be re-probed under gfx950's own power cap and the
    allowed MI355X pool is a Slurm queue; neither fits before 22:00.
  * Why GA2 new strata: review-10 R29 limits D's GA2 confirmation to "represented geometries only". A frozen F2 tested on
    batch > 1 and dims > 65,536 addresses exactly that limit, with F2's code unchanged.
* **gfx1201-10.** Composition edit accepted as Track 1's one edit. Freeze stock, serial-L2 and zero predictions with
  one primary (serial-L2 vs zero, difference of median |log| error, 10,000 paired draws, pass iff upper < 0; stock tied
  zero in phase 9) by 17:00, untimed gates now, SU-off and USO cells timed by 18:30.
* **review-11 priorities.** E embargo on every publish (eval10's packet files whitelisted after content check);
  attribution-before-price order on ga3-10; freeze → receipt → first E launch; R28/S6; S9.3/S9.4 code and primary
  replay; gfx1201 draw disjointness and freeze; Round 3 disjointness.
* **Deadlines (PST).** ga3-10: contract 16:50, profiling 17:40, term 18:05, E (+R3) freeze 18:25. eval10: R3
  registration 17:50, E timed and scored by 19:30. gfx1201-10: freeze 17:00, first timed cells 18:30.

## 2026-12-17 16:24 PST - S1.1: the Round 3 rule, frozen before any E price or label [D]

Written before ga3-10 has frozen anything and before any E timing, so that the Round 3 choice cannot depend on E's
outcome after the fact.

* **What Round 3 tests.** ga3-10's F2 (and its Fp, F1, F0 ladder) for GA2 on the fresh strata of D2, with the model
  code as it stands at the E freeze commit. Primary, as for D (D5): F2 − F0, difference of median absolute log error,
  10,000 paired body draws, pass iff the upper bound < 0. Secondary: Fp − F0 (clock arm alone), F2 − Fp (service arm
  given the clock), per-cell signs, predicted-gain precision and the S9.4 gate.
* **Rule.** Round 3 is timed when Round 2 has settled (E timed, released and scored by eval10) if both hold:
  1. ga3-10's R3 forecast was on origin before any E label or label summary reached ga3-10 (same push as E, or an
     R3 forecast computed with the tool hashes of the E freeze commit, unchanged, and attested by review-11);
  2. eval10 has the R3 panel registered and blind-gated, and E's scoring is done by 20:30 PST.
* **E's outcome does not gate Round 3.** This deviates from S9.7's "Round 3 only if Round 2 passes". Reason: R3
  tests GA2 F2, a claim independent of the GA3 term, with a forecast frozen before E's labels; making the test depend
  on E's result would be an outcome-dependent choice of what to test, and the pool is idle otherwise.
* **Not in Round 3:** gfx950 transfer (D2, deferred to phase 11), any re-fit after E, any second GA3 panel.

## 2026-12-17 16:30 PST - S2: smoke, and the workstation GPU etiquette [M, V, D]

* **Smoke on my branch [M].** `ptgate smoke` at `2b858d0005d`: exit 0, 30 suites, 751 tests, 127 s. It was run with
  /dev/dxg hidden: `unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec orchestration/bin/ptgate smoke'`.
  * A first attempt under `gpu-lock.sh` held the workstation lock 16:26:06-16:26:50 PST while gfx1201-10's untimed
    pilot waited with `flock -w 120`; I stopped my own run so the pilot could proceed. It never ran concurrently with
    a pilot chunk (it held the lock), so it cannot explain the holders below.
* **Device holders on gfx1201-10's pilot [R, review-11 R4].** Three untimed chunks ended with 1-2 /dev/dxg holders.
  Other sessions' HIP-linked CPU replays (origami imports) are the likely source.
* **D3 (16:30).** All CPU-side sessions run HIP-linked local work with /dev/dxg hidden as above, never under
  gpu-lock.sh (a 2-minute hold can time out gfx1201-10's lock wait). Sent to ga3-10, eval10, review-11; gfx1201-10 told
  to fail closed on timed restart (review-11 R4).
* **ga3-10 contract [V].** `3dbf6bfcbbd` (committed 16:27:00, seen on origin by 16:27:28) freezes the Round 1
  attribution: 528 exposed bodies, observation blocks outside the frozen instruction stream (byte-for-byte reversible,
  both branch directions checked), `s_memrealtime` stage cuts, mirrored g-arm blocks, 54 hash-selected repeats,
  separate stochastic PC sampling of the unaltered incumbent, GPUs 0-5. Hypothesis stated before measurement: the 4→8
  elected path incurs more unhidden handoff than F2's g-independent sync per output round. "No E prices until after
  publishing the real event split, the term it supports, tests and exposed replay."

## 2026-12-17 16:38 PST - S3: gfx1201-10 freeze on record [V]

* Predictions `d19955a9e48` (on origin 16:20:53 PST by the shared reflog) preceded even the untimed gates; the release
  seal `9c353c5bb32` (16:36:35, on origin 16:36:45) binds 356 jobs (264 primaries + 92 replicas), packet/text digests,
  four forecasts per contrast and the primary order. No timed launch before it (none had started at 16:37).
* Primary as steered in S1: among the 240 multi-start bodies, strict/on, `median |serial_l2 − observed| −
  median |observed|` in natural-log latency ratios, 10,000 paired body draws (seed 1217), pass iff the 97.5th
  percentile < 0. Stock and existing traffic predictors are exactly flat on strict/on; serial-L2 moves 143 estimates
  (55 predicted gains). Recovery patterns, controls and stock-zero subsets are secondary.
* review-11 R4's pilot exceptions are dispositioned as packet/bitwise identities only; timed restarts fail closed
  (`tools/gfx1201_10/audit.py:prefix,cover,chunk`).

## 2026-12-17 16:40 PST - S4: Round 3 panel F registered, accepted [V, D]

* **Panel F [V via review-11 R6, my read of E4].** eval10 `26faa6a8a63` (16:32:09): 132 exact GA2 incumbents, strict
  S → T, seed 10031. Batch > 1 with 1 → 2: 20; batch 1, max dim > 65,536, 1 → 2: 91, 2 → 1: 21. Batch > 1 split
  removals: zero eligible, so that cell has no evidence. Historical closure through E: 13,275 UIDs, 7,888 symbols,
  7,106 main texts, 7,034 problems, no intersection (review-11 R6 reproduces it independently).
* **D4.** F is Round 3's panel under S1.1. ga3-10 freezes `graph/ga3-10/held-f.json` (stock/ext/F0/Fp/F1/F2/zero,
  F2 code identical to E's) in the same push as `held-e.json`. eval10 runs F's blind gates now on any free GPU (D1
  relaxed: ga3-10's captures are short and the pool has been idle since 16:37). F is timed after E is scored.
* **ga3-10 [R].** Round 1 captures ran in short bursts 16:30-16:37 (pool sampler); stage, PC and repeat files exist
  in its worktree, unpublished. The 18:25 freeze deadline is now a latest time, not a target.

## 2026-12-17 16:45 PST - S5: Round 1 attribution on the real GA3 kernel [R, chronology V, D]

* **Chronology [V].** Contract `3dbf6bfcbbd` on origin 16:27:06 (shared reflog); captures in pool bursts 16:30-16:37
  (my sampler; ga3-10 reports locks released ~16:37:08 after the S1 clock correction); results `2bb7b2968c4`
  (16:44:54, on origin 16:45:03). No E identity in either (review-11 R5; my scan pending on the next E tip).
* **Result [R; `2bb7b2968c4:notes/codex-ga3-10.md:§4`, `graph/edits/codex-ga3-10-calibration.json`].** Body medians,
  µs, 528 exposed P20 bodies, instrumented copy within 1.8-4.1% of the original's event time:

  | g | wall main | write | sync | read/add | D | wave main | handoff | event (original) |
  |---:|---:|---:|---:|---:|---:|---:|---:|---:|
  | 1 | 36.49 | - | - | - | .72 | 35.68 | - | 39.49 |
  | 2 | 26.60 | .55 | .93 | 1.08 | 1.08 | 21.40 | .82 | 31.46 |
  | 4 | 28.93 | 1.12 | .36 | 2.39 | 1.04 | 13.27 | .36 | 36.27 |
  | 8 | 35.09 | .99 | .36 | 3.57 | 1.00 | 8.24 | .32 | 44.50 |

  * The handoff hypothesis (frozen in the contract) **failed**: from g = 4 to 8 the paired median last-ready →
    winner and sync-frontier changes are 0.00 µs.
  * The growth is in the **main completion frontier**: +6.225 µs from 4 to 8, while one wave's prefix shrinks
    4.63 µs; the latest wave entry shifts +11.4 µs. Natural-one bodies: wall main +17.5, latest entry +21.9;
    natural-split: +4.9, +9.7. Read/add grows 1.08 µs on the frontier.
  * PC sampling agrees in location only (67,584 dispatches bound; one sample with a foreign code object quarantined).
* **Reading [H].** steer-9's D6 and S9.2 expected the shortfall in the GA3 reduction. The real kernel puts it in the split
  main kernel's grid: more workgroups arrive later (admission/rounds) and each carries a fixed main cost that does
  not shrink with K/g. This is the "split main model" check S9.7 attached to the same measurement; it is not GA3
  specific.
* **D5 (16:45).** One term, priced as the weight of grid → main frontier → TIME (structural GSU → grid = tiles × g
  fixed). Constants from stage-level quantities of the event split or a frozen spec/microbenchmark, never P20/P21
  totals. Optional but recommended: the same term as a secondary arm "F2+M" on panel F in the same push, a second
  held-out test on GA2 additions; F's primary stays F2 − F0.

## 2026-12-17 16:55 PST - S6: the frozen form of the one term, before any replay or E/F price [V, H]

* `bc029cffa86` (16:53:46; §5 of ga3-10's notes) fixes the term before the exposed replay and before any E or F
  price, as D5 asked:
  * keep `GSU → grid = tiles × parts`; change the weight of `GRID_FILL → main completion frontier → TIME`, not the
    reducer;
  * `M(g) = 2100 × c × (H(g) − H(1))` reference cycles added to F2, with `H(g) = ceil(grid(g) / (304 ×
    CUOccupancy))` from the incumbent descriptor (extra resident cohorts induced by splitting only);
  * `c` = median signed within-body difference of intercepts, measured `2·I(8) − I(4)` minus the model's own
    `2·Q(8) − Q(4)`, over the 223 exposed primary bodies with refills at both g = 4 and 8. `I(g)` is the
    first-to-last start interval per preceding cohort from the event split; `Q(g)` is F2's pre-service main time per
    round less the launch constant. The K/g part cancels within body. Preliminary `c` = 3.716 µs, positive on
    213/223. No end-to-end GEMM time or copy total enters it.
  * E arms stock/ext/F0/Fp/F1/F2/F2+GA3/zero (primary F2+GA3 − F0); F arms stock/ext/F0/Fp/F1/F2/F2+M/zero (primary
    F2 − F0, F2+M secondary). F2+GA3 and F2+M are the same M.
  * F rows with unsupported helper shapes or batch > 1 keep the native post (F1 = F0, F2 = Fp); all 132 scored.
* **Check [V].** It is stage-derived and its constant comes from the event split, with the model's own per-round bill
  subtracted. That meets D5.
* **Caveats [H].** The copy's stamps wait on `lgkmcnt(0)` (review-11 R9) and the copy runs 1.8-4.1% slower, so `I(g)`
  may carry instrument inflation. The `2·I(8) − I(4)` contrast amplifies noise. The term covers 213/223 positive
  intercepts but assumes uniform cohort service; its use at g = 2 (fixed reducer), at other occupancies and on GA2
  are transfer hypotheses that E and F test.
* gfx1201-10: 224 primaries sealed by 16:54; review-11 R10 found a wall-versus-monotonic accounting mismatch in chunk
  spans (accounting only, not the HIP event measurements) and sent the correction.

## 2026-12-17 16:59 PST - S7: calibration says the primary will be hard; one key secondary added before any E price [M exposed, D, H]

* **ga3-10 exposed replay [R; `1d85937ff19:graph/edits/codex-ga3-10-frontier.json:measured_delta`, read by me].**
  Constant `c` = 3.7158 µs (223 bodies, 213 positive; 21 repeats give 3.530, unused). Median |log| error of g/1
  contrasts on the 528 exposed P20 bodies:

  | g | regime | bodies | refill changed | measured median | F0 | F1 | F2 | F2+M |
  |---:|---|---:|---:|---:|---:|---:|---:|---:|
  | 2 | natural one | 116 | 84 | +34.0% | .095 | .231 | .220 | .149 |
  | 2 | natural split | 412 | 0 | −30.5% | .134 | .197 | .152 | .152 |
  | 4 | natural one | 116 | 112 | +95.7% | .244 | .523 | .536 | .283 |
  | 4 | natural split | 412 | 139 | −31.1% | .105 | .363 | .312 | .291 |
  | 8 | natural one | 116 | 116 | +188.9% | .858 | .669 | .675 | .316 |
  | 8 | natural split | 412 | 300 | −20.9% | .290 | .531 | .469 | .362 |

* **Reading [H].** The refill weight improves F2 wherever it applies, most at g = 8. But F2 itself carries F1's GA3
  step, which replaced the native tree proxy with a cheap structural sync price, and that step costs far more than
  the term recovers. In every natural-split cell and in natural-one at g = 2, F0 stays ahead. F0's tree proxy has
  roughly the size of the real split overhead without its mechanism. E's cells map onto exactly these rows (2/4/8 → 1
  natural split; 1 → 2 natural one). Unless E differs from P20, **the primary F2+GA3 − F0 should fail.** I write this
  down before any E price exists.
* **D6 (16:59), sent to ga3-10 and eval10.** Keep the primary unchanged. Add one pre-registered key secondary, the
  held-out test of the new weight itself: F2+GA3 − F2 on E and F2+M − F2 on F, same procedure and seeds, pass iff
  upper < 0, also per cell. ga3-10 writes the calibration expectation into the freeze record.

## 2026-12-17 17:10 PST - S8: gfx1201 composition edit, held-out negative; the workstation GPU's next test [M via R, D]

* **Result [R; `c0fa050da28:graph/gfx1201-10/scores.json`, read by me; review-11 replay pending].** 264 primaries and
  92 replicas passed all gates, timed 16:37-17:07 after the seal (first chunk 16:37:04.9, 20 s after the seal reached
  origin). Primary strict/on, 240 active bodies: serial-L2 .014692 vs zero .015069, difference −.00038
  [−.00209, +.00181], **failed**. Stock and existing traffic are exactly flat (they equal zero). Serial-L2 secondaries:
  Spearman .124, signs 12/18 resolved, predicted-gain precision 0/55; no S9.4 edit. Other contrasts are small
  (median |change| .62-2.5%) except strip/strict 9.6% and panel/strict 6.6% (12 bodies each). Recovery: 15/21
  proposals inside the between-run floor (not a two-axis qualification). Track 2: CPU closure for ISA (12,6,0) with
  three fail-closed refusals (tail-folded K split origins, one mask over unequal splits, batch driver) and the
  hardware row not ready; no gfx1260 constants.
* **Reading [H].** The test had little signal to predict: strict/on moves latency 1.52% in median against a
  1.76% between-run floor. The composition hypothesis (lower-level service exposed) is untested where traffic
  changes a lot.
* **D7 (17:10).** Workstation GPU, in order: (1) a second full pass of the 264 strict/on primaries under a committed
  run-2 contract (two-run resolution for < 3% effects); (2) one higher-signal held-out test of the same composition
  edit with code and constants unchanged: fresh disjoint panel, edit WGM := 1 on incumbents with WGM > 1 (or the
  largest-traffic supported traversal edit), stock/serial-L2/zero frozen by 18:15, results by 19:45; (3) DONE by 21:30.

## 2026-12-17 17:15 PST - S9: one F row refused by stock's ranking filter [V, D]

* ga3-10's first forecast write (17:11:43, `c69c937604a`) failed closed inside F's stock arm before any price was
  emitted: F `pw10-8098acbaa57f1c63` (float TN, batch 304, NonTemporalB=4) is refused by
  `shared/origami/src/origami/gemm.cpp:is_config_feasible` (a ranking filter; `compute_total_latency` returns DBL_MAX
  before costing). No E price was attempted (`bcdc65495f4:notes/codex-ga3-10.md:§8`).
* **D8 (17:15).** §8 approved: keep all 132; record stock's refusal; price that already-dispatched incumbent with the
  same analytical expression after the filter, marked conditional; stock-only denominator 131 reported separately.
  No change to E, primaries, secondaries, seeds or gates.
* gfx1201-10 predeclared its run-2 contract (`05c5da2f929`, 17:13:45) before the second pass.

## 2026-12-17 17:23 PST - S10: gfx1201 WGM 8 → 1 test frozen [V]

* `5549aed7a84` (17:22:41, on origin 17:23:25 with `0eb45218261`): 264 fresh disjoint incumbents with WGM 8,
  edit WGM := 1 (v3 packet, natural stagger and all other bytes unchanged), byte-exact traversal gate. Primary
  `wgm1/on`, serial-L2 vs zero, 240 multi-start bodies, `median |pred − obs| − median |obs|`, 10,000 paired draws,
  seed 1217, pass iff upper < 0, no pooling or retries; S9.3/S9.4 as before.
* Stock and existing traffic predict **exactly zero** change for every body; serial-L2 moves 131/240 (69 predicted
  gains). Graph path `WGM → tile order → reuse and phase → L2 + max(MALL, DRAM) → total cycles`.
* The run-2 same-packet repeats of strict/on were under way (96 checkpointed at 17:23:20). WGM timing must start after
  17:23:25; I check its first receipt when published.

## 2026-12-17 17:25 PST - S11: E and F frozen together; go for Round 2 and Round 3 timing [V, D]

* **Freeze [V].** ga3-10 `c7a432d1b9e` (17:24:07; on origin 17:24:12, shared reflog) adds `graph/ga3-10/held-e.json`
  (SHA-256 `fc36e58af93fede2b73b8591dcad06e1275f7bf752769162d97530fc8c960d49`, 506 rows) and `held-f.json`
  (`bdd9ae3ff1827d43412f96bfb82a16b69b23302b5021fd15c6c15add08e1dc1e`, 132 rows) in one commit. Methods
  stock/ext/F0/Fp/F1/F2/F2+GA3/zero on E (F2+M on F); primary F2+GA3 vs F0 (E, seed 10030) and F2 vs F0 (F, 10031);
  key secondary F2+GA3 − F2 / F2+M − F2; calibration expectation and stock refusals recorded in the file.
* **Order on origin [V], shared reflog:** attribution contract 16:27:06 → calibration results 16:45:03 → term rule
  16:53:49 → term and exposed replay 16:57:06 → joint contract 17:08:25 → F refusal disclosure 17:14:40 → fix
  17:22:18 → freeze 17:24:12.
* **No E price before the freeze [V].** At `948a98dee79` and `c69c937604a`, E identities appear only in the
  registration and in `graph/ga3-10/admission.json` (closure and cell counts, no price, cycle or ratio fields).
* **D9 (17:25).** S1.1's conditions for Round 3 hold now (F forecast frozen in the same push; F blind-gated), and E's
  outcome does not gate F. eval10 times E, then F immediately after (own replicas and barrier), after its pushed
  release receipt. E is released and scored as soon as it is timed; no forecast of ga3-10 is open.

## 2026-12-17 17:29 PST - S12: the refill weight is exercised only by additions; pre-label amendment [V, D]

* **Identification limit [V from ga3-10 §10, `3fc0d815d7b`; `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`,
  `tools/steer8/regime.py:auto_gsu`].** All natural splits in E (378) and F (21) come from automatic GSU, which keeps
  `g × tiles ≤ 304`. So H = 1 at both endpoints and M = 0 there: F2+GA3 = F2 in E's natural 2/4/8 cells and F's
  removals, for any labels. M changes a price only on 1 → 2 additions: E natural-1 103/128, F batch 11/20, F large
  73/91.
* **Why P20 looked different.** P20 forced g = 4 and 8 on every eligible body, which creates extra cohorts. E removes
  automatic splits, which never span more than one cohort. My S7 expectation for E's natural-split cells was a wrong
  transfer from forced to automatic splits; I should have caught it before the freeze. The cells were registered in
  phase 9, before the mechanism was known.
* **D10 (17:29, before any E label).** Analysis amendment from frozen inputs only, sent to ga3-10, eval10, review-11:
  report the key secondary also on the rows where M changes the price (E 103, F 84), same procedure and seed,
  labelled "restricted, defined from predictions before labels"; natural-split cells reported as "M not exercised".
  The frozen primary and the all-row/per-cell secondaries are unchanged.
* **Consequence for the phase [H].** E tests the refill weight on one cell of 128 rows (and F on 84). A clean test of
  M at 4 → 8 needs forced splits that add cohorts on fresh bodies; that is a phase-11 item.

## 2026-12-17 17:31 PST - S13: Round 2 result on panel E, and a confirmation round [V, M, D]

### Chronology [V]
* Freeze on origin 17:24:12 → eval10 verification 17:25:06 → release receipt `ccb1fd67415` on origin 17:26:02 →
  earliest timed batch 17:26:58.179-.413 PST (eval10's pool-clock bracket) → labels `ecc2b513b9b` committed 17:29:37,
  on origin 17:29:41. Dispatch to end 60.0 s on all 8 GPUs (17.2% idle by 100 ms sampling); 506 primaries and 52
  repeats after a barrier (first repeat 101 ms after the last primary marker); eight zero exits, 4,464 pattern checks,
  no fingerprint drift.
* **Disclosure on S12.** My S12 amendment was appended at 17:29:22 and committed at 17:29:34, 3-15 s before eval10
  published labels. E had already been timed privately by then. I had not seen any E label; the restricted row set
  was defined from frozen predictions only (ga3-10 §10, `graph/ga3-10/support.json`), so it cannot depend on labels.

### Result [M; my join with `tools/steer10/score_replay.py` reproduces eval10's `e-score.json` exactly]
Median absolute log error of S → T, 506 bodies (observed median +84.1% slower; 98.2% of edits slower):

| cell | n | observed median | F0 | Fp | F1 | F2 | F2+GA3 | ext | zero |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| all | 506 | +84.1% | .199 | **.141** | .324 | .263 | .251 | .232 | .610 |
| 1 → 2 | 128 | +42.0% | .151 | .137 | .210 | .227 | .166 | .169 | .351 |
| 2 → 1 | 128 | +35.5% | .177 | .070 | .255 | .113 | .113 | .227 | .304 |
| 4 → 1 | 128 | +100.3% | .345 | .173 | .483 | .269 | .269 | .355 | .695 |
| 8 → 1 | 122 | +306.1% | .249 | .188 | .475 | .398 | .398 | .272 | 1.402 |

* **Primary F2+GA3 − F0: +.05185 [+.03273, +.06724], failed** (as written down in S7).
* **Key secondary F2+GA3 − F2: −.01193 [−.02547, −.00660], passed.** The refill weight improves the model it was
  added to, on held-out data, through the 1 → 2 cell only (S12).
* Signs (eval10's S9.3 resolution): F2+GA3 491/499; always-slower 495/499. Predicted-gain precision 1/9. No S9.4 cell.
* **Post hoc among frozen arms [M, not a test]:** Fp − F0 −.05804 [−.06845, −.04546], negative in every cell (1 → 2
  −.013 [−.052, −.003]; 2 → 1 −.107; 4 → 1 −.172; 8 → 1 −.061). F2 − F0 +.064 [+.049, +.084]; ext − F0 +.033.

### Reading [H]
* On GA3, the pressure clock on F0's native bill is what helps. The F1 step (structural reduction service replacing
  the native tree proxy) is what hurts: F0 .199 → Fp .141 with the clock alone; Fp .141 → F2 .263 once F1's GA3
  service is in. The refill weight recovers a little of that (.263 → .251).
* This repeats phase 9's GA3 story (C: F0 .173, F1 .337, F2 .311) on fresh kernels, and adds the missing arm R21 asked
  for: the clock without the service change.

### D11 (17:31): Round 4, one confirmation panel G, same pattern as phase 9's D5
* eval10 registers a fresh GA3 panel G, disjoint from everything through E and F, with E's cells (natural 2/4/8 → 1,
  1 → 2) plus secondary forced 1 → 4 / 1 → 8 cells that add cohorts and so exercise M.
* ga3-10 freezes G's forecast with tool and adapter hashes identical to `c7a432d1b9e`, so no E label can touch a
  number. "Fp+M" is added only if it is a pure composition of frozen code.
* Primary on G: Fp − F0 on the E-like cells, 10,000 paired draws, seed 10032, pass iff upper < 0. Secondaries:
  F2+GA3 − F2 and Fp+M − Fp on rows where M changes the price; forced cells separately.
* F (Round 3) proceeds independently: receipt `96010590473` at 17:30:46.

## 2026-12-17 17:35 PST - S14: Round 3 result on panel F (GA2, new strata) [V, M]

* **Chronology [V].** E labels on origin 17:29:41; F release receipt `96010590473` on origin 17:30:50; first batch
  17:31:02.597-.825 PST; labels and score `7c0711a7c9a` on origin 17:33:01. 132 primaries and 15 repeats after a barrier
  (107 ms), 1,176 pattern checks, no fingerprint change, dispatch to end 29.0 s.
* **Result [M; my replay reproduces eval10's `f-score.json`].** Median absolute log error, 132 bodies:

  | cell | n | observed median | F0 | Fp | F2 | F2+M | zero |
  |---|---:|---:|---:|---:|---:|---:|---:|
  | all | 132 | | .115 | .127 | .140 | .135 | .164 |
  | batch > 1, 1 → 2 | 20 | +71.0% | .146 | .200 | .200 | .166 | .535 |
  | dims > 65,536, 1 → 2 | 91 | +16.4% | .096 | .114 | .125 | .125 | .152 |
  | dims > 65,536, 2 → 1 | 21 | +2.8% | .216 | .184 | .170 | .170 | .033 |

  * **Primary F2 − F0: +.02512 [+.00892, +.04695], failed.** D's GA2 magnitude result does not transfer to batch > 1 or
    dims > 65,536 (review-10 R29's "represented geometries only" limit, now measured).
  * Key secondary F2+M − F2: −.00471 [−.01724, +.01003], inconclusive; restricted to the 84 rows M moves: −.00736
    [−.02603, +.01085] (eval10 E14), inconclusive.
  * Pre-registered secondary Fp − F0: **+.01171 [+.00141, +.03424]**: on these GA2 strata the pressure clock makes F0
    worse, unlike E. F2 − Fp +.0134 [−.0086, +.0285].
  * Signs F2 110/118; always slower 117/118; predicted-gain precision 0/10. No S9.4 cell.
* **Reading [H].** Two regime boundaries for the GSU edge's magnitude. With batch > 1, adding a split costs about 3.5x
  what every model prices (+71% observed vs F0 +21%). For dims > 65,536 the split is nearly free (removal +2.8%), and
  every model prices about +23%. Zero beats all models on that removal cell. The pressure-clock benefit seen on E is
  therefore GA3- and removal-specific so far. G's primary (Fp − F0 on E-like GA3 cells) stays as set in D11. The claim
  it can confirm is narrow, and I state that now, before G exists.

## 2026-12-17 17:41 PST - S15: panel G registered; my disjointness spot check [V]

* eval10 `6f3734fd332` (17:39:11): `graph/eval10/g-plan.json` (SHA-256 `0d18144c…`), 756 fresh GA3 incumbents.
  The primary stratum has 500 rows: 1 → 2 128, 2 → 1 128, 4 → 1 128, 8 → 1 116 (g8 supply exhausted by the
  body × problem matching). The secondary forced cells are 1 → 4 128 and 1 → 8 128, each requiring extra resident
  cohorts and passing the workspace and K predicates. Exclusion history through F: 13,482 UIDs, 8,020 symbols,
  7,238 bodies, 7,166 problems.
* **My scan [V].** 3,024 identity tokens (uid, body, symbol, id). No file contains any of them at the base
  `117f0c31d76` (all earlier panels), ga3-10's E/F freeze `c7a432d1b9e`, eval10's F receipt `96010590473` or F score
  `7c0711a7c9a`. Problem and body overlap with E and F: 0. Positive control at `6f3734fd332`: `g-plan.json` and
  `g-packets.tsv` match.
* gfx1201-10 released its 353 WGM traversal jobs from 264 clean untimed gates (`f4bd05ae473`, 17:40:09); timing next.

## 2026-12-17 17:55 PST - S16: Round 4 result on panel G: the pressure clock is confirmed on fresh GA3 [V, M]

* **Chronology [V].** ga3-10's G freeze `31ce5fd7317` (ptq freeze 17:47:01) on origin 17:47:41 → eval10 release
  receipt `36450bb0f45` on origin 17:49:28 → first timed batch 17:50:18.013-.220 → labels and score `27330ac1f6a` on
  origin 17:53:37. 756 first passes, 77 repeats after a barrier, 6,664 clean checks, no fingerprint change, 93.5 s
  dispatch to end on all eight locked MI300X.
* **Freeze checks [V]** (`tools/steer10/check_g_freeze.py 31ce5fd7317`): since `c7a432d1b9e`, the 12 changed files
  under `tools/` and `graph/ga3-10/` are all additions. `held-g.json` inherits `c7a432d1b9e`, and its adapter,
  native, sources, profiles, constants, graph, rate, stock, ext, refill and decoder fields equal `held-e.json`'s. Fp+M
  is a pure composition: on all 1,512 endpoints its increment over Fp equals F2+GA3's over F2. M moves 369 prices
  (113 of 128 1 → 2, all 256 forced), none on natural removals.
* **Result [M; my replay takes prices straight from `held-g.json` (0 disagreements with eval10's labels) and
  reproduces `g-score.json` exactly].** Median absolute log error:

  | cell | n | observed median | F0 | Fp | F2 | F2+GA3 | Fp+M | zero |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | primary (E-like) | 500 | +48.7% | .196 | **.134** | .207 | .206 | .141 | .397 |
  | 1 → 2 | 128 | +10.3% | .126 | .109 | .044 | .042 | .121 | .098 |
  | 2 → 1 | 128 | +34.2% | .135 | .080 | .110 | .110 | .080 | .294 |
  | 4 → 1 | 128 | +102.0% | .415 | .189 | .263 | .263 | .189 | .703 |
  | 8 → 1 | 116 | +298.7% | .365 | .215 | .402 | .402 | .215 | 1.383 |
  | forced 1 → 4 | 128 | +162.3% | .237 | **.194** | .632 | .406 | .247 | .964 |
  | forced 1 → 8 | 128 | +191.7% | .771 | .733 | .677 | **.426** | .794 | 1.071 |

  * **Primary Fp − F0: −.06138 [−.07274, −.04649], passed** (D11). Negative in every primary cell: 1 → 2 −.017,
    2 → 1 −.055, 4 → 1 −.226, 8 → 1 −.150.
  * Refill weight on its 113 primary movers (1 → 2): F2+GA3 − F2 −.00453 [−.00750, +.00106], inconclusive; Fp+M − Fp
    +.00914 [+.00302, +.01962], worse. Forced 1 → 4: −.226 [−.256, −.156] and +.053 [+.017, +.085]. Forced 1 → 8:
    −.251 [−.332, −.173] and +.061 [+.041, +.084].
  * S9.3/S9.4 (eval10): Fp signs 477/485, predicted-gain precision 5/14, always-slower 475/485. No S9.4 cell. 77
    repeats: median drift .71%, p90 2.54%; 13 rows below 3%, none resolved.
* **Reading [H].** The claim D11 set out to confirm holds on fresh kernels: on GA3 E-like edits, F0's native bill at
  the pressure clock (Fp) prices the GSU edge better than F0. The refill weight is not an additive fix: it helps the
  model that underprices additions (F2) and hurts the one that already prices them high (Fp). No arm prices forced
  1 → 8 (Fp +513%, F2+GA3 +85%, observed +192%).
* **Additions, exploratory on exposed labels [H].** The 1 → 2 cells of E and G disagree in percent (+42.0% vs
  +10.3%) but not in absolute time: median +26.1 µs on E, +28.1 µs on G. E's 1 → 2 problems were short (K median
  1,024; base median 47 µs), G's long (K 8,192; 303 µs). Within base-time bins the two agree (≥ 80 µs: +10.5% vs
  +9.0%; < 10 µs: +72.6% vs +73.8%). The added time tracks the workspace bytes the split adds (r = .83 E 1 → 2, .79
  G 1 → 2, .79 forced 1 → 4, .73 forced 1 → 8), about .44-.54 µs/MB on 1 → 2 and 1.0-1.1 µs/MB on the forced
  cells. This is a phase-11 hypothesis, not a result.

## 2026-12-17 18:01 PST - S17: orchestrator directive; Round 5 is library coverage plus a clock check [V, D]

The orchestrator's entry in my ORCHESTRATOR.md (file written 17:56, entry stamped 18:05) asks me to queue the next
frozen-before-measure pool work now, not after the verdict. It asks for library-scale MI300X coverage and a rocprof
counter check of the Fp pressure clock. It also asks that every phase-11 item state its graph edit and regime.

* **Coverage so far [V, from the E/F/G plans].** Phase 10 has timed 1,394 distinct held-out MI300X incumbents (E 506,
  F 132, G 756). They come from only **20 of the 859** gfx942 logic files (all GridBased): bf16 567, f16 455, f32 372;
  all four layouts; nine size classes. The pool was 88.5% idle from 16:18 to 17:59 (1-minute samples; E, F, G and
  gates were the busy minutes).
* **The pressure clock is a physical claim [V, code].** `tools/busyrate9/neighbors.py:rates` interpolates measured GHz
  between pressure profiles (0, .5, 1, 4), and Fp prices F0's bill at that clock. A counter check can refute it: if
  the measured effective clock at both endpoints is the nominal one, Fp's gain is a fitted correction, not a clock.

### D12 (18:01): Round 5 = panel L (library coverage) + clock validation, both frozen before measurement
* **eval10, panel L.** Stratify dtype × layout × macro-tile class × size class over the gfx942 logic files that
  serve the 304-CU device. List the CU-variant files (`gfx942_*cu`) in the census; do not time them here. Make L
  kernel-disjoint through G, cover as many files as possible (one incumbent per file × stratum first), and cap it at
  about 1,000 timed rows. The edit is the GSU edge on the incumbent's own serialized launch: natural g → 1, or 1 → 2
  when natural is 1. Every sampled launch the frozen adapters cannot price goes into a **census by stratum and
  reason**, which is the coverage map; never drop one silently. Blind gates as for G.
* **ga3-10, L forecast.** G's wrapper, code identical to `c7a432d1b9e`, all nine arms, no new weight.
* **L primary:** Fp − F0 on all priced L rows, 10,000 paired draws, seed 10034, pass iff upper < 0. Secondaries: GA
  mode × direction, dtype, layout and size class; S9.3/S9.4. Expectation, stated now: Fp should win on GA3 and on
  GA2 removals, tie on GA2 additions (C/D exposed), and may lose in F's regimes.
* **ga3-10, clock check.** First a contract: counters, aggregation across XCDs, metric. Then freeze the clock Fp
  assumes for each endpoint, alongside the nominal clock, on a stratified subset of exposed G bodies. rocprofv3 runs
  on the pool only, never on the workstation, under ptpool locks and outside L's timed window. Primary: paired
  median |ln(assumed / measured effective clock)|, pressure minus nominal, seed 10035, pass iff upper < 0.
* **Stop rules.** L's forecast must be on origin by 19:50, or L is not timed (the census still ships). All timing
  happens before eval10's 20:30 cutoff. Wrap-up (notes, handoff, smoke, history, DONE) by 21:30.

## 2026-12-17 18:14 PST - S18: gfx1201 WGM result (second negative for serial L2); clock contract; L denominator [V, M]

* **gfx1201 WGM 8 → 1 [M; my replay reproduces it exactly].** Forecast `5549aed7a84` on origin 17:23:25 → release
  `f4bd05ae473` on origin 17:40:14 → first timed chunk `wgm_primary-1797558029013883653` = 17:40:29.0 → measurements
  `5e50efffefb` (18:11:26). 264 primaries + 89 replicas, all 353 accepted. Primary (240 multi-start bodies, wgm1/on,
  seed 1217): median |log error| serial-L2 .024048 vs zero .023605, **difference +.000444 [−.001322, +.003757],
  failed**. Serial-L2 moves 131/240 predictions; stock and traffic are exactly zero. Observed: WGM 8 → 1 is faster at
  the median (log −.0135; |obs| median 2.4%), only 7 resolved faster. Signs 5/12 resolved, ρ .196, predicted-gain
  precision 1/69. No S9.4 edit on either gfx1201 panel.
* **Reading [H].** Two held-out negatives on 264 + 264 fresh gfx1201 bodies: the serial composition
  L_mem = L2 + max(MALL, DRAM) does not beat zero, on a cache-level edit (S8) or a traversal edit (WGM). Retire it as a
  default; keep the opt-in code and the handoff patch for the record. The WGM edit itself has a small real effect
  (median −1.3%) that no current graph edge prices.
* **Clock check contract [V].** ga3-10 `001c4966256` (§15, 18:05:48) before any counter: exposed G only, ≥ 150 µs
  bodies, ≤ 12 per intervention × dtype by SHA-256 of `ga3-clock:`+UID; rocprofv3 GRBM_COUNT/GRBM_GUI_ACTIVE per XCD
  and SQ_BUSY_CU_CYCLES/SQ_WAVES; GHz = mean over the eight dies of corrected active cycles / duration, validated
  per GPU on loop controls against device stamps (≤ 5% median clock error) before any GEMM; paired ST/TS blocks;
  primary as D12 (seed 10035); nominal-on-both-ends declared a fitted correction. review-11 R20 derived the same
  population independently: 162 bodies in 18 groups, case-ID list SHA-256 `a753d8a2…`.
* **Library denominator [V, review-11 R20].** 859 gfx942 logic files: 679 for the full device (296 GridBased, 195
  FreeSize, 100 StreamK, 72 Equality, 16 Experimental) and 180 CU variants. Phase 10's held-out panels touched 20
  GridBased files.
* **gfx1260 [V, review-11 R20].** gfx1201-10's CPU closure ran on a gfx1250 host mock with borrowed capabilities;
  Origami has no gfx1260 architecture entry at `117f0c31d76`. No hardware, ABI or launch-safety inference.

## 2026-12-17 18:26 PST - S19: library census and panel L registered; my disjointness spot check [V]

* **Census [V, eval10 E24 `44453664903`].** Of 859 gfx942 logic files, 180 CU variants are listed only. The frozen
  interface has no family adapter for 195 FreeSize, 100 StreamK and 16 Experimental files. The remaining 296
  GridBased and 72 Equality files hold 35,595,928 ExactLogic entries in 4,235 file × stratum cells. First
  unsupported reason among those 368: operand/output type 226, scale/aux/amax/gradient ABI 36, not XFloat32 math 23,
  sparse or swizzled 20, other epilogue ABI 13, converted MFMA 12, not strided dense 8. **30 files (3.5% of 859)
  reach serialized screening**, the ceiling of what the frozen GSU graph can price on MI300X today.
* **Panel L [V, eval10 E25 `bc6bb46321d`, 18:22:13].** 1,000 distinct incumbents from **26 logic files**: 905 rows
  from 20 GridBased and 95 from 6 Equality (4 Equality files have no eligible key). Rows: GA3 1 → 2 650, 2 → 1 214,
  4 → 1 64, 8 → 1 15; GA2 1 → 2 57; no GA2 removal. All batch 1; five input/output pairs, four layouts, three macro
  classes, eight of nine size classes; 367/369 eligible cells. History through G: 15,522 UIDs, 7,922 problems.
* **My spot check [V].** 4,000 identity tokens (uid, body, symbol, id). No hit at the base `117f0c31d76`, ga3-10
  `756321674ec`, review-11 `6207e8e9bba`, gfx1201-10 `513e3ece1fb` or my branch. eval10's own census
  (`44453664903:graph/eval10/l-census.json`, part of L's design) lists 39 L UIDs as source witnesses; that is not
  an exposure. Problem and body overlap with E, F, G: 0. Positive control at `bc6bb46321d`: l-plan, l-packets,
  l-screen and l-census match.
* **Expectation for the L primary [H, before any L price].** Fp ≤ F0 has held in every GA3 cell so far, but 650 of
  1,000 rows are GA3 1 → 2, where the gain was smallest (E −.013, G −.017). Expect a pass, by a margin smaller than
  G's.

## 2026-12-17 18:25 PST - S20: clock-check instrument exception (review-11 R24) [V, D]

* review-11 (appended to my ORCHESTRATOR.md at 18:24) replayed ga3-10's archived ghz1 controls. On GPU 1, control
  stamp 67 (76 groups, 1,024 loops) reports 608 waves instead of 304, exactly double on every XCD; the other 895
  control stamps match. No GEMM clock result was public when I decided.
* **D13 (adjudication, independent of outcomes).** The primary stays the frozen §15 rule. GPU 1 stays in only if
  its per-GPU control validation passes the frozen thresholds; otherwise the whole device is unsupported. A GEMM
  visit with wrong waves fails the frozen gate and is refused and counted, never rescaled. Added sensitivity, labelled
  post-R24: the same primary with GPU 1 excluded entirely. The exception is reported in the result. No re-selection.

## 2026-12-17 18:36 PST - S21: clock check result: Fp's clock level is right, its S → T change is not [V, M, H]

* **Chronology [V].** Contract `001c4966256` (18:05:52) → frozen clocks `756321674ec` on origin 18:13:42 → format
  pilot from 18:15:09 pool clock (review-11 R23; after the freeze even uncorrected) → full run 02:18:13.6-02:19:04.5
  UTC pool clock (18:19:06-18:19:57 PST workstation, offset +53.1 s per R23) → result `8c1892d16f4` (18:31:00).
  Eight locked gfx942, 750 W, ROCm 7.2.0; all 1,296 gate fingerprints matched.
* **Result [M; my replay from `clock-dispatches.jsonl` and the frozen `codex-ga3-10-clock-forecast.json` reproduces
  it exactly].** 121 of 162 bodies supported (≥ 4 of 6 complete paired blocks; 271 of 1,944 dispatches refused: 252
  short, 18 wrong waves, 1 range). Median |ln(assumed/measured GHz)| over 242 endpoints: nominal .34775, F0 .24354,
  **Fp .10212**. **Primary Fp − nominal −.24563 [−.27335, −.21524], passed.** D13 sensitivity without GPU 1 (106
  bodies) −.24835 [−.27929, −.21353]. GPU 1 stayed in under the frozen rule: all 32 device × fill control checks
  passed (max .503% clock error); the doubled-wave stamp is reported, not rescaled.
* **But the S → T clock change is wrong [M].** Measured endpoint clocks are far from nominal (S median 1.397 GHz, T
  1.657 GHz). Fp's predicted S → T clock change has median −0.98%; the measured change is +15.80%. Signs agree on
  62 of 118 bodies, about chance. By cell, Fp vs measured: 1 → 2 −3.4% vs +3.4%; 2 → 1 +37.0% vs +26.5%; 4 → 1
  +59.4% vs +41.3%; forced 1 → 4 −3.8% vs +7.6%; forced 1 → 8 −8.1% vs +17.4%.
* **Exploratory [H, exposed G only].** The longer-running endpoint runs at the higher clock. Within a body, the change
  in ln GHz tracks the change in ln duration (r = .77). Endpoints over 1 ms run at a median 2.06 GHz, those under
  300 µs at 1.42 GHz. Across endpoints, ln GHz correlates .70 with Fp's assumed clock and .42 with duration. Reading:
  the pressure clock captures the *level*. The *change* follows dispatch duration, like a power-management ramp,
  which no edge models. Fp's held-out gain therefore comes from weighting compute against memory at a realistic
  clock, not from predicting clock shifts. Selection is ≥ 150 µs bodies only; do not extrapolate to short calls.

## 2026-12-17 18:52 PST - S22: gfx1201 third test (WGM issue-slot edge) fails narrowly; L frozen and released [V, M]

* **gfx1201 issue-slot edge [M; my replay reproduces it exactly].** Forecast `4e9f0ca677e` on origin 18:25:15 →
  release `137ce6b8e71` on origin 18:27:55 → first timed chunk `issue_primary-1797560893122403645` = 18:28:13.1 →
  result `4661396bca6` (18:47:55). 96 fresh single-start bodies, disjoint from S8's 264 and the WGM panel; 192/192
  runs accepted. This was a new hypothesis written after seeing WGM, priced without any fitted constant: WGM 1 skips
  a 33-VALU positive-path block each timestep. Primary issue − zero: **−.002573 [−.006118, +.000645], failed**
  (upper > 0); 73 bodies closer than zero, 23 worse. Against broadcasting the median prediction: −.00115 [−.00335,
  +.00083]. Observed median log −.0267 (WGM 8 → 1 faster); predicted median −.0051, so the sign is right and the
  magnitude about 5x too small.
* **Reading [H].** The gfx1201 track ends phase 10 with three held-out negatives. Serial L2 lost twice against zero;
  the issue edge has the right direction but explains only a fifth of a real WGM gain (−1.3% multi-start, −2.7% single
  start). Phase 11 should attribute the WGM gain (issue work vs tile-order locality) before pricing it again.
* **L chronology so far [V].** Freeze `f2f2d1aa58b` on origin 18:41:35 (`held-l.json` SHA-256 `b5dca6bd…`, ptq
  frozen). My `check_g_freeze.py f2f2d1aa58b c7a432d1b9e held-l.json`: 30 changes since the E freeze, all additions;
  `frontier.py`/`forecast.py` unchanged since G; E adapter fields identical; Fp+M composition 0 violations on 2,000
  endpoints; M moves 474 prices (37 GA2 + 437 GA3 additions), matching eval10's plan-only count. eval10 release
  `fbc9545d2b8` on origin 18:44:36 (all 1,000 priced, no refusals); pool busy on all eight GPUs at 18:45:20.

## 2026-12-17 18:55 PST - S23: Round 5 result on panel L (library coverage): Fp confirmed at library scale [V, M]

* **Chronology [V].** Freeze `f2f2d1aa58b` on origin 18:41:35 → release `fbc9545d2b8` on origin 18:44:36 → first
  batch 18:45:10.900-.108 → end 18:46:32.6 → labels and score `ed5c4b14b41` on origin 18:48:29. 1,000 first passes
  and 101 repeats after the barrier; 8,808 clean checks; no fingerprint change; 81.8 s on all eight GPUs.
* **Result [M; my replay with prices from `held-l.json` (0 disagreements) reproduces `l-score.json` exactly].**
  Median absolute log error on 1,000: F0 .18555, **Fp .14911**, F1 .28401, F2 .26273, F2+GA3 .23563, Fp+M .17039,
  ext .20673, zero .44855. **Primary Fp − F0: −.03644 [−.04570, −.02673], passed.**

  | GA, edit | n | observed median | F0 | Fp | F2+GA3 | Fp − F0 |
  |---|---:|---:|---:|---:|---:|---|
  | GA2 1 → 2 | 57 | +67.4% | .263 | .263 | **.126** | 0 [−.007, 0] (median errors tie; Fp's price differs from F0's on 11 of 57 rows) |
  | GA3 1 → 2 | 650 | +69.1% | .164 | **.148** | .268 | −.01505 [−.02770, −.00418] |
  | GA3 2/4/8 → 1 | 293 | +39.2% | .199 | **.141** | .182 | −.05813 [−.07769, −.04348] |

  * Refill weight: F2+GA3 − F2 −.02709 [−.03730, −.01821] (474 movers: −.12096); Fp+M − Fp +.02128 [+.01040,
    +.02934] (movers: +.03828). The same charge helps F2 and hurts Fp, as on G.
  * Signs (eval10): Fp 950/983 vs always-slower 963/983. Predicted-gain precision 8/37, all eight hits on removals. No
    S9.4 cell. Repeats: median drift 1.10%, p90 3.60%.
* **Reading [H].** The pressure-clock edit holds on 1,000 fresh incumbents from 26 logic files: the same 20
  GridBased files as E/F/G plus 6 Equality files new to phase 10. It holds most strongly on GA3 removals, weakly on GA3 additions, and not at all on GA2 additions,
  where F2+GA3 is best. L's GA3 1 → 2 rows were expensive (+69% median), unlike G's (+10%) and like E's (+42%). The
  addition cost again varies with the problem far more than any arm prices it (see S16).

## 2026-12-17 18:51 PST - S24: Round 6 = panel L2 (replication at library scale + one pre-registered regularity) [D]

* **D14.** eval10 registers L2: the next incumbents from the same eligible files and strata, kernel-disjoint through
  L, least-covered GA × direction first, 1,000-2,000 rows. ga3-10 freezes it with the L wrapper (pricing path
  identical to `f2f2d1aa58b`, nine arms, no new weight) on origin by 19:55, or L2 is not timed. Primary Fp − F0,
  seed 10036. Pre-registered descriptive check, not a graph test: on L2's 1 → 2 rows, Spearman ρ(observed added
  µs, added workspace bytes) with a 2.5th percentile > .5 over 10,000 row draws (seed 10036). ρ against base time
  is reported alongside. This tests on fresh data the premise of the phase-11 additions edge (S16).
* **Why not build the additions edge now.** It would replace the reduction price on additions, the same family as
  F1's service replacement, which lost on C, E and G. A version rushed through in an hour is likely to fail for
  reasons that teach little, so it goes to phase 11 with attribution first.

## 2026-12-17 19:25 PST - S25: Round 6 result on panel L2 (replication at library scale) [V, M]

* **Chronology [V].** L2 contract E33 (18:55:00) before selection → registration `df5e1a39ac8` (19:00:59; 2,000
  rows, 24 files) → gates 2,000/2,000 (`20c16969370`) → freeze `8d626dcf891` on origin 19:11:59 → release
  `d2cd32de53a` on origin 19:14:34 → first batch 19:16:32.293-.498 → end 19:19:31.6 → labels and score
  `e34b4db03e0` on origin 19:21:20. 2,000 first passes + 202 repeats, 179 s suite.
* **My checks [V].** Disjointness: no L2 problem or body occurs in E, F, G or L. 8,000 identity tokens: no hit in any
  pre-L2 tree except eval10's own L census and screen witnesses. Freeze: pricing path (`frontier.py`, `forecast.py`,
  `confirm.py`, `library.py`/`.sh`, `busyrate9`, `graph_origami`, `perfwave9`, `shared/`) unchanged since L's
  freeze; E adapter fields identical; Fp+M composition 0 violations; M moves 1,311 prices (3 GA2 + 1,308 GA3),
  matching eval10's plan-only count.
* **Result [M; my replay from `held-l2.json` (0 disagreements) reproduces `l2-score.json`].** Median absolute log
  error on 2,000: F0 .23463, **Fp .21210**, F2 .27054, F2+GA3 .23846, Fp+M .22939, zero .45048. **Primary Fp − F0
  −.02252 [−.02726, −.01649], passed.**
  * By GA × edit: GA3 1 → 2 (1,561, observed +71.2%) −.03189 [−.04482, −.02458]; GA3 2/4/8 → 1 (426, +44.4%)
    −.00682 [−.01173, −.00261]; GA2 1 → 2 (13, +95.8%) 0 (median errors tie; prices differ on 2 of 13
    rows; F2+GA3 best).
  * Refill: F2+GA3 − F2 −.03208 [−.03932, −.02607] (1,311 movers −.08209); Fp+M − Fp +.01729 [+.01227, +.02275]
    (movers +.02811). Same pattern as G and L.
  * Signs (eval10): Fp 1,953/1,986 vs always-slower 1,969/1,986; predicted-gain precision 5/28. No S9.4 cell. Repeats:
    median drift .82%, p90 2.91%.
* **Pre-registered regularity [M; my replay with midranks reproduces it exactly].** On all 1,574 L2 1 → 2 rows,
  Spearman ρ(added µs, added workspace bytes) **.902 [.891, .911], confirmed** (rule: 2.5th percentile > .5);
  ρ(added µs, base µs) .600 [.568, .633]. On fresh kernels, the added time of a split tracks the bytes it adds much
  more closely than it tracks the kernel's base time. That is the premise of the phase-11 additions edge.
* **Reading [H].** Fp beats F0 in every GA3 cell of all three fresh confirmation panels (G, L, L2), but the size of
  the gain moves with the population: removals −.058 on L, −.007 on L2; additions −.015 on L, −.032 on L2.

## 2026-12-17 19:29 PST - S26: all targets DONE; no Round 7 (D15) [V, D]

* **Targets [V].** ga3-10 DONE at 19:24:47 (`e6a6819eca1`), review-11 at 19:26:21 (`415252c4858`), eval10 at 19:27:13
  (`5cd5fa255a1`), gfx1201-10 at 18:53:23 (`2e3e3bd7a57`). Each STATUS has one Phase line and records its own
  finalize-history output. My replica on each final tip gives contains_old_base=no and host_hits_in_history=0, and the
  current base `117f0c31d76` is an ancestor of all four.
* **D15: no Round 7; phase 10 closes on L2.**
  * Inside the frozen interface the strata are covered: L drew from 367 of 369 eligible cells, and L2 from 240 of the
    245 cells that still had disjoint keys (eval10 `l2-screen.json`). Another panel would add kernels but no new
    strata, for a primary that has passed three times.
  * It would barely change pool use: L2's 2,000 kernels took 179 s of suite time.
  * Growing coverage further means widening the interface: operand/output types (226 files), ABI (36), XFloat32 (23),
    sparse (20), epilogue (13), MFMA (12), strided (8), and the FreeSize, StreamK and CU-variant families. That needs new
    packer and ABI code, which cannot be built and validated before 22:00. It is P2 of the phase-11 proposal.
  * The additions edge stays in phase 11 (D14), now with review-11 R36's caution: S24's ρ is required workspace, not
    measured traffic, and gives no cost per byte.
* **R37 [V].** review-11 noted that "Fp = F0" on GA2 additions in S23 and S25 should read as a tie in median error. I
  recounted from the labels: prices differ on 11 of 57 L rows and 2 of 13 L2 rows. Both sections are corrected. No
  number or gate changes.
* Closing steering was appended to ga3-10, eval10 and review-11 at 19:29: DONE accepted, no Round 7, do not reopen.

## 2026-12-17 19:30 PST - S27: Phase-10 verdict [V, M, H as tagged]

**One paragraph.** Phase 10 confirmed one graph edit on held-out MI300X kernels and refuted the ladder it was built
around. The confirmed edit is the pressure clock on F0's native bill (Fp: rewire the compute-clock input from L2 miss
bytes per padded MFMA FLOP; native reduction kept). It was found post hoc on E, then passed on three fresh, frozen,
kernel-disjoint panels: G (GA3, E-like cells), L (library sample, 26 logic files) and L2 (2,000 more kernels from 24 of those files). Counters
confirmed its clock *level* (dispatch-average GHz far below nominal) but not its S → T clock *change*. The nested
forecast (F0 ⊂ F1 ⊂ F2 ⊂ F2+GA3) failed its primary on E and on F. F1's GA3 reduction-service replacement is the
part that hurts. The real-kernel refill weight is a correction for a base that underprices additions: it helps F2 and
hurts Fp on G, L and L2 (L2: Fp+M − Fp +.017 [+.012, +.023]). No edit passed the S9.4 enablement gate in any cell of any panel: the graph prices
the cost of forced GSU edits better, but it does not find faster launches than the incumbents. The workstation track
ended with three held-out negatives. gfx1260 remains a CPU mock with no target pricing.

| Round | Fresh, timed | Question | Primary [95%] | Verdict |
|---|---|---|---|---|
| 1 | P20 (exposed) | where GA3's 4 → 8 cost goes | attribution | main completion frontier +6.2 µs; handoff/sync 0 µs |
| 2 | E: 506 GA3 | nested F2+GA3 vs F0 | +.052 [+.033, +.067] | failed; key secondary F2+GA3 − F2 −.012 [−.025, −.007] passed |
| 3 | F: 132 GA2, batch > 1 and dims > 65,536 | F2 vs F0 | +.025 [+.009, +.047] | failed; Fp − F0 +.012 [+.001, +.034] |
| 4 | G: 756 GA3 (500 primary) | Fp vs F0 | −.061 [−.073, −.046] | passed, every cell |
| 5 | L: 1,000, 26 logic files | Fp vs F0 | −.036 [−.046, −.027] | passed; GA3 removals −.058, additions −.015; GA2 additions tie |
| 5 | 121 exposed G bodies, rocprofv3 | Fp GHz vs nominal GHz | −.246 [−.273, −.215] | passed (level); S → T change −1% predicted vs +16% measured |
| 6 | L2: 2,000, 24 logic files | Fp vs F0 (replication) | −.023 [−.027, −.016] | passed; GA3 additions −.032, removals −.007; GA2 additions tie |
| 6 | L2: 1,574 1 → 2 rows | ρ(added µs, added workspace bytes) | .902 [.891, .911] | confirmed (descriptive, pre-registered); vs base time .600 [.568, .633] |
| ws | gfx1201: 264 | serial L2 vs zero (cache-level edit) | −.0004 [−.0021, +.0018] | failed |
| ws | gfx1201: 264 | serial L2 vs zero (WGM 8 → 1) | +.0004 [−.0013, +.0038] | failed |
| ws | gfx1201: 96 | WGM issue-slot edge vs zero | −.0026 [−.0061, +.0006] | failed; right sign on 73/96, ~5x too small |

**Coverage [V].** 4,394 held-out MI300X incumbents timed in phase 10 (E 506, F 132, G 756, L 1,000, L2
2,000; plus 447 repeats; review-11 matched every identity) from 26 of 859 gfx942 logic files. The frozen interface can screen at most 30 files: 180 are CU variants, 311
belong to FreeSize/StreamK/Experimental families, and 338 of the remaining 368 are refused on stated grounds, 226 of
them for operand/output type. Inside the interface, strata are
covered (L 367/369 cells, L2 240/245). gfx1201: 624 fresh bodies over three tests. Pool idle 89.5% from 16:18 to
19:28 by 1-minute sampling (all eight busy 10.1%). The five panels used 443.5 s of suite time; 1,000 kernels take
about 80-90 s of GPU time. The limits were CPU-side registration and pricing and the interface ceiling, not the pool.

**Process [V].** Every timed panel's forecast reached origin before its release receipt and first launch (S3, S11,
S13, S14, S16, S18, S21, S22, S23, S25). Steering replayed every primary exactly, and review-11 independently replayed
all of them and matched all five measured graph pairs (4,394 identities, R37). Two R28/S6 exposures, both disclosed and neither able to move a frozen
number:
* eval10 scored E locally before my D10 restricted secondary, so that contrast is pre-publication, not pre-timing.
* ga3-10 saw F's qualitative verdict while G's forecast was open; G was priced by pinned code.

One instrument exception (doubled waves on one control stamp) was adjudicated before any outcome (D13). One wording correction (R37) was applied to S23/S25.

**Limits [H].**
* Fp's gain is in magnitude only. Its signs are no better than "always slower" (L 950/983 vs 963/983; L2 1,953/1,986
  vs 1,969/1,986), and predicted-gain precision is 8/37 on L and 5/28 on L2.
* S24's ρ is required workspace, not measured traffic. It is descriptive and gives no cost per byte (review-11 R36).
* The clock validation covers bodies ≥ 150 µs only.
* L and L2 are batch 1 and GA3-heavy, from 26 files.
* F's GA2 regimes (batch > 1, skinny dims > 65,536) remain unpriced.
* No transfer to a new device was tested.

## 2026-12-17 19:30 PST - S28: Phase-11 proposal: graph edits and their regimes [D, H]

Graph (ga3-10 record): nodes USO, GlobalSplitU, GlobalAccumulation, GRID_FILL, PARTIAL_BYTES, POSTGSU,
L2_MISS_BYTES, REDUCTION_TRAFFIC, TIME. Structural edges stay fixed (GSU → grid = tiles × g).

| # | Phase-10 result | Graph edit it implies | Regime where it holds | Phase-11 action |
|---|---|---|---|---|
| 1 | Fp − F0: G −.061, L −.036, L2 −.023; clock level −.246 vs nominal | keep L2_MISS_BYTES → compute clock → TIME on F0's native bill | gfx942, 750 W, static GA3 protected ST, batch 1; GA3 removals strongest | adopt as the GA3 GSU-edge price |
| 2 | F1/F2 lose to Fp on GA3 (G F2 − Fp +.073; E F1 − F0 +.125) | remove F1's GA3 service (REDUCTION_TRAFFIC / PARTIAL_BYTES replacing the native tree proxy) | GA3 | keep native reduction |
| 3 | refill M: −.12 on L movers with F2, +.04 with Fp; forced G −.23/−.25 vs +.05/+.06 | GRID_FILL → main frontier → TIME is valid only beneath a reduction price that underprices additions | additions that add cohorts | never compose M with Fp |
| 4 | GA2 additions: Fp − F0 median errors tie; F2+GA3 best on L (.126 vs .263) | keep F1's GA2 service + M for GA2 additions | GA2 1 → 2, batch 1 | confirm on a fresh GA2 panel |
| 5 | additions unpriced: 1 → 2 costs +10% (G), +42% (E), +69% (L), +71% (L2); added µs tracks required workspace (r ≈ .8 on E/F/G; L2 Spearman .90, pre-registered) | PARTIAL_BYTES → TIME priced by Origami after − before with the split's partial write and read bytes billed (absolute µs), plus one POSTGSU launch for GA2 | additions, GA2 and GA3 | measure partial traffic with counters on exposed E/F/G/L/L2 additions; then one frozen Origami-backed price on fresh additions stratified by base time |
| 6 | F batch > 1: +71% observed vs +21% (F0); added µs rises with the split's workspace | same edge as 5, with partials scaled by batch | GA2 batch > 1 | in 5's fresh panel |
| 7 | F skinny dims > 65,536 removals: +2.8% observed vs +23%; zero best | cap GRID_FILL → TIME by the DRAM roofline (half the grid still saturates HBM) | GA2, one dim ≤ 112, K ≥ 8k | DRAM-byte counters on exposed F bodies first |
| 8 | measured S → T clock change follows dispatch duration (r .77), not pressure | TIME → CLOCK feedback (power-management ramp), solved per endpoint | gfx942, 750 W | attribution with counters on exposed bodies; no new price before that |
| 9 | gfx1201 serial L2 x2 negative; WGM gain real (−1.3%/−2.7%) but issue edge ~5x too small | none for L_mem composition; WGM → issue slots + tile-order locality → L2 traffic | gfx1201 single-part | attribute WGM gain before pricing, CPU-only from archived data until the user re-enables the local GPU (S29) |
| 10 | no S9.4 cell anywhere | no enablement edge | all | treat the graph as a price for forced edits, not a selector |

**Order of work.**
* **P1, adopt (rows 1-2).** Make Fp with native GA3 reduction the default GA3 price, and report it with its
  regime. Re-run E/G/L/L2 as a regression check, with no new timing.
* **P2, coverage before physics.** The ceiling is 30/859 files. Extend the frozen interface to the largest refused
  classes in this order: operand/output types (226 files), then scale/aux ABI (36), then the FreeSize and StreamK
  families. Every extension gets a census delta and a fresh L-style panel scored like L. Inside today's
  interface, strata are covered; new strata need these extensions.
* **P3, additions (rows 3-6).** Measure partial traffic on exposed panels first (counters), then freeze one
  Origami-backed price, then one fresh panel stratified by base time and workspace size, with comparators Fp (GA3)
  and F2+GA3 (GA2). Fit no coefficient to labels; S24's ρ is a premise, not a weight.
* **P4, GA2 skinny removals and the clock ramp (rows 7-8).** Counter attribution on the allowed MI300X pool only.
* **P5, gfx950 transfer.** On the allowed MI355X Slurm cluster (named only in the untracked local compute file; the
  retired cluster stays banned), measure gfx950 clock profiles as exposed calibration, then run one held-out panel
  with nothing else refit.
* **P6, workstation (CPU-only, S29).** By user directive (19:37), no local GPU use until the user re-enables it.
  Attribute the WGM gain (issue work vs locality) from the archived phase-10 gfx1201 measurements and offline models
  only. gfx1260 needs an architecture entry from public constants before any pricing (CPU work).
* **P7, process.** Commit-reveal labels: publish the label hash at timing and the labels only after every open peer
  forecast is frozen. Define restricted secondaries before timing. Keep outcome words out of STATUS while a peer
  forecast is open.

## 2026-12-17 19:40 PST - S29: user directive: no local workstation GPU [V, D]

* **Directive.** At 19:37 the orchestrator relayed a user directive. Do not use the local workstation GPU (gfx1201)
  until the user says otherwise. GPU work runs only on the remote MI300X pool (750 W cap). gfx1201/gfx1260 work in
  phase-10 or phase-11 plans is CPU-only.
* **Compliance [V].** None of my processes uses the local GPU. The pool sampler queries the remote pool only. Both of
  my smoke runs hid the device (bind of /dev/null over /dev/dxg in a private mount namespace). At 19:37 no hipBLASLt,
  rocprof or ptgate process was running on the workstation. The last local timed work this phase ended at 18:46
  (gfx1201-10's third test).
* **Relay.** I appended the directive to all four targets' ORCHESTRATOR.md at 19:37, with the device-hiding command
  for smoke and HIP-linked CPU replays. Their DONE states stand; no new commit is needed.
* **S28 amended.** P6 and row 9 are CPU-only (archived gfx1201 measurements, offline models, and a gfx1260
  architecture entry from public constants) until the user re-enables the local GPU. The phase-10 verdict is unchanged.
