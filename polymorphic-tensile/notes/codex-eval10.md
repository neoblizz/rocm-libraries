# Phase 10: independent incumbent evaluation

Paths below are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`.

## E1. Contract before launch, December 17, 2026 [decision]

**One edit, one pair per incumbent.** Replayed `tools/perfwave9/panel_e.py:draw`
byte for byte. `2301a8476b9:graph/perfwave9/e-plan.json` SHA-256
`c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc`
has 506 gfx942 GA3 incumbents. At strict USO1 on both sides, change only
the automatic split to the registered `parts` value. Natural → edited:
1 → 2 (128), 2 → 1 (128), 4 → 1 (128), 8 → 1 (122). This is **S → T**, not
the cost relative to USO off or the reverse ratio. Positive means slower.
`tools/eval10/panel.py:strict,jobs` uses `tools/perfwave9/protocol.py:endpoint,bind,validate`
and `schedule.py:command`. Identity comes from the serialized launch, never
from name tokens. No assembly edit: compare CPU packets, then require the live
incumbent, bindings and bitwise gates. No pattern database (`HARNESS_DB` unset).
No substitution or replacement on refusal, no post hoc selection of edits.

**Embargo.** Blind checks return correctness and identity only. No timings,
durations, utilization stream, outcome labels or prices before real-kernel
attribution on exposed bodies and an origin-verified nested peer freeze. Publish
the exact release receipt and ptq freeze before starting any timed worker.
The graph paths and deltas belong to the builder's signed-off forecast, not
the gate. No labels to an open forecaster (review-10 R28).

**Primary.** In registration order, one first-pass strict split observation per
valid body. Compute median absolute error of log latency ratio (natural log)
for F2+GA3 minus the same median for F0. Two-sided percentile interval from
10,000 paired body draws with replacement (`numpy.random.default_rng`, seed
10030 per `eb724354855:sessions/codex-ga3-10/STATUS.md`, replacing the initial
seed proposal before any GPU gate). Difference
of medians within each draw. Pass iff upper 97.5th percentile < 0. Neither
threshold by noise nor pool repeats. Score all arms and report the intermediate
ladder, exact cells and novel typed macros separately as secondary results.

**S9.3.** Take the first `ceil(n/10)` UIDs per exact natural g by ascending
SHA-256 of ASCII `pw10-E-replicate:<UID>` including `0u` (13 per cell).
Repeat on the same devices, fresh process, after an all-primary barrier.
Use eight ABBA/BAAB blocks, four warm + 48 hot per slot. Per run, take
the median of the eight changed/base ratios of two-slot means. Report SD and
the larger arm's median fractional mirror gap (`tools/perfwave9/score.py:measure`,
`tools/splitx/score.py:paired`). Follow the C/D sensitivity rule as *the*
resolution rule (`tools/perfwave9/noise.py:uid_drifts,diagnose`): let d be
the median absolute difference in log ratio across replicated GSU bodies
excluding the current UID. In percentage points, floor = max(mirror,
`(100 + observed_pct) * expm1(d)`). Require strict exceedance. If the primary
effect is below 3% in absolute value require a repeat resolved at its own floor
with the same sign, otherwise unresolved. No confirmation inferred from absence.

**S9.4.** Per model and cell, report sign hits / resolved (a zero call cannot
hit) beside resolved wins / all predicted gains (including misses and unresolved
calls; undefined if none). For a specific incumbent, require predicted latency
saving strictly above twice the between-run floor on the unchanged baseline
(`2 * 100 * expm1(d)` pp, no use of that incumbent's measured ratio), **and**
precision ≥ .8 on ≥ 20 gain calls for this exact cell. Also show precision on
the above-threshold subset. A pooled pass cannot override a local failure.
This is a decision audit, not permission to change production dispatch.

## E2. CPU launch proof [verified, no prices or GPU dispatches]

`tools/perfwave9/build.sh prepare DIR`, then under `orchestration/ptpool.sh
nogpu`, `bash build.sh build` on the primary pool. All six build digests
(including packer `4ecbd7f53178…`, probe `3984b5f80d3d…`) match P12. Use the
unchanged scoped release inputs and host `5ecc792883c` for both endpoints.
`graph/eval10/e-jobs.json:build` binds the toolchain and images; source logic
and release identities are in `graph/perfwave9/e-plan.json:releases,kernels`.
All 1,012 normalized 192-byte main packets passed binding. No helper, no
identical pair. `graph/eval10/e-packets.tsv` SHA-256
`6106666b9d78a84b1258364dc90de291ac64bbf63898ea134996f98cd6ac8bf9`.
The TSV is in plan order, S then T; field 9 is the symbol digest, field 10
is the normalized image. Command replay from `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python3 -B -m perfwave9.panel_e       # requires P12 archived release indices
python3 -B -m eval10.panel inputs > "$HOME/pt-data/codex-eval10/e.in"
# Pool build directory: ptpool.sh nogpu bash build.sh pack < e.in > e-packets.tsv
# Compare output byte-for-byte to graph/eval10/e-packets.tsv; rebuild the manifest:
python3 -B -m eval10.panel jobs
```

**Builder interface, prior to gates.** Use the TSV at `aebd1dfc6a5`,
`tools/perfwave9/protocol.py:bind` with `resolve=eval10.panel.strict`. The
TSV columns (`protocol.py:packets`) are case, arm, natural, gsu, post,
workspace bytes, groups, width, symbol digest, image hex. Request
`graph/ga3-10/held-e.json` like `graph/busyrate9/held-d.json` but strict only:
`methods=[stock,ext,F0,F1,F2,F2+GA3,zero]`, bind plan and packet-stream
digests, 506 `rows[id]` with UID/body, natural/parts, endpoint cycles for
S and T and `delta_pct.gsu_strict.edit` in that order. Include primary,
derivation and graph provenance. Retain `ptq freeze` on the builder branch.
`tools/eval10/gate.py:run,locked` only calls the P12 `probe gate` path;
no telemetry stream or phase timestamps. `transcripts` requires a complete
match to the planned calls (`tools/perfwave9/trace.py:validate`) and no
extra output. `tools/perfwave9/worker.py:runtime,batch` and `stage.py:snapshot`
factor out the shared execution and staging checks, not new model code.

**Preflight correction.** At 66b328c6b04 the link/image check stopped before GPU
acquisition. The plan includes Equality and GridBF as historical exclusions,
not dispatch inputs. Limit the build image manifest to the actual releases
in the 506 rows (`tools/eval10/panel.py:jobs`). New jobs SHA-256
a54e0dedbfa9f60ebf6b8c978f6d027315e6c13bea77180b70909c42a6ece885. After dropping those two unused image
entries from the old manifest, the objects compare equal. No packet change.

**Incomplete attempt, discarded.** At `d41367a66ca` two locked idle checks
failed before launch. Six shards had already started: 381 complete cases,
3,048 gate checks, no timed slots. No conclusion about the cause. Private
`blind/run.json` SHA-256 `9410731de5e807fc5ff21cf5caaf95c018e916de2ea2d3ea1b87fecb6cfe10bb`.
Stopped, no partial admission. Require an all-device barrier before the first
case (`tools/eval10/gate.py:barrier`); recheck availability and start fresh
without weakening any idle check. The job and packet digests are unchanged.

## E3. Blind admission [observed, correctness only]

**506/506**, 1,012/1,012 arms, 4,048/4,048 pattern checks. No exclusions or
replacements. Zero timed slots. `graph/eval10/e-gate.json` SHA-256
`f7e67f00e5b0f8056808d45412de1d173c26657113980c9c47828a64006dace8`,
snapshot `76482539b31`. All eight locked MI300X gfx942 devices: 304 CUs,
SKU M3000100, 750 W, HIP runtime/driver 70226015, clocks under
`run.before,after`. No timestamps, samples, event or host durations. Four
patterns per arm (exact, identical rows, identical columns, general), two
poison initializations, replay and protected-axis checks (`tools/perfwave9/probe.patch:Arm::gate`,
`tools/perfwave9/trace.py:validate_gate,validate`). This is **not** a claim of
general numerical equivalence across two different reduction orders.

From the E2 CPU environment, `python3 -B -m eval10.gate stage NEW_DIR`,
copy the resulting committed snapshot to the primary pool, from its
project subdirectory `PYTHONPATH=tools python3 -B -m eval10.gate run RUN_DIR`.
Eight `orchestration/ptpool.sh run` children; all exited 0. CPU replay only:
`python3 -B -m eval10.gate audit "$HOME/pt-data/codex-eval10/blind2"`.
The exact 506 primaries and 52 replicas still need an independent published
forecast and a release receipt **and** all gates again at measurement.
