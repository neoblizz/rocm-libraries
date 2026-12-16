# Adversarial review: same-kernel edits

## 2026-12-15 to 2026-12-16 PST — round 1, final phase-1 commits

**Decision:** Do not infer performance parity or approve any library-wide change from these results.
The column-only rewire works on the tested pins but reproduces a double-digit loss on one. The old
128-token rule is unsafe. The Stream-K screen counts an incumbent split as if it survived the edit.

Reviewed `pt/graph-delta` at `7eda4f8f55a`, `pt/uso-fp8` at `d841e9395c1` and `pt/feature-enable`
at `b38ed6af435` (each session's `STATUS.md:1` or Phase line said DONE). Original worktrees were
retired after merge. Corrections below were routed to the three successor sessions. No retuning,
kernel substitution, remote run or model fitting. Positive time deltas mean **slower**.

Paths in each review are relative to that commit's `polymorphic-tensile/`; `B` means
`bench/gfx1201`, `R` means `bench/gfx1201/results`, `H` means repo-root `projects/hipblaslt`,
`T` means `projects/hipblaslt/tensilelite`. Review tools and `codex_review_*` files refer to this
branch. **CONFIRMED** means reproduced in the stated population only. **REFUTED** means a specific
counterexample or arithmetic contradiction. **UNSUPPORTED** means evidence is insufficient, not
necessarily that the effect is absent. Distinguish CPU/model results from GPU observations.

### graph-delta — distinct K starts are not a parity proof

**CONFIRMED (reduction), REFUTED (22/23).** Recomputed `notes/graph-delta.md:22–38,441–480,509–556`
from `R/graph_delta_{ab,pin}_summary_gfx1201.csv` with `tools/codex_review_evidence.py:graph`.
Original reducers also reproduced both committed summaries byte-for-byte from the local raw CSVs.
The unit is a surviving **repeat** of one shape/token pair, not a distinct kernel or shape. Columns
below are geometric means of paired time ratios, not ratios of pooled times.

| Selection / tokens | Kept repeats | SU=0 mean/min % | map0 mean/min % | map1 mean/min % | map0 equal-shape mean % |
|---|---:|---:|---:|---:|---:|
| heuristic / 128 | 21 | +27.35/+26.77 | −0.18/+0.08 | +29.98/+29.62 | −0.05 |
| heuristic / 512 | 15 | +2.00/+3.77 | −1.23/−0.21 | +2.00/+3.31 | −0.54 |
| heuristic / both | 36 | +16.10/+16.63 | −0.62/−0.04 | +17.49/+17.92 | −0.28 |
| pinned / 128 | 10 | −0.82/−1.21 | −23.74/−21.72 | −0.21/−0.38 | −23.06 |
| pinned / 512 | 13 | +0.96/−0.23 | −0.82/−0.68 | −0.78/−0.43 | **+0.35** |
| pinned / both | 23 | +0.18/−0.66 | −11.53/−10.45 | −0.53/−0.41 | −9.77 |

Equal-shape here means first GM over repetitions of each shape/token pair, then GM over pairs.
The heuristic SU=0 median is +5.99%, pinned map0 median −4.94%. The heuristic SU=0 signs agree
34/36; pinned SU=0 only 14/23. **22/23 is pinned map0 mean/min sign agreement, not free-or-better.**
Lines 2, 6, 10, 13 and 17 of the pin summary are +17.34, +5.31, +3.21, +4.63 and +4.16%, all at 512,
all with positive minimum-time deltas. At most **18/23** meet the stated +2.04% ceiling. This is
not evidence of five statistically resolved regressions; even the pinned null map1 exceeds it five
times. The noise figures 1.23% and 2.04% are medians of adjacent `|nA−nB|/base`, not run-to-run SD.
`B/graph_delta_report.py:46–79,104–110,133–146` records agreement but doesn't gate aggregation on it.

**CONFIRMED (interleaving), UNSUPPORTED (representative coverage).** All 64 heuristic and 48 pinned
blocks have slots `base su0 map0 map1 map1 map0 su0 base nA nB` in order (`B/graph_delta_ab.sh:128`,
`B/graph_delta_pin_ab.sh:87`, local `graph_delta_{ab,pin_ab}.csv`, `tools/codex_review_evidence.py:check_blocks`).
36/64 blocks cover 15/16 pairs (lost 8b-kv/512); 23/48 cover 10/12 (lost 8b-kv/128 and 70b-gateup/128).
22/28 and 23/25 rejected blocks **also** exceed CV .20, none on CV alone; 8b-q/512 pinned rep 3 lacks
nB timing. Four shapes contribute the ten 128-token pins. `B/graph_delta_pick_pins.py:89–109` maximizes
modeled spread gain among mapping-1 solutions, not selection probability. These test whether a rewire
can help a given kernel, not recovery on the incumbent for each shipped entry.

**CONFIRMED (contract, with limits).** `T/src/ContractionSolution.cpp:1688–1710,2061–2081` applies fixed
overrides before the two-sided USO clamp and packs the fields. `T/tensilelite/KernelWriterAssembly.py:8499–8561`
clamps the mask to the loop and chooses WG0 or WG1. `R/graph_delta_args_gfx1201.csv:2–41` checks only
8/16 heuristic shape/token pairs. Each probed kernel name is constant across its five arms: base and
map0 have SU32/map0, map1 SU32/map1, su0 SU0/map0, with the same shift (0/1/2 depending on cell);
uso1 zeros all three. The timed drivers omit the USO flag (`B/graph_delta_{ab.sh:88–101,pin_ab.sh:56–72}`);
the env SU=0 arm is **not** a direct benchmark of enabling the API. No per-slot identity log proves the
unprobed heuristic picks. The heuristic map0 result is a null where probed, not a recovery test.

`B/graph_delta_axis.sh:51–84` and `R/graph_delta_axis_gfx1201.csv:2–41`: confirmed map0 0/80 broken
columns and 80/80 broken rows; base/map1 76/80 columns, 0/80 rows; su0 and uso1 zero both. Local
`graph-delta/logs/*_{row,col}.log` ALGO IDs are **9884–9903 repeated on four shapes**, disjoint from
timing IDs 9950, 10555, 10614, 10660 (`R/graph_delta_pins_gfx1201.csv:2–13`). The original gate is
80 solution-shape observations, not 80 distinct solutions and not correctness of the timing pins.

**Independent GPU replay (targeted, not regression coverage).** Predictions in
`sessions/codex-review/STATUS.md` at `568c19c308d` (three pins) and `e03e0fd84a6` (timing filters).
CPU first: decoded the release HHS library metadata; unbundled the gfx1201 device object and checked
the four pin bodies with `llvm-objdump -d`: runtime 0xe000/0x1f00 masks and mapping branches, as in
`T/tensilelite/KernelWriterAssembly.py:8499–8536`. Same binary, different executed argument path, not
two regenerated assemblies. No pattern DB (skipped). Existing release, both arms `0fa366b43fb`,
same `H` tree as review base (`f4e5aaf1224`); not a fresh two-build qualification. Local RX 9070 XT
gfx1201, WSL, ROCm 7.2.0, clocks uncontrolled; driver version unavailable via `rocm-smi` here
(`notes/baseline-gfx1201.md:3–13`). Used `orchestration/gpu-lock.sh`, `rocm-smi --showuse` and
`B/gpu_busy_check.sh:gpu_busy_check` before short batches; a busy check initially declined a run.

`R/codex_review_axes_gfx1201.csv:6–35` records 30 accepted single-solution calls. TN f16, seed 1,
`TENSILE_DB=0x8040`, `B/rowcol_equivalence_harness.cpp` (pre-merge version at `5219c8286c3`),
`M K N --solution ID --mode row|col --dtype f16 --layout TN --uso 0|1`. Locally cross-checked
the hash result against **every** `uint16_t` at `hD[j*M+i]` versus `hD[j*M]` (rows) or `hD[i]`
(columns), after the first-difference loop at `:412–422`; no disagreement. The only overrides were
`TENSILE_FIXED_STAGGERU_MAPPING=0|1` or `TENSILE_FIXED_STAGGERU=0`, never together. Observed for all
three pins (GSU1):

| Arm | USO | internalArg0 | SU / mapping / shift | broken col / row (of 3) |
|---|---:|---|---|---|
| base, map1 | 0 | `0x22200001` | 32/1/2 | 2 / 0 each |
| map0 | 0 | `0x02200001` | 32/0/2 | 0 / 3 |
| su0 | 0 | `0x22000001` | 0/1/2 | 0 / 0 |
| uso1 | 1 | `0x00000001` | 0/0/0 | 0 / 0 |

The 128-token base has one N tile and **already passes columns**. Separately, reran the original
`B/graph_delta_axis.sh --cap 2` using the byte-check harness: 40/40 cells ran two solutions;
base 7/8 column breaks, map0 0/8 column and 8/8 row breaks, uso1 0/8 both
(`R/codex_review_axis_cap2_gfx1201.csv:2–41`). These checks test equivalence within one output,
not bitwise identity between different arms, relaunch invariance or a new API implementation.

`tools/codex_review_replay.sh NEW_DIR` (self-locking): six strict CPU-reference validations passed
with logged index and expected packed argument before timing; explicit USO off. Four interleaved
`base map0 map0 base base base` blocks per pin, adaptive 150/400 ms, 0.2 s gaps. One UID per pin;
all 72 timed slots in `R/codex_review_abba_gfx1201.csv:2–73`. Retain complete, converged blocks
with every CV ≤ .20 (65 converged slots, 6 noisy, 1 stable); all-block results are a sensitivity
check. Sample SD of signed null `200*(nB−nA)/(nB+nA)` across repeats, **percentage points**.
Each entry below shows mean/min time, not a confidence interval (`tools/codex_review_evidence.py:replay`).

| M/N/K, index | Prediction | Retained reps | GM Δ % retained | Null SD retained | GM Δ % all 4 | Null SD all 4 |
|---|---|---|---:|---:|---:|---:|
| 14336/128/4096, 10660 | gain, 1→32 starts | 3,4 | −34.28/−29.99 | 12.76/5.02 | −23.36/−26.49 | 12.25/5.51 |
| 28672/512/8192, 10555 | reuse risk, 2→32 | 1,4 | **+12.64/+13.02** | 3.92/4.80 | +13.66/+14.34 | 3.14/4.26 |
| 4096/512/4096, 10555 | near neutral, 2→32 | 1,4 | +7.70/+7.63 | 0.06/3.91 | +8.36/+6.27 | 23.22/2.99 |

**CONFIRMED** directions for the first two: both metrics agree in all four repeats, including the
large-shape regression. **UNSUPPORTED** neutrality on the third: both retained pairs are slower,
but a noisy A/A pair swings the full mean-time SD and one rejected block disagrees in sign. Two
clean blocks do not establish equivalence. All 78 client processes emitted the same shared-signal
leak warning; no validation failure. No counters establish a cache or channel cause.

**REFUTED (option bookkeeping), UNSUPPORTED (zero cost by construction).** Against
`notes/graph-delta.md:327–342,366–389,548–553,691–692`, `data/graph_delta_samekernel_gfx1201.csv`
has 334 no-ops, 34 inert, 175 ordinary flips, 2 flagged and 5 GSU proposals. The 175 have **135
equal, 28 increasing, 12 decreasing** modeled start counts; 544/550 have literal zero option-A
prediction, not 545. Line 211 accepts 32→5 at +0.52%. `data/benchset_gfx1201.csv:1` lacks
`su_stride`; `tools/graph_delta.py:383–389,451–464` emits shift zero for all, while the exact YAML
join by file, size and solution prefix yields shifts 0/1/2/3 on 67/149/259/75 entries. Thus 483
wrong shifts, **not** necessarily 483 wrong clamps: `effective_SU` is separately imported.
`tools/graph_delta.py:679–728` attaches nearest-band heuristic f16 nulls as measured option A even
to other dtypes. The 16 checks at `:761–837` include hardcoded expectations, not 550 validations.

**Required correction.** Separate no-op, sign-only prediction, unresolved risk and directly validated
UID. Join the real shift (`T/tensilelite/SolutionStructs/Solution.py:5538–5549`). Global cardinality
is not concurrent spread: on a 32×32 tile grid with 32 effective starts, a cohort of eight adjacent
M tiles at fixed N sees eight starts vs one under the two mappings, even though both global counts
are 32. This is a mathematical counterexample to sufficiency, not a measured scheduling trace.
Include the concurrent cohort, address residues and shared-operand reuse, or return unknown. A map0
override retains SU; it is neither two-sided USO nor an SU-off performance recovery. Keep option B
unvalidated: the earlier cross-kernel comparison changes other knobs (`notes/graph-delta.md:655–665`).

### uso-fp8 — boundary witnesses, not a universal policy

**CONFIRMED (limited population).** Reproduced `data/logic_dtype_map_gfx1201.csv` with
`tools/logic_dtype_map.py:main`; all 550 benchset rows map, including 270 FP8-input and 18 I8BH
previously unresolved (`notes/uso-fp8.md:100–103`). This is type coverage, **not** 288 measured
entries. Checked actual accepted index→kernel-name maps and refused sets, not just totals, against
the raw `uso-fp8/raw/*.txt` for `data/uso_fp8_{rowcol_narrow,rowcol_wide,threshold_wide}_gfx1201.csv`:
20 + 24 + 8 off/on pairs match, no observed USO-on breaks (`tools/codex_review_evidence.py:check_axes`).
At M/N/K=4096/4096/2048 TN wide, paired IDs confirm 21 row-only and 19 column-only breaks for each
f32 output pair. Exactly one axis breaks for each admitted ID in the **8**, not 12, paired ≥2-byte
output cases (four input pairs × f32/bf16). It is not general: narrow f8/f8→f32 has neither break,
and wide one-byte outputs mask many. **REFUTED** `notes/uso-fp8.md:256,269–278,621–628`: the f8-output
table tracks **B**, not A (f8 B: columns visible; bf8 B: rows visible). That's an association only.

**REFUTED (scalar exactness, not observed GPU uniformity).** `notes/uso-fp8.md:163–178` infers
order-independence from random permutations. Used the actual narrow seed-1 column-mode row-0 fill,
K=2048 (`B/rowcol_equivalence_harness.cpp:123–138,260–264,395–416`), `_Float16` then `hipblaslt_f8`,
and independent rounded E4M3 arithmetic (`tools/codex_review_evidence.py:narrow_witness`). Summing
identical products in scalar f32 natural order gives `0x1.1ede68p+4` (also exact reference); ascending
product order gives `0x1.1ede70p+4`, difference **2^-17**. Verified with the C++ conversion too.
Ascending order need not be used by a kernel. Replace “exact” by “no observed difference with this
fill/reduction family”; retain the wide adversarial fill and sufficiently wide D.

**CONFIRMED (old threshold unsafe), UNSUPPORTED (iff or universal safety).** The threshold sweep
is column-only (`B/uso_fp8_threshold_sweep.sh:57–69`), eight pairs, not twelve. `N > MT_N` on individual
admitted IDs has 584 true positives, 266 false positives, 2,438 true negatives, zero misses among
3,288 off observations. This is not the same decision as `N > min(MT_N)` for the whole call.
The first 60 f16 IDs miss every break at 32 and 64. At **32**, 127/782 f16 and 2/40 f8/f8→f32
break; at 16 none. The original table contains no 17 (`notes/uso-fp8.md:415–469`).

**New GPU check.** On two first-breaking N=32 IDs, predict a second N tile at 17 for MT16×16×32,
map1 with live stagger. Same lock and release as above; rebuilt the reviewed FP8 harness, seed 1,
`4096 4096 17 --mode col --layout TN --fill wide --solution ID --uso 0|1 --a-type A --b-type A --d-type D`
with `TENSILE_DB=0x8040`. **CONFIRMED** both were admitted, both first differed at column 16 off,
both uniform on: f16→f16 10018 `0x22200001`, f8→f32 9483 `0x23200001` (shifts 2/3), on `0x00000001`
(`R/codex_review_axes_gfx1201.csv:2–5`). This establishes existence, **not** a 127/782 rate at 17,
nor the row clause, other dtypes or unseen solutions. Correct the boundary statement accordingly.

**CONFIRMED (timing arithmetic), REFUTED (descriptor test), UNSUPPORTED (same cost).**
`B/uso_policy_ab.sh:70–88,114–139` uses a per-process **handle** flag, including POL which repeats
the corresponding OFF or ON argument. See `H/clients/common/src/hipblaslt_arguments.cpp:49` and
`H/clients/common/src/utility.cpp:293`. No pinned index or descriptor difference. It takes a direct
flock on the same lockfile, not the required wrapper. Use `gpu-lock.sh`, log the actual UID, and test
descriptor precedence on the same handle before claiming per-GEMM plumbing.

Reproduced `data/uso_policy_cells_gfx1201.csv` from local `uso-fp8/uso_policy_ab.csv` via
`B/analyze_uso_fp8_perf.py:38–83`. All 56 blocks in order OFF ON POL POL ON OFF N1 N2. Of 448 slots,
58 noisy (30/28 at N=16/64, **not concentrated**); 25 incomplete blocks and two >5% adjacent null
spread leave 29. Median null spread 1.77%. No CV filter: retained rows 11 and 21 include stable
ON1 CV 4.21536 and POL2 CV 5.79232. All 29 ON vs OFF mean/min signs agree.

| N, types | Kept / unique shapes | GM mean/min Δ % | Median mean Δ % | Matched shapes, equal-weight mean Δ % |
|---|---:|---:|---:|---:|
| 16 f16 | 8 / 5 | +10.37/+9.18 | +10.38 | 4, +12.17 |
| 16 f8/bf8→f32 | 7 / 5 | +9.14/+8.76 | +6.47 | 4, +8.58 |
| 64 f16 | 8 / 5 | +25.08/+18.38 | +19.12 | 3, +10.77 |
| 64 f8/bf8→f32 | 6 / 4 | +31.81/+30.35 | +29.67 | 3, +41.66 |

`tools/codex_review_evidence.py:policy` matches shapes within N, first pooling repeats per shape.
Requiring converged/CV ≤ .20 gives +9.82/+9.59 at 16 and unchanged 64. POL vs chosen signed null
medians −0.39/−0.38% hide **absolute** medians 1.20/1.56%. Neither “accurate to 0.4%” nor equal dtype
cost follows (`notes/uso-fp8.md:543–570,581–609`). Retain the note's caution about resolving savings.
For `:287–335`, the 128-token restricted +19.06 vs +20.59% reproduces but compares f16 repeats to
pooled f16/bf16 cells. With equal weights over five shared f16 shapes, GM within shape for
`R/uso_perf_cells.csv`, median per arm after CV ≤ .20 and excluding timeouts/parse failures for
`R/fairpair_llm_gfx1201.csv`, I get **+22.575 vs +22.408%**. Aggregation matters; causal attribution
to shape selection alone is not identified.

### feature-enable — distinguish a screen from an executable experiment

**CONFIRMED (model counts only).** Full CPU replay of the submitted parser/predictor, not a new
selection model (`tools/codex_review_split.py:audit_file`; 128 MiB, 1.5% screen, default-selectable
files). Independent counts agree with `data/feature_enable_streamk_{gfx942,gfx950}.csv`:

| Profile | DP entries | Screen candidates | S0 labels | S0 fixed / estimated auto split >1 | S2 whole tiles / all S2 |
|---|---:|---:|---:|---:|---:|
| gfx942 main | 35,561,455 | 197,826 | 28,641,072 | 7,510 / 96,244 | 770,506 / 1,062,242 |
| gfx942 all | 38,486,777 | 239,765 | 30,683,421 | 9,036 / 100,148 | 1,181,129 / 1,532,172 |
| gfx950 main | 960 | 49 | 458 | 39 / 0 | 331 / 451 |
| gfx950 all | 1,062 | 50 | 546 | 39 / 0 | 342 / 463 |

Main S0 is **not** 28,640,192 (`notes/feature-enable.md:483`). gfx950 all = 21,764 S5 + 1,062 DP
+ 42 unrecorded S6 + 77 skipped = 22,945; don't conflate solution with entry counts (`:351–354`).
Of main gfx942 S4, 5,640,433 auto entries generate zero candidates under the submitted model.
Auto splits are the tool's approximation, not launch measurements (`tools/feature_enable.py:541–563`,
`T/src/ContractionSolution.cpp:1732–1806`). No candidate has `confidence=point`: negative best case
and positive saturated case necessarily straddle zero (`tools/feature_enable.py:638–677`). The
main gfx942 S2 checks are seven point **keeps** and two bound candidates, not a point-win stratum.

**REFUTED (same decomposition); UNSUPPORTED (exact zero time).** `tools/feature_enable.py:578–630,664–675`
computes `dp_grid=T*g`, then returns exact zero and copies `dp_path` to `sk_path` for S0 **before**
classifying a lost incumbent K-split. `data/feature_enable_checks_gfx942.csv:6` is itself a counterexample:
M/N/B/K=256/768/1/16384, solution 298, MT128×48, DU16, GSU7, 304 CUs, occupancy 1. T=32 and I=1024.
The incumbent has 224 workgroups, path `ceil(1024/7)=147`; under **its own** edited grid 32 the
unsplit path is **1024**, not 147. See `T/src/ContractionSolution.cpp:1735–1739,2336–2358` and
`T/tensilelite/SolutionStructs/Solution.py:3303–3308` (persistent edit forces GSU0). This refutes
the structural rationale, not a measured speed; even with equal decomposition different assembly
can move time. Resolve split before S0, retain `gsu_eff`, and use a distinct lost-split stratum.

