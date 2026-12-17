# Phase 8 independent review — December 17, 2026

Paths relative to `polymorphic-tensile/`. CPU audit only. No new kernel timings.

## Wave 1: headline arithmetic verified, not a prospective validation

Reproduce from the repo root (Logic tree as at `cc9208a86bb`):

```sh
python3 polymorphic-tensile/orchestration/libsample/sample_logic.py "$OUT/sample.json" 30 1217
polymorphic-tensile/tools/review_wave1.py "$OUT/sample.json"
```

`tools/review_wave1.py:main,replay` checks both SHA-256s in `orchestration/libsample/freeze.json`
(worker bytes; default Python JSON of the filtered list **with original IDs**, not file bytes).
The sample filter was inferred, then verified against the digest and all eight original shards
interleaved by ID. `sample_logic.py:strata,sample` alone gives 2,061 at per=30, seed 1217;
retain only plain `..._{BBS,BSS,HHS,HSS}_BH_Bias_HAS_SAV_UserArgs.yaml` files without
STA/STB. No bf16 TN survives. Default per=40 is not the run. Replayed all IDs, GPU striping,
source fields, statuses, predictions and flags in `orchestration/ledger/libsample_mi300x_wave1.jsonl`
(SHA-256 `5a4afc8cfcdf4e233572c5420f2f95ed0cb7591e42123b764e5de00609b52a22`).

* Worker rule: preserve both for SU=0, columns for positive SU and SUM=0, rows otherwise;
  predict both for USO1. Protected axis and USO1 each 1,458/1,458. Exact 824/1,458
  (442 SU=0 plus 382 single-axis passes); other 634 also preserved the unprotected axis.
  **13 bf16 NT SU=2/SUM=4** fall outside the written rule, all exact misses: strict written
  scope 1,445/1,445 protected and 824/1,445 exact, conditional on recorded tokens.
  `libsample_worker2.py:predict` ignores GSU and accepts missing tokens; unlike
  `tools/detaxis/axis.py:predict` it does not check packets, effective stagger, tile count or
  single-split scope. The ledger stores truncated names, not enough to re-extract all tokens.
* `libsample_worker2.py:problem,incumbent,uniform` resolves a heuristic index (bf16 Equality,
  f16 GridBased), not the sampled source index. 536 valid runtime MT triples differ from source;
  1,257 distinct valid dtype/layout/M/N/K keys, **803 valid UIDs**, 842 including invalid.
  58 no incumbent (52 bf16 TT, 6 bf16 NT); 52 invalid are all unit-dimension skips.
  Discovery ignores return code, gate regex can accept a verdict despite a nonzero return,
  and checks do not re-attest UID. No raw log proof of the reasons for the 58 refusals.
* `t0` through max `t0+dt`: 09:29:44.761–09:48:43.779 PST, 1,568 attempts / 1,139.018 s
  = 4,956 **rows**/h, not distinct kernels/h. 67 starts precede `frozen_at` 09:30:26,
  629 precede `git show -s --format=%cI e617205a38f` (09:34:24) by recorded clocks.
  No cross-clock guarantee. Worker main computes predictions before checks in memory but
  writes only after them. Digests do not establish temporal precedence; treat as exposed.

Per-stratum numerators (axis_ok, axis_exact, uso1_ok) divide by `ok`; `outside` is the
SUM=4 subset, not another exclusion. Strata are the sampler's dtype/layout/size buckets;
MT is round-robin within each, not a separate bucket (`sample_logic.py:size_class,bymt`).

