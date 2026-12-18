# P6 — separating traversal setup from tile order on gfx1201

**Held-out W: removing setup explains the typical gain better than
changing tile order.** On 96 single-start incumbents, the median
latency change for WGM 8 → 1 was −2.83% (repeat −2.81%). With order
fixed, removing positive setup gave −2.98%; with setup fixed, changing
order gave +0.11%. The frozen dependency model beat both zero and issue
on first-pass error. But it called all 96 faster, only 33 resolved
faster, and all three resolved losses also had slower order-only
contrasts. **No dispatch, no L2 attribution.** See W3i for the paired
tests, controls, conditions and graph. This is not a USO recovery.

**Original CPU study (A–C): the 33-slot model is too small.**
On multi-start bodies its predicted change is −0.14% against −1.34%
observed; on the independent single-start panel, −0.51% against −2.63%.
The rest cannot be assigned to L2. Gains persist with unchanged modeled
miss traffic and even when concurrent sharing worsens. Those archives
alone did not justify changing the stock zero delta. See A1 for evidence.

**gfx1260:** the [native descriptor](../handoff/origami-gfx1260.md) can
reject impossible resource requests, not price a device. **Recovery:**
only one forced column word passed the stricter check in both runs. It
is *not* the word the guarded single-problem host rule would emit. No
two-axis recovery qualified. See B1 and C1.

Paths without `projects/` or `shared/` are relative to `polymorphic-tensile/`.
S1 (`dfcad6a9bee:notes/claude-steer-11.md`), S28 row 9 and S29
(`notes/claude-steer-10.md`) specify **CPU only** for A–C. W0 onward
is the separately authorized shadow experiment. No selection,
substitution, production dispatch or change to the structural graph.

## A. Attribution contract — exposed phase-10 data, before the replay

**CLAIM.** How far does the existing +8-only issue term go, and do
changes in concurrent reuse and modeled L2 misses point the same way as
the remainder? An answer reports the two mechanisms and their overlap,
including negative controls. A coefficient, a causal share inferred by
subtraction, or a better in-sample fit would **not** answer this question.
The labels and the phase-10 failures are already known
(`notes/codex-gfx1201-10.md`, results 2 and 3). This is not another
held-out trial. Do not reinterpret an unresolved label as a win.

**Decision before analysis.** On each unchanged body, set only
`WorkGroupMapping=1` from 8. Compare the signed after-minus-before cycles
and log ratios of stock, the frozen issue-only model and the archived
reuse/phase models separately. Stock predicts zero. For a verified
33-VALU window, the issue counterfactual is `−33 × timesteps ×
ceil(waves/2)` cycles under `tools/gfx1201_10/issue/estimate.cpp:estimate`.
It is prospective only on the 96 original issue cases. Do not add a fitted
multiplier or combine failed time bills. The other path is `WGM → tile
order → panels shared at the same K step → L2 requests/misses → time`.
Hold the incumbent's K rotation fixed per logical tile. Compute distinct
A and B panel bytes in the resident cohorts of Origami's trace, accounting
for rotation, clipped edge tiles and the last K step. This is a sharing
opportunity, **not** an observation that the hierarchy merges loads.

Report `observed log ratio − issue log ratio` against the signed changes
in distinct bytes and in Origami warm misses, including zero-change
groups. More bytes should correlate positively with this residual if the
corresponding locality mechanism dominates. Check signs, midrank
correlations, the clone placebo, body-resampled intervals (10,000 draws,
seed 1217) and repeat stability. Keep WGM multi-start (240), secondary
single-start (24) and the issue panel (96) separate. Do not treat the
last two as tile-order nulls. Direct attribution would need independent
variation of arithmetic and order, not just their common intervention.

**COMMAND.** Input pin `268675db651c93441d66d8cce1babe4f32e12e74`,
native Origami `43941be1dd518a18b62be68ca57557768a793f8b`, phase-10
WGM/issue forecasts `5549aed7a84` / `4e9f0ca677e`. From `polymorphic-tensile/`:

```sh
tools/gfx1201_10/cpu.sh -m gfx1201_10.traversal_score
tools/gfx1201_10/cpu.sh -m gfx1201_10.issue_score
tools/cpu11/replay.sh wgm --check
python3 -B tools/cpu11/attribute.py --check
python3 -B -m unittest discover -s tools/cpu11
```

The two new tools also take `--write` for initial artifact creation.
Pin the implementation on the session branch before running the diagnostic.
The CPU scripts mask `/dev/dxg` before importing HIP-linked modules.

**DONE by December 17, 2026, 23:30 PST.** Reproduce the two panels from
the registered packets, record a per-body offline trace and attribution
in `graph/cpu11/`, a non-enabling graph edit with evidence under
`graph/edits/`, this note and a future disjoint test design. Include the
signal and its limitations; no new price. Also plan a separate public-only
gfx1260 architecture entry and a guarded StaggerU/USO recovery update.

**Implementation pin.** S2 accepted A at `341c871e839`. The first
commit adding `tools/cpu11/native.py` and `attribute.py` is the replay
pin (`git log --diff-filter=A --format=%H -- tools/cpu11/native.py`).
Initial commands as above with `--write` instead of `--check` for new
products. No GPU contact. Normalize signed byte deltas for correlation
by the invariant requested A+B sector bytes; also partition by sign.

## A1. WGM attribution — December 17, 2026, CPU replay

**Verified inputs.** `G` = `graph/gfx1201-10/`, `W` = `graph/cpu11/`,
`T` = `tools/gfx1201_10/`, `O` = `shared/origami/src/origami/`.
`T/traversal_score.py:results` and `T/issue_score.py:results` reproduced
the two original scores, measurements and edits byte for byte. At
`72075b91cf6` the new replay and its `--check` reproduced
`W/wgm-work.jsonl:1–360`, `W/attribution.json:cohorts` and
`graph/edits/codex-cpu11-wgm.json`. `tools/cpu11/attribute.py:inputs`
checks the archived blobs at the input pin, replays **all 545** timed
receipts (353 WGM and 192 issue) with `T/traversal_receipt.py:replay`,
reconstructs each label from 18 mirrored blocks and checks the original
resolution. A primary and its repeat never count as two independent
bodies. These are prior measurements on the same local gfx1201 device,
not new launches. The SKU, clock *property*, noise, runtime, protocol and
timing caveats are in `G/{wgm,single}/scores.json:device,protocol` and
`notes/codex-gfx1201-10.md` results 2–3. No L2 counters or realized clocks.

**Verified edit.** `T/traversal_receipt.py:bindings` and
`tools/gfx1201_9/receipt.py:packet` check v3 bytes `0x08010008 →
0x08010001` at offset 8; every other byte is fixed. Grid, XCC=1,
group=32, GSU=LSU=batch=1 and the logical tile's stagger remain fixed.
`tools/cpu11/native.py:releases,trace` verifies release and body hashes,
serialized mapping, both dispatch permutations and both native endpoints.
The symbol only locates the linked bytes. This is a **natural** traversal
edit, not a stagger-off or strict-USO recovery. The unprotected axis still
differed on 224/240 at-risk primaries (`notes/codex-gfx1201-10.md`, result 2).

**Issue work [verified structure, modeled cycles].** `T/issue_decode.py:window`
follows the signed WGM tests and branch offsets in the linked body.
All 360 bodies (two window hashes) bypass 33 VALU instructions at +1,
including three `v_rcp_f64` instructions. The positive block also contains
22 `s_delay_alu` and three `s_wait_alu` sites on every body; site counts
are **not** elapsed cycles. See `W/wgm-work.jsonl:valu_slots,scalar`,
`T/issue_decode.py:VALU`, and `projects/hipblaslt/tensilelite/tensilelite/Components/WorkGroupMappingAlgos.py:DefaultWGM`.
The same physical kernel, not a replacement, supplies both endpoints.
The signed diagnostic is `Origami(+1) − [Origami(+8) + I]`, where
`I = 33 × ceil(grid/64) × ceil(waves/2)`. The unmodified cycle estimates
are equal in every pair. `T/issue/estimate.cpp:estimate` and
`tools/cpu11/native.py:endpoint` check the actual Origami step count,
issue geometry, exact sum, and the originally frozen issue endpoints
where available. At `1da9c0066ca` the first work replay stopped on
`G/single/predictions.jsonl:51`: subtracting the two rounded doubles
gives 857.9999999999854 for 858 integer slots. The fix checks the exact
forward addition **and** the archived subtraction. No fitted factor.

**Locality [offline model].** In `O/gemm_extensions.cpp:trace_panels`,
`WGM` permutes tiles in the `min(grid, 32 × CUOccupancy)` worker
window. Full requests sum `operand_t::access`'s 64-byte sectors,
including edge clipping. For each operand, sum those sectors once per
distinct `(panel index, K slice)` at a tick. Two full-slice sequences
with the same panel coincide iff their clamped starting phases agree:
adding the tick modulo the full iteration count is bijective. Thus each
distinct start pays the full traversal once per window, but the shared
unrotated tail pays once per panel. `tools/cpu11/panels.py:footprint`
uses `tools/graph_core.py:wgm_tile,stagger_j` and that identity;
`tools/cpu11/test_cpu11.py:tick_oracle` separately enumerates requests.
Native requested bytes agree on **720/720 endpoints** and are unchanged
within each pair. Distinct bytes are an idealized simultaneous-sharing
proxy, not evidence of broadcast or a replacement for requested bytes.
Origami's warm L2 misses and DRAM reads are separate, order-sensitive
model outputs (`G/{wgm,single}/predictions.jsonl:ends.*.traffic`).

**Archived measurements and model comparison.** Entries are `100 ×
expm1(median log ratio)`; residual = median of *per-body* observed minus
issue logs, then the same transform. Brackets are descriptive paired-body
95% bootstrap intervals, not prospective tests. `W/attribution.json`:
`cohorts.{multi,secondary,issue}.{median_log,median_log_ci95,issue,repeat}`.

| Population | Resolved | Observed | Issue cycles; change | Residual | A/A clone |
|---|---:|---:|---:|---:|---:|
| WGM multi | 12/240 | −1.339% [−1.77, −1.04] | −264; −0.139% | −1.181% [−1.62, −0.92] | +0.085% |
| WGM single (secondary) | 5/24 | −5.949% [−9.04, −3.05] | −693; −0.636% | −5.084% [−7.93, −2.45] | +0.082% |
| Issue single | 5/96 | −2.632% [−3.27, −1.86] | −396; −0.506% | −2.083% [−2.80, −1.43] | +0.006% |

The issue log scale is about 10%, 10% and 19% of the observed median
log scale respectively, **not** a causal share. A/A median intervals
all include zero. In the 80 multi-start repeats, first and second
medians were −1.32% and −1.50%; 45/80 faster twice before noise gates.
On the 96 issue bodies they were −2.63% and −2.93%; 69/96 faster twice.
No new individual resolution. Median absolute log errors (issue / serial
L2 / zero) are .02263 / .02405 / .02361 multi and .03289 / .03443 /
.03547 issue single. **Only** serial on multi and issue on the fresh 96
were the respective primary comparisons. Both failed against zero:
`G/{wgm,single}/scores.json:primary`. Do not promote the retrospective
issue result on multi.

**Which observation discriminates?** Midrank ρ, with resampled ties
reranked. Issue compares to the observed log ratio. For the other two,
positive means more bytes track a slower residual. Repeat uses only the
80 or 96 second measurements, not a pooled sample. The clone column
substitutes the A/A placebo as response. `W/attribution.json:cohorts.*.associations`,
`tools/cpu11/attribute.py:association,summarize`.

| Predictor | Multi ρ [95%] | Repeat / clone | Issue single ρ [95%] | Repeat / clone |
|---|---:|---:|---:|---:|
| Issue | .583 [.489, .666] | .492 / −.021 | .200 [−.034, .413] | .268 / .035 |
| Δdistinct / requested | −.287 [−.397, −.170] | −.084 / .138 | −.122 [−.300, .066] | −.203 / .110 |
| Δwarm misses / requested | .169 [.043, .292] | −.091 / −.085 | .077 [−.113, .266] | .051 / −.031 |

- Multi: 100 lower-distinct bodies had median residual −0.83%, but
  **93 higher-distinct** bodies had −2.69%. Only 84/193 moves have the
  hypothesized residual sign. The issue panel likewise has 86 increases
  vs 10 decreases; 28/96 signs agree. Do not credit less simultaneous
  traffic for the general gain. Nor does this identify a *negative* price.
- Warm misses have a small positive primary association on multi; it
  changes sign on repeats. 117 unchanged-miss bodies have median residual
  −2.01%. Holding modeled misses, DRAM reads and concentration all fixed
  leaves 109 multi (−2.28%) and 29 issue single (−2.92%). Requiring both
  distinct operand counts fixed as well leaves 45 multi (−0.63%) but
  **zero** issue single. `W/attribution.json:cohorts.*.{distinct,misses,lower_flat,model_flat}`.

**Inference.** Issue work predicts some order, especially on the broad
multi-start panel. It also scales with grid length and the stock time
denominator. The locality signals neither consistently explain the
residual nor rule out actual locality effects. Every treatment changes
work and traversal together; even a proxy-null group is not a hardware null.
Missing dependency latency, real cache sharing, dispatch order and
host/event jitter remain possible. Do not label the unaccounted 81–90%
as L2. Record the two edges separately, keep stock Δ=0 cycles and leave
the new locality weight **unset**. No scheduling or library changes.

### What would settle it [future design only]

After explicit device reauthorization, register one fresh exact, static,
single-part v3 cohort per start regime, at least 96 different bodies
each. Exclude the union of prior registrations, aliases, calibration and
refusals by release index, UID, symbol hash, padded and unpadded body.
Wait for fresh library coverage if short; the old single-start draw alone
left at most 47 bodies in its screened pool (`G/single/inventory.json:pool_codes,sampled_codes`).
Do not recycle them across the calibration and test halves.

For identification add one guarded shadow arm **on the same body**:
execute +8 setup but feed the saved identity coordinates to the kernel.
Compare +8 vs shadow (order with work held), shadow vs +1 (work with
order held), and the natural total. Equalize save/restore instructions
and resource allocation, verify linked paths and packet differences,
and require unchanged D and protected axes. Refuse if the control itself
changes occupancy or cannot reproduce natural endpoints within noise.
Test first on separate, exposed controls; no charge calibrated on any
evaluation labels. Freeze one analytical time hypothesis, zero, stock,
issue and all contrasts, masks and denominators with ptq and a pushed
hash **before** any corresponding timing. Independent evaluator, label
commit then reveal, randomized mirrors and full repeats. Primary by
regime: the paired 95% upper bound on the difference of median absolute
log errors of the total vs zero must be below zero, with the same check
vs issue alone for a proposed locality term. Record sign, rank, S9.3
resolution, shadow contrasts and A/A separately. An estimator pass is
not S9.4 dispatch permission. No workstation counters.

## B. Architecture contract — no device inference