**REFUTED (workspace and fixup assumptions).** One matching file under
`H/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/GridBased/` is
`aquavanjaram_Cijk_AlikC_BjlkC_ZB_UserArgs.yaml:14–16,33149,33164,33257,68336–68337`.
Recorded `_WorkspaceSizePerElemC=112` equals 7×16, not the edited compute width 16
(`T/tensilelite/{Utilities/DataTypes.py:49–54,Common/DataType.py:240–241,SolutionStructs/Solution.py:3467–3478}`).
At tree grid 256, the tool charges 168 MiB instead of 24 MiB and falls back at 128 MiB, labeling
the cause “K too short.” `tools/feature_enable.py:489–521,576,607,912–938` passes the old field and
never sets `reduction_parallel`. As a **host-code reference only**, the generated k-split-aware
path can select parallel here (32 ≤ 304/4, 1024 ≥ 64), giving grid 288 before later checks, not 256
(`T/src/ContractionSolution.cpp:6169–6224,7494–7514`; `shared/origami/src/origami/streamk.cpp:149–171,498–525`).
This is a conditional calculation, not evidence that this complex variant compiles or dispatches.
Re-derive the edited workspace and record actual reduction, grid, flags, USO and fallback before timing.

For static S2 the tool adds positive `c_fix` even when `T % grid == 0` (`tools/feature_enable.py:631–654`).
Whole tiles need no partial fixup (`T/src/ContractionSolution.cpp:7852–7864,7884–7888`); the table
counts these contradictions, not predicted wins. Recompute the split and charge only actual partials.

**REFUTED (unique guard identity).** `tools/feature_enable.py:779–786,827–833,947–1010,1059–1062`
keeps prefixes (default 50/file/regime for guard input, cap 20,000/regime for medians), not a random
census. `checks` drops `file`. In the saved 431,339-row `feature-enable/entries_gfx942.csv` sample,
joining by group, M,N,B,K, solution, MT0,MT1, DU and GSU gives **28/45** guards with multiple matching
files (up to 22; line 6 matches four ZB transpose/conjugation files). `data/feature_enable_checks_gfx950.csv:25–26`
are identical. Preserve path, full size/strides, types/layout and stable UID, verify the actual
incumbent, and report ambiguity/rejection rather than silently changing a kernel. Medians like
+5.36% are sampled model statistics, not hardware deltas or exact entry-weighted medians.

**CONFIRMED (source proxy), UNSUPPORTED (instruction count).** From
`data/feature_enable_codegen_{gfx942,gfx950}.csv` the successful base→sk3 pairs preserve LDS
(19+8), gfx942 VGPR never rises, median source-count changes −3.40%/−4.47%. All 18+8 successful
sk5→sk5_ws pairs add 44 **filtered source lines**. `tools/feature_enable.py:206–219,434–466`
does not disassemble or count executed instructions. Keep the dropped-policy/empty-output checks,
but apply validity and assembly gates to every timed UID; `predict` alone does not do so. No
hardware claim for either accelerator is confirmed by this CPU review.

### Round 1 reproduction

From repo root with the three commits fetched. The first command needs only committed evidence;
`--logic` also uses the shipped YAMLs; `--raw-root` additionally requires the original local logs.
Large logs stay out of git. The split audit imports the trusted, pinned predictor and takes minutes
on one CPU; its counts test internal consistency, not independent hardware validity.

```bash
export PYTHONDONTWRITEBYTECODE=1
tools=polymorphic-tensile/tools
"$tools/codex_review_evidence.py"
"$tools/codex_review_evidence.py" --logic --raw-root "$HOME/pt-data"
out="$HOME/pt-data/codex-review"
mkdir -p "$out"
git show b38ed6af435:polymorphic-tensile/tools/feature_enable.py > "$out/phase1.py"
for arch in gfx950 gfx942; do
    nice "$tools/codex_review_split.py" "$out/phase1.py" --arch "$arch"
done
```

## 2026-12-16 00:10 PST — round 2, first column-mode commit

Reviewed `pt/uso-column-mode` `2f5fb23f55e` against `4f60f5508e7`. The two other successors had
no pushed branch at this checkpoint. Path shorthand is as in round 1, now at the stated commit.

### uso-column-mode — a mixed group can weaken an existing request

**REFUTED (host correctness).** The claim that two-sided restrictions survive the new mode
(`notes/uso-column-mode.md:58–64`) fails for a group ordered **[column-only, two-sided]**.
`H/library/src/amd_detail/rocblaslt/src/rocblaslt_mat.cpp:948` can supply per-member modes.
`T/src/ContractionSolution.cpp:5592,5679,7345–7357` checks stagger individually, but `:1733–1740`
selects the **first nonzero** member and `:3911–3935` packs one stagger for the whole group.
Mode 2 only clears mapping; mode 1 clears all three fields (`:1705–1721`). The first-match rule
is order-dependent now that nonzero values do not all mean the same thing.

**CPU measurement:** `tools/codex_review_grouped.sh 2f5fb23f55e` rebuilt the reviewed host source
and changed headers, reusing matching release host dependencies and the mock probes from
`H/clients/tests/src/row_uniformity_gtest.cpp:3588–3639`. Plain static-grid, 1024³, 128×128 tile,
DU32, shipped mapping 1 / SU16 / shift 1. All nine ordered combinations of modes 0/1/2 admitted
both members individually. The helper returned `(mapping,SU,shift)=(0,16,1)` for `[2,1]` but
`(0,0,0)` for `[1,2]`. **One failing case, exit 1 as expected on this revision**. This tests real
host functions, not a device launch or proof of a GPU row difference. Make the strongest request
win independent of order (two-sided, then columns, then off); gate both permutations and `[0,2]`.

**CONFIRMED (limited scope).** `notes/graph-delta.md:33,555,731` now says 18/23. A single mode-2
request reaches the mapping clamp through the uncollapsed integer setter
(`H/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:2513,2872`, `T/include/Tensile/ContractionProblem.hpp:189–211`).
**UNSUPPORTED:** same-UID selection and time parity are still predictions here. The bool tuning key
aliases 1 and 2 (`H/library/src/amd_detail/rocblaslt/src/{include/TuningCacheStore.hpp:205,TuningCacheStore.cpp:489,611}`);
per-launch clamping is not evidence that the performance choice is interchangeable. Check warm-cache
order and UID, and distinguish `S(0)/S(1)` (start-count ratio) from a time delta. The incorrect 175
equal flips remain at `notes/graph-delta.md:552,691`.

**REFUTED (tool compatibility).** `B/rowcol_equivalence_harness.cpp:612–629` inserts `col0=` between
`hash=` and `name=` and increments summary counters on the first repeat only. Substituting just that
extra field into the f16 N=32 threshold log takes `tools/uso_predictor.py:48–49,62–95` from **782
parsed / 127 broken** to **zero parsed, exit 1**; mixed directories can silently lose those files.
Append the new field after `name` or accept both schemas, require full parse counts and inspect each
repeat. `H/clients/common/include/testing_matmul.hpp:7437–7451` still counts a row-only mismatch under
mode 2 as a strict USO failure; preserve the row diagnostic but enforce only the requested axes.
Align `H/library/include/hipblaslt/hipblaslt-ext.hpp:128–129` and `H/clients/bench/src/client.cpp:771–778`
with accepted values. Sent the concrete issues to the column-mode and FP8 follow-ups.

### feature-enable — additional guard check for phase 2

**REFUTED (prior generation coverage).** The assertion that codegen already proved the guard
variants generate (`b38ed6af435:notes/feature-enable.md:612–614`) fails even a loose committed-only
join. Compare `data/feature_enable_checks_{gfx942,gfx950}.csv` with `data/feature_enable_codegen_{gfx942,gfx950}.csv`
by `(group,solution,mt0,mt1,depthu,gsu)` using `arch/group` and `gsu_in` for codegen: **zero matching
keys on both architectures**, even including failures. The two samples are selected separately
(`tools/feature_enable.py:350–397,947–1010`). The full saved gfx950 entry list also gives multiple
files on 11/30 guard rows. Revalidate each exact incumbent and edited object; don't transfer success
from the sampled kernels. Sent to phase 2 before reviewing its results.

## 2026-12-16 00:13 PST — round 3, before option B measurements

Reviewed `pt/uso-column-mode` through `15dee51d14e` (drivers and predictions `bc22ec7b5f4`).
The other two follow-ups had not published yet. No new GPU data in this range.

### uso-column-mode — the split model ranks 4 ahead of 8

**REFUTED (arithmetic, not a measurement).** `notes/uso-column-mode.md:144–182` specifies a
multiple-buffer rewire: remove the stagger driver, split the summation into `g` interleaved
parts, then reduce them. Its own FP16 compulsory traffic model gives
`B = 2*(4096*14336 + 14336*128 + 4096*128) = 122,159,104` bytes. Extra FP32 write **and** read
cost `8*g*4096*128`, twice the table's charge. Reuse its hypothetical residual
`p = .354*(16/(g/2)-1)/15`; multiply `(1+r)*(1+p)` and divide by `1.354` for the USO1 ratio.

| Split | Extra bytes / B (r) | Residual p | vs base | vs USO1 |
|---:|---:|---:|---:|---:|
| 4 | 13.734% | 16.52% | +32.523% | −2.125% |
| 8 | 27.468% | 7.08% | +36.493% | +0.807% |
| 16 | 54.936% | 2.36% | +58.592% | +17.129% |

Keep both the frozen forecast and a timestamped correction. The algebra does not establish
actual traffic, channel geometry, concurrency or latency. Neighboring `wg1` labels establish
logical split indices, not co-residency (`T/tensilelite/Components/GSU.py:374–387,422–455`).

**REFUTED (most favorable cell).** Even on `B/uso_col_bench.sh:61–65`, Qwen down at
3584/128/18944 has K/N=148, not ≤112, and `r(8)=20.741%`, below 27.468%. The previous SU0
time penalty there is **+63.346%** (four surviving repeats) vs **+35.411%** (two) on the chosen
Llama down cell, geometric means from `R/graph_delta_ab_summary_gfx1201.csv:12–13,31–34`.
Keep the chosen experiment; a failure there cannot exclude all other strata. This calculation
does not assert that the other incumbent admits the split.

**CONFIRMED (runtime path), UNSUPPORTED (object identity and parity).** Library creation sets
`splitGSU=False` (`T/tensilelite/create_library/run.py:1176,1457,2001`); the naming mask and GSU
branch include positive splits (`T/tensilelite/SolutionStructs/Naming.py:105–118,279`,
`T/tensilelite/Components/GSU.py:GSUOn.matches`). The HHS YAML named at
`notes/uso-column-mode.md:113` has 778 user-GSU flags true, 743 solutions at GSU1. This supports
testing a runtime override; it does not prove the edited binary is identical. Compare main and
conversion objects and check actual GSU, GSUC, round-robin and post-kernel. Use the same capable
API for all arms: the default C path rejects positive `--splitk` (`H/clients/bench/src/client.cpp:948`).

**UNSUPPORTED (fail-closed gates).** The adaptive palindromes are eight slots for heuristic and
ten for pins, including two adjacent nulls (`B/uso_col_bench.sh:115–121`). The CSV stores requested
index, not launched UID. The separate argument probe tolerates a failed process and takes only the
first packed word (`:69–106`); resumption counts blank timings as complete (`:123–159`).
`B/uso_col_gate.sh:59–79` ignores exit status and marks zero repeats but not a partial set.
Require exact slots, successful exits, actual same UID, full paired repeat/axis counts, hashes,
sign agreement and matched weights before claiming a speedup or bitwise pass. Sent these issues
and an urgent request to remove an inadvertently tracked session prompt from the integration path.

## 2026-12-16 00:17 PST — round 4, FP8 boundaries

`pt/uso-fp8-r2` first published `607cc921729`; `pt/uso-column-mode` unchanged. The first
`pt/feature-enable-p2` commit `f7763a6b1e6` is covered separately. Notified each author and the
orchestrator of the inadvertently tracked prompts; no private text reproduced here.

### uso-fp8-r2 — which negative predictions were actually challenged?

**CONFIRMED (sample only).** Reconstructed all 48 rows of `data/uso_r2_rule_gfx1201.csv` from
80 raw logs. `tools/codex_review_fp8.py --raw "$HOME/pt-data/uso-fp8-r2/raw"` checks the full
factorial, descriptor mode, declared shape, output count, tile parsed from each kernel name,
admission and refusal sets, total and first differing index against the actual extent. Without
`--raw` it checks just the committed aggregates. The original scorer also reproduced the CSV
byte-for-byte. Four ordered input pairs, TN, wide, K=4096, opposite extent 4096, one invocation
per configuration (`B/uso_r2_rule_sweep.sh:22–50`). Each count below is a solution × shape ×
axis verdict **with USO off**; the same solution appears more than once.

| D / axis | Cells | Admitted | Refused | Extent ≤ own tile | Possible | Breaks | False positives | Policy OFF cells / verdicts |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| f32 columns | 16 | 640 | 12,272 | 580 | 60 | 24 | 36 | 4 / 160 |
| f32 rows | 16 | 640 | 12,272 | 544 | 96 | 32 | 64 | 4 / 160 |
| bf16 columns | 8 | 346 | 6,168 | 292 | 54 | 10 | 44 | 0 / 0 |
| bf16 rows | 8 | 346 | 6,168 | 266 | 80 | 16 | 64 | 0 / 0 |

All 32 f32 pairs preserve admitted names and refusal statuses; zero on-mode failures. Every
break starts at a tile boundary. The **0 misses in 1,280** headline covers 160 distinct f32
indices, **1,124** predicted negatives and only **320** verdicts where the aggregate policy
would switch off (extent 16). No missed breaks, but 100 of 156 possible breaks did not occur.
`B/rowcol_equivalence_harness.cpp:300,452–454,570–615` uses a single run and per-axis 64-bit
hashes. This is evidence about within-run uniformity, not direct byte comparison, a test of
all inputs, or a run-to-run result. **UNSUPPORTED:** counting bf16 masking by subtracting
break totals. Those 173 indices are a different population, never tested on or policy-off.

**REFUTED (robust gate).** In a copy of the paired f8/f8→f32 column N=17 logs, insert
`col0=0000000000000000` before `name=` **only** on `ALGO` lines (column-mode schema at
`2f5fb23f55e:B/rowcol_equivalence_harness.cpp:612`). `tools/uso_r2_rule_check.py:40–58,82–99`
then exits successfully reporting OFF, 0 admitted, 0 violations, sets identical. Independent
reader: 40 admitted, two breaks off, none on. Do not interpret zero parsable verdicts as safe;
parse named fields, require exact counts, tile metadata and completed pairs.

**CONFIRMED (setup), UNSUPPORTED (end-to-end policy overhead).** Four actual descriptors,
one OFF algorithm and checks on all four, a sampled CPU reference for OFF and ON, and an
eight-slot palindrome replace the phase-1 flag comparison (`B/uso_timing_harness.cpp:417–432,
485–559,600–615`). However `B/uso_r2_timing.sh:28–30,59–69` passes a precomputed policy bit
and the timed region excludes deciding and setting the descriptor. POL/selected is a same-mode
null, not the overhead of implementing a policy. `launch()` returns a status (`:516–519`)
ignored in the probe, calibration, warmup and timed blocks (`:567–615`); fail on each error.
`tools/uso_r2_predict.py:96–113` strips the entire internal-argument word; compare low 16 bits
and resolve GSU before the device clamp. `tools/graph_delta.py:428–448` explicitly imports
measured penalties by token band: treat the magnitude as a transfer baseline, not graph-only
derivation. `B/uso_timing_harness.cpp:100–106` repeats the refuted exactness claim from round 1.

## 2026-12-16 00:20 PST — round 5, frozen guards and FP8 methods

Reviewed `pt/feature-enable-p2` `f7763a6b1e6`, `pt/uso-fp8-r2` through `f34b04c685d`.
No new column-mode tip. `L` below means `H/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full`.

### feature-enable-p2 — do not run these five “shapes” or accept the current guard

**REFUTED (range keys).** `tools/feature_enable.py:777–796` takes the first four numbers of
every entry as M,N,B,K. `tools/feature_enable_p2.py:90–104,227–252` matches that prefix and
selects its first size vector. But a Range key stores **min and max pairs** for M, N, batch,
and K (`T/tensilelite/SolutionLibrary.py:111–121`, `T/include/Tensile/PropertyMatching.hpp:873–880`).
All five `data/feature_enable_p2_frozen_gfx950.csv:20–24` guards are outside the selected
ranges: for example `L/gfx950/gfx950/Range/gfx950_Cijk_Alik_Bljk_HHS_BH_UserArgs.yaml:2225–2226`
maps M=9..1536, N=4, B=1, K=2561..5120 to solution 10. Cell 23 uses **9,1536,4,4**,
three coordinates out of range. Cell 20 even has three matching intervals for its prefix
and index. Separate regions from point entries. Mark invalid guards excluded, or predeclare an
in-range instance as a new experiment with a new prediction, not a replay of the old one.

**REFUTED (same incumbent).** Comparing `data/feature_enable_checks_gfx950.csv:11` and
`data/feature_enable_p2_frozen_gfx950.csv:11`, GSU changes **1 → 2** before the edit, S1 → S4.
Under `L/gfx950/gfx950/GridBased/`, `gfx950_Cijk_Alik_Bljk_DB_UserArgs.yaml:112,243–252,488–489`
matches GSU1, solution 0, 16×16×16, UID `0uR2gHHkDF0z`. Picking the first file instead yields
`gfx950_Cijk_Ailk_Bljk_DB_UserArgs.yaml:243–260,489–490`, UID `0uR2gHHVvpGa`, GSU2, different
transpose and stride. Restore the original and re-freeze; `_resolve_candidates` ignores GSU.
Rows 25/26 could represent different transposes with GSU2, not necessarily a single observation
(`gfx950_Cijk_{Ailk,Alik}_Bjlk_DB_UserArgs.yaml:365–382,490–491`). Rows 28/31 **are** different:
in `L/gfx950/{gfx950,gfx950_id75a3}/Equality/gfx950_Cijk_Alik_Bljk_F8BS_BH_BiasSB_HAS_SABV_SAV_UserArgs.yaml:4–5,418`
the profiles and UIDs differ. `tools/feature_enable_p2.py:169–175,214–219,254–264` omits the
profile in both deduplication and output filename. Use the whole profile, problem, tuple, file and
UID. Also correct `DTYPE_NAME` at `:59–62`: codes 11–14 are FNUZ and mixed FNUZ, 15 is Float8
(`T/rocisa/rocisa/include/enum.hpp:36–55`). This is a source risk, not evidence of an actual launch.

**REFUTED (fail-closed analysis, synthetic CPU test).** Feed `tools/feature_enable_p2.py analyze`
the frozen gfx950 CSV and **only** this timing input:

```csv
cell,arm,block,order,us,validated,sk_ran
25,inc,1,1,100,0,0
25,sk3,2,1,50,0,0
```

Result: **two measured, two enables, −50%**, despite zero common blocks, both flags false,
and no actual experiment. Separately, one `[100,75,75,100]` ABBA block on predicted-inert
control 2 yields both `INERT FALSIFIED` and `enable`. `tools/feature_enable_p2.py:344–443`
overwrites metadata, pools even unmatched slots, falls back to a nominal floor, and includes
duplicate aliases in the headline. Require full validated shared blocks, actual UIDs, actual
SK path, positive finite timings, sufficient repeats and a predeclared predicted-win check.
Report aliased or unmeasured cases separately. `cmd_gate` (`:288–332`) returns success even on
failed variants and ignores the requested stealing bit in its comparison; verify the manifest
against every actual built/selected object before accepting any GPU result.

**CONFIRMED (some earlier corrections).** Summing `entries` by `group` prefix and `stratum`
in `data/feature_enable_p2_streamk_{gfx942,gfx950}.csv`, main gfx942 S0 now **28,537,318 /
35,561,455 = 80.248%** (exactly 103,754 fewer). Main gfx950 excluding **416 Range keys** is
**349/544 = 64.154%**, not 419/960. These are counts of modeled entries, not launches or
verified time parity. In `tools/feature_enable.py:599–654,675–703` split resolution precedes
S0, whole-tile S2w receives zero fixup despite a displayed per-partial coefficient, and
`data/feature_enable_p2_frozen_gfx942.csv:6` now uses 16-byte workspace elements and grid 288
with parallel reduction. Among the 45 and 30 frozen rows, **zero** have `delta_worst < 0`.
The nine gfx942 auto-split (`gsu_auto` true and `gsu_eff > 1`) guard midpoints have a median
of **+8.33%**, not the earlier population sample's +5.36%. Compare like for like, and do
not present these as hardware measurements. Sent the counterexamples before results.

