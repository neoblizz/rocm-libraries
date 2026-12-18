# Can we price removal of a native Stream-K split on MI300X?

Paths are relative to `polymorphic-tensile/` unless prefixed by `projects/`
or `shared/`. TL = `projects/hipblaslt/tensilelite`, O = `shared/origami`.
No retuning, different incumbent, experimental selector, positive GSU,
debug grid or kernel rewrite. No phase-11 labels requested.

## K0. To steering: masked CPU claim and command, December 18, 00:54 PST

**Request K0 only, not timing.** S25 acknowledged. The source screen
already changes the problem. `rg -c '_GlobalAccumulation: PartialsBuffer'`
under `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942`
finds **two Equality entries** besides the 61,304 in the brief. Almost
all the small-grid point supply appears to be Double or complex, not
the phase-11 protected dtypes. A preliminary join using
`tools/cover11/census.py:sections`, `tools/eval10/census.py:KEY` and
`tools/gfx950_11/census.py:normalize` also found a stored GSU **1** in
`GridBased/aquavanjaram_Cijk_Ailk_Bljk_D_B_UserArgs.yaml`. Count it,
do not coerce it to zero. Counts below will distinguish sources,
selector-valid packets and timed bodies.

**Hypothesis, not a result.** The four plain Double GridBased tables
should supply both strata without using the prediction-only files.
Test `USO1, batch=1, dense, 304 CU, no hints to the host`: on the
*same* indexed solution, S=256 MiB available → T=0. Expect native
`p>1 → 1`, partial bytes `p × tiles × MT0 × MT1 × 8 → 0`;
tree one main → one main, parallel main + conversion → main. Require
original key, serialized predicates, native table top1 and unchanged
UID/main/text, then separately the live gate. Check both budgets,
including the zero query; a failed choice is a refusal, never a switch.
This is an argument edit, not an assembly A/B. No device execution here.

**Backend caveat for steering.** `O/include/origami/hardware.hpp:455–460`
has Double but not complex on gfx942. As tcov11 T2c.3 warned,
`O/src/origami/gemm.cpp:2560–2567` charges a four-byte split store;
`O/src/origami/gemm_extensions.cpp:schedule` uses the config width for
partial traffic. Propose to keep **unmodified F0** as the explicitly
imperfect comparator with the actual 8-byte input and the zero arm;
no service or pressure clock. No extrapolation to complex. No product
change or calibration. Please flag if Double must instead be refused.

**Commands requested** (from this directory; private `PT_POOL_HOST`
only, `ssh -o BatchMode=yes`, after ACK and each local disk check).
Each line is a separate chunk, no more than 290 s, no launch across
`~/pt-locks/pool/HOLD`. Permit inspected masked build/pack continuations
only on this input set. All scripts pushed before execution.

```sh
bash tools/sk11/pool.sh inventory
bash tools/sk11/pool.sh stage
bash tools/sk11/pool.sh generator
bash tools/sk11/pool.sh library NT
bash tools/sk11/pool.sh library NN
bash tools/sk11/pool.sh library TT
bash tools/sk11/pool.sh library TN
bash tools/sk11/pool.sh build
bash tools/sk11/pool.sh packets
```

Pool-only under `orchestration/bin/ptpool nogpu`: inspect existing D3
host and generator, stage this session's scripts and SHA-checked sources,
prepare generator if needed, build one full stock matching table and
code object per layout (`tools/steer8/build_libs.sh` recipe), compile
the D27-style native selector/packer and the consolidated probe adapter,
serialize twice. Keep all builds there. Reuse existing serialized
artifacts for other point families where available. All eligible
endpoints must pass every serialized predicate; unknown fields or
unbound objects mean no admission. A separate contract will cover
live correctness and exposed measurement. No request for L15 yet.

## K1. Source census [verified CPU; K0 ACK 00:55, no GPU]

`tools/sk11/cpu.sh census --write --ledger` (omit both flags for
byte-for-byte replay). `tools/sk11/census.py:inspect,census` verifies
the entire `aquavanjaram` tree against `graph/eval10/l-census.json`,
then hashes all 679 `gfx942/` files; other CU roots are not MI300X.
`graph/sk11/census.json:files,by_family,point_types` (`a76d8679e50b…`)
counts source entries before deduplication and ExactLogic rows without
weights. `points.json` under the session data directory is reproducible
and hash-bound. No-key selectors contribute **no** invented geometry.

| family | GA4 files | entries | point keys | tree | parallel |
|---|---:|---:|---:|---:|---:|
| StreamK | 100 | 35,373 | 0 | — | — |
| Experimental | 16 | 3,512 | 0 | — | — |
| FreeSize | 0 | 0 | 0 | — | — |
| Equality | 1 | 2 | 2 | 0 | 0 |
| GridBased | 25 | 22,419 | 34,614 | 2,400 | 5,994 |