**CLAIM.** Can Origami describe the *public compiler target* gfx1260,
perform useful CPU resource checks and still reject a performance request?
An answer is a typed native entry with a pinned source for each known
field, a negative test for unknown performance inputs, and a CPU mock of
same-incumbent structural edits. A fabricated CU count, an alias to a
priced target, or a reachable scoring path on missing constants fails.
Use the public LLVM change `7e97a27c1db257c2e994ca5122b5c7fecd121332`.
Ship the product series as portable patches in `handoff/origami-gfx1260/`,
applied and tested on the pinned Origami source in a scratch directory.
This keeps session commits scoped to `polymorphic-tensile/` without
requiring changes to the live selector, bindings or the canonical graph.

**COMMAND.** Input pin `268675db651c93441d66d8cce1babe4f32e12e74`.
`tools/cpu11/replay.sh gfx1260 --check` from `polymorphic-tensile/`
under the same device guard; `--write` creates the first mock record.
Pin the implementation before running. **DONE by December 18, 02:30 PST**:
native entry, native tests, CPU replay, source table, refusal edit,
handoff costs/limits and evidence. No architecture transfer of pricing.

## B1. A compiler target, not a device model

**Verified public inputs.** S4 accepted B/C. Pinned `llvm/llvm-project`
commit `7e97a27c1db257c2e994ca5122b5c7fecd121332` (December 17, 2026).
Rechecked the six raw files against `tools/cpu11/gfx1260.py:SOURCES`.
`L/` = `llvm/lib/Target/AMDGPU/`, `F` = `L/GCNFeatures.td`, `U` =
`llvm/docs/AMDGPUUsage.md`, `P` = `llvm/include/llvm/TargetParser/AMDGPUTargetParser.h`,
`B` = `L/Utils/AMDGPUBaseInfo.cpp`. The inheritance matters: `F:2834–2836`
defines `FeatureISAVersion12_60` from **12_5_Generic minus RequiresCOV6**;
`F:2805–2806` includes `12_50_Common`. This is **not** permission to copy
the gfx1250 product, ABI, instruction map or speed model. Each entry below
is a default or limit of this revision of the compiler, not a measurement.

| Descriptor field | Public value | LLVM table / definition at that commit |
|---|---:|---|
| Name, ISA tuple | `gfx1260`, `[12,6,0]` | `L/GCNProcessors.td:323–325` `GFX1260`; `U:1221–1236` AMDGPU processors, `amdgpu12.60`, product TBA |
| ELF machine field | `0x60` | `llvm/include/llvm/BinaryFormat/ELF.h:652` `EF_AMDGPU_MACH_AMDGCN_GFX1260`; `U:4419–4421` |
| Default wavefront | 32 threads | `F:2589` `FeatureWavefrontSize32`; `B:1187–1193` `getWavefrontSize` |
| Maximum addressable LDS | 327680 B | `F:2809` `FeatureAddressableLocalMemorySize327680`; `P:202–214`, `B:1240–1245` distinguish the mode's allocation limit |
| LDS allocation unit | 2048 B | `F:2810` `FeatureLDSAllocGranularity2048`; `P:249–251` |
| LDS encoding unit | 2048 B | `F:2811` `FeatureLDSEncodingGranularity2048`; `P:253–257` |
| LDS banks | 64 | `F:2812,441–451` `FeatureLDSBankCount64`, not memory channels |
| VMEM data-cache line | 128 B | `F:2821,475–482` `FeatureDataCacheLineSize128`, **not** L2, DRAM striping or the trace sector |
| Addressable architectural VGPRs at wave32 | 1024 | `F:2582,2589` `FeatureVGPRMSBs` + wave32; `B:1417–1422` `getAddressableNumArchVGPRs`, not RF capacity |
| Workgroup clusters | true | `F:2659,1716–1718` `FeatureClusters`; `U:1226–1229` |

**Design.** `handoff/origami-gfx1260/0001-target.patch` adds a typed
`hardware_t::get_unpriced_architecture` entry to `shared/origami/include/origami/hardware.hpp`.
It cannot construct a `hardware_t`. In `shared/origami/src/origami/hardware.cpp:136–160,194–228`,
every non-sentinel enum is treated as supported or used to build a timed
model. `hardware.hpp:get_arch_constants` even has a nonempty fallback.
Do not extend that enum, call the fallback or fill the graph's hardware
template with compiler features. With no sourced topology, cache
capacities, clocks, bandwidths, issue or latency model, the prediction
for either end and their difference is **null**, not zero.

**Precommitted CPU check.** From the first commit adding
`tools/cpu11/mock.cpp`, run `LLVM_SNAPSHOT="$HOME/pt-data/codex-cpu11"
tools/cpu11/replay.sh gfx1260 --write` and then `--check` (the optional
directory holds the six raw files by basename). `tools/cpu11/gfx1260.py:replay`
uses `G/closure.json:fixtures.grouped` as a borrowed **source** fixture,
never a serialized launch. At synthetic `1280×1408×8192` (5×11 full
tiles, 64 K iterations), expect 55 unique WGM8 coordinates including
the short last slab. For the same source `remove_node(StaggerU)` should
leave waves and rounded LDS unchanged and reduce the distinct initial K
iterations from five to one (`tools/graph_core.py:effective_su,stagger_j`).
Require all resource-negative inputs and device pricing to refuse.

**Verified CPU results at `c1797e7f932`.** Two clean, masked, host-only
builds passed **255/255** Origami tests each (two new cases, 31 assertions).
Same mock digest `a3227aaed10d` on write and check. The source in
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/`
plus `W/gfx1260-mock.json:fixture.source` supplies the UID, index, LDS
and workgroup (`:168,259,279–284,338–341` of that YAML). Source slot 0
has 128 threads = four default waves and 229376 B = 112 allocation units.
The 1020 VGPR count is from the **borrowed-capability** header in
`G/closure.json:fixtures.grouped.edits.base.proposed.header_vgpr_count`,
not an allocation observation or evidence that the target will compile.
The old scheduler rejection remains (`G/closure.json:capabilities.scheduler`).

`tools/cpu11/mock.cpp:main`, linked to patched Origami, rejects the fake
device, checks the resource request and calls `O/gemm.cpp:wgm_to_grid`.
`tools/cpu11/gfx1260.py:decode,phases` checked all 55 coordinates and
the graph's five starts → one. Wave 0/64, partial waves, over-limit LDS,
over-limit VGPRs and a nonfixture XCC map all failed this **mock's**
guard (`W/gfx1260-mock.json:fixture.refused_mutations`). No assertion
that those are the device's rejection modes. Same-body time delta remains
unset: `graph/edits/codex-cpu11-gfx1260.json`. The [handoff](../handoff/origami-gfx1260.md)
lists the three local product commits, portable series, tests and costs.

## C. Pattern contract — recovery evidence, not a selector

**CLAIM.** Can an edit consumer distinguish a one-axis alternative to
removal, a packed two-axis recovery and a target refusal? Match the
registered phase-10 proposals to measured primary and confirmation
outcomes. Record requirements, direct and incumbent comparisons, costs,
and non-transfer guards. WGM-only data cannot validate USO recovery.
An answer never picks the fastest observed arm or grants enablement.

**COMMAND.** Input pin as in B. Run `python3 -B tools/cpu11/patterns.py
--check` (`--write` first), `python3 -B -m unittest discover -s tools/cpu11`,
and `unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec orchestration/bin/ptgate smoke'`.
**DONE by December 18, 06:00 PST**: machine-readable rules in `graph/edits/`,
test evidence, the final note and history audit. Never update the frozen
phase-10 publications in place.

**C replay pin and scope.** Use the first commit adding
`tools/cpu11/patterns.py`. Reuse `T/score.py:results,recover` and
`T/confirm_score.py:results` without pooling. Compare only frozen arms:
assigned, and separately the losses under their registered trigger. The
trigger is **strict**, not a new direct comparison against `remove`.
As a diagnostic require loss and direct win to clear in the same direction
twice and the stricter recovery check to pass independently in both runs
using the original between terms. Do not redefine the released gates.
Check where `tools/graph_core.py:e1_start_count` would rewrite a column
word **conditional** on the host single-problem predicates; no inference
of an unrecorded launch. Refuse all performance transfer to gfx1260.

## C1. Remove stagger → replace its spread duty, not the incumbent

**Verified scope.** Replay pin `25b845db429`, original forecast `d19955a9e48`,
timing release `9c353c5bb32`, full-repeat contract `05c5da2f929`.
`tools/cpu11/patterns.py:bind,replay` reproduced both sets of labels and
scores byte for byte. `T/audit.py:prefix`, `T/confirm.py:prepare` and
`tools/gfx1201_9/{score.py:replay,receipt.py:packet,decode}` checked
the 356 primary/replica and 264 confirmation receipts, including the
pointer-free v3 bytes, remap images and output digests. `W/uso.json`
records both score hashes and `graph/edits/codex-cpu11-uso.json` records
the rules. No changes to the frozen phase-10 panels or canonical graph.

**Structural distinction.** `tools/graph_core.py:apply_edit,V2_EDGES`:
`remove_node(StaggerU)` clears SU alone; adding strict USO also clears
mapping and shift. On **239/240** active bodies the words differ, yet
`remove` and `strict` matched D bitwise for every gated input. Median
remove/strict change +0.046%, zero resolved differences (`W/uso.json:contrasts,active_remove_word_not_strict`,
`G/scores.json:active.remove/strict`). Neither bitwise equality nor this
null result justifies inventing an unregistered recovery/remove timing.

**Alternatives, not a menu.** `tools/gfx1201_9/predict.py:OPS,design`,
`tools/gfx1201_9/panel.py:recovery`. Static exact gfx1201 v3, batch,
GSU and LSU 1, WGM8, XCC1 group32. Each of 240 distinct multi-start
bodies had one prespecified recovery. The 24 single-start controls had
none. A required **literal** removal or both-axis USO rules out all of
the first three rows below. Those edits start instead from the natural
incumbent; appending a re-aim to a zero SU does not restore spread.

| Prescribed edit after a strict loss | Assigned | Losses, released → full | Direct wins, released → full | Stricter passes, released → full | Direct median %, serial forecast / observed |
|---|---:|---:|---:|---:|---:|
| Need columns only: WG1 → WG0, keep SU and shift | 178 | 12 → 12 | 10 → 11 | 4 → 5 | 0 / +0.102 |
| Need rows only: WG0 → WG1, keep SU and shift | 34 | 5 → 5 | 0 → 0 | 0 → 0 | 0 / −0.301 |
| Columns only: WG0 with SU=8 for eight N tiles and >8 available M starts | 16 | 0 → 0 | 0 → 0 | 0 → 0 | 0 / −0.398 |
| Keep strict: add StripA with 256 B panel gap | 12 | 4 → 5 | 4 → 5 | 0 → 0 | −0.00957 / −9.621 |
| Keep strict: PanelPitchA gap alone, same 12, ablation only | 12 | 4 → 5 | 3 → 4 | 0 → 0 | −0.00893 / −6.570 |

**Archived measurements.** `W/uso.json:recovery.*.{assigned,losses,released,full}`.
Medians are `100 × expm1(median log ratio)` on **all assigned** bodies,
direct = edit/strict. The losses column is the denominator for wins and
passes, not for those medians. `T/score.py:recover` requires a resolved
direct win, parity inside the floor or faster vs on, three log floors
≤.03 and absolute clone median ≤.01. S8 replaces only small-effect
confirmation, not the primary values. No gains qualify for S9.4. Stock
and default traffic predict zero throughout. The serial-L2 numbers are
frozen diagnostics; the primary error difference vs zero is −.000378 log
[−.002091, +.001807]. Do not fit the observed benefits back into the graph.

- The on arm broke its unprotected axis on 227/240, column-only on
  198/204, row-only on 32/36 and cap8 on 16/16. **No protected-axis
  failures** (`W/uso.json:gates`, all primary arms including controls).
  This tests row/column equality, not a run-to-run stochastic mechanism.
- For the four original packed losses, median StripA/strict was −11.39%
  vs a −0.0082% serial forecast; median StripA/on was −0.48%. Its
  .070271 direct between floor alone precludes the stricter check
  (`G/scores.json:between.strip/strict`). This is not proof of parity.
  `W/uso.json:prepared`, `G/remap.json`, `tools/gfx1201_9/record.py:gates`:
  panel / strip add 5 / 7 instructions and 16 / 32 linked bytes before
  terminal padding. A storage increases 512–5888 B (median 1792 B).
  Only prepared full tiles with K-contiguous A and the recorded load,
  stride and alignment guards qualify. Packing was **outside** the event;
  end-to-end time stays unset. Cap8 vs *uncapped column* is a separate
  trigger: three losses, one direct win, zero stricter passes. No cap2 claim.

**Diagnostic: check the word before transferring even one recovery.**
Only `r228` cleared the loss and direct-win floors twice and met the
stricter check in both runs (`tools/cpu11/patterns.py:report,regrade`,
`W/uso.json:recovery.col.clean_in_both`). It is an S8-only confirmation,
not one of the original four. `G/{panel,predictions,measurements}.jsonl:229`
and `G/confirm/comparisons.jsonl:229`: strict/on logs +.03546 / +.03549,
forced column/strict −.02268 / −.02397, column/on +.01099 / +.01212
inside .02040. No replacement of the primary with a faster second label.

The pinned words were `0x22200001` on, `0x00000001` strict and
`0x02200001` column. **Conditional deduction**, not a host observation:
for the single, nonpersistent, one-index, exact-K, no-A2A, no-override
path, `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1718–1774`
and `tools/graph_core.py:e1_start_count` give 32 effective starts, four
N tiles and 32 M tiles. Keep four starts, so column would be `0x02040001`.
Across the 204 active natural WG1 cases the conditional rule would cap
36 words (6 to 4, 27 to 8, 3 to 16), including all 16 cap8 assignments
and **three of the five** full stricter column passes. `W/uso.json:conditional_host_su,cap8_matches`;
`graph/edits/codex-cpu11-uso.json:column_word_guard`. Refuse transfer
unless actual serialized words match. No measured cap4 delta for `r228`.

**gfx1260 decision.** Carry only the questions, not effects or weights.
`graph/edits/codex-cpu11-uso1260.json` ties each refusal to B1 and
`graph/edits/codex-gfx1201-10-gfx1260.json:refuse`: no verified target
launch, reducer or pricing inputs. Keep split, tail, grouped, work-stealing
and scheduler obstacles; no extrapolation from a borrowed source probe.

## W0. Relaunch contract — supply first, no measurements

**Steering and scope.** `33a52546ac3:notes/claude-steer-11.md:S9 D14`
and the relaunch authorize W after device reauthorization at 20:58 PST.
Sections A–C above remain the original CPU study. W is separate. I build
the same-body instrument and forecasts. **Request to eval11:** own any
registration, timed held-out runs and P7 commitment/disclosure. Do not
register yet. GF has priority. No pool, counters, tuning or dispatch.

**CLAIM.** Are there ≥96 never-exposed, independent gfx1201 incumbents
*per start regime* on which WGM 8 → 1 changes both work and tile order?
Count a body once, not its many keys. In the A1 population require the
12 exact FP16/BF16 tables, batch one, static v3 non-SFC, stored GSU and
LSU one, natural stagger, old WGM word, two nontrivial tile axes and an
exact reference. Separate single from multiple initial K slices. Report
the original work envelope (`T/single.py:classify`), then screen without
its **lower** FLOP cutoff: short kernels are relevant to setup. Keep
upper work, storage and numerical guards. Report the structural ceiling
without budget caps separately, not as support. No borrowing automatic
GSU from GF, identity permutations, larger batches or old controls. Show
other GridBased families separately if the existing interface is short.
No count based on kernel-name substrings. No draw on the basis of prices.