### uso-fp8-r2 — corrections checked and timing parser challenged

**CONFIRMED.** The `notes/uso-fp8.md` errata at `f34b04c685d` correct the handle/descriptor,
null magnitude, narrow exactness, paired-cell, operand and threshold errors. In
`notes/uso-fp8-r2.md:84–107` all eight f32 E=17 cells break off, none on. **REFUTED** at
`:80–82,101–103`: 40 indices per pair are 26 distinct MT triples, 20 distinct MT0/MT1 pairs
(unique `_MT..._` in the E=17 raw `ALGO` names). Three have MT_N=16 and six MT_M=16; two and
one respectively **break**. The f16 boundary evidence at `:115–119` was column-only, not both axes.

**REFUTED (parser enforcement).** A synthetic log containing all 15×8 slots with positions
0..7 but **every arm labeled OFF**, two passing validations, four supported descriptors and
`DONE` was retained by `tools/uso_r2_analyze.py:48–81,135–154,203–204`, which even reported
one identical probe pin out of one without a prediction file. Enforce label/order, unique slots,
all planned keys and matching pin/name. The signed-null cutoff is not the absolute noise floor.
For pooled policy differences, report the 16-token weight and sensitivity to clustering the
same seven shapes across bands/dtypes, not just the cell bootstrap (`:85–116,171–195`).

## 2026-12-16 00:25 PST — round 6, probe audit and pre-launch validation

### uso-fp8-r2 — forecasts at `d8c269810d7`, reviewed through `1307c0254e0`

**CONFIRMED (configuration and arithmetic).** `tools/codex_review_fp8.py --raw
"$HOME/pt-data/uso-fp8-r2/raw" --probes "$HOME/pt-data/uso-fp8-r2/timing"` rechecks all
168 `data/uso_r2_predictions_gfx1201.csv` cells, 37 solution indices, without importing the
predictor. Every OFF/ON pair has the same heuristic index and launched kernel name; same
non-stagger dump fields after excluding a teardown warning. Each packed low word equals 1,
OFF SU=32 and ON high word=0. Enumerating the masked driver values after the K-loop clamp
(`T/tensilelite/KernelWriterAssembly.py:8502–8536`) gives 151 mapping-0, 12 inert mapping-1,
three other mapping-1 gaining distinct starts and two losing them on a flip. Replayed the
round-4 `col0` mutation against the new scorer: it now parses both runs and counts the two
breaks. `B/uso_timing_harness.cpp:519–541,629–633` checks launch status and invokes the setter
inside POL. The probe covers OFF/ON only. **UNSUPPORTED:** API wall-time identity, mode-2
selection or bitwise column equality on the 151 from the dump alone (`notes/uso-fp8-r2.md:161–168,
186,191–195`). Pin equality does not prove any of those.

**CONFIRMED (transfer model only).** `notes/uso-fp8-r2.md:176–190` now distinguishes empirical
band magnitudes. Recomputed predicted ON GM +8.530% f16, +7.166% per FP8 stratum, +7.506%
pooled. Predicted policy gap +2.445 points pooled. **UNSUPPORTED (precision)**: even with
zero launch noise, resampling these frozen cells alone with replacement (4,000 draws, seed
20261216) gives a central 95% gap interval [1.650,3.243] pooled but [1.048,4.242] f16 and
[1.034,4.193] per FP8 stratum. Tight per-cell nulls cannot guarantee sub-point uncertainty
within a stratum. Distinguish panel composition from timing uncertainty. The declared P3 test
requires both launches active, **38** matched shapes/bands per FP8 stratum before exclusions,
not all 42 as in `tools/uso_r2_analyze.py:219–229`.

**Before independent timing reduction**, retain the authors' filter/estimand and also show all
complete pairs, equal weight by token band and the seven-shape leave-one-out range. For P2 use
their individual `max(1%,3×floor)` criterion. For P3 report the matched active contrast, mean
vs minimum block signs, and uncertainty clustered by shape; don't equate a nonsignificant test
to equivalence. For P5 show the contribution of the only policy-OFF band separately. These
secondary diagnostics do not replace the frozen analysis.

### feature-enable-p2 — CPU gate counts vs the GPU driver at `611a297e866`

**CONFIRMED (local gate CSVs).** Counting `requested_tps=StreamK` × `status` in the then-local
`gate942.csv` and `gate950.csv` for `sessions/feature-enable-p2/STATUS.md` gives 34 ok, 8 errors,
2 empty out of 44 and 44 ok, 6 errors, 2 empty out of 52 respectively. These count **variants**,
not cells. `tools/feature_enable_p2.py:60–65` fixes the dtype mapping. `:456–510` prunes by
file/index but `:531–569` makes bench rows from the frozen cells without proving the edited UID
survived. In particular the driver neither carries over the exact size suffix nor honors complex
conjugation. The existence of a different same-type pair in the library is insufficient.

**REFUTED (driver enforces identity and validation).** CPU mock of `bench/remote/fe2_run.py:main`
with no device or remote access. Cell 11, dimensions 128×128×1024, batch 1. Mock `run` lists
MT256×256×8 pair 99/100 **before** correct MT16×16×16 pair 1/2, each differing only in
`TPSN` vs `TPSSK`, both with `WASG`. Both launch summaries and both validations return 2;
incumbent calibration returns 100 µs; all 16 timing attempts return 2. Result: **measured**, pins
**99/100**, zero timing rows. `:142–169` matches the first name-token set, never checks the
commented MT or the UID (`H/clients/common/include/argument_model.hpp:71–75`). `:170–218`
records but does not gate failures; `:125–127,215` omits the metadata the analyzer needs.
Filter by actual manifest identity, require validated launches and all alternating ABBA/BAAB
blocks, and verify effective assignment/stealing separately. The counts above do not verify
any hardware result. Sent the reproducer and required fixes.

## 2026-12-16 00:30 PST — round 7, column-driver inputs and scoped build identity

### uso-fp8-r2 — the correctness gate and timer use different scales

**CONFIRMED (design), UNSUPPORTED (gate coverage)** at `ae6b6f077cd`. The new driver selects
all 17 mapping-1 cells plus seven f8/f8 128-token controls (`B/uso_r2_colmode.sh:36–42`),
not a representative sample of 168. `:45–60` accepts a cached summary and does not require
success, finite outputs, more than one launch, or a COL argument probe before timing.
`B/uso_timing_harness.cpp:427–429,447,554,608–614,645–655` adds a third reference check,
an optional COL probe and enqueue timing. `tools/uso_r2_analyze.py:56–84` still expects two
validations; keep COL separate from POL. Verify actual selections across the two builds.

**CPU counterexample to assuming finite gate data.** The two f16 mapping-1 cells pin 10132,
M=1024, K=4096, N=2048/8192. The timer uses alpha=2^-10, the gate uses **1**. Reused
`B/rowcol_equivalence_harness.cpp:123–133,145–151,224–229,301,395–419,456` on CPU: for each
distinct row or column index `j`, take the double-precision dot of the FP16 encodings of
`fillvalWide(0,k,4096,1)` and `fillvalWide(j,k,4096,1 XOR salt)`, then cast the sum to FP16.
Column test (`salt=0xA5A5A5A5`): **24/1024** nonfinite, first index 8. Row test
(`salt=0x5A5A5A5A`): **42/2048** or **188/8192**, first index 2. These are CPU references,
not measured GPU differences. Saturation can hide order sensitivity. Match the scale and check
finiteness in both axes before interpreting a uniform result. Sent to the author.

Added `tools/codex_review_policy.py` for the upcoming 168-cell reduction, checking exact
probe name, pin, mode, slots, validations and complete positive blocks. Negative tests on a
copy of one log rejected all-OFF labels, truncation, mismatched pin, duplicate position and
failed validation. No provisional timing result is promoted from the partial panel.

### feature-enable-p2 — an edited solution must not reuse the incumbent UID

**REFUTED (reproducible build identity)** at `611a297e866`. Calling `edited_state` on the
frozen gfx950 cell 11 solution returns `0uR2gHHVvpGa` for **all three** of incumbent, sk3 and
sk5_ws. `tools/feature_enable_p2.py:195–210` copies the ID; `tools/feature_enable.py:153–155`
doesn't invalidate it. `T/tensilelite/Contractions.py:1372–1375` marks such IDs stored;
`T/tensilelite/create_library/run.py:1749–1805,1954` rejects a single stored UID for two
indices in one architecture. This matters even if assembly passed. Drop the UID on edited
states only, save the final generated UID mapping, prove one-to-one pairing, and record any
out-of-band preprocessing. Separately, applying `bench_args` to the 45 gfx942 frozen rows gives
six over the default validation cutoff: **2, 5, 20, 23, 28, 39**. That is before pruning;
never describe such a survivor as validated based on `bench/remote/fe2_run.py:181–192` alone.

## 2026-12-16 00:34 PST — round 8, full policy panel from raw logs

`pt/uso-fp8-r2` remained at `ae6b6f077cd`, column mode `15dee51d14e`, feature phase 2
`611a297e866`. The FP8 panel finished locally **before** a result CSV appeared at this tip.
The following are independent checks of the frozen claims (`notes/uso-fp8-r2.md:123–195`),
not an attribution of unpublished conclusions to the authors.

### uso-fp8-r2 — the policy gap survives; the transfer misses by dtype

**CONFIRMED (this panel).** `tools/codex_review_policy.py "$HOME/pt-data/uso-fp8-r2/timing"`
checked **168/168** local `time_*.txt` against the corresponding probes, all 15×8 slots each
(20,160 timed blocks), correct labels and order, pin and full kernel name, OFF and ON sampled
validations, support and positive times. No missing or discarded cell. Median cell floor 0.344%;
maximum absolute signed-median null 0.865%. Events are measured on the local gfx1201, ROCm 7.2;
the recorded result for a block is its mean per launch, not individual launch samples
(`B/uso_timing_harness.cpp:639–655`). The authors' `tools/uso_r2_analyze.py` rerun with the same
logs and frozen predictions reproduced retention, point estimates and the following two-stage
intervals (seed 20261216, 2,000 draws). The independent checker uses the same paired-round
median then geometric mean, and adds a separate shape sensitivity test.

| Input → output | n | ON vs OFF % | ON forecast % | Absolute error, mean pt | ON − POL pt | 95% interval pt | Mean vs min sign conflicts |
|---|---:|---:|---:|---:|---:|---:|---:|
| f16/f16→f16 | 42 | +17.447 | +8.530 | 16.122 | +4.447 | [1.13,9.62] | 11 |
| f8/f8→f32 | 42 | +6.450 | +7.166 | 7.804 | +1.727 | [0.33,3.92] | 9 |
| bf8/bf8→f32 | 42 | +5.115 | +7.166 | 7.145 | +1.386 | [0.29,2.79] | 13 |
| f8/bf8→f32 | 42 | +6.623 | +7.166 | 8.153 | +1.590 | [0.36,3.28] | 11 |
| All | 168 | +8.799 | +7.506 | 9.806 | +2.241 | [1.21,3.72] | 44 |

**P2 CONFIRMED.** All 12 inert cells pass the declared `max(1%,3×floor)` rule (max absolute
median 1.78%); not an assertion of exact zero. **P5 CONFIRMED for a positive pooled gap**:
deleting one projection at a time gives +1.506..+2.637 points, equal token-band weighting
unchanged. Resampling the seven shapes as intact clusters gives [0.970,3.951]. The latter is
the exact percentile interval over all 7^7 ordered draws conditional on observed round medians,
not another independent experiment (`tools/codex_review_policy.py:shape_interval`). Replacing
POL with its nominal arm gives +2.274 points: almost all of the measured difference is explained
by turning USO off at 16 tokens. It is **not** a 2.241% improvement for an arbitrary workload.

**P5 precision and literal null condition REFUTED.** The pooled interval half-width is 1.255
points, not under 1. In 17/168 cells absolute median POL/matched exceeds the corresponding
median absolute null floor (16/140 classified ON, 1/28 OFF). No discrepancy passes the stronger
`max(1%,3×floor)` screen. A median is not a simultaneous significance cutoff. Enqueue time
was logged on **126/126 FP8 but 0/42 f16** cells (max host/GPU block ratio 0.452 where logged),
so one cannot infer the full panel was free of host overhead. The timing format changed at
`ae6b6f077cd:B/uso_timing_harness.cpp:645–655`.

**P3 UNSUPPORTED as a causal claim.** Among the 38 jointly active matches per FP8 stratum,
the GM of `(1+delta_fp8)/(1+delta_f16)` minus one is −8.749%, −9.987%, −8.601% in table order.
Exact 95% shape intervals are [−17.497,−0.052], [−19.443,−0.756], [−17.602,−0.096]%. Those
point estimates contradict a zero-cost-difference forecast here, but the intervals do **not**
exclude zero by several points as stipulated. No match shares the full MT triple with f16;
only nine per stratum share both S and mapping. Output type, footprint, geometry and timer
instrumentation also differ. Do not conclude an isolated input-byte effect.

**Sensitivity, not another retention rule.** Comparing each cell's pooled ON/OFF mean ratio with
its ratio of minimum recorded block means, 44 signs conflict, seven even when both magnitudes
exceed `max(1%,3×floor)`. Fifty cells have at least one slot with sample CV >0.20 across rounds.
For f16 Qwen gateup at 128, −5.38% by pooled mean becomes +18.36% by minimum and +19.07% by
paired median. Keep the predeclared robust analysis rather than substituting individual minima.
Corrections and diagnostics sent to the FP8 session.

## 2026-12-16 00:39 PST — round 9, more K starts can still lose

### uso-fp8-r2 and uso-column-mode — P6 vs the mapping rewire

**CONFIRMED (sample only).** Same three tips as round 8. Independently joined the local
`uso-fp8-r2/colmode/{time,gate_col,gate_row}_*.txt` to the original probes and frozen design
at `d8c269810d7:data/uso_r2_predictions_gfx1201.csv`, not a glob of successful timings.
`tools/codex_review_policy.py TIMING --colmode COLMODE` checks those four sources, plus
complete `probe_*.txt` when present. Measured local gfx1201, ROCm 7.2, driver at
`ae6b6f077cd:B/uso_r2_colmode.sh:36–63`. All 24 pinned names match across gates, timer and
original probes. All 2,880 slots present in order, all three sampled validations per cell
passed. **24 uniform columns, 24 nonuniform rows** by single-launch hashes; not direct byte
comparisons or a repeatability test. Only eight COL probes complete at this snapshot; those
eight retain SU, shift, low 16 bits = 1 and the rest of the launch with mapping 0. A ninth
file had just a header and is not counted. No claim of full argument coverage yet.

Using the frozen §2 signed-null rule (`notes/uso-fp8-r2.md:133–142`) drops one of 24:
f8/bf8 Qwen down, 64, pin 7886 (null −1.248%, floor 1.454%, COL −11.094%). All percentages
below compare COL with OFF. The last column applies P2's screen descriptively, not as a new
P6 test or a confidence interval.

| Original driver | All n / GM % | Kept n / GM % | Kept range % | Median floor % | Beyond max(1%,3×floor) |
|---|---:|---:|---:|---:|---:|
| mapping 1, one start | 12 / −21.456 | 11 / −22.335 | −45.429..−1.287 | 0.410 | 10/11 |
| mapping 1, active | 5 / +3.761 | 5 / +3.761 | +1.089..+8.272 | 0.265 | 5/5 |
| mapping 0 controls | 7 / −0.053 | 7 / −0.053 | −0.526..+0.449 | 0.447 | 0/7 |

**REFUTED (per-cell price and monotone sign).** At M=1024 K=4096 N=512 on KV, FP8 pins
9468, 1514 and 7886 go **8 → 16** starts but take **+1.692%, +1.134%, +1.089%** longer
(floors 0.134, 0.265, 0.181%). Each is slower in **14/15** rounds vs OFF and **15/15** vs
the inner NUL. Both pooled mean and minimum-block ratios have this sign. Even the proposed
inflated footprint `N*K*1*16` is just 32 MiB, below the 64 MiB guard in
`15dee51d14e:notes/graph-delta.md:536–553`. For f16 pin 10132 at N=2048/8192, 16/32 → 8
starts, the forecast was 0/+0.46%, observed +8.272/+6.847%. The N=2048 result is sensitive:
pooled mean +6.121%, minimum −2.133%, successive five-round medians ≈0, +8.578, +9.373%.
The N=8192 result has 15/15 positive rounds and all five-round medians above +6.5%.
Five of seven controls flip mean/min sign inside the noisy control stratum. Do not infer a
168-cell geomean from this sample or transfer the sign in `notes/uso-column-mode.md:79–85`.

**Structural counterexample, not a hardware diagnosis.** With WGM=+8, no cluster, GSU1,
16×8 tiles and local serial ID `s` in the full band, `(wg0,wg1)=(s div 8,s mod 8)`
(`T/tensilelite/Components/WorkGroupMappingAlgos.py:375–438`; runtime driver at
`T/tensilelite/KernelWriterAssembly.py:8518–8536`). In each aligned eight-ID window the
number of different starts goes **8 → 1**, the opposite of the global trend. This is a
reason to represent order and local reuse in the graph, not evidence that the scheduler
co-issues eight consecutive workgroups or that particular channels collide. Sent to both
sessions. **UNSUPPORTED:** a new parity guarantee based on this window alone.

**CPU before replay.** Compared same-basename gfx1201 objects under each local release's
`Tensile/library/gfx1201` with `filecmp.cmpfiles(..., shallow=False)`: 152/152 `.co` and
2/2 `.hsaco` byte-identical. Unbundled the TN F8F8_SF8 and HH_HH SAB/SCD objects with
`clang-offload-bundler`; located the full names from pins 9468 and 10132 with `readelf -Ws`.
`llvm-objdump -d` shows signed WGM compare to 1 at offsets 0xd1a04 / 0x71841c followed by
mapping mask 0xe000 at 0xd22f4 / 0x718d3c and compare 0x2000 at 0xd2344 / 0x718d8c.
This checks the available artifacts, not their build provenance.

## 2026-12-16 00:46 PST — round 10, a better Stream-K filter still accepts invalid data

### feature-enable-p2 — `09a6a1b1615` through `377577fe6a7`

**CONFIRMED (code corrections).** `tools/feature_enable_p2.py:195–210` removes the copied
UID from new edits. `:296–312,515–541,637–679,681–712` adds an assembler check, a resolved
edit-inert test, conjugation and input-type handling, and skip logic with a supplied manifest.
`bench/remote/fe2_run.py:152–181` now filters on the MT token. These are real improvements
but neither an index in the input YAML nor adjacency proves the final **UID**. Removing the
session prompt in `377577fe6a7` did not erase its earlier history.

**REFUTED (successful checks required).** Run `tools/codex_review_guard.py 377577fe6a7`
on CPU. **Three false accepts**; exit 1 intentionally signals a failed negative test.

1. `driver_case` supplies an expected MT16×16×16 PGR1 incumbent and offers only same-MT
   PGR2 index 99 plus its sk3 at 100. All summaries and validations fail (rc 2). With
   `--no-time` the driver reports **validated**. Token overlap is only a ranking; `:157–183`
   never requires a match and ignores the index returned by the edit query.
2. Same fixture with timing: one valid calibration, all 16 timed calls fail. **Measured**
   with zero timing rows (`:191–217,231–250`). No new measurement disproves this negative test.
3. `reducer_case` uses frozen gfx942 cell 6, only inc=100 µs at block 0 and sk3=80 µs at
   block 1, both position 0, `status=not run`, both norm errors `rc=2`, `sk3_dpOnly=yes`.
   **Enable**, despite no paired block and an explicitly marked fallback. Also device K-loop
   `iters=1024` becomes timing `iters=600` (`tools/feature_enable_p2.py:403–476`).

Require the actual post-build UID and returned index on every arm, successful applicable
validation, and an effective-path check distinct from successful launch. Verify finite positive
times, two slots per arm in each of the four expected blocks with the prescribed positions,
and no duplicates. Do not promote an unpaired row, a fallback or an identified loss in the
forecast to a feature enable. Report the minimum of **call means** as such, not a minimum
launch time. Preserve both meanings of `iters` in different columns. The summary at `:490–500`
also needs to deduplicate `duplicate_of` references. Sent the counterexamples to the session.

**UNSUPPORTED (coverage inference).** Joined then-local `cells942_v2.txt` and `cells950.txt`
by cell to `data/feature_enable_p2_frozen_gfx{942,950}.csv` (all frozen fields match the local
copies). Staging, **not a hardware result**:

| Arch | Frozen / unique | Nonempty commands | S0a / S0b / S0c | S1 / S2 / S2w | S4 | GSU auto |
|---|---:|---:|---:|---:|---:|---:|
| gfx942 | 45 / 45 | 34 | 2 / 2 / 1 | 6 / 4 / 5 | 14 | 20 |
| gfx950 | 30 / 28 | 11 | 0 / 3 / 3 | 0 / 0 / 0 | 5 | 0 |