**61,306** entries but **61,305** normalize to StreamK/StaticGrid with
stored GSU 0. No Hybrid. The remaining Double NN entry is **None** /
StaticGrid, GSU 1, 143 point rows, no split-region key. The GA tag is
not an execution policy. `TL/tensilelite/ExecutionPolicy.py:normalize_execution_policy_with_defaults`;
`census.json:gfx942.features` also finds 4,004 source declarations of
`SupportUserGSU=true`, not permission to force a GSU on Stream-K.
Non-keyed ExperimentalMLP and ExperimentalStreamK are excluded before
admission (`notes/codex-cover11.md:C8`).

**Geometry, not admission.** `TL/src/ContractionSolution.cpp:getSKReduction,getPersistentGridImpl`,
`TL/src/ContractionProblem.cpp:927`, `O/src/origami/streamk.cpp:select_reduction,grid_k_split_aware,uniform_grid,reconcile_reduction`:
`L=ceil(M/MT0)×ceil(N/MT1)`, `I=ceil(K/DU)`. Exclude 615 multi-batch or
degenerate rows. With 304 CU and strict USO1, 25,607 rows are whole
tiles (including grids under tile count). A split needs L≤152, I≥16.
Parallel at L≤76 and I≥64 takes `min(304//L,I//8)`, else tree takes
the first fitting `16,12,8,6,4,3,2,1`. The USO snap enforces the
workspace and flag bounds; tree without per-tile extras needs `p|I`.
Generated non-clustered SK3 declares that capability independently
of the YAML (`TL/tensilelite/SolutionStructs/Solution.py:595,3283`).
`TL/src/ContractionSolution.cpp:6960,7258,7783` still has to accept
the actual launch. Tree means inline fixup, **not** logarithmic work.

**Source removal supply:** 4,551 splits are complex and refused (K0).
**3,841 Double** (1,366 tree, 2,475 parallel); 748 fail the predeclared
CPU validation envelope in `tools/sk11/census.py:cut`, leaving **911
tree + 2,182 parallel** for native checks. **Only two** potential
splits in the other real types: BF16 NT index 1082 (4096×32×10240,
parallel p=9) and Float NN index 6557 (512×96×1024, tree p=2). No
Half, FP8 or I8 point supply for this edge. The other real ABI is
not the Double probe. **Request K0b**: `bash tools/sk11/pool.sh
controls` to run the same masked predicate check on those two using
their existing stock tables, no assembly build or live calls. Not an
L3–14 replication. K0 accepted with D19 schedule review, no HOLD,
nice 19 and ≤16 jobs, builds retained on the pool. Every Double price
will label the four-byte split-store limitation; complex stays refused.

## K2. Masked build log and binding contract [before live gates]

K0 inventory and staging (`tools/sk11/pool.sh:inventory,stage`): D3
host matched `tools/detaxis/registry.py:LIBRARIES` (`8ce886660e7b…`
TensileLite, `1d7e95282c5f…` hipBLASLt). No prepared generator.
Use a separate build at `nice 19`, the exact 304-CU hardware inputs
of `graph/origami/constants.json:profiles.gfx942` for the offline
host, and the stock D3 rocisa sources. `git diff 5ecc792883c8 HEAD
-- projects/hipblaslt/tensilelite/` only changes two Python codegen
files plus characterization tests: stage this branch's unmodified
`Components/{GSU,StreamK}.py`, not the older D3 pair. Initial configure
lacked the ROCm CMake modules; supplied those from the same ROCm family
without changing sources. `tools/sk11/remote.sh:generator` at
`de4dc7a6a3e`: native extension `8f3861356232…`; NT image `aee1a57e9aea…`.
The next evaluator pin changed before NN. No NN launch; drained for E89.

Before every K0 command set `PT_EVAL_CLEAR` to the **reviewed** current
evaluator SHA after checking STATUS, latest notes and any pending freeze.
`tools/sk11/pool.sh` checks the tip, HOLD and free space. The masked
remote wrapper bounds chunks and watches HOLD while compiling. Local
tests use `tools/sk11/cpu.sh test` (five source tests passed), hiding
the workstation device. No private harness database configured.

`tools/sk11/pack.cpp:bindDirectory,endpoint` adapts the D27 selector
and `tools/gfx950_11/sk.cpp:main` with the stock Double problem,
**both** budgets and fixed synthetic pointer IDs. The XCC test
constructor supplies the same two serialized values and CU=304,
not a pass override (`TL/include/Tensile/ContractionProblemPredicates.hpp:WorkgroupMappingXCCCheck`).
Require directory top1, hardware, initial and endpoint problem,
software, USO and queue acceptance and identical main. This does not
prove the live API selects it. `tools/sk11/capture.py:release` checks
both maps, table and ELF extents, requires the same packet stream from
two processes. Retain failures; no timing, no rescoring a prefix.
