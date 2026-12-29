# Kintsugi zero-shot Origami libraries: history

A dated record of how the zero-shot process came to be: the original plan, the runs, what their GPU
evaluations measured, the review findings, test results, and the commits and records behind them.
[KINTSUGI_ZERO_SHOT.md](KINTSUGI_ZERO_SHOT.md) describes the process as it is now, and
[KINTSUGI_ZERO_SHOT_RUNBOOK.md](KINTSUGI_ZERO_SHOT_RUNBOOK.md) is the current procedure.

**Nothing here is a step of the current procedure.** In particular, the earlier evaluations ran the
bench's strict verification, and this document reports what it found; the current procedure plans no
correctness test. Kintsugi takes a configuration TensileLite accepts as valid, and a kernel that
computes a wrong result is a TensileLite codegen or validation bug, to be fixed there.

- **Paths** are relative to `projects/hipblaslt/utilities/kintsugi/` unless they say otherwise.
- **Commit pins.** A statement that says "at `0600323`" describes that commit (coverage and the
  check). `8340e7b` (required settings) is its child. "The mechanization pass" is the later work
  that moved the verdict, the freeze and the steps for planning, recording and checking GPU evaluation after the
  build into the code and the MCP.
  §6 lists the commits.
- **Runs.** §2.1 lists the eight builds of a gfx1201 library that this record calls run 1 to
  run 8, in order. The last frozen one, *run 8*, was built before `0600323`'s coverage change
  ([design §3.1][d-3.1]). Where run 8 and the later code differ, the text says so.

---

## 1. Original plan versus what was built

**[plan]** The original plan had six stages:

1. A read guard that refuses reads of existing logic and a file-read audit of access attempts, plus starting kernels enumerated from first principles in the legal kernel space through
   Kintsugi's legality oracle and **parameter-space graph moves**. Types were a hand-listed set
   (fp16, bf16, int8, fp32, fp64 and four 8-bit floats).
2. MAP-Elites over (aspect, arithmetic intensity, CU saturation) niches, one elite per niche.
3. Log-space Sobol sizes plus boundary strata, with an unseen verification sample.
4. Facility-location selection with lazy greedy "which carries the (1 − 1/e) guarantee", combined
   with a minimax/CVaR tail objective (Saturate or DRO weighting), a proven optimality gap, and a
   throughput loss stopping rule with no kernel cap.
5. CPU-only worst-case search with feedback, driven end to end through the real stdio MCP.
6. GPU evaluation of the frozen libraries, and an acceptance checklist.

**Built** (at `0600323`), the process differs in these ways:

- **Problem types are enumerated mechanically** from TensileLite's typed-GEMM table. Each job is checked
  fail-closed against that matrix. Run 8 still used a hand-written list ([design §3.1][d-3.1]).
- **Searched parameters come from the parameter-space catalog; the kernel space is not walked as a graph.**
  `genes.py` gives every kernel parameter of the catalog one role (searched parameter, pinned, excluded). Searched parameter domains
  are the catalog's registries and mutation uses the catalog's probe policies. TensileLite decides
  legality: its derivation, its kernel writer and its library loader for every candidate, and the
  assembler for each feature value ([design §3.3][d-3.3]). Moves over the graph of existing kernels were not built: a
  zero-shot search has no existing kernel to start from.
- **Selection is two-stage** for MI. Saturate gives a worst-case floor, then facility location with
  DRO-style reweighting refines it. Both the floor and the reweighting are heuristics; neither minimax
  nor CVaR is solved directly. There is no global kernel cap ([design §§3.7–3.8][d-3.7]).
- **Stopping and the verdict use the kernel the runtime would dispatch,** by replaying Origami's
  `rank_configs` order. MI selection itself still optimizes the best member of the set; the MAC fallback
  selection replays dispatch ([design §3.7][d-3.7], [design §4.1][d-4.1]).
- **A worst-case round loop** feeds the worst sizes back into the search.
- **The selection check is a fail-closed verdict that controls stopping only.** It is not an
  approximation guarantee, and a library whose selection check fails is still published ([design §1.4][d-1.4]). The
  (1 − 1/e) claim was dropped ([design §3.8][d-3.8], [design §4.3][d-4.3]).
- **Every library must pass the build's own check** (`tensilelite logic --check-all`) before it is
  published.
- **The read guard refuses reads of existing logic and records the access attempts it sees, and a missing or unclean file-read audit for any worker withdraws every library of
  the job.**

