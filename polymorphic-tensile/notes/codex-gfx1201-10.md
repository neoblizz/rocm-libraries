# Phase 10(c): does exposing lower-level traffic improve held-out deltas?

**No demonstrated improvement over zero.** On 240 fresh active gfx1201 bodies the serial-L2 edit moved
143 strict-USO predictions. Median absolute log error fell from .015069 to .014692, but the paired 95%
interval for the difference was [−.002091, +.001807]. None of the 55 predicted gains was a resolved win.
No edit passes S9.4. Leave the composition opt-in and the recovery patterns unpromoted. The separate
gfx1260 CPU checks identified structural exceptions, not a price or a hardware result.
See the [measured graph edit](../graph/edits/codex-gfx1201-10-measured.json),
[scores](../graph/gfx1201-10/scores.json) and [structural record](../graph/edits/codex-gfx1201-10-gfx1260.json).

Paths are relative to `polymorphic-tensile/` unless they start with `projects/`, `bindings/` or `shared/`.
`D` is a decision or prespecified test, `V` verified code or file evidence, `M` a measurement, `H` a hypothesis.
`G` below denotes `graph/gfx1201-10/`, `T` denotes `tools/gfx1201_10/`.

## Before timing — gfx1201

**H.** If lower-level traffic is on the critical path even when L2 takes longer, exposing its service time
should improve the predicted *change* in latency, not just change an absolute cycle count. Phase 9's masking
diagnostic (`notes/codex-gfx1201-9.md`, search `113/206`) motivates the test; no phase 9 labels enter the estimator.

**V.** The only new edge replaces `max(L2, lower)` with `L2 + lower` where `lower = max(MALL, DRAM)`.
It is opt-in under the existing reuse/camping model, not a change to stock. No constant, overlap downstream,
incumbent, or selection policy was tuned. See `shared/origami/src/origami/gemm.cpp:memory_latency_impl`,
`shared/origami/src/origami/gemm_extensions.cpp:estimate_impl,estimate_with_serial_l2` and `T/predict.py:endpoint`.
That adapter also verifies equal traffic observations and stock prices with the change disabled. The same
serialized incumbent supplies both endpoints. Stock reports traversal mismatches (`stock_flags` in `G/predictions.jsonl`);
both mechanism arms receive the same explicit traversal. Stock is a reference, not a matched traversal ablation.

**V.** `T/panel.py:register,replicas`, `tools/gfx1201_9/panel.py:panel,expand` and
`tools/gfx1201_9/screen.py:tracked,crosswalk` give the draw at base `117f0c31d76`. `G/screen.json:files,hits`
records the prior registrations (including refusals), archive and tracked exposure audit, not a filter on
measured success. This excludes all 1,300 axis and 264 phase 9 registrations, plus the historical panel screen
by release index, UID, symbol digest, padded and unpadded text. No match on those five identities. Of 96,096
GridBased keys, 3,139 were eligible; the draw covers 83 joint strata with 264 distinct bodies, one key per
body (`G/inventory.json:counts,sampled_strata,sampled_codes`). This is a stratified test, not a frequency-weighted
estimate for the whole library. There is no fresh cap-2 cell. Do not replace a failed launch with another body.

**D.** The prediction commit `d19955a9e48751e3eaf77bbc88a3b7c3cc98acf4` preceded even the untimed gates.
`graph/edits/codex-gfx1201-10-freeze.json` binds graph paths, scope, weights and protocol. `G/jobs.jsonl` binds
the launch-derived packet/text digests, four forecasts per contrast, primary order and all replicas in the
subsequent pre-timing release. `T/release.py:packets,job,release` and `tools/gfx1201_9/receipt.py:packet,decode`
check the pointer-free v3 bytes, not a guessed kernel configuration. The stock and existing traffic predictors
are exactly flat on strict/on; the serial variant moves 143 estimates, including 55 predicted gains.

**D.** One primary (`G/release.json:primary`): among the 240 multi-start bodies, compute the difference
`median |serial_l2 − observed| − median |observed|` in natural log latency ratios for strict/on, positive
latency change meaning slower. Resample paired bodies 10,000 times with seed 1217. Require complete receipts
and the 97.5th percentile **below** zero. No replica pooling or controls in that test. Secondary: stock and
traffic comparisons, the exact stock-zero subsets in `G/release.json:secondary`, all individual contrasts,
24 single-start controls, and the prespecified recovery patterns. No model-based choice between recoveries.

