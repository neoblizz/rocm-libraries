# Four product handoffs · December 17, 2026

**Use the three `-r9` host series and the original swizzle series.** The
MI300X retry of a local skip exposed a broken [grouped reference](#grouped-cache-reference--original-failure).
The only change vs each old host tip is a seven-line test fix, shared
before the fork. No library, generator or device code changed. No product
ref was rewritten or deleted. Published the three new refs together and
verified the fetched tips against the tested builds. No newly qualified
speedup or default.

| Branch | Old tip | Verified tip | Build and tests | Bitwise replay |
|---|---|---|---|---|
| [pt/handoff-uso2-start-count-r9](../handoff/uso2-start-count.md) | `5ecc792883c` | `156bbf1b7e8` | Both hosts built; 25 local client passes, 2 skips | gfx942 16/16 columns, 0/16 rows; gfx1201 30/30 exact columns |
| [pt/handoff-col-band-cap-r9](../handoff/col-band-cap.md) | `9640a3857e1` | `d981f1121de` | 31/31 CPU; 23 local client passes, 2 skips; 8/8 offline | gfx1201 6/6 exact columns, 18/18 calls matched |
| [pt/handoff-col-transpose-r9](../handoff/col-transpose.md) | `f64e8be3839` | `7a02125b068` | 31/31 CPU; 25 local client passes, 2 skips; 7/7 offline | gfx1201 5/5 patched cells exact columns; all 26 arms matched archived results |
| [pt/handoff-cell38-dtv-swizzle](../handoff/feature-enable-p3-cell38-dtv-swizzle.md) | `ee0657f88a4` | `ee0657f88a4` | Scoped gfx942 built; 53/53, 5 parent failures; four assembled bodies verified | 16/16 HPL, rows 16/16, columns 16/16; 96/96 within-arm relaunches |

All three refreshed hosts passed 43/43 tuning-store tests. The two
gfx1201 skips ran on gfx942 and passed on **each** refreshed host. In
the grouped cache test, 8/8 reused outputs matched a valid fresh
reference but **0/8** transitions distinguished stale reuse. Do not count
the previous 8/8 discrimination. The mixed custom test used USO OFF.
See `graph/edits/codex-handoff9-refresh.json:measured_delta.r9.series`
for exact build hashes, branch tips, and replay receipts; the sibling
entries outside `r9` retain the original-tip checks and failure.

**Verified structure.** Steering S1/D3 and S2 retained the product review
base `9adc6cf7502`. At `17645748406` the research tree already has the
E1g host (including preference reset) plus the independent swizzle
generator. Rebasing onto research would import unrelated work and empty
two reviews. Instead, take [mode 2 and reset](../handoff/column-mode.md)
through `3d1da8200b1`, then the common test fix `61f681ea6d0`, once. Cap
and E1g are alternatives on that prefix; transpose stacks directly on E1g.
Appending independent fixes to each old tip would lose this ancestry.

From `polymorphic-tensile/`, `python3 -B tools/handoff_series.py --against
17645748406` checks all nine implementation/test pairs, parents, modes,
blobs, remote-tracking tips and integrated coverage (`check`, `check_hint_fix`,
`check_product_paths`). `git diff --stat OLD NEW -- projects/hipblaslt/clients/tests`
from the repo root for **each** host pair in the table:

```text
projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp | 7 +++++++
1 file changed, 7 insertions(+)
```

`git diff --exit-code OLD NEW -- ':!projects/hipblaslt/clients/tests'`
was empty for each pair. The **entire** raw diff is identical to
`3d1da8200b1..61f681ea6d0`, even at the corresponding intermediate host
commits. The swizzle pair is standalone. On its actual
tip `tools/codex_review_swizzle_scope.py:swizzled,classify` found 49 swizzled
files, no plain classic GSU=0 among them: 25,030 plain positive/auto and
498 custom or subtile MX solutions.

**Registered check, not a new forecast panel.** [Prediction `93f7392273a`](../graph/edits/codex-handoff9-refresh.json)
compares the same edit before and after refresh on the *same* incumbent. With
identical analytical inputs, Origami(after) − Origami(before) is zero where
defined. That is not a prediction of parity with OFF. These exposed checks
test correctness, not time, and contribute no held-out cases or price labels.

## Graph ingestion

**Verified.** Six existing native records in `graph/patterns/`, loaded by
`tools/graph_core.py:load_patterns`. Each now links to the [refresh record](../graph/edits/codex-handoff9-refresh.json)
through `verification`. No new pattern IDs, structural edges, prices or
lookup rules. Comparing the JSON objects with `17645748406` leaves only
`verification` and `handoff` metadata. The paired
rows below are historical, **not** the number of successful replays.

| Native pattern (`graph-core-` prefix) | Edit on the incumbent | Historical pairs | Review decision |
|---|---|---:|---|
| [uso1-col-rewire](../graph/patterns/graph-core-uso1-col-rewire.json) | Relax both axes to columns only → rewire the K-start driver to M | 63 | Requires the weaker contract; no promise for rows. |
| [uso-preference-reset](../graph/patterns/graph-core-uso-preference-reset.json) | Remove an explicit preference → restore mode and key | 0 | Required correctness, not a recovery price. |
| [uso2-keep-start-count](../graph/patterns/graph-core-uso2-keep-start-count.json) | Remove excess starts after rewire → lower SU to rounded shipped count | 7 | Single problems only. Do not add a second gain for the same final word. |
| [col-band-cap](../graph/patterns/graph-core-col-band-cap.json) | Instead limit the M-driven mask to the two-tile band | 0 | Alternative guard is broader than verified inputs; M4 is separate evidence. |
| [col-transpose-issue-lag](../graph/patterns/graph-core-col-transpose-issue-lag.json) | On the eight-tile exception replace WGM and shift together | 0 | Do not enable: historical +0.562% [0.308, 0.786] vs OFF failed ±0.479 pp (`data/codex_col_transpose_summary.csv:38–41`). |
| [cell38-dtv-swizzle](../graph/patterns/graph-core-cell38-dtv-swizzle.json) | Stream-K removes GSU → restore the MI multiplier on both offsets | 0 | Correctness only; no guarded performance win. |

Use `python3 -B tools/test_handoff.py` (especially `RefreshChecks`),
`python3 -B tools/graph_core.py check` and `python3 -B tools/graph_viz/generate.py -o "$dir/viewer.html"`.
`tools/graph_core_patterns.py:main` validates graph references and regenerates
the records. Only the six corresponding SHA-256 pins in
`tools/graph_viz/evidence.sha256` changed. The counts use
`measured_recovery[*].n` with the original mixture of direct and derived
ratios (`graph/schema-v2.md:370–394`). No fresh measurement IDs.

## What phase 8 qualifies

**Structural rule.** On these static launches, first resolve auto GSU and
apply the device clamp per split. Count distinct K starts along the mapping
driver, bounded by the driver tile count (zero stagger means one start).
One start protects both duplicate axes. With more than one, M driving protects
columns; N driving protects rows. The driver is *at risk*, not guaranteed to
differ. This assumes other inputs are uniform along the checked axis. USO1
removes the rotation; column-only mode removes its dependence on N, not M.
See `tools/steer8/regime.py:70–100`, `tools/detaxis/packet.py:launch` and
[the preserved-axis handoff](../handoff/preserved-axis.md).

**Measured previously; recounted here.** `tools/steer8/wave2_validate.py:validate`
on `orchestration/libsample/wave{2,3}/sample.json` and corresponding
`orchestration/ledger/libsample_mi300x_wave{2,3}.jsonl` gives:

| MI300X | Matched incumbents | OFF protected checks passed | USO1 checks passed | Unit axes skipped per mode |
|---|---:|---:|---:|---:|
| Wave 2 | 1,442/1,445 | 1,983/1,983 | 2,828/2,828 | 56 |
| Wave 3 | 560/560 | 556/556 | 1,116/1,116 | 4 |

Zero protected breaks on **2,002** distinct matched UIDs across these two
kernel-disjoint waves; unit axes are not empirical passes. Three mismatches
excluded. This is UID disjointness, not proof of unique compiled bodies
against every exposure. Wave 2 overlapped 25 UIDs of the early split8 frame;
excluding them leaves 1,417/1,417 without a protected break. See
[steering S1.1, S2, S4 and verdict](claude-steer-8.md),
`notes/codex-review-9.md:224–263` and `notes/codex-split8.md:186–197`.

On gfx1201 **1,297/1,300** were valid, **1,833/1,833** protected axes held,
and all **391/391 active f32-destination drivers broke** (MI300X: 310/313).
That last number counts **differences**, not patches passing. Local S1 was
prospective; 286/286 had not started by the later steering commit. Among
16-bit destinations 163 at-risk axes held. See `notes/codex-gfx1201-axis.md:19–43,90–115`.

These OFF/USO1 results do not qualify any particular mode-2 guard, swizzle
arithmetic or speedup. Even the separate [split8 S6](codex-split8.md)
USO1 split experiment got the direction right on 43/43 completed bodies
(43/57 planned) but the magnitude within one mirror floor on 0/43. No
transfer of those prices to these branches.

## Exact-tip CPU checks

**Swizzle.** `bench/remote/fe2_build.sh` built the four-solution gfx942
GridBased library from `tools/feature_enable_p2.py:cmd_mklogic` on frozen
cell 38. Both test files in the [swizzle note](../handoff/feature-enable-p3-cell38-dtv-swizzle.md)
passed (53). Replacing just `Components/{GSU,StreamK}.py` with `9adc6cf7502`
failed exactly the four MI16/32 A/B steps and the classic partial start.
All four pre-fix A/A assemblies matched after local-label normalization
(`tools/codex_review_sk4.py:normalize`). Against the tip, unchanged
incumbent; on *each* static, queue and stealing edit only two immediates
changed: A start 256 → 4,096 elements and step 512 → 8,192 bytes.
`tools/codex_review_cell38.py:check,check_k_coverage` confirmed 255/256 →
0/256 wrong A origins on the static split and full K coverage at all four
depths. This is address coverage, not a numeric GPU result.

## MI300X replays

### Grouped cache reference — original failure

**Withdraw the reported 8/8 discrimination.** In the supplementary retry
(`0a30c99b4ba`) the mixed custom OFF unit check passed. The separate
cache test at `5ecc792883c` failed. In the [failure transcript](../data/codex_handoff9_grouped_failure.txt)
every transition has an `INVALID_VALUE` (3) and a failed comparison, on
both descriptor and handle routes. The private stdout is intact. The
tracked extract keeps all assertion blocks and strips the source directory;
both digests are in `graph/edits/codex-handoff9-refresh.json:measured_delta.grouped_gfx942`.

**Cause.** The grouped query stores size hints on *its descriptor* and
clears its launch. A launch without those hints is rejected before the
reuse test (`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/rocblaslt_grouped_matmul.cpp:782–784,893–898,927–936`).
The original and reused descriptors produced 16 launches; none of the
eight fresh references launched. `D.resetToUnwritten()` precedes a
nonfatal `EXPECT_EQ`, so comparing against that buffer made all eight
look discriminating. There were **zero valid comparisons**, not eight
stale-cache failures. See `projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp:1553–1571,2474–2498,2521–2554`
at `5ecc792883c` and `projects/hipblas-common/library/include/hipblas-common/hipblas-common.h:HIPBLAS_STATUS_INVALID_VALUE`.

**Repair registered at `3330f70b1b9`.** Query hints only on the fresh
descriptor at the second mode. Discard that candidate; keep the original
`result.algo` on all three launches. Do not query the reused descriptor
between launches: doing so would erase the cache being tested. Cost: one
additional test query per transition, no production change. The prediction
is 24 launches, all eight second-mode results matching fresh output, and
no discrimination if the launch words stay unchanged.

**Measured: valid, not discriminating.** On the actual shared parent
`3d1da8200b1` the assertion blocks matched the archived failure exactly.
With `61f681ea6d0`, 24/24 launches succeeded, all eight post-change
outputs matched fresh output bitwise, and **0/8** first-mode outputs
differed from that reference. The reused-descriptor calls still pass.
This tests valid control flow, not whether stale reuse would change D.
The test never claims that mixed-mode grouped preferences restore GPU
bytes. The other fixture (mixed FP8/FP16) passed with USO OFF only.
All three clean `-r9` builds reproduced those results. This is the same
fixture in four builds, not 32 independent observations.

**Serialized evidence.** `tools/handoff_grouped.py:check` checks each
40-byte launch and two 512×512×4096 member shapes. No stagger bits:
`internalArgs=00000001`, `internalArgs1=4c080001`. Read bytes, not the
cached displays: `gemm_count` is `80000002` in memory vs `40000002`
displayed, and the serialized record pointer precedes the displayed
workspace by 512 B. The host replaces both before dispatch
(`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:8329–8340`;
`rocblaslt_grouped_matmul.cpp:recordBytes,912–946,1077` there). The
normalized hash masks only three verified pointers. Identical packets do
not establish a unique UID or a latency price.

**Recheck.** Build `hipblaslt-test` with client tests enabled and native
GTest 1.14. Reusing a different system's static GTest failed to link; the
older pool header lacked `GTEST_FLAG_SET` (`projects/hipblaslt/clients/tests/src/concurrent_handles_gtest.cpp:620`).
Use the three unmodified gfx942 `aquavanjaram_Cijk_*` logic files:
`GridBased` and `FreeSize` with suffix `Alik_Bljk_HHS_BH_Bias_GG_HAS_SAV_UserArgs.yaml`,
and `FreeSize` with `Ailk_Bljk_F8NH_HHS_BH_Bias_GG_HAS_SAB_SAV_UserArgs.yaml`.
Point `HIPBLASLT_TENSILE_LIBPATH` at the resulting `Tensile/library/gfx942`
and `LD_LIBRARY_PATH` at the verified host directories. Run under the pool
lock with `TENSILE_DB=0x8040` and the following filter. Save stdout, stderr
and status as `grouped.{out,err,rc}` and run `python3 -B tools/handoff_grouped.py
RUN` (`--rejected` for the original failure). Digests and comparison counts:
`graph/edits/codex-handoff9-refresh.json:measured_delta.grouped_gfx942`.

```text
GroupedMatmul.smoke_UsoModeChangeRebuildsCachedLaunch:ClientUniformSummationOrderGrouped.smoke_GroupedSizesAndStridesAdmitCustomKernel
```

**CPU discrimination is different.** `bash tools/uso_col_cache_probe.sh REV`
extracts the source predicate, not a GPU result. On `9adc6cf7502` it failed:
both routes reused 6/6 changed modes. On `3d1da8200b1`, `61f681ea6d0` and
all three new host tips, both routes reused 0/6 changes, 3/3 stable modes
and 0/9 changed algorithm indices. The cache-key repair was already in
the original series; the new commit fixes only its test.

### Single GEMMs and swizzle

**E1g.** Built the original pinned host and assembled probe with `tools/detaxis/{build,assemble}.sh`.
Rechecked all 30 files in `graph/detaxis/column.json:release` by SHA-256 and
reconstructed 48 normalized packets via `tools/detaxis/packet.py:launch`.
Ran `frame column <launch...> -` in row order. With `PYTHONPATH=tools:tools/demand`,
`tools/detaxis/frame.py:decode` accepted every record. All 16 complete outputs (including every packet and D
digest) matched `graph/detaxis/column-raw.json:attempts[*].stdout` byte for
byte. The **host was rebuilt**, not assumed binary-identical to the archive.
OFF passed rows on 16 and columns on one; USO1 passed both on 16. E1g
passed columns on 16 and failed rows on 16.
The clean `156bbf1b7e8` host repeated all 16 with the same probe and
revalidated images. Concatenated stdout SHA-256 matched on all three
captures (archive, old tip and new). Inside the pool lock use the
`PT_USOTAIL_LOCKED` marker and physical bus from `rocm-smi --showbus`
as in `tools/usotail/service.py:available,attempt`. A first `-r9`
preflight at 21:18:49–51 UTC omitted the marker and was rejected before
HIP (`tools/detaxis/frame.cpp:96–116`). No change to the driver or checks.

**Cell 38.** `tools/feature_enable_p3.py:cmd_ids` bound the new four-entry
library, not the old experimental indices. Used the validation-only client
protocol (`bench/remote/fe2_run.py:main`, stage 3): one requested index,
`--swizzleA --verify_strict --print_kernel_info -i 1 -j 0`, 128 MiB workspace,
no rotation. Added `--post_bench_verify_iters 2` to check two **untimed** D
relaunches per call. All 16 HPL reference checks passed and none of the 32
relaunches differed. See `projects/hipblaslt/clients/common/include/testing_matmul.hpp:8117–8245`
and `clients/bench/README.md:155–163` in that component. These are **within-arm**
checks. No claim of identical output between the incumbent and a split edit.
No timing stage or comparison; discard the client's incidental one-iteration
performance fields.

**Duplicate axes.** After the strict run, `86104a57d65` registered two
separate `--initialization norm_dist --uniform_check row|column` runs with
the same strict flags. All 32 returned zero, reported `pass`, zero bad
lines and no first difference. All 64 further untimed relaunches matched.
Each call is a separate input, not a paired cross-arm sample. For the
bitwise check see `clients/common/include/testing_matmul.hpp:7334–7440`.

**Receipts.** [16 scoped keys](../data/codex_handoff9_cell38_gfx942.csv),
each binding all three calls. `tools/handoff_cell38.py:solutions,packet,check`
checks the compressed solution and UID tables, reassembles each body and
compares the bundled export allowing only final alignment zeros. It checks
four matching packets per call at `TENSILE_DB=0x208040`, masks pointer bytes
and joins all fills on the same binding. The two dynamic policies have
**equal normalized packets but different UIDs and body digests**. Count
splits from the serialized schedule, not the `partials` flag alone: on static
K=256 that flag is yes but one group owns the entire tile (116 groups,
116 tiles, one iteration, zero scratch). K=65536 uses 232 groups and
950,272 bytes of Stream-K scratch. No data here supports enabling an edit.
To reproduce from private logs, pass the parent of `library/gfx942`,
`asm/src/{inc,edit,sk4,sk4_ws}.s` and `{strict,row,column}/K-index.{out,err,rc}`
to `python3 -B tools/handoff_cell38.py`; compare stdout to the CSV.

**Windows.** GPU 7 only via `orchestration/ptpool.sh run 7`, December 17 UTC
on the pool clock (about 52 s behind the workstation). Before the 16 E1g
calls, two preflights stopped without launching: 20:32:44–47 (utilization)
and 20:33:48–50 (source/binary hash list in reverse order). Verified the
ordered build manifest before proceeding. Successful windows, SKU, clocks,
cap and hashes: `graph/edits/codex-handoff9-refresh.json:measured_delta`.

## Workstation replays

**Build and costs.** Clean per-tip Release exports, ROCm 7.2, local gfx1201.
Follow [host checks](handoff-verification.md#host-checks), including the
common prefix `3d1da8200b1`. Device generation was off for these host-only
patches. `size -A` on `libtensilelite-host.so.1.0` reproduced 4,746,568 B
of `.text` on common, 4,746,984 on E1g, 4,747,240 on cap and 4,748,536 on
transpose. `nm -D --defined-only -C` found only the five-argument
`calculateAutoStaggerU` on E1g and transpose vs four on common and cap.
Rebuild affected C++ callers. No new GPU packing, workspace or launch.
Swapping only the CPU test host back to the parent failed just
`SolutionHeuristics.ColumnBandUsesTwoStartsOnlyOnQualifiedLaunches` and
`MainKernelArguments.ShortColumnStaggerIsLocalToOneLaunch`, respectively
(`projects/hipblaslt/tensilelite/tests/ContractionSolutionCoverage_test.cpp`).

**Client checks.** Built `hipblaslt-test` and `hipblaslt-test-tuning-store`
on each host. With the original full gfx1201 device library, use the
[client recipe](handoff-verification.md#e1g-client-and-column-replay) with
the following filter:

```text
*ClientUniformSummationOrder*:*UsoColumnOnly*:*UsoGrouped*:GroupedMatmul.smoke_Uso*:RowUniformityStreamKRejection_pre_checkin.UsoTurnsStaggerOffForEveryMapping
```

All three builds discriminated both descriptor-over-handle cases and all
12 reset cases. Local skips: gfx942 only (`clients/tests/src/matmul_gtest.cpp:1333`)
and no grouped solution for the cache-rebuild test
(`clients/tests/src/grouped_matmul_gtest.cpp:2528`). The grouped restore
test checks state, not grouped D bytes. Tuning store initially passed 42
and skipped `NumericLocaleDoesNotChangeReadTiming` on each; rerunning
with a private comma-decimal locale passed **43/43 each** (`localedef
--no-archive -i de_DE -f UTF-8 "$dir/de_DE.UTF-8"`, `LOCPATH="$dir"`).
Known `SharedSignalPool` two-signal teardown warnings remain on the clients
and E1g column probe. This is neither a full CI run nor a leak clearance.

**Column gates.** On WSL `rocm-smi --showuse` could not report utilization.
Used `tools/codex_remap/locked.sh` (workload and `/dev/dxg` checks inside
`orchestration/gpu-lock.sh`, 180 s timeout); deferred on busy checks.
Builds and CPU comparisons were outside the lock. No timing chunks.
After completing the original runs, rebuilt the three `-r9` exports
independently. Repeated the client and store tests and all gates below
in 15 short lock windows from 13:29:56 to 13:31:36 PST on December 17.
The host `.text` sizes and CPU parent controls reproduced. Build hashes
are separate; matching behavior does not require binary equality.

* E1g: the ten original inputs × three launches, `--audit-columns`,
  `TENSILE_DB=0x8040`. `tools/handoff_columns.py --logs ... --export`
  reproduced [all 30 receipts](../data/codex_handoff_columns_gfx1201.csv)
  byte for byte, including the actual 10475 control, finite outputs,
  grid, words, UID and full-D digest. The equality check itself compares
  bytes, not digests.
* Band: on `gate512 bigq512 biggate512` the host emitted `02020001`;
  `q512 kv8192 gate128` stayed at their original controls. Six column
  checks passed. All 18 calls (A general, C general and C columns on each)
  matched `tools/col_ring/hostcheck.py:check` against the original packets
  and validation hashes. Only the six C-column calls test replicated columns.
* Short phases: `bb512 fb512 ff512 kv2048 kv8192`, 26 arms × three fills ×
  three repeats. `tools/col_transpose/checks.py:check_gate` reproduced the
  original packets and outputs ([reference rows 2–27](../data/codex_col_transpose_gates.csv)).
  On `kv8192`, A had 137,472 differing elements; P had zero and changed
  both words to `01200001/08010001`. Four controls kept the E1g packet.
  P is not bitwise E1g on the target. Historical parity still failed.

**Reproduce cap and transpose.** Use separate private `ROOT`s. Each export
has `commit` containing its full git ID beside its host `build/`. Link
`ROOT/build/handoff` to the patch build and `ROOT/build/release` to cap
for band checks or E1g for transpose. Link `ROOT/build/{base,square}`
to the checked scoped archives from `tools/col_transpose/build.sh`; also
link `ROOT/build/ring` from `tools/col_ring/build.sh` for band checks.
Copy the corresponding `square/manifest.json` under `ROOT` and, for cap,
the ring `manifest.json` at `ROOT`. Build the existing probes using
`tools/col_ring/build.sh client` and `hostcheck.py:build_column_probe`
with `COL_BUILD_ROOT=ROOT/build`, `COL_DATA_ROOT=ROOT`, or the `client`
commands from `tools/col_transpose/build.sh` with those same private paths.
For each listed cell use:

```sh
tools/codex_remap/locked.sh tools/handoff_probes.py "$ROOT" "$panel" "$cell" --r9 --acquire
python3 -B tools/handoff_probes.py "$ROOT" "$panel" "$cell" --r9
```

`panel` is `cap`, `control` or `transpose`. Omit `--r9` for the original
tips. The adapter checks export pins
and reuses the original checkers without replacing their archived build
digests. The old cap environment did **not** reproduce the historical
whole-build fingerprint; the device manifests matched. These are new
host and probe fingerprints, not a replay of the old binaries. Both
patches used the same base bundle set; the transpose image digest matches
`data/codex_col_transpose_build.json:images`. `tools/col_transpose/run.py:fingerprint`
labels the historical baseline `2722efdab34`; the actual parent loaded here
was `5ecc792883c` on the original run and `156bbf1b7e8` on the refreshed
run (same host sources). New binary digests are recorded in
`graph/edits/codex-handoff9-refresh.json:measured_delta`.