**Acceptance criteria.** There are now three criteria over the fresh evaluation sizes
([runbook, step 8][r-step8]). The earlier runbook also proposed a 100 % kernel match, no >5 % regression on at least 8
matched cases (otherwise "inconclusive"), clean CPU suites and an independent review; those remain
policy inputs for the reviewer. That runbook and the original plan also used strict-verify pass
counts, which are not a criterion: a configuration TensileLite accepts is taken as valid. The
plan's other criteria (pooled geomean "clearly above 0.707×", and so on) are historical and differ.

---

## 2. Runs and review findings

### 2.1 Runs

| Run | Symptom | Cause | Fix |
|---|---|---|---|
| 1 | Device build rejected the chip ID | Empty `DeviceNames`; the CPU loader ignores the header | `b6fa506`: chip IDs or `Device 0000`; the build's `logic --check-all` inside the MCP |
| 2 | Device build failed in codegen; fp64 worker exit 255 | Parameter-valid kernels the writer cannot emit; `printExit` | `03f47bd`: in-process `processKernelSource`, catch `SystemExit`, epilogue drop rule (`4ba8351`) |
| 3 | M=1/N=1 no solution; fp32 0.41×; mixed 8-bit measured on shipped logic | Widest-read default + `LeadingFree*`; uncovered sizes silently dropped; flat 1/8 vector rate, lopsided work groups; enum 17/18 not mapped by the logic-replacement script | `ba4abc6`: GRVW searched parameter, narrow-read starting kernels, uncovered = throughput loss 1, LDS-bound vector rate, wider MAC searched parameters; evaluation-side enum mapping |
| 4 | 8-bit 0.87–0.91×; fp32 one kernel everywhere | Narrow copies tie in Origami; MAC fallback picks max TI | `53dd1a6`: `AssertAnySizeLessThan` on narrow kernels; `7c6e4a5`: MAC size predicates, extra rounds for MAC, 64 B/clk/CU |
| 5 | — | Stopped after 3 min 31 s to include `7c6e4a5` | — |
| 6 | Selection checks fail everywhere; fp32 0.656× | Model throughput loss ([design §3.10][d-3.10]); later found 66/364 dispatch mismatches | Stage 3 fixes; run 6 relabelled **evaluation-informed** |
| 7 | fp32 kernels wrote NaN in part of each tile | MAC `ThreadTile % VectorWidth ≠ 0` (C5) | `06aed4a` in TensileLite's validator |
| 8 | Final frozen run (§3.2), a paired follow-up on run 7's evaluation sizes | Missed 23 supported types (hand-picked outputs) | `0600323`: mechanical enumeration plus a fail-closed coverage check |

Runs 1–6 do **not** count as zero-shot: code changes followed GPU looks. Runs 7 and 8 were frozen before
their own evaluation (with the run 7 diagnostic exception in §3.2), but the code they ran was itself
informed by earlier GPU results: the Stage 3 fixes came from the audit of run 6's GPU data, and C5 came
from run 7's (finding C1, partly fixed).

Before the checks moved into code (runs 6 to 8) the state `succeeded` did not mean success, and the
client had to read the outcome, scope, coverage, audits and selection checks itself. The run 8 client
also predates the job's coverage check and did not call `kintsugi_problem_type_support`.

### 2.2 Independent review findings (run 6/7) and resolutions