**D.** `tools/gfx1201_9/predict.py:design,predict` and `G/predictions.jsonl` specify strict USO (both axes),
SU removal, column-only or row-only orders and the eligible cap-8 and prepacked-A arms. A single-axis result
cannot satisfy a two-axis requirement. All arms for a body run together to preserve ABBA. There is a barrier
after all 264 primaries, then 92 replicas selected by UID hash within cohort × original mapping. The on clone
samples A/A noise. Every contrast gets its own active-replica median absolute run difference as a lower bound
on its floor; below 3% absolute latency change, count a sign as resolved only with independent same-sign
resolution on a replica. Grade predicted-gain precision over **all** negative predictions, unresolved included;
S9.4 requires precision ≥0.8 over ≥20 such calls *and* an individual predicted log gain exceeding twice the
between-run floor. Also report support beyond that threshold. Report recovery parity inside the between-run
term alone as well as inside the combined floor. No automatic enablement from this experiment.

### Untimed disposition and acquisition safeguards (R4/S2)

**V/D.** The `gfx1201_10_pilot` rows in `orchestration/ledger/ledger.jsonl` show final device holders for
`r001..r020` (1), `r021..r036` (2) and `r070..r085` (2); these are chunk endpoints, not contiguous ranges.
The first chunk had recorded its receipts before the old holder check stopped the worker. This is **not** proof
of either contention or idleness. Accept these chunks **only** as packet and bitwise identities: no matching
benchmark process in the snapshots, no events or enqueue samples, successful transcript checks, no performance
inference. `G/release.json:pilots.final_holders` is the complete exception list with receipt digests.
`T/release.py:capture,pilot_review` checks raw untimed transcripts and links every admitted row to a logged
chunk. Timed runs must repeat the gates and match the packets and output fingerprints; no pilot exception
applies. `T/worker.py:locked,checked_snapshot` takes the final check before sealing a timed chunk. A nonempty
holder snapshot must clear (all observed processes exited and a fresh empty snapshot), not just lack a
recognized benchmark name.
`T/audit.py:prefix,cover,chunk` rejects unsealed attempts, missing or mismatched ledger/metadata, failed
postchecks, refusals, changed launch, chronology or barrier violations on restart **and** scoring.

**V/D.** Timed work uses `orchestration/gpu-lock.sh`, `orchestration/bin/ptq:prediction,append` and the
existing local event harness (`tools/gfx1201_9/events.patch`, `T/checked.patch`, `T/worker.py:locked`).
`rocm-smi --showuse` is queried but does not provide utilization on this WSL system. No counters, measured
clock traces, power-cap telemetry or clock pinning. Record the SKU, HIP clock *property*, runtime and driver,
not a claim about realized clocks. Four warmups and one timed replay per mirrored slot, full poisoned-output
readback checked per replay outside events. Compare prepared A only; not packing cost. Per-replay checks can
perturb cache state and single-dispatch timings can include host jitter; the estimand is this checked protocol.

## CPU-only structural closure for ISA (12,6,0)

**D. No target price or enablement.** [Closure evidence](../graph/gfx1201-10/closure.json) and
[graph refusals](../graph/edits/codex-gfx1201-10-gfx1260.json). `TL/` here means
`projects/hipblaslt/tensilelite/`, `P/` means `TL/tensilelite/`. This tests *source* arithmetic and the current
host on mock problems, not a native capability table, accepted object, running kernel or actual hardware.

**V. Inputs.** `T/isa.py:FIXTURES,fixture,generate` uses `P/Tests/unit/test_TDMFuse.py:_isaWithGfx1250Caps`
and makes the same temporary alias in the rocisa cache, restoring it on exit. `G/closure.json:capabilities`
binds the four copied maps and the native module. `tools/feature_enable.py:load_states,edited_params` expands
logic defaults and invalidates stale derivations. `P/Tests/unit/emit_test_helpers.py:emit_asm` regenerates each
incumbent and edit for 12.5.0 and 12.6.0. Check the ISA and target directive, not a kernel name. The four
reference logic paths, hashes, indices and UIDs are in `G/closure.json:fixtures`; edits must keep MT and DU.
No scheduling workaround, new tile, native target assembly, HIP submission or timing.

