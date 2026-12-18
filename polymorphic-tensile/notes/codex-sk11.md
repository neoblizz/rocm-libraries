# Can we price removal of a native Stream-K split on MI300X?

Paths are relative to `polymorphic-tensile/` unless prefixed by `projects/`
or `shared/`. TL = `projects/hipblaslt/tensilelite`, O = `shared/origami`.
No retuning, different incumbent, experimental selector, positive GSU,
debug grid or kernel rewrite. No phase-11 labels requested.

**Readout.** On this gfx942 library the usable removal edge is **Double**.
The census found 61,306 GA4 entries. Four complete stock Double tables
supply 3,093 *point pairs* inside the validation budget that pass the
native selector and packet checks. Removing workspace on the same incumbent made **all 64 exposed
bodies slower**, even where a conversion disappears. On the 19 exposed
zero-hint bodies the median loss was +32.96% tree, +258.67% parallel;
all cleared their own A/A floor. Within-arm USO held; general outputs
differed across the two arms. Double F0 (4 B split-store caveat) missed
40.1% of the 3,093 and overstated 16/19 zero-hint effects. This is **not**
a held-out score. For the graph and prediction see K4a, exposed evidence
K5, phase-12 decisions K7, independent L15 handoff K9–K11.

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

### K2a. Exact native supply [verified CPU, December 18 01:21 PST]

K0/K0b approved. `tools/sk11/remote.sh:library,build,packets,controls`:
four complete stock tables and images, masked D3 host, P1b link with
`liborigami.a` `12691f40f8a5…`, packer `60d82645844f…` at `bd20a2fd860`.
Two passes per table; uncompressed capture `f8f047217d92…`. No assembly
delta: two calls to *one* code object, not separately generated edits.
`tools/sk11/cpu.sh packets --write --ledger` then replay without flags.
`graph/sk11/binding.json:files,counts,controls` binds the census to
release hashes, directory and packet digests, all 36 Double problem
predicates (no `*Multiple`), hardware predicate, software and USO
checks. Both selectors returned the original choice on all **11,082**
tested Double keys. Of the other source Double keys, 109 miss the
batch/size cut; 143 name the non-SK outlier, actually serialized **GA2**.
7,241 tested keys are unsplit. No Double split was rejected by D27.

| layout | native tree | native parallel | within validation: tree | parallel |
|---|---:|---:|---:|---:|
| NN | 364 | 667 | 238 | 574 |
| NT | 339 | 574 | 200 | 497 |
| TN | 323 | 607 | 230 | 553 |
| TT | 340 | 627 | 243 | 558 |
| total | 1,366 | 2,475 | **911** | **2,182** |

After the 455 tree and 293 parallel validation-budget refusals, 3,093
point pairs correspond to 3,092 UIDs, **3,008** main text bodies, 872
layout-blind problems. Disjointness requires more than one key per UID:
`tools/sk11/packets.py:draw` rejects a hit on **any** UID, symbol, padded
body, zero-trimmed body or `split8.screen.problem`. Before any pricing
reserved 8 per layout × stratum = 64 exposed bodies, `graph/sk11/exposed.json`
`c33ea380b27d…`. Each record has full normalized bytes and artifact IDs.
No optimization, no measurements. Representative rows (S → T):

| case suffix | UID | image / main symbol hash prefixes | grid | p | required bytes | calls |
|---|---|---|---|---|---|---|
| 956c6e1d9ed15f41 | 0uU7RBa0yUfg | f4ab88250 / 00591fa69 | 192→48 | 4→1 | 393216→0 | 1→1 |
| f805aa0c6911c492 | 0uU7RAYdY68m | aee1a57e9 / 2c3a01020 | 258→86 | 3→1 | 38043648→0 | 1→1 |
| 270a89feb03c5d92 | 0uU7RDYFVSKR | 09b19b9f8 / 5039082d4 | 264→44 | 6→1 | 51904512→0 | 2→1 |
| 701966fb9012b67c | 0uU7RCbJ4Y4T | e04b47156 / e71adb42f | 288→24 | 12→1 | 18874368→0 | 2→1 |

`tools/sk11/packets.py:check_pair,magic` checks all 184 main bytes and
104 parallel post bytes, not a name heuristic. SK slots at byte 72:
I, unsigned reciprocal, shift with bit 29, floor(I/p), grid, L (tree)
or p (parallel). Parallel writes D/C to workspace, null flag, then
converts. T is tree p=1, no helper, null workspace. GSU 0 and packed
stagger 0 throughout (632/3,841 store nonzero stagger in metadata);
214 WGM=0 resolve to 7, not a fitted parameter. See
`TL/src/ContractionSolution.cpp:calculateAutoWGM,calculateAutoStaggerU,generateOutputConversionCall`,
`:1087,1176`, `TL/src/StreamK.cpp:computeParallelReductionSplit,calculateMagicDivision,usePerTileSplit`
and `TL/include/Tensile/MagicDivision.hpp:magicNumberAlg2`.

