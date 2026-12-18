# P5a: can the same forced split be priced on gfx950?

**Decision: change the phase-12 question.** There is no auto-GSU/GA3
population here (P1). Instead, test whether F0 beats no change when
**removing a native static Stream-K split by cutting available workspace
to zero**. Keep the same incumbent and USO1, score inline and helper
reductions separately. Six masked CPU solves verified a 4→1 removal and
a null control on two different incumbents (P1b.3). **Live exposed
removal cost +134.01% and +134.18% vs frozen F0 +76.31%** (P5.2).
F0 got the direction but understated the cost by 57.70 percentage
points on pass one. All five exposed controls passed, including the
null within noise. **No held-out timing or performance win is claimed.**
P6.2–P6.3 give the sampling frame
and 48+48 design, conditional on release, correctness and hardware gates.

## P0. S21 contracts, December 18, 2026 PST (before experiments)

**Scope.** `notes/claude-steer-10.md:S27–S28`, phase-11 steering S21
(23:58 PST local instruction) and `afd09006678:notes/codex-eval11.md:E1,E9`.
Paths below are relative to `polymorphic-tensile/` unless repo-rooted.
No registration, held-out forecast, outcome access or timing on another
device. No tuning or choice by price. No change of generated assembly:
edit the runtime packet of the same protected incumbent. A CPU screen
is not a packet, a live admission or a performance observation.

**I.** One short Slurm inventory only, allowed before P1/P2. Can a real
allocation attest the SKU, gfx architecture, PCI chip row, CU count,
clocks, cap, partition mode, SDK, HIP and profiler availability under an
opaque node binding? Report nulls and refusals; no profiling or GEMM.
One outstanding submission, at most ten minutes. Slurm control and
transfers only on login. Raw logs, job identifiers and placement stay
private. Any later job needs its own claim, command and steering ack.

```sh
# PT_SLURM_HOST privately set to the allowed MI355X login.
bash tools/gfx950_11/inventory.sh submit
bash tools/gfx950_11/inventory.sh status
bash tools/gfx950_11/inventory.sh fetch
```

`c4352337187:orchestration/bin/ptslurm:TYPES,options` lacks MI355X and
requests a whole node. For inventory use one Slurm GPU for ≤3 minutes,
the same private submit/status/fetch boundary and the pinned
`orchestration/slurm_worker.py:idle,devices,hip_identity` (Q1). Match
the single visible SMI and HIP bus before reading the PCI device ID;
do not infer it from the family name or the old allocation reported in
`notes/feature-enable.md:702`. No kernel or timing command is accepted.

**P1.** Count files, solution entries, ExactLogic keys and strata,
including explicit first refusals, before any draw. Separate default
GridBased, Equality, other families and all variant directories. For
supported ABIs, count source candidates and distinct identities by
GA and direction for S (automatic) → T (1 if S > 1, else 2), protected
USO1 batch 1. Report the gap to serialized admission rather than
promoting names or stored GSU fields to packet evidence. Reference:
`11ac30621f5:tools/cover11/census.py:census` and
`fe2922b85f7:tools/add11/g1.py:census`. Due 01:30 PST.

**P2.** On a small disclosed, excluded set only, replay G1's analytical
path on gfx950. Publish F0, F2, F2+GA3 and zero or an explicit missing
constant/support refusal. No trained NN or borrowed fit. Verify endpoint
geometry, PCI sensitivity and repeatability. Freeze the graph edit and
all identities before live validation. No cluster experiment other than
I is authorized by this section.

```sh
export PYTHONPATH=tools:tools/demand HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=''
python3 -B -m gfx950_11.census --write --ledger
python3 -B -m gfx950_11.price --write
python3 -B -m unittest discover -s tools/gfx950_11
orchestration/bin/ptgate smoke
```

## P1. Verified CPU census — no automatic-split panel on this tree

**Decision for steering.** The premise fails *before* scheduling. No
explicit GA3 solution and no stored `GlobalSplitU=-1` in the gfx950 tree.
Even allowing L's stored-one incumbents, only **three** provisional GA2
additions remain, all in one GridBased B-gradient file. Reserve that file
for calibration, not inference. An exposed rehearsal is possible; the
specified two-primary phase-12 test is not. This is not a score of zero.

P0 accepted at 00:04 PST with separate directory counts and PCI
sensitivity. `graph/gfx950-11/census.json:files,by_directory,all` (SHA-256
`8335927c76b7…`), `tools/gfx950_11/census.py:census,inspect,index_solutions`.
Source tree `ca83e2e2074a4bd0e7dbe574fccc51f156fb10a4`, under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx950/`.
All units are unweighted, **not** deduplicated. One solution can have
many keys; a variant is not another independent kernel. K/MN and area
bins use `tools/steer8/wave2_sample.py:size_class` and
`tools/eval10/census.py:macro_class`. Range stores 499 intervals in
ExactLogic, not 499 point problems. Origami includes 192 top-level files
and 192 each in `Origami_nta4` and `Origami_ntb4`; the 576 Prediction
files have no point witness. No using Origami to supply one.

| Directory / family | Files | Solutions | ExactLogic | GA2 solutions | GA4 solutions | GA2 point +/− | ABI +/− | Editable +/− | Compatible +/− |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| gfx950/GridBased | 97 | 593 | 3,028 | 117 | 397 | 143/46 | 8/9 | 8/0 | 3/0 |
| gfx950/Equality | 35 | 8,908 | 9,526 | 69 | 8,814 | 254/2 | 84/0 | 82/0 | 0/0 |
| gfx950/Origami | 576 | 66,597 | 0 | 21 | 66,576 | 0/0 | 0/0 | 0/0 | 0/0 |
| gfx950/Range | 11 | 100 | 499 | 94 | 6 | 0/0 | 0/0 | 0/0 | 0/0 |
| gfx950_128cu/Equality | 3 | 3 | 3 | 2 | 0 | 2/0 | 2/0 | 2/0 | 0/0 |
| gfx950_id75a3/Equality | 38 | 8,679 | 9,280 | 55 | 8,601 | 95/2 | 89/0 | 87/0 | 0/0 |
| gfx950_id75a8/Equality | 3 | 609 | 609 | 0 | 609 | 0/0 | 0/0 | 0/0 | 0/0 |
| Total | 763 | 85,489 | 22,945 | 358 | 85,003 | 494/50 | 183/9 | 179/0 | **3/0** |

**GA3 +/− = 0/0 at every step in every directory.** The balance is 86
null accumulations and 42 unbound custom entries, not inferred from names.
`projects/hipblaslt/tensilelite/tensilelite/` (TL) `Contractions.py:1074`
maps MultipleBuffer to 2, MultipleBufferSingleKernel to 3 and
PartialsBuffer to **4**, not 3. Of 22,446 point rows across directories,
21,758 reference GA4. No converting them into GA2/3 or looking up
experimental kernels. Eight legacy lists use `tools/cover11/census.py:sections`;
file defaults matter (`TL/LibraryIO.py:551`, `TL/ExecutionPolicy.py:145`).
The custom rows have no bound macro, so occupy an explicit `custom-unbound`
bin. `+` denotes stored 1 → 2; `−` stored >1 → 1 **before** filtering.
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1815` returns
the stored value unless it is −1. A host override of zero is not proof
of adaptive splitting. Stored histogram: 85,005 zeros, 416 ones, 21 twos,
one four, four sixes, 42 unbound. Under G1's strict auto-only rule
(`notes/codex-add11.md:A19`), no GA or direction has supply.

**Frozen ABI only.** `census.json:files.*.abi` is the complete path list;
`tools/gfx950_11/census.py:interface` calls `tools/eval10/census.py:reason`
and `tools/cover11/releases.py:classify,secondary`. X3f requires ordinary
native Float GridBased, not gradient/E or Equality (`722786eb0ce:tools/xcov11/inventory.py:types`);
OCP `f8` is not FNUZ `f8n` or X4t (`08f1a4d15bf:tools/tcov11/releases.py:explicit`).
None of those extensions add files. Do not change the MI or clear cache
hints to pass the schedule gate. ABI positives, files/entries/keys:

| Directory | ABI | Files | Entries | Keys |
|---|---|---:|---:|---:|
| GridBased | X2i int8→int32 | 4 | 23 | 24 |
| GridBased | X2g BF16 B-gradient | 1 | 6 | 6 |
| Equality | L | 15 | 5,411 | 5,746 |
| id75a3 Equality | L | 16 | 5,477 | 5,888 |
| 128cu Equality | L | 3 | 3 | 3 |
| id75a8 Equality | L | 2 | 532 | 532 |

