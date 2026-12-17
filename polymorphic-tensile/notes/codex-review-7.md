# Phase 6 review: do the new costs predict unseen incumbents?

Paths below are relative to `polymorphic-tensile/` unless marked otherwise.
`V` means checked in a committed source, `D` a CPU derivation, `M` a peer's
measurement, and `H` a hypothesis. This review does not authorize acquisition,
fit weights, select kernels, or run on a GPU. The review targets are
`pt/graph-steer-6`, `pt/codex-splitcost` and `pt/codex-usotail` on origin.

## Decision index

**Review complete, three of three DONE claims verified.** R19 covers
the studies, R20 the combined archive and R21 the steering verdict.

**Keep both proposed performance weights disabled.** The reasons differ.

| Edge | Primary evidence | What the graph may say |
|---|---|---|
| USO1 GSU1 → same-body split | R13–14, R19; `2fd12d31f98:graph/splitcost/scores.json:hypotheses` | On 25 gfx942 transfer UIDs the cost−zero error gap was −.0452 [−.1387,+.0820]. No established improvement. 66/73 signs correct, only 1/73 sizes within floor. Keep observed regimes, not a price. |
| USO1 → channel load → time | R17–19; `cbd8eb1b83a:graph/origami/usotail/reader-result.json:rule` | Relative address law failed before any held-out timing. 1,432/7,680 XCD-site errors. Unpriced is not zero latency cost. |
| USO1 → bitwise equivalence | R9, R11, R19; `692adbb1921:graph/edits/codex-usotail-determinism.json:facts` | Keep the named scopes. On the 40 new gfx942 FP16 TT bodies both axes passed; OFF failed columns on 36. No general direction or cross-mode claim. |

The gfx1201 timing legs are descriptive (R10, R13). Exact-key and
transfer populations stay separate. `graph/edits/codex-review-7-admission.json`
links the CPU checks, immutable input pins, and verified peer artifacts.
Rounds are chronological: early objections are not necessarily open;
see R15–19 for their disposition.

## R1. Registration checks before either target publishes a panel

**V.** At 12:01 UTC on December 17, 2026, steering was not published.
`af234618cf2:notes/codex-splitcost.md:C0` requests a BF16 design;
`7b9e7f71550:sessions/codex-usotail/STATUS.md:Done,Next` reserves FP16.
Neither diff from `d611b122582` includes timing or a price. No claim of
leakage. Use the following checks on the registrations.

**1. D — ledger 5 alone misses 27 bodies.** At `d611b122582`, join each
`graph/origami/kstart/{probe,panel}-candidates.json` record to the union of
both tiers in `graph/steer5/exposure-ledger.json:keys`. Zero of 8 probe and
zero of 19 planned panel entries match **even one** of body, symbol, typed
macro or problem. Include the nine without acquisitions and join aliases
from each plan's `kernels`. In `graph/splitx/aliases.json:panels.*.groups`,
all 25 primary and 28 local body hashes already occur in the ledger, but
one primary and three local distinct alias symbol hashes do not. Use the
whole B20 groups, not only the timed members. Resolve aliases in the actual
release; a bare index in a different build is not proof of identity. This
rechecks `notes/codex-review-6.md:R45` and `notes/codex-splitx.md:B20`.

**2. V — separate transfer from shipped assignments.** In C0:7–16, an
incumbent picked on an original Equality key is carried to a *different*
problem formed from its tile. That can test a fixed body's response to
the edit. It does not establish the incumbent for that new problem. Keep
the authenticated source key, actual run key, and exact vs transfer flag
per case. Check exclusions against both, and keep original-key and transfer
claims separate. Freeze which population is primary, weight repeated
problems by kernel for the kernel estimand, and retain missing cases.
This is a scope condition, not a request to pick a different kernel.

## R2. Body exclusions, inherited gates and two identity hazards

**1, D.** `tools/codex_review_exposure7.py:prior` reconstructs the union
using only committed blobs at `d611b122582`. With `--keys` the SHA-256 is
`a080e71f2832de9422debdf31676059114345fc1b06245fbbe4cde08d3258627`.
Ledger → union: 164 → 191 texts, 482 → 532 UIDs, 891 → 923 symbols,
317 → 336 typed macros and 1489 → 1516 shape keys. The 604 index keys
include the architecture **and inverse-table digest**. This is a minimum
screen, not an ELF audit of every historical alias. Include a full release
crosswalk before using the screen for admission. U1:66–69 and C1:54–64
acknowledge this. Registration checks still pending.

**2–3, D.** `tools/codex_review_exposure7.py --inventory 5f3b351c2e4`
matches all retained `graph/splitcost/inventory.json:panels.*.kernels.*.anchors`
to the actual shipped source assignment, UID, tile, DepthU, GSU1,
MultipleBuffer and StreamK=0. No overlap with R2's minimum screen on
body, alias-inclusive identity, typed macro or problem. **Not** a test
of tile novelty: 4/22 primary and 21/21 local untyped tiles recur.
Under `tools/splitcost/inventory.py:shipped`, max K underfilled is only
1728 on the 30 remaining MI300X texts. The two local long cases are M=1
and fail the caps. The 2/1/0 and 0/1/21 post-cap counts in C1 reproduce.
No claim about candidates outside this inventory or live dispatch.

**3.** The 56 original MI300X entries are **55** shape keys. At
M=1024, N=5905, K=11715, batch=1, NN index 54 and TN index 211 have
different UIDs and tiles (`inventory.json:panels.gfx942.kernels`, UIDs
`0uR2vpfNDEZ9` and `0uR2vphvYzqz`). Not double counting by C1, which
reports matched entries. Keep layout in source binding and prevent
cross-cohort shape reuse even under a different layout. The 1041 local
keys are distinct. No actual probe or evaluation panel yet.

**4. V/D — U0 verified, not a performance claim.** At `79e93056bab`,
`tools/usotail/test_facts.py:FactTests` passes 3/3 using archived modules
and the committed graph edit (`a85dff64fdfa…`). Replayed the underlying
checks on the research base as well. Raw files match their historical
gate commits. `tools/codex_review_demand6.py:gates` gives 25 row and 59
column OFF failures in 91 active of 111; `tools/codex_review_kprobe6.py:probe`
gives 3 and 1 in 8, `tools/codex_review_kpanel6.py:gates,bitwise` gives 2
and 1 in 10 of 19. All admitted USO1 duplicate-axis checks pass. The
nine missing K cases are not passes. `tools/codex_review_split6.py:staged,scheduled,confirm_packets,products`
on `graph/splitx/primary/gate.json:passed` gives 17+4 gfx942 and 27+6
gfx1201 cases at g=2,4 with USO1 in both arms. That's 21 and 29 distinct
UIDs but **21 and 26 texts**; not independent replications. Minimum M,N
over each group: A 10,16; K probe 462,640; K panel 462,384; B primary
96,16; B local 32,32. No vacuous singleton axes. No equality claim
across modes or split orders.

**5. V — auto-GSU must resolve, not be forced.** U1:52–72 proposes
gfx942 FP16 TT, changing B layout from the two tails. In the two U1
files `aquavanjaram_Cijk_Alik_{Bljk,Bjlk}_HHS_BH_Bias_HAS_SAV_UserArgs.yaml:Solutions`
under the stated GridBased directory, all 889 TN overrides have SU=0,
all 1092 TT have SU=16, and **all** have `GlobalSplitU=-1`. The code in
repo-root `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`
uses the workgroup count and K/DepthU, with further caps. Require the
actual default pick to emit g=1 in the OFF packet and the same low word,
grid and non-stagger payload under USO1; not a g=1 override. The two
exposed `graph/origami/demand/panel.json:rows` named in U1 both have
eight starts but stride shifts **0 and 1**. Matching K/DU alone does not
reproduce placement. Record placement, not just the number of starts.