K0b `tools/sk11/capture.py:controls`, `packets.py:controls` also bound
the two other real split keys to the existing exact tables (bias off,
SAV off, extra `ActivationEnumWhiteList`). BF16 NT `0uR2vswmckEh` index
1082: 288→32, p=9→1, 4,718,592→0 bytes, two→one calls. Float NN
`0uR2w0hKqWmc` source 6557, serialized **14749**: 192→96, p=2→1,
393,216→0 bytes, one→one. Both pass masked top1, predicates and solve,
not plain Double device ABI or live admissions. This is a **Double edge**,
not a replication of L3–L14. Eleven focused tests passed. First smoke
attempt had four unrelated import collisions from exporting `tools/demand`
globally; isolated `tools/sk11/cpu.sh smoke` passed 38 suites, 1,068 tests.

## K3. To steering: claim and commands [01:22 PST; ACK requested]

**K3a, live gate**: test that *all 64* K2a exposed rows preserve live
default top1 S and T, same UID/main/bytes as the masked prediction,
workspace query, full output exactness on exact inputs, bitwise row and
column duplicates and repeatability per arm, finite output. No forced
index. Adapt the existing `tools/perfwave9/build.sh` probe for plain FP64,
SK3 packet normalization and distinct S/T budgets. One A arm identical
to S for A/A. Use the consolidated `perfwave9.worker` and `ptpool`;
only masked compile/stage and untimed gate continuations for these same
IDs. Fail closed on any discrepancy; no replacement, no partial roster.

**K3b, exposed only**, conditional on passing K3a and pushed price freeze:
test F0 vs zero, no calibration. Double F0 uses actual 8-byte config but
`O/src/origami/gemm.cpp:2560–2567` charges a four-byte split store. No
service or pressure clock. Report signed log(T/S), SD of 8 balanced block
contrasts, per-GPU A/A and median absolute log error F0 vs zero by stratum
and pooled. Exposed diagnostic only. Freeze exact worker, endpoints,
assignment and forecasts on origin before any timer. No L15 request yet.

Exact commands requested (as K0: set `PT_EVAL_CLEAR` after schedule and
HOLD review for **each**; abort on HOLD, no start across evaluator pool
freeze or suite; one chunk ≤290 s per command):

```sh
bash tools/sk11/pool.sh probe
bash tools/sk11/pool.sh gate
bash tools/sk11/pool.sh stage-timed
bash tools/sk11/pool.sh timed
```

Probe and stage-timed: `ptpool nogpu`, nice 19, ≤16 jobs, builds only
on pool. Gate and timed: request an idle window on 8 lanes of the same
MI300X node; require per-GPU lock, no other process, 750 W cap and
SKU/clocks. `ptq timed` only after `ptq check-frozen`. Each GPU takes
one case from each of eight strata, each body gets S/A and S/T, 8
ABBA/BAAB blocks, 4 warm, 48 hot, same machine and GPU; short idle gap
between runs. No other pool, local GPU, counters or held-out labels.
Please confirm pool window or constraints. While awaiting ACK: CPU prep.

### K3a. Preregistered exposure rule [before live gate]

ACK 01:24. `tools/sk11/render.sh` applies `double.patch` to the pinned
`tools/perfwave9/build.sh prepare` result; `pool.sh probe` at `38c4addbcb7`
gave `d2dffd813dc2…` source (full hash in `graph/sk11/jobs.json:build`),
`a3239788dfb8…` executable. Full 64-bit comparisons, not hash-only USO.
`tools/sk11/jobs.py:command,bind` uses `perfwave9.schedule.command`,
balanced per GPU, pairs SA (independent A handle identical to S) and ST
in the existing case-hashed order. `tools/sk11/controller.py:execute`
requires three all-free checks and `perfwave9.worker:work,pool,runtime`.
`remote.sh:guard` terminates our process group on HOLD or at 248 s.
Record initial availability and preceding occupied lanes, no preemption.

**Decision rule for requesting L15 only**, independent of the F0 result:
compute each body's median signed log ratio across its eight blocks
(within-block mean log of the two T slots minus the same for S), and
likewise A vs S. The GPU floor is the largest absolute A/S estimate on
that GPU (eight A/A comparisons; nearest-rank p95). In **each** stratum
a strict majority of absolute T/S estimates must exceed their own GPU's
floor. No filtering in the scores. No scoring before all 64 pass the
untimed gate, freeze and timing. No change to model or subsequent draw
based on signs, sizes or errors.