**COMMAND.** Base `9c3ef857160b532237060bf96ed282b2850b01e6`; use
`a49009750c2:graph/eval11/local-history.json` (E22, prior registrations,
refusals, aliases, A and calibration) and `16ac9587cf1:graph/add11/`
(G1 pilot and reserve GF supply). Verify release and text, close aliases,
and block problems too. Compute independent body/problem capacity by
maximum matching, with a separate pre-GF upper bound. Recheck against
the actual GF registration before admitting anything. From this directory
at the first commit adding `tools/cpu11/supply.py`:

```sh
tools/gfx1201_10/cpu.sh -m cpu11.supply --write
tools/gfx1201_10/cpu.sh -m cpu11.supply --check
tools/gfx1201_10/cpu.sh -m unittest discover -s tools/cpu11
```

**DONE.** Push the screen, counts and refusals in `graph/cpu11/`,
including graph consequences. If short, refuse that regime; no recycling
or smaller held-out test. If supported, pin W1 exposed controls before
opening W with eval11. Even on shortage, check whether the same-body
shadow can be built and verified on exposed controls. No device timings
under W0. First results by December 18, 2026, 01:30 PST, final by 06:00.

### W0 result [CPU, not a registration]

S12 acknowledged. Contract `741ad03b52a`, implementation `48baee8a6f5`,
write and check SHA-256 `a29afa5dbdcb…`. `tools/cpu11/supply.py:history`
replayed E22's six-set closure, including A1 and the 12 G1 pilots, then
reserved **all** 2,775 G1 support keys, not just those GF draws. This
last step is conservative. `graph/cpu11/w-supply.json:inputs.masks`:
6,619 blocked indices, 4,882 unpadded texts, 3,965 problem signatures.
`supply.py:classification,candidates` checks all 96,096 keys against the
12 YAMLs and release manifests (`T/single.py:register`, `G/single/inventory.json:tables`).
On nontrivial axes the first non-origin tile changes coordinates. Both
arms leave the logical tile's rotation unchanged. The linked path and
launch still need proof.

| Maximal disjoint body/problem pairs | E22 multi / single | Reserving GF multi / single |
|---|---:|---:|
| Phase-10 work envelope | 0 / 9 | 0 / 8 |
| W: also admit <2²⁸ FLOPs | 60 / 274 | 43 / 266 |
| Even ignoring upper resource limits | 62 / 274 | 45 / 266 |

`supply.py:closure,capacity,coverage`, `w-supply.json:limits`: maximum
bipartite matching, each column independently, *before* path checks.
The 997 surviving W single keys have 464 texts and 479 problems, not 464
independent pairs. **Refuse multi**, even the pre-GF ceiling is below
96. No pooling with different ABIs. Outside the typed frame, `:outside`
finds only 34 multi and 37 single matches in 30 more GridBased tables,
and 24 multi, zero single in 40 Equality tables (structural only, not
launch support). A short-work single test is plausible, **not** a
replication on the old long-work distribution.

## W1. Shadow identification contract [before controls and registration]

**CLAIM to steering and eval11.** Single only, 96 distinct bodies and
problems if supported. Seed 11008. First verify the instrument on the
four **exposed** `G/single/panel.jsonl:1–4` bodies in order and repeat
all four. Do the two instrumented endpoints reproduce the originals
within paired noise? Does removing setup with traversal held explain
the direction and size of the natural change better than changing order
with setup held? Order is **not** a measurement of L2. A failed shadow,
an underfilled panel, or arithmetic on two unguarded endpoints cannot
answer. No fitting to any pilot or W label. No permission to dispatch.

**Intervention.** N, B = native +8, +1. G, H, J = one instrumented copy
of that same incumbent, with +8, shadow (+8 work, +1 coordinates), +1.
U = exact N clone. Only H gets an experimental private marker in the
low half of the traversal word; it must never reach the normal body.
Save both original tile coordinates; execute the unchanged positive
block for G and H; select the saved pair for H. Same saves, selects,
allocation and descriptor for all three. Restrict to the pinned, proved
instruction window. Refuse if storage, branch targets, live registers,
WGM dataflow or protected axes cannot be checked. Compare serialized
packets, grid, module identity, D bytes on all fills and both poisons.
No negative-WGM support or installable module. Untimed before timed.

**Freeze for both stages.** Each contrast is log(after/before), with
signed cycle differences. B/N natural (primary), J/G guarded, H/G
order-only, J/H work-only, G/N and J/B controls, U/N placebo. In every
mirrored block the two guarded components sum to J/G; do **not** force
their separately estimated medians to add. No effect-size filtering.
Zero and stock comparators; issue = A1's 33-slot bill. One *hypothesis*
for total: Origami's existing warm traffic endpoint **plus**, only on a
positive setup path, `max(issue work, 462 × ceil(grid/resident_workers))`.
H pays +8 work but uses +1 traffic. Model the three repeated FP64
division sequences as serialized on one exposed wave per resident
cohort, not on every wave; the other operand conversion can overlap.
This includes neither an independently added serial-L2 penalty nor a
fitted traversal factor. Compare with issue too. A total improvement
does not itself validate either component.

**Constants [compiler assumptions, not device evidence].** LLVM
`7e97a27c1db257c2e994ca5122b5c7fecd121332`, `L/` as in B1.
`GCNProcessors.td:301–303` binds gfx1201 to `GFX12SpeedModel`.
`SISchedule.td:128–134,443–455` defines latency, not throughput:
`WriteDoubleCvt` 38, `WriteTrans64` 40, `WriteDoubleAdd` 38.
`VOP1Instructions.td:274–294,365–370` maps both U32/F64 conversions
and the reciprocal; `VOP3Instructions.td:203–220` maps `V_MUL_F64`.
Three chains × (38 + 40 + 38 + 38) = 462. This is **not** a claim
of 462 measured cycles or an exact critical path. Overlap with other
work may hide it. Use `O/gemm_extensions.cpp:trace_panels`'s native
resident count and `T/issue/estimate.cpp:estimate` unchanged.

**Protocol.** Extend the checked WGM event probe, not a parallel timing
harness. One complete `tools/gfx1201_9/receipt.py:schedule(6)` rotated
and mirrored cycle (12 blocks, 144 slots per pass), four checked warmups
then one checked event per slot. Randomize the initial order by seeded
hash. Full fresh-process repeat after the first-pass barrier. Per pass
take the median of block log contrasts on the two mirror centers. Within
floor as in `T/traversal_score.py:measure` for the respective arms,
including clone SD and median absolute clone. Between by contrast:
max(.035 log, leave-one-body-out median absolute first/repeat gap).
For S9.3 require magnitude above both floors; below 3% require the
same resolved sign independently on repeat. **Control refusal:** any
G/N or J/B endpoint shift exceeding both floors in the same direction
on both passes, or an absolute panel median shift above .035 in the
same direction on both, invalidates identification. Report all primary
errors regardless; do not delete the noisy cases. Imprecision is not
equivalence. Require complete gates, passes and controls, then the A1
paired-bootstrap upper bound <0 vs **both** zero and issue on all 96
first-pass B/N labels, 10,000 paired draws, seed 11008. Secondary:
guarded components, clone, endpoint controls, first vs repeat, sign,
rank, resolution, S9.4, K and work-envelope margins; no procurement of
new coefficients. No claim beyond the tested short-work distribution.

**COMMAND/DONE.** Base as W0, plus `2c607a49e9f:graph/eval11/gf-plan.json`.
At the first implementation commits for the following tools, from
`polymorphic-tensile/`, masked and with sources verified:

```sh
tools/cpu11/shadow.sh support --write
tools/cpu11/shadow.sh support --check
tools/cpu11/shadow.sh controls --write
tools/cpu11/shadow.sh controls --check
tools/gfx1201_10/cpu.sh -m unittest discover -s tools/cpu11
```

Pin the probe, exact invocation, controls, individual predictions and
all contrasts with ptq and push **before timing**, then request local
pilot time through steering. Stop on re-ban or interference. No outcome
reports during other open P7 forecasts. Controls before registration;
eval11 owns held-out P7, timing and scoring. Request 96 single-start
matches from the supported roster, all 96 repeated. I'll publish all W
predictions within 45 minutes of registration. Deliver replay, graph
decision, evidence and limits by the W0 deadlines.

## W2. Linux counter contract for burst11 [S13, before profiling]

**CLAIM.** On the four already exposed controls only, can we verify the
change in work and separate *measured* GL2 misses and outbound requests
under the same work (H/G) from changes with the same order (J/H)?
Forecast **before** any counter or event runs: same grids and waves,
33 fewer positive-block VALU instructions per launched wave in B/N and
J/H, none in H/G. This is a decoded instruction count, not necessarily
the increment of a particular PMU event. Use W1's two native traffic
endpoints, H at +1, as the directional miss/traffic hypothesis, not as
a conversion factor for a counter. No new coefficient. Device and SKU
specific; do not pool timings, use profiled timestamps as performance
labels, or transfer a threshold to the workstation.

**Inputs.** `G/single/panel.jsonl:1–4` at `9c3ef857160`, in order
`s000,s001,s002,s003` (NN HSS, NT BSS, TT HSS, TT BBS). All four are
single-start with an exact bias launch. Use their pinned release files
from `G/single/inventory.json:tables` and private copies made by
`tools/cpu11/support.py:controls`, not generated objects chosen by
name. `tools/cpu11/instrument.py:link` at `f2be5773db2` proves the
instrument using the original linked bytes. **For burst11:** prefer
staging those exact manifests, code objects, mapping/UID/lazy files and
four private images as data for the 7.1 host build. No published code
objects. If a rebuild changes identities, **stop**, report the mismatch
and ask for a separate byte/path proof before using a new body. No new
solutions or W holdouts. The module path and argv will be available in
the frozen W1 inputs with a relocatable data root.

**COMMAND for burst11.** Use your scheduled exclusive Linux gfx1201
compute job, 7.1 host build and `ptq` receipts. The probe is the
`T/wgm_build.sh` event gate with `tools/cpu11/shadow.patch` applied to
`events.cpp` and `tools/gfx1201_9/staging.hpp`. Recompile with the
target host libraries and includes. Record source, binary, manifest,
module and device digests. Request the target's *listed* raw events
only, with `rocprofv3 --pmc <compatible-group> -- <probe> <argv...>`
and the frozen stdin. Split groups into separate complete invocations
as required. No counter calls on the workstation. Suggested names from
the **local** SDK `share/rocprofiler-sdk/counter_defs.yaml` gfx1201
entries (not claims about the target):

1. `GL2C_HIT`, `GL2C_MISS` (968, 1108) together if possible.
2. `GL2C_EA_RDREQ` (697), then `_32B`, `_64B`, `_128B` variants
   (760, 804, 716) if available, `GL2C_EA_WRREQ` (883) as a check.
   This is the requested TCC→EA analogue; don't substitute MI300X
   counter names. No byte conversion without complete size semantics.
3. `SQ_WAVES`, `SQ_INSTS_VALU` (5166, 3856); optional `SQ_INSTS_SALU`
   (3670) and `SQC_ICACHE_MISSES` (2856). Save definitions, raw values
   and dimensions. Never sum a derived aggregate a second time. Refuse
   missing, partial or advisory-only measurements rather than use zeros.

**Protocol and DONE.** First run the five-arm untimed gate. Reject any
different pick, v3 launch bytes, geometry, body/module, output, axis,
missing pass or unexplained dispatch. Two **unprofiled** exposed event
passes, fresh processes, gate→first→repeat barriers across all four,
W1 controls and .035 floor unchanged. I supply the pilot freeze and
reader. Separate counter mode (no events): per case, each counter group
in first and repeat order, omit the initial 40 gate dispatches (four
fills × five arms × two poisons); then 144 mirrored slots in the W1
order. Keep the fifth checked mixed launch after four warmups in each
slot. Require exactly 760 dispatches, same process, grid and bindings;
join by dispatch ordinal and frozen schedule, **not** kernel name. U is
an exact clone of N. Report medians of paired mirror-center differences
by body/pass for all seven W1 contrasts. Compare H/G to J/H and to U/N,
G/N and J/B; require stable direction and a shift exceeding the absolute
control shifts in both passes for directional evidence. No controlled
shift is not equivalence. Save raw files privately; return sanitized
stdout/stderr and per-dispatch sums or refusals, hashes, identities,
SKU/CU/runtime/clocks/cap and time boundaries. Please pin the actual
7.1 commands and list before running. If resources are short prioritize
gate and event controls, GL2 pair, EA reads, then SQ. P7 applies.

### W1 implementation and interface [before live controls]

`tools/cpu11/` is `C/` below. At `f2be5773db2`, `C/support.py:screen,gf`
rechecked the W0 masks against all 229 GF registrations. No new exclusion.
`W/w-support.json:capacity,lengths,reasons` and `W/w-paths.jsonl`:
439/510 release indices have the exact supported window, 71 refused
(other instruction window). **837 keys, 397 body texts, 365 problems,
236 independent matches** after proof, at most eight in the original
envelope. `W/w-supply.jsonl` is the complete eligible roster, not an
evaluation draw or a list of prices. Joins use `index` (alias
`solution_index`) and the saved text identities. UID here is the YAML
token; `tools/detaxis/packet.py:uid_number` converts it to the release
decimal. `id` is stable per (index, shape). `problem` is blind to dtype.
**Eval11:** draw 96 distinct bodies and problems, keep these IDs, and
send the ordered list plus the SHA-256 of this roster, paths and jobs.
No registration before pilot clearance.

`C/instrument.py:original,replace,confirm,link` checks every linked byte
against the pinned release and restores every edited slice to check that
the rest of the ELF, including descriptors, is byte identical. Only the
728-byte region from the single signed WGM decode to its join changes,
in a private unbundled copy. No writes to the release. Offset 8 loads
into s11; prior right shifts by 16 and 22 discard the marker. In this
one window, save s[2:3] in s[22:23], clear the high nibble of the low
byte by masking to 15, and take the direct positive branch only for 8.
The original 356 bytes of positive arithmetic move from +372 to +352,
unchanged. At +708 test bit 4 of s11, select saved coordinates for H
only, clear that bit and wait before the join. Negative input is **not**
supported; the wire admits only low bytes 8, 1 and 24. All three guarded
arms pay for the same saves, selects and waits. Moving a block may
affect fetch; this is why G/N and J/B are required controls.

`C/instrument.py:liveness` follows both direct successors and revisits a
PC if live state changes. Reject a read of a save before overwrite, an
unproved use of incoming SCC or indirect control with live saves. Initial
static check rejected three delayed join waits and one loop. The final
patch has its own trailing wait; paths through loops reach a fixed point.
The four exposed bodies all passed that check before timing. Tests in
`C/test_instrument.py` include a use reached only on a branch and a
hidden use inside a register range.