The six large gfx942 cells in round 7 **all** survived; by default validation is skipped for
them (`bench/remote/fe2_run.py:116,202–208`). On gfx950, 26 and 31 are duplicate references,
14 rows lost to CPU gates, three to fused multi-device requirements. None of the invalid Range
keys is staged to launch. Cell 11's incumbent mismatch still matters. On these samples alone,
one cannot validate gfx950 S1/S2 or infer a library-wide inert proportion.

### uso-fp8-r2 — completion of the COL launch checks

**CONFIRMED.** Repeated the round 9 probe check at `ae6b6f077cd` once **24/24** COL probe
files ended in DONE. All three probe dumps per cell match the frozen pin and full kernel name,
OFF matches its forecast, ON has zero stagger fields, COL retains SU and shift with mapping 0,
all low words equal 1, and the other argument lines match within each triple. HEUR2 also
reports the OFF index in every case. This is separate probe evidence, not dumps of the timed
blocks. No change to the single-launch gate caveat. The optional locked byte replay has not
launched yet: contention and the busy check prevented it.

## 2026-12-16 00:49 PST — round 11, complete column gates and two row exceptions

### uso-column-mode — `15dee51d14e`, local raw files before publication

**CONFIRMED (P1/P2 configuration and P4 column clause on these inputs).**
`tools/codex_review_column.py "$HOME/pt-data/uso-column-mode"` checks the original design at
`7eda4f8f55a:R/graph_delta_pins_gfx1201.csv`, plus the expanded gate and the 16 heuristic
cells (`B/uso_col_gate.sh:42–76`, `B/uso_col_bench.sh:53–107`). Local gfx1201 ROCm 7.2.
All **288** raw launch dumps match the exported kernel names and packed words across three
launches per configuration, including GSU=1. Pinned: `0x22200001` base → `0x02200001` COL
and explicit map0, `0x1` USO1. Heuristic: base = COL, mapping 0 and SU32, shift 0/1/2 on
3/9/4 cells respectively; `0x1` USO1. Same algorithm index and name **within** each gate
cell. All **864** ALGO lines reconcile with 288 complete three-repeat gate logs. All repeated
whole-D hashes agree. COL and its identity control (map0 if pinned, base otherwise) match on
both inputs in every case. These are hash checks, not byte-for-byte comparisons.

| Cohort | Distinct indices | Base column failures | COL column failures | COL row failures | USO1 failures either axis |
|---|---:|---:|---:|---:|---:|
| Original pinned timing cells | 4 | 6/12 | 0/12 | 12/12 | 0/12 |
| Pinned including other token count | 4 | 12/24 | 0/24 | 23/24 | 0/24 |
| Heuristic | 8 | 0/16 | 0/16 | 15/16 | 0/16 |

**REFUTED (P4 always breaks rows).** P4 at `notes/uso-column-mode.md:90–93` predicts a
break whenever both M tiles and effective SU are at least two. Two exceptions under the
tested narrow fill: additional KV N=128 pin **10614** (MT64×256×32, 16 M tiles, shift 2,
SU_eff 32) and planned Qwen gateup N=128 heuristic **10475** (MT64×128×64, 296 M tiles,
shift 1, SU_eff 16). Both have 16 possible starts by the mask at
`T/tensilelite/KernelWriterAssembly.py:8499–8536`. In both logs `*_t128_s{10614,-1}_col_row.log`,
all three repeats have `distinct=1`, `first_diff=-1`. Different starts make breaks possible,
not mandatory after rounding. No evidence that either solution is safe for arbitrary rows.

**Limit on interpretation.** In the additional fixed-pin N=128 vs N=512 check, the COL first
column hashes match for **12/12** pairs. Without pinning the heuristic changes index on **8/8**
and first-column hashes differ on **7/8** (exception: Qwen down). This is not a same-launch
column failure. `B/rowcol_equivalence_harness.cpp:609–612` marks this diagnostic explicitly.
No claim about another extent is required for the column clause. `B/uso_col_bench.sh:120–162`
has no index/UID logging in adaptive trials; do not confuse the separate probes with proof of
each timed launch's identity. Sent these distinctions to the session.

**Before timing reduction:** use the full four repeats with exact mirrored order and two null
slots. Report all complete repeats and the earlier convergence/CV≤0.20 filter separately
(`B/graph_delta_report.py:56–79`). Compare mean and minimum signs. In addition to the published
repeat-weighted estimate, give each design cell one vote via median repeat delta then GM.
Measure the independent nA/nB noise and the COL/map0 null on pins, COL/base on heuristic. Keep
the three round 1 checks visible even if their repeats are dropped; do not redefine parity by
enlarging the floor after seeing a miss.

## 2026-12-16 00:57 PST — round 12, published policy and column-mode estimates

### uso-fp8-r2 — `256c519a8f7`

**CONFIRMED (retained data and new gates).** The revised `tools/uso_r2_analyze.py` reproduced
`data/uso_r2_{cells_gfx1201.csv,colmode_cells_gfx1201.csv,summary_gfx1201.txt}` byte for byte.
Independently matched pins, frame, timing reductions and six numeric fields on all **168 + 23**
published rows. The 24 COL gates now contain 144 finite launch checks: exact same algorithm line
including whole-output hash on all three repeats of each input, 72 column passes and 72 row
failures. The earlier overflow concern does not apply to those logs. Reproduce from repo root:

```bash
logs="$HOME/pt-data/uso-fp8-r2"
polymorphic-tensile/tools/codex_review_policy.py "$logs/timing" --colmode "$logs/colmode" \
  --reported 256c519a8f7:data/uso_r2_cells_gfx1201.csv \
  --reported-colmode 256c519a8f7:data/uso_r2_colmode_cells_gfx1201.csv
```

**REFUTED (denominator and evidence label).** `notes/uso-fp8-r2.md:310–347,372–376` and
`sessions/uso-fp8-r2/STATUS.md` summary: **−1.54% is neither a 168-cell measurement nor a
168-cell GM under the stated rule**. With the 151 mapping-0 cells set to zero, the 16 retained
flips yield −1.5424% over **167**. The mixed stratum gives −0.8897% over **41**. The all-168
projections are −1.5333% (mixed −0.8686%) if the drop contributes zero and −1.6022% (mixed
−1.1458%) if its raw timing is restored as a sensitivity check. The other three stratum estimates
reproduce. These are assumptions, not extra measurements. Keep round 9's measured split: all
five live flips **lost**; the P6 scorecard at `:361` omits the three FP8 losses. The transferred
band price is +0.6%, not zero, at 8192 (`:187–188,200,349`).

**UNSUPPORTED (equivalence).** Overlapping marginal intervals don't show the three FP8 costs
are equal (`:251–255,358`). Pairing the same 38 active cells and using the exact seven-shape
resampling of round 8 yields the following ratios of ON/OFF ratios. Each pair matches MT, S
and mapping. This is a sensitivity check conditional on round medians, not a new preregistered
test, multiplicity-adjusted claim, or isolation of dtype.

| Left / right | GM − 1 | 95% shape interval |
|---|---:|---:|
| f8/f8 vs f8/bf8 | −0.162% | [−1.133,+0.568]% |
| f8/f8 vs bf8/bf8 | +1.375% | [+0.100,+2.695]% |
| f8/bf8 vs bf8/bf8 | +1.540% | [+0.043,+3.143]% |

**Corrections.** `data/uso_r2_cells_gfx1201.csv:24,64,67,108,150`: KV at 64 tokens costs
**19.93–26.54%** on FP8, not 25–27%. At 2048/8192 “≤1.8%” for f16 describes rounded **band
GMs**, not the KV pin (+14.15/+7.61%). FP8 on these bands spans −1.944..+0.578%; no observed
large slowdown, not proof of zero. P5's revised interval [+1.24,+3.80] in `:267` supersedes
`:360`; it supports positive savings, not an exact forecast. Round 1 excluded noisy blocks;
duration, instrumentation and selection also changed, so the cause in `:241–247` isn't isolated.

**REFUTED (parser enforcement, not actual results).** Copied `time_f16_f16_f16_llama3-8b-kv_t2048.txt`
from `colmode/` twice into a fresh directory, deleted `VALID uso=2` and replaced the first
` COL ` by ` POL ` in one copy. The revised analyzer with `--pred` reports **retained 2,
not retained 167**, despite one unique key. `tools/uso_r2_analyze.py:58–98,171–202` accepts either
arm label per slot and two validations in either mode; it counts rather than rejects duplicates.
`B/uso_r2_colmode.sh:45–53` reuses any SUMMARY, including old one-repeat logs. Require the exact
mode, repeat count, zero nonfinite elements and unique keys, and include the new gate build in
the reproduction recipe. Sent corrections to the session.

## 2026-12-16 01:01 PST — round 13, revised Stream-K checks

### feature-enable-p2 — `01591289188` through `2885be012b7`

**CONFIRMED (staging, not measurements).** Joined `data/feature_enable_p2_gate_gfx{942,950}.csv`
to the revised frozen files and local `cells{942,950}_v3.txt` by cell: all files, groups and run
flags agree. gfx942 stages **34/45** static edits, no stealing arms. Gated out: 8 errors, 2 empty,
1 assembler failure. gfx950 stages **13/30** static, **12** with a stealing variant, including
new S1 cell 11 (restored GSU1); no Range commands. Cells 25 and 26 now have different transpose
files. Source cells 28 and 31 are no longer deduplicated at freeze but all three names match in
`names950.csv` joined to `logic950/manifest.csv`; 31 is skipped. There are 53 distinct names in
56 records on gfx950 and 79/79 on gfx942, unchanged after the driver's K-token stripping.
No evidence of which UID was picked on duplicated names. `bench/remote/fe2_slurm_run.sbatch:18–27`
now checks the scoped **host** library, not the device library or provenance of prior runs.

**CONFIRMED (partial fixes).** `tools/codex_review_guard.py 2885be012b7` runs the new driver
and reducer against a synthetic bench on CPU. Repeated at `d77453dd3cb`. Both reject the old
wrong-PGR pair; 8/16 successful timing calls are incomplete; no launch summary is invalid. A
failed validation no longer enables, although it is still timed and included in the measured
summary as UNVALIDATED (`tools/feature_enable_p2.py:573–614`). The script's positive control
enables, keeping K-loop iterations separate. Hardware tests were **not** run by this review.

**REFUTED (fail-closed enable).** Both revisions give **4 false accepts in 9 negative tests**,
exit 1. `tools/codex_review_guard.py:exact_bench,exact_cases` uses real frozen gfx942 cell 11
(S1, T=8, predicted grid 96), synthetic names, four ABBA/BAAB blocks at 100 vs 80 µs. Each
one of these changes **alone** still returns `guard=enable`:

| Mutation | Why it passes at `2885be012b7` |
|---|---|
| Index query 100 reports **777** with the wanted name | `bench/remote/fe2_run.py:198–210` tests the name only, then records the requested index. |
| **dpOnly=yes**, workspace fallback, skTiles=0, final=tiles=8 | `tools/feature_enable_p2.py:540–547,563–580` tests only nonempty final and rc; the fallback note does not veto enable. |
| All 16 positions set to 0 | `_load_run` at `:459–467` discards `pos`; two times per arm per block suffice. |
| Omit cell 11 from the manifest **and** omit the recorded names | `:454–456,524–539` compares missing to missing. |

Require nonempty observed identities, emitted UID if present (`H/clients/common/include/argument_model.hpp:71–75`),
returned index, exact positions and matching validation. Gate partial work separately from the DP
path and distinguish effective dynamic queues from a requested stealing edit
(`T/src/ContractionSolution.cpp:8357–8364,8394–8434`). Keep whole-tile controls as controls.
`bench/remote/fe2_run.py:231–241` also labels a no-time pass “validated” without checking its
arm statuses. Do not conflate a screened best-case candidate with a predicted win: the staged
gfx942 candidates 6 and 37 have **+5.1%** and **+65%** midpoints. Sent these corrections.

## 2026-12-16 01:06 PST — round 14, regenerated splits and runtime evidence

### uso-column-mode — `3a0f06a0030` through `bc7b4815f29`

**CONFIRMED (P1/P2 gates, P5a and the code-object part of P5d).** All 96 published argument
rows and 308 gate summaries in `R/uso_col_*.csv` agree with the local logs, including the two
row exceptions from round 11. On the two N=128 down projections, the scoped control's kernel
name, UID, predicates, geometry and all other solution fields match full-library 10613 except
for `index=729`. Both base and USO1 hashes match on both axis inputs. All **36** main and
**24** post-GSU probe launches at `B/uso_col_optb_ab.sh:38–62` have the expected arguments:
WGM8, base `0x01200001`, USO1 `0x1`, splits `0x4/8/10` (hex), GSUC and round-robin bits 15
and 14 both clear (`T/src/ContractionSolution.cpp:2036–2081` at review base). Main grids are
128g or 112g workgroups; for g>1, `PostGSU{g}_VW4` receives the main output workspace, g, and
512 or 448 groups respectively. Runtime `--splitk 8` and rebuilt g=8 agree on kernel names,
grids and non-address arguments. For each **rebuilt** split both axis hashes are uniform and
repeatable on three calls per input; every such whole-output hash differs from USO1's.

**REFUTED (only the default changes, `notes/uso-column-mode.md:269–291`).** Compared the
available artifacts, not a fresh build. `B/uso_col_optb_build.sh:71–75` diffs different parent
directory names; that command alone doesn't compare the assembly inside them. Matching relative
paths *below* `build_tmp/{CONTROL,GSU4,GSU8,GSU16}` gives **718/718 identical `.s` files** per
variant, no normalization. Every scoped library file except the per-type MsgPack matches the
control, including the conversion object. The scoped and full conversion containers differ,
but their three **used function bodies** match byte for byte (6204, 6384, 18624 bytes). All
309 release device files match the local baseline (`diff -rq`). Decode `*.dat.zlib`:
only solution 729 changes, but its **name**, `sizeMapping.globalSplitU`,
`WorkgroupNumberCheck=[64,64,g]` and `GlobalSplitUCheckMinK=[32,g]` all change. The last two
read a nonzero user override first (`T/include/Tensile/ContractionProblemPredicates.hpp:2139–2150,2222–2233`),
so this does **not** refute the runtime path here. At g=8 the K bound becomes 256 vs 0, not
binding on either problem. `solutionUid=366143595342083825` stays fixed because the edited
YAML retains the stored ID (`B/uso_col_optb_build.sh:33–49`, `T/tensilelite/Contractions.py:1372–1375`).
Use library variant plus effective split, not UID alone, to identify an arm.

**UNSUPPORTED (runtime output identity).** `B/uso_col_optb_gate.sh:26–41` has **no b8rt**;
matching launch probes do not themselves compare output bytes. In a scratch copy, dropping
the last Qwen b16 row repeat still prints `2/2` uniform and `2/2` repeatable, exit 0
(`B/uso_col_report.py:128–160`); the real 60 records are complete. The independent checker
rejects this mutation, an altered g=8 packed word and a wrong post kernel separately. Sent
corrections. For the timing audit keep round 11's strict and all-complete reductions alongside
the newer per-slot rule; use b8rt/b8 as another same-launch control. Reproduce on CPU:

```bash
polymorphic-tensile/tools/codex_review_column.py "$HOME/pt-data/uso-column-mode" \
  --reported bc7b4815f29 --build "$HOME/pt-build/uso-column-mode"
```

## 2026-12-16 01:14 PST — round 15, a rate masquerading as a time

### feature-enable-p2 — `ec435c32c34`, first MI355X report

**REFUTED (units and sign, cell 6).** `data/feature_enable_p2_measured_gfx950.csv:7–8`
calls this an out-of-screen win. **The apparent −9.63% / −9.07% wins are losses.**
`bench/remote/fe2_run.py:67–83,247–273` splits a row at every comma. In a complex GEMM the
two scalars `(1,0)` and `(0,0)` add two fields; the header's `us` index now reads
**hipblaslt-Gflops** (`H/clients/common/include/argument_model.hpp:121–146`). Invoking that
exact parser on the saved validation blocks `run950/logs/cell6.log:135–136,149–150,163–164`
gives **0.128, 0.110703, 0.120471**, not **32, 37, 34 µs**. Similarly, the three single-call
launch summaries give rates instead of 1992, 2016 and 2022 µs. These calls diagnose the
parser; **they are not the timings**. Cleaning up the norm column in this commit doesn't fix it.

For the timed blocks we have only the rounded rates. `H/clients/common/include/flops.hpp:42–56`
gives `8*16*16*2=4096` operations, consistent with rate × µs ≈ 4.096 in every saved output.
Reconstruct **each** of the 36 calls as `4.096 / rate` µs, not the reciprocal of an average.
This gives approximate mean/min times 5.154/4.908 µs (inc), 5.702/5.558 (sk3), 5.667/5.512
(sk5_ws); deltas **+10.63/+13.23%** and **+9.95/+12.28%** respectively. All six paired blocks
on each edit are slower than the incumbent, even beyond the corrected 3.23% floor. No guarded
enable changes. Excluding this cell gives S0b GMs **+8.20/+8.35%** (two comparisons per arm),
not +1.89/+2.20%. Including the reconstructed cell as sensitivity gives +9.00/+8.88%.

**Required correction:** normalize complex tuples and demand exact width in the probe, timer
and validator; rerun affected cells only or exclude them. Preserve the old rates. The original
local gfx942 `run942` logs for 7 and 20 have the same issue: in the incumbent summaries the
parser reads 1.158 and 60927.4 instead of 1238 and 72185 µs. Converting their initial timed
rates gives approximate mean changes +9.10% and −12.28%, not −6.97% and +14.00%. Neither is
accepted evidence of a win: these were **preliminary**, not published, validated or proven
same-UID measurements. Also check the rerun of complex cell 6. Sent the warning immediately.

**CONFIRMED (measurement frame, not library coverage).** The 30 nonduplicate frozen rows at
`01591289188` give 17 skips and **13** measured cells (13 sk3, 12 sk5_ws). Recomputed all 25
sets of reported time statistics mechanically from **456** slots, checking position, order,
per-cell iteration counts, six complete blocks and all 38 arm validation records. The 23
non-complex comparisons agree in mean/min sign. All 13 chosen incumbent indices match the
source YAML UID in `--print_kernel_info`, including 28 (index 28, not 31). `T/include/Tensile/AMDGPUPredicates.hpp:83–121`
permits the chip-ID fallback used here. This does not prove the unscoped heuristic's selection.
Edit queries don't save the printed UID/index (`bench/remote/fe2_run.py:194–210`); no UID is
logged on timed calls. Times use the synchronized host path, not HIP events (`use_gpu_timer=0` in
the probe and validator; `H/library/src/benchmark/hipblaslt_benchmark/benchmark_timing.hpp:148–183`).
Minima are minima of **call averages**.

**REFUTED (S0 timing exactness, not grid selection).** All 25 edited launch summaries agree
with the frozen grid and reduction, with no reported tree/workspace fallback. All 13 S0 arm
probes have grid=tiles, no allocation, but `partials=yes`: that field tests `skTiles()>0`,
not whether workspace traffic occurred (`T/src/ContractionSolution.cpp:8217–8219,8255,8395–8405`).
Even **excluding** 6, four of six sk3 controls (5, 7, 9, 10) are slower beyond the floor,
every block. Thus “inert” can mean whole-tile scheduling, not zero overhead. Moving time alone
does not falsify the host grid rule as proposed at `notes/feature-enable.md:487,626–628`.

**CONFIRMED (three guarded comparisons on one size); UNSUPPORTED (a stealing win).**
`data/feature_enable_p2_measured_gfx950.csv:17–18,32–35`: the six enables are **three** FP64
128×128×1024 entries (TN/NT/TT), all final grid 256 over 64 tiles, parallel reduction, split 4,
512 KiB. All three sk3 mean/min ratios beat the floor and all six blocks per entry have that
sign. **Every** sk5_ws request resolves to **StaticGrid**, `isDynamic=no`, work queues unused
(`T/src/ContractionSolution.cpp:8359–8364,8413–8431`). No independent work-stealing trial.

| Cell | Midpoint | sk3 mean/min | Range of six block ratios | Floor |
|---|---:|---:|---:|---:|
| 11 | −32.81% | −63.27/−63.17% | −63.37..−63.10% | 1.04% |
| 25 | −15.62% | −38.28/−38.07% | −39.52..−36.71% | 4.67% |
| 26 | −15.62% | −38.65/−38.80% | −38.79..−38.45% | 1.00% |

The other S4 sk3 rows 28–30 are losses (+46.76/+44.88/+10.80%), **all faster than the
model's +50% lower bound even with the floor**. S4 GM −2.26%, median +10.80%. Winner-only
GM −48.19%; keeping every other incumbent gives a projection of −15.16% over 12 non-complex
measured entries or −6.36% over 30 frozen entries with zero cost on the other 27. Neither is
a workload-weighted or shipped-library estimate. No S2 test here.

CPU reproduction: `polymorphic-tensile/tools/codex_review_remote.py` uses the committed
files and `data/codex_review_rates_gfx950.csv:2–37` (raw cell-6 numbers, column relabeled).
Add `--run "$HOME/pt-data/codex-review/r15/run950"` for the local immutable snapshot. Altering
one position, dropping a row, or rotating a block fails the order check. No remote runs here.

### uso-fp8-r2 and uso-column-mode — direct-byte verification