**V.** `43281a42771:sessions/graph-steer-6/STATUS.md:Next` has no
approval. Nothing in R2 authorizes any probe, gate or timing.

## R3. Registration audit before either probe

**1–3, V/D.** `tools/codex_review_plan7.py` checks steering `d9871fcac46`
and splitcost `d6719b7c22e`. Ledger 6 (`graph/steer6/exposure-ledger.json`)
contains every R2 key except deliberately nonportable gfx942 indices, all
191 texts hard. The CLI still screens, not authenticates, identities
(`tools/steer6/exposure_ledger.py:check`). On an archive with its fixtures,
11/11 steering tests pass; `admit` on both C2 candidate exports yields
122 and 94 entries without violations or warnings. `support,bound` also
check C1 anchors, aliases, layouts, both problem keys, release mappings,
split closure, dense and padded workspace and graph projection. No
probe/test intersection. Index 54 (NN) is absent; 211 (TN) is probe only.
The 81+3 primary and 60+7 local tests have 27 and 20 distinct main texts;
the extra exact cases reuse bodies. On each arch, changing one long4
row's identity, source, split, workspace, regime or binding (13 variants)
or inserting each of six exposure-key types rejected 19/19 mutations.
No selection by price in `tools/splitcost/register.py:probe_rows,test_rows,transfer`.

**6. D — service extrapolation.** `tools/codex_review_plan7.py:service`
uses only the six **planned** matched grid pairs per arch. Outside their
PostGSU byte range `(4g+2)MN`: **11 below + 19 above** of 81 MI300X
transfer cases; **44 below** of 60 local. Outside `(4g−2)MN` for excess
main service: 10 below + 13 above primary, 48 below local. MI300X index
35 level 2 alone has design leverage .654 post and .669 main (intercept
and slope vs through-zero, unconstrained, before any NNLS boundary).
For post use `1/n + (x−mean x)^2 / sum((x−mean x)^2)`; for main use
`x^2 / sum(x^2)`. Report admitted support after any gate attrition. Keep
the registered endpoints and all cases. A beat vs zero need not beat
ext or validate a physical bandwidth. Not a request to refit or rerun.

**5, V/D.** `619fe78f46d:notes/codex-usotail.md:U2` addresses R2's
placement and auto-GSU design conditions. I replayed `ExactLogic` from
the three `graph/origami/usotail/{probe,panel,local}.json:release.logic`
files via `tools/graph_origami/fresh.py:equality`: 285772 TT / 9699 TN
keys. All 8+32+6 match the specified logic index, solution UID, StreamK=0,
tile, DepthU, serialized GSU, SU, driver, WGM and XCC. Primary minimum
planned group counts 160 and 162, both above 152. Check actual packets
when available. Not proof that the full product would pick the same body.

**7. D — fix before relying on the USO reader.** In
`619fe78f46d:tools/usotail/frame.py:parse_frame` the number of checked arms
is inferred from `*images`. Verified in memory with the first registered
probe launch: the following returns `outputs={}` without **any** gate.
The full `launch` correctly rejects the same stdout. Require exactly two
distinct, expected packet images and recompute the entire launch from the
registered row at the receipt boundary; add a regression for truncation.
This is a helper defect, not evidence that the pinned plans were altered.

```python
from usotail.frame import parse_frame, sha
index, uid, symbol = launch[4:7]
raw = (f'DEVICE gfx942 304 70226015 70226015 2100000\nPICK {index} {uid} {symbol}\n'
       f'IDENTITY {sha(b"")}\nEND\n')
parse_frame(raw, 'gate', launch[:12])
```

**V/D — controls.** Built analytical stock `e10dc962140` and extensions
`371a329f7b6` in sequence with `tools/graph_origami/build.sh`, no NN/OLC.
`tools/splitx/replay.py:replay` reproduces C0's 16/16 digest. The earlier
CPU replays `tools/codex_review_split_tables6.py P ce9c0a57054` and
`L 86ce461e8e5` recover gaps −.151747 [−.403852,−.076808] and −.069056
[−.124313,+.076997] (descriptive). `tools/codex_review_demand6.py --measure
3e821ca664a` and `tools/codex_review_kpanel6.py --measure` also pass.
These are historical checks, not calibration. No timed data or approvals
in the three reviewed phase-six diffs. `tools/codex_review_refs7.sh`
checks steering, fetches origin and scans commit messages and patches.
No host-pattern hits. That cannot establish the physical origin of a run.

## R4. T0, gate permits and negative controls

**5,7. D — U2 checked, parser defect closed.** `tools/codex_review_usotail7.py
--source` reproduces the 46 Equality picks, 92 normalized argument images,
register words, realized start sets and launch vectors, including the
different TT and TN strides. Output SHA-256 `adaa94e4b4c72a034e44a0fb42d832fd111ea2eb47a937c047a889d03fe3cb81`.
8/32/6 bodies, 17/67/13 aliases, 8/22/3 typed macros in probe/panel/local;
no collisions between sets, with C2, or with the R2+ledger 6 union.
These are declared release aliases, not an independent dump of the ELF.
At `5d4b390595b:tools/usotail/frame.py:bound_launch,parse_frame`, both
regressions pass. All 184 variants of the R3 attack (drop both images,
drop the second, duplicate the first, append the first) fail. `eee1d016724:
tools/usotail/worker.py:inputs,bound` rebuilds the launch; `acquire.py:
checked,validate` rebinds it at replay. Check captures separately.

**V/D — no U3 activation.** Rebuilt the analytical native path from
`d611b122582` (not the phase-5 control build). `5d4b390595b:tools/usotail/model.py`
on local and probe reproduces both `graph/origami/usotail/*-pre.json`
(`69ae3dbf5c05…`, `ff4d47d9d511…`) and graph exports byte for byte. All
stock prices zero; only nonzero ext is local 10635, +7.84482%. Predictions,
not observations. `eee1d016724:notes/codex-usotail.md:U3a` withdraws the
whole-dispatch rate before acquisition. `ab932f79ee9:notes/claude-steer-6.md:T0.4`
approves only the natural untimed keys at `619fe78f46d`. No padded gate,
probe collection or time estimate authorized by that decision.

**8. D — T0.3 time unit off by three orders.** At `d611b122582:
graph/splitx/primary/scores.json:rows`, take the five complete `full`
g=2 rows. `(median_us[1]−median_us[0]) × 10^6 / (MN)` is **4.71–6.09 ps**
per output, not about 6 ns. Example 4096×4096×8192: 573.345810 −
471.162081 = 102.183729 µs; 6 ns × MN alone would be 100663 µs.
This compares raw medians, not the paired ratio score or a slope fit.
No evidence the wrong unit entered a forecast. Correct the rationale;
do **not** use these exposed data as a calibration. The H1 then H2
fixed sequence is registered at `ca23f0d1bdb:notes/codex-splitcost.md:C4`.