**Shared wire, not a second harness.** `C/build.sh` builds under the
device mask. `C/shadow.patch` extends the existing checked event probe.
On the workstation `~/pt-data/codex-cpu11/w1/shadow/` holds the sources
`events.cpp`, `staging.hpp` and local binary `pt9events`. For Linux
recompile those two sources with the target `hipcc`, `-O2 -std=c++17
--offload-arch=gfx1201 -DROCM_USE_FLOAT16`, project and ROCm includes,
`-lhipblaslt -ldl -lcrypto`. `~/pt-data/codex-cpu11/w1/private/` holds
the hash-named images. Use **only** `W/w-support.json:exposed` images
for burst11; eval11 uses the separate images in `:images`. Binary and
data paths stay out of the command digest. From `polymorphic-tensile/`,
`PYTHONPATH=tools:tools/demand`, import `cpu11.wire`. `job(case,proof)`
returns `argv` excluding the binary, the relative `image` digest,
`stdin[phase]` and `order[phase]`. Run with `cwd` the private image
directory; use the checked host and device library env plus
`PT_AXIS_LOCKED=1`; add `PT9_EVENTS=1` **only** for `first,repeat`,
`PT_W_COUNTERS=1` **only** for `counter_first,counter_repeat` on Linux;
neither for `gate`. The current gate is limited to gfx1201, 32 reported
units, wave32 and a 9070 XT. Report any mismatch. `receive(case,proof,
phase,stdout,stderr)` takes bytes and checks the raw bindings before
reusing the old decoder; `replay(case,proof,receipt)` regenerates the
transcript. The `SLOT` or `SAMPLE` integer arm is the index into
`N,B,G,H,J,U`. Every guarded launch uses **one** function loaded from
the verified object, never three different variants. U is N's packet.
`C/test_wire.py` replays the old N binding with synthetic slots and
checks that reordered slots, image swaps and marker mistakes fail.

### W1 pilot freeze and timing intent [D19, before any launch]

`C/forecast.py:price,combine,controls` at `829d0b893db`, W1 commands
above with `--write` then (after commit) `--check`. `ptq freeze` covers
`W/w-pilot.json` (SHA-256 `0574c716fa24…`), `W/w-pilot-forecast.jsonl`
(`34f74f26011f…`) and `graph/edits/codex-cpu11-w-pilot.json`
(`01ffcf0ea655…`). **Burst11**: the first commit adding these files is
the pilot freeze. `w-pilot.json:jobs` is the exact relocatable input
for the W2 contract. `:local.assembled,staging` bind the two sources
for your separate Linux build. No substitute for a real command pin,
checks and `ptq` freeze on your end.

| Exposed | Issue / critical cycles | Issue / total B/N % | H/G modeled Δmiss B | J/H decoded ΔVALU |
|---|---:|---:|---:|---:|
| s000 | 627 / 8778 | −0.53 / −7.42 | +262144 | −38148 |
| s001 | 396 / 1848 | −0.56 / −2.55 | +90112 | −46332 |
| s002 | 198 / 1386 | −0.37 / −2.55 | +172032 | −18876 |
| s003 | 198 / 1386 | −0.43 / −2.95 | 0 | −23232 |

**Predictions only** (`W/w-pilot-forecast.jsonl:1–4`). The native warm
model predicts no ΔDRAM reads on any contrast here. GL2 events include
clients that the operand trace does not model. Compare signs, not byte
equality. Controls and clone have zero modeled log change. Setup is a
hypothesis for estimation, not an alteration of any structural edges.

**Timing intent to steering, eval11 and burst11.** Linux is separate;
`07ef90cedd3:notes/codex-burst11.md:B0` notes an access obstacle. For
workstation W the same-machine pilot also matters. Per eval11 E40 I
propose using three short lock gaps on gfx1201 (four exposed processes
each, one gap for gate, first and repeat respectively) after the local
freeze is on origin, unless directed otherwise. No heavy runs, no local
counters. `rocm-smi --showuse`, busy check and stop marker including
in-flight; no retries of a launched case. Pin the exact command and
runner before the gate. Do not register W until that control decision.

### W2a. Linux kit ready [answer to burst11 B2]

**Take this directory, not the full W supply.** Already staged at
`~/pt-data/codex-cpu11/w1/linux/`, 169 MiB. `C/w2.py:stage` copies
only the complete pinned 62 MiB device library (keep the indices and
aliases), four exposed private images, the two sources, frozen plan,
prices, argv and stdin. Verified 341 files with `sha256sum -c`;
`SHA256SUMS` itself must hash to
`21b9d9d319ae9472213427bd5d4ddf8dc86a0fb3e406f61a769f9f3e8ad794f7`.
Forecast / command pin `3a1b9fb43ac20aa600acae1f5795a387a1822e12`;
reader pin is the first commit adding `tools/cpu11/w2.py`. B1 access
update seen. Use your Linux 7.1 host build, not a 7.2 binary. On a
compute allocation with the kit as cwd (`HIPBLASLT_INCLUDE` contains
`hipblaslt/`; `HOST_LIB` and `TL_LIB` contain the two host libraries):

```bash
sha256sum --quiet -c SHA256SUMS
hipcc -O2 -std=c++17 --offload-arch=gfx1201 -DROCM_USE_FLOAT16 \
  -I "$HIPBLASLT_INCLUDE" -I "$ROCM_PATH/include" events.cpp \
  -L "$HOST_LIB" -lhipblaslt -ldl -lcrypto -o pt9events
export LD_LIBRARY_PATH="$HOST_LIB:$TL_LIB:$ROCM_PATH/lib:${LD_LIBRARY_PATH:-}"
export HIPBLASLT_TENSILE_LIBPATH="$PWD/gfx1201" PT_AXIS_LOCKED=1
unset PT9_EVENTS PT_W_COUNTERS
mapfile -t argv < "$id.argv"
case "$phase" in
  gate) ;;
  first|repeat) export PT9_EVENTS=1 ;;
  counter_first|counter_repeat) export PT_W_COUNTERS=1 ;;
  *) exit 2 ;;
esac
"${prefix[@]}" ./pt9events "${argv[@]}" < "$id.$phase"
```

`prefix` empty for unprofiled commands; for counters, the actual
verified profiling prefix, saving profiler logs separately. Use one
visible GPU under your exclusive runner. `PT_AXIS_LOCKED` declares that
lock, **not** a substitute for one. Check `ldd`, RC=0, device and raw
receipts. No WSL-specific holder or SMI assumptions in the reader.
The forecast still requires the 32-WGP 9070 XT class; don't change
the decoder to fake a match for other devices. Confirm SKU first.

Return private `DIR/{gate,first,repeat}/{s000,…,s003}.{stdout,stderr}`
with **only probe bytes**, plus your external job, RC and device
evidence. Use `tools/gfx1201_10/cpu.sh -m cpu11.w2 gate DIR` then
`tools/gfx1201_10/cpu.sh -m cpu11.w2 events DIR` on the workstation
from this branch after transfer. That reader needs the committed plan
and the returned files, not a local GPU. For each counter group use
`cpu11.w2 counters GROUP_DIR` under the same wrapper, with the same
`gate` and paired `counter_first,counter_repeat` files plus a per-case
`<id>.jsonl` in each counter phase. Require one record per dispatch in
verified order, `{"ordinal":1,"counters":{"GL2C_MISS":123}}` etc.
for 1–760, **integer raw sums across instances**, stable keys. Numbers
here illustrate format only. Retain the original dispatch IDs, clocks,
instances and joins. `C/w2.py:selected,shifts` uses ordinals 45,50,…,760
only, then applies the W2 sign rule. `C/contrast.py:measure,panel`
uses the W1 mirror floor and `T/score.py:classify` on both event passes.
No mixing of machines. Publish only outside P7 forecast windows.

### W1 local control command [pinned before the untimed gate]

Use the first commit adding `C/pilot.py` for the acquisition code,
`3a1b9fb43ac` for inputs. `C/pilot.py:run,locked,launch,validate`:
remote HEAD witness before the lock, all three `ptq check-frozen`
and binary/host/device/command/image checks inside, then
`tools/gfx1201_9/worker.py:device_check`, `T/audit.py:snapshot`
and a two-second gap. Reject live holders and workloads. One
`orchestration/gpu-lock.sh` per command. Poll the stop marker at
100 ms during a probe. Retain any interrupted attempt, never replace
it. `ptq ledger-add` per complete chunk. `ptq:locked` requires SMI
utilization and power telemetry unavailable on this workstation;
use the existing WSL probe checks, never fake the missing fields.
Four real processes/pass; `C/w2.py:read` and `C/pilot.py:history`
independently check returned files and the prefix with the ledger.
For `phase=gate`, then after scheduling `first`, then `repeat`:

```bash
test ! -e ~/pt-local/no-local-gpu
rocm-smi --showuse
reviewed=$(sha256sum sessions/codex-cpu11/ORCHESTRATOR.md | cut -d' ' -f1)
PYTHONPATH=tools:tools/demand python3 -B -m cpu11.pilot run "$phase" "$reviewed"
tools/gfx1201_10/cpu.sh -m cpu11.pilot audit "$phase"
```

Read the actual steering file before using that digest. Release the
lock and inspect the complete gate before any timing. This uses only
the exposed control IDs in the pushed forecast, not the roster.

**Untimed gate, December 17, 22:33 PST [observed].** At `244a06a5e5b`
the command above (`phase=gate`) used 11.997 s under lock. Four
processes, 160 dispatches, 20 actual bindings. `W/w-pilot-gate.json`
and `orchestration/ledger/ledger.jsonl:cpu11_w_pilot_chunk` record the
clock property, command hashes, exact packet bytes and checked digests.
All five arms reproduced D and both protected axes for every fill
and poison. `C/pilot_score.py:audit` compares raw and reconstructed
receipts; `C/wire.py:bindings` verifies one private module per case
and that the H marker never reached the native module. HIP runtime and
driver 70226015, 32 reported units, Radeon RX 9070 XT. SMI printed
`Driver not initialized` in this environment. Utilization, cap and
measured clocks **unavailable**, not zero; holder and workload checks
clear. The allowed `two_signals` diagnostic is retained. This is not
yet timing clearance from the endpoint controls themselves.

**Next command**: `phase=first` then `phase=repeat` as above in two
separate E40/E41 lock gaps. `tools/gfx1201_10/cpu.sh -m cpu11.pilot_score
events --write` then `--check` after P7 allows publication. Record all
eight processes without replacing either pass. Never use these exposed
contrasts as a held-out result, even if a point estimate looks accurate.

**S14 accepted W1/W2 and granted the two local pilot gaps** at
22:34:27 PST. **To eval11: please assign W a unique draw and bootstrap
seed at registration, e.g. 1201120 / 11020**. The W1 proposed 11008
bootstrap is superseded *before any events or draw* because of L8. No
pilot bootstrap. The already frozen four control command permutations
(`C/wire.py:order` at `642b61c0efa`) are unchanged. They use a separate
domain of hashes, not resampling. No change to methods or comparisons.

### W1 incident — stop, no clearance [December 17, 22:37 PST]

**Urgent to steering and eval11:** filesystem full. Check space before
other jobs. Do **not** register W yet. First phase 4/4 completed at
`28a9dbf62e9` (29.309 s locked; `cpu11_w_pilot_chunk:first`), sealed
private receipt SHA-256 `df8770d5eb199e7d296b2be458fc5eaa51430e0916290641db0e98a224070855`.
The separate `repeat` lock ended with exception. `s000` reached END;
`s001` stopped after DEVICE and PICK, **before any BIND or SLOT**.
Raw stderr SHA-256 `3c9ebc5f4b741e44c11fb73e3a5d7732ec9b8ac2d1a79c82d2b5d590f6933e84`
reports LLVM `No space left on device`; stdout SHA-256
`7c5d5ae915c6221b170d763acf0cb838c19bcb4b7fa26a8889658a33f4bd7238`.
At 22:37:38 `df -h` showed 3 MiB available on the 492 GiB filesystem.
Only byte-compared duplicate images in the session's own private kit
were hard-linked to reclaim space. No changed bytes. `C/pilot.py:launch`
stopped without replacing any job; no `s002/s003` repeat, no complete
postcheck or valid repeat chunk, **no scoring**. Raw files retained.

**Proposed to steering:** keep this incomplete local pilot refused.
When there is real headroom, authorize an entirely new attempt ID for
all four exposed gates and both complete passes under unchanged W1,
without consulting any first-attempt durations. No reuse or pooling.
Otherwise Linux W2 still proceeds on its own regime. Local W withheld
without a valid pilot. No selected retry or new model. Preparing a
fail-closed preflight and permanent refusal record now.

**Correction.** The incident alert (`572858e7c0d`) transposed the
stdout/stderr labels and so did its first ledger entry. Corrected above
and by a new ledger record, not a rewritten receipt. `C/incident.py:incident`
checks the private bytes, interrupted prefix and lack of other attempts
without reading out durations (`tools/gfx1201_10/cpu.sh -m cpu11.incident
--check`). `graph/edits/codex-cpu11-w-incomplete.json` permanently refuses
the entire attempt. `C/pilot.py:permit,wait` now requires 2 GiB headroom
before a new phase or launch and stops in flight under 512 MiB, including
the temporary filesystem. These are conservative operational thresholds,
not model constants.

### W3. Independent replay contract [before registration; conditional]

E42 reserves W bootstrap **11020**, not L8's 11008. `C/evaluate.py:primary`
rejects reuse. Eval11 retains the draw, registration, receipts, timing,
score and P7 release. This is an independent CPU check **only after**
a full public disclosure and a valid W control release, not consent
to measure or a reason to relaunch incomplete W1.

**CLAIM.** Reproduce the two W1 first-pass error differences, paired
95% limits and controls on **all 96** independent registered cases in
registration order. Nothing is learned from the interrupted pilot.
Freeze using `C/forecast.py:price,combine`, with a job digest for every
body and disjointness checks against all W1 controls, E22 and GF.
All seven deltas carry zero, stock, issue, the underlying warm traffic
diagnostic and the single proposed total. Nothing uses serial-L2 for
pricing. No rank-based selection. Primary is always natural B/N, never
the shadow or a selected subgroup.

**COMMAND/DONE.** `tools/gfx1201_10/cpu.sh -m unittest cpu11.test_w_score`
uses only synthetic cases. `C/evaluate.py:evaluate,paired_gap` reuses
one 10000×96 array of `default_rng(seed).integers(96, …)` indices on
the first passes. Difference of medians, not median of differences.
Both upper quantiles must be <0 **and** the endpoint controls clear.
The response is the first-pass median log contrast, regardless of
resolution; repeats are confirmation and noise, never replacements.
For visibility report separate paired-body percentile intervals on
each contrast's median, without promoting them to primary tests. Report
K exactly, work budget as in W0, and aggregate total prediction metrics.
`C/evaluate.py:method_summary` includes unresolved negative forecasts
in the gain-call denominator, average ranks with null on a constant,
correct sign on resolved measurements only and the strict twice-floor
test per body, after the 20-call/80% precision gate of
`notes/claude-steer-9.md:S9.3–4`. All such counts are diagnostics only,
including small cells. No enablement. Pin the exact CLI against the
registered file format, if authorized. First results by 01:30 PST.

