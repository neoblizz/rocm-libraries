# Batching incumbent bitwise gates on eight MI300X GPUs

**Verdict:** use batching for validation throughput: **4,645 → 32,294 sampled
problems/hour (6.95×)**. Mean reported GPU use **fell from 5.87% to 1.88%**.
This is not a utilization win or a faster GEMM. The separate replay matched
all 684 checks. The broad panel did not, even with the unchanged worker.

## What changed

**Frozen prediction.** `graph/edits/codex-poolbatch-replay.json` at `901fee6fea5`
rewires the validation graph's process → library-load → wall-time path only.
On 256 rows with 247 incumbents, `256 + 4 × 247 = 1244` bench starts become
`8 GPUs × 2 libraries × 2 phases = 32`. Assuming startup was 55% of wall time
gave a predicted 0.464 time ratio before overhead, hence the target of at least
2× throughput, higher mean GPU use and zero check changes. This is not a
kernel cost model, training observation or kernel selection rule.

**Verified implementation.** Paths below are relative to `orchestration/libsample/`
unless otherwise noted. `libsample_worker2.py:incumbent,uniform` remains the
unchanged reference. `libsample_batch.py:problem,gates,bench,run_chunk,main`
groups up to 32 input rows at a time by library (bf16 Equality, f16 GridBased),
uses the installed client's `hipblaslt_gentest.py` to translate YAML to binary
and runs `hipblaslt-bench --data` twice per populated group with incumbents:

1. Request one heuristic solution per original problem. Compute wave-1 axis
   predictions from each returned name **before** submitting any checks.
2. Pin its index for row and column checks with USO off and on, `norm_dist`,
   one iteration, zero cold iterations. Check each result against discovery
   (shape, transpose, data types, index, UID and full name). No fallback solution.

`libsample_batch.py:parse,discover,predict,score` preserves `FAIL` as data,
marks skips invalid and accounts for no-solution diagnostics without shifting
the next problem. Missing gates or identity mismatches abort. The worker
restores shard order. `t0` is group start and `dt` amortized group time, **not**
a per-kernel measurement. The client loops over records in
`projects/hipblaslt/clients/bench/src/client.cpp:hipblaslt_bench_datafile`;
unique case names prevent identical binary records from being deduplicated
(`projects/hipblaslt/clients/tests/hipblaslt_gentest.py:write_test`).
No library, code object, tuning or dispatch policy changed.

## Measurements, 2026-12-17

Same primary machine, ROCm 7.2.0, eight gfx942 MI300X, SKU M3000100,
750 W each. Per-run `ptpool.sh meta` snapshots include clocks; these are
pre-run observations, not fixed frequencies. Same bench SHA-256
`f35e9102abdd5f4ceab0ddb5cf4a85c5f3626643e074683c986361a63ef1bbcf`
and libhipblaslt.so `2577e057961c6c44cc123f0ffba6f2b3491e85e099fcca078719d2a396089bbe`.
Wave-1 worker SHA-256 `b84abffd1654be08a8c2ee6c0d11b81a91acc69e0ea9f2c3b18cfe0d60ce0d3b`;
batch worker `bb9b2e6da31e451b9e5fb3d6f3bf67fcd4ed466d3ae4e8f234af355d44ab2509`
(`ae7fba43743`). `pool_replay.py:prepare,measure,compare` is the measurement
and audit path. Each mode ran on the same 32 problems per GPU, positions
`[:192:6]` from each original shard, in baseline/batch then batch/baseline order.

Throughput means sampled problems per hour (wave-1 “kernels/hour”), **not**
unique UIDs, launches or successful checks. Wall spans barrier release through
last worker completion, including client startup and YAML generation, excluding
staging, lock wait and metadata. All eight locks stay held through the tail.
Mean use and percent at zero include all eight devices, including early finishers,
from repeated `rocm-smi --showuse` calls with 0.3 s between calls. Short busy
intervals can be missed; this is management telemetry, not a hardware-counter
measurement. Raw `use.jsonl`, worker outputs, metadata and differences are
under `~/pt-data/codex-poolbatch/{base1,batch1,batch2,base2,hold1}/`.

| 256-row run | Wall s | Rows/h | Mean use | Zero-use samples | GPU samples | Checks matching wave 1 |
|---|---:|---:|---:|---:|---:|---:|
| Reference 1 | 201.132 | 4,582 | 5.81% | 8.30% | 2,904 | 965/988 |
| Batch 1 | 28.476 | 32,364 | 1.71% | 43.49% | 384 | 963/988 |
| Batch 2 | 28.600 | 32,224 | 2.06% | 42.93% | 368 | 965/988 |
| Reference 2 | 195.716 | 4,709 | 5.92% | 4.18% | 2,800 | 963/988 |