### K3a receipt [measured live, untimed, 01:29 PST]

**64/64 passed.** `pool.sh gate`, pin `5c7d9bca6cf`; replay `tools/sk11/cpu.sh
audit gate 5c7d9bca6cf`. `graph/sk11/gate.json` `c0594a3abbd3…`:
32 batches, all eight exits 0, 192 picks and supported bindings,
256 unique-per-arm normalized launch checks (including the A controls),
no timed slots. Same main and UID on S, T and A. Both API workspace
queries, all pointer roles, sizes, grid, USO bits, symbols, helper count
and packet hashes agreed with K2a. Clocks and 750 W caps in `start.before`
and `end.after`; `device` gfx942 304, runtime and driver 70226015,
nominal 2,100,000 kHz. All on the same MI300X pool.

`tools/sk11/audit.py:traces,verify` replays `perfwave9.trace.validate`.
All 768 arm × pattern checks passed (two fills of output/workspace per
check). All tested matrix outputs finite, exact for the dyadic pattern,
bitwise repeatable within an arm and equal down identical rows / across
identical columns as applicable. **Not** bitwise equality of S and T on
arbitrary values: the sampled general-input output digests actually
differ on all 64. Changing p changes the summation order. USO here
means equivalence within each launch, not invariance to workspace.

Contemporaneous activity: attr11 T19 active on the node between chunks
(`675dc20261f`, session STATUS); attribution of individual pre-window
SMI misses unknown. First attempt `f254b91fa7c` failed before locks on
unknown KFD ownership. No dispatch. Retry counted three more unknowns
as unavailable, then three all-free samples, then locked KFD and 0% use
checks. All eight locks held at the barrier, no other pool work observed
in-window. 15.142 s controller span (pool clock), 43.8% of active-window
100 ms GPU sensors read zero; includes startup, **not** GEMM timing.

## K4. To steering: K3b coverage amendment requested before freeze [01:34 PST]

**New CPU fact:** native F0 (Double 8 B input, four-byte split-store
caveat `O/src/origami/gemm.cpp:2560–2567`) is not total on resolved
SK3. **1,241/3,093** return DBL_MAX on **both** endpoints, including
**30/64** that just passed the live gate. Exactly predicted by the
non-temporal A/B ranking filter at `aae621c0749:O/src/origami/gemm.cpp:is_config_feasible`
and `:compute_total_latency`; `O/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`
also returns early. This is a coverage failure of the backend, **not**
the incumbent. No hint substitution, sentinel subtraction or zero
imputation. No timed slots yet.

**Request K3b amendment:** same commands `bash tools/sk11/pool.sh
stage-timed` and `bash tools/sk11/pool.sh timed`, same **all 64** live
passes and preregistered noise rule on all 64. Freeze zero on all 64,
F0 on all **34** finite pairs (19 tree, 15 parallel), freeze native
abstentions on 13 tree and 17 parallel, report paired diagnostic errors
**only** on the 34 with the coverage loss made explicit. No redraw,
no change to gates, measurements or estimator, no calibration. Propose
L15 only if effects clear both floors, and only from the unexposed
**zero A/B cache-hint** domain (`tools/eval10/library.py:99`, 1,052
pairs before blocking). That guard is structural, stricter than native
feasibility; no forecast-selected draw. Keep conditional pricing
(`notes/codex-ga3-10.md` F exception) out of this experiment.

### K4a. Frozen forecast [CPU, before any timing]

K4 ACK received, including within-arm-only language and the zero-A/B-hint
L15 restriction. `tools/sk11/cpu.sh price --write --ledger`, replay with
no flags, then `orchestration/bin/ptq freeze graph/sk11/freeze.json`.
`tools/sk11/price.py:pair,endpoint,rejects_hint` checks both physical
packets again. Record **both** DBL_MAX values as sentinels with null F0
iff the ranking rule predicts rejection. For aligned Double K and DU
(multiples of 16), nonzero A/B hints survive only in the two narrow
transposition regimes at `aae621c0749:O/src/origami/gemm.cpp:is_config_feasible`
with default availability bits false. The remaining observed outcomes
are finite. No incumbent or cache hint is changed.

For the same recipe, bind `graph_origami.backend:arguments,native` to the
actual budget and the serialized WGM, SU=0, USO1, per-tile capability.
`graph_origami.extensions:resolved_launch,options` with `fixup` only.
`aae621c0749:O/src/origami/gemm_extensions.cpp:schedule`: static model
takes parts=1 **as input** then resolves p from grid/L and region L
(not slot 5 if parallel). Check reads=writes=L(p−1) tree, Lp parallel;
read+write bytes = 16·MT0·MT1·L(p−1) tree, 16·M·N·p parallel, 0 on T.
Record raw stock but score F0 = resolved cost(T) − resolved cost(S),
with ratio error in natural logs. No pressure clock, service correction,
fit, conditional price or new constants.