| ID | Finding | Status |
|---|---|---|
| C1 | Final experiment had prior access to evaluation results | Partly fixed: runs 7 and 8 frozen before their evaluation; run 6 relabelled evaluation-informed. Run 8 reused run 7's evaluation sizes; same operator |
| C2 | CPU dispatch model ≠ runtime dispatch (66/364) | Fixed (`4cf41d5`): runtime config and profile, occupancy tie-break. Measured agreement 468/468 (run 6 replay), 1,291/1,302 (run 7), 1,299/1,302 (run 8) |
| C3 | Acceptance predicate could pass a result above a limit | Fixed (`cf0ead3`): one predicate, `certificate_verdict`, with stop labels. It controls stopping, not publication ([design §1.4][d-1.4]) |
| C4 | bf8-output strict-verify failures only in zero-shot | Diagnosed as data-dependent output rounding; failures excluded; sign-off open |
| C5 | **Found in Stage 3** (run 7 GPU): MAC `ThreadTile % VectorWidth ≠ 0` writes NaN | Fixed in the generator (`06aed4a`); generator-pinned test data re-recorded (`d3bc923`) |
| M1 | Guard cannot enforce every isolation claim (including bypass by realpath or byte paths) | Partly fixed: realpath and byte paths, built-library names denied everywhere, earlier jobs denied, withdrawal on a failed file-read audit. Not done: a namespace sandbox, `dir_fd`-relative opens, per-process cwd in the trace audit |
| M2 | fp32/fp64 (non-MI) binding returned unsupported scores | Fixed / disclosed: MI utility requires `mi_known`; MAC stays roofline-scored and exploratory |
| M3 | Verification split reused; tiny-dimension coupling | Mostly fixed: disjoint splits, M = 1 sampled. Residual: unseen still decides stopping ([design §3.4][d-3.4]) |
| M4 | Round loop dropped focused elites, double counted, stopped at a limit | Fixed: joint dedupe, elites merged, two-flat-rounds stop, "resource cutoff" label |
| M5 | fp32 TT band search described wrongly; 24-band bound | Disclosed: fp32 TT **did** use 2 bands ([design §3.7][d-3.7]); the 24-band local cap remains |
| M6 | Changed comparison set hid an int8 regression | Fixed: joined comparisons only |
| M7 | Prescribed scorer could not run the feature | Fixed: `RANK_PARITY` and `rank_order` required. (The capability field meant to report this is not exposed; [design §8.2][d-8.2]) |
| M8 | Node-local staging during the GPU build | Disclosed; digests logged; owner sign-off needed |
| M9 | GPU tests covered a sample of sizes above the limit and 9/36 libraries | Fixed for runs 7 and 8: all 36 pairs |
| N1, N2, N4 | Greedy/CVaR wording, MILP dual bound, analysis completeness | Fixed |
| N3 | MCP metadata disagrees with the job (pool, 80 %, 600 s notes) | Open |

The coverage work had its own review: 1 Critical, 5 High and 5 Medium findings, all valid. They covered
assembler errors read as refusals, a check of path presence only, complex wrongly excluded, missing variants,
NN×4 extrapolation, codegen without assembly, missing bf16 `B1k` shapes, MCP substitutes, and inconsistent
scopes. All are resolved in `0600323`.

---

## 3. GPU evaluation of the earlier runs

Every GPU step runs **after** the freeze. The libraries are copied, never edited, and no result returns to
the run that produced it. For the runs reported in this section (through run 8 and the product-set evaluation) none of this was
in the MCP or the committed package; it was scripts plus a runbook. The planning and checking steps are
now tools ([design §6][d-6], [design §8.2][d-8.2]); [the runbook][runbook] gives the current procedure. The GPU runs themselves stay outside the MCP.
Those runs also ran the bench's strict verify, and this section reports what they found. The current
procedure plans no correctness test ([runbook, step 9][r-step9]).

### 3.1 Procedure (evaluation sizes and comparison with shipped hipBLASLt)

1. **Challenge sizes.** The size generator script refuses to run unless the `FROZEN` marker
   exists (override `--allow-unfrozen`), and derives its seed from `sha256(domain | sha256(libraries.sha256))`.
   Per (type, layout) pair the set holds, with overlapping tags:
   - **sealed:** 16 log-uniform draws plus 4 boundary-strata draws, capped at
     MNK ≤ 2³⁷ and an fp64 footprint ≤ 14 GiB;
   - **sizes above the limit:** up to 4 worst-case sizes above the limit named in the synthesis records;
   - **continuity:** the 12-25 run's sizes, on one layout per type;
   - two extra C4 neighbours and four fresh int8 cases.

   That makes 1,302 cases per run. 1,268 are **primary** (both sides pass strict verify), so primary
   eligibility depends on observed results.

   **Run 8 reused run 7's evaluation sizes.** The two size manifests are byte-identical and
   name run 7's domain, list digest `f2e4e0ea…` and seed `2a93c508…`; run 8's own list digest is
   `78e246df…`. C5 had been found by run 7's evaluation of this set. All 144 measured cases at sizes above the limit are run 7
   sizes above the limit; 123 of them also appear in run 8's recorded final lists of sizes above the limit (112 MI, 8 fp32, 3 fp64), which keep
   at most eight per library. Run 8 is therefore a **paired follow-up after a generator fix**, not an
   independent blind test. Under the **future protocol**, each job's evaluation sizes are drawn from its own
   frozen libraries (step 9 of [the runbook][runbook]).