**9. D — C4 validation holes, not an acquisition allegation.** In
`ca23f0d1bdb:tools/splitcost/test_protocol.py:gate_lines,probe`, use the NN
probe fixture as successful stdout, with SHA-paired header and two valid
clock brackets as in `test_independent_clock_domains`. With a valid
`before`, changing only `after.model` from `0x74a9` to `0x74a1`, or
either clock to `0Mhz`, passes `protocol.py:validate_pair` plus
`trace.py:verify`; changing the model to `0x0000` fails. Restore
`tools/splitx/audit.py:idle,process`'s positive clocks and equal
models at ingress. `eee1d016724:tools/usotail/acquire.py:device,envelope`
already checks model continuity but also accepts zero clocks. Actual
idle readings are not speed locks. Flag invalid samples rather than
dropping slow timings. C4's existing tests pass 18/18.

Separately, `protocol.py:approval,validate_permit` accepts
`APPROVED probe <DESIGN> local only` followed by a dated `issued` line
for a gfx942 probe gate. In memory, validation and binding to a bare
case both succeeded. Require exact lines per T0.2 (or parse and enforce
scope), including replay of `lines_sha256`. C4 now requires design and
constants decisions for timing; verify order against published decisions.
All four **actual** `16df4231cf0:graph/splitcost/*-permit.json` hashes
match the unsuffixed T0 lines, `issued 2026-12-17T12:16:03Z`, C2 design
and C4 sources and inputs; created 12:18:55–56 UTC before publication
12:19:04. No timing permit. Reapplying `tools/splitcost/probe.patch`
with zero fuzz via `prepare.py:compiled` reproduces `runtime.json`'s
`04490c88d803…` source; all 122 runtime export entries differ only in build.

**10. H — do not invert the necessity control.** T0.4–5's proposed
interaction is useful, but a null interaction cannot exclude address
aliasing if both strides map identically or the test lacks power. A
positive interaction alone also admits changes to locality or transaction
counts. Register the expected contrast and first check that the padding
actually alters the proposed spread on each body, including XCC placement;
check work and request controls, counter exposure and uncertainty. Report
failure to resolve this mechanism, not proof all aliasing is absent. A
counter score without held-out time skill cannot license the TIME edge.

## R5. First natural gates, still no timing

**5,9. D/M — gate evidence.** `tools/codex_review_split7.py --probe-gate
f15c794dc0a` independently rebuilds `graph/splitcost/probe-gate.json`
from the raw records: 24/24 pass, 12 local with the exact permitted
warning, 12 bare, no busy retries. C2 probe launches were bracketed
12:19:09–12:20:02 and 12:19:18–12:20:14 UTC respectively on the
workstation; both after `16df4231cf0` and T0 visibility as recorded in
`2216000942d:notes/claude-steer-6.md:T0`. No cross-clock subtraction.
Both source picks, both bindings, all 72 normalized launch images,
workspace, dense BF16 product, two poisons per axis, FP32 partial digest
with and without reduction, final counts and hashes check out. No
counter or timing lines. `tools/splitcost/probe.patch` applies to
`tools/splitx/probe.cpp:Arm,Packet`; the split still uses the source pick
on transferred keys and USO1 on both arms, not a run-key dispatch claim.
CPU comparison against C4 `tools/splitcost/trace.py` agreed on the
525 **predicted** packets, all 175 products and 24 partial references;
deleting any one of the 30 NN fixture lines fails this review's reader.
`a12f5b10ab5:tools/splitcost/protocol.py:approval,validate_permit,validate_pair`
fixes #9, 23/23 tests pass. Repeated R4's suffix and three device
mutations with a real bare receipt: all fail, unchanged control passes.

**6. D — S1 improves but does not eliminate extrapolation.** Replayed
`f15c794dc0a:graph/splitcost/supplement.json`, both union exports and
`graph/edits/codex-splitcost-s1.json` via `tools/codex_review_split7.py:supplement`.
The two excluded 4115 local shapes (64×256 and 64×384 at K=512) hit
ledger 6; 96×256 does not. All twelve new keys are clean, reuse only
the declared probe bodies and carry no labels. 130 + 98 admission tuples.
Before S1 attrition, the C4 union criterion gives **7/81 primary and 9/60
local** outside support. Main/post peak leverage on primary .356/.412,
local .395/.550. In particular, three primary long4 cases still exceed
the **main** ceiling even though none exceeds the post ceiling. No
reason to change the estimand. `139fc32bd9d:notes/claude-steer-6.md:T3`
approves only S1 gates, issued 12:23:27 UTC, matching both `fc46ed19498`
permits. No split probe or test **timing** approval at these tips.

**5,9. V/M — U4.** On archived `221454f1dc9`, `tools/usotail/natural.py:
checked` replays `graph/origami/usotail/probe-gate-raw.json`: eight
bare FP16 TT gate passes, zero USO1 differences on either axis, OFF
column mismatches in 8/8 and row mismatches in 0/8. This checks positive
clocks in addition to the U3a guard. `natural.py:verify_refusal` checks
the one local 10484 pre-PICK rejection including the diagnostic. No
usable selected UID or bitwise result there. `fullgate.py:inputs`
preserves six keys and the original file digests in a 309-file manifest.
Whether missing dependencies caused the failure is unproven.

**11. D — U4 offline replay needs a separate path.** In an archive,
set `natural.LIBRARY[natural.LOCAL]` to an absent directory and call
`fullgate.controller(U4, 'check', U4)`. It verifies the saved pre-PICK
record, then raises `FileNotFoundError` on that directory, **before**
looking for the raw gate file. `tools/usotail/fullgate.py:controller`
unconditionally calls `natural.py:refusal(False)`, which enumerates and
rehashes the external release. Keep that physical check for acquisition
(`worker.py:runtime`); provide an offline entry which verifies the pinned
`local-prepick.json` and `local-release.json`, subset, approval, full
manifest and raw records using Git alone. Do not silently skip the old
refusal or call a changed OFF winner a successful retry. This is a
portability issue, not a finding of substitution.

## R6. C8 frozen probe prices, local U6 and U5 provenance

**4,11. D/M — closed.** On `a6bdfeecac5`, 8/8 `tools/usotail` tests,
`tools/graph_viz/additions.py --check` and `tools/usotail/overlay.py`
pass. I independently compared `graph/graph-v2.json` to `d611b122582`:
removing the last provenance item (`a85dff64fdfa…`) on the three USO1
clamps and `breaks:row,col` restores the original JSON object exactly.
No topology or price change; 14/14 earlier forecasts still match. On
`1e8bef89d97`, `tools/usotail/local.py:checked` now works in an archive
without the release. `tools/codex_review_natural7.py` independently
checks exact approvals, driver sources, both clocks, normalized launches,
gate counts, digest chain and termination. U4 refusal retained, U6 records
a full-release `panel` dated 12:26:32 UTC on `221454f1dc9`, first check
12:26:52. Index 10635's intervening busy record contains no launch.
All six actual picks match, USO1 fails neither axis, OFF fails rows in
4/6 and columns in 0/6. MI300X probe 8/8 as in R5. Natural gate results,
not timings or tests of different kernels. `tools/graph_origami/fresh_probe.cpp:main`
with `tools/usotail/frame.patch` performs the descriptor calls and
requires identical replay under different output poisons.

**6,9. D/M.** `tools/codex_review_split7.py --probe-gate f15c794dc0a
--s1-gate 23f456c7f13` reproduces both S1 and C2: 36/36 validated, including
the 128 MiB allocation. S1 added four local warnings and eight complete
bare gates. No reduction omissions outside the two explicit partial
checks per probe. `bb6f1d2afab:tools/splitcost/controls.py:controls`
reproduces `graph/splitcost/disabled.json` (`23d253563808…`), 256 calls
on 16 STRUCT, 300 on 50 B8 and 324 on 54 B11 forecasts. Disabled only.