```text
dtype layout size sample ok no_incumbent invalid axis_ok axis_exact uso1_ok outside
bf16 NN large/longK 30 29 0 1 29 11 29 0
bf16 NN large/midK 30 30 0 0 30 14 30 0
bf16 NN large/shortK 30 29 0 1 29 17 29 0
bf16 NN medium/longK 30 30 0 0 30 12 30 0
bf16 NN medium/midK 30 30 0 0 30 12 30 0
bf16 NN medium/shortK 30 30 0 0 30 3 30 0
bf16 NN small/longK 30 30 0 0 30 5 30 0
bf16 NN small/midK 27 25 0 2 25 2 25 0
bf16 NN small/shortK 7 7 0 0 7 1 7 0
bf16 NT large/longK 6 6 0 0 6 4 6 0
bf16 NT large/midK 8 7 0 1 7 3 7 0
bf16 NT large/shortK 8 8 0 0 8 0 8 0
bf16 NT medium/longK 5 4 0 1 4 1 4 0
bf16 NT medium/midK 8 7 1 0 7 2 7 1
bf16 NT medium/shortK 21 21 0 0 21 0 21 2
bf16 NT small/longK 11 9 2 0 9 0 9 1
bf16 NT small/midK 6 4 1 1 4 0 4 2
bf16 NT small/shortK 21 19 2 0 19 0 19 7
bf16 TT large/longK 30 27 3 0 27 23 27 0
bf16 TT large/midK 30 25 5 0 25 20 25 0
bf16 TT large/shortK 30 28 2 0 28 13 28 0
bf16 TT medium/longK 30 28 2 0 28 22 28 0
bf16 TT medium/midK 30 30 0 0 30 7 30 0
bf16 TT medium/shortK 28 24 4 0 24 5 24 0
bf16 TT small/longK 30 27 3 0 27 2 27 0
bf16 TT small/midK 30 16 14 0 16 1 16 0
bf16 TT small/shortK 27 8 19 0 8 0 8 0
f16 NN large/longK 30 29 0 1 29 29 29 0
f16 NN large/midK 30 30 0 0 30 30 30 0
f16 NN large/shortK 29 29 0 0 29 29 29 0
f16 NN medium/longK 30 30 0 0 30 28 30 0
f16 NN medium/midK 30 30 0 0 30 30 30 0
f16 NN medium/shortK 30 30 0 0 30 29 30 0
f16 NN small/longK 30 30 0 0 30 30 30 0
f16 NN small/midK 26 24 0 2 24 24 24 0
f16 NN small/shortK 6 6 0 0 6 6 6 0
f16 NT large/longK 30 30 0 0 30 21 30 0
f16 NT large/midK 29 28 0 1 28 24 28 0
f16 NT large/shortK 30 28 0 2 28 11 28 0
f16 NT medium/longK 30 25 0 5 25 9 25 0
f16 NT medium/midK 30 29 0 1 29 22 29 0
f16 NT medium/shortK 30 30 0 0 30 14 30 0
f16 NT small/longK 30 23 0 7 23 10 23 0
f16 NT small/midK 30 20 0 10 20 0 20 0
f16 NT small/shortK 21 19 0 2 19 0 19 0
f16 TN large/longK 25 25 0 0 25 25 25 0
f16 TN large/midK 28 27 0 1 27 27 27 0
f16 TN large/shortK 30 30 0 0 30 30 30 0
f16 TN medium/longK 29 29 0 0 29 29 29 0
f16 TN medium/midK 14 14 0 0 14 14 14 0
f16 TN medium/shortK 30 30 0 0 30 30 30 0
f16 TN small/longK 28 28 0 0 28 28 28 0
f16 TN small/midK 17 17 0 0 17 17 17 0
f16 TN small/shortK 6 6 0 0 6 6 6 0
f16 TT large/longK 30 29 0 1 29 16 29 0
f16 TT large/midK 29 28 0 1 28 8 28 0
f16 TT large/shortK 30 29 0 1 29 9 29 0
f16 TT medium/longK 30 29 0 1 29 23 29 0
f16 TT medium/midK 30 30 0 0 30 14 30 0
f16 TT medium/shortK 28 28 0 0 28 15 28 0
f16 TT small/longK 30 29 0 1 29 3 29 0
f16 TT small/midK 30 25 0 5 25 4 25 0
f16 TT small/shortK 20 17 0 3 17 0 17 0
total 1568 1458 58 52 1458 824 1458 13
```