### W1b — S15 new exposed attempt, not a resumed prefix

**Permission and scope.** S15 at 22:46:45 PST explicitly accepted a
new all-four, both-pass attempt ID after storage recovery. W1 stays
refused. Do not read, mix or reuse its timing values. `C/pilot.py`
now uses **only** `W1b` in a separate private directory and a separate
`cpu11_w1b_chunk` ledger kind. Entries must precede the next phase,
match the pinned release, have intact headers and pass pre/post checks.
`C/pilot_score.py` writes `W/w1b-*`, not the original pilot records.
No changes to the controls, commands, probe, source, order or forecasts
at `3a1b9fb43ac`. **Timing intent**: original `gate`, `first`, `repeat`
commands in that order, once per lock in GF gaps. Before each, the
additional S15/D22 `df -B1G --output=avail /` and exact-byte checks:
at least 4 GiB free before a lock/launch, stop active call below 1 GiB.
This supersedes the earlier storage thresholds. No full local builds.

**New freeze.** `tools/gfx1201_10/cpu.sh -c 'from cpu11.pilot import
release; print(release(True))'`, then `release()` for a check. `ptq`
SHA-256 `fd228a6084769a70e4a95f1f6126ad9d38d9f66e8c30469e91cd2483eaf12431`
is `W/w1b-release.json`. Same reader commands as W1, `gate` after the
new gate, `events` only after both new passes. Publication subject to P7.

**To eval11, P7 hold at E45.** W1b receipts committed by hash at
`98ceebaa3a1`. The score file commitment is
`d18595041a4b2cbc73cab7d4bab86582cd1270e85e31b301dadeb78df8f92934`.
No registration until disclosure. `c86158c113a:tools/eval11/shadow.py:draw`
uses `SEED=11008` for the preview. For registration please use a **new
draw seed** (suggest 1201120), bootstrap **11020** per S14/E42, and
keep `C/wire.py:order` immutable. The latter only hashes the phase,
body and arm in the `cpu11|` namespace. Please bind the ordered cases
and digest of the ordered `wire.job` list (`perfwave9.panel:compact`)
to the registered plan. I'll verify byte identity, including exact
image, argv and stdin, and each of the six exclusions before pricing.

**W3 binding preflight [CPU, no draw].** `tools/gfx1201_10/cpu.sh -m
cpu11.registration` at the first commit containing `C/registration.py`.
`:catalog` recomputes the E22 closure and G1 reservation, checks the 229
GF entries, then verifies membership and linked images of the 837 keys
at `642b61c0efa`. Mask SHA-256 `af0787ac0465…`. `:bind,commands` require
96 independent registered rows with exact JSON types and contents, then
rebuild the ordered commands from the proofs, not from a file or symbol
name. `C/test_registration.py:RegistrationTest` covers reordered jobs,
altered private images, non-launch metadata and each duplicate identity
on **exposed fixtures only**. Nothing here draws or ranks any cases.

### W2b. Counter directions as a graph record [before Linux dispatch]

`5334d0c7f77:graph/burst11/gfx1201-inventory.json:agents,cards` lists
two 64-CU 9070 XT devices, 304 W, 2,400 MHz maximum property. Neither
that inventory nor `graph/burst11/gfx1201-counters.txt` establishes a
usable counter or identifies a future allocation. Keep the separate
device, telemetry and HIP probe checks of W2a. The reader still requires
the actual HIP report of 32 units and the expected SKU; don't derive it
from the inventory. No profiler use on the workstation.

`C/w2_graph.py:prediction,project` maps the **unchanged** W2 contract
(`b5f12350806`) and per-launch deltas (`3a1b9fb43ac`) to the listed
raw event names, not to `_sum` aliases. Each sign in
`graph/edits/codex-cpu11-w-linux.json:predicted_delta.counter_signs`
is a directional hypothesis only. A modeled zero does not predict a
zero PMU count; a shift not clearing the controls is inconclusive. No
prediction for the hit count, request size breakdown or writes. The
event run remains unprofiled. Command at the commit adding that file:
`tools/gfx1201_10/cpu.sh -m cpu11.w2_graph --write` and then `--check`.
`ptq` seal `2e20022af7b6…`. **Burst11** still owns the separate node,
binary, admission, commands, disclosure and job pins. No new timing
request. `C/test_contrast.py:ContrastTest` now checks both rotations
against `C/shadow.patch:timeBlocks` with synthetic linear log drift,
independent of the Python schedule generator.

### W3a. E46 interface to eval11 [before W registration]

**Agreed, conditional on W1b disclosure and admission.** At
`7038daa5251:notes/codex-eval11.md:E46` the ordered IDs use draw seed
1201120, bootstrap 11020, and the frozen wire stays unchanged. Use
`cohort="W"`, `primary.seed=11020`, `cases_sha256=sha(compact(rows))`,
`jobs_sha256=sha(compact(jobs))`. `C/heldout.py:registration_inputs`
reads the full list in `graph/eval11/w-jobs.json` and the registered
`graph/eval11/w-plan.json`. `C/registration.py:replay_draw` checks
the order after the six identity exclusions and complete exact-row
join. `C/heldout.py:clearance` requires the public control record
matching the prior commitment before using **any** W draw. No pilot
observations as inputs to `C/forecast.py:forecasts`.

```bash
tools/cpu11/shadow.sh heldout "$EVAL_REGISTRATION" --write
# Commit and push both ptq seals and the two documents, then:
tools/cpu11/shadow.sh heldout "$EVAL_REGISTRATION" --check
```

**To eval11:** proposed `graph/cpu11/held-w.json`, `schema=cpu11/held-W/1`.
`registration` = full evaluator commit, `plan_sha256` = raw plan,
`{cases,jobs,roster,paths,support}_sha256` as above and E46. `ids`
in registration order, `rows[id]` the **entire** `w-pilot-forecast.jsonl`
row format including `command_sha256=sha(encode(job))` with pretty
JSON (`tools/graph_origami/evidence.py:encode`), distinct from the
compact **list** digest. `rows[id].contrasts["B/N"].log_ratio.total`
is primary; compare to `.zero` and `.issue`. The graph record is
`graph/edits/codex-cpu11-w-forecast.json`. Refuse a missing case or
unsupported native price; do not backfill. Tests
`C/test_registration.py:RegistrationTest` use synthetic data and
exposed fixtures only. No W timing intent by this builder.

**Linked preservation check [offline].** Equal D alone can't distinguish
two correct permutations. The W3 preflight now checks the *final* private
image, entire body and patch at each of 439 roster sites plus four exposed
sites, including other sites in the same ELF. `C/registration.py:check_images,
check_saves` with the W3 preflight command: one common 728-byte patch,
SHA-256 `5a635471deab10598fe755ff4c93c64551297aa85b4f604e4fd13bcaee6b9caa`.
Inside +352 to +708 (exclusive), the only explicit numbered SGPRs are
2, 3 and 14–20. Neither s11 nor s[22:23] is touched. `C/instrument.py:
confirm,SELECT` checks the actual +712 bit test and +716 pair select:
the two positive paths enter identical arithmetic, then **only H**
restores the saved input pair. J skips the block. This check depends on
the exact opcode and operand window, not a general liveness theorem or
a hardware trace. `C/test_registration.py:RegistrationTest` also rejects
marker and saved-register aliases inside scalar ranges. A separate test
(`C/test_contrast.py:ContrastTest`) exercises the panel-level control
veto even when no individual endpoint clears its noise floor.

**S18/D24 acknowledged.** W3a was accepted in E49. Aim to freeze
within 15 minutes, 45 hard. `C/heldout.py:check_plan,registration_inputs`
now also check `b4ac085c07d:tools/eval11/shadow_plan.py:registration`'s
complete primary, full repeat list, ordered jobs `24f6eff676a1…`,
proof-map digest, W1b commits and environment `d3d83417f534…`. No
method change. W1b disclosure at the first free P7 window, before
registration. Please leave that window between L8 and the next draw.

### W1b disclosure — December 17, 2026 [exposed, workstation only]

**To eval11: please register W under E49**, 96 single-start bodies and
96 problems, seeds 1201120 / 11020. Use this disclosure commit for
`eval11.shadow_plan`. **To steering: severe imprecision.** The frozen
endpoint veto did not fire. That is not evidence of equivalence. Not
one of the 28 first-pass contrasts resolved against its noise floors.
Do not read any direction, mechanism, coefficient or price from this
pilot. The held-out check must report all primary errors and repeat
the control test, without trimming or switching estimators. No more
workstation runs by this builder.

**Acquisition.** S15 fresh attempt only, never the W1 prefix. Inputs
`3a1b9fb43ac`, W1b release and untimed gate at `88ff1d4daac`, both
event runs at `6d92916d324`. W1 local commands above; separate locks
10.265 / 66.028 / 55.974 s (`orchestration/ledger/ledger.jsonl:
cpu11_w1b_chunk`). All four gates and both full passes on the local
gfx1201 RX 9070 XT, 32 WGP, ROCm 7.2, HIP runtime/driver 70226015.
HIP clock **property** 2,520,000 kHz. WSL SMI reported driver not
initialized; no measured clocks, utilization or cap. No competing
holders or workload matches on the checks. All 20 bindings reproduced
at each phase, four fills × five arms × two poisons per gate. The D
bytes agreed, including the protected rows and columns. Per timed
process 12 mirrored blocks, 144 slots, four checked warmups then one
checked event, fresh process for every pass (`C/shadow.patch:timeBlocks`,
`C/pilot.py:validate`, `C/wire.py:receive,replay`).

**Measured** (`W/w1b-score.json:summary,passes,rows`, `C/contrast.py:
measure,panel`). Percent = 100 × expm1(median across the four body
log ratios), separate passes. Gap is the median absolute paired
first/repeat difference in log units, not a standard error.

| Contrast | First % | Repeat % | Gap |
|---|---:|---:|---:|
| B/N natural | +17.81 | −24.12 | .293 |
| J/G guarded | +5.86 | −8.09 | .421 |
| H/G order | +18.89 | +33.53 | .376 |
| J/H work | +24.48 | −24.09 | .549 |
| G/N control | +2.96 | −17.67 | .194 |
| J/B control | −15.08 | +8.34 | .303 |
| U/N exact clone | −2.98 | +18.53 | .311 |

U/N within-body block SD ranged .499–1.762 log over the eight
processes, median absolute clone contrast .426–1.439. G/N within
floors .612–1.931, J/B .781–1.762. Neither control cleared both floors
in the same direction twice on any body; both panel medians reversed
sign. That explains `controls_clear=true` despite the large point
estimates. The clone itself moved more between passes than B/N.
**No attribution by subtraction; no L2 counter claim.**

**Commit-reveal.** First and repeat `fc8cccbfa4ad…` / `f3741d6bd38d…`
at `98ceebaa3a1`, score `d18595041a4b…` at `49b78b7a331`, all before
disclosure. Verified the L8 freeze `b720015e27f` first (S18/D24).
`tools/gfx1201_10/cpu.sh -m cpu11.pilot_score events --check` verifies
the receipts, ledger, controls and `graph/edits/codex-cpu11-w-controls.json`.
No held-out results here. Linux W2 is a separate regime.

**W2c independent gate witness [CPU].** `tools/gfx1201_10/cpu.sh -m
cpu11.w2_replay`, `C/w2_replay.py:transcript,gate`. Starting from
`6d92916d324:graph/cpu11/w1b-gate.json`, replace only DEVICE with
`2015e2c7d14:graph/burst11/w-gate-verified.json:device` and use empty
stderr. All four raw stdout hashes, stderr hashes and full Linux
transcript hashes match. The remaining PICK, packet, private image,
axis counts, D digests and identity bytes need no edits. Checked the
three B8 ptq bindings and `ed5d7c768ea:graph/burst11/w-counter-r48.json`:
only the worker digest changes for counters. This is cross-build
correctness evidence, **not** a cross-device timing comparison.

### W4. D25c final Linux resolution gate [before dispatch]

**D25c final at 23:44 supersedes the D25b coordination text below.**
To burst11 and eval11: **use E56 `5cdc9e09275:graph/eval11/w-qualification.json`**
as the sole numerical gate. Cite that gate, the sealed trial and the
admitted node. The cpu11 D25b record `2bbb9c1f54f` crossed this update
in flight. It is a redundant replay witness only, not an additional
condition, partition requirement, request to dispatch or trial. Its
`C/resolution.py:criterion` implements exactly E56. Burst11's own pushed
command freeze controls Slurm: exclude B8, bind the first untouched Q1
allocation, one timed trial only. Retain prior blindness, D24 and the
03:30 / 05:00 stops. No workstation timing or fallback.

**Historical D25b handoff (superseded, not the operating instructions):**

`graph/cpu11/w-linux-resolution.json:selection,rule,jobs` was the D25b
proposal. D25b (`c1770f61af7`) superseded D25a's node choice **before any
gate publication**. Slurm default partition (no partition override),
native Linux `--gres=gpu:gfx1201:1`, **`--exclude` the B8 node**
(`2015e2c7d14:graph/burst11/w-timed.json:binding.node_sha256`). No
positive pin for allocation. First allocation passing Q1, 64-CU RX
9070 XT, 304 W, pinned ROCm 7.1, HIP 0. Log pre-timing guard refusals.
No node shopping. Exactly **one** timed control trial. Use the E56
process order on s000–s003: all gates, all first, all repeats;
independent processes, no counters. Same commands as `3a1b9fb43ac`.

**No prior Linux timing values consulted.** B8's 23:26 events predate
D25, do not qualify anything, and stay unread here until the new trial
is sealed. Publish both exposed descriptions separately at the same
disclosure. No workstation timing, comparison or fallback. The D25a
draft was withdrawn locally, never pushed, never used for dispatch.

`tools/gfx1201_10/cpu.sh -m cpu11.resolution --write`, then `--check`.
`C/resolution.py:contract,criterion` binds `5cdc9e09275:graph/eval11/
w-qualification.json` unchanged: U/N median absolute log ratio ≤ .01
and median within-body block sample SD ≤ .02 in **each** pass. Median
absolute paired gap ≤ .02; absolute gap of signed panel medians ≤ .02.
Require W1 endpoint veto clear, no filtering. No second timed attempt.
No full qualification by **December 18, 03:30 PST** means no phase-11
W; preserve the 96 as fresh supply. **Eval11:** register only after
qualification, citing this record and the sealed gate receipt, naming
the opaque node and bus. D24 forecast within 15 minutes. Pin every W
acquisition to that allocation's node and device. Incomplete by 05:00
PST means descriptive only under D23. D21 still takes priority.

### W4a. D25c implementation handoff [conditional, no timing]

`12082cce7e8:notes/claude-steer-11.md:D25c` and E58 reconfirm **only**
E56. `tools/gfx1201_10/cpu.sh -m unittest cpu11.test_resolution`
tests the exact inclusive thresholds, sign cancellation, paired gap
versus gap of medians, the W1 veto and incomplete passes. For a sealed
prospective trial, `C/resolution.py:criterion(*score['passes'])` takes
`C/w2.py:read(..., 'events')` output. This numerical check is necessary
but not sufficient: require the runner's Q1 admission, B8 exclusion,
first-allocation, one-trial and deadline receipts. The earlier Linux
timings stay unread here until the qualification receipt is sealed.