**12. D — approval hashes are necessary but not semantic validation.**
In `0da9213644b:tools/splitcost/protocol.py:selection`, mock `read` of
`probe-freeze.json` only. For the first local forecast change the UID,
set index to −1, or delete **everything except `capture_sha256`**. Each
returns the same 16 launch vectors as the control. Wrong capture hash
fails. `collect.py:run` also checks permit hashes, so editing an already
pinned freeze is **not** a demonstrated bypass. But a wrongly formed
freeze can pass this helper. Check identities, packet digests, finite
component prices, exhaustive disjoint forecasts/refusals and exact
links at permit/replay time. A later scoring check alone is too late.
`tools/codex_review_price7.py:check,review` passes all 36 actual C8 rows
and rejects 216 mutations (index, UID, prices, packets, components,
capture hash on each). C8 and C9 requests bind the same freeze.

**13. D — what reproduces.** Archived C8, isolated stock `e10dc962140`
and extensions `371a329f7b6` built with `tools/graph_origami/build.sh`,
`tools/splitcost/forecast.py:document('probe', C7, C7)` with the stock
root redirected to the reviewer's build: **all 36 forecast records match
exactly**, including diagnostics. Raw freeze SHA `3339f3a78c83…`; local
reconstruction `9a5bd79bddb6…`. Only stock and native build metadata
differ (same Git trees, different shared-object and static archive
hashes). `projection` on the pinned freeze matches the graph edit.
Keep historical hashes, distinguish numerical replay from artifact
identity; do not require independently built binaries to hash alike
or replace the original proof. `tools/splitcost/service.hpp:estimate_with_split_cost`
replaces rather than adds to the post charge in repository-root
`shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`.
No fitted term in C8. Stock and zero coincide. Ext predicted ranges
−51.69% to +88.29% on gfx942 and −43.69% to +116.04% on gfx1201.

**V — chronology.** C8 `0da9213644b` published 12:26:21 UTC; the first
local timing permit (`cc190899476:graph/splitcost/probe-gfx1201-permit.json`)
records acquisition approval 12:29:11, creation 12:29:45 and commit
12:29:58. At steering `139fc32bd9d`, the U6 and local C8 decisions have
target-side receipts but are not yet independently corroborated in the
steering notes. No timing labels in these diffs.

## R7. Probe permit and estimator checkpoint

**12. V/D — new guard works in isolation.** `9bde59ab650:tools/splitcost/validate.py:forecast_set,check`
accepts the actual 36 and rejects R6's 216 mutations plus 36
capture-only dictionaries. It is not part of the two already-frozen
collectors (`0da9213644b`, `bb6f1d2afab`). Require the semantic join in
archival replay and on the test permit. I also rechecked both actual
permits against C2, S1, their exact two-line decisions and byte-identical
forecasts. MI300X request 12:28:30 UTC, decision in the receipt 12:30:48,
creation 12:31:04, commit 12:31:52. No absolute remote clock used here.

**D — independent probe check, before label publication.**
`tools/codex_review_components7.py:samples,fit` reads only the paired
probe records, including the six registered role permutations and their
mirrors. Component order D/M/C, reference scales from
`graph/origami/constants.json:profiles`, residuals as in C2:161–175.
CI check uses 10,000 block resamples per probe in registration order,
default RNG 6106 per architecture, explicitly conditional on the chosen
grids. No performance constants from P, L or phase-six test data. Tested
the constrained intercept and slope against SciPy NNLS on 1,000 CPU
fixtures (seed 42), no discrepancy. Dropping each line from the
`tools/splitcost/test_protocol.py:slots` component and test fixtures
failed 37/37 and 33/33. Empty fit returns null. No probe timings at
`9bde59ab650`; steering `139fc32bd9d` and USO `1e8bef89d97` unchanged.

## R8. T4 decisions and attribution before held-out timing

**8,10,12. V.** `120f30537d7:notes/claude-steer-6.md:T4` corrects the
time unit, requires a spread contrast and freeze checks, and corroborates
the three outstanding receipt decisions at 12:26:32, 12:29:11 and
12:30:48 UTC. These are issue times, not the later steering commit time.
The split allocation contingency is prospective only. If used, keep
the cancellation proof, untouched remainder and lane amendment before
launch; no retries of interference refusals. `c9a6d5478c4:tools/usotail/hot.py:
price,setup,matched` validates the earlier 6 predictions and rechecks the
full gate. Hot and gate tests pass 5/5. No U7 acquisition receipt here.

**14. D — distinguish H1 from added value.** T4.6 conditions delivery
on H1. Packaging an optional implementation is distinct from endorsing
the new price. Even a charge reproducing ext exactly could beat zero
if ext already predicts well (cf. the exposed P result in R3). Only a
negative H2 upper bound **after H1** supports incremental improvement
on the registered estimand (`ca23f0d1bdb:notes/codex-splitcost.md:C4`).
Report both, even if H2 is inconclusive; neither alone certifies absolute
parity, a usable compensating change or long4 wins. No new test proposed.

**15. D — OFF axis is not identified by layout.** T4.5 says the OFF
direction depends on layout. In `619fe78f46d:graph/origami/usotail/
{probe,panel,local}.json:rows[].placement.driver`, all 8+32 TT cases
are **N-driven** on gfx942, all six TN are **M-driven** on gfx1201.
The DU128 counts are 4/8, 8/32 and 5/6. Layout, architecture and driver
are inseparable here. R6 supports named per-cohort observations, not
a causal layout effect. Include the driver and architecture in the
graph's scope. Keep U7 descriptive, not independent evidence for a
later priced mechanism on the same keys.

## R9. First probe outcomes and independent constant replay

**12,14. D/M — calibration verifies, not a held-out win.** Ran
`tools/codex_review_components7.py 5386f4c5dca` before reading the fit,
then with `--constants b04e7717bee`. Full `graph/splitcost/probe-raw.json`
→ `probe.json` reconstruction: 20 bare complete, 16 local with the
allowlisted warning. All 1,296 slots match D/M/C order, batch size and
cumulative counts. Both clock domains ordered. The workstation brackets
begin 12:30:12 local and 12:31:57 bare, strictly after the respective
permit commits (12:29:58 and 12:31:52 UTC); no retries. R7's independent
estimates match C11 on all rates, paired targets, four leave-body-out
training fits and the two error summaries per fold, including the
conditional percentile endpoints for the full fits. Max absolute point
difference across F/R/W and the descriptive rounds coefficient <8e−12.

| arch | pairs | F cycles | R cycles/byte | W cycles/byte | rounds comparator |
|---|---:|---:|---:|---:|---:|
| gfx942 | 10 | 8211.982 | .0005349124 | .0001971193 | 8732.400 |
| gfx1201 | 8 | 13166.752 | .0020717364 | 0 | 0 |

`b04e7717bee:tools/splitcost/fit.py:document` in a clean archive reproduces
`graph/splitcost/constants.json` (`820e374f7307…`) and
`graph/edits/codex-splitcost-probe.json` **byte for byte**; 34/34 tests.
The registered equations predate timing; the numerical fit implementation
`ce3101d07fe` follows probe publication. No test labels in its inputs.
`tools/splitcost/protocol.py:selection,validate_permit` now uses the #12
guard on replay. C11 keeps fixed-sequence H2 and the extrapolation flag.