**CONFIRMED (two pins only).** `830c68826bb` changes FP8 status only; round 12's corrections
still apply. Predeclared in `550fbe08430:sessions/codex-review/STATUS.md:22`; CPU assembly
audit in round 9. Ran `polymorphic-tensile/tools/codex_review_colbytes.sh NEW_DIR` once through
its internal `orchestration/gpu-lock.sh`, `rocm-smi --showuse` (unavailable on WSL) and
`B/gpu_busy_check.sh`. Local RX 9070 XT gfx1201, ROCm 7.2.0, 01:11:31–37 PST, no timing.
Both arms used the existing column release (same `H` tree `8f93471d271` at `2f5fb23f55e` and
`bc7b4815f29`, local host library SHA-256 `38b82c5fa60071c6d967e15594912c1640f1e35e9141833db8f51dd30e3c75f2`
before and after, not a clean-build attestation). The harness source is the blob at
`d841e9395c1:B/rowcol_equivalence_harness.cpp:385–420,454–456,534–564` with alpha 2⁻¹⁰,
three different output prefill bytes and direct per-element comparisons. TN, M=1024 K=4096,
wide fill seed 1, beta=0. All 24 calls accepted, finite, nonzero and byte-identical on repeat.
SU32, GSU1; only the mapping changes 1→0, shift 2 or 1. Entries below count **unequal
elements** against the first column or row of that same output, per launch.

| Pin, N | OFF col / row | Mode 2 col / row | First unequal axis index when broken |
|---|---:|---:|---:|
| 10132, 2048, f16 | 14,848 / 0 | 0 / 12,800 | 128 |
| 9468, 512, f8/f8→f32 | 434,880 / 0 | 0 / 468,160 | 64 |

`R/codex_review_colbytes_gfx1201.csv:2–9` records packed words, kernel-name digests and
whole-output hashes. The four mode-2 hashes match the FP8 session's independent COL logs.
This checks the promised **column** clause, not a two-sided contract or speedup.

## 2026-12-16 01:20 PST — round 16, which FP8-panel launches needed repair?

### uso-fp8-r2 — final `f83106a64b7` (DONE)

**CONFIRMED (the final gate).** Reconciled `notes/uso-fp8-r2.md:352–368` against the frozen
`d8c269810d7:data/uso_r2_predictions_gfx1201.csv` and local gfx1201 logs, not just the
first-repeat summaries (`B/uso_r2_gate_harness.cpp:619–657`). All 336 OFF launches match the
timed pins and probe kernel names, are finite, and repeat their axis and whole-D hashes. Of
168 cells, 151 mapping-0 and 12 inert mapping-1 pass. All five predicted column risks break
at the second N tile. These are four distinct indices, one shape, two output types. The control
7/7 OFF and COL whole-D hash pairs agree; **all 17** flipped pairs differ, including the 12 that
were already column-uniform. A guarantee about identical columns within D is not a guarantee
that D is unchanged. At N=8192 even 32 possible starts give only 31 observed column hashes.

**REFUTED (free repair).** Join those five failures to the 24-cell COL experiment, not to the
separate policy timer (`data/uso_r2_colmode_cells_gfx1201.csv:3,7–8,10,18`, `B/uso_timing_harness.cpp:426–447,640–655`).
Every repair passed the gate but cost time by the declared statistic. These are medians of
15 within-round ratios; `COL/ON` is paired directly, not the ratio of two medians.

| KV index, N | OFF distinct / first difference | COL/OFF | Slower rounds | COL/ON |
|---|---:|---:|---:|---:|
| 1514, 512 | 8 / 64 | +1.134% | 14/15 | +2.213% |
| 7886, 512 | 8 / 64 | +1.089% | 14/15 | +1.737% |
| 9468, 512 | 8 / 64 | +1.692% | 14/15 | +2.209% |
| 10132, 2048 | 16 / 128 | +8.272% | 12/15 | −3.406% |
| 10132, 8192 | 31 / 128 | +6.847% | 15/15 | +0.652% |

Equal-cell GM on **repairs only**: COL/OFF **+3.761%**, ON/OFF +3.099%, COL/ON +0.658%.
At 2048 the mean and minimum block deltas vs OFF conflict (+6.12/−2.13%); no assertion of
universal slowdown. The 11 retained inert flips give **−22.335%** GM without repairing a
single observed column failure. The selected 23-cell GM is −10.687%, not representative.
`sessions/uso-fp8-r2/STATUS.md` still calls −1.5% measured. It remains a **projection** with
the denominator issue in round 12; `notes/uso-fp8-r2.md:378–379` still omits the three FP8
losses. **UNSUPPORTED** that the other 163 incurred USO cost solely for rows: the final run
gated columns only, and the forecast flags neither axis for 12. Include the gate build and
`B/uso_r2_gate_pins.sh --uso 0 --mode col` in the reproduction recipe; `:29` trusts any cached
SUMMARY. The independent checker rejected a wrong pin, corrupt or inconsistent hash, missing
repeat and nonfinite count in separate mutations. CPU reproduction:

```bash
logs="$HOME/pt-data/uso-fp8-r2"
polymorphic-tensile/tools/codex_review_policy.py "$logs/timing" --colmode "$logs/colmode" \
  --gatepins "$logs/gatepins" --reported f83106a64b7:data/uso_r2_cells_gfx1201.csv \
  --reported-colmode f83106a64b7:data/uso_r2_colmode_cells_gfx1201.csv
```

## 2026-12-16 01:24 PST — round 17, timing filters, reuse warnings and split ordering

### uso-column-mode — `3945be3aaaf`

**CONFIRMED (data, not per-slot identity).** Rechecked 404 committed argument and gate rows
including `complete`. Ran `tools/codex_review_blocks.py "$HOME/pt-data/codex-review/r16" --detail`
on the local gfx1201 snapshot (also matches the live files). All **1,104** adaptive timing rows
match raw problem dimensions, strides, TN f16, controls, status, CV, means and minima. The
mirrored orders and two extra base calls match `B/uso_col_bench.sh:117–163` and
`B/uso_col_optb_ab.sh:38–47,66–89`. Slot `us` is the adaptive **median**, not `mean_us`
(`H/clients/common/include/argument_model.hpp:304–318`); timer setting 0 is synchronized host
time. Pin and arm labels come from the driver; no UID dump per timed call. Replayed
`B/uso_col_report.py ab` on each CSV, with `--arms col,uso1` (heur), `col,uso1,map0` (pin),
`uso1,b4,b8,b16,b8rt` (optb), and matched all 64 + 45 + 7 reduced rows. Independent checker
rejected nine separate errors: missing, extra, reordered or mislabeled slot, changed raw or
CSV time, absent runtime split, wrong K or missing support.

**REFUTED (one SLOT rule, `notes/uso-column-mode.md:370–392`).** The quoted deltas vs base
use **CV ≤ .20**, not .05 (`B/uso_col_report.py:29,55–74`). The quoted microseconds are
medians of individual slots at .05. The quoted deltas vs USO1 and b8rt vs b8 use **pairwise**
.05, even if a third arm is missing. These different populations matter:

| Frame | Blocks | Median absolute null / SD | Llama g4 vs base, mean / min | Qwen g4 vs base, mean / min | Llama g4 vs USO1¹ |
|---|---:|---:|---:|---:|---:|
| All raw | 8 | 2.05 / 3.31% | +21.89 / +16.82% | −14.00 / +11.55% | −11.71% |
| STRICT | 4 | 2.42 / 3.44% | +14.81 / +15.54% | +10.97 / +10.81% | −16.18% |
| SLOT .20 | 7 | 2.25 / 3.41% | +22.02 / +18.48% | +11.49 / +10.60% | −11.34% |
| SLOT .05 | 6 | 2.42 / 3.73% | +15.05 / +15.11% | +11.49 / +10.60% | −16.92% |

¹ Arithmetic mean of paired deltas; vs base uses the geometric mean of ratios. STRICT requires
the whole block converged and CV ≤ .20; SLOT requires ≥1 surviving slot per non-null arm.
Llama rep 4 b4 (`uso_col_optb_ab.csv:46,53`) has CV **1.35307** and **.0991876**: at .20 only
351.351 µs survives (+45.54% vs base, **+5.42%** vs USO1); at .05 neither survives. Qwen rep 2
contains 1552.23 µs base with CV **8.93472** (`:83`); all-raw reversal is not credible. For
the .05 b8rt/b8 comparison all four reps per cell survive **pairwise** (+0.187/+0.369%), not
in the common six-block frame. Name the frame beside each estimate.

**CONFIRMED (P5b on this sample).** At g=4 both strict cells beat USO1 but neither reaches
stagger-on parity; g=8 and 16 fare worse. **REFUTED** that the corrected model missed both
cells' g=8,16 signs vs USO1 (`:398–399`): `:237–252` already predicts **+0.8/+17.1%** on Llama;
the sign misses are Qwen. The magnitudes miss badly on both. No per-kernel times in this data.

**REFUTED (GSUC requires new assembly, `:425–432`).** Scoped control solution 729 has internal
args v3. `T/src/ContractionSolution.cpp:2048–2075` selects `param.gsuc()` or the metadata default
and packs bit 15. Its actual `build_tmp/CONTROL/assembly/*O1nEbg6*.s:352,1116–1169,1240–1294,1406–1416`
loads the low 16 bits, tests `0x8000` and already has **both** offset and increment paths
(`T/tensilelite/Components/GSU.py:434–456,486–490`). Expect `0x8004` at g=4, everything else
fixed. This does not say `--splitk` alone sets GSUC, or that performance improves. **UNSUPPORTED**
that adjacency in wg1 implies co-residency (`:169–170`): with one batch and XCC factor 1,
`s = floor(flat_id / tiles_M) mod g` before WGM. The first 64 Llama or 56 Qwen logical IDs all
have s=0 (`T/tensilelite/KernelWriterAssembly.py:3831–3858,5059–5071`, `Components/GSU.py:378–388`).
The g split starts are not g successive flat IDs; the logs say nothing about actual residency.

**REFUTED (only one reuse warning, `:96–102`).** Recompute on the probed shifts, not an
inferred stride. At GSU1 all pins satisfy `K/DU ≥ 32 << 2`. `7eda4f8f55a:tools/graph_delta.py:84–86,391–423,506–522`
flags **6/12** (S increases and `2*K*N*S(0) > 64 MiB`). At 128: 8B down (112 MiB). At 512:
8B q/gateup (128 each), down (448), 70B q/gateup (256 each). Their SLOT .20 COL deltas are
−40.85%; +3.22, −1.57, +0.01, +6.55, +11.81%. The largest proxy is nearly flat; it does not
order losses. This is a computation on the twelve pins, not the 550-entry census.

**Timing results before publication.** All blocks have two slots per treatment *before*
filtering. Each entry below is GM % vs base, one vote per retained block. The final column
instead takes the median repeat delta per pin then the GM. Heuristic COL/base and pinned
COL/map0 are null edits by the probes in round 11.

| Cohort / rule | Blocks / cells | Singleton arms | Null pairs, median absolute / SD | COL mean / min | USO1 mean | COL equal-cell |
|---|---:|---:|---|---:|---:|---:|
| Heuristic all | 64/16 | 0 | 64, 1.46 / 16.56 | +2.38 / +0.90 | +24.59 | +1.41 |
| Heuristic strict | 39/14 | 0 | 39, 0.97 / 4.60 | +0.75 / +0.33 | +15.60 | +1.71 |
| Heuristic slot .20 | 64/16 | 21 | 57, 1.11 / 7.75 | +1.64 / +0.62 | +23.46 | +1.15 |
| Pin all | 48/12 | 0 | 48, 3.69 / 34.43 | −18.13 / −13.61 | +5.97 | −16.98 |
| Pin strict | 18/10 | 0 | 18, 2.33 / 3.28 | −17.44 / −14.79 | +1.36 | −16.87 |
| Pin slot .20 | 45/12 | 26 | 32, 1.78 / 3.63 | −17.28 / −14.25 | +3.25 | −16.53 |

**UNSUPPORTED (parity at 512).** At 128 the pinned base gate already passes on all six and
the strict COL mean GM is **−31.32%**. At 512, the six repairs give **−2.98/+2.31%** all
mean/min, **+3.93/+5.45%** strict (both KV pins excluded across the two bands), **+0.38/+2.46%**
SLOT .20 but **−2.36%** equal-cell. Taking one of two slots loses the drift cancellation.
In the three predeclared checks strict retained **1, 1, 3** blocks respectively:

| M/N/K, index | SLOT .20 mean/min | Strict mean/min | COL vs explicit map0, SLOT mean |
|---|---:|---:|---:|
| 14336/128/4096, 10660 | −35.33/−29.81% | −35.10/−31.07% | +0.84% |
| 28672/512/8192, 10555 | +11.81/+11.33% | +12.83/+10.50% | −0.57% |
| 4096/512/4096, 10555 | +3.22/+6.35% | +3.08/+6.47% | −0.65% |

The last case has four positive raw mean/min pairs and +2.45% by the adaptive medians; do
not label it neutral. The null SD is substantial. No performance guarantee follows from an
interval containing zero or from the overall improvement.

**REFUTED (gate completeness).** On a scratch copy, deleting the last Qwen b16 row trial
now gives 1/2. Changing rep 3 to 2 prints `INCOMPLETE` **but still scores 2/2**; changing it
to 4 or changing algo 729 to 730 silently scores 2/2. Removing the entire arm/axis gives 1/1.
All return 0 (`B/uso_col_report.py:153–192`). Check the exact planned set, repeat IDs and
pin identity, and use that same check in the verdict. No such anomaly in the real logs.

## 2026-12-16 01:31 PST — round 18, two different caches

### uso-column-mode — `4ab8978b482`

**CONFIRMED (host fixes).** `tools/codex_review_grouped.sh 4ab8978b482` recompiled the host
helper and passed **9/9** ordered pairs. Both `[2,1]` and `[1,2]` now return `(map,SU,shift) =
(0,0,0)`; `[0,2]`, `[2,0]`, `[2,2]` return `(0,16,1)` and `[0,0]` returns `(1,16,1)`. All nine
were admitted. This closes the round 2 counterexample **at the helper**
(`T/src/ContractionSolution.cpp:1733–1749,3921`).

`tools/codex_review_cache.sh REV` builds the actual tuning store with the host test fixtures
(`H/clients/tests/src/tuning_store_test.cpp:halfKey,tunedEntry,loadInto,legacyRow`). Write
identical shapes with distinct synthetic indices 100–103 for modes 0–3 in both insertion
orders. At `3945be3aaaf` even 3 converts to true *before* writing, and mode 1 and 2 lookups
each return all three nonzero entries, newest first. At `4ab8978b482`, 3 is rejected on read;
0, 1, 2 each find **only** 100, 101, 102 respectively, in both orders. This tests versioned
storage, not which entry ultimately executes. The legacy index 900 is still visible to all
three via `findLegacy` by design. Here `L = H/library/src/amd_detail/rocblaslt/src`:
`L/include/TuningCacheStore.hpp:205–207,267,281–296,545–550`, `L/TuningCacheStore.cpp:330–334,496–499,621`,
`L/rocblaslt_auxiliary.cpp:380–386`, `L/tensile_host.cpp:4243,4378`.

**REFUTED (mode-safe reuse of grouped C launches).** This is *not* the tuning store. The same
script compiles the actual `GroupedLaunch`, `Placeholders`, mode resolver and reuse expression
against stand-in data types, holding all other fields fixed. In both revisions, separately
for an explicit descriptor and an inherited handle, it accepts 3/3 unchanged modes **and 6/6
changed modes**, versus 0/9 with a changed index. Expected script exit **1**. A caller retaining
the same algorithm, workspace and stream without repeating the heuristic can go 2→1 without
repacking. This is a host-side counterexample, **not** an observed grouped GPU failure.

- `L/include/handle.h:535,620–630` resolves the integer. Neither setter at
  `L/rocblaslt_auxiliary.cpp:1248–1254,2437–2450` invalidates a cached grouped launch.
- `L/rocblaslt_grouped_matmul.cpp:422–445,484–499,729–745,924–938,970–1005,1072` builds from
  a descriptor copy on a miss, but never compares the mode on a hit. A fresh heuristic **does**
  clear the cache (`:781`), though it still passes `mode != 0` instead of 2 at `:814–815`.
- `L/rocblaslt_mat.cpp:948,1866–1873` and `L/tensile_host.cpp:7914–7919,8254–8277` show the
  distinction: solve once, then patch user arguments and launch cached kernels. Key reuse on
  the effective integer, including inherited handle changes. Test 2→1 and 0→2 without requery.

**UNSUPPORTED (all entry points preserve per-member requests).** `H/library/src/amd_detail/hipblaslt-ext.cpp:46–51,870–884`
passes the handle when preference is −1. `L/rocblaslt_auxiliary.cpp:3924–3927` and
`L/tensile_host.cpp:4364–4391` then apply one value to all members; in contrast `isAlgoSupported`
at `hipblaslt-ext.cpp:905–908` leaves the existing value alone when preference is −1. Test a
two-sided descriptor with a column-only handle through both paths and document precedence.
The CLI's strict counter is now axis-specific (`H/clients/common/include/testing_matmul.hpp:7437–7454`);
the preceding report still invokes `ADD_FAILURE()` under gtest (`client_reporting.hpp:7–21`).
The local `unit3.log` reports 162 passes but skips both `UsoOffFailsSomeSolution` cases and the
grouped custom-kernel smoke test. None of these risks changes the earlier fixed-pin measurements.
Sent steering. Other reviewed refs unchanged. CPU checks only; no GPU or remote use this round.

## 2026-12-16 01:36 PST — round 19, actual heuristic identities and a local noise check

### uso-column-mode — `b9cc4fcb71e` through `b531acd3b17`

**CONFIRMED (reported rows, not all prose).** Matched `R/uso_col_{ab_heur,ab_pin,ab_heur_kv_retest,optb_ab}_summary_gfx1201.csv`
to the corresponding raw adaptive records, including retention, nulls and deltas: 64, 45, 15,
7 retained blocks, **1,232** unfiltered slots including the re-test. All 24 `R/uso_col_optb_rtgate_gfx1201.csv`
checks report pass. The printed kernel is the **conversion**, not a main GEMM identity.
`B/uso_col_optb_rtgate.sh:17–31` does not compare outputs, check exit status or save the packed
argument. The main-kernel evidence comes from the separate launch probes (round 14).

**CONFIRMED (KV retest identity).** For all 128 slots verified exact attempts, mirror positions,
kernel and UID sidecar, `--Solution index`, solution and kernel names in the raw text against
the gate and `.dat.zlib` entries. Decoded the UIDs per `H/clients/common/include/argument_model.hpp:42–75`.
64/64 slots at N=128 select 10541 (`0uR2wNK59ct9`); 64/64 at N=512 select 10430 (`0uR2wNKAdhan`).
Includes the two extra base calls per block. Separate probes give identical base/COL words
`0x00200001` and `0x01200001`, respectively, USO1 word 1 on both. This rules out UID reselection
in the retest; the timing CSV alone would not. The raw text doesn't directly attest the mode.

**REFUTED (local null and filter, `notes/uso-column-mode.md:337–366`).** 6.74/14.2% is the
**pooled** SLOT median absolute null / sample SD, not the N128 cell's. The strict classification
even changes sign relative to the pooled diagnostic boundary: +9.73% exceeds max(6.74%, 8.03%)
but not the actual local 20.16%. The two tiny-kernel null distributions differ substantially:

| N, CV ≤ .20 | Blocks | Paired nulls | Median abs / SD % | COL mean / min % | USO1 mean / min % |
|---|---:|---:|---:|---:|---:|
| 128 STRICT | 5/8 | 5 | 20.16 / 21.87 | +9.73 / +2.13 | +81.95 / +58.74 |
| 128 SLOT | 8/8 | 6 | 15.08 / 19.77 | +1.94 / −0.39 | +91.03 / +72.41 |
| 512 STRICT | 4/8 | 4 | 0.72 / 1.44 | +0.27 / +0.44 | +66.16 / +9.99 |
| 512 SLOT | 7/8 | 5 | 1.31 / 1.96 | −1.08 / −0.62 | +72.64 / +11.27 |

STRICT uses CV ≤ **.20**, as does `7eda4f8f55a:B/graph_delta_report.py:25,52` and the actual
`B/uso_col_report.py:29,55–75`. At the stated .05 plus convergence the original heuristic and
pin panels would retain **19/64 and 6/48** (8 and 4 cells) instead of **39 and 18**. The null
rewire predicts zero device change; these data do not establish zero elapsed-time cost.

**REFUTED (pin exceptions, `:389–406`).** KV128 retains 3 reps (2–4); KV512 retains 2 (2–3).
KV512 is a second >1 point COL−map0 exception: −28.877 minus −27.710 = −1.167 points;
direct paired ratio −1.613%. For this pin (10614) MT64×256, M=1024 and N=512 imply **2→16**
starts, not 1→8. The five 10660 gains and three 10555 losses, including both previously
disputed signs, stand. The proposed cap at `:422–430` is representable at 2 on these targets,
not for arbitrary extent: e.g. three N tiles and effective SU32 would request SU3. That fails
`T/src/ContractionSolution.cpp:1725–1726`; `(3−1) & wg0` yields 0 or 2, not three starts
(`T/tensilelite/KernelWriterAssembly.py:calculateStagger`). Constrain and price legal caps only.