`census.json:by_first_reason,screened`: 41 files, 11,452 solutions,
12,199 keys, 244 strata. Besides Prediction and Range, first refusals
(files/keys): not strided dense 16/23, sparse or swizzled 8/42, operand
or output 60/7,125, converted MFMA 6/872, non-XF32 math 20/2,077,
scale/aux/amax/gradient 21/77 and different epilogue 4/31. These are
ordered reasons, not independent interventions.

**Schedule screen.** `tools/gfx950_11/census.py:split_screen,shape_refusal`
uses L's stored values, WGM, matrix and zero-hint gates and X2's
specific signatures (`tools/perfwave9/panel.py:supported`,
`tools/eval10/library.py:schedule,candidate`, `tools/cover11/inventory.py:schedule`).
Apply G1's nondegenerate batch-one restriction, canonical D,C,A,B
leading dimensions (`TL/SolutionStructs/Problem.py:ExactList.convertLeadingDims`)
and no local split. Of 192 ABI-bound GA2 point rows, four disable user
GSU and nine are fixed splits outside L. Of 179 left, first cut:
23 batch/degenerate, 15 exact pattern or K, 26 address/workspace,
32 local split, 27 schedule, three workgroup and 50 matrix. The 50 are
not evidence that gfx950 cannot execute 16×16×32; this is the frozen
screen, not hardware support (`shared/origami/include/origami/hardware.hpp:503`).
Occupancy, predicate, packet width, alias closure and body checks are
**not** certified from YAML. Three are an upper bound, not launches.

`graph/gfx950-11/reserved.json:identities` withholds all six keys and
UIDs of `gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_BBS_BH_Bias_BiasSrcB_SAV_UserArgs.yaml`
(SHA-256 `7bb03c3ab330…`); only indices 3, 1, 0 are calibration candidates
(128², 127², 129², K=128). Their common file has one discarded singleton
axis and two fixed splits. No other file selected. No held-out launch.

## I. Measured inventory; no timing admission

One `fb25a9d6483` inventory job exited 0. P0 transfer, then
`python3 -B -m gfx950_11.receipt --write --ledger`. Receipt
`graph/gfx950-11/inventory.json:binding` (SHA-256 `e8562649b51d…`),
`tools/gfx950_11/inventory.py:observe`, `tools/gfx950_11/receipt.py:identity`:
one idle AMD Instinct MI355X, gfx950, 256 CU, SPX/NPS1, **1,400 W**,
94 MHz idle sclk, 2,000 MHz mclk, 2,400 MHz reported max. ROCm 7.2.0,
HIP runtime/driver 70226015, SMI driver 6.16.13. `rocprofv3 --version`
reported 1.1.0; this is not counter collection. HIP and SMI agreed on
one bus; PCI sysfs **0x75a3** = agent chip 30115. SHA-256 node/bus and
HIP library digests in the receipt. SMI reported **board SKU N/A**.
Product identification is not a board SKU: Q1 refuses timing, even
with a matching opaque binding. No A/A or noise measurement.

Do not confuse the logic override with the memory row. `0x75a3` falls
back to `0x75a0` in `projects/hipblaslt/tensilelite/include/Tensile/AMDGPUPredicates.hpp:ChipIdRegistry::chipIdFallbacks`;
Origami independently selects **id75a0** for 0x75a3; only low 16 bits
0x75a8 switch rows (`shared/origami/include/origami/hardware.hpp:264,1226`).
One allocation, not a claim about the entire partition.

## P3. Masked build contract (accepted 00:16 PST, no GPU dispatch)

**Claim.** Can the checked-out stack serialize the only positive file,
including a real GA2 helper and exact S/T packets, on a **masked** Slurm
compute allocation? Needed to bind P2 with the current UID, occupancy,
ELF and packet bytes rather than a hypothetical YAML launch. Use the
six-entry file in `reserved.json` only, keep each control's source choice,
no library edits. Request an ack for this dependency before final P2
prices. Stage sources, build requirements and Q1-compatible tooling only;
ROCm 7.2 on compute, private dependencies there. No workstation build.

```sh
# PT_SLURM_HOST as I. From polymorphic-tensile, pushed scripts only.
bash tools/gfx950_11/stage.sh
bash tools/gfx950_11/job.sh submit build-01
bash tools/gfx950_11/job.sh status build-01
bash tools/gfx950_11/job.sh fetch build-01
```

`build-01` runs `bash ../../bundle/build.sh` under `HIP_VISIBLE_DEVICES=-1`,
empty `ROCR_VISIBLE_DEVICES`, single node/task, ≤16 CPUs, ≤10 minutes.
Scope `--architecture=gfx950 --logic-filter=gfx950/gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_BBS_BH_Bias_BiasSrcB_SAV_UserArgs`.
The `.yaml` suffix is appended by the generator, not part of the filter
(`TL/create_library/run.py:1911`, `projects/hipblaslt/tensilelite/cmake/hipblaslt_codegen.cmake:258,283`).
Reuse `tools/cover11/prepare.sh:abi2g` with the device identity ported,
not a timing harness. Request incremental masked continuations of the
same command as `build-02`, etc., **only** after the prior job exits and
its outcome is inspected. At most one pending. Done: hashed SDK, source,
host library, table, code objects, CPU pack/probe and exposed packets,
or documented blocker. No correctness job without a subsequent ack.

**P3 log.** `build-01` at `3f04c5dfa76` was rejected at submission:
the allowed partition requires a GPU resource. No job ID or allocation.
Use the minimum one resource as for I, with **both masks still set**,
one task, 16 CPUs, no HIP device query or dispatch. `build-02` and
inspected continuations run the same `bash ../../bundle/build.sh`.
Archive and wheels staged; no compiler or build directory on the workstation.
`build-02` configured the host and started compilation; canonical wheel
failed because the private environment lacked `pip`. `build-03` adds
the wheel toolchain (`projects/hipblaslt/tensilelite/scripts/build_release_wheel.py:70–81`,
`projects/hipblaslt/tensilelite/pyproject.toml:147–150`), not a prebuilt
generator. Same source, logic, mask, command and limits.

**P3 CPU result.** `build-03`, script pin `0adab303ff4`, stack
`18690473d08`, exit 0. `python3 -B -m gfx950_11.release build-03 --write --ledger`.
`graph/gfx950-11/build.json` (`066d37f8ffe5…`) binds source archive,
dependency manifest, software versions, host libraries, packer/probe,
tables, code and packets by hash. Host `74612f998dac…`, TensileLite
`d4ee1586da09…`, HIP `3e75825df52d…`. `tools/gfx950_11/release.py:table,bind,helpers`
matches both UID maps to the six YAML picks and ELF bodies, then
`tools/cover11/wire.py:identity,validate` checks every packet, including
the B-gradient helper. Only the default high XCC group in the expected
traversal changes (304 → 256; `tools/detaxis/packet.py:26–29`, CS:2084–2112).
`graph/gfx950-11/exposed.json:identities` excludes all six UIDs and their
aliases. `graph/gfx950-11/packets.json:packets` (`f5dce5021f44…`), two
identical serialization passes, **not** GPU execution:

| Control | M=N | S groups | T main + post groups | Workspace bytes S → T |
|---|---:|---:|---:|---:|
| p5-3 | 128 | 16 | 32 + 16 | 0 → 132,096 |
| p5-1 | 127 | 16 | 32 + 64 | 0 → 132,088 |
| p5-0 | 129 | 25 | 50 + 66 | 0 → 205,832 |

USO1, S=1 and T=2 throughout. T workspace includes `8*N` for the B
gradient (CS:6125–6148); it is not just the element count of D. The
probe executable was **built, not run in P3**. See P4 for the separately
approved live gate and P5.2 for subsequent timings. No timings in P3.

## P1b. Priority change acknowledged 00:16 PST; masked GA4 probe request

**Source result.** In the following, CS = `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp`.
The stored zero is **not** auto-GSU. `TL/SolutionStructs/Solution.py:3305–3306`
sets it and disables user GSU. CS:1815–1823,5381–5383 returns zero,
CS:5894–5900 rejects an override. The *other* split is real:
CS:5425–5469,6776–6805 resolves the Stream-K decomposition and grid;
CS:2419–2441 replaces the ordinary launch grid. Under GA4 the final
reduction determines whether a conversion kernel follows the main
(CS:5478–5493,5534–5551). Further source gates and billing below.