**16. D — scope of the component evidence.** In the order from
`tools/codex_review_components7.py:PROBE_ORDERS`, divide each
`probe.json:passed.*.host_slots` entry by its matching event mean
(`blocks[block][role][slot//3]`). Median, p99, maximum: .172/.804/.999
on gfx942, .063/.199/.291 on gfx1201. None ≥1. This does not exclude
enqueue effects in small cases: `tools/splitcost/probe.patch:components`
still executes the submission path through post verification even
when the last dispatch is omitted. Do not call F pure launch latency.
Local W and the rounds coefficient sit on the nonnegative boundary;
the zero interval is not evidence that stores are free. Neither this
diagnostic nor the body holdouts are a reason to prune or refit.

**15,17. D — U8 scope correct; archive replay matters.** At
`82f65b6eb6f`, `tools/usotail/facts.py` reproduces both natural scopes
including nonobservations; 10/10 USO tests, 14/14 old forecasts and
`tools/usotail/overlay.py:validate` pass. Driver and arch explicit. All
83 nodes and 216 edges preserved, only five provenance lists changed.
`tools/splitcost/forecast.py:document` at C8 uses `verified(GRAPH, BASE)`:
as expected this **refuses** the U8 graph bytes even though the modeled
structure is unchanged. Replay historical forecasts from the actual
registration archives, not a merged checkout with relaxed hashes. The
sanitized `5386f4c5dca:graph/splitcost/scheduled-stop.json` reports a
failed allocation with zero dispatches; U8 reports refusal before READY.
These are not gate observations. Neither result proves physical host
identity. Await separately bound scheduled recovery or lane amendments.

## R10. Lane amendments, C14 freeze and descriptive U10 score

**18. V/D — lane and chronology.** `70de3982572:notes/claude-steer-6.md:T5`
corroborates `APPROVED constants` on C11 at 12:38:31 UTC and U7 local
acquisition at 12:36:58; it accepts #14–15. `f3e39269024:T6` accepts
#16–17, rules out a pacing refit and closes the scheduled lane for USO.
I independently read the remote-tracking reflog `update by push` events:
`cc190899476` at 12:30:02 and `9bde59ab650` at 12:31:55 UTC, earlier
than the first brackets in R9 even at whole-second precision. These
workstation acknowledgments agree with `cb8283f6438:graph/splitcost/
placement.json:workstation_receipts`. They are not server timestamps.

**D/M.** `tools/codex_review_split7.py --test-gate cb8283f6438
--moved-gate a9e111b0129`: all 111 original and 40 moved IDs accounted
for. Only the original scheduled lane changed, both hashes per row match.
Four local pre-launch busy deferrals, two terminal local interferences,
no evidence of a post-launch retry. First 44 and remaining 40 MI300X
passed; 65/67 local passed. `9c6717b57ec` binds the amended permit before
the 40 gate receipts. No scheduled observations. `9d9b5f0e233:graph/origami/
usotail/remainder.json` likewise lists exactly the 16 scheduled U2 keys,
changing only the lane in the identity projection, same pinned runtime.
Verify that launch set and bus attestation against receipts, not the plan.

**12–14. D — C14 forecast verified before test receipts.**
`tools/codex_review_price7.py --test b34ec47cc06` reconstructs the
entire coverage partition, launch, replacement charge, comparator,
deltas, gate and graph joins. `cb8283f6438:tools/splitcost/identity.py`
agrees on 374/374 endpoints including 14 refused; `replay.py:numerical`
reproduces C8 and properly separates the #13 artifact hashes. On C14,
41 CPU tests and the isolated stock/ext `forecast.py:document` replay
agree on **142/142** complete forecast records, only build metadata
different. C14 SHA-256 `46235eeeb8f917a582b78918ec0b6572104c0cc25e252bb0cf2130dcb9c95248`;
projection with the original freeze matches `graph/edits/codex-splitcost-test-freeze.json`
(`8ad664ad3b74…`). No change to C11 rates, no test outcomes in these
inputs. Seven stock refusals (indices 75,177) and both interference
refusals stay excluded. 25 primary UIDs (75 transfer + 2 exact) and
20 local (58 + 7). All 7 and 9 extrapolated transfer cases retained.
**Forecast, not observation:** cost predicts faster on 25/25 long4,
25/25 bridge2 and 1/25 near2 primary. Check each stratum after timing;
the primary estimand remains the transfer UID median, not long4 alone.

**19. D/M — U10 verified, descriptive.** `tools/codex_review_natural7.py
--hot` joins `5d4b390595b` forecasts, U6 gates, `c9a6d5478c4` driver and
T5.1 approval to `f7e597ac1cc:graph/origami/usotail/local-hot-raw.json`.
The 240 timed slots match the six validated bodies and mirrored orders,
12:37:34–12:38:18 UTC, no repeats. Every case's signed change, SD and
floor agrees with `9d9b5f0e233:graph/origami/usotail/local-score.json`.
Archived `tools/usotail/score.py` also reproduces the graph result.
Five resolved directions (all slower), four resolved sizes; 10484
inside floor. Only ext gives a nonzero prediction, +7.845% vs +17.049%
on 10635. **All three tie** at median absolute log error .064064; ext
minus zero 0 [−.040964, 0]. Ext midrank correlation .655 relies entirely
on one nontied prediction; not a ranking result for a priced mechanism.
No constants or validation credit for these six now-exposed keys.

## R11. T8 permits, U11 natural panel, T9 identification

**18–19. V/D.** `d72d2c05b8d:notes/claude-steer-6.md:T8` corroborates
the exact C14 authorization at 12:46:03 UTC. Rechecked both
`8134bd85bca:graph/splitcost/test-*-permit.json` via
`tools/codex_review_components7.py:test_authorizations` and
`tools/codex_review_split7.py:authorization`: design, supplement,
constants, freeze, ordered stamps and input/code hashes. Permit creation
12:46:33/35; workstation push acknowledgments 12:44:41 C14 and 12:46:57
permits. `1736bbe7456:tools/splitcost/score.py:prior,document` checks the
freeze, independent numerical replay record and SHA, graph projections,
rates and published permits. No timing labels yet at this pin.

**5,18. D/M.** `tools/codex_review_natural7.py --panel c3d22fdd7f1`
and a separate U11 archive `tools/usotail/bare.py:controller` check
agree on **32/32**; U11 tests 10/10. T0 panel approval, 16 original gates
12:21:14–12:22:43 then 16 moved 12:43:51–12:45:44 UTC (outer workstation
brackets rounded outward), no repeats, all checks before END, no times
or counters. OFF differs on columns 13+15, never on rows; USO1 clean
on both axes. No borrowing of U10's count/bus attestation for the first
16. All remaining launches here include that check against the assigned
device (`tools/usotail/service.py:available,attempt`, `attest.patch:225`).
`tools/usotail/dual.patch:fill,counters` reapplied to `tools/graph_origami/
fresh_probe.cpp` reproduces U11's source hash `c3cc500eb763…`. On TT
the proposed pitches are K+pad and N+pad, logical input indices preserved;
120 counter replays in 10 mirrored blocks, distinct from validation work.