**CONFIRMED (corrected split frame, one exception).** Recomputed all twelve STRICT/SLOT g4,
g8 and g16 GMs vs USO1 in `:487–499`, including −16.18/−11.83% on Llama g4. The paired b8rt/b8
GMs in the same frame are **−0.269/−0.085%** STRICT and **+0.366/+0.199%** SLOT (Llama/Qwen).
The quoted +0.22% is not either Qwen estimate. **UNSUPPORTED** to translate a small time gap
into bitwise equality. Predeclare direct host-byte comparison: two down shapes, TN f16 N128,
index 729 in each scoped build, USO1, regenerated g8 vs runtime g8 on control. Predict identical
main/post names, word 8, same workspace, uniform row and column results and identical D bytes
between arms and across three launches per axis, narrow seed 1, alpha 1, beta 0. No timings.

**P6 arithmetic before reviewing measurements (`:578–601`).** For DU64, g=4, two bytes per K,
the split-start offsets modulo 4096 are `[0,128,256,384]` (interleaved), `[0,3072,2048,1024]`
(contiguous, Llama) and `[0,1280,2560,3840]` (contiguous, Qwen). At a corresponding aligned
origin, 2→4 classes gives `100*((1+3p/15)/(1+7p/15)−1)` = **−8.10/−13.05%** for p=.354/.634.
This **confirms a model calculation only**. Over the 64 row or column origins in a tile, count
`floor(((2*K*i + offset) mod 4096)/256)` for i=0..63. Llama gives 1/2/4 classes for USO1/b4/b4c;
Qwen gives **4/8/16**, since `2*K mod 4096 = 1024`. Neither count establishes co-residency or
physical channel use. Keep prediction and observation separate.

CPU reproduction: `tools/codex_review_blocks.py "$HOME/pt-data/uso-column-mode" --reported b531acd3b17 --retest "$HOME/pt-build/uso-column-mode" --detail`.
Six independent mutations (missing sidecar UID, wrong raw UID, index or solution name, duplicate
attempt, changed slot) failed the check. Other reviewed refs unchanged; steering sent.

## 2026-12-16 01:40 PST — round 20, direct runtime vs regenerated split-8 outputs

### uso-column-mode — `b531acd3b17`, P5(d)

**CONFIRMED for the two tested cells and fills.** Predeclared in `7708724e884`. First reran
`tools/codex_review_column.py --build` as in round 14: 718 assembly files per variant, same
main object and same 6,384-byte PostGSU8 body. Replaced the C call in
`B/rowcol_equivalence_harness.cpp:508–562` with `hipblaslt_ext::Gemm`, passing no tuning on
the generated g8 entry and `GemmTuning::setSplitK(8)` on the GSU1 incumbent, including the
support query (`H/library/src/amd_detail/hipblaslt-ext.cpp:898–954,964–1031`). Both handle
and descriptor request USO1. **No heuristic selection**. `tools/codex_review_b8.py:prepare,run,check`
keeps the original host fill and copies each complete D for byte comparison.

Local gfx1201 RX 9070 XT, ROCm 7.2.0, December 16, 01:38:50–01:39:02 PST, correctness only.
Command: `polymorphic-tensile/tools/codex_review_b8.py "$HOME/pt-data/codex-review/b8-1"`.
Internal `orchestration/gpu-lock.sh`, `rocm-smi --showuse` unavailable on WSL, `B/gpu_busy_check.sh`
passed. Same existing release for both arms; SHA-256 before and after the batch
`0cd9d5980df236144207722c0c6cff2649527717b40876fe47486bb9de7227a2`. The shared library was
subsequently replaced (mtime 01:39:04); this digest, not a clean build assertion, identifies
the measured binary. The default check rejects a changed library during a new run; `--check`
afterwards compares the saved bytes, not another GPU launch. No timing, clock or throughput claim.

TN f16, N=128, alpha 1, beta 0, narrow seed 1, scoped index 729, D prefilled `00/35/6a` hex.
**24/24 accepted**, all finite, not all zero. The C++ paths agree on non-pointer arguments,
main and post names, word 8 (stagger fields zero), grid sizes, and exact workspace. Each D is
uniform along the replicated axis and identical across repeats and between arms. `cmp` also
agrees on the four file pairs; independent fingerprints match all four earlier b8 hashes in
`R/uso_col_optb_gate_summary_gfx1201.csv`.

| M / K | Main / post workgroups | Workspace | Unequal bytes b8 vs b8rt across 2 axes × 3 launches |
|---|---:|---:|---:|
| 4096 / 14336 | 1024 / 512 | 16 MiB | 0 / 6,291,456 |
| 3584 / 18944 | 896 / 448 | 14 MiB | 0 / 5,505,024 |

`R/codex_review_b8_gfx1201.csv:2–5` records input fingerprints and D digests. Four synthetic
corruptions failed on repeat consistency, axis equality, cross-arm equality and finiteness,
respectively. This resolves the missing equality test at `notes/uso-column-mode.md:570–575` for
**g=8 only**. It does not compare D with g=1 or establish parity with stagger-on. Sent steering.

### feature-enable-p2 — new `1ce3b5689cf` under review

**REFUTED (units).** The issue from round 15 affects the new MI300X rows at
`notes/feature-enable.md:833–834,842`. The 24 saved rates per cell reproduce the reported means
as rates, not microseconds. Sent the three reversed signs immediately. Full audit follows.

## 2026-12-16 01:46 PST — round 21, retest the remote guard before repeating jobs

### feature-enable-p2 — `42eb4f30ac5`

**CONFIRMED (parser and several negative controls).** Ran CPU-only
`tools/codex_review_guard.py 42eb4f30ac5 --logs "$HOME/pt-data/codex-review"/{r20/*,r15/run950}`.
Compared `bench/remote/fe2_run.py:67–119` with independent field parsing: 206/206 saved MI300X
and 76/76 MI355X summary/validation rows, including 20+6 complex, yield the actual `us` field.
These are not raw timed stdout; old `timing.csv` rates are **not** fixed retrospectively.
In the mock with 16 expected slots, an index mismatch at discovery, another during timing,
a changed solution during timing, a failed validation, a missing edit summary, duplicate
positions and a DP fallback now all prevent enable. The ordinary positive control enables.

**REFUTED (launch identity).** `fe2_run.py:52–64,232,245–248` compares the **kernel symbol**
from `T/src/ContractionSolution.cpp:8356` against the **solution name**. These are separate
fields at `H/clients/common/include/argument_model.hpp:72–75`. With the reviewed `ident()`
none of the 28+4+3 timing-run or 34 validation-run edit summaries on gfx942, nor any of the
13 SK3 or 12 SK5_WS probes on gfx950, pass: **0/94**. Example: gfx942 cell 15 run b, lengths
947 vs 992; after K1 normalization, only the solution has GSUC0, GSUWGMRR0, SU32, SUM1,
SUS256, WGM8 and WGMXCCGn1. Even when the debug symbol exactly equals the indexed `--kernel
name`, the distinct-symbol positive mock is rejected. Conversely, if that debug name is
absent, `tools/feature_enable_p2.py:547` assumes a match. Compare symbol with symbol on the
same indexed main launch; check the solution separately, without stripping runtime fields.

**REFUTED (fail-closed guard).** Seven synthetic unsafe enables plus the false rejection above
among 19 challenges (exit 1; old 3/3 and 4/9 results reproduced at `377577fe6a7`, `2885be012b7`):

- Different timed UID with unchanged solution/index; no launch name; both manifest and metadata
  identities absent. Require nonempty expected and observed identifiers (`fe2_run.py:294–303`,
  `feature_enable_p2.py:454–456,526–547`). The validator even accepts empty stdout with rc 0
  (`fe2_run.py:259–264`); require a complete strict result for the right shape, name and UID.
- Four intact blocks of six declared, or edit iters=1 vs incumbent 600. Check declared repeats,
  slot counts and matched iterations as well as layout (`feature_enable_p2.py:459–470,549–561`).
- Static `tiles=8, final=skTiles=4, skSplit=1, required=0, dpOnly=no` passes the streaming test
  (`:586–587,598–609`). The same pattern occurs at 608/304 in the real cell 22 probe; `partials`
  means only `skTiles()>0` (`T/src/ContractionSolution.cpp:8217,8234–8255`). Check divisibility
  and actual partial work, not just equality. Cell 22 itself is **not** an enable.

These are acceptance-test failures, **not** evidence that the published winners were switched
or corrupt. Sent both the regression and targeted checks. No new GPU run. Column P6 now published
at `4a542dfd64e`; the other review targets and steering are unchanged.

## 2026-12-16 01:51 PST — round 22, two grid mismatches and a real symbol collision

### feature-enable-p2 — first MI300X publication `1ce3b5689cf`

**CONFIRMED (observed grids); REFUTED (frozen occupancy suffices).** CPU-only re-emission of
**all 34 measured pairs**, unchanged geometry, from the saved pruned scope. Every `.globl`
matches the corresponding discovery symbol or Stream-K launch summary in both retained timing
and validation logs. Replayed `tools/feature_enable.py:489–538` as the transcription of **shipped
launch behavior**, not an analytical performance model. With the frozen occupancy clamped to 1,
32/34 host grids match. With the actual generator result, **34/34**. Twelve pairs have occupancy
above 1. For all 34 pairs the two generated occupancies agree; this is not a general invariant.

| cell | tiles | YAML/default | emitted inc / edit | frozen grid | recalculated / observed |
|---|---:|---:|---:|---:|---:|
| 21 | 451 | −1 | 2 / 2 | 301 | 451 / 451 |
| 26 | 448 | −1 | 1 / 1 | 299 | 299 / 299 |
| 27 | 400 | 1 | 2 / 2 | 267 | 400 / 400 |

The omitted edge is `edited resource use → generated CUOccupancy → virtual CU count → grid`.
`T/tensilelite/KernelWriterAssembly.py:3098,3309` computes occupancy;
`T/tensilelite/create_library/run.py:458,631,662` exports it. `T/src/ContractionSolution.cpp:7489–7514`
uses `T/include/Tensile/UtilsOrigami.hpp:107–122`. At repo-root `shared/origami/src/origami/streamk.cpp:465–485`,
frac=0 fits at occupancy 2 (608 virtual CUs), so 21 and 27 select one workgroup per tile;
26 needs frac=1/2 on 304 CUs. Using 256 CUs instead with frozen occupancies also fits 21 and
27 but falsely sends 26 to 448. No change in CU count is needed. Replace the speculation in
`notes/feature-enable.md:980–985`; record post-generation occupancy **per arm** before predicting
the edited path. Keep the original misses in the score. This reproduces the route, not a new
performance fit or an independent read of the remote library's occupancy field.

**REFUTED (solution-name identity implies distinct code).** Cell 7, ZB, source solution 384,
only: `run942` indices 75/76 and `val942` indices 77/78. The 891-character **same** `_TPSN_`
symbol occurs on the incumbent, edit launch and failed edit check. In the scoped logic the
generated `CustomKernel.name` survives `tools/feature_enable_p2.py:212–230`. The assembly name
uses this cache while the solution name need not (`T/tensilelite/SolutionStructs/Naming.py:195–207,433–434`).
Different emitted bodies, 2,130/2,273 lines by the gate's metric, SGPR 78/92, defeat the
same-size-and-count check at `tools/feature_enable_p2.py:637–663`. Both assemble individually;
`.text` is 10,896/11,384 B. Direct `ld.lld -shared` together **fails duplicate symbol**.

**CONFIRMED (CPU counterfactual only).** Drop `CustomKernel` on this **generated edit only**.
The new 921-character symbol contains `_TPSSK_`, the assembly is identical after renaming, the
edit `.text` is byte-identical (SHA-256 `0d3ee99bf1054769c54a710564ddb37c16efcc685d9ac66182a060b43c3f7a64`),
and linking both succeeds. Reject collisions even across unequal bodies. Do not strip handwritten
definitions. The validation failure is real, but **UNSUPPORTED** to attribute it to the arithmetic
of the intended edit: neither its remote binary nor repaired D has been verified. Cell 38, the
other edit-only failure, does have a distinct `_TPSSK_` symbol.

Reproducer: `PATH=/opt/rocm/llvm/bin:$PATH PYTHONPATH="$HOME/pt-build/gfx1201/release/tensilelite/rocisa" python3 -B tools/codex_review_codegen.py --detail`.
For the saved scope add `--logic "$HOME/pt-data/codex-review/r20/logic942" --runs "$HOME/pt-data/codex-review/r20"`.
Sent corrections to the active session. New gfx950 retime `9bd30492f82` and column final
`d9770164619` to check. No benchmark, remote access, retuning or changes to the target code.

## 2026-12-16 01:54 PST — round 23, column pre-correction DONE tip

### uso-column-mode — `4b9c88e577f` through `d9770164619`

**CONFIRMED (grouped C fix).** Recompiled `tools/codex_review_cache.sh d9770164619` with the
mode variable **and assignment extracted from the target**, not assumed in the harness. Both
descriptor and handle: 3/3 same-mode reuses, 0/6 changed modes, 0/9 changed indices; at `4ab8978b482`
the same probe still accepts 6/6 changed modes (exit 1). `H/library/src/amd_detail/rocblaslt/src/rocblaslt_grouped_matmul.cpp:814–818,927–936,1009`
now forwards the full mode, compares it and stores it. `tools/codex_review_grouped.sh d9770164619`
passes all 9 mixed pairs. `H/clients/common/include/testing_matmul.hpp:7449–7459` now avoids the
gtest failure for mode 2 rows. Saved `unit4.log:633–635`: 171 passed **and 42 skipped**. CPU checks
of the extracted predicates are not a full integration test. **UNSUPPORTED** blanket precedence
in `notes/uso-column-mode.md:675–681`: the ext heuristic at `H/library/src/amd_detail/hipblaslt-ext.cpp:872–884`
and `rocblaslt/src/rocblaslt_auxiliary.cpp:3924–3927` uses preference/handle to overwrite every
problem; unset preference does not itself preserve an explicit descriptor. Still needs a test.

**CONFIRMED (P6 launch and gate).** `tools/codex_review_blocks.py "$HOME/pt-data/uso-column-mode" --reported d9770164619 --gsuc "$HOME/pt-build/uso-column-mode"`.
Compared 718 `.s` files per build, `.co` and all metadata. Only scoped 729 changes from g4 to
g4c: `globalSplitUCoalesced` and the GSUC token in `name`. For both shapes the non-pointer
arguments match except bit 15 (4 → `0x8004`), including the PostGSU4 launch and workspace
linkage. All 36 gate records match raw ALGO, shape, axis, mode, index and repeat. Uniform on
both axes, three equal hashes per triple, b4c hashes different from b4 and USO1. Reconciled all
12 `R/uso_col_optb4c_gate_summary_gfx1201.csv` rows. Retested `B/uso_col_report.py:155–181`:
missing last repeat, duplicate ID or pinned index 730 now fail. Changing only the last Qwen row
to USO0 still gets 12/12; deleting that whole triple returns 11/11. Check mode and expected set.

**REFUTED (P6 repeat count and some deltas at `notes/uso-column-mode.md:649–656`).** Of 80 slots,
74 converged, four noisy, two stable; six exceed .20 CV. All eight SLOT records agree with
`R/uso_col_optb4c_ab_summary_gfx1201.csv`. STRICT retains **two** per shape, not three on Llama.
GM ratios of paired times in percent, positive slower, ± is twice the SE of per-block mean deltas:

| Shape and rule | Reps | b4c/b4 mean ± 2SE / min | Mean-min signs agree | b4/base mean | b4/USO1 mean |
|---|---|---:|---:|---:|---:|
| Llama STRICT | 1,4 | −0.418 ± 2.938 / −0.572 | 1/2 | +12.030 | −13.862 |
| Qwen STRICT | 1,3 | +0.885 ± 1.760 / +0.616 | 2/2 | +12.397 | −33.584 |
| Llama SLOT | all | −0.878 ± 1.442 / −0.485 | 2/4 | +13.616 | −16.240 |
| Qwen SLOT | all | −1.377 ± 3.087 / −1.410 | 4/4 | +12.407 | −32.815 |

Median absolute pooled null 2.040% (4 STRICT) vs 1.537% (7 SLOT); five SLOT arm singletons.
**CONFIRMED** failure of the predeclared −8/−13% prediction. **UNSUPPORTED** that the remaining
cost equals the reduction (`:659–668`). Traffic fraction is not time; simultaneously changing
stride and origins at fixed reduction does not isolate either effect. At aligned origins two
256-byte classes become four (**double**, not quadruple); Qwen pitch is 37,888 B, not divisible
by 2,048. For the proposed interleaved g2 the aligned offsets 0,128 share **one** class on that
same proxy. Keep causality hypothetical. Correct §5.5's stale g8 caveat (round 20).

All earlier committed gates, launch tables and 131 timing blocks still reconcile. Sent corrections.
Acknowledged 09:51 UTC steering: generated-prompt item closed without rewriting history. New
`codex-remap-r2` setup `736720fa6e1`, FP8 correction merge `f8d73c0e524`, **not** final evidence.

## 2026-12-16 01:59 PST — round 24, audit both guarded timing panels

### feature-enable-p2 — gfx942 at `1ce3b5689cf`

**CONFIRMED (inventory, arithmetic, not units).** Independent `tools/codex_review_mi300.py`
uses `data/feature_enable_p2_{frozen,gate,measured}_gfx942.csv`. With `--runs "$HOME/pt-data/codex-review/r20"`
also checks the local copies of all four run directories. 45 cells, 11 skipped by the gate;
28 initial timing cells, **27 retained** (20 replaced), then 6/11/12/15 and 20/36/38. All 840
original slots, including 24 superseded, were in alternating ABBA/BAAB order. All 816 retained
slots reproduce the 34 rows including min of call averages, A/A maximum, population SD of block
ratios, and the published guard at `tools/feature_enable_p2.py:550–593`. All 69 paired probes have
the right incumbent source UID in discovery; in 11 retained pairs both indices move by +2 across
rebuild, not on the three enables. Matching metadata names are not timed UID records
(`bench/remote/fe2_run.py:193–224,263–267`). All 69 edit summaries report static assignment,
the frozen reduction family and exactly the expected workspace at the **actual** grid. Round 22's
independent rebuild from shipped YAML also reproduced the pruned-scope occupancies and symbols.

**CONFIRMED (limited validation).** In the first run, all 44 attempted validations exit 255.
The separate `val942` pass gives **25** pairs passing, 6 size exclusions, 7 and 38 failing only
on the edit, 37 failing both. For 37 the two norm errors are 0.000627382 vs 0.000627383, close
but not identical; this alone cannot prove a threshold problem. Cell 7: NaN norm and 4,480/4,480
failed scalar checks on the edit, not a per-component NaN count; see symbol collision above.
Cell 38: 117,079/118,784 outside tolerance. All 206 parseable summary/validation rows match
dimensions, transposes, types, swizzles and packed pitches. All disable bias, activation and
scales, including the three winners whose source profiles support them. `tools/feature_enable_p2.py:766–806`
does not exercise all epilogues. No USO gate, no independent successful timed stdout here.

**REFUTED (complex units and displayed signs).** `data/codex_review_rates_gfx942.csv:2–73` preserves
the original 72 records with corrected header. On all 20 complex non-timing results,
`rate * us ≈ 8*M*N*K*B/1000`. Divide this numerator by **each** rounded rate before aggregating;
these reconstructions only diagnose the old parser and are **not** replacements for a proper retime.

| Cell | Reconstructed mean µs inc → SK3 | Mean / mincall % | A/A floor % | Faster blocks | Validation |
|---|---:|---:|---:|---:|---|
| 6 | 480.08 → 432.22 | −9.97 / −13.28 | 1.82 | 6/6 | pass; midpoint predicted loss |
| 7 | 6.08 → 6.63 | +9.10 / +7.02 | 6.29 | 0/6 | edit fails |
| 20 | 71489.40 → 62908.13 | −12.00 / −12.27 | 1.00 | 6/6 | size skipped |

**CONFIRMED (three static wins).** Six paired blocks per cell, all beyond the 1% floor:

| Cell | Grid / tiles | Mean / mincall % | Range of paired block ratios % |
|---|---:|---:|---:|
| 11 | 96 / 8 | −86.11 / −86.17 | −86.17 … −85.95 |
| 12 | 64 / 16 | −42.07 / −42.60 | −42.42 … −41.05 |
| 15 | 4 / 2 | −26.64 / −27.00 | −26.94 … −26.22 |

Three of seven candidates win among 24 validated noncomplex cells; 42 wins outside the predicted
set and is not enabled. Geometric mean **−61.06% on the three winners**. If all others are held at
zero and entries equally weighted, −11.12% over 24, −7.99% over 34 or −6.10% over 45. **Projections**,
not measured dispatch results. Cell 15 disproves the claimed 4–12 split range. Split 2 alone
does not distinguish this win from 14/16/19 losses (`notes/feature-enable.md:958–966`).