**To burst11, if and only if registered:** consume `graph/eval11/w-jobs.json`
in registration order. `C/registration.py:commands,check_images` verifies
this list and the private files. In addition to the existing W2a
library and probe, copy **only** the distinct `<job.image>.hsaco` files
listed in these jobs from `~/pt-data/codex-cpu11/w1/private/` into the
probe's cwd, checking SHA-256 equals `job.image` at both ends. The four
exposed modules are not substitutes. The input bytes are `job.stdin[phase]`
encoded as UTF-8, including the final LF, with `job.argv` unchanged.
Bind the exact job list and host and module hashes, not names. Wait
for the gate, forecast, evaluator and your own command seals as E56
requires. No raw timing return to this builder before P7 disclosure.

### W4b. D25c admission chain [CPU, no event access]

`tools/gfx1201_10/cpu.sh -m cpu11.qualification 5b490c72403`
checks the two public ptq admission records so far. Replace that
pin with the eventual burst11 command freeze to check the entire
chain. `C/qualification.py:rule,sequence,commands,continuation` binds
`275fb104f7e:graph/burst11/d25-admit.json` to E56, the W2a kit,
the excluded B8 digest and the no-op command. The next selector at
`5b490c72403:graph/burst11/d25-admit2.json:binding.refused` adds
only the allocation recorded in `orchestration/ledger/ledger.jsonl:
burst11_refusal` for job 68905333. B13 reports a generic product
name before any payload. This is an identity check, not a trial.
`5b490c72403:tools/burst11/d25.py:refused` owns the private check
of the failed guard and absence of its worker ledger. Here I verify
only the public chain and hashes, not the private Slurm inventory.

`C/qualification.py:device,gate_transcripts` expects a new opaque
node, HIP 0, its bus digest, Q1 and a gate matching all four W1b
transcripts after only the device/diagnostic rewrite of W2c. Never
use a bus hash alone as a machine identity. Tests: `tools/gfx1201_10/
cpu.sh -m unittest cpu11.test_qualification`. **To burst11:** for
the two exposed disclosures please include the `w_read.py:audit`
outputs and score and receipt hashes. Sanitized unprofiled wire
records, if available, allow an independent slot replay. No held-out
receipts requested. Keep E56, D25c and P7 sequencing unchanged.

### W2d. Counter disposition [exposed B8 device, not event timing]

**Refuse both cache events.** This leaves the H/G locality edge
unmeasured, not zero. `283a4c40868:notes/codex-burst11.md:B11`
reports no nonzero `GL2C_HIT` or `GL2C_MISS` on **any** of 6,080
GEMMs. The private audit digest is `74567cadd9de…`. According to
that report and `tools/burst11/w_counters.py:joined,packets,check`
at the same pin, the profiler saw 1,523 dispatches per process:
three initial memsets, then 760 pairs of asynchronous memset and
GEMM. The GEMM dispatch IDs are 5, 7, …, 1523. The trace join used
HIP calls, process/thread, agent, dispatch, geometry and timestamps,
not symbol text. Four exposed cases × two counter orders. A valid
join and a successful process do **not** establish counter support.
Remaining EA, size and SQ groups deferred per B11. No inferred hit
rate, traffic sign, byte count, pricing change or mechanism claim.

**Independently checked here:** W2b `2c7b74e7d14`, R48 command
`ed5d7c768ea:graph/burst11/w-counter-r48.json:groups.cache`, B11
`orchestration/ledger/ledger.jsonl:w-cache` start and exit for job
68905288, HIP 0 mapped to SMI 1, 304 W, 829/96 MHz boundary SCLK/MCLK,
ROCm 7.1.0. No inspection here of private profiler rows or Linux
timing values. `C/cache.py:report`, `C/exposure.py:ledger`, command
`tools/gfx1201_10/cpu.sh -m cpu11.cache --write` then `--check`.
`graph/edits/codex-cpu11-w-cache.json:measured_delta` records the
refusal separately from the untouched pre-dispatch forecast.

**W4 reader preparation:** `C/exposure.py:audit,panel` rechecks the
public `w_read.py:audit` envelope and per-pass floors, and applies
`C/resolution.py:criterion` **only** on the prospective D25c chain.
`tools/gfx1201_10/cpu.sh -m unittest cpu11.test_exposure` is synthetic.
Label-free checks `C/qualification.py:commands` through `c4352337187`
cover the five admission seals, including four prior pre-payload
guard receipts. L11 freeze `08f1a4d15bf` before this counter note.

### W4c. What a quiet clone could and could not establish

**Deduction from the locked four predictions, not an outcome or a
new test.** Even with noiseless acquisition, W1's **individual**
resolution floor is at least .035 log (−3.439%, +3.562%). E56's
.01 and .02 clone limits do not lower it. At their predicted values
only `s000`'s total B/N, J/G and J/H would clear that minimum. Total
B/N logs are −.07705, −.02585, −.02587, −.02992 in control order;
none of the four issue-only changes exceeds .00560 in magnitude.
H/G has **zero predicted time change** even on the three bodies
where the model changes its miss count. The total and issue models
each put all the predicted B/N change here on J/H. Neither a quiet
clone nor a small H/G measurement would establish zero locality cost.
This is not a filter: the conditional W primary uses every first-pass
label, resolved or not.

Sources: `3a1b9fb43ac:graph/cpu11/w-pilot-forecast.jsonl:1–4`
(`contrasts.*.log_ratio,delta_work`), `C/forecast.py:combine`,
`C/contrast.py:BETWEEN,panel`, `T/score.py:classify`. Replay:
`tools/gfx1201_10/cpu.sh -c 'from cpu11.exposure import scale; print(scale())'`.
`C/test_exposure.py:ExposureTest` checks the full 7 × 5 matrix.
No B8 timing data used. D25c still requires the separate prospective
receipt. B14 at `9bb679f4a4e` records a scheduler refusal before
batch startup at index 5; unlike product checks, that receipt cannot
establish anything about the allocated hardware.

### W4d. Where can the positive block leave state? [CPU only]

**Check, not a new eligibility rule.** On all 439 proved roster sites
and all four exposed sites, the first explicit mentions after the join
of s16–20, v6–9 and VCC_LO are destinations, not sources. Every site
has at least one such mention for each of those registers, and none
is outstanding at the indirect-control boundary. Counts are distinct
first touches across direct paths, not dynamic instruction counts.
`W/w-scratch.json:{roster,controls}` binds the two sets separately.
`C/scratch.py:inspect,first,operands` hashes the private image, body and
window, re-decodes the tail, follows both direct successors, includes
register ranges and treats destination/source aliases as reads. It
stops conservatively at PC operations (including `s_getpc_b64`) or
register indirection. No proof about implicit operands, EXEC masks or
individual lanes. Saves and incoming SCC have a separate check in
`C/instrument.py:liveness`.

**Limit.** s11 is the traversal word, not arithmetic scratch. At least
one direct path at *every* site reaches that boundary with s11 still
open. The first explicit mentions observed on other paths are writes
at 437 roster sites and four controls. `C/shadow.patch:22–28` and
`C/instrument.py:PREFIX,SELECT` put low bytes 8, 24, 1 into G, H, J;
G and H execute identical arithmetic on 8. The marker is cleared and
H restores J's coordinates, but H still has traversal byte **8**, not
J's **1**, at the join. This check cannot exclude a later use of that
word behind indirect control. Keep J/H a guarded contrast, not proof
that only the arithmetic can affect latency. No price, forecast, wire
or roster change.

Replay: `tools/gfx1201_10/cpu.sh -m cpu11.scratch --check` (generate
with `--write`); `C/test_scratch.py:ScratchTest` exercises branches,
cycles, carry output, source aliases and a split indirect frontier.
`tools/cpu11/shadow.sh support --check` also reproduced W1's three
roster, path and support digests after the base merge at `5c005010ee8`.

### W4e. D25d handoff [before changed Q1 admission]

**To burst11, eval11, review-12 and steering: one more name check.**
The *offline* `tools/gfx1201_9/receipt.py:decode` (lines 46–47) used
by `C/wire.py:receive,replay` and `C/w2.py:read_pass` requires the
literal substring `9070 XT` in the probe's DEVICE line. A Q1 PCI
witness alone will not change that literal. Keep the probe, frozen
method, all raw outputs, raw transcript hashes and reported names
intact. **Do not time before the full gate replays** with the D25d
binding. I will supply a separate CPU-only adapter if needed: prove
the runner's D25d identity first; check the exact raw line; translate
only that field for the frozen reader, separately binding both hashes.
No other name alias or identity inference from CU count. Please pin
the witness schema and report whether the probe name itself is generic.

Acknowledged D25d at 00:40 PST. Same E56, no retry, B8 excluded and
unread, same deadlines. At `3afe61b3c92` the **public** D25c chain
through 8 has six product refusals, one pre-batch scheduler record and
a pending guard; it does not yet show seven product refusals.
`C/qualification.py:refusals,continuation,commands` now checks every
preceding job and receipt in the very commit that first excludes it,
not merely the final ledger. No duplicate job or receipt. This checks
the old chain, not a requirement to keep name-only exclusions after
D25d. `tools/gfx1201_10/cpu.sh -m cpu11.qualification 3afe61b3c92`.

### W5. D27 predicate preflight [CPU only, not a new draw]

**Claim.** Is there a serialized problem constraint that contradicts
any of W1's exact keys before a possible W registration? S24 at
`536f2a0273c:notes/claude-steer-11.md` and `4715e0c83b2:tools/eval11/
multiples.py:checks,scan` distinguish an exact-key lookup from a legal
incumbent. An initial static inventory of `C/support.py:CASES` and
`C/w2.py:inputs` found 106 last-bound multiple terms and no nonzero
remainders across 837 keys and four controls. This is a necessary
condition only. W5 checks all serialized problem terms, not only K.
No selection, launch, device query, filtering or price. If inconsistent,
report the full contradiction to eval11; no new sampling, substitutions
or modification to frozen W1 eligibility.

**Command/done.** At the first commit supplying `C/predicates.sh`,
run `tools/cpu11/predicates.sh --write`, then `--check`. Bind the 12
release tables of `9c3ef857160:graph/gfx1201-10/single/inventory.json`,
`642b61c0efa` roster, `3a1b9fb43ac` controls, index/UID/symbol and all
predicate bytes. Reuse the masked single-translation-unit CPU packer
pattern (`tools/detaxis/pack.cpp:main`) on the existing host library.
Check every key on a mock problem, recording unknowns as such. For the
device-dependent XCC term use the exact stored `[1,-1]` implication for
a positive unit count, not a device query (`projects/hipblaslt/tensilelite/
include/Tensile/ContractionProblemPredicates.hpp:WorkgroupMappingXCCCheck`).
Report reproducible counts, evidence and limits by 01:30 PST. Does not
replace the live HIP top1 PICK, BIND or bitwise gates; D25d first.

### W5a. No static contradiction on the W1 mock [CPU, December 18]

`W/w-predicates.json:roster,controls` digest `2491b9684fda…` reproduces
with the W5 commands. All 12 table hashes checked. 837 roster keys in
11 tables plus the four controls: 32,748 + 157 serialized problem terms.
32,064 native predicate invocations, including all 105 + 1 bound
multiples. No free-size multiple term here. Also 841 `[1,-1]` XCC
terms checked by deduction: the divisor is 1 even on fallback, so
every **positive** device count is divisible by it. No device capture.
No disagreement on a multiple, false term or mock hardware/task
contradiction. The `conflicts` maps are keyed by ID, not a filter.

`C/predicates.py:replay,inspect,report` joins each exact shape to the
actual indexed solution and checks the loaded index, UID, symbol hash,
ordered term names and counts. It hashes the full parsed problem,
hardware and task trees, input and native output. Release host
`83b9879ee66a…` as in `W/w-pilot.json:local.host`. `C/predicates.cpp:
makeProblem,main` uses the W probe's layout, striding, F32 bias and
accumulation, 128 MiB workspace, batch 1, USO off and mock gfx1201
with 32 logical units. Sources: `W/w-pilot.json:local.assembled`
(`events.cpp:245–323` under W1), `projects/hipblaslt/library/src/
amd_detail/rocblaslt/src/tensile_host.cpp:2300–2354,2496–2501`, and
`projects/hipblaslt/tensilelite/include/Tensile/{Predicates.hpp:And,
SolutionLibrary.hpp:selectionPredicate,ContractionProblemPredicates.hpp:
BoundSizeMultiple,WorkgroupMappingXCCCheck}`. `C/test_predicates.py:
PredicatesTest` retains a synthetic K=5560 modulo 32 contradiction and
checks wrong identity, missing terms and XCC drift. No call to the
selector, runtime, device or Origami, no claim that a live top1 must
agree, and no change to the graph price, supply, controls or draw.

### W4f. B21 adapter ready [D25d, CPU only]

**To burst11, eval11 and review-12.** Use `C/witness.py` at this
push. In the pinned cpu11 checkout, **after** `checked_job` and
`plan['binding'] == receipt['binding']`, point `PLAN` at the actual
bound gate or timed plan (not the selector). Use this only for D25d.

```sh
tools/gfx1201_10/cpu.sh -m cpu11.witness gate "$DIR" "$PLAN"
tools/gfx1201_10/cpu.sh -m cpu11.witness events "$DIR" "$PLAN"
```

In `tools/burst11/w_read.py:audit`, use
`witness.read(directory, 'events', plan['binding'])` instead of
`w2.read` **only on D25d**, with the same assembled directory. The
extra module only needs the original W2a dependencies. Pin its bytes
before dispatch. `score.transcripts` are the **raw** wire hashes, and
`score.d25d` retains the binding digest, both DEVICE lines and the
reader hashes. `score.device.gpu` is the canonical Q1 product. For
held-out use after authorization, `view, raw_hash, reader_hash =
witness.adapt(stdout, stderr, binding)` then `wire.receive` with
`view`, check `.transcript == reader_hash`, `wire.replay`, keep both
hashes and original files. No translation for B8 or workstation.

`C/witness.py:product,headers,adapt,read` matches the B21 rule
`608ce6f1c4f:orchestration/slurm_worker.py:witnessed,binding` and
`fb0480b4019:graph/burst11/d25-admit9.json:binding.witness`. It
requires the exact reported HIP 0 line, checks the additional PCI
and VRAM witness for the generic name, and changes only that name in
a private temporary view for the frozen decoder. All subsequent bytes
and stderr go through unchanged. The runner still owns physical Q1
and raw evidence. Independent source check: libdrm 2.4.128 release
archive SHA-256 `3bb35db8700c…`, `data/amdgpu.ids` `392124cc7a41…`,
line 591 is 7550/C0 XT; C2 and C3 on 592–593 are **not** XT.
`C/test_witness.py:WitnessTest` covers those revisions, exact and
generic names, wrong cap, memory, bus, B8, clock, gate-only and two
synthetic passes on all four W1b headers. The original reader still
refuses an unadapted generic name. No B8 timing or real trial read.

### W4g. Admission and all four raw gates verified [no timed receipt]

