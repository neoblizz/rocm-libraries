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