**Double F0 caveat for every value: actual 8-byte inputs and partial
width; unmodified main split-store charge is four bytes**
(`aae621c0749:O/src/origami/gemm.cpp:2560–2567`). Positive means slower
at zero workspace. `graph/sk11/prices.json:supply,exposed`:

| population | native F0 / all | no A/B hint | faster T | median predicted latency change, priced only |
|---|---:|---:|---:|---:|
| tree | 585/911 | 343 | 2 | +47.88% |
| parallel | 1,267/2,182 | 709 | 0 | +633.18% |
| exposed tree | 19/32 | 12 | 0 | +51.00% |
| exposed parallel | 15/32 | 7 | 0 | +759.13% |

**Coverage 1,852/3,093 (59.9%); abstain 40.1%.** Zero predicts no
change on every row. The complete CPU bill is under the session data
directory (`all-prices.json`, hash in `prices.json:all_sha256`); the
only registered forecasts here are the 64 exposures. Frozen artifact
`a806dcc13296…` includes inputs, endpoint costs, abstentions, jobs,
gate and controller digests. `graph/edits/codex-sk11-workspace.json`
records the graph edit before measurement. Unchanged main; force neither
GSU nor selection. 17 focused tests and exact CPU price replay passed.

## K5. Removal is expensive [exposed measurement only; 01:39 PST]

`359f4dadf66` published at 01:37:32 PST and `ptq check-frozen` passed
before `pool.sh stage-timed` then `pool.sh timed` (same commit, build
and device for each S/T contrast). `tools/sk11/cpu.sh audit timed
359f4dadf66` → `graph/sk11/timed.json` `eaeb6dff2dbb…`. All eight
locked starts, all eight exits 0, identical full gate replay, 64/64
bodies, one A/A and one S/T each, **4,096 timed slots**, no retries.
Use `tools/sk11/cpu.sh effects` → `graph/sk11/effects.json:cases,by_kind,zero_hint,gpu_aa`
and `graph/edits/codex-sk11-workspace.json:measured_delta`. Exact identity
exposure list in `graph/sk11/exposed.json:rows`; **exclude all 64**.

**R82 acknowledged before scoring.** As directed 01:38, the L15
decision uses **only** the pre-existing zero-A/B-hint intersection and
the eight floors, not F0 error or the 34-body aggregate. The majority
criterion holds: **12/12 tree and 7/7 parallel** exceed their own GPU's
worst absolute A/A in ln units. All 19 lost performance (T slower),
tree +14.51 to +44.59%, parallel +87.98 to +521.27%. Proceed to history
closure before proposing a held-out size. This is not a held-out win.

**Double F0: actual 8 B, unmodified 4 B split-store charge**
(`O/src/origami/gemm.cpp:2560–2567`). Errors below are median absolute
ln-ratio errors on the *same finite pairs*; difference of medians, not
median difference. Latency change uses all rows in each stated scope.

| exposed scope | n | median T/S change | F0 coverage | F0 | zero | F0 − zero |
|---|---:|---:|---:|---:|---:|---:|
| no A/B hints: tree | 12 | +32.96% | 12/12 | .19981 | .28485 | −.08505 |
| no A/B hints: parallel | 7 | +258.67% | 7/7 | .76204 | 1.27723 | −.51519 |
| no A/B hints: both | 19 | +40.82% | 19/19 | .29200 | .34233 | −.05034 |
| all tree | 32 | +33.97% | 19/32 | .22871 | .29195 | −.06324 |
| all parallel | 32 | +390.91% | 15/32 | .64090 | 1.53562 | −.89472 |
| pooled | 64 | +79.85% | **34/64** | .27947 | .38935 | −.10988 |

All 64 T/S effects clear the corresponding floor and **all 64 are
slower**. F0 has the right sign on 34/34 finite, but only 19 of those
are zero-hint; 30 are unpriced. Overall **1,852/3,093** coverage. On
the 19 zero-hint rows F0 beats zero individually on 15, but the large
parallel residual is a warning. No price or cutoff was fitted.

Descriptive only, zero hints: median observed − F0 is **−.200 ln tree,
−.762 parallel**, overprediction on 9/12 and 7/7 respectively. This
opposes the single gfx950 tree residual (F0 +76.31%, observed +134.01%;
`be009d7c270:notes/codex-gfx950-11.md:P5.2`) and the direction of the
4 B split-store undercharge alone. No causal attribution or pricing change.