**REFUTED (denominators, `:940,949–957,989–994`).** Only 3 and 8 are validated S0, not four.
Seven validated auto-S4 rows include noisy 44; 39 skipped, 38 failed. Removing 44 leaves six
with median +1.515%. The non-S0 29 include five zero-midpoint S2w and the bad complex units.
19/29 matches only the **positive vs nonpositive** classification, crediting four negative
measurements against zero. Compare signs via strictly positive product; coverage includes the
reported floor. Units below are percentage points of absolute prediction error.

| Frame | Strict sign matches | Median error | Inside / below / above | Mean-min signs agree |
|---|---:|---:|---:|---:|
| Published non-S0, contaminated | 15/29 | 16.03 | 17 / 9 / 3 | 28/29 |
| Validated noncomplex non-S0 | 13/22 | 18.85 | 13 / 7 / 2 | 21/22 |
| Same, excluding zero predictions | 13/19 | 24.39 | 10 / 7 / 2 | 19/19 |

### feature-enable-p2 — gfx950 v4 at `9bd30492f82`

**CONFIRMED (retime).** `tools/codex_review_remote.py --v4 --run "$HOME/pt-data/codex-review/r20/run950v4"`:
rechecked 456 slots, 13 incumbent UIDs, 38 validations and 25 comparisons against the revised CSV.
25/25 raw metadata flags were 0 before the launch-name fix; the normalized log comparison at
`tools/feature_enable_p2.py:461–480` now correctly returns 1 for all 25, with the same names,
paths and workspace as the first publication. Complex cell 6 SK3 **+5.63/+12.85%**, SK5_WS
**+10.86/+12.47%**, floor 12.41%. For SK3, four of seven S0 means exceed the absolute floor
(5,8,9,10); 8 is faster but −1.30/−0.97% does not clear 1% on both. SK5_WS minus SK3 in points:
−0.13 to +5.23, median +0.425. All 12 SK5_WS resolved StaticGrid; the new path check at
`:626–633` correctly holds back three apparent wins. No measured work-stealing cost or gain.

| SK3 enabled | Mean / mincall % | Floor % | Six-block range % |
|---|---:|---:|---:|
| 11 | −63.15 / −63.31 | 1.00 | −63.34 … −63.03 |
| 25 | −37.82 / −37.92 | 5.29 | −39.55 … −36.60 |
| 26 | −38.65 / −38.77 | 1.00 | −38.94 … −38.37 |

**REFUTED (fail closed).** `tools/codex_review_guard.py 9bd30492f82` now accepts a legitimate
symbol without SU/WGM, but six synthetic unsafe enables remain out of 19 challenges: changed
timed UID, missing launch name (`:480,575`, empty string differs from 0), rc=0 empty validation,
whole-tile multiple, truncated declared run and mismatched iterations. No evidence of those
mutations in the available v4 rows. Sent corrections. New FP8 correction `15ba8c041b0` to check.

## 2026-12-16 02:04 PST — round 25, new correction logs and a second layout edge

### uso-fp8-r2 — `15ba8c041b0`

**CONFIRMED (relabeling).** Reconciled 168+23 published cells at this revision with the round 16
command plus `--row-mode 0`. `notes/uso-fp8-r2.md:256–268,342–383` now correctly separates
the −1.5424% **projection** from the +3.761% GM cost on five actual column repairs (paired
COL/ON +0.658%). KV BF8 N64 and the paired f8/f8–bf8/bf8 contrast now match round 12.
The correction STATUS still carries old summary text; recheck at its new DONE commit.

**REFUTED (deterministic implication from row risk).** New raw OFF panel: 336 finite row trials,
two per pin, exact headers, solution IDs, names, FP16 scale 2⁻¹⁰, equal repeats, extents and
SUMMARY. `tools/codex_review_policy.py:axis_gate,row_gates` finds 147 breaks, 17 true negatives,
**four risks without observed breaks**. All four are f16 N16: 8B gateup and Q (10451), 8B KV
(10446), Qwen gateup (10451), S=32/32/32/16. These are counterexamples to *guaranteed* breaks,
not evidence that the four solutions preserve arbitrary identical rows. No false negatives.

**REFUTED (test harness).** The mixed-label, missing VALID and duplicate-key negatives in
`tools/test_uso_r2_failclosed.sh` now work. But unmodified row OFF data exit 1 because
`tools/uso_r2_gate_score.py:92–end` conflates forecast disagreement with invalid evidence.
Thus `test_uso_r2_failclosed.sh:11–18,31–40` fails its positive and could pass every negative for
the wrong reason. Separate failure states. Mutating one retained f8/f8 KV512 log at a time:
round 14 → 99, K4096 → 1234, missing header pin, unknown name retaining MT, bare `SUPPORTED`,
or first COL latency 33.2373 → −1 all still yield exit 0, **23/24 retained** with the target's
analyzer. Check ordered round IDs, finite positive times, support, exact dimensions and identity
before applying the null exclusion (`tools/uso_r2_analyze.py:66–121,194–245`). Sent steering.

### codex-remap-r2 — `736720fa6e1` baseline, `db699cee3b0` frozen prediction

**CONFIRMED (baseline).** `tools/codex_review_remap.py --baseline "$HOME/pt-data/codex-remap"`
matches the original 192 timing slots to `data/codex_remap_gfx1201.csv`, 48 logged launches to
scope, symbol digest, stride, dimensions, grid and packed words, and directly compares all
**40,894,464** FP16 outputs between panel and dense USO. Reconstructed the integer reference
from the 32-bit input generator for **all three arms**, and checked finiteness and axis differences
from the raw words rather than counting successful messages (`tools/codex_remap/client.cpp:57–64,118–141,148–203`).
Stagger-on row mismatches q/down/gate128/gate512 = 3,840/14,208/13,440/60,160; none on columns
or either fixed-order arm. One validation launch per fill in the original test, not a repeat gate.

Paired percent changes vs on, six blocks each. Minimum here is the lower of two **slot means**
within each arm in a block, not a minimum launch. Position sensitivity sorts by first occurrence.

| Case, launches/slot | Mean ± SD | Median | Mean of min-pair ratios | On first / panel first | Slower |
|---|---:|---:|---:|---:|---:|
| q128, 96 | −0.354 ± 6.308 | +1.611 | +2.240 | +4.539 / −5.247 | 4/6 |
| q128, 384 | −0.432 ± 8.692 | +3.293 | +4.323 | +2.573 / −3.436 | 5/6 |
| gate128, 96 | −1.197 ± 4.685 | +0.989 | +0.868 | +1.083 / −3.477 | 4/6 |
| gate128, 384 | +1.136 ± 0.479 | +0.946 | +0.843 | +1.275 / +0.996 | 6/6 |

**CONFIRMED (arithmetic only).** Recomputed all predicted panel/on and pitch/on ratios for
64 and 32 workers at `notes/codex-remap-r2.md:51–79`, including the partial cohorts. With 64,
pitch/panel = −2.609/−0.775/−1.545/−1.210% in q/down/gate128/gate512 order. The exact sign
interval ranks for 80 and 30 independent blocks are [31,50] and [10,21], 1-based. Report
lock-cluster sensitivity too (8 and 3 acquisitions planned, `:95–111`).

**UNSUPPORTED (instantaneous peak).** `tools/codex_remap/pitch.py:14–32` charges B only once
per N tile even when simultaneous starts differ. That assumes cross-time sharing. Holding the
cohorts fixed but deduplicating by **(N tile, K click)** gives 64/64/32/64 unique first-step B
slices and stagger-on peaks **384/384/512/1536**, not the modeled **136/136/264/544**.
Different clicks can share a residue without sharing bytes. This is a sensitivity, not a new
performance model. It leaves the proposed B pitch uniform over 16 residue classes; whether that
is enough for parity is a test, not a deduction. Sent both baseline and pre-measurement steering.
Implementation `e0a97e4c81c` just published. No new GPU work by the reviewer.

## 2026-12-16 02:09 PST — round 26, codex-remap-r2 linked binaries and repeated outputs

Revisions `e0a97e4c81c` (implementation), `f46bb341ee3` (gates), `0e329c1fd48` (contract).
CPU check: `OPENBLAS_NUM_THREADS=1 python3 -B polymorphic-tensile/tools/codex_review_pitch.py
"$HOME/pt-build/codex-remap-r2" "$HOME/pt-data/codex-remap-r2"`. No GPU rerun. Paths under
`tools/codex_remap/` unless stated. Same order as round 25: q128, down128, gate128, gate512.

**CONFIRMED (scope and execution).** `codex_review_pitch.py:build_check,functions,build_id`
in `tools/` reproduced all four client/library fingerprints. Dense and control agree byte for
byte, including all 732 assembly sources. Exactly the three advertised prologues gain five
instructions; no label normalization needed. All runtime files in `library/gfx1201` are unchanged
except the SAB code bundle. Independently unbundled it and split `.text` at exported function
addresses (including alignment to the next entry). Just **3/718** bodies differ, the expected
symbols at 739, 601 and 784. No B-specific code edit. UIDs are metadata identities, not layout
tags (`panels.py:57–71,123–137`; `experiment.py:36–59`; `client.cpp:232–273`).