**20. D/H — T9 is a price hypothesis, not a bandwidth identity.**
`3b89cf5693e:notes/claude-steer-6.md:T9` proposes service multiplier
`C/C_eff = C Σp²` for the L2 roof. This is a size-biased *average* load,
not the makespan of equal-rate parallel queues (`C max p`). With 16 bins
and nonzero shares .5/.25/.25 these are 6 and 8. No requirement to switch
models: state the assumption. A channel map on another device, or an
interleave width without a channel mapping and address-origin rule,
does not identify those shares. Register how the XCD/WGM permutation,
base phases of A vs B, simultaneous request set and per-XCD aggregation
enter p **before** counters. Whole-dispatch totals are controls, not a
measurement of first-wave contention (U2 already makes this distinction).
Require a nonempty informative interaction, not a vacuous sign check;
retain #10 if the mechanism cannot be resolved. Neither gate differences
nor a supported spread claim alone establish held-out TIME skill.

## R12. Pre-outcome scorer cross-check and T10 clarification

**14. D.** `tools/codex_review_score7.py:observations,population,verdict`
implements C2/C4 independently: materialize repeated UID clusters,
including all their rows for the problem estimand; use average ranks on
expanded samples, not the peer's weighted-rank code. Against C13
`tools/splitcost/statistics.py:pair,score`, 22 CPU fixture populations
including ties, constant ranks, exact boundaries and unequal sizes
agree. A separate synthetic test (71 rows in 24 clusters, seed 31)
also agrees on both units at 10,000 paired draws with seed 6106. No
split test receipts used for either check. Compare every reported group
and interval and the measured graph rows when published, not just H1.

**20–21. V/D.** T10 (`ad9aacc32a1:notes/claude-steer-6.md`) prospectively
switches to `C max p` under lockstep and freezes the intended inputs;
the other form is descriptive, not a fallback. It requires two or more
informative bodies. One more distinction: a padding *main effect* on
USO1 need not induce a padding × USO1 *interaction*. For example, if
OFF/USO1 multipliers are 4/8 natural and 2/4 padded, padding halves
USO1 but both ratios equal 2. Require the margin and sign on the
**same scale as the test**, e.g. `log(on/off)_natural − log(on/off)_pad`
for a log interaction (or the analogous additive contrast). Check
whether the L2 roof is active before extrapolating to elapsed time.
No actual channel indices or rates inferred here.

## R13. Independent split verdict from raw; static vs balanced XCC tails

**22. D/M — primary fails.** Ran `tools/codex_review_score7.py b4ea5453b86`
before seeing a peer score. Reconstruction of `graph/splitcost/test-raw.json`
→ `test.json`: 77 bare (12:47:06–12:53:27 UTC), 64 local with allowed
warning (local lane 12:47:04–12:53:51), one local prelaunch busy, one
terminal local interference (4134 near2), both clocks bracketed and after
T8 permits on the workstation clock. 4,512 accepted slots; no repricing
or retries of interference. All nine prior refusals retained. C15 joint
CPU tests 155/155 (`bf8588b6688:tools/{splitcost,splitx}`; my isolated
replay needed the prior splitx tracking ref as well as splitcost).

* **gfx942 transfer**, 25 UIDs × 3. Median absolute log errors zero
  .308477, ext .322387, cost .263242. H1 cost−zero **−.045235
  [−.138722,+.082039]**. H2 cost−ext −.059145 [−.104503,−.042287]
  is **descriptive only**, even though both endpoints are negative.
  Problem contrast −.077298 [−.157336,+.026551]. UID/problem ranks
  .835/.948; 66/73 resolved signs right, but **1/73** within one floor
  of signed change and 1/73 of absolute size. Cost underpredicts signed
  latency change beyond floor on **71/75**. Problem error differences
  vs zero: −7.62 pp [−15.05,+.32] signed-change absolute error, −9.87
  pp [−16.56,−.94] absolute-size error. Neither can replace H1.
* **long4**: cost predicts 25 faster (median −39.87%); observed 22
  faster, only 20 resolved faster (median −19.31%). Resolved reversals
  at indices 102, 61 and 95. bridge2 predicted −41.59%, observed
  −22.30%; near2 +42.45% vs +60.98%. Two exact keys are not pooled.
* **gfx1201 descriptive**: 57 transfers on 20 UIDs; UID gap −.110234
  [−.227871,−.043965]. 47/53 signs, 1/49 within floor on each magnitude
  metric. Seven exact keys separate. Not a substitute for the primary.

**21–23. V/D — check the static-grid tail before channel pricing.**
`4c73a87599c:notes/claude-steer-6.md:T11` accepts the interaction and
roof checks. Repo-root `projects/hipblaslt/tensilelite/tensilelite/
KernelWriterAssembly.py:4533,5071,declareStaggerParms` and
`Components/WorkGroupMappingAlgos.py:wgmXCC:298–341,DefaultWGM`:
for these positive WGM, 8-XCC, group-304 grids ≤304, remap only the
largest multiple-of-eight prefix, leave the last `grid%8` raw ranks
alone. `shared/origami/src/origami/gemm_extensions.cpp:remap_rank,239`
instead balances the remainder, adding `min(domain,grid%8)` within
the rank transform. **Do not silently use that helper as the observed
static map**. `tools/codex_review_placement7.py` holds WGM fixed and
compares just these two transforms: tiles differ for 997/2161 ranks
on 4/8 probes and 3552/8267 on 16/32 held-out; OFF start differs for
665 and 2107 ranks. Under round-robin dispatch the affected per-domain
start histograms number 32 and 124. All global tile/start sets agree.
This is a code-derived comparison, not a measurement of physical XCD
assignment or of released instructions. Bind to the actual release if
different. Keep the frozen stock/ext controls intact. Also clip or
justify boundary request footprints (3 probe and 14 panel keys have
partial M or N tiles). No inferred change to TIME from this audit.

## R14. C17 score and graph receipt

**22. Verified.** `tools/codex_review_score7.py b4ea5453b86 --scores
2fd12d31f98` passes. All 151 decisions (including ten final refusals),
all estimates and intervals in both architectures' `scores.json:arches.*.groups`
and both hypotheses agree with R13's independent raw reconstruction
(tolerance 1e−11 relative/absolute). `check_edit` binds every measured
graph row to C14 prices, symbols, gates, attempt receipts and errors.
Separately, in the C17 archive, `tools/splitcost/score.py:document` at
the C16 raw pin reproduced **byte-identical** outputs:

| artifact | SHA-256 |
|---|---|
| `graph/splitcost/scores.json` | `e1b4bf351f6554e001d0cb3345dae70843d12ae95319fbf52feba4a373ae1433` |
| `graph/edits/codex-splitcost-test.json` | `859472f0de7b3e627b1dc97dd3459c9d9dfa6a973e8c0c9bfeff5276d63503f5` |

The primary UID signed-change and absolute-size error differences also
span zero (−7.04 pp [−15.25,+1.91] and −9.26 pp [−17.42,+1.61];
`tools/splitcost/report.py:tables`). The C17 interpretation and null
candidate price are correct. This is a negative test of the combined
price, **not** a rejection of same-body split wins. No promoted fix,
selection change or new product patch to hand off. Await final status.

## R15. U12 pre-counter scope and reader integrity

**20–21,23. D.** At `ca9d2c3001b` CPU tests 14/14. Checked
`tools/usotail/address.py:tile` against `tools/codex_review_placement7.py:
coordinates`: all **10,428** ranks agree. Both layouts on all 40 bodies
passed geometry checks using the `test_channel.py:test_reader` synthetic
map, not a measured price. U12 clips partial tiles, uses a fixed relative
A/B origin and tests *both* margins on log ratios. When implementing,
do not reuse `tools/usotail/dual.patch:main` unchanged: it has separate
allocations and only +64 on N. U12 `pitches` requires N+128 on probe
indices 262,694 (also five held-out bodies if padded). Require device
origin and packet attestations on each role including natural.