| gfx1250 input, solution index | Generated source with borrowed capabilities | Decision |
|---|---|---|
| BF16 Equality 0 (GA2), 8 (GA3) | Both emit on 12.5.0, both reject `ScheduleIterAlg=4` on 12.6.0 | Stop at the base. Copying caps does not add a scheduler backend. |
| Grouped half GridBased 0, TDM, 256×128×128 | Base and SU=0 emit identical source **within** each ISA. Four-way GA2 and GA3 emit. Static Stream-K and dynamic stealing reject grouped persistent execution. | Verify index windows and reducer structure only. |
| Double GridBased 0, non-TDM, 8×16×4 | Base, four-way GA2 and static Stream-K emit. GA3 rejects double. Stealing requires `HasSAtomic`, absent in these caps. | Static SK derives GSU=0 (disable ordinary split; graph effective 1), `PartialsBuffer`, not permission to launch. |

**V.** See `P/SolutionStructs/Solution.py:1416,3349,3444,9290`, `T/closure.py:compare`,
`tools/graph_core.py:apply_edit`. Even admitted shapes do **not** imply whole-source parity: e.g. double base
reports `.vgpr_count` 39 vs 96 and the preload directive disappears (`fixtures.fp64.edits.base`). These are
header fields, not measured registers or occupancy. Two independent generations gave the same 16 emitted texts
after renaming only random 16-character `label_skipCBPreSignal_` and `..._LCL_` suffixes in first-use order
(`T/slices.py:assembly_id`, `P/Tests/unit/test_pure_gemm_arg_bit.py:_CLUSTER_BARRIER_HASH`). Only the GA2
Equality reference varied raw (five labels). Replacing all label tokens with one token also matched for all 16.

### Index windows: where the graph matches and where it does not

**V.** `T/slices.py:windows,Window.run,index_checks` interprets bounded excerpts of the actual generated
instructions, including branch, quotient correction and scalar carry. One representative lane for broadcast
integer operands, host reciprocal arithmetic at the indicated precision. Not a wave, synchronization or ISA
simulator. Unknown instructions in executed windows fail the check. `G/closure.json:fixtures` records window
digests and both sides of every counterexample. For **each** of grouped GA2, grouped GA3 and double GA2 on
**each** ISA, with PGR=2 and strided entry:

- 1,215 dispatches agree with `tools/graph_core.py:resident_pairs,wgm_tile`. On a 5×9 tile grid, decode the
  split **before** WGM. Test 1 part, 4 interleaved and 4 round-robin, WGM +1, +8 and −4 including short bands.
  `P/Components/GSU.py:GSUOn.graWorkGroup`, `P/Components/WorkGroupMappingAlgos.py:DefaultWGM`.
- 140 A/B origins, 140 increments and 70 local loop counts agree for whole DU tiles, including remainders.
  Advance by DU × element bytes × (coalesced ? 1 : parts) on these K-contiguous inputs. Coalesced splits
  start after all previous splits' assigned iterations. `tools/graph_core.py:split_starts_k`,
  `P/Components/GSU.py:GSUOn.computeLoadSrd,graIncrements,calculateLoopNumIter` and
  `P/KernelWriterAssembly.py:calculateLoopNumIterOffsetGsu`.
- 432 local-count rotations agree with `tools/graph_core.py:effective_su,stagger_j` for mappings 0/1/3/4,
  batch index zero, requests (count,shift) = (0,0), (32,0), (16,2). These are packed-field tests, **not**
  default values or claims that every override is frontend-reachable. `P/KernelWriterAssembly.py:declareStaggerParms`.

**V/D. Refuse the following transfers on both ISAs.**

1. **Tail-folded K:** grouped K=1600, DU=128, coalesced g=4. Generated split origins [0,512,896,1280]
   vs graph [0,384,768,1152]. The former uses 13 tiles (loops 4/3/3/3), the latter 12. For tile 3, count
   32, shift 0 the rotations are [3,1,1,1], not a shared 1. Double K=50 without folding matches the floor
   origin calculation; do not generalize to tail handling. `P/SolutionStructs/Solution.py:4984,5021`,
   `P/KernelWriterAssembly.py:calculateLoopNumIter`, `indices.partial_K`.