## Guard review and commands

At `cc9208a86bb`, `orchestration/bin/ptq:main` only maintained local hashes keyed by
absolute paths (including home-directory identity); no timed execution or Git verification.
Use the new guard from the **execution checkout**, not a loose copied script:

```sh
q=polymorphic-tensile/orchestration/bin/ptq
"$q" freeze "$prediction"
git add -- "$prediction" polymorphic-tensile/orchestration/ledger/frozen.json
git commit -m 'Freeze predictions before timing'
"$q" check-frozen "$prediction"
"$q" timed "$prediction" pool 2 -- "$worker" "$prediction"
# Or on the workstation with usable telemetry:
"$q" timed "$prediction" local -- "$worker" "$prediction"
```

* `bin/ptq:prediction,timed,locked` requires an in-repo file and registry identical to
  their committed bytes, before waiting and again after pinning and telemetry. It compares
  the commit and digest across the wait, checks inherited flock identity, records start
  metadata and exit, and returns worker status. Pool: matching SKUs and eight 750 W caps;
  local: one idle device and readable telemetry, not an invented WSL reading. Legacy
  absolute-key registries are not portable: regenerate from the original files in a clean
  registry before new timings. This is a cooperative command boundary, **not** a sandbox:
  it cannot prove an arbitrary worker actually uses those predictions, bind transitive
  inputs, stop writes mid-run, or prevent timing outside ptq. Workers must validate
  manifests, identity and gates. `ledger-add` records data; it does not launch commands.
* Base `ptpool.sh:run` accepted empty and aliased IDs, fell through from empty auto to
  an empty pin, and could continue after flock errors. `idle_gpus` read device counts
  rather than IDs (ROCm SMI `rocm_smi.py:showPids,showGpusByPid,printListLog`). New
  `ptpool.sh:probe,idle_gpus,run` validates selectors, checks KFD and lock availability
  for auto, waits when occupied, and clears conflicting masks. An explicit GPU requests
  that lock, **not** a check for noncooperating users. `bin/ptpool` delegates to the one
  canonical script. `launch` now sends quoted positional arguments via Bash, validates
  the log stem and records the actual detached exit instead of literal `$?`. SSH success
  means submitted, not finished. No host address is embedded. Deploy the updated
  standalone `ptpool.sh` before using these semantics on the pool.
* Base `ptpool.sh:meta` interpolated tabbed clock text into invalid JSON (see historical
  `orchestration/ledger/meta_before.json`); `probe` now encodes JSON and checks each
  device. Snapshots are not per-dispatch clock measurements. No historical artifact edited.
* CPU only: `python3 -B -m pytest -q orchestration/tests` from this directory. Six cases
  in `orchestration/tests/test_pool_tools.py` use disposable Git repos, real flocks,
  simulated SMI/SSH and actual detached processes. No live remote deployment tested.
  Base `bin/ptgate:smoke` took 3.94 s and returned zero on a `chanphase` collection error.
  It now isolates suite imports, propagates status and bounds the whole invocation (230 s
  plus 5 s kill grace). Measured with `time.monotonic()` around `orchestration/bin/ptgate smoke`:
  **12.07 s, 7 lines, exit 1**. Six guard tests pass, then `tools/test_codex_graph2.py:Graph.test_catalog_recovery`
  rejects changed publication `graph/patterns/graph-core-uso1-split.json` (also reproduced
  independently before guard edits). This meets the output and fail-fast wall budget,
  not a green result or an all-pass runtime estimate. No test or evidence pin relaxed.
  Follow-up: added a seventh case for registry-only edits, legacy home-path rejection,
  missing executables and failed worker status. All seven passed; smoke **15.65 s,
  7 lines, exit 1** at the same catalog check. The timed ledger now also closes a
  failed exec with an explicit launch-failure record (bin/ptq:locked).

## Steering S1 — structural and branch cross-checks