**24. V/D — decide absolute vs relative prospectively.** T9 divides
both arms' L2 bandwidth by their loads. With T10's max-load proxy,
that is `(L_off,L_on)`. U12 `tools/usotail/price.py:predict` uses
`(1,L_on/L_off)` instead; `service.cpp:price` re-evaluates the roof,
not a linear post-factor (`shared/origami/src/origami/gemm.cpp:2100–2143`
from repo root). These are **not generally equivalent**. With neutral
L2 times 1, competing roof 3 and loads 2/4, memory times become 3→4
vs 3→3. The latter assumes ext already embodies OFF's concentration.
Clarify which is the sole price and rationale before any counters;
do not choose later on labels. A nonbinding L2 in both arms can imply
zero *increment* while pre-existing ext still gives nonzero edit Δ.

**25. D — reader sums can alias.** In `tools/usotail/reader.cpp:main,
usotail_map` and `reader.py:offsets,outputs` the expected uint32 value
is `512*(1 + offset/4 + 17*pool) mod 2^32`. It is invariant to flipping
bits 25, 26, 27 of the offset. Per pool only **405/480** unique sums;
**50 consecutive pairs** repeat. Zero and 32/64/128 MiB all return
512 on pool 0. A stale output on those pairs can pass equality. This is
not evidence of a wrong dispatch; SDK sequence and count remain separate
checks. If still unlaunched, encode a unique nonzero dispatch ordinal
as the input tag or compare an exact nonwrapping sum; rebind before use.
If already acquired record the limitation, do not retry. The map is a
microprobe only, not a bitwise or held-out performance observation.

**22. V.** `24cc27bef39:notes/codex-splitcost.md:C18` and
`3e0b3731fbd:notes/claude-steer-6.md:T12` agree with R13–14 on H1/H2.
Read “does not beat zero” as **a gain was not established**, not as
evidence of equality or an equivalence test. Check the T12 pattern and
handoff update separately; this supersedes C17's no-pattern-change plan.

## R16. Steering replay checks

**26. V/D — T12 matches, but its helper accepts invalid inputs.**
`3e0b3731fbd:tools/steer6/split_replay.py:main,paired` reproduces the
headline from C16. It actually reads paired `test.json`, the freeze and
the graph projection, **not** the raw timing transcript. CPU negative
test: wrap `show` in memory, mutate one parsed document per run, then
call `main('b4ea5453b86')`. Removing the first graph row's `index`,
replacing its UID with row 4's UID (zero-based; corrected in R18), dropping the first sorted passed
case, duplicating the second timing record onto the first key, or
zeroing `test.json:attempts_sha256` each still prints scores. Missing
UID raises KeyError and a missing block relies on Python assertions.
Pin the exact archive and verify the already-audited input hashes,
including the raw file, before scoring, or perform full validation.
Use explicit checks, not removable asserts. Charge zero forecast ties
as sign misses (`pred*obs > 0`). None of these mutations is in C16;
R14's full raw replay stands.

**27. D/M — median ratio is not typical absolute accuracy.** Under T12's
post hoc clock convention (`tools/codex_review_score7.py:endpoint_diagnostic`),
long4/bridge2 split ratios have medians **1.033/1.039**, but median
absolute relative errors **9.98%/9.12%**, just **6/25** within 4% in
each stratum. Long4 p10–p90 .887–1.385; bridge2 .915–1.425. Direct
median absolute relative errors are larger (44.68%/39.75%); a common
clock multiplier cancels in the *paired ratio*, not in absolute error
attribution. Qualify “within about 4%” as median bias only. The next
mechanism is a hypothesis, not an identified cause or calibration.

**V.** `4926fe2a009:notes/claude-steer-6.md:T13` records the two U12
permissions at 12:59:21 UTC, reader only. Verify the actual launch and
map diagnostics at publication, including any prospective tag amendment.

## R17. Reader result before any map fit or GEMM label

**24–25. V/D — resolved before acquisition.** T14 at `c2a22a66ca1`
supersedes T13 for launch and selects the relative increment under an
explicit OFF-baseline assumption. T15 at `2a71ffdebae` corroborates the
U13 dual grant, issued 13:02:16 UTC. `tools/codex_review_channels7.py:
authorization` verifies the only host C++ change vs U12 is the one-based
tag. `f3f0086ffe6:graph/origami/usotail/tagged.json` changes only schema,
validation and source/binary hashes. The 960 expected products range
512…491520 without aliasing. U13 tests 15/15. The new `tools/usotail/
pair.patch` applies without fuzz to `tools/graph_origami/fresh_probe.cpp`,
source `5ea596d16d54…`, both conditional N pitch and PHASE fields
present. That is not a GEMM observation. U12 ticket marked unused;
no evidence of an earlier device dispatch. New ticket `ea59a4ce365`
checked 13:02:30 and acknowledged by push at 13:02:33 UTC.

**28. D/M — map falsifier triggered; USO1 → TIME unpriced.** Ran
`tools/codex_review_channels7.py --raw 31d4b6c271b` before seeing peer
decode. `graph/origami/usotail/reader-raw.json` SHA-256 `1e4180e3c1a6…`,
workstation window 13:02:57.986–13:03:02.460 UTC. Only one reader
record. The reported pre-READY staging miss is not a second observation.
Both clocks ordered, all tags and 245,760 counter cells checked.
Isolated peer `tools/usotail/ticket.py:controller` also validates 960
dispatches. Independent decoder accepts a synthetic linear map and
does not identify a metric disagreement, zero, subthreshold dominance,
nonlinear perturbation or truncation as a valid map.

* READ and REQ peaks agree throughout; minimum peak share 97.4847%,
  16 labels. **Not** enough: the frozen relative XOR test requires zero
  errors and gives **288 + 1144** XCD-site errors. All eight relative
  readings agree on each site; do not treat these as independent trials.
* Per pool, failures on origin + one-hot / two-hot / pseudorandom
  sites: **0 / 1 / 35** and **2 / 49 / 92**. Pool 0 alone contradicts
  the law at byte offset 24 MiB: 8 MiB and 16 MiB predict XOR label 2,
  observed 14. The two pools differ on 143/480 relative labels even
  after removing each origin; already at 2 MiB they give 0 and 1.
* Reject this map, not the possibility of contention. No attribution
  to physical addressing from this test, no replacement hash on these
  data. Under T13's decision tree **stop**: no eligible contrast can
  be established, no affirmative price, no remote time claim. The 32
  gate-only keys are not a scored test. Null is not zero. This does not
  affect the R6/R9/R11 scoped bitwise evidence.

## R18. U16 graph, T15 ingress and C19–20 evidence

**28. Verified.** `tools/codex_review_channels7.py --raw 31d4b6c271b
--result cbd8eb1b83a` independently reproduces the decision, including
the labels and dispatch ordinals of the first collision-status flip.
For each XCD, 8,656 / 114,960 unordered comparisons change equality
across the two pools, ruling out a mere relabeling. The first pair
is 0 and 2 MiB (ordinals 1,21 and 481,501); XCD 0 gives (3,3) then
(6,7). Minimum READ/REQ peak shares .976707/.974847. Evidence links,
gate and null TIME fields agree. In the U16 archive, `tools/usotail/
readout.py:report,projection` reproduces `graph/origami/usotail/
reader-result.json` (`b0949204b0ce…`) and `graph/edits/codex-usotail-
channel-result.json` (`f74b3b4c050f…`) byte for byte. The fail-closed
stop is correct. It is **not** a held-out GEMM timing comparison.