2. **One mask across unequal splits:** even K=13×DU without a tail gives [3,1,1,1] on both paths.
   `effective_su` deliberately returns the *largest* split mask. That is not a per-split rotation; using it
   for every resident pair gives 3 everywhere (`tools/graph_core.py:mechanism_state`, `indices.unequal_splits`).
3. **Batch driver:** at eight loops and tile (0,0), mapping 2, batch index 0 returns 7 vs graph 0.
   Mapping 3 at index 1 gives 0 vs 5. The generated batch term requires more than two batch indices, not
   simply a nonzero batch index (`P/KernelWriterAssembly.py:8537,8542`, `indices.batch_drivers`).

### Host packing, USO and reductions

**V.** `T/host.sh` builds the current host with device generation off. `T/host.cpp:main,reductions,obstacles`
uses a mock **gfx1250** processor (unit-test fixture as in `TL/tests/LaunchDimGuard_test.cpp:257`), fixed
stagger (mapping 1, count 16, shift 2) and a synthetic float problem. `T/closure.py:host_checks` compares
packed words, admission, actual `solve` argument fields and refusal tokens; no buffers are submitted to a GPU.
See `G/closure.json:host` and `TL/src/ContractionSolution.cpp` (symbols below).

- `calculateAutoStaggerU,calculateInternalArgs,calculateGroupedAutoStaggerU`: strict clears all stagger fields.
  On the 16×2 tile grid, column mode at g=1 re-aims **and caps** to 2 starts (`02020001`), while the graph
  re-aim alone keeps 16. At g=4 count 16 survives. Mixed grouped 0/2 keeps 16 with driver 0; 1/2 clears
  stagger in both orders. Reject an inferred packet where the single-problem count clamp matters. The forced
  1201 column arm in this experiment is not evidence for the host clamp.
- `uniformSummationOrderSupported,uniformSummationOrderLaunchObstacle`: modes 1/2 reject GA0/1 at g=4,
  admit GA2/3/4; g=1 admits all five. These agree with `tools/graph_core.py:accumulation,apply_edit` in
  this fixture. Handwritten admission requires declaration and no baked stagger. Nine grouped Stream-K
  refusals cover atomic fixup, initial CD strides, packed C0/C1, WaveSplitK, MX format/block/MI-K and zero
  grid. The graph's blanket exclusions are conservative, not a biconditional.
- At g=4, strict `solve` packs `0000c004`. GA2 returns main plus conversion (`gsu=4`), GA3 one invocation
  with the supplied synchronizer field (`TL/src/ContractionSolution.cpp:2566,5517,5540`). **Even null was
  serialized** in this mock GA3 call. Require a valid synchronizer separately. This does not demonstrate a
  reachable null launch through the product frontend. Selection is not a memory-safety proof.
- `T/closure.py:reduction`, `P/KernelHelperNaming.py:initConversionKernelObjects`, `P/Components/GSU.py:1243,1739,1913`:
  GA2 emits six grouped and two double conversion source variants with partial reads; the hashes match across
  ISAs. GA3 grouped emits no such helper, three synchronizer argument load sites, two device-scope returning
  atomic decrements and 32 read-add loop labels. These are **static sites**, not dynamic operation counts.
  WorkspaceCheck is [4,0,4] grouped, [8,0,4] double. Do not infer a qualified helper ABI, buffer sizing,
  fence correctness or progress from matching source landmarks. No transfer for auto-GSU, untested layouts,
  unqualified reducers or work stealing.

**V/D. Hardware row not ready in this tree.** At `117f0c31d76`, no `gfx1260` family under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full`, no native processor in
`TL/include/Tensile/AMDGPU.hpp:Processor` or `shared/origami/include/origami/hardware.hpp:architecture_t`.
`graph/graph-v2.json:arch.gfx1260` lacks public values for CU count, clock, peak rates, DRAM bandwidth,
bus width, MALL, L2, channels, granule and CU fill bytes/clock. `tools/graph_core.py:arch_of` refuses pricing.
Populate only from attributable public specifications; do not infer target constants from the mock, a sibling
SKU or these timings. This is S9.6 step 1 only; no rank, magnitude or hardware conclusion.