**Claim for steering.** Can a masked CPU `solve` of a generated
StreamK/Hybrid incumbent show GSU zero **and** problem-specific packed
splits? Add exactly one file in a separate filter, no search:
`gfx950/gfx950/GridBased/gfx950_Cijk_Ailk_Bjlk_I8II_BH_UserArgs.yaml`
(SHA-256 `9617df746caf…`, int8→int32 NT, reserve the whole 50-entry,
343-key file). Take its first and last K for M=N=128, batch 1
(`ExactLogic` rows 1 and 7: K=128 index 37, K=8192 index 49). These
are **two different** incumbents, never paired with one another. Each
uses 64² tiles, hence four tiles, with respectively one and 32 K steps.
For each, keep UID, code object, USO1 and GSU request zero. Compare
default static, ample workspace vs zero workspace (CS:6843–6852 fallback),
and explicit dynamic with ample workspace as a separate assignment check.
Report packed geometry, workspace and actual launch count, including
any refusals. Not a timing, alternate-kernel comparison or registration.

```sh
# After the earlier job exits; same limits as P3 and same private login.
bash tools/gfx950_11/stage.sh ga4
bash tools/gfx950_11/job.sh submit ga4-01
bash tools/gfx950_11/job.sh status ga4-01
bash tools/gfx950_11/job.sh fetch ga4-01
```

Request ack for this **masked** second filter and probe, with the same
inspection-before-continuation rule for `ga4-02` etc. No live GPU call,
no profile, correctness dispatch or timing in this contract. No timing
at this stage per 00:16 PST (superseded for P5 only at 01:23 PST).
P1 checkpoint: 5 unit tests and
`orchestration/bin/ptgate smoke` passed (37 suites, 1,055 tests).

### P1b.1 Verified policy and split semantics

`python3 -B -m gfx950_11.ga4 --write --ledger` with P0 environment.
`graph/gfx950-11/ga4.json:by_directory,point_files` (SHA-256
`de382f1c03ea…`), `tools/gfx950_11/ga4.py:classify,geometry` normalize
each PartialsBuffer solution with its own file defaults. **All 85,003
are Stream-K, GSU=0, SupportUserGSU=false, StreamKAtomic=0**; 72,716
Hybrid and 12,287 StaticGrid. Hybrid is not evidence of a work queue,
much less stealing: `WorkQueueStealing` is 0 on 85,002 and absent on one.
Do not collapse the SKU overrides. The 128cu directory has no GA4.

| Family | Hybrid / static entries | Hybrid / static point rows | Small-grid tree / parallel geometry | Of these, frozen problem ABI |
|---|---:|---:|---:|---:|
| GridBased | 397 / 0 | 2,744 / 0 | 309 / 14 | 0 / 0 |
| Equality | 7,126 / 1,688 | 7,473 / 1,772 | 944 / 1,207 | 713 / 804 |
| Origami incl. nested | 58,230 / 8,346 | — | — | — |
| Range | 6 / 0 | — | — | — |
| id75a3 Equality | 6,364 / 2,237 | 6,837 / 2,323 | 1,150 / 1,163 | 863 / 715 |
| id75a8 Equality | 593 / 16 | 593 / 16 | 310 / 148 | 252 / 142 |

These are **raw strata**, not admission or a forecast. Define
`L=ceil(M/MT0) ceil(N/MT1)` for batch one and `I=ceil(K/DepthU)`.
The last two columns count M,N,K>1, L≤128, I≥16; parallel *region*
if L≤64 and I≥64. This is the ordinary 256-CU geometry before
workspace, USO, predicate or duplicate cuts; not the special W4A16
path. The eight GridBased files are plain integer ABIs, not X2i's
activation/alpha-vector contract (`tools/cover11/releases.py:39–55`);
`ga4-reserved.json` is a new exposed CPU diagnostic, not a loosening
of L. Equality is the obvious *source* for a future GA4 panel.

**Host path, verified in code.** Below, SK =
`projects/hipblaslt/tensilelite/src/StreamK.cpp`, OS =
`shared/origami/src/origami/streamk.cpp`, GE =
`shared/origami/src/origami/gemm_extensions.cpp`. Non-grouped,
generated, non-clustered, no debug overrides; fixed incumbent only.

1. The main's GSU bits take the zero, not the number of parts
   (CS:2006,2036–2046,2144–2147). `getSKReduction` and
   `getPersistentGridImpl` are independent of auto-GSU. `persistentDynamicGrid=6`
   is the **grid algorithm** `k_split_aware`, not dynamic assignment
   (`projects/hipblaslt/tensilelite/include/Tensile/AMDGPU.hpp:275–282`,
   `shared/origami/include/origami/types.hpp:168`). For Hybrid, with
   SM target zero, OFF is static, ON requests a dynamic queue, AUTO
   invokes the mode heuristic; OFF + positive target can also invoke
   it (CS:6341–6438; `projects/hipblaslt/library/include/hipblaslt/hipblaslt.h:406–408,441`;
   OS:573–609). StaticGrid has no such switch. The stock host's calls
   to Origami resolve the **given** kernel's execution, not an external
   selection, ranking or timing policy in this study.
2. `getSKReduction` passes problem M,N,K,batch, SM target, macro tile,
   DepthU and analytical hardware (CS:6261–6338). OS:153–171 nominates
   parallel for I≥64 and L≤CU/4, otherwise tree. `selectStaticGrid`
   also sees types, transpose, occupancy, CU cap, reduction, workspace
   and bytes per element (CS:7520–7618). OS:444–532,535–569 underfills
   by splitting short grids: parallel up to `min(CU/L,I/8)` floored,
   tree first fitting factor in `(16,12,8,6,4,3,2,1)` at ≥8 iterations
   per worker (`shared/origami/include/origami/streamk.hpp:112`). Long
   grids use a different fractional-tiles rule. Workspace can already
   collapse the grid at OS:525, **before** the CS:6848 fallback.
3. Strict USO1 is not guaranteed by GA4 alone. CS:6960–7088 rejects
   e.g. packed indices and unaudited MX layouts. CS:7783–7859 and
   OS:758–807 snap static launches to whole tiles or an equal integer
   factor respecting K work, per-tile extras, flags and workspace;
   parallel below two parts demotes to tree. CS:5511–5518,7258–7412
   checks the final launch including synchronizer and row uniformity.
   Read the packed slots (CS:991–1061; SK:27–60,85–114), **not** a
   symbol, raw grid request, or `skTiles` as a universal split. Static
   parallel packs `grid/L` there; static tree packs the SK region size.
   `skTiles=L` can still be one part (OS:616–644).
4. Dynamic takes `streamKDynamicDecomposition` (CS:8047–8125) and
   `Dynamic::computeSplit` (SK:304–405): capability bits, resident
   limit, K granularity, uneven support, static candidate, workspace
   and flag capacity determine all-split vs all-whole under USO.
   Logical items = `L - splitTiles + splitTiles*split`; resident grid
   may be smaller. Whole tiles can still have a non-one `SKSplit`
   field (SK:348–349). Dynamic parallel is separately capability-gated.

### P1b.2 Verified reduction and billable edit

**PartialsBuffer is a family, not a launch count.** Let
`P=MT0*MT1*workspaceSizePerElemC`; plain dense batch one without aux.
`requiredWorkspaceSize` CS:5947–6062,6093–6163, `resolveStreamKSettings`
CS:6806–6863, `partialTileSize` CS:8036–8044, OS:758–769, and
`projects/hipblaslt/tensilelite/include/Tensile/StreamK.hpp:239–242`:

| Resolved case | Partial workspace | GEMM and reduction launches |
|---|---|---|
| Whole tiles | 0 | main only |
| Static straddling tree | `P*grid` | main with flag-mediated inline fixup |
| Static parallel | `P*grid` for integer factor >1 | main plus output conversion (PostGSU) |
| Dynamic arrival or parallel | `P*splitTiles*split`, not `P*residentGrid` | main including arrival fixup, or main plus conversion if parallel |