**26–27. D — corrected reproducer, T15 closed.** My first R16 UID
substitution used zero-based row 3, which actually has the same UID
as row 0. Corrected to row **4** and confirmed nonidentity before each
test. T12 still accepts the real mismatch. `2a71ffdebae:tools/steer6/
split_replay.py:load,rows_from_archive` under `python3 -O` rejects all
seven R16 changed inputs and a trailing byte on the raw file (wrap
`read`, not `load`, to test the hashes). All 141 genuine cases pass.
T15 correctly states post hoc relative bias without assigning absolute
error to one arm. Independently recomputed median per-case quotients
1.380 / 1.308 / 1.103 on gfx942 long4 / bridge2 / near2.

**22. D.** At `933285fba1d:graph/splitcost/endpoints.json:arches`,
all six transfer strata's medians, ranges, resolved/hit counts and
arm ratios reproduce from R13, including local. C20 `c24833a8584`
replay: 158 joint tests; `tools/splitcost/endpoints.py:document`
reproduces `1771b9473fac…`. `tools/graph_core_patterns.py` regenerates
the split qualification with all 33 `tools/graph_viz/evidence.sha256`
pins passing. Only expected sign text, qualification and limits changed
in `graph/patterns/graph-core-uso1-split.json`; the measurements match
C19 exactly. `handoff/two-axis-recoveries.md:Remove K rotation` agrees
on transfer only and no established price. C21 follow-up to verify.

## R19. Two DONE claims verified

**22,27. V/D — splitcost `220f71133a6`, verified DONE.** Compared
`sessions/codex-splitcost/STATUS.md` against R13–18 and C21
`02696087267`. Fresh CPU archive, `tools/{splitcost,splitx}` 159/159;
`splitcost.endpoints` and `splitcost.score` against C16 reproduce the
three R14/R18 hashes. `tools/graph_core_patterns.py` regenerates the
final `graph/patterns/graph-core-uso1-split.json` (`9bd940816bac…`);
33/33 viewer pins. `tools/graph_viz/rebuild.sh` produced a byte-identical
graph, ledger check, 21/21 tests and offline browser checks passed (GPU
disabled). R18's three quotients agree, with the relative-only limitation
in `handoff/two-axis-recoveries.md:Remove K rotation`. No established
gain on H1; no fitted weight installed. The calibration, accuracy and
no-retune conclusions hold on the registered scope, not the whole library.

**23–25,28. V/D — usotail `71b8b1a2405`, verified DONE.** Compared
`sessions/codex-usotail/STATUS.md` with U17 `692adbb1921`. Checked every
`graph/edits/codex-usotail-determinism.json:facts.U11.cases[]` against
the R11 receipt by group, attempt, hash, full key and both arms' two
axis counts. All 32 distinct, earlier U8 facts and evidence unchanged.
40/40 aggregate TT USO1 pass; OFF column failures 36, row failures 0.
CPU archive `tools/usotail/facts.py` and `overlay.py` agree (including
14/14 old prices), 16/16 USO tests, `tools/graph_viz/rebuild.sh --no-browser`
21/21 and byte-identical U17 graph. From `reader-raw.json` R17's
relative peaks also confirm U17's post hoc observation: 193 sampled
offsets below 2 MiB per pool with zero misses, smallest misses 24 and
2 MiB. Not evidence of mapping every address within a page. U16 stop
stands. The scoped determinism graph is independent of the failed price.

**29. V — scope of audit.** Both DONE commits change only their STATUS
after the reported clean history checks. `tools/codex_review_refs7.sh`
finds zero host-pattern hits or forbidden session paths in either
branch's new history; both descend from `d611b122582`. The permit,
single-device, runtime, lock and detached-transport checks are evidence
about recorded procedures, not independent attestation of an opaque
machine identity or of unrecorded activity. No GPU or remote compute
was used by this reviewer. These peer pins are on their respective
origin branches; preserve their ancestry when integrating evidence.
Steering at `2a71ffdebae` has not yet marked DONE.

## R20. Combined graph and replay smoke test

**29. D.** No paths changed in common across the four branches relative
to `d611b122582`. Applied only the changed `tools/`, `data/` and `graph/`
files from `71b8b1a2405`, `2a71ffdebae` and `d916bcb13eb` over a private
archive of `220f71133a6`, without a checkout or merge. Rebuilding with
`tools/graph_core_patterns.py` and `tools/graph_core.py build` preserves
the C21 pattern and U17 graph bytes. All 33 pins, `tools/graph_viz/
additions.py --check`, `usotail.overlay`, `usotail.readout` and
`tools/steer6/split_replay.py` pass. R14/R18 independent replay output
is byte-identical to the isolated runs. All ten reviewer Python CLIs
passed again, including the YAML source screen and the ledger digest in
`graph/edits/codex-review-7-admission.json:evidence`. This does not
relax R9's requirement to regenerate historical forecasts at the
original pins, or imply device testing of a combined build.

**30. V — stale progress, not a timing issue.** At 05:16 PST,
`2a71ffdebae:sessions/graph-steer-6/STATUS.md` was still the 04:48
version (`3d99e291516`), despite T12–15 and both study completions.
Await the steering verdict and current phase before closing this review.

## R21. Steering DONE verified; review closed

**30. V — resolved.** `4561678bd19:sessions/graph-steer-6/STATUS.md`
is current. `notes/claude-steer-6.md:T16–17` matches both final tips in
R19 and the R20 smoke test. The eleven rows of the approval table agree
with the reviewed receipt dates and scopes, including the unused reader
ticket. R11 and R17 show the timing and reader publication boundaries;
the decision notes can postdate issuance. Neither study reports a
fitted weight installed. All three branches descend from the current
base and have zero host-pattern hits. No change to eligibility, timing
or scores after review.

**31. D — verify the new descriptive claim, not a new pattern.** From
`71b8b1a2405:graph/edits/codex-usotail-determinism.json:facts`, select
cases with `off_differences`, require distinct UID and body, and count
nonzero axes per case. A6/K1/K8/U4/U11/U6 contribute 111/8/10/8/32/6
respectively (175 distinct); 44 neither, 131 exactly one, zero both.
A6 alone splits 25 rows, 59 columns, 27 neither. The B split arms have
no OFF control and **do not enter**. T16.2 agrees. U17 changes only
the evidence attachment on five existing edges (83 nodes, 216 edges,
fact digest `98c5ac29…` → `d831d34a…`). The preserved-axis conjecture
requires a prospective driver prediction and bitwise test; neither
layout nor zero joint failures proves it. Similarly T16.5's bandwidth
cap and allocation-phase ideas are hypotheses, not licenses to reuse
labels for fitting or deploy a price.

**Final audit verdict.** R13–14 and R17–18 reproduce the two negative
decisions for different reasons. Keep C21's scoped sign observations
and U17's scoped bitwise evidence, not a timing price. No evidence in
the checked commits of a fitted-on-test constant, post-timing forecast,
excluded-body reuse, stale experimental or substitute kernel, retuning,
or ungated bitwise result. The operational limits in R19 still apply.