`tools/review_starts.py:catalog,resolve,main` is independent of `pt/claude-steer-8`
`c791834ee50:tools/steer8/{wave1,regime}.py`. Run `python3 -B tools/review_starts.py
~/pt-data/codex-detaxis/device` here; append the JSON from `python3 -B -m steer8.wave1
--out FILE` to compare by ID. Read-only local serialized copies, not a remote byte audit.
Joined all 1,510 picks by library and UID, then required index, name prefix, SU and SUM.
Recomputed split count from `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:getNumWorkGroups,calculateAutoGSU`
with 304 CUs, batch one and `include/Tensile/ContractionSolution.hpp:106,113` under that
component (409,600 × 16 synchronizer bound). Enumerated each split's loop length and used a
bit-length clamp and driver residue count per `tensilelite/KernelWriterAssembly.py:declareStaggerParms`.
Not a claim of measured packets or cross-library equivalence.

* All 1,458 comparable GSU, starts and protected sets match S1. One start: **712/712** exact.
  Multiple: **746/746** preserved, **382/746** exact. 391 automatic and 21 fixed splits
  resolve above one, including every SUM=4. Thus only **1,046** satisfy the single-split
  restriction of `freeze.json:uso1_rule` under this reconstruction; 1,458 is empirical.
  S1's permissive capacity fallback did not affect this panel (max split GA3 usage 933,888);
  `wave1.py:join` counts rather than refuses wrong identities. Sent both cautions.
* Confirmed 538 bf16 valid rows on Equality (78:218, 157:213, 0:72, 81:20, 11:13, 86:2);
  source MT triple agrees 5/538 versus 917/920 f16 GridBased. This does **not** establish
  bf16 GridBased incumbent coverage. `sample_logic.py:DT`, `libsample_worker2.py:problem`
  and `projects/hipblaslt/clients/bench/src/client.cpp:1136` explain all 454 HSS→HHS
  and 247 BSS→BBS valid rows: `--precision` alone sets A/B/C/D. All checks have 16-bit output.
* For the plain `Alik_Bljk_{BBS,BSS}_BH_Bias_HAS_SAV_UserArgs.yaml` under
  `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased`,
  `^  SolutionIndex:` counts 1,000 and 889; `^- SolutionIndex:` counts zero in both.
  `sample_logic.py:sols` therefore drops both TN tables before sampling.
* `projects/hipblaslt/clients/common/include/testing_matmul.hpp:3413` skips the unit axis.
  Separate salvage, not a change to the primary denominator: remaining axis USO1 52/52;
  OFF protected 33/33, at-risk 18/19 pass. All 58 missing picks used Equality; wrong
  library as the **cause** remains a hypothesis without discovery logs or a controlled replay.

Branch snapshots (reviewed read-only, findings sent as dated session steering):

* `pt/codex-split8` `78df517cb6a:graph/split8/plan.json:rows`: 177 unique UIDs, symbols
  and bodies; 94 typed macros. Direct intersections against all wave-1 UIDs, all M/N/K
  triples and both source/runtime typed MT triples are empty. `tools/split8/screen.py:exclusions`
  also blocks skipped picks and refusal shapes. Not a timing verdict.
* `pt/codex-gfx1201-axis` `6e719b8d326:tools/gfx1201_axis/worker.py:check_frozen,run,gate`:
  sample SHA matches `orchestration/libsample/gfx1201/freeze.json`; locked chunks and exact
  warning amendment preserve the first three invalid records. Do not replace the pinned
  launcher mid-run. This checkout's strengthened ptq also needs a committed portable registry.
  At `0233d078959` independently joined `orchestration/ledger/libsample_gfx1201.jsonl`
  to `orchestration/libsample/gfx1201/predictions.jsonl` by ordered ID, UID and index.
  The three invalid prefix lines match the amendment digest. Recomputing from zero
  mismatch counts gives protected 24/24, exact 21/24, USO1 24/24. Interim only.