`tree` is the **host enum**. `TL/Components/StreamK.py:1468–1475,1617–1708`
emits a tree or linear fixup; `StreamKFixupTreeReduction=0` on 85,001
entries, 1 on two, so do **not** assume logarithmic fixup for all.
Dynamic arrival and parallel: `TL/Components/StreamK.py:1248–1275,2785–2921,4980`,
`TL/ExecutionPolicy.py:117–140`. The helper gets the actual part count
(CS:635–643,4478–4490,4564–4576), not the main's GSU=0. Static parallel
packs null flags; the queue still needs a counter prefix in the separate
flag region, not the partial buffer (CS:628–633,897,6833–6842,7290–7300;
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:6442–6500`).
Table counts GEMM/fixup only, not setup operations or auxiliary outputs.

**Proposed graph edit, not a product patch.** On a pinned UID with
ordinary static assignment, change only the **available workspace**
from ample to zero. The host writes different launch arguments, not a
different main. `tensile_host.cpp:7796–7798` propagates the supplied
budget before the requirement check. Require both packets and a
confirmed `p>1 → 1`, unchanged main body, USO, tile and assignment;
require inline tree if **all** code and launch identities must persist.
Parallel removal also drops the helper and is a separate stratum.
Reverse `0 → ample` is *restoring* the native split, **not** forcing
two on a native nonsplit. An ample-workspace native nonsplit has no
general public `1 → 2` control here. ON changes assignment; it is not
a substitute. Do not force a debug grid, choose a different solution
or use positive GSU. A true symmetric 1↔2 policy would need a new host
decomposition control and matching query/packing/USO checks.

**Analytical coverage.** GE:382–476,552–589 `estimate_with_mechanisms`
can price a *resolved static*, granularity-one whole/tree or parallel
pair with `stream_k`, `fixup`, explicit final grid and reduction, input
`parts=1` (the model derives the static split), accurate region/DP
state and USO/per-tile capability. `tools/graph_origami/extensions.py:30–52`
labels it `static_region_model`. Do not feed the parallel wire's factor
as the SK region. This is an F0 model, not a calibrated linear-vs-tree
barrier or separate launch/refill clock. Dynamic parallel is explicitly
rejected (GE:399–402); dynamic tree is an arrival proxy, not a measured
gfx950 queue tariff. GE:479–501 refuses pressure clocks for this device
and for Stream-K. Unresolved fields or unsupported ABI → abstain.

**Pre-probe predictions, not measurements.** For the two exposed
rows only, under stock static USO1 and no CU hint: I=1 should give
`grid 4→4, p 1→1, bytes 0→0` (null edit, predicted delta 0);
I=32 gives `grid 16→4, p 4→1, bytes 262144→0`, both tree, one main
each (`P=16384`, OS:513–525). Fewer workers versus less fixup is not
a signed price: bind serialized fields first. See
`graph/edits/codex-gfx950-11-ga4.json`. No GPU outcome was read.

**P1b contract update (00:33 PST).** Steering accepted the source result
and approved the `ga4-01` packet probe and inspected continuations on
the same masked compute contract as `build-03`. Reservation pushed in
`945f7980906`. `tools/gfx950_11/sk.cpp:main` uses a default-constructed
`HipAMDGPU` (deviceId −1) and the explicit `get_hardware_for_arch` path
(`projects/hipblaslt/tensilelite/include/Tensile/hip/HipHardware.hpp:43–57`,
`shared/origami/src/origami/hardware.cpp:194–220`), not device discovery.
One file, six CPU solves; no probing a live device. P6 now targets
GA4 native split removals on Equality, not the empty auto-GSU design.

### P1b.3 Observed CPU packets: both static predictions matched

`ga4-01` at `aeecd2db39c`, exit 0. `python3 -B -m gfx950_11.sk_packets ga4-01 --write --ledger`.
`graph/gfx950-11/ga4-build.json` (`2a36f23b43d0…`): same TensileLite
host `d4ee1586da09…` as `build-03`, no GPU probe built for this filter.
`graph/gfx950-11/ga4-exposed.json:identities` excludes **all** 50 UIDs,
50 distinct ELF bodies and 343 keys, not merely the two witnesses.
`tools/gfx950_11/sk_packets.py:crosswalk,check_words,decode` checks
the GridBased table and both mappings, every byte of each main and
the pre-probe static closures at `945f7980906`. `solve` ran twice with
identical synthetic pointers and byte-identical results. This verifies
host serialization and strict USO/queue support gates, **not** a live
predicate pass, numerical gate or timing. No held-out panel or dispatch.

All six `graph/gfx950-11/ga4-packets.json:packets` entries (SHA-256
`7546083cff06…`) have zero GSU word, one 256-thread main, `tree`, no
helper, no refusal. USO1 throughout. Ample = 256 MiB available. Static
slots at byte 72: `(I, magic, shift|USO, iters/WG, grid, region)`;
dynamic: `(I, items, SKTiles|mode, split, iters/WI, grid)`. These are
the **raw** six u32 words in order, then the decoded geometry.

| Separate incumbent | Arm | Slots | Grid | Parts | Required bytes |
|---|---|---|---:|---:|---:|
| 37, K=128 | static ample | `1 0 0xa0000000 1 4 4` | 4 | 1 | 0 |
| 37, K=128 | static zero | `1 0 0xa0000000 1 4 4` | 4 | 1 | 0 |
| 37, K=128 | dynamic ample | `1 4 0x40000000 1 1 4` | 4 | 1 | 0 |
| 49, K=8192 | static ample | `32 134217728 0x20000000 8 16 4` | 16 | 4 | 262,144 |
| 49, K=8192 | static zero | `32 134217728 0x20000000 32 4 4` | 4 | 1 | 0 |
| 49, K=8192 | dynamic ample | `32 16 0x40000004 4 8 16` | 16 | 4 | 262,144 |

Index 37 is a **null schedule edit** (the unused workspace pointer
changes). Index 49 is a **real 4→1 removal**, preserving its own body,
UID, instruction and one-main topology. Within each UID the packed
static grid, parts, bytes and launch counts match P1b.2 exactly. The
two UIDs are never compared; dynamic is only a mode-bit control.

## P4. One untimed GA2 correctness gate (accepted 00:53 PST)

**Claim and stop rule.** After P2 prices, `ptq freeze` and push, can
the actual S and T packets of **p5-3 only** (128², K=128, BF16 B-gradient)
bind and pass the existing cover11 bitwise gate? One ≤3-minute Slurm
allocation, one task, one MI355X, no other pending job. Request approval
for correctness only with inventory's null board SKU, **not** a timing
exception. Require the exact inventory node+bus hashes, idle check,
HIP, product, PCI ID, CU, cap, mode and build hashes before dispatch;
on mismatch or failed gate report the refusal, no replacement or retry.
Use `gpu-lock.sh`, `tools/cover11/wire.py:command`, existing `build-03`
`probe gate` (SHA-256 `c1a035cae344…`) with **empty** timing-pair list;
use its explicit-by-index transport tags Q=S and W=T (generated
`probe.cpp:394–435,581–598`, `tools/cover11/prepare.sh:abi2g`), not
heuristics. Q/W here name input channels only: neither launch is a
queue. No other case, profiler, measurement mode, performance statistics
or held-out job. If not approved, no dispatch.

```sh
orchestration/bin/ptq check-frozen graph/gfx950-11/prices.json
bash tools/gfx950_11/gate.sh submit
bash tools/gfx950_11/gate.sh status
bash tools/gfx950_11/gate.sh fetch
```

**Authorization boundary.** P2 prices and registry pushed at `71b1e752ed3`.
P4 accepted as written at 00:53 PST. `tools/gfx950_11/gate.py:control`
projects only `graph/gfx950-11/exposed.json:identities[logic_index=3]`
(UID `0uR2gHHPYbYF`, body `aed876468086…`, symbol `8a82fded390e…`,
problem `gfx950|128|128|128|1` already excluded). One line of gated
input SHA-256 `52082d3d9c87…`, no timing pairs. `gate.sh:submit` pins the
inventory node in private state, exclusive single-use submission directory;
`gate.py:compute,verify_objects,match` verify the command, full release,
loaded library targets, inventory and live opaque binding inside the lock.
`python3 -B -m gfx950_11.gate receipt --write --ledger` audits with
`tools/perfwave9/trace.py:validate` after fetch. No retry or substitution.

**Measured correctness, not performance.** One allocation at `36d02387c60`
on December 18, 2026 PST, exit 0, no second attempt. The idle, opaque
node, bus, HIP, device and library checks passed; board SKU still null.
`graph/gfx950-11/gate.json:binding,exposure,gates` (`6e44870523e1…`),
`graph/gfx950-11/gate.txt:1–10` bind both arms by index 3; lines 11–14
match the normalized CPU packet hashes including the 16-group helper;
lines 12–21 pass all eight arm × pattern gates. Lines 22–24: eight S
mains, eight T mains and eight T conversions. No `PAIR` or `SLOT`.
Replay the pushed receipt without Slurm: `python3 -B -m unittest
gfx950_11.test_gate` (P0 environment).

`build-03/probe.cpp:150–195,257–306,323–341,448–484` (source SHA-256
`1203598b8930…`, `tools/cover11/prepare.sh:abi2g`) checks the launch
before forwarding, then finiteness, exact-pattern reference, bitwise
D row and column equality for repeated inputs, B-gradient exact and
repeated-column checks, and **within-arm** bitwise replay over two
poison initializations, including GENERAL. Equal logged checksums are
**not** proof of bitwise identity *between* S and T for arbitrary inputs.
No claim for GA4 numerics follows from this GA2 control. A/A floor,
latency, clock under load and empirical performance delta: **unmeasured
in P4**. See P5.2 for the subsequent exposed timing, not loaded clocks.

## P2. Frozen analytical prices on disclosed controls only

**Model predictions, not measured deltas.** `graph/gfx950-11/prices.json:rows`
(`99098cee97ea…`) and `graph/edits/codex-gfx950-11-price.json`. Positive
means slower; Δcycles = after − before, % = 100 × Δcycles / before.
Zero predicts 0% in every cell. Counterfactual id75a8 changes **only**
the low PCI ID input, not the device, CU count, clock, packet, SKU
library or kernel. Shift = alternate minus attested percentage points.

| Exposed control | Edit | id75a0 Δcycles | id75a0 % | id75a8 % | Shift pp |
|---|---|---:|---:|---:|---:|
| p5-3 | protected GA2 1→2 | +2747.57 | +22.22 | +16.99 | −5.23 |
| p5-1 | protected GA2 1→2 | +2910.04 | +24.24 | +20.50 | −3.74 |
| p5-0 | protected GA2 1→2 | +2536.96 | +19.92 | +17.89 | −2.03 |
| ga4-37 | static workspace cut 1→1 | 0.00 | 0.00 | 0.00 | 0.00 |
| ga4-49 | static workspace cut 4→1 | +33881.52 | +76.31 | +114.04 | +37.73 |

`tools/gfx950_11/price.py:ga2,ga4,f0,compare` uses G1's pinned
`aae621c0749` analytical binding (`tools/add11/g1_price.py:endpoint`,
`tools/graph_origami/backend.py:binding,arguments,native`, `gsu.py:PRODUCT`).
Mask HIP, ROCR and the WSL device, require the manifest and source trees,
then `compute_total_latency` and the native `fixup` switch, no demand,
pressure, learned weights, chooser or substitution. Hold the supplied
256 MiB budget fixed on both GA2 arms. `perfwave9/forecast.py:graph_input`
checks the graph closure against the packed launch. **Raw stock alone
is flat on all three GA2 additions:** its T grid stays at S. F0 is the
*resolved* G1 bill (GE:451–476), including a model of native post work,
not a claim to model B-gradient side traffic. Compare p5-3's T allocation
132,096 B with modeled partial read + write traffic 262,144 B.

The GA4 adapter consumes the actual slots, `GSU=0`, effective static
assignment, region, reduction, per-tile capability and endpoint-specific
budget. It passes the packet closure to the same backend directly:
`tools/graph_origami/backend.py:bind` otherwise requires positive GSU.
No relabeling as split-K. `ga4-49` goes from 12 modeled peer reads + 12
writes (393,216 B) to none while losing K parallelism. That is a F0
prediction, **not** evidence of a slowdown. Dynamic excluded. The five
observations here are paired *within UID*; no comparisons between UIDs.

**Unsupported methods are null, not zero.** No gfx950 pressure curve
from an independent calibration in this stack (`GE:479–501` requires
gfx942/304 CU; `tools/graph_origami/gsu.py:PROFILE,REGIME`). Thus **Fp
unavailable**. F2 would require eligible clock and service profiles
(`tools/busyrate9/reduction.py:profiles,inputs,price`); even X2g's
`different_helper` projection ties it to **Fp**, not F0
(`tools/cover11/gradient.py:project,prices`). F2+GA3 additionally requires
a refill tariff (`tools/ga3_10/frontier.py:17–38,87–97` uses 304 CU,
2100 cycles/µs and a measured MI300X calibration). Neither a peak clock
nor id75a8 bandwidth is such a tariff. No extrapolation or fit.

```sh
# --write --ledger only on first creation; replay is byte-exact.
bash tools/gfx950_11/cpu.sh price
bash tools/gfx950_11/cpu.sh test
orchestration/bin/ptq freeze graph/gfx950-11/prices.json
# Commit and push prices, edit and registry, then:
orchestration/bin/ptq check-frozen graph/gfx950-11/prices.json
```

## P6. Source screen contract (CPU, before inspecting the output)

**Claim.** Can ordinary id75a3 Equality keys resolve a native static
split after USO, capability and address constraints? Count **tree and
parallel separately**, id75a3 first, no pooling variants. Report
source-modeled eligibility, refusals and deduplication, not release or
packet admission. No prices on prospective panel rows, no draws,
seeds or outcomes. `python3 -B -m gfx950_11.supply --write --ledger`
with P0 environment. Account for the two whole-file exclusions.

### P6.1 Strict transport screen (CPU, no draw)

`graph/gfx950-11/supply.json:by_directory` (`2a0f70cea6d5…`),
`tools/gfx950_11/supply.py:split,obstacle,guard,simple,describe`. Keep
the P1b.1 ordinary static path, regenerated kernels with universal args
**and a writable stagger field**. Assume OFF, zero SM target, no debug
overrides, 256 CU, full synchronizer and 256 MiB available → zero. L is
the problem ABI, not the gfx942 schedule contract. Recompute tile count
and K steps as in `projects/hipblaslt/tensilelite/src/ContractionProblem.cpp:830–861,927–937`;
no MX, K granule one (`projects/hipblaslt/tensilelite/include/Tensile/ContractionSolution.hpp:1202`).
For eligible non-clustered, generated static or Hybrid kernels, the
per-tile capability is re-derived, not a YAML default
(`TL/SolutionStructs/Solution.py:595–604,3283–3292`). Require the actual
bit and row-uniform proof on release. OS:646–678,732–735,758–807 and
CS:7783–7852,7904–7917 include flag and division bounds
(`shared/origami/include/origami/streamk.hpp:112,116`,
`projects/hipblaslt/tensilelite/include/Tensile/StreamK.hpp:786–803`).
Only p>1 is screened; this is not a full-grid model for long problems.

| L Equality | GA4 keys | Small grid | Model p>1 tree / parallel | After exposure | Guarded | Simple |
|---|---:|---:|---:|---:|---:|---:|
| id75a3 | 5,797 | 1,578 | 758 / 466 | 749 / 457 | 321 / 149 | 17 / 25 |
| default | 5,660 | 1,517 | 599 / 440 | 588 / 432 | 218 / 146 | 9 / 24 |
| id75a8 | 532 | 394 | 1 / 0 | 1 / 0 | 0 / 0 | 0 / 0 |

**These are conservative subsets, not the runtime limits.** Guarded
requires even K ≤65,536, 640 MiB estimated allocations, 128 MiB logical
partials, input-address bound, no local split or adaptive schedule,
explicit compatible traversal and 128/256 threads
(`tools/eval10/strata.py:24–26,60–78`, `tools/perfwave9/panel_c.py:LIMITS`).
Simple additionally requires FP16/BF16, MI 16×16×32 or 32×32×16,
no subtile/alternate fixup, p≤8 and zero A/B hints
(`shared/origami/include/origami/hardware.hpp:519–529`). Among id75a3
simple rows, only 17/22 are singleton in both UID and problem across
the two strata and they come from just 3/6 files. Do not pool defaults
or 75a8 (same geometry for comparison, not attested on 75a8).

**P6.2 refinement, before the expanded count.** `missing_control_word`
above includes 354 id75a3 keys lacking `SupportCustomStaggerU`. This is
*not* a USO failure. Generated kernels with this flag off leave the
field at zero; others get the USO clamp (CS:1769–1774,2149–2168,7431–7453).
Retain universal args, reject handwritten kernels, include both zero
paths and keep the actual A/B hints: the F0 adapter carries them
(`tools/graph_origami/backend.py:cache_hint,arguments`). Count the
otherwise-simple, hint-inclusive frame with a per-file cap **before**
any release draw. Same CPU-only contract: `python3 -B -m gfx950_11.supply
--native --write --ledger --materialize`. No change to P1 or to prices.

### P6.2 Native source envelope (use this frame, not P6.1)

`graph/gfx950-11/native.json:by_directory` (`5ae45c272493…`),
`tools/gfx950_11/supply.py:inspect,screen,describe`. Reproduce with
`python3 -B -m gfx950_11.supply --native --materialize` (P0 environment).
`~/pt-data/codex-gfx950-11/supply/native.jsonl` contains **guarded**
source rows, not a panel. Match `candidates_sha256`, then restrict by
directory and `frame=true`. Same hardware geometry throughout; do not
combine PCI variants. No other device, release or price is assumed.

**Reproducible pre-draw input.** The same command now also writes
`supply/source-frame.jsonl` under the session data directory
(`tools/gfx950_11/supply.py:population`, SHA-256
`70e7b8ec5492474153c2b468d222b5733cb77d2b4ffa78a9b48c05535e5cf49e`).
These are all 428 id75a3 joint singletons before any draw, 428 distinct
numeric UIDs and problems over nine files. Each row includes the exact
source digest, suffix-free one-file `logic_filter` for the `asm_full`
root (`TL/create_library/run.py:1910–1922`), logic index and static
model inputs. Do **not** use the YAML index as a runtime index. Split
the 301 Hybrid + 5 StaticGrid tree and 99 + 23 parallel rows by
actual packet assignment; a Hybrid label alone is not an admission.
Sorted file counts: tree 1,6,7,11,22,25,234 and parallel 3,3,3,8,8,17,30,50.
The 12/file cap therefore leaves at most 13 spare cases per stratum
over the target. Losing two high-supply files can make 48 impossible.

| L Equality | Modeled native p>1 tree / parallel | After P5a UID and problem cuts | Guarded | Frame | Singleton both | Cap 12/file/stratum |
|---|---:|---:|---:|---:|---:|---:|
| **id75a3** | **863 / 715** | **852 / 690** | **334 / 190** | **325 / 143** | **306 / 122** | **61 / 61** |
| default | 713 / 804 | 697 / 775 | 244 / 203 | 231 / 141 | 214 / 121 | 55 / 62 |
| id75a8 | 252 / 142 | 252 / 142 | 78 / 27 | 78 / 23 | 78 / 23 | 24 / 21 |

**Cuts, id75a3.** 5,797 GA4 keys −351 batch/degenerate −3,868 outside
the small-grid region. All remaining 1,578 pass the modeled static USO
and budget test under the regenerated capabilities. Subtract 11/25
exposed; first further refusals tree/parallel are K 3/185, allocation
35/39, local split 315/41, adaptive 58/132, mapping 98/101 and workgroup
9/2. The frame excludes a further 9/31 non-half and 0/16 p>8; **no**
hint rewrite. Of its 325/143 rows, 322/135 unique UIDs and 320/138
unique problems. Count multiplicity in the whole frame across *both*
reductions; retain only multiplicity one in **both** UID and problem.
Of the resulting 306/122, 11/34 have a non-writable zero, 20/25 have
both A/B hints zero, 262/92 divide K steps evenly. Tree p=2/3/4/6:
126/122/57/1; parallel p=4/5/6/7/8: 55/4/26/1/36. The largest files
hold 234 of 306 and 50 of 122. The last column is the sum of capped
file sizes over 7/8 files, **not** 122 certified kernels. An available
workspace budget is not the measured workspace traffic.

**Protected-dtype breakdown requested at 01:02 PST.** Join
`ga4.json:point_files` to `native.json:by_directory.gfx950_id75a3.files`
and `frame.{tree,parallel}.{files,singleton_files}` by source path.
Counts are GA4 only, exact *keys*, L ABI. Tree/parallel ordering
throughout. Mixed output types are separate. The comparison to K0
does **not** rely on transferring a Double or complex ABI.

| id75a3 Equality A/B → D | Keys | Modeled p>1 | Guarded | Frame | Joint singletons | Capped |
|---|---:|---:|---:|---:|---:|---:|
| BF16 → BF16 | 4,639 | 780/459 | 311/127 | 311/112 | 292/91 | 47/35 |
| BF16 → FP32 | 5 | 2/0 | 1/0 | 1/0 | 1/0 | 1/0 |
| FP16 → FP16 | 612 | 46/82 | 13/29 | 13/28 | 13/28 | 13/23 |
| FP16 → FP32 | 59 | 3/27 | 0/3 | 0/3 | 0/3 | 0/3 |
| FP32 → FP32 (XF32) | 482 | 32/147 | 9/31 | 0/0 | 0/0 | 0/0 |
| All L | 5,797 | 863/715 | 334/190 | 325/143 | 306/122 | 61/61 |

Of the other 3,363 keys, 764 FP32 and 2,599 OCP FP8-family keys
are outside this ABI. Their raw small-grid counts are 59/204 and
228/244, **not** admissions. No Double or complex keys here.

### P6.3 Proposed phase-12 registration and decision rules (no draw)

**Order and estimand.** First establish the workspace-removal path on
gfx942. `eb49a94af80:notes/codex-sk11.md:K2a` reports 911 tree and 2,182
parallel Double pairs inside the validation budget on gfx942, from
**CPU** solves, not a timing. Transfer the *edit and test*, not its absolute time,
dtype, bytes per partial, clock, fitted weights or win threshold. A
gfx950 FP16/BF16 result would test a new population, not isolate a pure
device effect. `graph/edits/codex-gfx950-11-removal.json` is a design
record, not a registration. No evaluation seeds, held-out cases, labels
or held-out prices here.

1. **Sampling frame.** Freeze P6.2's source tree, checksums, id75a3
   Equality only, `frame=true` and joint singletons. Build the union
   of their files on masked compute, in short per-file chunks. Preserve
   each ExactLogic choice, type/layout, LDs, epilogue, tile, DepthU,
   hints and main code. Verify lookup precedence, serialized predicates,
   both UID maps, occupancy, table hash, ELF text and metadata. If the
   release does not actually bind that incumbent, refuse. Neither a
   matching name nor a fallback solution suffices. No alternate kernel.
2. **Disjointness.** Seed exclusions with `graph/gfx950-11/{exposed,ga4-exposed}.json`
   (56 UIDs, 56 symbols, 56 bodies, 348 unique `gfx950|M|N|K|batch`
   problems; P4 duplicates one). Add all other calibration, prior
   registrations, pilot controls and attempted cases, using identity
   manifests, **not labels**. Normalize numeric UIDs. Expand UID ↔ symbol
   ↔ body ↔ zero-trimmed code aliases to a fixed point over all release
   records, including defaults/overrides (extend `tools/detaxis/registry.py:expand`
   with `eb49a94af80:tools/sk11/capture.py:54`). The supplement
   `graph/gfx950-11/aliases.json:by_body` (`f60cb809542b…`) joins every
   main to both forms: 53/56 hashes change after stripping trailing
   zero bytes, with 56 distinct code hashes remaining. Regenerate from
   both pinned images with `python3 -B -m gfx950_11.release aliases`
   (`tools/gfx950_11/release.py:aliases`). Conservative exclusion only,
   not a proof of equivalence. Exclude
   every linked main and every blocked problem. Require global uniqueness
   of main body, code, UID, symbol and problem in the two-stratum draw. Publish
   closure counts and hashes; track helper image and symbol separately,
   not as independent main observations. Missing identity → refuse.
3. **CPU admission before the draw.** On each pinned UID use batch one,
   USO1, SM target 0, queue OFF, GSU request and packed field 0. S has
   256 MiB *available* and must resolve p>1; T has zero and must resolve
   p=1. Each must pass the native query and `solve`, with immutable
   main and assignment and with the actual flag, workspace and USO
   capabilities. Compare normalized packets and launch order twice.
   For L tiles require S grid Lp, T grid L, required bytes
   `4·MT0·MT1·Lp → 0`. Tree: one main each; parallel: S main plus one
   bound conversion, T tree main only. Verify the conversion's p, pointers,
   grid and width too. No debug override. Null, dynamic or mixed grids,
   occupancy floor, changed traversal, blocked code, unavailable backend
   inputs or ABI gap → logged first refusal. These checks still require
   an Equality packer and live probe: `tools/gfx950_11/sk.cpp:main` and
   `price.py:ga4` prove the **integer tree controls only**.
4. **Draw and lock.** Target **48 tree + 48 parallel**, cap 12 per
   source file *per stratum* (61+61 possible at source). This is a
   feasibility target, not a power calculation. The evaluator chooses
   and commits independent sampling, order, repeat and inference seeds.
   After CPU exclusions, discard any remaining non-singleton main
   identities across both strata; round-robin nonempty files in seeded
   hash order, one unused row per file per round, also hash-ordered
   within file. Stop at target or exhaustion. Record assignment, p,
   K-step divisibility, hints, dtype, layout, macro area and size class
   as diagnostics, not alternative primaries. Freeze plan, exclusions,
   jobs, hashes of packets, helpers and releases, and one quarter per
   stratum (ceiling, seeded hash) for a fresh-process repeat. No swaps
   or replacements. A stratum below 32 complete first passes or five
   files is descriptive only. Report the full refusal/attrition ledger;
   incomplete registered coverage cannot establish full-panel transfer.
5. **Independent forecasts.** Before dispatch, freeze and push F0 and
   zero per registered ID; evaluator checks origin bytes, hashes, registry
   and methods and separately freezes the receipt. F0 is P2's native
   `fixup` switch on both resolved endpoints with id75a0, not the
   alternate row. Use explicit final grid, reduction, `parts=1` and
   `sk_tiles=L` for this all-tile region. Never pass the parallel wire's
   p as the region. `GE:417–475,570–589` bills tree `L(p−1)` partial
   writes and equal reads over padded tiles; parallel `Lp` writes and
   equal reads over logical output, plus modeled post work
   (`shared/origami/src/origami/gemm.cpp:3357`). The P2 tree-only
   traffic assertion must not be reused for parallel. Force no extra
   service charge; Fp/F2/refill remain unavailable. Freeze any unsupported
   endpoint as a refusal, never a zero. Original GA3 F0−zero and GA2
   additions (F2+GA3)−F0 are **not testable** under the strict S→T
   contract; do not relabel GA4 as either.
6. **Node and timing prerequisites.** One idle, locked MI355X GPU on
   one opaque node+bus, SPX/NPS1, 256 CU, 0x75a3, same driver/SDK,
   power cap and clock telemetry throughout. Require a known SKU or a
   separately approved Q1 hardware witness (P5); the P4 correctness
   exception does not transfer. P5.2 found a 0.54 pp median floor on
   separately excluded, pre-frozen controls; remeasure on the actual
   dtype and launch path, never borrow this floor as a threshold.
   One outstanding Slurm job, ≤10 minutes each;
   pin every shard to this binding or refuse. Gate both arms untimed
   and again in-suite (exact, repeated rows/columns, general and within-arm
   repeats, including helper output), with runtime packet interposition.
   No collection after a failed gate. Use 8 alternating ABBA/BAAB blocks,
   4 warm and 48 hot per slot; all first passes before hash repeats on
   the same GPU. Commit the label digest first; reveal only after all
   peer freezes and replay the commitment (`afd09006678:notes/codex-eval11.md:E1,E9`,
   `tools/perfwave9/trace.py:slots,validate`). No forecast by this session.
7. **Magnitude.** For each stratum separately, `r=median_block(mean T /
   mean S)` and `f=F0(T)/F0(S)`. Δcycles = F0(T)−F0(S); signed % =
   `100(f−1)`; positive means slower. Primary = median of `|ln f−ln r|`
   minus median of `|ln r|` on the same first passes, **not** the median
   of paired differences. No effect-size filter. Use 10,000 paired body
   bootstrap draws with replacement, recompute both medians, report
   percentile 95% intervals. Require upper endpoint <0 **in both** for
   a two-stratum transfer claim; no pooled rescue. Report leave-one-file-out
   sensitivity and Spearman (undefined for constant forecasts). With
   few source files the body interval is conditional on this frame.
8. **Separate removal-sign test.** Score resolved cases against always
   slower; report counts and fractions for both directions, unresolved
   mass and gain precision (resolved faster / all predicted faster).
   Compute the within-run A/A mirror floor and leave-own-out repeat
   floor; effects below 3% also require a confirming above-floor repeat
   (`tools/perfwave9/score.py:measure`, `tools/splitx/score.py:paired`,
   `tools/eval10/score.py:resolve,paired,audit_method`). Compare paired
   hit indicators by a one-sided exact discordant-pair test per stratum
   against 1/2; F0 ties are not hits, no discordances means no evidence.
   Report file sensitivity and S9.4 diagnostics separately. No threshold
   fitting, no deployment rule and no selection by predicted speed.

## P5. Exposed timing claim for steering (01:02 PST directive; request ack)

**Question and early stop.** How large are A/A noise and the observed
T/S changes on the five *already frozen and excluded* controls? Only
`71b1e752ed3:graph/gfx950-11/prices.json` id75a0 vs zero, **no refit**.
No registered panel, no profiler, no other device or trial. One Slurm
allocation on the inventory node, exact bus, one GPU, one task, ≤10
minutes, no other pending job. No timed retry. Cancel only this pending
job if not allocated by December 18 03:30 PST. Refuse the whole job on
hardware, freeze or artifact drift. A refused query, packet, correctness
gate or incomplete trace gives **no number for that body**; retain other
independently gated bodies, never replace or retry a failed one.

**Hardware.** Require P4's binding, idle process and utilization checks
and the D25d-style witness (`864ddfd758a:orchestration/slurm_worker.py:pci_fields,witnessed`):
HIP/SMI bus agreement, sysfs `1002:75a3`, gfx950 MI355X, 256 CU,
SPX/NPS1, 1,400 W, positive clocks, HIP and ROCm hashes as before.
Require exact inventory GLOBAL COARSE GRAINED heap 301,973,504 KiB
(`inventory/out/info:Agent gfx950/Pool 1`, SHA-256 `e9b730ad8829…`),
sysfs VRAM in whole MiB from that heap through its 288 GiB ceiling.
Record actual bytes, revision, power cap and clocks. Board SKU may be
null under **this** witness. No change of clocks, no alternate host.

**Payload.** Same host and code objects as P3 and P1b.3; no kernel
build. Compile only an integer probe adapter from `tools/cover11/prepare.sh:abi2i`
in that job, under both CPU masks before GPU work. Reuse the built
`build-03` GradB probe unchanged. Use `gpu-lock.sh` + pinned Slurm
worker `check_freeze,execute` and PTQ start/exit receipts. Both arms
explicit by index; interpose complete normalized packet, launch counts
and worker geometry. `ga4-37` null and `ga4-49` removal each compare
S=256 MiB available vs T=zero, static and USO1. `p5-0,1,3` compare
their own S and T as P4. No queue. First run untimed four-pattern
gates on both arms of every body; only passing bodies enter timing,
with gates repeated before every measured pair. No timed validation
inside the event window. For each body, use **both** explicit S/S and
S/T, eight ABBA/BAAB blocks × four slots × (4 warm + 48 hot), short
idle gaps; all first passes, then one fresh-process repeat. Reuse
`tools/perfwave9/trace.py:validate,slots` and `score.py:measure`;
P6.3 ratios, floor per pass = max of both within-pair mirror floors
and absolute S/S shift, report both passes and sample SD of the two
S/T changes. Above-SD differences require human review, not deployment
(`projects/hipblaslt/harness/PROFILING.md:Comparable results`).

```sh
# P0 environment and private PT_SLURM_HOST. After ack, plan + registry
# + tools committed and pushed before submit; no running from dirty pins.
python3 -B -m gfx950_11.noise plan --write
orchestration/bin/ptq freeze graph/gfx950-11/noise-plan.json
# commit and push
orchestration/bin/ptq check-frozen graph/gfx950-11/prices.json
orchestration/bin/ptq check-frozen graph/gfx950-11/noise-plan.json
bash tools/gfx950_11/noise.sh submit
bash tools/gfx950_11/noise.sh status
bash tools/gfx950_11/noise.sh fetch
python3 -B -m gfx950_11.noise audit --write --ledger
```

### P5.1 Pre-dispatch checks (CPU only)

**Verified transport, not a measured result.** The optional GA4 probe
must carry *available* bytes twice. The query reads the algorithm's
limit, returning *required* bytes (`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/tensile_host.cpp:9608,9664`;
client precedent `projects/hipblaslt/clients/common/include/testing_matmul.hpp:6363`).
Initialization takes the instance limit and requires a pointer for
nonzero budget (`projects/hipblaslt/library/src/amd_detail/hipblaslt-ext.cpp:949,1001–1018`;
`tensile_host.cpp:7796–7798`). Therefore even the S arm of the **null**
case has a real workspace pointer, despite zero required bytes. Setting
the instance limit from required bytes would silently erase the edit.

`tools/gfx950_11/noise.py:adapter,sk_commands,cases` patches the pinned
`tools/cover11/prepare.sh:abi2i` probe, not a kernel. The adapter
(`tools/gfx950_11/static-i8.patch:Packet::bind,Arm`) only permits static
single-main int8 packets and by-index lookup. It maps Q and L to S, W
to T; flags at byte 64, workspace 104, D/C 112/120, same normalization
as `tools/gfx950_11/sk_packets.py:check_words`. The GradB binary is
P4's: Q and W carry S and T on S/T, two copies of S on S/S. The A/A
arms are independently initialized. `noise.py:helper_bodies` binds the
two conversion symbols to byte ranges of the pinned helper image, not
to independent observations. `noise_compute.py:admit,sample,run` takes
idle clock/cap samples before each fresh process and after the last,
**not** in-kernel clock readings. `noise_audit.py:proof,verify_windows,replay`
checks the PTQ bracket, order, two-second gaps, launch traces and
repeat completeness. `bash tools/gfx950_11/cpu.sh test`: 29 tests,
including synthetic traces, the public P4 trace and a byte-drift negative
test for the staged Q1 manifest. No timing or live call in these checks.

**01:23 PST ack, P5 frozen before submission.** Exact plan and exposure
supplement `graph/gfx950-11/noise-plan.json:cases,helpers,files`, SHA-256
`edeace9cc3404fe285f1af802b0d247d73894d0c191087d7a4dab249ecbf3a37`. Five main identities, all
already in the two excluded releases, plus the two named conversion
bodies (p5-0/1 share one, p5-3 uses the other); no resampling. PTQ
checks both files including unchanged P2 (`71b1e752ed3`). One job only,
with the witness, abort conditions and 03:30 allocation cutoff above.

### P5.2 Measured on MI355X — exposed controls only, no fit

**Five complete; no refusals, retries or replacements.** One allocation,
one locked GPU, plan `cae1e1dc121` after price freeze `71b1e752ed3`.
`graph/gfx950-11/noise-traces.json:proof,records` (`201ef379f817…`)
retains all 25 checked probe streams, not just winning slots.
`graph/gfx950-11/noise.json:proof,rows` (`7113a7bd49af…`) gives the
per-pass results, and `graph/edits/codex-gfx950-11-noise.json:cases`
attaches both measurements to the unchanged graph paths. All four
patterns passed for both arms in every process; 5 untimed gates, then
10 first and 10 repeat processes. Runtime normalized packets and launch
counts match the frozen CPU commands. One GA4 main per arm, no helper;
GA2 S one main, T same main plus conversion. Q/L and Q/W are transport
labels, not selection. No profiling, tuning, other device or held-out
labels. Exclude **both entire files**, including every P5 main, and
track the two helper bodies separately (`noise-plan.json:helpers`).

**Observed first, then comparison.** Percentage changes are median block
ratios minus one, times 100; positive = slower. Floors and SD are
percentage points. SD here is the sample SD of the **two** S/T changes,
not the within-pass SD of eight blocks (`tools/gfx950_11/noise_audit.py:replay,summarize`,
`tools/perfwave9/score.py:measure`, `tools/splitx/score.py:paired`).

| Body | S/S first / repeat (%) | S/T first / repeat (%) | Floor first / repeat | SD |
|---|---:|---:|---:|---:|
| ga4-37 null | +0.0740 / −0.0969 | +0.0830 / −0.3677 | 0.5455 / 0.6376 | 0.3187 |
| **ga4-49 4→1** | +1.3378 / −0.0022 | **+134.0078 / +134.1828** | **1.3378 / 0.2912** | **0.1237** |
| p5-0 1→2 | −0.1304 / +0.0888 | +58.9941 / +59.1327 | 0.4276 / 0.8389 | 0.0980 |
| p5-1 1→2 | −0.1184 / −0.1938 | +62.8515 / +62.8536 | 0.3320 / 0.8532 | 0.0015 |
| p5-3 1→2 | +0.0697 / +0.1828 | +83.9945 / +83.5395 | 0.5389 / 0.2793 | 0.3218 |

| Body | S → T first-pass medians (µs) | F0 id75a0 (%) | F0 − observed (pp) | Zero − observed (pp) |
|---|---:|---:|---:|---:|
| ga4-37 | 4.512 → 4.519 | 0 | −0.0830 | −0.0830 |
| ga4-49 | 18.439 → 43.196 | +76.3102 | −57.6976 | −134.0078 |
| p5-0 | 4.477 → 7.114 | +19.9226 | −39.0715 | −58.9941 |
| p5-1 | 4.399 → 7.157 | +24.2435 | −38.6079 | −62.8515 |
| p5-3 | 3.862 → 7.107 | +22.2231 | −61.7714 | −83.9945 |

Separate arm medians are illustrative; their ratio need not equal the
median of block ratios. `noise.json:rows.*.first.st,repeat.st` and
`prices.json:rows.*.F0.id75a0` show that F0 is closer than zero for
each non-null change on both passes, but **understates all four**.
The null flips sign and stays inside both floors. Both passes on all
non-null changes clear their own floors and the two-pass SD. The null's
repeat also exceeds one SD despite being inside its floor. Flag for human
review per `projects/hipblaslt/harness/PROFILING.md:Comparable results`;
no inference or deployment. These are five disclosed cases, one integer
tree removal and no parallel GA4. They cannot validate a half-precision
transfer, rank candidates or distinguish F0 sign from always slower.

**Admission and uncertainty.** `noise.json:proof` binds the inventory
node and bus, MI355X, 256 CU, SPX/NPS1, 1,400 W, HIP 70226015, ROCm
7.2.0, null board SKU, sysfs `1002:75a3` rev 00, 309,220,868,096 VRAM
bytes, and the exact heap above. Pre-process idle SCLK 157–158 MHz,
MCLK 2,000 MHz, final 157/2,000 (`noise-traces.json:records.*.*.card`).
No clock controls or loaded-clock claim. No S/T host submission time
reached its event time for either GA4 case; the maximum host/event
ratio for ga4-49 was 0.182. Two of the 192 GradB S/T slots reached it
(one each p5-1 repeat and p5-3 first). Short helper-bearing times may
include submission effects; no slot dropped and no causal correction.
The two-pass SD is imprecise. Across ten floors, median 0.5422 pp,
range 0.2793–1.3378 pp, not an Equality or FP16/BF16 noise model.

**Capacity estimate, not a reservation.** PTQ span 66.95 s including
gaps, 25 processes, minimum between-process gap 2.346 s
(`noise.json:proof.windows`). Compute wall-clock stamps run ahead of
the workstation (the compute exit says 09:33 UTC on December 18 while
the workstation saw it by 01:29:34 PST); use differences **within**
one clock only. Ordering follows pushed freeze → staged hash check →
PTQ start → probes → PTQ exit, not absolute cross-host timestamps.
For 96 first passes and 24 repeats, allow 96 untimed gates plus
2 × 120 fresh S/S and S/T processes. At this pilot rate, 336 processes
would cost about 900 s before build and setup. Budget at least three
short sequential timing allocations on the **same** opaque device,
separate from masked builds. Reassess on the intended dtype and
workspace path before freezing shards. No phase-12 jobs submitted.

**Public replay, no device or private logs.** From the P0 environment:
`python3 -B -m unittest gfx950_11.test_noise.Calibration.test_public_trace_replay`
regenerates the summary and graph edit from the 25 published streams;
`test_public_trace_rejects_relabelled_packet_or_missing_repeat` checks
the negative cases. Full `python3 -B -m gfx950_11.noise audit` additionally
checks the private staged artifacts and PTQ ledger against the pushed
commit; byte-for-byte replay passed. This is not a second timing run.