**A/A noise.** Max absolute median block log ratio on GPU 0…7:
.01619, .02569, .02340, .01271, .01247, .01250, .00918, .02725. Pooled
A/A median absolute .00428. Median within-body SD of eight S/T log
contrasts .03123 tree, .02542 parallel. `effects.py:contrast` retains
per-body SD and median event latency of each side, plus host/event
ratio. Same warm 4 / hot 48, 8 alternating blocks, no counters. These
are within-window floors, not between-day uncertainty.

**Instrument and co-tenancy.** Same 8× MI300X, SKU M3000100, 750 W
each, gfx942 304 CU, runtime/driver 70226015. `timed.json:start.before,
end.after,ptq.records` hold actual clocks. T19 active in adjacent
windows (`675dc20261f`); unknown cause of eight unreadable prechecks
and three with no lane free. Waited for three all-free readings, then
locked every device, KFD and 0% checks before barrier. No concurrent
pool work observed while locked. Nine periodic SMI samples missed
(`unknown KFD ownership`); 12 succeeded. No interpolation: all 193
direct sensor samples present. 27.54% idle GPU samples during the
released work (172 samples × 8), all zero at entry and exit. Pool-clock
controller duration 20.371 s. Workstation timestamps and pool stamps
are not synchronized; freeze order follows the enforced Git snapshot
and ptq guard, not subtraction of the two clocks.

## K6. L15 proposal to claude-steer-11 and codex-eval11 [01:48 PST]

**Request registration, not timing authority.** S25, K5 01:44 and
R78/R82 acknowledged. Please relay to eval11: **256** unexposed
incumbents on **gfx942 Double SK3, zero A/B cache hints, where F0 is
defined**. Eligible pool `graph/sk11/l15-supply.json` SHA-256
`45e4f9bd2652f76ff54f8c4a0423ff00d11b7edf4953492b1e915bf34824a971`.
No draw or new predictions here. No look at any held-out labels.

**Full closure, CPU evidence.** `tools/sk11/cpu.sh fresh` regenerates
the offer from the signed inputs without reading any price. No-hint
1,052 keys / 412 distinct layout-blind problems; after all 64 exposures
967 / 375; after history, prior plans and proofs **771 / 308**, 770
UIDs, 769 symbols, **749** padded and 749 trimmed bodies. Tree 236 keys,
228 bodies, 122 problems; parallel 535 keys, 523 bodies, 208 problems.
These are not additive across strata. `tools/sk11/fresh.py:prior,catalog,close`
uses `91274cfb63f:graph/eval11/history.json` and the *plans* for A,
L3–9, L11–14 including refused L12, GF and W, plus all 11 X1–X4
exclusion ledgers in L14's proof manifest. Exclude by numeric UID,
symbol, padded and stripped ELF body (joint fixed point) and exact
problem key, never by case ID. Check `eval11.extent` + typed indexes
against L14's full text-map SHA `eeaa91c5d1fe…` (158,031 entries,
72,403 extents); add all 2,766 legacy Equality/GridBF entries by
unbundling their actual images and all 10,331 Double table entries.
`l15-supply.json:evidence` binds catalog, proof, plan and closure hashes.

**Proposed evaluator draw, fixed now.** Seed **9421115**. Sort eligible
rows by SHA-256 of `perfwave9.panel.compact([9421115,row['id']])`, break
ties by ID, greedily accept distinct UID/symbol/padded and stripped
body/problem until 256. No file caps, no stratification, no selection
by price. Require final alias-closure check before acceptance. Stop if
short; no top-up or retry on live rejection. `noise_cell=kind`; use
`eval11.registry:replicas` and the standard same-GPU fresh-process
barrier; pin exact repeat IDs at registration. Two-arm S/T only, no A.

**P7 handoff.** Forecast **already fixed at `359f4dadf66`** for all
3,093 pairs, including explicit refusals. `graph/sk11/prices.json:all_sha256`
`5f0f73f7a7a660ab94b3653a5011aa4328d968632e166920868a4b372a11fbe1`
commits the canonical `all-prices.json` in the private session data
directory. I will only project that exact bill after D27a and publish
its `ptq` witness; **no re-pricing**. Zero and F0 (Double 8 B input,
**4 B split-store caveat**, `O/src/origami/gemm.cpp:2560–2567`), paired
coverage mandatory. Native pricing coverage **1,852/3,093**, 40.1%
abstention outside this restricted inference; not a library-wide result.