* `pt/codex-poolbatch` `d5573b1dcf9:orchestration/libsample/pool_replay.py:prepare,compare`:
  panel hash and ID order checked, but local comparison results not independently pinned by
  the code. Preserve the distinction between the exact holdout and broad-panel flips in
  `notes/codex-poolbatch.md:Measurements`; rows/hour is not a GEMM speedup.

## Steering S2 — wave-2 freeze, overlap and independent score

**Verdict:** the arithmetic reproduces. The panel is UID-disjoint from wave 1 and
detaxis, **not** from split8. At `pt/claude-steer-8` `5ec8ac6967c` I found 25 of
1,445 UIDs in `78df517cb6a:graph/split8/CANDIDATES-gfx942.json` and sent the IDs to
both sessions. `774d43dae49:orchestration/libsample/wave2/amendment-A1-split8-overlap.json`
matches exactly (including candidate digest). It keeps the original primary and defines
the sensitivity below. This is not evidence of label leakage between the two tasks.

* `tools/review_wave2.py:main,verify` checks the six committed tool hashes, sample,
  eight shards (ordered by library then ID), two solution-table digests, IDs, UIDs,
  kernel symbols, structural predictions, probabilities, exposure classes and exact sets.
  All match. A separate read-only SSH audit on the primary MI300X pool compared 15/15
  deployed hashes to `orchestration/libsample/wave2/freeze.json`: the eight shards,
  worker, bench, generator, YAML template, host library and the two device manifests
  (12 files `49a9e0ec…`, 28 files `1f438168…`; sorted per-file SHA-256 lines hashed
  as in `tools/steer8/freeze_wave2.py:manifest`). CPU tools checked in Git, not assumed
  deployed. This establishes matching bytes when read, not clock synchronization. S2
  reports a ~52 s clock offset; I did not independently establish launch chronology.
* Independently unioned all wave-1 picked UIDs, then `graph/detaxis/{axis,column}.json`
  rows and kernel aliases: 842 → 888 → 920. Scanned both serialized library mappings,
  taking referenced indices with batch-one keys before counting distinct library/UID
  pairs outside that union. Among 4,944,312 total matching keys, the remaining kernel
  universe comprises 15,268 StaticGrid/None pairs and 76 StaticGrid/StreamK exclusions.
  Zero sampled UIDs outside the eligible set. This tests the policy in
  `tools/steer8/wave2_sample.py:exposed_uids,universe,main`, not body-level disjointness.
* Replay: `python3 -B tools/review_wave2.py 7f5a3304f92 ~/pt-data/claude-steer-8/w2work --score`.
  Also ran frozen `tools/steer8/wave2_score.py SAMPLE_JSON RAW_JSONL` on `5ec8ac6967c`'s
  sample and `7f5a3304f92:orchestration/ledger/libsample_mi300x_wave2.jsonl` (SHA-256
  `6bdeed3a57d5e9ce764ea0aba929411779ad0dbb597c8d27ab87911995355f14`). Primary results agree.
  The independent path also checks result-ID bijection, problem and prediction equality,
  discovered index/UID and valid skips. Three mismatched incumbents refused. In 56 unit
  problems, 112 skipped checks count as vacuous, not as observed passes. The frozen
  worker gates even mismatched picks before classifying; the scorer alone does not check
  result uniqueness (`tools/steer8/wave2_worker.py:run_chunk`, `wave2_score.py:score`).

| Panel | Scored | Protected / USO1 each | Structural exact | Determinate exact | Indeterminate n / log loss / Brier |
|---|---:|---:|---:|---:|---:|
| Primary | 1,442 | 1,442 | 1,202 | 1,185/1,208 | 234 / .6044 / .2039 |
| Without 25 | 1,417 | 1,417 | 1,189 | 1,173/1,196 | 221 / .6138 / .2071 |

Primary structural one-start 597/597, multi-start 605/845. Determinate exact by
output: f16 262/272, bf16 273/285, f32 650/651. Multi-start f32 driver broke 310/313.
The frozen pooled thresholds hold; the `hold` class alone is only 119/128. Do not
interpret a probability of preservation as a deterministic guarantee.
