# Claude steering, phase 8 (d): the determinism edge gets a regime condition (session claude-steer-8)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/`. Tags: **[V]** read from source or
data; **[S]** computed from structure only; **[M]** committed measurement; **[R]** reported by another session;
**[H]** hypothesis; **[D]** steering decision.

Role (`orchestration/specs/claude-steer-8.md`): steer pt-codex-split8, pt-codex-poolbatch, pt-codex-gfx1201-axis and
pt-codex-review-9; core task: derive a regime condition for the determinism edge from wave 1 (exposed), freeze it
before wave 2, and test it on a kernel-disjoint wave 2 on the MI300X pool, including bf16 TN.

## 2026-12-17 10:20 PST - S0/S1: wave-1 audit and the structural regime

### S0.1 Five wave-1 defects [V]

Inputs: `orchestration/ledger/libsample_mi300x_wave1.jsonl` (1,568 rows), `orchestration/libsample/{sample_logic.py,
libsample_worker2.py,freeze.json}`, the untracked sample files, and the wave-1 device libraries. The local copy
`~/pt-data/codex-detaxis/device/{Equality,GridBased}/Tensile/library/gfx942` is byte-identical (30/30 sha256) to the
pool copy the worker used (`INP = ~/pt-data/codex-detaxis/work/axis/inputs/`).

1. **bf16 rows never ran a bf16 incumbent.** `libsample_worker2.py` sets `libname = 'GridBased' if dtype == 'f16'
   else 'Equality'`, but `sample_logic.py` samples only `GridBased` logic. The detaxis Equality library holds
   `*_{HHS,BBS}_BH_UserArgs.yaml` Equality logic (`tools/detaxis/build.sh devices`). Result: the 538 ok bf16 rows
   used 6 distinct solutions (index 78 x218, 157 x213, 0 x72, 81 x20, 11 x13, 86 x2), and the kernel macro tile
   matched the Logic entry in 5/538. f16 rows used GridBased HHS: 797 distinct solutions, macro tile match 917/920.
2. **HSS/BSS rows ran as HHS/BBS.** `DT = {'HSS': ('f16_r', ...), 'BSS': ('bf16_r', ...)}` feeds `--precision`, which
   sets a, b, c and d to one type. Kernel type token vs file: HSS -> HHS 454 ok, BSS -> BBS 247 ok. Every wave-1
   check therefore had a 16-bit output.
3. **The bf16 TN gap is a parser bug.** `sample_logic.py` matches `^- SolutionIndex: (\d+)`. The GridBased
   `aquavanjaram_Cijk_Alik_Bljk_{BBS,BSS}_BH_Bias_HAS_SAV_UserArgs.yaml` files list each solution's keys
   alphabetically, so `SolutionIndex` is an indented key in mid-item (e.g. line 312 of the BBS file); no row is parsed.
4. **The 52 "skipped" rows are vacuous axes, not failures.** All 52 have M == 1 or N == 1; the single-line axis
   returns `skip` (`projects/hipblaslt/clients/tests/src/matmul_gtest.cpp:730-779` documents this), the other axis is a
   valid check. Example: s01447 (f16 NT, M=1, N=512, K=32768) FAILs columns, which the rule marks at risk.
5. **The 58 no-incumbent rows are an artifact of 1**: all bf16 (TT 52, NT 6) on the Equality library.

Review-9 (ORCHESTRATOR 10:12, [R]) independently found 842 exposed UIDs (803 valid + 39 skipped-only), 13 SUM=4 rows
outside the written rule, 536 source/runtime macro-tile mismatches (= defect 1 plus 3 f16), and 67 rows whose
recorded start precedes `frozen_at`. [D] Wave 1 is exposed data only.

### S0.2 The structural regime rule [V, S]

Code: `tools/steer8/regime.py:structural`. Sources:
* A tile's K-loop start is `StaggerUIter = ((SU_eff - 1) & driver) << shift`, driver = remapped WorkGroup0 (mapping
  0), WorkGroup1 (1), WorkGroup2 (2), wgSerial (3) or all-ones (4):
  `projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8487-8562` (`declareStaggerParms`). The WG remap
  runs first (`KernelWriter.py:3192` graWorkGroup, before `:3564` declareStaggerParms), so the driver is the tile's own
  coordinate.
* `SU_eff` is the device clamp of the packed StaggerU against the per-split loop count, with PGR>=3 zeroing
  (`KernelWriterAssembly.py:8499-8521`). Non-persistent kernels take StaggerU, mapping and shift from the solution
  (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1685-1689`). GSU -1 is resolved with
  `calculateAutoGSU` (`ContractionSolution.cpp:1815-1890`, 304 CUs); a K%GSU remainder gives splits of q and q+1 loops.
* `starts` = distinct start values along the driver axis = min(SU_eff, tiles along that axis), since SU_eff is a
  power of two and tile indices are consecutive.

Rule: starts == 1 -> rows and columns preserved; starts >= 2 -> the non-driver axis preserved, the driver axis at
risk (mapping 0: rows, 1: columns). Mapping 4 and mapping 2 at batch 1 always give one start.

Wave-1 replay (`tools/steer8/wave1.py`; every row's solution joined by library and index, UID and name prefix
1458/1458) [M, exposed]:

| class | rows | preserved axes held | exact set |
|---|---:|---:|---:|
| one effective start | 712 | 712 | 712 |
| two or more starts | 746 | 746 | 382 |
| total | 1,458 | 1,458 | 1,094 |

The frozen wave-1 rule (name tokens only) scored 824 exact. The 270-row gain comes from the clamp and the tile count
(including the 13 SUM=4 rows). The 364 remaining misses are all "driver axis at risk but held".
