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