Checked all **160** actual launch records against the loaded bundle, full symbol, heuristic and
pin, UID, physical grid and raw argument bytes. Local × grid = 128×128, 128×128, 128×224,
512×112. Argument records are 208 bytes except 784 (204, no optional ESM word;
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1242–1257`). On/null packed
`0x01200001` or `0x02200001` on 784; all USO arms `1`; second word `0x08010008`. Only pitch
changes B stride, and all 20 heuristic lookups also picked the pinned solution.

**CONFIRMED (not random variation).** Rebuilt the exact integer oracle for all arms. Every
output finite; each pair of D prefills identical. Off/panel, off/pitch and on/null each agree on
**81,788,928 FP16 words** including both repeats (`client.cpp:296–355`; reviewer
`codex_review_pitch.py:check_log,check_case`). On/null row disagreements exactly reproduce
round 25. All other tested axes pass. On vs off general fill differs on **4,059 / 12,613 /
13,804 / 56,029** words per launch. Neither equality nor error relative to the exact mathematical
sum follows from comparing these two orders. No model-level claim.

**REFUTED (strict launch audit, not the saved results).** `paired.py:74–95` reads parenthesized
values rather than decoding raw bytes. On q128 pitch, independently replacing strideB1 bytes
`80 10 00 00` by `00 10 00 00` keeping `(4224)`, changing alpha by one bit keeping `(1)`,
changing `g(128, 1, 1)` to `g(127, 1, 1)` or swapping the loaded tree `/panel/` for
`/release/Tensile/` **returns the original audit dictionary**. Correcting the displayed stride too
does reject. Validate the bytes, tree and grid per launch. No evidence of such mutations in the
actual logs. Sent steering including the distinction between mean ratios and pooled-event ratios.

**CONFIRMED (layout and comparisons).** `client.cpp:71–125,275–285` skips the last hole, copies
only payload, poisons holes before validation. Two gate A packs together require 234,952,192
bytes before alignment. Dense B requires a per-use copy unless reused or natively pitched; the
producer's stride cost is unknown. Recomputed `notes/codex-remap-r2.md:233–248` from
`d9770164619:polymorphic-tensile/bench/gfx1201/results/uso_col_{args_heur,gate_heur_summary,ab_heur_summary,optb_ab_summary}_gfx1201.csv`:
COL STRICT mean/min GM changes −0.832/−0.882%, −0.223/**+0.075**%, no records, −0.012/−0.476%.
All four base and COL argument words and picks agree; all pass columns and fail rows. GSU4 on
the two down cells +14.805/+15.543% and +10.966/+10.805%. No pooling across experiments.

## 2026-12-16 02:13 PST — round 27, codex-remap-r2 `a93f45441fd`

**CONFIRMED (complete panel and repaired audit).** `python3 -B polymorphic-tensile/tools/codex_review_pairs.py
"$HOME/pt-data/codex-remap-r2" --reported a93f45441fd` matched all rows and gates to
`data/codex_remap_r2_gfx1201{.csv,_gates.json}`. No missing, extra or reordered slots; 1,700
timing slots, 600 cost slots, 15,820 event submeans plus 40 host observations. The fixed schedule
and launch counts at `tools/codex_remap/paired.py:schedule` agree with the saved data. On an
extraction of this revision, `REMAP_SESSION=codex-remap-r2 python3 -B paired_check.py --local`
rechecked 160 launches, rejected all four round-26 corruptions and 16 gate/slot mutations.
`paired.py:audit_launch` now checks bytes through strideC2 and `audit` checks the loaded tree.

**REFUTED (B peak as the missing performance edge).** Independently paired slot medians in
each mirror and inverted the binomial test. Positive is slower. These are *not* ratios of
marginal medians. Numbers agree with `notes/codex-remap-r2.md:250–315`.

| Case | Pitch/panel predicted → actual median [95%] | Pitch/on median [95%] | Null/on [95%] | Pitch/on slower |
|---|---|---|---|---:|
| q128 | −2.609 → +7.561 [6.393,8.255] | −4.235 [−6.685,−1.259] | [−1.370,0.494] | 28/80 |
| down128 | −0.775 → +0.491 [0.176,1.515] | −1.090 [−1.372,−0.442] | [−0.368,0.943] | 1/30 |
| gate128 | −1.545 → +1.064 [0.888,1.226] | +2.071 [1.822,2.121] | [0.224,0.506] | 30/30 |
| gate512 | −1.210 → −0.144 [−0.302,0.085] | −0.778 [−1.033,−0.690] | [−0.307,0.041] | 2/30 |

**Zero of four** satisfy both ±1% tests. Only gate128 is a resolved loss to on. Its null is
positive 28/30 times but the effect survives both first positions (+2.041/+2.089%) and all
three lock medians (+2.155/+1.373/+2.071%). No q128 win robust to the unit of analysis: the
first three lock medians are positive, the other five negative. At eight independent acquisitions
the conservative 95% rank interval spans −8.374 to +4.932%; at three even the full finite
range has only 75% sign coverage. In contrast, pitch/panel is slower in **all eight** q128 lock
medians. Q128 pitch/on mean raw ratio +0.840%, pooled +0.814%, paired lower-slot mean −0.079%;
gate512 pitch/panel mean of lower-slot ratios +0.055%. No submean was removed. No telemetry
assigns a cause to the largest stalls. Using the original panel remains distinct from adding B.

**CONFIRMED (warm, preallocated costs); UNSUPPORTED as minimum reuse guarantees.**
`client.cpp:127–189`, `paired_stats.py:117–127`, `notes/codex-remap-r2.md:317–342` under the
same revision. Charging B each call, median changes vs on = +0.839/+1.242/+6.038/+1.541%; vs
off = −27.018/−22.178/−27.961/−1.949%. Charging both each time loses to off in all **40/40**
blocks. The ratio-of-medians device A thresholds with B already pitched are 2/5/4/19 uses;
with dense B, 3/6/5/37 uses. At the latter numbers **9/10, 10/10, 10/10, 5/10** blocks beat
dense USO on their *own* A cost and paired saving. Gate512 thresholds actually range from
27 to 90 (native B: 17–35). The repeated q128 A copy implies 1,606 GB/s read+write useful
throughput, not measured cold DRAM bandwidth. These are sensitivity checks, not a retune.
Sent steering. No reviewer GPU work in this round.

### Predeclared reuse check — uso-column-mode `b12a66e7470`

**Hypothesis.** `projects/hipblaslt/library/src/amd_detail/hipblaslt-ext.cpp:849–905` sets the
current preference but `rocblaslt/src/rocblaslt_auxiliary.cpp:3923–3928` now skips -1 after
`rocblaslt/src/tensile_host.cpp:4364–4391` has overwritten the problem and tuning key. A fresh
instance is not a reset test (`projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp:2618–2664`).
Check the same FP16 TN q128 pin 10613 (4096×128×4096; narrow seed 1; alpha 1, beta 0) under
handle and descriptor 1. Predict fresh default: argument 1, uniform rows; explicit preference
0 or 2: `0x01200001`, columns uniform, rows not guaranteed; **then default on the same instance**
should restore argument 1 but may retain stagger. Same incumbent, no optimization or timing.

## 2026-12-16 02:16 PST — round 28, final uso-column-mode correction audit

`b12a66e7470` (new DONE, including fixes `3a99fa088af`, `d4e9e1c4188`, `6589816e8b2`).

### C++ reset: REFUTED — a previous override defeats a later two-sided request

**[M]** Reproduced on the local RX 9070 XT (gfx1201, ROCm 7.2.0, WSL), 02:14:39–43 PST,
predeclared at `af97bc3ea54`. `python3 -B polymorphic-tensile/tools/codex_review_preference.py
"$HOME/pt-data/codex-review/r28/reset"` (use a new output path to run, `--check` for CPU-only
replay). The tool first verifies 718 assemblies per build, scoped/full metadata and code, then
takes `orchestration/gpu-lock.sh` and checks `rocm-smi` (unavailable), workload processes and
device users. Host library SHA-256 prefix `dc66922a19505e60`; no timing. **Exit 1**, all four
reset cases fail. These are within-call axis differences, not variation between repeats.

Same `hipblaslt_ext::Gemm`, handle **1** and descriptor **1**. New preference each stage,
`algoGetHeuristic` → pinned `isAlgoSupported` → `initialize`, three different D prefills per
stage. Each stage's pick **and** used index 10613, UID 366143595342083825, no workspace, same
launched symbol and input hashes across the two schedules. 48 accepted calls including both
axes. All D finite and every triplet byte-identical. `tools/codex_review_preference.py:prepare,check`
checks the two controls against `bench/gfx1201/results/uso_col_gate_heur_summary_gfx1201.csv`.

| Stage (same result after either override) | Argument 0 | Row-fill unequal elements | Row-fill D hash | Column-fill unequal elements |
|---|---|---:|---|---:|
| Fresh default −1 | `0x00000001` | 0 | `1fa8b23e042da383` | 0 |
| Explicit 0 or 2 | `0x01200001` | 384 | `16248c5df5b1cf83` | 0 |
| **New default −1** | **`0x01200001`** | **384** | `16248c5df5b1cf83` | 0 |
| Explicit 1 | `0x00000001` | 0 | `1fa8b23e042da383` | 0 |

First row difference 1,344. Reset D equals the preceding override byte for byte on **both**
fills; explicit 1 restores the fresh bytes. This violates even handle-only inheritance, since
both sources request 1. The -1 branch in the three functions cited in round 27 skips an update;
it does not restore state. Save the descriptor/handle-resolved baseline separately at `setProblem`,
restore it on inherited requests (including the tuning key and **each** grouped member); test
override → default on one instance. The new test creates a fresh instance on every call. This
replay demonstrates the regular C++ failure, not a measured grouped GPU failure. Sent urgent steering.

### Other corrections at this DONE revision

**CONFIRMED.** CPU `tools/codex_review_{cache,grouped}.sh b12a66e7470`: both descriptor and
handle routes reuse 3/3 same modes, 0/6 changed modes, 0/9 changed indices; 9/9 helper cases
correct. `projects/hipblaslt/clients/tests/src/grouped_matmul_gtest.cpp:2388–2550` includes
2→1 and 0→2 without a fresh heuristic. Saved `fix/{prefix_gtest2,postfix_gtest,postfix_gtest_ext}.log`
confirm the formerly failing *fresh* C++ cases now discriminate 2/2 and pass, 153 + 66 tests
passed; the grouped cache test skipped on this architecture. Same scope as round 23 for gtest
row diagnostics, device identity and legacy parser. No claim of a grouped GPU pass.

**CONFIRMED (split identity); REFUTED (kernel count).** `tools/codex_review_b8.py
"$HOME/pt-data/uso-column-mode/optb_bytes" --check --reported b12a66e7470` verifies all 12
regenerated/runtime pairs, 72 GEMMs across two axes, both down cells, G=4/8/16. Finite nonzero
byte-identical D with three prefills, first-plane hashes match earlier gates. All grids, packed
words, normalized argument frames and workspace (`4*M*128*G` bytes) agree. Only Llama row
has identical g8 and g16 D. Old g8 replay still passes. **Exit 1** for `kernel_launches`: all 24
rows in `bench/gfx1201/results/uso_col_optb_bytes_gfx1201.csv` say 9, actually 6 (three main
and three PostGSU), 144 total not 216. `bench/gfx1201/uso_col_optb_bytes.py:100–103,133–149`
counts `Running kernel:` and `Kernel` for each main. Count only actual launch frames, check
the requested split, complete arguments and workspace, not just matching name/word lists.

**CONFIRMED (reported frames).** Reran `tools/codex_review_column.py` with `--build`, and
`tools/codex_review_blocks.py` with `--retest` and separately `--gsuc` against this tip, raw
`uso-column-mode` evidence and build. All old published rows unchanged. `notes/uso-column-mode.md`
§§2–5 and the correction table now reflect the two row exceptions, 6/12 warnings, 26 singletons,
KV nulls/starts and sign exception, S-cap condition, doubled traffic, two shape regimes, common
.20 frame and .05 sensitivity (6/8 SLOT, Llama b4 +15.053%), b8rt/b8 and P6 STRICT two per
shape (−0.418/+0.885% vs b4). The GSUC and reduction claims now distinguish address arithmetic
from co-residency and timing. Evidence in rounds 14, 17, 19, 20, 23 still applies.

**REFUTED (whole-cell rejection).** `bench/gfx1201/uso_col_gate_mutation_check.sh` passes its
original and six negatives, including wrong USO and a missing entire triple. But removing all
Qwen rows from `uso_col_optb_gate.csv` and specifying `gate --expect-cells 2 --expect-arms
base,uso1,b4,b8,b16` prints a warning then exits 0, **10/10 complete** in the summary; b16 row
1/1. `uso_col_report.py:169–184,219–232,264` builds its set from observed cells. Fail the
declared frame explicitly or supply a fixed manifest. No such omissions in the measured set.

### codex-remap-r2 — premeasurement `b74969f889f`

**CONFIRMED (conditional arithmetic).** `notes/codex-remap-r2.md:358–412` and the three
generated prologues cited there: the A strip permutation gives consecutive lane vectors. Odd x
starts 256 mod 512, so aligned to **256** bytes, still two classes. Reproduced strip/panel
−1.429/−0.417/−1.464/−0.653%. **UNSUPPORTED as a unique boundary cost:** the p proxy charges
60/60/210/52 shifted panels. Instead union the 4 KiB regions intersecting each cohort's A
payloads before subtracting dense counts: adjacent tiles can touch the same region. Only
4/4/14/4 additional regions, p +0.0446/+0.0130/+0.0458/+0.0117%, not +0.670/+0.195/+0.686/
+0.152%. Neither service assumption is established. Sent sensitivity; retain the frozen model.

## 2026-12-16 02:18 PST — round 29, final uso-fp8-r2 correction audit

New DONE `ec4cd573041`, including `a84961a2789`. No new GPU work. Reproduced with
`logs="$HOME/pt-data/uso-fp8-r2"`, `tools/codex_review_fp8.py --raw "$logs/raw" --probes
"$logs/timing"` and `tools/codex_review_policy.py "$logs/timing" --colmode "$logs/colmode"
--gatepins "$logs/gatepins" --row-mode 0 --row-mode 1 --reported-rows ec4cd573041
--reported ec4cd573041:data/uso_r2_cells_gfx1201.csv --reported-colmode
ec4cd573041:data/uso_r2_colmode_cells_gfx1201.csv` (paths relative to `polymorphic-tensile/`).

**CONFIRMED (gates and corrected measurements).** Both 168-row gate tables exactly match
the independent reconstruction, including all pins, repeats, finite counts, axes, extents,
launch names, SUMMARY fields and alpha on the new row logs (`tools/codex_review_policy.py:axis_gate,row_gates`).
USO off: **147** break only rows, **5** only columns, **16** neither on the two respective
fills. USO on: **168/168** row passes. OFF/ON row-fill hashes match for the 12 inert pins and
the four f16 false positives, differ on the 147 row failures and the five column-risk pins.
The 151-break point forecast missed; its *one-sided* safety criterion was explicitly frozen
at `9bcd97f570f:notes/uso-fp8-r2.md` §6c. No predicted-safe row failed. Index 10451 breaks
at 64 but not 16 tokens on 8B Q, 8B gateup and Qwen gateup with K and S unchanged. Output
rounding as the explanation is still a hypothesis.

**REFUTED (unqualified break statement); UNSUPPORTED (coverage).** `notes/uso-fp8-r2.md:459–465`:
not every K4096 fp8/bf8→f32 cell breaks rows. It is **48/48 at row risk, 48/54 overall**;
three inert and three column-risk cells remain row-uniform. The 168-pin runs at `:521–526`
gate column OFF and row OFF/ON, **not column ON**. No 168-pin column ON logs or verdict
table. State the latter as a structural expectation, not measured both-axis coverage.

**CONFIRMED (timing and scope).** All 168 + 23 timing rows still agree; final STATUS now
labels the −1.5424% projection over 167 correctly (−1.5333% or −1.6022% variants over 168).
Selected 23 GM −10.687%, 11 inert −22.335%, seven controls −0.053%, five actual repairs
**+3.7608%** vs OFF, **+0.6583%** paired vs ON. The correction table reflects the KV exception,
S and local reuse caveat, exploratory active contrasts and exact shape intervals, event vs
host scope, 17 floor exceedances and widened gap interval (rounds 8, 12, 16 and 25). Gate
build/pin recipe is present. The boundary experiment remains 320 predicted-safe opportunities
out of 1,280; the runner's six rule tests include the empty, malformed and partial cases.

**CONFIRMED (named tests); REFUTED (general fail-closed reading).** `tools/test_uso_r2_failclosed.sh`
now passes **20/20**. Original OFF positives no longer mask negatives: `tools/uso_r2_gate_score.py:108–112`
separates expected false alarms from falsifying failures. But all six round-25 timing corruptions
still return 0 and 23/24 retained. On copies of `gate_row_uso0_f8_f8_f32_llama3-8b-kv_t512.txt`,
changing SUMMARY K to 1234, dtype to f16/f16/f16 or uniform/nonuniform to 0/1, or both ALGO
records' names to `Unknown_…`, counts to `88 of 99` or hashes to `0`, **each** returns 0 and
168/168 scored. Check fields and consistency, not just pin, first difference and repeat
agreement (`tools/uso_r2_gate_score.py:52–78`). None found in genuine data. Sent steering.
Generated-prompt history action remains closed per the orchestrator, regardless of stale text.

## 2026-12-16 02:21 PST — round 30, codex-remap-r2 `792f1c6dac8`

**CONFIRMED (CPU, before the module test).** Ran the round 26 command with `--strip`.
`tools/codex_review_pitch.py:strip_check` compares panel vs strip by bytes, including each
unbundled module against the build's `selected.hsaco`. Metadata and nontarget objects match.
Exactly three changed among 732 assembly sources and the same three of 718 exported function
bodies. Removing just the two new instructions per source restores the exact panel file.
`tools/codex_remap/strips.py:47–61` sets the A row stride to 64/64/32 and step advance to
8,192/8,192/16,384 bytes (739/601/784). The assignments follow the original descriptor extent
and GSU calculation respectively, not the other way round. The full-tile, GSU1, USO restriction
matters; these immediate advances do not implement a general split path.

`strip_layout` enumerated each 16-byte vector in a panel and checked the endpoints for every
panel on the four shapes. For one wave the number of distinct aligned **64-byte** chunks stays
8; at **128** bytes it stays 4 on the first three shapes, drops 8→4 on gate512; at **256** bytes
it drops 4→2 and 8→2 respectively. These are address counts, not hardware requests or measured
times. **UNSUPPORTED** to infer service time without a granularity and concurrency assumption.
The author now includes the round 28 union sensitivity in `notes/codex-remap-r2.md:431–439`.

**Correction for exact replay.** All three assembly records declare `.kernarg_segment_size: 208`.
The last live field, `batchOffsetB`, has offset 200 on 739/601 but **196** on 784, as the latter
omits `ESMRuntimeSupported` (round 26). Only 204 bytes are observable there, not 208 live
argument bytes (`notes/codex-remap-r2.md:441–449`). Verify the field offsets per symbol, zero
the trailing four bytes explicitly, and separate that choice from what was observed. Sent steering.

## 2026-12-16 02:27 PST — round 31, feature-enable-p2 corrected MI300X `dc1718a1b56`

**CONFIRMED (raw to publication).** CPU replay, not new timing. `D="$HOME/pt-data/codex-review/r20"`;
`tools/codex_review_mi300.py --v4 --runs "$D"` and round 22's `tools/codex_review_codegen.py`
with `--runs "$D" --logic "$D/logic942"` now check `run942v4` too. Rechecked the original
MI300X and round 24 MI355X commands. The 45 frozen rows and CPU gate are unchanged. Exactly
34 ran: 68 summary rows, 56 strict checks (52 successful), 816 positions, six ABBA/BAAB
blocks each. Confirmed manifest dimensions (including four explicit leading dimensions on 12
and 15), 34 discovered incumbent UIDs, both built solution names, emitted vs reported symbols,
SK grids, workspace bytes, unfused problem arguments, parser tags, norm errors and order.
`tools/codex_review_mi300.py:retimed_logs,verify_times` reconstructs every published timing
field from per-call means in µs, no rate inversion. 33 scored, 24 with unanimous block signs,
25 both-validated, six size skips, 37 both fail, 38 edit fails. 7 timed but rightly unscored.
All 34 raw `sk3_launched_ok` fields say 0; rereading the symbols gives **33** matches, as in
the corrected CSV. No per-call successful stdout or UID trail for the 816 timing calls.

**CONFIRMED (four static enables); REFUTED (reading of the predictions).**
`notes/feature-enable.md:814–823,967–978`, `data/feature_enable_p2_measured_gfx942.csv`,
cells 6/11/12/15: mean −6.907/−85.902/−42.453/−26.330%, minimum-call −6.935/−86.077/
−42.890/−27.117%. Slowest block ratios still −6.603/−85.411/−41.876/−25.711%, floors 1%.
Grid/tiles = 9/12/4/**2**. Factor 2 alone does not distinguish the three S1 losses. Including
the three MI355X wins from round 24, **7/7** beat the midpoint, **6/7** have a negative
midpoint. Cell 6 is the distinction: +5.1% midpoint but −19.48% best. Never count this as
seven point-predicted wins or any work-stealing gain.

**REFUTED (denominators and universality).** `notes/feature-enable.md:953–966,979–998`:
four scored S0 in floor on gfx942 but only 3 and 8 validated. On gfx950 SK3, **3/7** inside
(2,6,7), not two. Auto-S4 38–46 median measured/best/mid +0.854/+2.520/+8.330%; 38 failed,
39 skipped. Validated 40–46: +0.952/+4.170/+16.670%. Without 44 (57.426% floor) **six**,
+1.427/+3.345/+12.500%; three losses and one win outside floor. That win (42) has r=1,
−4.109% and **every** block −4.797…−3.190%, a counterexample to r≤1 ⇒ no gain. No enable:
not a candidate. The 29 non-S0 statistics are 12.007 pp median absolute error and 18 inside /
9 below / 2 above widened bounds, but only **15/29** strict same sign; **19/29** compares
positive vs nonpositive (five zero predictions). The 20 both-validated nonzero predictions:
**13/20**, 22.698 pp, 12/6/2, six positive errors including S4 cell 46. Only the two misses
above the *widened bound* are confined to S1. Signs of mean/mincall disagree on 24,39,45.

**UNSUPPORTED (causes and automatic acceptance).** `notes/feature-enable.md:934–952,990–994`:
re-emission again matches all 34 grids with post-codegen occupancy, not 256 CUs. Cell 7
already collides on CPU (round 22); the common name does not establish which body was loaded.
4,480 out-of-tolerance **components**, 2,240 complex outputs, worst −NaN; this does not show
every value NaN (`projects/hipblaslt/clients/common/include/allclose.hpp:64,407–416` and
`run942v4/logs/cell7.log`, validate sk3). Cell 37 norm 0.000627382 vs 0.000627383, not equal;
a shared failure does not prove a tolerance-only cause. `tools/codex_review_guard.py dc1718a1b56`
still gives six unexpected enables of 19 synthetic cases (round 24). Sent dated corrections.

## 2026-12-16 02:29 PST — round 32, codex-remap-r2 module gate `0a95f345909` → `47132aae31f`

**CONFIRMED (CPU byte replay of saved API outputs).** Ran `OPENBLAS_NUM_THREADS=1
tools/codex_review_pitch.py "$HOME/pt-build/codex-remap-r2" "$HOME/pt-data/codex-remap-r2"
--replay`. Verified all three unbundled `selected.hsaco` files, old and new build fingerprints,
UID, full symbol, physical grid/block and packet offsets and widths against the strip assembly.
The relocated bytes (A, B, D, C at 32,40,72,80 blanked) match the on/off gate packets on all
128 reused launches plus the 32 new strip launches. The other 32 previous launches (pitch)
intentionally have ldb=K+128 and are checked separately, not replayed.
`tools/codex_review_pitch.py:strip_check,check_log,check_case,replay_gate` compares each of the
**81,788,928** strip D words directly to off, finite and repeatable, including the integer oracle
and nonreplicated fill. Zero strip row and column failures. On/null row errors per trial in
q128/down128/gate128/gate512 order 3,840/14,208/13,440/60,160; on vs off general-fill
differences 4,059/12,613/13,804/56,029. No inference about untested pins or fills.

**CONFIRMED (procedure; limits).** `tools/codex_remap/replay.hpp:22–67,78–142,173–184`:
distinct function handles for the three modules. The 208-byte array is zero-initialized;
784 passes length 204, not four extra observed bytes. All **160** ordered MATCH records are
present; the launcher checks the actual module results via `memcmp` against the API files.
The saved evidence does not contain a second copy of module D. Same working A/B/D *within*
a worker, not a guarantee across locks. A is restored by equal-size D2D copies from different
sources, then **two full warmup batches** before seven event batches (`client.cpp:187–206`).
The common destination controls one confound, not cache state or host/API time.

**REFUTED (general gate consistency).** At `6c0d064932f`, `strip_replay.py:58–65` and
`paired.py:146–164`, five separate edits to copies of q128 `gate.json` all pass `validate`:
null row mismatches [1,1] despite identical on/null hashes; both hashes replaced by off's
despite incompatible row counts; null units=0, runtime=foo or gpu=gfx1201-other. Require
cross-arm consistency. This tests the gate function, not changing a gate without updating the
slot key. No genuine evidence affected. Sent steering. For timing retain round 27's nested,
pooled, minimum and lock diagnostics plus first vs later submeans and separate matched costs.

## 2026-12-16 02:32 PST — round 33, final feature-enable-p2 `f116f905870` (DONE)

**CONFIRMED (replacement `8d66f1881e5`).** `tools/feature_enable_p2.py:edited_state` drops
the cached name on generated edits, not handwritten ones. Ran round 31's CPU commands with
`--repaired` instead of `--v4`, plus `--v4` as a regression check. Only MI300X cell 7 changed.
`tools/codex_review_codegen.py:check` compares the repaired probe with the round 22 CPU control:
**exact** 921-character TPSSK symbol. Same discovered incumbent UID and two solution names,
new indices 74/75 vs 77/78; both strict norms 3.58981e−16, 140 tiles/140 groups, workspace 0.
Mean +25.818%, mincall +7.972%, six blocks −14.015…+51.378%, A/A **53.306%**: unresolved,
not evidence of equal speed. `tools/codex_review_mi300.py:retimed_logs` checks the replacement
24 positions and all other retained blocks. 26 validated pairs, six skips, 37 fails both,
38 fails edit. Replaying `cmd_analyze` against the saved names/manifest reproduces all 45
published rows with **`--run run942v4 --run run942c7` in that order**; v4 alone differs on 7.
Include both runs in the historical reproduction instructions (`notes/feature-enable.md:1086–1097`).
The repair supports the collision explanation, not a direct observation of the old loaded body.

**CONFIRMED (corrections); REFUTED (three remaining comparisons).** `notes/feature-enable.md:953–1035`
now identifies occupancy, the split-2 win, 42 as counterexample, seven static enables vs six
negative midpoints, three validated gfx942 S0, the sign convention and two-sided model errors.
gfx950 six non-S0 SK3 signs **6/6**, median error **51.355 pp**, bounds 3 inside / 3 below.
But only **3/7** SK3 S0 slow by 5–8% outside floor (5,9,10); 8 is faster, 2/6/7 inside. Not
“most”. The +2.52/+8.33% auto-S4 predictions are for **nine**, not the six whose measured
median is +1.427%; those six predict +3.345/+12.500%. Floor 16.620% on 43 warrants caution.
And “non-complex” at `:1030` is wrong: 13/20 and 22.698 pp **include** complex cell 6.
Without it: **13/19**, 24.617 pp, coverage 11/6/2. The policy screens optimistic bounds;
it does not establish a generally safe feature, work stealing, or fused-epilogue coverage.

**CONFIRMED (five fixes); REFUTED (fail-closed guard).** Ran `tools/codex_review_guard.py
f116f905870 --logs "$D"/{run942v4,run942c7,run950v4}`. 204/204 saved summary/validation
rows parse in µs, including 20 complex. The former missing symbol, empty validation, exact
divisor, truncated blocks and unequal iters negatives now reject. Changed timed UID still passes
(disclosed). Seven new CPU negatives independently enable: grid 0; nine tiles for a frozen
eight; absent dpOnly; a second contradictory solution and time; iters all zero; extra block −1;
metadata completed 8 of 16. `bench/remote/fe2_run.py:294–306` uses only the first pair;
`tools/feature_enable_p2.py:585–605,638–642` accepts incomplete paths and checks counts only
on an inferred block range. Require a single matching output, positive consistent dimensions,
explicit path, and exact slot universe including counts against metadata. Test exits 1 (8/26).
These are **synthetic counterexamples**, not observed corruption of the retained runs. Sent
steering. Generated-prompt history item remains closed despite stale final STATUS wording.

## 2026-12-16 02:35 PST — round 34, final codex-remap-r2 `56dfaf60901` (DONE)

**CONFIRMED (entire archive).** Reviewed `6c0d064932f`, `032040dd71a`, `df348fb23ad` and
the final STATUS. `tools/codex_review_pairs.py "$HOME/pt-data/codex-remap-r2" --reported
56dfaf60901 --strip` and again without `--strip`. `loads,frame` checks the entire CSV and
JSON against local files, gate key, arm/position/task, launches, mirror schedule, positive
times and no leftover partial or extra chunk. Separate from the 2,300 API slots, **2,824**
device-study slots: 220 primary blocks × 10 slots × 7 = 15,400 event means, 48 cost blocks
× 12 × 7 = 4,032, plus 48 host packs. 463,400 and 74,592 **timed iterations**, respectively,
not independent samples. Both author `tools/codex_remap/paired_check.py --local` tests
(with and without `--strip`, `REMAP_SESSION=codex-remap-r2`) passed, including the 16 strip
log mutations, 17 archive negatives and nine cross-arm contradictions. Independently retried
round 32's five gate edits: all now rejected (`paired.py:146–171`). No new GPU calls.

**CONFIRMED (prepacked device-only, typical latency).** `notes/codex-remap-r2.md:451–457,537–598`.
Per block, average the two slot medians for each arm, then form the paired ratio. Median
over blocks; sign intervals use ranks 31/50 of 80, 10/21 of 30. Positive means slower.

| shape | strip/on % [95%] | null/on % [95%] | strip/panel % [95%] | frozen verdict |
|---|---|---|---|---|
| q128 | −9.753 [−11.170,−7.906] | +0.170 [−0.376,+1.024] | +0.387 [−0.162,+0.638] | null fails |
| down128 | −10.671 [−11.007,−9.961] | −0.018 [−0.164,+0.173] | −8.925 [−9.197,−8.745] | no-loss only |
| gate128 | +0.303 [+0.265,+0.384] | +0.000 [−0.053,+0.033] | −0.223 [−0.279,−0.190] | inside ±1%, slower |
| gate512 | −0.784 [−0.890,−0.600] | +0.016 [−0.122,+0.234] | −0.463 [−0.670,−0.309] | inside ±1% |

**REFUTED (general parity or model accuracy).** Two symmetric passes; three with upper
margin only. Only gate512's frozen strip/panel point is in its interval (round 28). Gate128
was **already** inside the band with panel/on +0.583%. Strip/on slower 77/80; against the
duplicate on arm +0.332% [+0.287,+0.372], also 77/80. Eight lock medians span +0.072…+0.469%,
null −0.068…+0.065%. This is a measurable residual, not noise. Arithmetic raw/pooled/minimum
slot contrasts −0.009/−1.823/+0.318%, so not a throughput conclusion. Three locks on gate512
and down128 do not give a finite two-sided 95% sign interval at the lock level. On q128
strip/on first vs later sections −0.794 vs −11.398%; **strip/panel** +0.736 [+0.432,+1.093]
vs +0.240 [−0.288,+0.549]%. Neither establishes an incremental q128 improvement. The q128
null upper bound is +2.326% at the lock level. These are sensitivities, not alternate gates
(`tools/codex_review_pairs.py:report,strip_sensitivity`).

**CONFIRMED (per-call rejection); UNSUPPORTED (guaranteed reuse count).** `strip_costs`
reproduces `notes/codex-remap-r2.md:644–687`: all 48 combined pack+GEMM blocks lose to
**both** controls. Device prepack vs off estimates 2/4/4/11 uses clear 8/8/12/7 of 12 blocks.
Gate128 cannot repay a loss vs exact on; vs 1.01×on, 309 uses clear **6/12**, 356 clear
10/12, thresholds 255–473. Gate512's estimate 47 clears **6/12**; three of 12 cannot clear
that margin even at infinite reuse. Cost-window gate512 strip/on −0.610 [−0.782,+2.371]%,
null [−0.288,+1.088]%. Different window, not pooled. No automatic enable or inference about
the physical cause of the original gap. Sent final sensitivity and verification to steering.
