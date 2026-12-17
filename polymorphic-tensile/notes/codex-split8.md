# Can the graph price split-K on fresh MI300X ExactLogic incumbents?

## S0. Contract before predictions, gates or timing (December 17, 2026)

**Question.** Does the fixed native Origami extension beat *no change* on
median absolute log ratio error? No kernel choice, tuning, transfer to a
different problem, fitted correction or production change. All paths below
are under `polymorphic-tensile/` unless otherwise specified.

**Prior results, not this panel.** `notes/codex-splitx.md:B30` found a
gain over zero on 20 UIDs, mostly losses to splitting; the three underfilled
cases went the other way on magnitude. `notes/codex-splitcost.md:C17`
could not establish a gain on 25 held-out transfer UIDs despite good sign
and rank. `notes/claude-steer-7.md:T18.2,T20` likewise did not establish a
gain overall. Do not reuse any of those measurements as labels or prices.

**Claim and command.** Build the CPU frame from the scoped Equality and
FP16 GridBased releases of `tools/detaxis/build.sh:devices` and the two
BF16 B-transposed GridBased families (`tools/split8/devices.sh`). Only
batch-one source keys, one problem per main text, one prescribed split per
problem. Check both exposure tiers through phase 6, the phase-7 frames and
wave 1, including body aliases, UID, symbol, typed macro tile with DepthU,
and problem. Stratify across dtype, layout, size, fill and macro. Use the
library's first heuristic answer and require identity with the serialized
incumbent. A miss or gate failure is a refusal, never a substitute.

**Graph intervention.** Compare USO1 forced GSU=1 (A) to USO1 GSU=2 or 4
(B), keeping the incumbent's coalescing and round-robin bits. If automatic
GSU already prescribes 2 or 4, B is the split setting and A the unsplit
counterfactual; label orientation explicitly. The main text stays fixed:
compare packed launch words, grid, workspace and the additional PostGSU
instead of pretending this runtime edit creates a new assembly kernel
(`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`,
`:2122`, `:4969`; `tools/splitx/probe.cpp:Packet::bind,Arm`). Include the
helper in the event time. Use `tools/graph_origami/backend.py:close,predict`
and the fixed mechanisms of `tools/graph_origami/extensions.py:resolved_launch,options`
on the same recipe at both endpoints. Stock's unmodelled split is a
baseline, not evidence of physical equality. Commit hashes and predictions
before timing; `orchestration/bin/ptq` for freeze, check and ledger;
`orchestration/ptpool.sh` only, on the primary 750 W machine.

**Measurement and decision.** Reuse `tools/splitx/probe.cpp:gate,timed`:
bitwise exact-product and duplicate rows and columns with replay under
different poison, then 8 alternating ABBA/BAAB blocks (4 warm + 48 hot
calls per slot). `tools/splitx/score.py:paired`: median of block ratios of
two-slot means, positive = slower. Report block-ratio SD and same-arm
mirror floor (larger arm's median absolute mirror difference divided by
pair mean). Count direction resolved beyond the floor and size beyond
twice the floor; additionally report sensitivity to the larger of SD and
mirror floor. Ties do not predict a direction; constant rank is undefined.
Report Spearman and median |ln(predicted B/A) − ln(measured B/A)| on all
valid pairs. Primary comparison: extension median loss minus zero's,
paired bootstrap over unique bodies, 10,000 draws, 95% percentile interval;
improvement requires the upper endpoint below zero. Cuts are descriptive.
No blanket enablement follows even from a win.