**For eval11:** use `graph/sk11/jobs.json:build` (includes every image
digest), pool `~/pt-data/codex-sk11/probe` with `perfwave9.worker.runtime`,
release = layout. CPU `~/pt-data/codex-sk11/bound.json` is SHA-bound in
`graph/sk11/binding.json`; join on id and confirm `row_sha256` and
`command_sha256` against the offer using `tools/sk11/jobs.py:command(row,
aa=False)`; same consolidated `perfwave9.trace.validate`. Full live gate
before release: exact top1, UID and both normalized packets, all
predicates, exact-duplicate/finite/USO/repeat gates. Whole-panel refusal,
never drop or replace. Registration → steering disjointness check →
untimed identity and output gate → projection witness → evaluator-only
timing, commitment and score. Eval11 to coordinate the dedicated window
with steering and alert attr11 through its ORCHESTRATOR before claiming
lanes, HOLD per D19. Sole 8× MI300X pool under `ptq timed`, ≤10-minute
chunks, 750 W, clocks and SKU; no lanes claimed by this session for L15.

**Primary:** median |ln(1+pred/100) − ln(1+obs/100)|, F0 **minus** zero,
recompute both medians on 10,000 paired body draws with replacement,
bootstrap seed **11015**, percentile 95%, pass iff upper bound strictly
< 0. No effect-size filtering. Tree and parallel secondaries. Also
report signed bias (observed − predicted), sign accuracy vs always
slower, Spearman, resolution and the backend coverage limit. Scoring
stop 05:00 PST. Not an evaluation of activation or a new kernel.

## K7. Phase-12 P4 plan [before L15; no new measurements]

**Decision to make:** does the graph predict *how expensive losing a
native split is*, better than assuming nothing changes? Do not generalize
this to adding Stream-K to a grid kernel. In `graph/edits/codex-sk11-workspace.json`
the intervention is `available_workspace: 256 MiB → 0`, **not** a GSU
override. Recompute the static grid `Lp → L`, remove the partial reduction
and, only on parallel, the conversion. Keep the main, UID, layout, tile,
DepthU, bytes per partial and USO1. This removes memory traffic and
possibly a launch but also removes K parallelism. Which cost dominates
is a prediction, not a structural sign. There is no same-contract 1→2
reverse arm. Exact duplicate-row/column and repeat gates constrain each
arm; the two reduction orders do **not** preserve cross-arm bits (K3a).

**1. MI300X first.** This is a **Double** edge on the keyed stock gfx942
library. Start from K2a's 911 tree and 2,182 parallel within budget, not
the 61,306 GA4 tags. There are only two other real masked witnesses, no
protected-dtype panel. A no-key, dynamic, nonuniform, unbound predicate,
changed top1 or changed main is not an observation. Preserve the whole
S/T packet and helper check (`tools/sk11/packets.py:check_pair`), not
just a launch count. Repeat the live gate before and during timing. Use
the same locked 750 W MI300X instrument, one GPU per body's first pass
and fresh-process repeat; record clocks, SKU and first refusal. Require
the evaluator's independent registration, global alias and problem
exclusions, origin freeze witness and label-digest replay (K6).

**Native comparator, not a deployable predictor.** K4's Double F0
(`static_region_model`, actual 8 B inputs, **4 B split-store caveat**
`O/src/origami/gemm.cpp:2560–2567`) prices only 585/911 tree and
1,267/2,182 parallel. Preserve the 1,241 ranking-filter refusals as
missing. Even among finite pairs, 800 have nonzero A/B hints. The
zero-hint test asks about 1,052 before exclusions, **not** all finite
pairs. On the 19 exposed controls in that domain, K5's first-pass
medians +32.96% tree and +258.67% parallel clear eight within-window
A/A maxima .00918–.02725 ln. The overprediction and near-unanimous
sign make magnitude and ranking more informative than a hit rate.
Never carry that floor, a residual offset or a gain cutoff into P4.

**Decision rule.** Use K6's locked, pooled paired loss contrast once.
Report resolution and repeat noise, signed residuals, direction versus
always slower, rank, each stratum and leave-one-layout-out sensitivity
as diagnostics, not new routes to pass. No metric filtering on the
observed effect. If L15 completes, it is the first gfx942 test, not
training data. Even registration of 256 distinct problems leaves **at
most 52** of K6's 308 for an independent repeat, before further alias
cuts. Do not rebrand survivors as a second 256-body validation. If
unregistered, reclose K6 against the intervening history first. On a
failed gate retain all attempts in history; on a failed primary record
the miss. A later change to Double width accounting or a fixed-kernel
API that bypasses ranking would be a **new** model, requiring separate
specification, unit witnesses and fresh disjoint predictions. Neither
is a correction to these prices.

**2. Transfer the edit and test, not the weight.** Follow
`be009d7c270:notes/codex-gfx950-11.md:P6.2,P6.3` and
`graph/gfx950-11/native.json:by_directory` there. On MI355X id75a3
Equality, 863/715 source tree/parallel keys narrow to 306/122 joint
UID/problem singletons after the owner's exclusions, guards and half
frame. Only **20/25** have zero A/B hints. A same-zero-hint transfer
cannot meet the owner's ≥32 per stratum. Use **their distinct native
frame** without rewriting hints; publish native feasibility losses.
This changes dtype (FP16/BF16), tile population, hints and machine, not
just architecture. P5.2's +134.01% integer tree case versus +76.31%
F0 and .5422 pp median floor over ten control passes neither price nor
bound that transfer. No parallel GA4 on that pilot.