2. **Two trees** are built from the same source, differing only in the supported types' gfx1201 logic.
   The script that replaces the logic files must walk every CU and chip-ID variant directory of the arch.
   - The mixed 8-bit enums 17/18 must map to per-operand 15/16. Run 3 missed this, and those types
     silently fell back to shipped logic.
3. **Strict verify (these runs only).** Every case was run with `--verify_strict` (3× on `repeat`
   cases).
4. **Timing.** Every case is timed, including failures: five interleaved `--adaptive` repetitions per
   side, alternating variant order. Per case, the ratio is
   `median(GFLOP/s_zs) / median(GFLOP/s_shipped)`.
   - Fixed `-i 48 -j 4` was bimodal, with up to 29 % spread, and noise decided fast kernels.
   - The 5 % spread test (`(max − min)/median ≤ 0.05` on each side) is a **sensitivity analysis**, not a
     veto: 60 primary cases exceed it.
5. **Analysis checks** (run 7's script, reused for run 8): completeness (one or three verifies and five
   numbered timings per side), identical options and problem on both sides, UID ownership and stability
   (timing UID = verify UID, from the right library), and strict-verify status. Fallbacks and
   no-solution are reported separately.
6. **Aggregates.** Each (type, layout, M, N, K) case has equal weight; per type and pooled, the geomean
   `exp(mean(log ratio))`. Cross-run comparisons are **only joined** on identical cases (finding M6).
7. **Kernel match:** replay the runtime's pick (`rank_configs`' own order, [design §6][d-6]) on the CPU and compare
   with the launched UIDs ([design §3.5][d-3.5]).

**Hardware.** Run 8 ran on historical gfx1201 nodes. The first-repetition device names across the 36
pairs were 3 R9700, 3 RX 9070 XT and 30 generic "AMD Radeon Graphics"; the run did not restrict itself to
one SKU. (The 32 GB-only restriction applies to the product-set evaluation, §3.3.) The run 8 job script records
exit status and does **not** retry automatically. Relaunching signal deaths only is a suggested policy
for future runs: about 4 % of local workstation bench launches die from signals, and one cluster node
once hung at its first verify (900 s time-out).

### 3.2 Run 8 results, and how to read them

**Synthesis summary.**

- 36/36 libraries accepted by the loader and build check ([design §1.4][d-1.4]), 4,532 kernels in total, **0 passing
  selection checks**.
- All 28 MI libraries contain exactly the same kernels as run 7, since the C5 fix affects only MAC kernels.

| Type | NN | NT | TN | TT | Total |
|---|---:|---:|---:|---:|---:|
| fp32 (MAC) | 7 | 4 | 4 | 5 | 20 |
| fp64 (MAC) | 7 | 3 | 7 | 7 | 24 |
| fp16, bf16 (each) | 149 | 140 | 143 | 174 | 606 |
| int8 | 153 | 138 | 139 | 146 | 576 |
| fp8, bf8, fp8×bf8, bf8×fp8 (each) | 169 | 146 | 175 | 185 | 675 |

**Selection checks: 0 of 36 pass.**

- **MI (28 libraries):**
  - unseen worst throughput loss 0.122–0.303 and p95 0.024–0.049; 8 of 28 meet p95 ≤ 0.03;
  - training worst ≤ 0.05;
  - worst-case throughput loss 0.187–0.343, with 424–524 sizes above the limit;
  - 0 unserved sizes;
  - stops: 18 resource cutoff, 10 no progress.
- **MAC:** On unseen sizes, worst throughput loss was 0.783–0.896 (roofline). The worst-case search found 2,346–3,427 sizes above the limit.

**Audit** (evidence for this run only; [design §6][d-6] describes the limits of the guard).

- strace: 1,270,361 trace lines, 6,685 processes, 4,773 distinct paths, 0 reported violations or denied
  metadata touches.
- Guard: 1,075 server events and 11,242 worker events, 0 violations.
- YAML files opened: 37, all of them the job's own YAMLs or TensileLite's `known_bugs.yaml`. Nothing was
  withdrawn.

**Freeze.** 2026-12-26 02:30:12 PST, synthesis commit `06aed4a`, list hash `78e246df…`. The GPU build of
the evaluation started at 02:37:46 PST, checked against scheduler accounting with the cluster clock
offset converted.