Source: `orchestration/ledger/ledger.jsonl`, both `codex-poolbatch-baseline`
and both `codex-poolbatch-batch` entries. Equal-weight run means ± sample SD
(n=2): 4,645 ± 90 vs 32,294 ± 99 rows/h; mean use 5.87 ± 0.08 vs 1.88 ± 0.25
percentage points. Mean zero-use fraction rose 6.24% → 43.21%. The reference
was 6.3% below the historical 4,956 rows/h (`libsample_mi300x_wave1`); the
brief's ~3.8% historical mean was not reproduced on this smaller panel.
Use the matched measurements, not the historical figures, for the comparison.
Shorter CPU/process overhead is consistent with the speedup, but these
samples cannot separate startup GPU work from useful validation work.

Each of the four runs matched all statuses and identities (243 fully gated,
4 invalid with 8 skipped checks, 9 without incumbent). The 494 USO-on and
327 predicted-preserved USO-off outcomes matched every time, including skips.
All flips were among the other 167 USO-off checks; only `observed` and
`axis_exact` differed after excluding time fields. In table order, wave-1
pass→FAIL / FAIL→pass counts were 11/12, 10/15, 12/11, 11/14. The hypothesis
of exact broad replay is rejected. The protected-axis result is unchanged.
Audit: `pool_replay.py:compare` on the saved outputs against `res*.jsonl`
(verified identical by ID to the 1,568 tracked wave-1 records).

## Exact replay and its limit

**Measured:** the independent replay was frozen at `ae7fba43743` *after*
seeing the broad panel, before running any of these disjoint problems in
the new worker. `pool_replay.py:holdout,prepare` excludes the broad panel,
then takes all f16 TN problems plus large cases with K ≥ 8192, larger output
dimension ≥ 16384 and smaller ≥ 512. No pass/fail filter. This targets a
stable layout and cases with many opportunities to observe a broken axis.
All **171/171 records** agreed with wave 1 excluding timestamps and elapsed
time; **684/684 checks** matched (678 pass, 4 FAIL, 2 skip), including only
four unprotected checks. This is a replay control, not an unbiased estimate
of general exactness or a holdout for fitting kernel costs. Source:
`orchestration/ledger/ledger.jsonl`, kind `codex-poolbatch-batch-holdout`.

**Verified fact:** `projects/hipblaslt/clients/common/src/hipblaslt_init_device.cpp:1101`
draws a fresh `std::random_device` seed for `norm_dist`; wave 1 did not record
the matrices or seeds (`libsample_worker2.py:uniform` and output records in
`orchestration/ledger/libsample_mi300x_wave1.jsonl`). **Hypothesis:** whether
different summation orders actually round differently on an unprotected axis
depends on these fresh inputs. Flips with the original worker are direct
evidence against treating this as a deterministic exact-axis label. They do
not prove the cause of each flip. Preserve the discrepancies; do not retry
until they disappear. An exact all-problems regression test would need
reproducible inputs in both arms from the outset.

## Reproduction

Stage the three Python files (`libsample_worker2.py`, `libsample_batch.py`,
`pool_replay.py`) together on the primary machine. Requires Python ≥3.10,
the wave-1 client, its companion generator/template and library paths in
`libsample_batch.py:BUILD,INPUTS`, and the original `~/pt-pool/` shards,
results, freeze and `ptpool.sh`. Use fresh output directories. Run only
when all GPUs are free; leave an idle gap between runs.

```sh
python3 pool_replay.py baseline base1
python3 pool_replay.py batch batch1
python3 pool_replay.py batch hold1 --holdout
python3 pool_replay.py batch batch2
python3 pool_replay.py baseline base2
```

`pool_replay.py:main` returns nonzero on **any** discrepancy, including one
unprotected flip. A completed run has `result.json` and `differences.json`;
inspect them even on nonzero exit. Transfer the run directory and use
`orchestration/bin/ptq ledger-add "$(cat RUN/result.json)"` once per run.
For a fresh single shard use `bash ~/pt-pool/ptpool.sh run GPU python3
libsample_batch.py SHARD.json NEW.jsonl` with the enclosing campaign's
metadata and ledger collection. CPU tests from the repository root:
`python3 -B -m unittest discover -s polymorphic-tensile/orchestration/libsample`.