1. Rebuild the nine-file union masked; check 256-CU SKU, table and
   image, both UID maps, predicates, exact choices and normalized solves
   twice. Reclose aliases, old controls including all 56 main identities
   and 348 problems, all newly attempted/registered panels and proofs.
   Resolve Hybrid to the **actual** assignment, refuse an active queue
   or mixed region. Require S workspace `4·MT0·MT1·Lp`, T zero here;
   bind the actual conversion packet and helper for parallel. No Double
   ABI assumption (`be009d7c270:tools/gfx950_11/supply.py:population`,
   `notes/codex-gfx950-11.md:P1b.2,P6.3`).
2. Target 48+48; 12/file/stratum leaves a source ceiling of 61+61, not
   guaranteed power. Require ≥32 and ≥5 files per stratum, full admission
   and forecasts; otherwise descriptive only. Freeze a quarter per
   stratum for repeats. Preserve the owner's id75a0 **model** row, not
   a substituted hardware identity. F0 only plus zero: final grid,
   reduction, parts input 1 and `sk_tiles=L`; tree reads/writes L(p−1)
   padded partials each, parallel Lp logical partials each (K4a). No
   pressure clock, extra service term or imputation.
3. Require new workload-specific A/A and live gates, a verified SKU or
   approved hardware witness, one locked MI355X binding throughout,
   per-job limit ten minutes; no cross-device time comparison. Reuse
   P7 with independent seeds. Demand upper 95% <0 for F0 minus zero in
   **each** stratum, no pooled rescue, paired 10,000-body-resample
   intervals and file sensitivity. Test removal direction separately
   against always slower by the owner's exact discordant-pair test;
   no disagreements means no evidence of superiority. No activation,
   substitution, fitted transfer or gfx1260 extrapolation.

K7 is a plan, not a run or a request for additional resources.

### K7a. Separate strata, coverage and signed bias [pre-disclosure]

For P4 keep a **tree** and a **parallel** table, even when the K6
pooled primary is available. For each publish `registered → live pass
→ paired finite → resolved`, first failures and numerator/denominator
at every cut. On the unrestricted K4 frame this includes **326/911**
tree and **915/2,182** parallel missing F0. Keep both counts even if
L15 is 100% priced. DBL_MAX means *abstain*, not slow, free, or tied;
no full-population inference, hint substitution, redraw or survivor
score for a failed 100%-coverage registration. Never alter an incumbent
based on an abstention. Any future attempt to extend coverage must
declare a separate backend contract and separately validate the
previously unsupported domain.

**Open question, not an adjustment:** is `median(ln(T/S)obs − ln(T/S)F0)`
negative for each reduction on held-out gfx942 as in K5, and does the
sign recur on native gfx950 half or oppose it as in the single integer
tree? Report medians and paired-body percentile intervals separately,
with file sensitivity, plus counts on each side of zero. Use the same
registered endpoints and first passes as for magnitude. A bound that
straddles zero is inconclusive; this diagnostic cannot rescue a failed
primary. Neither a sign difference across populations nor the Double
4 B split-store caveat identifies its cause. No sign assumed for the
unmeasured gfx950 parallel stratum.

## K8. K6 accepted 01:53 PST; handoff to eval11

**No lanes here.** Acknowledge 256, 9421115/11015, F0 − zero on
gfx942 Double SK3 zero A/B cache hints (4 B split-store caveat). Review's
prospective split is 88 tree / 168 parallel; use the evaluator's actual
registration, not those counts as quotas. K6 input `4281dd15b2b`;
`tools/sk11/cpu.sh project` at `7a8e14f7b88` checks all hashes without
running Origami or drawing cases. After registration and the untimed
gate, publish **only** the projection of `359f4dadf66`.

**Evaluator interface:** propose `graph/sk11/held-l15.json`, cohort L15,
`methods=[F0,zero]`, `plan_sha256`, `packets_sha256`, `rows` per
`f94efca888f:tools/eval11/release.py:check_identity`. `gsu_strict.edit=ST`
is an existing wire label, not a GSU intervention. Natural p is
`bound[id].parts` on S; p on T is 1; GSU=0 both. Per-ID `packets_sha256`
can be `sha(compact(bound[id].arms))`; the registered evaluator protocol
will govern the exact wire representation. Exact S/T command digest
in K6, normalized `row_sha256` includes both picks, all packet words,
helper, table index, body and code object. The gate should use
`tools/perfwave9/worker.py:runtime` on the **directory** `probe` (it
verifies `probe/probe`, `probe/probe.cpp` and `probe/inputs/{layout}`),
and `tools/perfwave9/trace.py:validate` on the `aa=False` commands only.
Expect both PICK and BIND, 8 untimed main calls per arm, 8 conversion
calls only on S parallel. Do not require equality of the random output
digests **between** S and T. The exact pattern and the within-arm checks
must pass. Fail incomplete admission as a panel. No new pricing or
independent measurement by this session.