One **run 7** diagnostic GPU job was allocated *during* run 8 synthesis. It was cancelled after 7 s of
staging, before any GPU work, and resubmitted after the freeze. There is no evidence that any result
entered run 8's synthesis.

**GPU results** (UID-isolated geomean, zero-shot over the shipped library of the base tree `2ddf46d`, not
the latest `develop`; recomputed from the per-size records):

| Population | Cases | Distinct MNK | zs / shipped |
|---|---:|---:|---:|
| All timed | 1,302 | 840 | 1.104619 |
| **Primary** (both sides pass strict verify) | 1,268 | 829 | **1.111353** |
| Primary without fp64 | 1,124 | 742 | **0.998589** |
| Primary with spread ≤ 0.05 on each side (sensitivity) | 1,208 | 813 | 1.118242 |
| Fresh evaluation sizes (primary) | 710 of 720 | 710 | 1.183687 |
| Known failing sizes | 144 of 144 | 66 | 1.046792 |
| 12-25 continuity subset | 409 of 432 | 48 | 1.019727 |
| MI types only | 980 | — | 1.066863 |
| FP32 / FP16 / BF16 only | 432 | — | 0.929910 |

| Type (primary) | zs / shipped |
|---|---:|
| fp32 | 0.637 |
| fp64 | 2.562 overall; 0.417 on its cases at sizes above the limit; one NT case at 0.10× |
| fp16 / bf16 | 1.104 / 1.144 |
| int8 | 1.063 |
| fp8 / bf8 / fp8×bf8 / bf8×fp8 | 1.068 / 1.012 / 1.030 / 1.045 |