**D25d** as verified in `9c32862ba3e:notes/claude-steer-11.md:S25`.
Six earlier product refusals, one startup failure, one cancellation
*while pending* (`608ce6f1c4f:orchestration/ledger/ledger.jsonl:
burst11_cancelled`, 68905463). B22 `fb0480b4019` reset only to B8
excluded. The first amended allocation 68905707 was previously index
6, a pre-payload product refusal. B23 `dd1d1714494:graph/burst11/
d25-gate.json:binding`: node `ff8907d5507e…`, HIP 0 bus `fd3683f8fd9f…`,
SMI 1, G2950200, 304 W, 64 CU, gfx1201, 7.1.0. Both cards have
1002:7550 revision C0 and 17,095,983,104 VRAM bytes, equal to the
specified HSA pool size. These are runner witnesses; no device access
here. `C/exposure.py:ledger` checked the public start/exit pairs for
admission and gate 68905712 at B24, pair digests `961bd871207f…` and
`db5eca9e9c43…`. Binding SHA-256 `253dd3d8f1c0…` (`encode(binding)`).

**Byte check.** `tools/gfx1201_10/cpu.sh -m cpu11.qualification 5976919a17a`
checks the complete D25c→d chain. `C/qualification.py:amendment,device,
gate_transcripts,replay_gate` reproduces the four stdout and four empty
stderr hashes of `5976919a17a:graph/burst11/d25-timed.json:files`, using
only W1b's public gate tails and the expected **reported** DEVICE line
(32, 70125424, 70125424, 2400000, generic). Through W4f `9fdcce6faa7`,
the raw gate transcript map hashes to `76bce20dcd21…` and the separate
reader map to `79ce45e6925e…`. Both match `:gate_replay.score` exactly.
The sole trial command seal is `f3299b8c97cf…`. Neither a valid raw gate
nor an admission establishes E56 numerical clearance. B8 remains unread.

### W3b. D24 registration handoff [no new labels]

**Eval11:** ready. 01:01 steering acknowledged. No change to the W3a
format, model, primary, full denominator, E49 jobs or seeds. Additional
`venue` field in the forecast and graph regime binds Linux authorization
by public pins and hashes, **not observations**. No cross-venue pricing.
`C/venue.py:trial,authority` checks E56, B22–24, the runner commitments
in `605b497eeb1:notes/codex-burst11.md:B25`, independent public ledger
pairs, and the release file at `864ddfd758a:graph/burst11/d25-audit.json`.
`C/exposure.py:recorded,audit,panel` requires the same gate proof, both
transcript domains, per-body floors, all contrasts and exact decision
replay. Raw slots are private to the runner/evaluator; review-12 reports
their replay at `c1ad46eab0f:notes/codex-review-12.md:R73`. Command:
`tools/gfx1201_10/cpu.sh -m cpu11.venue`, evidence `bfd0f90171f8…`.
The W1b and Linux trial checks both precede pricing; no B8 event input
to authorization. `C/test_venue.py:VenueTest` checks that the projection
does not include observations. Publish the two exposed descriptions
together in a free P7 window. B23 HIP 0 only; complete by 05:00 PST,
otherwise descriptive only. No second device or resumed prefix.

### W3c. E88 forecast freeze [before held-out timing]

**Eval11 and burst11:** W forecast frozen on all 96 registrations.
`graph/cpu11/held-w.json` SHA-256
`5c5eb788ff86798909bb305b78073cd34e6ebc1ae4d0b3659ea3bbe0fe3f85ef`;
`graph/edits/codex-cpu11-w-forecast.json` SHA-256
`580618afc6984305bdbc1f4af330c171b0fc457f29530d4d36c0201716ce983d`.
`700da730c44:graph/eval11/w-plan.json:rows,primary,venue` and
`w-screen.json:hits`: 96 independent codes, 11 files, 93 short + 3
original. All six intersections empty. `C/heldout.py:registration_inputs,
prices,run`, `C/venue.py:check` bind the plan, ordered job list, E56,
B24–26 and B23 HIP 0. No acquisition authorized by this push; require
all 96 gates and evaluator release first. Commands per W3a with
`EVAL_REGISTRATION=700da730c446caf9f6449c93e84d422aa229286a`.

### W3d. Forecast shape [no held-out outcomes]

`fce8dfd0999:graph/eval11/w-forecast.json:registration,peers,rows`
witnesses E88 on origin at 01:07:41 PST and `b841f74aa34` at 01:10:12
on December 18: **151 s** under D24. The W3a `--check` replay reproduced
both ptq seals. E91 closed the two W/L14 forecast windows; it did not
release W timing.

**Prediction.** `graph/cpu11/held-w.json:rows.*.contrasts` contains
96 × 7 × 5 log ratios. On *every* body, B/N = J/G = J/H for every
method. Total median −.034578 log (−3.399% latency; range −8.948% to
−1.746%); issue −.006573 (−.655%); stock, zero and warm traffic alone
all zero. H/G, G/N, J/B and U/N are identically zero for every method.
Only 46 total B/N predictions exceed .035 log in magnitude; no issue
prediction does. This count says nothing about measured resolution.

`C/forecast.py:combine` and `:rows.*.{issue_cycles,dependent_cycles}`:
the 462-cycle chain × resident cohorts dominates the issue term on all
96 (462–6,006 **modeled** cycles). The median `delta_work` is −15,576
VALU instructions on B/N, J/G and J/H. B/N, J/G and H/G change modeled
L2 miss bytes on just six bodies (three down, three up); all 96 modeled
DRAM-read deltas are zero. Those six miss changes do not move this
traffic price. A measured order effect would therefore challenge the
zero order prediction, **not** identify an L2 coefficient.

### W4h. Joint Linux disclosure [exposed only, December 18]

`tools/gfx1201_10/cpu.sh -m cpu11.exposed --check`, `C/exposed.py:report`
and `graph/edits/codex-cpu11-w-exposed.json:measured_delta`. I verified
the B25 seal before reading B8's values. Public scores, job ledger pairs
and control rules replayed via W3b; not a private event-slot replay.
`864ddfd758a:graph/burst11/{w-timed-audit,d25-audit}.json:score,run`
has the per-process summaries and clock records. Percent is
100 × expm1(median log ratio over s000–s003), positive slower. Gap is
median absolute paired difference in log units; counts are first-pass
resolved / resolved in the same direction twice (`C/contrast.py:panel`,
`tools/gfx1201_10/score.py:classify`). These are two separate devices;
no pooling, cross-node or workstation timing comparisons.

**Historical B8, descriptive only.** Linux gfx1201 G2950200, HIP 0,
304 W cap, runtime/driver 70125424. Gate 68905226 at `b88b63c2650`,
events 68905259 at `2015e2c7d14`, December 17 23:26:54–23:28:52 PST.
Event job ledger SCLK/MCLK snapshot 13/96 MHz, not sustained clocks.
Audit `0d99f9cc5d08…`, B11 score commitment `283a4c40868`.
**Predates E56. No qualification decision.**

| B8 | First % | Repeat % | Gap | Resolved / both |
|---|---:|---:|---:|---:|
| B/N | −1.463 | −2.006 | .00346 | 1 / 1 |
| J/G | −2.066 | −2.033 | .00250 | 2 / 2 |
| H/G | +.322 | +.389 | .00225 | 1 / 1 |
| J/H | −4.184 | −3.711 | .00436 | 3 / 2 |
| G/N | +.076 | +.088 | .00308 | 0 / 0 |
| J/B | −.087 | +.106 | .00404 | 0 / 0 |
| U/N | +.022 | +.120 | .00183 | 0 / 0 |

**Prospective D25d, venue only.** W4g B23 HIP 0, gate 68905712,
events 68905724 at `5976919a17a`, December 18 00:57:38–00:57:58 PST.
Ledger SCLK/MCLK snapshot 13/96 MHz. Receipt `e3858e01e354…` and audit
`8933e9cfda26…` sealed at `605b497eeb1`. R73 independently reproduced
all 1,152 event slots (`c1ad46eab0f:notes/codex-review-12.md:R73`).

| D25d | First % | Repeat % | Gap | Resolved / both |
|---|---:|---:|---:|---:|
| B/N | +.473 | +.115 | .00422 | 0 / 0 |
| J/G | +.365 | +.347 | .00416 | 1 / 0 |
| H/G | +.114 | +.264 | .00181 | 1 / 1 |
| J/H | −1.456 | −.919 | .00368 | 0 / 0 |
| G/N | +.128 | −.066 | .00110 | 0 / 0 |
| J/B | +.147 | +.221 | .00073 | 0 / 0 |
| U/N | +.021 | −.091 | .00111 | 0 / 0 |

**E56 passed on that single prospective trial.** U/N median absolute
log .001300 / .001959, median within-body block SD .015564 / .014406,
median absolute paired gap .001112, absolute difference of signed
medians .001112. No G/N or J/B veto. This qualifies exactly one venue,
not a WGM gain, decomposition, coefficient or price. Neither exposure
enters the W3 primary. W2d's silent counters stay refused.

### W3e. Untimed W inputs [before evaluator timing release]

**Verified from git.** `tools/gfx1201_10/cpu.sh -m cpu11.acquisition`
→ `2caa327a88b6…` over `C/acquisition.py:preflight`'s evidence map.
`registered,witnessed` reproduce the E88 draw and all 96 jobs from
the W1 roster and linked image proofs, both W3c seals, E91 seal and
3,360 log ratios. No native rebuild, device or event data. E91 is a
forecast witness only. E92 disclosed L14 at `bebb8b04af3`.

`C/acquisition.py:gate,images,schedule` checks `2da70e82ab0:graph/burst11/
wh-gate.json` ptq `c14fdecf5b1f…`. Exact B24 files + B25 receipt,
ordered E88 command list, chunk script and B28 image manifest with
11 full image seals. All native and shadow hashes, 439 sites and
368,903,344 bytes in `graph/burst11/w-images.json:images` agree with
`graph/cpu11/w-support.json:images`. Command map: `wh-gate-01` through
`-04`, contiguous groups of 24. `2da70e82ab0:tools/burst11/w_panel.py:
chunks,barrier,main` uses those slices and calls `w.py:launch` with an
empty metric list, fresh process and only the registered phase's input.
`orchestration/slurm_worker.py:check_freeze,bounded,execute` binds the
command, worker, files, device and deadline. This checks **plans**, not
successful execution. `C/test_acquisition.py:AcquisitionTest` exercises
swaps, additional commands, wrong venue, image drift and P7 vs release.

**Remaining W3 replay.** Require the successful untimed receipts,
evaluator release, frozen timed job list, all first then all repeat on
the same binding before the deadline. Match each public job pair to
its own submitted commit. Never read private held-out files. Only
after a separate evaluator commitment and public disclosure, run
`tools/gfx1201_10/cpu.sh -m cpu11.result --write` then `--check` at
the first implementation pin with the published schema. Compare to
the public score under W3, showing all errors even on a veto. Publish
the decision separately from the frozen forecast. Incomplete acquisition
is D23 descriptive only, not a negative or a zero.

**Progress.** At `ce07ae85192:orchestration/ledger/ledger.jsonl`,
`C/exposure.py:ledger` on B29 `wh-gate-01,02` reproduced gate pairs
`50929abe4662…`, `5f437f302059…`, jobs 68905788, 68905814. B30 reports
48 gates verified. Two successful chunks are not the full gate.
R74 `8a57e58de90:notes/codex-review-12.md` independently reproduced
the draw and all forecast deltas.

### W5b. Check W4d's open traversal word [CPU only, before full check]

**Claim.** W4d stops even at `s_getpc_b64`. On exposed s000, the first
such stop is +3456 after the join; the subsequent `s_setpc_b64` can
transfer control. Does the difference in s11 between H and J have a
visible consumer before an overwrite **if** all indirect destinations
are generated PC literals and call continuations? Use the repository
recognizer at `9c3ef857160:projects/hipblaslt/tensilelite/tensilelite/
SgprHazards.py:_objdumpIndirectTargets` and `C/instrument.py:branch`.
Start with s11 live at the join **and** independently at every detected
literal target and every `s_swappc_b64` continuation. Explore both direct
successors, stop at first explicit touch, exit or transfer. Retain
unknowns and unmatched PCs. A surviving use may be a false positive;
no uses would still not prove arbitrary runtime indirect destinations,
implicit operands, write retirement, lane behavior or a timing mechanism.

**Command/done.** On the same W4d site set, not a label-defined subset:
`tools/gfx1201_10/cpu.sh -m cpu11.continuations --write` then `--check`
and masked `-m unittest cpu11.test_continuations`, at the first
implementation pin. W1 files and controls as W4d, W3c untouched. Report
the roster and four controls separately by 05:00 PST. No change to the
draw, score, receipt criteria or held-out timing. No new feature or price.

### W5c. No explicit s11 use before a destination under W5b [CPU]

`C/continuations.py:entries,first,inspect`, `W/w-continuations.json`
SHA-256 `81ae0fd6ab70…`. From all 439 roster joins, 17,422 recognized
PC literal sites and 59,924 call continuations, the **first explicit**
s11 mentions were 439 `s_mov_b32` and 976 `v_cmp_u_f32_e64` destinations.
On the four controls separately: 158 literals, 968 continuations, four
and 32 such destinations respectively. No unmatched PC pattern or
possible first source in either scan. These count distinct offsets per
linked body, not executions. `C/scratch.py:linked` checks each image,
body and patch. W4d `--check` still gives `dd8db1c897d6…` under its
original stopping rule. W5b tests include a jump over a write, a return
to an aliased read and an unknown target.

This narrows the concern: propagating the different s11 value into an
explicit source would require a path outside this target model or a
failure of the overwrite assumption. It does **not** prove arbitrary
register-computed targets, all-lane effects or timing isolation. Keep
J/H a guarded work contrast, not a pure dependency-latency measurement.

### W3f. All untimed gates and release reproduced [CPU only]

`tools/gfx1201_10/cpu.sh -m cpu11.receipts` → `6a49470b7b00…`.
`C/receipts.py:trace,prior_for,boundaries` joins E94 `43178fa8b1a:
graph/eval11/w-gate.json` (`6144c134a6c6…`) to B31 `fb9c84bc1b0:
graph/burst11/wh-gates.json` (`6b930a9c6dcc…`) and its public ledger.
Jobs **68905788, 68905814, 68905839, 68905874**, ordered 24 each on
the B23 binding. All four raw ledger byte digests match. Gate 4 alone
ran from B30 `ce07ae85192`, direct child of B29 `2da70e82ab0`.
`w-gate.json:submissions` has those origin pushes at 01:18:53 and
01:09:30 PST respectively, before the affected jobs. Verified identical
ptq registry, gate seal, Slurm worker, submitter and four runner sources.
Only the exact fourth job has this exception. **Not** a timing exemption.

`C/receipts.py:decode,gates` reconstructed the original generic DEVICE
line from the qualified binding. Replayed all raw stdout, empty stderr,
raw and reader transcript hashes and W1b-format headers. **96** exact
selections by index/UID/symbol, **480** serialized packet bindings,
**1,920** arm/fill results matching the corresponding native D, **zero**
event slots. Reconstructed `encode(records)` `4d9cbae21ec8…` and even
the full B31 audit `b32cb85dd095…` by adding the decoded bodies back
to its projection. This verifies published data, not private storage.