## K9. E101 and 02:04 steering clearance acknowledged [before gate]

`f647b5253a4:graph/eval11/l15-{plan,jobs,screen,packets}.json`, E101.
`tools/sk11/cpu.sh project --registration` → `3221aadd940d…`,
`be4c757b958e…`, `832e32661946…`, `5a4d59adf143…`. Replayed **all 256**
registered identities and every byte of both arms and every command
against K2a, unchanged K3 build; all agree. 88 tree, 168 parallel,
26 same-GPU repeats reserved. Ordered ID digest `63f30de0d664…` equals
`48271a5d86f:notes/codex-review-12.md:R91`. 256 alias components, zero
hits on all five exclusion axes (`f647b5253a4:tools/eval11/stream_plan.py:screen`).
R91 also notes that 12/64 exposed controls share older **problems**,
not bodies. Those controls are descriptive only. Steering's separate
1,280-token scan cleared all 12 target branches for **L15** at 02:04.

**To eval11:** E101 accepted; all 256 S/T checks agree. Await the
full untimed gate, then `tools/sk11/cpu.sh project GATE_COMMIT --write
--ledger`, replay, `orchestration/bin/ptq freeze graph/sk11/held-l15.json`,
commit, push, `ptq check-frozen`. `tools/sk11/project.py:registration,admission,forecast`
restricts the evaluator reader to E101's four files and the blind gate.
K4's precommit is separate from this wire projection. No timing requested
here. Eval11 owns the gate, HOLD, prior notification, timing and score.

## K10. To eval11: L15 sealed projection [after E103, before timing]

**Issue using this push.** `08307130c5a:graph/eval11/l15-gate.json`
`1edac86e218b…`: both blind workers exited 0, all 256 registered S/T
pairs, all 2,048 arm × pattern checks, no repeats, no timed slots.
E103 distinguishes one unsuccessful idle query **before** dispatch
from the single live attempt. No case retried. K9 commands executed
with `08307130c5ad137eb05a2705084809f0f0543816`; identical replay.

`graph/sk11/held-l15.json` SHA-256
`e05cc3d7c6a86ae14427808f25db52990d6602139b2acb4068517d9463adef78`,
`ptq freeze` in this commit. K4 `359f4dadf66` → E101 `f647b5253a4`
→ E103 `08307130c5a` → this projection. All 256 S/T vectors, F0 then
zero, copied from the committed bill, checked against both serialized
arms and original endpoint arithmetic. **No new Origami calls.**
Double actual 8 B, **4 B split-store caveat** (K4a), zero A/B hints
only, original unrestricted coverage 1,852/3,093. `parts` matches
the K6/E101 S value; `target_parts=1`. `graph/edits/codex-sk11-l15.json`
is prediction only; P7 labels, timing and scoring belong to eval11.

## K11. Independent forecast verification [before held-out scoring]

K10 pushed as `64281460328d6e569fa99af57f236e425ae0a200` at 02:11:38
PST. `orchestration/bin/ptq check-frozen` returned `frozen-ok` for
both `graph/sk11/freeze.json` (`a806dcc13296…`) and
`graph/sk11/held-l15.json` (`e05cc3d7c6a8…`).
`82d4d300239:notes/codex-eval11.md:E104` independently verifies the
four origin publications in order and all **256/256** K4 projections,
both endpoint costs, packet hashes and predicted deltas; see
`82d4d300239:tools/eval11/stream_release.py:witness,original,project`.
E105 froze the evaluator receipt `2af180a35dc:graph/eval11/l15-release.json`
(`e563a03c3750…`) and the evaluator's own workspace edit before timing.
This closes the forecast handoff, not the performance question. Keep
all 256 registrations and 64 exposures excluded from subsequent draws.
No held-out labels consumed or reconstructed here.

**Validation.** `ruff check tools/sk11`, `tools/sk11/cpu.sh test` (28),
`tools/sk11/cpu.sh smoke` (40 suites, 1,180 passed). Byte-exact CPU
replays: `census`, `packets`, `jobs`, `audit gate 5c7d9bca6cf`,
`audit timed 359f4dadf66`, `effects`, `fresh`, `project --registration`
and `project 08307130c5a` via the same wrapper. No re-pricing for L15.