The fp64 ratio is not uniform zero-shot strength. The shipped gfx1201 fp64 logic is small (1–2 Equality
solutions per layout), an open PR (#18329) replaces it, and on cases at sizes above the limit zero-shot fp64 is far slower
than shipped.

**Joined comparisons** (geomean before → after on the matched cases):

| Comparison | Matched cases | Before → after |
|---|---:|---|
| 12-25 baseline → run 8 | 364 | 0.706098 → 1.029595 (8-bit types 0.55–0.58 → 0.95–0.97) |
| fp32 only, 12-25 → run 8 | 48 | 0.629 → 0.669 |
| int8 only, 12-25 → run 8 | 4 | 0.872081 → 0.769186 (too few to call) |
| Run 6 → run 8 | 409 | 1.037501 → 1.019727 |

The 12-25 baseline itself was 0.707388 over 366 eligible cases; against run 8, 45 cases became newly
eligible and 2 were lost.

**Strict verify.**

- Of 1,302 cases, 24 failed on both sides, 6 only on run 8 and 4 only on shipped (30 against 28). This
  misses the plan's "no worse than shipped" criterion; for fp8 alone it was 4 against 1.
- The 6 run-8-only failures are bf8-output cases, each with one bad element, one 8-bit output step off.
  - The alternate-initialization evidence comes from **run 6 and run 7 builds**, not from direct reruns
    of all six run 8 failures. The run 7 repeat (six cases) passed with exact `rand_int` data, and
    shipped failed some of the same sizes with `trig_float` data. That repeat included fp8×bf8 NT
    3671×127×11197 (which fails on both sides in run 8) and omitted fp8 TN 4096×11008×4096, which the
    run 6 diagnostic covered.
  - The MI kernels are identical between run 7 and run 8, which is why the run 7 diagnosis carries over.
    The pre-conversion accumulators were never reconstructed.
  - Diagnosed as data-dependent output rounding (C4). The failures stay excluded from the primary
    population, and sign-off remains open.
- fp32 passed 144/144 after the C5 fix.
- The bench's `validation.failures` counts checks, not elements.
- Only **731** distinct new UIDs were launched across all cases (718 on primary cases) out of 4,532
  generated kernels. Most generated kernels have never run on a GPU; this is the size of the missing
  per-kernel sweep.

**How to read run 8.**

- On the old base tree, a CPU-only, no-existing-logic pipeline is near parity with tuned shipped logic over
  the MI types (1.067×) but below it on FP32/FP16/BF16 together (0.930×).
- The pooled 1.111× is carried by fp64; without fp64 it is 0.999×.
- It is behind on fp32; the unvalidated roofline is the leading hypothesis.
- It does **not** show a throughput loss bound, because no selection check passed.
- It covers 9 of 32 supported gfx1201 types (36 of 138 required pairs).
- The evaluation sizes were not fresh (§3.1).

### 3.3 Second evaluation: the product out-of-box test set

This evaluation asks a different question: how run 8 scores on the product dashboard's own out-of-box
test set, measured the way the product team measures it.

**Setup.**

- **Baseline:** `develop` @ `67fd6617fcc` ("dev"), and dev plus the open gfx1201 logic PRs #16616,
  #17104, #18438 and #18446 ("devpr"). #14975 was tested separately.
- **Variant zs:** develop with its 60 gfx1201 logic files for run 8's problem types replaced by the 36 frozen
  files. It is timed with the **identical dev binary**, so only `HIPBLASLT_TENSILE_LIBPATH` differs.

**Method.** A dashboard-**informed adaptation**, reconstructed from the workbook, dashboard pages and
stored per-row runs; the product harness was not available:

- `--algo_method heuristic --requested_solution 1`;
- alpha 1, beta 0;
- `--rotating 512`;
- `--initialization trig_float`. This is an owner instruction; it is not recorded in the database;
- `--cold_iters J --iters J`, with J per row from an inferred rule:
  `J = max(1, ⌈100 ms / (max(T_compute, T_memory) + 6 µs)⌉)` with, in seconds,
  `T_compute = 2·m·n·k·b / (ops_per_clock_per_CU · 2.35e9 · 64)` and
  `T_memory = b·(m·k·s_A + n·k·s_B + m·n·s_D) / 644.6e9` (batch b, element bytes s; 256/1024/2048
  ops/clk/CU for f32/f16/f8, R9700 constants).
  - These constants are **inferred**: with MI355X constants the rule reproduces only 21 of 3,650 stored
    counts.
- flush off, host timer, 128 MiB workspace, clocks not pinned.

**Measurement.**

- One process per row per variant, back-to-back on the same GPU in rotating order.
- R9700 32 GB nodes only.
- Each job had to prove which library it loaded (`HIPBLASLT_LOG_LEVEL=4` plus digests).
- UID isolation as in §3.1.
- Environment hygiene: the `TENSILE_*`/`HIPBLASLT_*` selector variables were unset and logged
  explicitly from Stage 3 of that evaluation on.

**Metrics.**

- Per-row `r = GFLOP/s_zs / GFLOP/s_base`, aggregated by geomean.
- p10, p50 and p90.
- Win/tie/loss at ±2 %.
- A "flip" means >5 % faster in one pass and >5 % slower in the other.

**Results (primary pass).** Of 4,910 rows, 3,520 were measured. The headline is **unfiltered for
correctness**: it includes every one of the 2,300 FP32/FP16/BF16 timing rows (575 per transpose).

| Scope | Rows | zs/dev | zs/devpr | devpr/dev |
|---|---:|---:|---:|---:|
| Run 8 scope (FP32, FP16, BF16), all timed | 2,300 | **0.895846** | 0.894208 | 1.001832 |
| FP32 | 700 | 0.753 | 0.753 | 1.000 |
| FP16 | 800 | 0.969 | 0.967 | 1.003 |
| BF16 | 800 | 0.963 | 0.961 | 1.002 |
| TF32X3 (same fp32 logic) | 700 | 0.760 | 0.760 | 1.000 |
| F8 A/A control | 520 | 1.000 | 0.881 | 1.135 |

- **F8 is a control, not a result.** Run 8's f8 library writes bf8, so zs served the product set's F8 rows (f8→bf16)
  with develop's logic. The F8 A/A control shows the ±2 % tie band is meaningful: 514 of 520 rows fall in it.
- **Distribution (zs/dev, 2,300 rows):** p10 / p50 / p90 = 0.700 / 0.917 / 1.088; at ±2 %, 382 wins, 314
  ties and 1,604 losses.
- **Not measured:** 100 FP32 and 100 TF32X3 rows (device out-of-memory). TF32X1 and the MX types had no
  solution on develop in representative probes.
- **Pattern:**
  - long-K FP16/BF16 wins: category 9 ("large K, very small M and N") is 1.288× including FP32, with
    FP16 1.489× and BF16 1.480×; single rows reach 3–5×;
  - 5–15 % losses on large square and batched shapes;
  - FP32 small and skinny rows at 0.18–0.31×. Run 8's FP32 library has 4–7 solutions per transpose against
    develop's 78–83.
- **Robustness:**

  | Variation | Rows | zs/dev |
  |---|---:|---:|
  | Primary (all timed) | 2,300 | 0.895846 |
  | `--flush` on | 2,300 | 0.903404 |
  | ⌈J/5⌉ warm-up | 2,268 | 0.896558 |
  | Both sides pass strict verify | 1,455 | 0.922026 |

  Selections were identical across passes.
- **Correctness** (strict verification against dev, same 2,300 rows):

  | Outcome | Rows |
  |---|---:|
  | Both pass | 1,455 |
  | Both fail | 81 |
  | Only zero-shot fails | 10 |
  | Only dev fails | 2 |
  | Unverified | 752 |

  - All 752 unverified rows were non-wins (geomean 0.843487), so filtering to verified rows raises the
    ratio.
  - Of the 382 timing wins, 349 passed on both sides, 31 failed on both, and 2 (rows 592 and 594) failed
    only with zero-shot.
  - The 10 zero-shot-only failures are FP32 at M or N = 1 with very long K. Their norm error is
    1.5–4.4·10⁻⁵ against a 10⁻⁵ limit; develop's is ~10⁻⁶. "Accumulation order" is a hypothesis.

**Why the two evaluations disagree in sign** (1.111× against 0.896×):

- **Type mix:** the product set has no fp64 (which carries run 8's pooled ratio) and no int8 or bf8. Restricted to
  FP32/FP16/BF16, run 8 was already below parity on the old base (0.930×, 432 cases).
- **Size mix:** the product set is heavy in large, batched and skinny shapes.
- **Baseline:** develop at `67fd6617fcc` against the old base tree `2ddf46d`.

Size mix, verification filters, devices, methods and baseline all changed together, so the two
experiments cannot isolate the effect of the newer develop. Both agree that fp32 is the weak type.
What is still missing is a full GPU evaluation on freshly drawn evaluation sizes across all supported types against current
baselines.

**Lessons from running it.**

- Develop's bench has no `--output_json`.
- `--flush` takes no value, so `--flush true` made a whole pass exit 255 while Slurm reported COMPLETED.
- The bench exits 0 on `NO solution found!`, so classify by text, not by return code.
- Rank extremes only after balanced repeats: a 10.8× "maximum" was one slow develop run.
- Attempt every row rather than excluding by modelled memory: 64 of 264 "too large" rows ran.

---

## 4. Moves into the MCP or code: status

1. **Job verdicts:** done (`driver.verdict`, `driver.final_verdict`, job state `checks_failed`).
   `eligible_for_promotion` is not set by synthesis; `kintsugi_acceptance_check` answers it.
2. **Reject what the build ignores, echo the effective request:** done (N3), including durations, caps
   and batch counts in any wording, and the effective request sealed in the frozen record.
3. **Scorer check:** done (`origami_ranking`, `device_profile`). The native `runtime_profile_source`
   reports the record, its kind and the Origami factory; only a `properties` record reads `matches_runtime`,
   so a nominal profile passes the acceptance check's `device_profile` check only with a passing
   replay of the kernel selection. Every acceptance check needs that replay to pass (the `kernel_match` check).
4. **Freeze record and check:** done (automatic freeze, `kintsugi_freeze_check`). A job whose build checks failed is
   frozen with its verdict; the evaluation plan then needs its reasons acknowledged.
5. **Limits as fixed defaults in the record:** done (`provenance.limits`).
6. **External audit:** the session record and the strace review CLI are done, with the review bound to
   the job's processes; a sandbox or mount-namespace mask is deferred (environment-dependent; it would
   cover only the named roots).
7. **`kintsugi_evaluation_sizes`:** done. Recording the worst-case samples so that they can be excluded
   too is left to the shape-domain work.
8. **GPU evaluation after the build:** plan, receipt, stored result sets and re-derived results done, CPU only. The
   GPU run itself stays outside. The default methodology, its overrides and its record in the plan
   and the results are done ([design §7][d-7]).
9. **Required settings** ([design §6.1][d-6.1]): implemented in `8340e7b`. A GPU build and timing run with a pin and
   attached patterns, and a re-run of the omitted-settings regression, remain (GPU).
10. **Statistics:** done (final test sample, dense/local sizes above the limit, missing scores).
11. **Coverage housekeeping:** matrix cache, `variants` option and the bench list from `coverage.covered`
    are done. Conversion forms are now generated from the API's own compute-input rules
    (`axes.api_storage`, pinned to `tensile_host.cpp` by a test), one operand and both; swizzled forms
    are filtered by `validateMatmulSwizzleArgs`. Forms are built on request ([design §3.1][d-3.1]).
12. **Stale text:** done.

---

## 5. Test results

**Tests at `d3bc923`** (CPU):

| Suite | Result |
|---|---|
| TensileLite Kintsugi | 524 passed |
| utilities/kintsugi | 702 passed, 58 skipped |
| Browser tests | 57/57 |
| TensileLite unit subset | 7,149 passed; 6 environment failures (`rocisa.code` import in gfx1250 `_extops` subprocesses) |

At `8340e7b` the work on required settings re-ran only `utilities/kintsugi`: 773 passed, 58 skipped (43 in
`tests/test_always_on.py`).

The mechanization pass (after `9ee8eda`) re-ran `utilities/kintsugi`: 892 passed, 58 skipped, with the
new MCP-surface tests in `tests/test_mechanized.py` (CPU fakes; they show each step happens and each
violation fails closed), `test_trace_audit.py`, `test_certificate_stats.py` and
`test_coverage_cache.py`. Its review added `test_zero_shot_request.py` and `test_zero_shot_cli.py` and
extended the others with the cases an adversarial review reproduced: 1,046 passed, 58 skipped. After
the evaluation was reduced to timing (no sweep or verify step): 1,032 passed, 58 skipped. The flow
was also run once end to end on the CPU through the stdio server under `strace`, for one fp32 build
on gfx1201 with result rows built from the replay (no bench, no GPU): the freeze reconciled the real
libraries, the replay of the kernel selection agreed on 165/165 cases, and `attest` tied the trace to the job and
found it clean. The plan, record and acceptance steps were repeated on that frozen job with the
timing-only evaluation. That job is `checks_failed` (its selection checks fail), so it cannot
pass the acceptance check.

The Origami `test_formocast.cpp:666` failure for some Catch2 seeds is pre-existing.

---

## 6. Commits

**Commits:**

| Commit(s) | Content |
|---|---|
| `440ae1a` … `7c6e4a5` | Original series |
| `4cf41d5` | Replay of the runtime's kernel selection |
| `cf0ead3` | Verdict, splits, throughput loss of the dispatched kernel, guard |
| `06aed4a` | C5 |
| `d3bc923` | Pinned test data |
| `0600323` | Coverage and its check |
| `8340e7b` | Required settings |

[d-1.4]: KINTSUGI_ZERO_SHOT.md#14-what-built-does-and-does-not-mean
[d-3.1]: KINTSUGI_ZERO_SHOT.md#31-architecture-problem-type-enumeration-and-the-problem-type-coverage-check-coveragepy
[d-3.10]: KINTSUGI_ZERO_SHOT.md#310-the-round-loop-and-the-verdict-of-the-selection-check-synthsynthesize
[d-3.3]: KINTSUGI_ZERO_SHOT.md#33-legal-kernel-space-and-the-starting-kernels-genespy-synthpy
[d-3.4]: KINTSUGI_ZERO_SHOT.md#34-shape-sampling-shapespy-synthesismake_sizes
[d-3.5]: KINTSUGI_ZERO_SHOT.md#35-scoring-origami-roofline-and-runtime-dispatch
[d-3.7]: KINTSUGI_ZERO_SHOT.md#37-selection-efficiency-saturate-facility-location-selectpy-synthesischoose
[d-3.8]: KINTSUGI_ZERO_SHOT.md#38-statistics-and-bounds-of-the-final-set
[d-4.1]: KINTSUGI_ZERO_SHOT.md#41-what-each-number-means
[d-4.3]: KINTSUGI_ZERO_SHOT.md#43-what-holds-and-what-does-not
[d-6]: KINTSUGI_ZERO_SHOT.md#6-enforced-by-codemcp-versus-prompt-or-runbook
[d-6.1]: KINTSUGI_ZERO_SHOT.md#61-required-settings
[d-7]: KINTSUGI_ZERO_SHOT.md#7-the-default-evaluation-methodology
[d-8.2]: KINTSUGI_ZERO_SHOT.md#82-tools
[r-step8]: KINTSUGI_ZERO_SHOT_RUNBOOK.md#step-8-write-the-acceptance-criteria-before-any-gpu-job
[r-step9]: KINTSUGI_ZERO_SHOT_RUNBOOK.md#step-9-draw-the-evaluation-sizes-and-publish-the-plan
[runbook]: KINTSUGI_ZERO_SHOT_RUNBOOK.md