**Hypothesis, not a CPU price.** A larger filled grid might lower effective
cycles/ns. `notes/claude-steer-7.md:T20` shows why neither the reference
clock nor a fitted constant near 1.55 identifies the effect. In a separate
counter replay on this pool, extend `tools/underfill/busy.hpp:select,receive`
to collect tie-high `GRBM_COUNT` (G) and `GRBM_GUI_ACTIVE` (B) together per
dispatch and XCC, with matching profiler duration C. Record a HIP-event
window E bracketing exactly that dispatch, separately for main and helper;
test B/E = (B/G)(G/C)(C/E). Check counter availability and simultaneous
collection, nonzero counts, B ≤ G, dimensions, launch identity, short-window
overhead and C/E against a duration ladder and a clock reference first.
Do not interpret G/C as actual frequency unless scope and clock domain
validate; if unavailable, keep the edge unpriced. The installed ROCm SDK
counter definitions (`counter_defs.yaml:GRBM_COUNT,GRBM_GUI_ACTIVE`) and
the CPU graph alone provide no such readings. No hardware rate inferred
from board snapshots or timing labels; no evaluation-set fit.

## S1. CPU registration, no GPU labels

Run from `polymorphic-tensile/` with `PYTHONPATH=tools` and `python3 -B`.
`tools/split8/screen.py:inventory,exact_keys` crosswalk the two D3 releases
(`tools/detaxis/build.sh:devices`, D3 image hashes) and the two additional
BF16 GridBased families (`tools/split8/devices.sh NEW_DIRECTORY GENERATOR_BUILD`)
to source at `4f37c8e01cc`. Recompute with `python3 -B -m split8.screen`;
`--write` creates, never replaces. This reads the actual shipped-logic
YAML, the serialized table and UID inverse and the main ELF function
bytes and ABI (`tools/usotail/registry.py:object_table`). Identity is
release scoped. A top-1 miss will not be repaired by forcing a kernel.

**Disjointness.** `screen.py:exclusions,block_panel,source_uids,admit`
and `tools/detaxis/registry.py:expand`: ledger 7 revision 2 (both tiers,
including registered but never timed), F1 source and run keys, D3 and
column, then all 1,568 wave-1 shapes. Exclude both the nominal source
UID and typed macro, and the actual device pick, including skips. Join
the latter by (device release, index) and check UID and typed macro. The
wave has **842** distinct picks, not just the 803 with a valid gate
(review-9 S0); even the 58 without a pick exclude their shapes. Close
the UID/symbol/body alias sets on all three releases. Phase 7's channel
reader was not a GEMM panel (`notes/codex-chanphase.md:P0,P13`). Hashes
and counts: `graph/split8/plan.json:history`. The steer-7 `admit` result
is zero hard/soft hits or warnings. Sixteen informational untyped tiles
are not typed-macro matches (`tools/steer7/exposure_ledger.py:check`).

**Frame.** `screen.py:compatible,candidate,select` finds 7,930 source
keys on 226 eligible bodies. Greedily balance dtype/layout, then relative
grid fill, natural split, size class and typed macro, with stable hash
tie-break; cap at 64 per dtype/layout and three per macro. Keep unique
UID, symbol, main text, problem and even numeric index within this panel.
The last restriction avoids a cross-release index collision; it is not
a claim that a number identifies a kernel across builds. The result
(`plan.json:rows,kernels`) is **177** candidates / **94** typed macros:

| dtype | NT | TT | total |
|---|---:|---:|---:|
| BF16 | 60 | 49 | 109 |
| FP16 | 38 | 30 | 68 |

There are 28/8/7 medium and 50/40/44 large (long/mid/short K, cut at
512 and 4096, like `orchestration/libsample/sample_logic.py:size_class`).
No NN/TN or small-class inference. All use auto GSU, GSUC=1 and RR=1.
`natural` is the analytical setting from `ContractionSolution.cpp:calculateAutoGSU`
on this batch-one GA2 frame, not a measured dispatch. In 94 cases B adds
g=2 to an unsplit reference. In 35/48 cases B restores natural g=2/4
relative to the forced-unsplit A. One Equality and 176 GridBased cases;
the latter use the same zero bias in both arms, not a new epilogue choice.
The graph prices a warm fixed launch, not bias or host overhead separately.
Same per-case USO1, FP32 compute, alpha 1, beta 0. No assembly edit or
pattern database; add an existing helper and repack the same main text.