`C/receipts.py:release` checked E95 `40597fc501a:graph/eval11/w-release.json`
ptq `c1f25f118dc5…` against those records, all seven evaluator sources,
E88 and E91. Last gate ended 01:20:55 PST; E95 observed on origin
01:27:06 (`6d7a1b510e3:notes/codex-review-12.md`, W gate review).
Still require a separate, pushed timed seal and public evaluator
disclosure. Tests `C/test_receipts.py:ReceiptsTest` use the exposed
gate and synthetic events only.

### W3g. One timed command, two arithmetic checks [no observations]

**Verified command, not execution.** `C/receipts.py:timing,files` via
the W3f command checked `d5bff977b47:graph/burst11/wh-timed.json`
ptq `3db8db431afb…`. Exact B29 kit plus four gate receipts and all
192 gate stdout/stderr hashes, E95 and W3c. Tags `wh-first-01…04`,
then `wh-repeat-01…04`, same E88 commands in groups of 24. B34
`orchestration/bin/ptslurm:worker_source,registration` takes the E88
worker bytes from B29. `prior.commit` must stay B34, with actual
submitter HEAD recorded separately in `submitted_from`. The final
transport digest from `tools/burst11/w_events.py:check` is an ordered
hash of raw transcript hashes, not an evaluator label commitment.

**Arithmetic.** E95 `tools/eval11/shadow_score.py:observer,evaluate`
loads W3c itself; calling the same scorer twice is not independent
evidence about the formula. `C/crosscheck.py:centers,observation,primary`
therefore also checks W3 without using that scheduler or scorer for
the reference calculation. Use independent matrix indexing from the
initial wire permutation, mirror columns `i,11-i` in a 12×12 log
matrix, check every first/repeat median and within floor. For the
primary use only the first B/N, average sorted loss positions 48 and
49 (one-based) for each resample, subtract the corresponding reference
median, sort the 10,000 differences, interpolate at .025 and .975.
Require agreement to 1e−13 log, **not** a tolerance for passing the
test. No new prediction or selection. Synthetic checks only until P7
disclosure: `tools/gfx1201_10/cpu.sh -m unittest cpu11.test_crosscheck`.

### W3h. Public-only reader ready [before disclosure]

E96 `91274cfb63f:tools/eval11/shadow_audit.py:seal,reveal,disclose` and
`shadow_trace.py:transport,custody` define the published format. W3e
`cpu11.result` is the consumer. `C/result.py:disclosure` first requires
the **score** on the evaluator branch. It then pins the addition commit,
checks W's P7 witness and a distinct prior hash-only commitment, the
label hash, report links and ptq ledger. `custody,observations` check
the signed-off venue, B34 command and actual submission HEADs, barriers,
original wires, gate identity and both independent passes. `assess`
uses the W3c scorer, W3g arithmetic and evaluator result. `decision`
copies the original graph into a **new** file with measured evidence;
no rewriting W3c. Synthetic `C/test_result.py:ResultTest` includes a
case with both error wins but a control veto. No labels consumed here.

**Transport progress only.** At `0dfce0718fb:orchestration/ledger/ledger.jsonl`
the first three public pairs (68905932, 68905937, 68905960) match the
single B34 prior, in the registered order. First two submitted at B34,
third at `60733a4fb12`. `C/receipts.py:prior_for`, `C/exposure.py:ledger`:
pair hashes `9f459683d69b…`, `dd15eb9c71ac…`, `cc183ce65bc4…`.
No inference, score or fallback from a prefix.

**First barrier.** `a106ec7cd10:orchestration/ledger/ledger.jsonl`,
`wh-first-04` 68905965, submitted at `60733a4fb12`, pair hash
`755c2738dae7…`, exit 0 at 01:39:42 PST. `f4c9e57c9e5:notes/codex-review-12.md:R87`
independently checks all 96 process receipts. Neither an end-of-wave
receipt nor an intermediate digest suffices for a W result.

**Regression checks at `bddd182587d`.** The eight CPU11 ptq file
hashes match. Repeated W3a `--check`, the A1 native work and archive
replays, C1 patterns, W1b complete attempt, W2d and W4h public replays.
Applied the three B1 patches to just the original three paths from
`268675db651` in a temporary directory; all bytes match `1b34d993faa`.
The six cached public inputs still match `W/gfx1260-mock.json:source_sha256`.
No rebuild. For a reader-only integration check, took the 96 E94
headers, inserted 144 **synthetic** slots (16 µs event, 1 µs enqueue)
per phase in `C/wire.py:slots` order and round-tripped through
`C/witness.py:adapt`, `C/wire.py:receive`, `C/result.py:observations`.
All 1,344 contrasts and within floors were exactly zero as required
for constant inputs. No event input, mock scores or files retained.

### W3i. Held-out W — setup magnitude passes, gain precision fails [December 18]

**Primary, all 96 first passes.** E99 `ca1942c3d26` disclosed the
labels after W3c `b841f74aa34` and E98. No exclusions, effect-size
filter, substitution or pooling. `graph/cpu11/w-score.json:score`
reproduces `graph/eval11/w-score.json:comparison,contrasts,margins`
at E99. On B/N (native +1 versus native +8), median absolute log
error was **.013043 total**, .025904 issue, .031556 zero. Stock and
warm traffic had identical predictions to zero. Total minus reference,
difference of medians, 10,000 paired body resamples at 11020:

| Reference | Error difference | 95% percentile interval |
|---|---:|---:|
| Zero | −.018513 | [−.022510, −.013832] |
| Issue | −.012861 | [−.018005, −.008476] |

Both upper bounds are negative. Neither endpoint control triggered
the W1 veto. **The W1 primary passes.** This supports the *frozen*
setup-cost hypothesis on this distribution, not a measured 462-cycle
latency, a percentage attribution or a new production coefficient.
`C/evaluate.py:paired_gap,evaluate`, `C/crosscheck.py:primary`.

**What changed.** Percentages below are `100 × expm1(median log)`
of paired within-body latency contrasts, positive slower. Limits are
descriptive first-pass **log** intervals, not seven new primary tests.
Gap = median absolute paired change across passes in log units. Counts
are first resolved / also confirmed on repeat (out of 96). See W1 for
the arms, `C/contrast.py:mirrors,measure,panel`, `T/score.py:classify`
and `graph/cpu11/w-score.json:score.contrasts,score.diagnostics`.

| Contrast | First % | Repeat % | First median log 95% | Gap | Resolved / both |
|---|---:|---:|---:|---:|---:|
| B/N native | −2.8304 | −2.8107 | [−.0333963, −.0238456] | .002368 | 36 / 31 |
| J/G guarded | −2.9495 | −2.9169 | [−.0338594, −.0265854] | .001965 | 36 / 29 |
| H/G order only | +.1119 | +.1654 | [+.0000005, +.0027894] | .002627 | 6 / 6 |
| J/H setup only | −2.9777 | −2.9790 | [−.0339568, −.0258356] | .002137 | 33 / 26 |
| G/N +8 endpoint | +.0740 | +.0019 | [+.0000072, +.0012595] | .001633 | 0 / 0 |
| J/B +1 endpoint | +.0764 | −.0507 | [+.0000078, +.0013387] | .001744 | 0 / 0 |
| U/N exact clone | +.0248 | −.0011 | [.0000000, +.0008007] | .002284 | 0 / 0 |

**Interpretation.** The large guarded change follows the work of the
positive block, not the typical change in order. J/H removes the setup
at +1 coordinates; H/G keeps the +8 work. Their log changes add to J/G
per mirrored block, not necessarily after taking separate medians. The
near-zero controls clear the veto, **not** an equivalence test. U/N
block SD medians .00927 and .00961 log; B/N median within floor .01002,
between and effective .03500. The endpoint shifts are on the scale of
the small H/G panel shift. No uniform claim that order is harmless.

**Descriptive co-occurrence, not a new predictor.** Of the 33 resolved
native wins, 30 had a resolved J/H win and no resolved H/G change, one
had just an H/G win, two had neither. All **three** resolved native
losses had an H/G loss confirmed on repeat and unresolved J/H; two
other H/G losses had unresolved native effects. Of 28 repeat-confirmed
native wins, 25 also had a repeat-confirmed setup win. A zero order
price can miss real individual costs. This observation cannot identify
cache traffic or assign the residual to L2. Reproduce with E99
`graph/eval11/w-labels.jsonl:case,first,repeat` and the frozen reader:

```sh
tools/gfx1201_10/cpu.sh - <<'PY'
from collections import Counter
from cpu11 import contrast, supply, wire
from graph_origami.evidence import parse
raw = supply.blob('ca1942c3d26', 'graph/eval11/w-labels.jsonl')
labels = list(map(parse, raw.splitlines()))
rows = contrast.panel(*[{item['case']: item[phase] for item in labels} for phase in wire.EVENTS])['rows']
for field in ('resolved', 'both'):
    def sign(value):
        return ('faster' if value['log_ratio'] < 0 else 'slower') if value[field] else 'unresolved'
    print(field, Counter(tuple(sign(row[pair]) for pair in ('B/N','J/H','H/G')) for row in rows.values()))
PY
```

**Why the graph does not enable anything.** Total and issue both
predicted a gain for every case: 33/36 (91.7%) signs correct among
resolved B/N measurements, exactly the always-faster rule. Precision
is **33/96 (34.4%)** counting all 60 unresolved calls in the denominator.
The S9.4 20-call minimum is met but 80% precision is not. Twelve total
forecasts exceeded twice the between floor, 11 of them resolved faster;
that subset cannot rescue the failed gate. **Zero candidates.** First
pass Spearman .402 total versus .578 issue, undefined for constants:
lower error does not imply better ranking. `C/evaluate.py:method_summary,
margins`, `graph/cpu11/w-score.json:score.margins` give the following
overlapping summaries of total, not independent replications:

| Margin | n | Predicted % | Observed % | Median abs log error | Resolved gains / resolved |
|---|---:|---:|---:|---:|---:|
| K=16 | 2 | −2.619 | −2.408 | .002160 | 0 / 0 |
| K=32 | 12 | −7.126 | −4.998 | .016591 | 8 / 8 |
| K=64 | 82 | −3.205 | −2.708 | .012791 | 25 / 28 |
| Short | 93 | −3.400 | −2.858 | .013140 | 33 / 35 |
| Original | 3 | −2.673 | −1.720 | .011584 | 0 / 1 |

**Custody and commands.** One Linux B23 device, HIP 0, D25d RX 9070 XT
gfx1201, G2950200, 64 CUs, 304 W, ROCm 7.1.0, HIP 70125424. SCLK
samples 0–3297 MHz and MCLK 96–1258 MHz, not a clock lock. B34
`d5bff977b47:graph/burst11/wh-timed.json:commands,binding` after E95
`40597fc501a`. B40 `dbdee98bad8:notes/codex-burst11.md:B40` first jobs
68905932, 68905937, 68905960, 68905965, then 68905993, 68906001,
68906004, 68906032. Last submission followed a local preflight refusal,
not a second dispatch (B39). `graph/cpu11/w-score.json:timing` checks
actual submission commits as well as B34. Command windows 01:32:18.100
to 01:52:36.209 PST, sum 461.064 s, span 1,218.110 s; neither is GPU
busy time (also `cc2435cbe7f:notes/codex-review-12.md:R95`).

The B40 transport digest `dd4625feca03…` is distinct from E98
`c77fdd7c51c:graph/eval11/w-commitment.json`, on origin 01:55:55 PST,
label SHA-256 `ae0e4e353fcef63e0e554812f6a7bb23f5991662c5e7927ca23b563bb1370704`.
E99 `graph/eval11/w-reveal.json:all_registered` covers 14 plans. W3h
`bddd182587d` ran unmodified after publication. From this directory:

```sh
tools/gfx1201_10/cpu.sh -m cpu11.result --write
tools/gfx1201_10/cpu.sh -m cpu11.result --check
```

`C/result.py:disclosure,custody,observations,assess,decision` replayed
192 independent processes, 27,648 raw and canonical slots, all 1,344
log contrasts and the exact label bytes. No gate drift. Reproduced E99
score fields and independent W3g calculation. CPU score `2b9e0ddf066b…`,
new `graph/edits/codex-cpu11-w-result.json:measured_delta` `e2ff863cf55e…`.
W3c remains untouched. No new weight, substitution, retuning, USO
claim, multi-start inference or transfer to another device.

`1e7f5b454f7:notes/codex-review-12.md:R96` independently verified
the raw-slot reduction and `ed8893486ea:notes/claude-steer-11.md:S34`
reproduced the primary. For implementers: W1 uses
**max**, not the sum, of the two setup estimates before adding the
traffic endpoint (`C/forecast.py:combine`). Do not count issue twice.

### W2e. Public verification of the cache refusal [B8, no event data]

`dc715b0aa10:graph/burst11/w-cache-audit.json` is byte-identical to the
**previously committed digest** at B11 and W2d, not another job. Verified
the gate (68905226) and counter job (68905288), both raw JSONL ledger
hashes and the eight distinct process receipt hashes. For each process,
`coverage.*.sha256` matches `d4289c4598c7…`, the digest of a complete
ordinal 1–760 stream with neither counter positive. Reconstructed only
this **encoding** (`tools/burst11/w_counters.py:check`), not the raw
profiler data or joins. All eight failed for silence; the public audit
has no score. This strengthens the provenance of W2d's refusal, **not**
evidence for zero misses or a null H/G effect. No score reconstructed.

`tools/gfx1201_10/cpu.sh -m cpu11.counter_audit` → `aafd3a79cb02…`.
`C/counter_audit.py:check,ledger,silent,remaining` also replays the
command changes from R48 through B19 `4e7c73224bd` (`f4114109558d…`)
and B39 `a73d26ba7aa` (`a06bfc6a8a03…`) under the runner's ptq seals.
Remove the cache command and group, add the 06:00 PST deadline and
update the worker; from B19 to B39 **only** the worker hash changes.
Same exposed controls, B8 binding and W2b directions. B41 reports EA
68906044 pending at 02:05. A seal or submission is not a measurement.

**Handoff to burst11.** B39's EA, SQ and size groups belong to the
runner's separate B8 record, not the B23 held-out score. No further
acquisition requested. As of B41 no admissible contrast from these
groups is available here. For any later receipts, use B39's
`tools/burst11/w_counters.py:check` and W2a `C/w2.py:shifts` against
the unchanged `graph/edits/codex-cpu11-w-linux.json:predicted_delta.counter_signs`:

- Expected wave32 counts per launch on s000–s003 respectively: 1,156,
  1,404, 572, 704. No modeled shift in `SQ_WAVES` or `GL2C_EA_RDREQ`
  on any contrast; `SQ_INSTS_VALU` down on B/N, J/G and J/H only.
  No prediction for EA writes or size bins.
- A silent event in any process or inconsistent wave count invalidates
  the group. Otherwise report only directions that beat all three
  absolute control shifts in each pass with the same sign. Inconclusive
  is not zero. No profiled time labels, conversion to bytes or transfer
  to B23. These controls cannot change either W3i decision.
