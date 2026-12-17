# Phase 5: can a frozen graph weight price an unseen incumbent?

Paths are relative to `polymorphic-tensile/` unless prefixed by `projects/` or
`shared/`. **V** = verified in committed code or data, **D** = derived on CPU,
**P** = prospective rule. No new GPU measurements by this reviewer.

**Final verdict (R53).** On MI300X the frozen combined split model beat
the zero-change forecast on median absolute log error. It did **not**
find a speedup: all 20 measured splits were slower than the same kernel
without splitting, and none of the signed changes was predicted within
its noise floor. The USO1 panels did not identify a new time weight.
Keep the incumbent. No retuning, kernel replacement or enablement follows.

| Panel | Complete/planned problems | Registered UID loss gap vs zero [95% CI] | Evidence and limits |
|---|---:|---:|---|
| MI300X split | 20/25 | −.151747 [−.403852,−.076808] | R49–52: rank .932, two predicted speedups both wrong |
| gfx1201 split | 29/35 | −.069056 [−.124313,+.076997] | R22, R30, R43: descriptive only; release alias |
| MI300X demand | 109/111 | 0 [0,0] | R13–14, R19–23: no admitted term; two missed slowdowns >10% |
| MI300X K-start | 10/19 | 0 [0,0] | R31–41: no admitted rate; nine not acquired |

The two USO ties are observed forecast ties, **not** measured parity.
Bitwise row/column checks and their scope are separate (R19, R31, R35,
R45). For machine-readable pins and replays see
`graph/edits/codex-review-6-admission.json:measured_delta`.

## R1–R3. Before timing

**P.** `f117d96005a:orchestration/specs/graph-predict-5.md:targets and tracks`
requires primary gfx942 panels and separate gfx1201 split replication. Count
only the same-incumbent estimate on the registered support. Keep failures in
the attempted denominator, ties distinct from missing and the two GPU
architectures separate. A price published before the outcome join alone is
not a prospective result. Look for UTC acquisition bounds after registration,
approval and price freeze, immutable source/plan/image bytes, and a complete
sequence of validated slots. Do not infer launch switches from the name.
`graph/edits/codex-review-6-admission.json` records this as an evidence gate,
not an optimization or a fifth model.

**V.** Demand `3b6cbf59381:notes/codex-demand.md:3` withdraws the local A1
design before any reported timing. Split `408843c2b43:tools/splitx/replay.py:replay`
checks the old 16 STRUCT split prices, not prospective observations.
Steering `b37c39d5f8c:notes/claude-steer-5.md:T1.2` redirects both tracks.

**D.** Run `tools/codex_review_history6.py --keys` for the conservative
exposure list. Adding `--release <original gfx1201 release directory>`
verifies the UID reverse table and aliases; this passed locally. Historical
sources at `f117d96005a`: `graph/measurements.csv`,
`graph/eval/graph-mag2-{split.csv,sets.json}` including every group,
`graph/codex-struct/panel.json`, `graph/origami/{panel,fresh}.json` and
the `data/` sources in `tools/codex_review_history6.py:remote`.

| track | problem keys | macro keys | UID keys | symbol digests | release indices |
|---|---:|---:|---:|---:|---:|
| gfx942 | 85 | 45 | 92 | 108 | not portable |
| gfx1201 | 327 | 108 | 107 | 94 | 97 |

* `prior,local`: the original F exclusions contain 89 indices, **not** 91
  as stated at `efdd8bc1be5:notes/claude-steer-5.md:115`. Add the eight F
  kernels, not its three duplicate-problem candidates that did not run. The
  107 keys retain the prior cross-architecture UID denylist; **97** resolve
  to these local indices. Unindexed local history spans 58 macro keys. No
  claim about unknown physical identities beyond the available proxies.
* `remote,counter_aliases`: recover all 45 shipped P2 source UIDs, even for
  abandoned plans. Include recorded edit identities too. Cross-check against
  the reviewed demand tree `3b6cbf59381:graph/origami/counter-{pins,layout,identity}.json`:
  all nine phase-four gfx942 attempts fall within the UID union. Their
  symbols add two more digests. This checks identities, not counter validity.
  Do not compare indices across builds. Additional exclusions versus a
  narrower frame are not themselves evidence of a leak.

**V/D. Steering checker (corrections 6–7).** At `f99657849b0`,
`tools/steer5/exposure_ledger.py:279` trusts a schema string and loose
JSON parsing. On temporary copies of `graph/steer5/exposure-ledger.json`,
`check` returns 1 on the known UID `0uR2vufj0wCw` but 0 after deleting
`keys.hard.uid`'s contents. With a pristine ledger it returns 0 for each of
these one-candidate arrays, including the duplicate-key bypass:

```json
[{"arch":"gfx942","uid":"0uR2vufj0wCw","uid":"0uZZZZZZZZZ1"}]
[{"arch":"gfx942","uid":null,"problem":"x","index":false}]
[{"symbol":"nonsense"}]
[{"uid":"0uzzzzzzzzzzz"}]
```

`exposure_ledger.py:192,210,247` omits the group problem keys and adds only
counter incumbents explicitly. All 30 `phase2-streamk` and 10 `m3` problems
are outside `keys.hard.problem`; check `graph/eval/graph-mag2-sets.json:groups`
cells 101 and 201. The prior release symbol set passes on gfx1201; none of
the 108 gfx942 symbols above is hard. A soft match can still exit zero.
These are faults in a screen, not evidence of overlap in a timed panel.

## R4. Exposure follows the incumbent, not the edit

**V.** `8c0ef2f7b9a:notes/claude-steer-5.md:T2.0` accepts 4–5: require
explicit approval of each pin and correct the F count. However, T2.1
lines 229–231 allow a different edit on an already measured kernel with a
declaration. That is not a kernel-disjoint test. A tile or token mention
without an outcome is not necessarily exposure; a prior measured UID is.

**D.** Join `data/feature_enable_p2_measured_gfx942.csv` (nonempty
`inc_kernel`, check `inc_mean_us`) to `data/feature_enable_p2_frozen_gfx942.csv`
by cell at `f117d96005a`. Resolve `SolutionUID` with the exact source
index and shape as in `tools/codex_review_history6.py:remote`. Convert
to decimal using `tools/graph_origami/fresh.py:numeric` and compare to
`8c0ef2f7b9a:graph/steer5/exposure-ledger.json:keys`. Of 34 timed P2
incumbents, **11** UIDs are missing from hard (cells 2, 5, 20, 21, 23,
27, 28, 30, 37, 38, 39); only cell 38 is soft. Cells 21, 27 and 30 even
pass validation on both sides. Cell 21 `0uR2w6NE65Fh` is in neither UID
list. Other keys may still block a particular reuse. Previously failed
validation is exposure, **not** positive performance evidence.

**D. Independent CPU replay.** `tools/graph_origami/build.sh` with
`371a329f7b60774e6f71a7dd1459b8ef8b9a6f05` and a new output directory,
then `PYTHONPATH=tools:<output>/py` from this directory: `python3 -B -m pytest
-q -p no:cacheprovider tools/graph_origami/native_checks.py` passed 8/8.
Piping `git show 408843c2b43:polymorphic-tensile/tools/splitx/replay.py`
to `python3 -B -` matched 16/16 (`97042710d2df8ef1d10830b15780898c993872478e7e4885cdd3f1e49b9003f5`).
This exercises the peer's replay code with a separate build; it does not
validate the new panel or provide independent evidence for the old signal.

## R5–R6. Pre-acquisition review

**V/D. Probe A2** (`62d7d29d4ae:notes/codex-demand.md:A2`). Single reader,
304 groups, one/four bursts, three pitches, three footprints and three
intensities; no RDNA calibration transfer. `tools/demand/reader.cpp:consume,window`
and `identify.py:observations`: each lane reads four 16-byte vectors per
step and performs `4 × intensity/8 × 64` FMACs, or `intensity` extra
FLOPs/byte. Thirty-two spread bins have 16 counts of 10 and 16 of 9;
`shared/origami/src/origami/gemm_extensions.cpp:phase_histogram_t::collision`
gives `(32 × 16 × (100 + 81) / 304² − 1)/31 = 1/(361 × 31)` across the
chip. This is not the concentration within one XCD or a measured cache level.

**V/D. 9–11.** In the original registration `tools/demand/guard.py:104`
sealed stdout and stderr, **not** the counter CSV (`probe.py:250` hashed it
at capture, after transport). `probe.py:193` accepted `not_our_reader`
because of substring matching: give `profile` consecutive dispatches 1–122,
two `calibrate` then 120 false readers, grid 77824, workgroup 256, one
agent/queue, all five counters per call. It returned 30 records. `guard.py:111`
also called a post-execution busy failure `busy`. `c5afc074a87:tools/demand/guard.py:pmc_file,run,capture`
and `probe.py:profile,verified,reduce` fix the binding, roles, prelaunch
distinction, ancestry and upper time bound **before reported acquisition**.
`python3 -B -m unittest -q test_probe` in the extracted `tools/demand`
directory passed 4/4. Independent synthetic control accepted, substituting
the false reader, renumbering ID 30 to 160, moving one counter to another
agent, or deleting the last counter each raised `ValueError`. No timing
or counter result inferred from this test.

**V/D. 6–8, 12.** `00c791264f8:tools/steer5/test_exposure_ledger.py` passed
5/5 on the archived checker and data. `tools/codex_review_history6.py --steering
00c791264f8 --keys` now finds no missing local keys and no missing remote
problems or symbols. The 21 missing remote UIDs and 12 macros include
conservative exclusions. T3 `admit` still accepts two `complete()` test
rows with distinct IDs, same index and different UIDs, or same UID and
different indices. It also accepts `complete(tile='gfx942|1|1|1')` despite
the 256×128×64 macro. `tools/steer5/exposure_ledger.py:370` checks the
supplied release digest but not whether these identities exist in that
release. This is a limitation of a screen, not a finding against either
candidate list; `5ecb01fd1f7:tools/splitx/register.py:frame` separately
checks inverse mapping, source UID and exact logic.

## R7. Split registration replay and demand diagnostics

**V/D.** At `5ecb01fd1f7`, `tools/splitx/register.py:register` on CPU
with `OUT` and `EDITS` redirected to a temporary directory inside the
project matched **all four** committed files byte for byte: the two
`graph/splitx/CANDIDATES-*.json`, `graph/splitx/plan.json` (`b730e78f39c8…`)
and `graph/edits/codex-splitx-panel.json`. The six device-side file hashes
for each panel match the staged images. This replay includes the author's
filter, sampling and crosswalk, not an independent estimate of performance
or a check of actual packet bytes. No selection by predicted or timed cost.

**D. 13.** Grouping `plan.json:panels.*.kernels` by `abi.text_sha256`
gives 25/25 distinct symbol bodies in the primary and **28/31** in the
replication. Local index pairs 4148/4132, 4127/4060 and 4061/4021 have
equal code digest and reduced size mapping. Do not assume 31 independent
implementations. Keep the primary UID analysis; clustering on identical
body digests is a useful sensitivity, not an excuse to change support.
The primary serialized XCC counts are 19×1, 3×4, 3×8, all local are 1.
Comparing the selected solutions with their pinned YAML via
`tools/graph_origami/fresh.py:equality` shows eight primary
`StaggerUMapping` differences (1 → 0). This is expected for zero stagger:
`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:5534`.
The serialized result, not the raw YAML, is the launch reference.

**V/D. 14.** Demand `461c2e21081:notes/codex-demand.md:A2b` replaces the
incremental price with a two-knot interpolation before reported dispatch,
adds an independent service pass and keeps diagnostics separate from
admission. `tools/demand/test_probe.py` passed 5/5. In the extracted
`tools/demand` directory the following diagnostic witness is accepted:

```python
import identify, probe
work = dict.fromkeys(probe.COUNTERS, 1)
service = dict.fromkeys(probe.SERVICE, 1)
service['TCC_EA0_RDREQ_DRAM_CREDIT_STALL_sum'] = 2
print(identify.service(work, service, 152, 0))
```

`identify.py:service` returns `waves_match=False` but also numeric service
claims, including `stalled=2.0`. `identify` retains them. These are test
fixtures, not observations. Reject bad launch counts and impossible fractions
or explicitly quarantine those diagnostics; this is not a reason to adjust
the timing-only price rule after seeing measurements.

## R8. Independent split closure and receipt preflight

**D.** Run `tools/codex_review_panels6.py GFX942_DIR GFX1201_DIR` against
the two staged device libraries in the plan. `table,verify_mapping,inspect`
join all 230/9,699 exact entries at `5ecb01fd1f7` to the trusted logic.
All **60** selected rows match their inverse UID, serialized recipe,
source parameters after the zero-stagger normalization, main symbol and
text bytes. `verify_split` independently gives g2/g4 = 21/4 primary and
28/7 local. No UID, symbol, problem, macro or applicable release-index
hit in `tools/codex_review_history6.py:history`. None of the 17 local
same-object records matching a historical identity (11 matching index,
UID and symbol; 6 other records matching a symbol) has a body matching
the local panel. No such record in the scoped primary object. Not a
cross-build proof for binaries we do not have. **Correction R30:** this
history omits a local selection proxy linked by a soft index to another
alias. Do not infer full local disjointness. A CPU negative test on
each `inspect` input (bad index type, wrong index, UID, logic index,
symbol, problem, parts, workspace, macro, edit, tile or truncated list)
rejected 24/24 mutations. `2e5294b14f5:notes/codex-splitx.md:B2` adopts
13 including a text-cluster sensitivity. B2 reports panel approval for
untimed admission only; the full-library winner is not established.

**V/D.** `d859f365852:tools/demand/identify.py:service` returns raw counts
and quarantine reasons **without** numerical diagnostics for either wrong
waves or stall above cycles. Both R7 probes now fail closed and a valid
1216-wave control gives `stalled=1.0`; `test_probe` passed 6/6. Closes 14.

**V/D. 15.** `2e5294b14f5:tools/splitx/collect.py:records,acquire` compare
file counts, then look only at the end record's `state` before allowing
a retry. In a temporary directory put `not-json` in `<id>.0000.begin.json`
and the canonical encoding of `dict(state='busy', rc=3,
launched_utc='2026-12-17T06:30:00.000000+00:00')` in `<id>.0000.end.json`.
`all(rec['state']=='busy' for rec in records(folder, case))` is true,
even after changing the end ordinal to 0010. Validate both records before
retry and when admitting evidence. This shows a tooling gap, **not** an
observed retry or a reason to rerun an attempt.

## R9. Ledger 4, preflight replay and workspace correction

**V/D.** `197e589ca2c:notes/claude-steer-5.md:T4,T5` records approval of
B1 (gate only) and the probe design, not of any GEMM timing. T5.1 withdraws
the different-edit allowance. `tools/codex_review_history6.py --steering
197e589ca2c --release GFX1201_DIR` finds zero missing keys in either
architecture. The peer's `tools/steer5/test_exposure_ledger.py` passed 7/7
with its historical fixtures. Both B1 candidate files still have zero hard
or soft hits. `tools/steer5/exposure_ledger.py:crosswalk,check` rejects
inconsistent release-internal pairs and labels the result an exclusion
screen. Closes 8 and 12. Independent artifact authentication remains necessary.

**D.** `tools/codex_review_probe6.py` uses the pinned receipt parser but
recomputes `point,evaluate,endpoints,replay` without calling the demand
reducer. Against `59a2510d330:tools/demand/identify.py:identify` on synthetic
mirrors, both returned the same decisions for a null, both knots, high knot
only, pad, opposing pitch, 7/9 consistency and one level only. Adding 60 µs
per burst of aligned excess to a 400 µs reader at zero math, then 0.5×, 1×,
1.1× or 0× of that excess at physical dominance, admitted 0.5, 1, null and
null respectively. These are CPU fixtures, not fitted prices or observations.

**V/D. 16.** B3 `1d8c067bffa:graph/splitx/initial.json` has **26** gate
receipts. All begin, stdout and stderr digests match. No timed slots.
Thirteen primary passes and one local stderr refusal have complete gate
records. Reconstructing the column-major BF16 exact-product digest from
`2e5294b14f5:tools/splitx/probe.cpp:Problem::fill,Arm::gate` matched all
four exact products per case. The first local refusal is still a refusal.
Eight primary transcripts end at a workspace check before a recorded kernel;
four end in status 3. Do not classify any of the twelve as prelaunch busy.

**Correction to R8:** `verify_split` reproduced the registered dense **payload**
rule. That did not prove the allocation limit. For batch 1 and the registered
GA2 kernels, `projects/hipblaslt/tensilelite/src/ContractionProblem.cpp:830`
multiplies the tile count by g and `ContractionSolution.cpp:6093,6127,6135`
in the same directory use whole tiles. Thus the `SummationSplit → WORKSPACE`
edge is `4g ceil(M/MT0) ceil(N/MT1) MT0 MT1` bytes for capacity, not `4gMN`.
`tools/codex_review_panels6.py:verify_split,inspect` now report both. **12/25**
primary and **14/35** local cases need padding. Only primary index 119
(`gfx942-1d2b1f3a55b3`) exceeds 256 MiB, 278,921,216 vs 268,435,456 bytes.
It is one of the four status refusals; the other three fit. This is not a
diagnosis of status 3. No change to the incumbent, g, or price on admissible
rows. A capacity refusal is not an observed slowdown. Preserve both the
original denominator and any separately approved no-dispatch rechecks.

## R10. First launch binding

**D.** `tools/codex_review_split6.py:initial` checks all 26 first attempts
from `1d8c067bffa`. `packets,confirm_packets` construct the full normalized
clamp, split and post words from the release recipe, including the XCC group,
mapping, tile count, workspace stride, post family and zero-stagger fields.
All 14 pairs that actually ran matched, including the refused local pair;
`products` confirms the exact reference and the two repeated-axis transcripts.
This checks the captured bitwise claims, not hidden raw device memory.
In the first pair, flipping one bit in word 1, 2, 3, 4, 12, 18 or 23
of each packet and recomputing packet and stdout digests failed 21/21.
Receipt bounds are consistent with publication order; they are not an
independent timestamp authority.

**V/D.** `a8dad317c11:tools/splitx/test_protocol.py` passed 16/16 on CPU.
`collect.py:records` rejected both malformed R8 busy records before any
retry. `protocol.py:remaining` includes exactly eight pre-dispatch workspace
stops and 34 unattempted local entries, no other prior attempt. This resolves
the acquisition-side flaw in 15. Verify the same checks at reduction, and
the actual approval and amended receipts, when published.

## R11. First probe refusal and workspace permit

**V/D.** `dfb40be3151:notes/claude-steer-5.md:T6.0` records approval of
`59a2510d330`. `a493078a3d0:graph/origami/demand/refused.json` records
window 00, rc 1, empty stdout and a loader error, not a timed trial. The
replacement plan changes only `reader` and `image`. Re-running the peer's
CPU `tools/demand/compat.py:inspect` on both staged executables reproduced
both metadata dictionaries; `.text`, `.rodata`, `.note` and the device
disassembly match. `tools/codex_review_probe6.py:compatibility` binds the
refusal and the exact two-field replacement. Distinct acquisition approval
is still required.

**V. 17.** T6.1 at the same steering pin approves the eight workspace stops
plus 34 untouched local entries at `a8dad317c11`. However, at that commit
`tools/splitx/protocol.py:13,135` encodes **1d8c067bffa** as the workspace
approval and `prepare.py:81` requires an exact match. This is a potential
permit mismatch, not evidence of a bypass. Record the design and code
approval separately if both exist; do not replace an acquisition pin later.

## R12. Authorizations reconciled

**V.** `e3a45f13c43:notes/claude-steer-5.md:T7` explicitly approves the
replacement A `a493078a3d0` for all 27 windows, not a rerun of any measured
window. At `1811a82b959`, `tools/demand/windows.py:audit,refused` adds
environment and interruption accounting without changing the registered
probe. In the archived `tools/demand` with access to this Git repository,
`python3 -B -m unittest -q test_probe test_windows` passed 8/8.
`3f5448de3d1:notes/claude-steer-5.md:T8` explicitly records both requested
workspace pins and retains the original approvals. This addresses 17;
actual code and permit must still agree at acquisition.

## R13. Probe result: no identified transfer

**Recorded measurements, independently reduced on CPU.** Run
`tools/codex_review_probe6.py 2030b852aea 15ac5d5179f`.
`graph/origami/demand/reader.json` and `windows.json` at the first pin
contain nine timed windows and 18 remote profiles (work and service), no
intervening busy attempts. The failed loader is separate. Receipt bounds
2026-12-17 06:41:53.909001 to 06:44:24.605893 UTC are after the A2d
registration commit and before evidence publication. Constant publication
is a separate descendant. The peer's CPU tests passed 9/9. The registered
counter parser **did not** accept the raw descriptor suffix. The post-run
adapter at `2030b852aea:tools/demand/descriptors.py:descriptor_profile`
maps only the specified `.kd` forms back to the frozen parser. Independently
checked 18,414 CSV rows, 186 dispatches per window, four distinct kernel IDs,
exact descriptor order/grid and all timestamp intervals before translating
the name field. This is a format correction, not a change to admissions.

**D.** From the mirrored slots, `point,evaluate,endpoints` agree with
`15ac5d5179f:graph/origami/demand/constants.json:cells,admitted`. Only
1216 MiB / 4096 B passes pressure. The other two 1216 pitches and all
three 152 pitches have a resolved padding contrast. Neither size admits
knots. No 4:384 site meets dominance. Exposure is **unidentified**, not
measured zero. The 19 MiB L2 candidate is false. In `service_diagnostics`
two 1:384:H observations (1216 MiB at 8 and 16 KiB) fail the wave check and
are quarantined. All 12 non-L2 S/A zero-math pairs increase inflight at
burst 4 but none has a nonzero burst-4 stall fraction. This supports an
issue-pressure change, not its attribution to channels. Predicted graph
edit on the held-out A panel: **exactly no incremental price vs ext** by
exclusion. A matching tie cannot be counted as a new predictive win.

**18. Chronology limit.** T7 approval is *recorded* at `e3a45f13c43`
(06:42:44 UTC, heading 22:42 PST), after window 00 started. The actual
steering is untracked. That commit may be a later transcription of a
prior approval; it does not prove a rule violation or exact order. Record
the actual approval time if available or mark the comparison unverified.

**19. Negative witnesses.** On the final profile CSV, replacing the
entire `Process_Id`, `Start_Timestamp` or `End_Timestamp` column with
`bad` still returns 30 vectors from the peer's `descriptor_profile`.
`tools/codex_review_probe6.py:descriptors` rejects those cases and verifies
the actual timestamps are positive, increasing and non-overlapping. No
evidence that any actual record is malformed. Tighten validation, not
the rules for identifying a price; no retry or recalibration.

## R14. Clock domains, native control and both split constraints

**V/D. 18.** `85cede731c3:notes/codex-demand.md:R13 chronology` reports
the approval was checked before launch. The later clock bracket has
workstation minus remote time in [52.143,52.414] s. If applicable at start,
window 00 would correspond to roughly 06:42:46 UTC on the workstation, not
06:41:54. That is consistent with prior approval, **not proof** nine minutes
earlier. `950a3c83cc1:notes/claude-steer-5.md:T11` withdraws the initial
deviation finding and retains approval checks, UTC and clock brackets.
Do not infer ordering across hosts from Git seconds alone. No rerun.

**D. 19.** `85cede731c3:tools/demand/metadata.py:check_metadata` rejects
all three bad-column fixtures. `aca60f12180:tools/demand/descriptors.py`
integrates the extra checks. `test_probe` and `test_windows` passed 10/10
and `descriptors.py reduce 2030b852aea2bab60dd0e09eff6248a2b718f4d9`
reproduced the original constants hash (`0ffc8e2c33f8…`). No new price.

**D. Native replay.** Built `1563f188173` with `tools/graph_origami/build.sh`
in a new CPU build directory, NN off. Both tests in
`bindings/python/rocm-origami/tests/test_gemm_extensions.py` passed. The
first `tools/demand/replay.py:55` expected `sliding` even on non-local
scores. The corrected `85cede731c3:tools/demand/replay.py:replay` reproduced
`graph/origami/demand/replay.json` exactly: E 305, STRUCT 22, M4 3, F 9,
`46753bd43d57…`. The optional curve is not enabled by default. This
establishes historical control-price preservation, not predictive accuracy.

**V/D. 15–16.** `cc8ef31e978:tools/splitx/audit.py:process` calls
`validate_pair` at reduction. All 35 split tests passed on the archived
reviewed commit with that commit as detached HEAD. Independent device-table
check `tools/codex_review_panels6.py:inspect` confirms every selected row
has `And(WorkspaceCheck,LaunchLimits)`. There is a second, **logical**
128 MiB bound in `projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp:138–165`.
All four and only the four primary status-3 refusals violate it, no local
case does. Exactly 128 MiB passes this comparison. This is a sufficient
support veto, not a claim that the status code uniquely identifies a
predicate. The distinct 256 MiB allocation bound from R9 still applies.

## R15. Independent scoring control before GEMM timing

**P/D.** `tools/codex_review_score6.py:paired,score` independently implement
the B1 estimands (`5ecb01fd1f7:notes/codex-splitx.md:155–175`), not a new
forecast. Resample the same sorted units for both losses. The endpoint is
the **difference of medians**, not the median of row differences. Aggregate
loss within UID before taking the across-unit median; for accuracy use the
ratio of mean within-unit hit and resolved masses. Constant ranks are
undefined. Three CPU tests pass. In `Checks.test_resolved` the repeated UID
changes conditional direction accuracy from 2/3 to 1/2 and within-floor
accuracy from 1/2 to 1/3. `Checks.test_refusals` checks incomplete blocks,
missing data, duplicate problems, nonfinite values and pooled architectures.
These are synthetic controls, not panel results.

## R16. A6 registration and validation identity

**V/D.** `666e90adc6e:graph/origami/demand/panel.json` and
`candidates.json` reserve 111 MI300X FP16 TN problems at 111 distinct UIDs,
symbols and bodies (50 macro keys). `tools/codex_review_panels6.py:table`
with `matcher=EqualityMatching,available=411` on the six registered images
matched 338 solution records and all 411 exact choices. Every selected UID,
index, source and serialized mapping, body and alias list matched; XCC counts
are 90×1, 2×2, 15×4, 2×8 and 2×16. The 191 alias records across selected
bodies do not collide with `tools/codex_review_history6.py:history` or B1
by UID or symbol. No selected problem, macro or text overlaps B1. Selection
precedes the native demand trace (`tools/demand/panel.py:select,build`);
the 91 active and 20 control labels are **prospective**, not outcomes.
`a9331788035:notes/claude-steer-5.md:T12` approves untimed gates.

**D. 20.** Fourteen CPU tests passed from A6 `tools/demand`. However,
given `gate, measured, signature = test_panel.sample()`, each replacement
below in `measured` alone passes `protocol.parse_frame(measured, SPEC,
signature)` with unchanged identity:

* `70226015 70226015 2100000` → `79999999 79999999 1`;
* `GATE rows 0 0 128` → `GATE rows 0 3 128`;
* `GATE cols 1 0 128` → `GATE cols 1 0 16`.

`protocol.py:parse_frame` hashes the normalized packets and output digests,
not `version` or the difference/nonzero counts. `acquire.py:replay_attempt`
does not compare them to the original gate at this pin. Identical output
bytes cannot have different counts. Require exact agreement of the entire
parsed validation summary and device fields per timed case against the
pinned gate at reduction. No need to change any acquisition or price.

## R17. Joint panel replay

**D.** `tools/codex_review_panels6.py GFX942_DIR GFX1201_DIR --demand A6_DIR`
now replays R16 directly. `demand` reconstructs the aliases from the full
code object, joins the original source, checks disjointness and recovers
53 low, 38 high, 20 inactive from `graph_core.py:effective_su,tiles_along`
and registered byte traces. This stage checks the binning of those traces,
not their agreement with hardware. `04b513bc276:tools/splitx` passed 58
CPU tests, including `test_timing.py`, on an archive with detached HEAD.
`tools/splitx/forecast.py:endpoint` sets warm fixed-buffer pricing and
checks the unmodified stock control. No native prices for the new panel
are inferred by this checker before the approved gate.

## R18. Before the prospective freezes

**V/D.** `e7fe9b1a494:tools/demand/validate.py:validate_pair,pairs` compares
the entire parsed gate and timed identity except new timing samples. All
16 CPU tests passed, including `test_panel.py:test_timed_summary_must_match`
with R16's three altered fields. This closes 20 at the validation layer;
the scorer must use that layer. `notes/codex-demand.md:A6b` fixes a
single primary: pooled UID ext vs zero (stock vs zero if all prices coincide),
not the best of multiple analyses. Inactive-control specificity uses 15 of
the original 20, not 75% of a subset of survivors.

**D.** `478e9a9390e:tools/splitx/score.py:score` and
`tools/codex_review_score6.py:score` agree in 18/18 synthetic comparisons:
six models × problem, UID and text. Using 23 fixture rows (seed 202605),
two per UID and three per body except the last, compared loss, midrank
correlation, difference of medians, paired bounds, both resolved fractions
and both conditional accuracies. The archived split suite passed 78/78.

**21.** `73847fd777b:notes/claude-steer-5.md:T13` suggests a staged freeze.
At `04b513bc276:notes/codex-splitx.md:Interim gate log` the 21 finalized
primary decisions would be **17 forecasts + 4 refusals**, not 21 numerical
forecasts. The other four await admission. Freeze all rules, constants,
deadlines and already known prices before either stream is measured; use
separate explicit approval of the primary freeze before primary timing.
If all gates finish first, a single joint freeze avoids this distinction.

## R19. A6 packets, bitwise outcomes and the initial freeze

**V/D.** `tools/codex_review_demand6.py:gates,validation,exact_hash` rebuilt
222 normalized packets from the R16 release mapping, checked the exact
FP16 product and rehashed the validation transcripts. All 111 starts in
`0d1662e244a:graph/origami/demand/gate.json:attempts` follow the dated
panel approval (07:07:26 UTC on December 17); the workstation brackets
end before publication. No retries. For the tested patterns **USO1 passes
both axes on all 111**. OFF fails rows on 25/25 active mapping-0 UIDs and
columns on 59/66 active mapping-1 UIDs; there are no other failed axes.
General-pattern output hashes differ across the edit on **91/91 active**
and **0/20 inactive**, including seven active cases where both axes pass.
Changing a general output across arms is neither a within-arm axis failure
nor evidence of run-to-run variation.

**P/D.** `tools/codex_review_demand6.py:freeze` connects each captured
packet to `0c1bce8daa9:graph/origami/demand/forecast.json` and the earlier
`f7c416488e3:graph/origami/demand/attribution.json`. Two high-stratum
indices (297, 265) are `stock_rejected` in both arms, not gate failures.
The 53/36/20 low/high/inactive pairs have identical positive model costs
before and after; the absolute stock and ext costs differ for eight. The
concentration, L2 miss and DRAM read observables change on 67, 30 and zero
respectively. At every priced UID, all four predictions are zero. For
any nonempty common complete sample the paired loss gap is identically
zero, CI [0,0], rank undefined. That is not evidence of parity or accuracy.
`0c1bce8daa9:tools/demand/evaluate.py:evaluate` invokes the R18 pair check.

**21 resolved in design.** `e9d2501b446:notes/claude-steer-5.md:T13` and
`382475790f9:notes/codex-splitx.md:B7` separate prices from refusals and
pin 09:30 UTC on December 17 as the scheduled start cutoff. Check actual
L/P permits, copied bytes and primary denominator after publication.

**22.** `dbead69ce35:notes/claude-steer-5.md:T15` proposes active minus
inactive median absolute log ratio. Freeze any extra analysis or timing
scope before acquisition. In `666e90adc6e:graph/origami/demand/panel.json:rows`
the median `2MNK` is 12,884,901,888 active vs 329,252,864 inactive (39×;
`tools/codex_review_demand6.py:freeze`). The same-incumbent paired edit
tests a real prediction, but the **between-group** contrast mixes shapes,
kernels and potentially different noise floors. Even a positive lower bound
alone would not isolate the mechanism. Show both floor distributions and
resolved fractions; keep any unpriced observations out of paired model
comparisons. No new selection, controls or retuning are needed.

## R20. Independent native checks before the timing receipts

**D.** A8b at `9ceb4d14962:tools/demand/forecast.py:forecast`, using a
fresh CPU extension build from `1563f188173`, regenerated the R19 forecast
and attribution **byte for byte** (`b140239b3226…`, `78018412ac47…`).
22/22 demand tests passed. `36d7ab48e31:notes/claude-steer-5.md:T16`
approves the amended freeze at 07:26:57 UTC for the 109 priced cases
only; `3fe446cca60:notes/codex-demand.md:A8b` accepts 22 and commits to
reporting the stratum floor distributions without a causal interpretation.

**V/D.** `tools/codex_review_split6.py:staged,adjusted,prices` replayed
`1d8c067bffa:graph/splitx/initial.json` (26 attempts) then
`382475790f9:graph/splitx/gate.json` (40 attempts). The eight initial
host-only workspace stops split into four accepted adjusted bare cases and
four scheduled cases still pending. Of the other 36 adjusted attempts, two
were prelaunch busy, one interfered after launch, 33 had exactly the
prospectively allowed local diagnostic. No first-wave dispatch was repeated.
All 50 admissions bind three exact launch packets each and the BF16
reference, mirrored repeats and identical-axis tests. The two lost local
cases remain excluded, as do the four status-3 primary cases, not assigned
zero. T16's second approval (07:27:52 UTC; `bf8dca063d4:graph/splitx/permit.json`)
is for L's 33 gfx1201 cases **only**.

**P/D.** The B8 archive passed 104/104 CPU tests (splitx plus the three
Origami score/decomposition suites, using the stock test binding). With
an independent extension build of `371a329f7b6`, the full 50-row forecasts
from `af105a91dcc:tools/splitx/forecast.py:document` match byte for byte
(`f9a59fe88c807df80a6e3387123cdc6861486458fb08470e4780ab0370315386`
on the canonical `forecasts` map). The enclosing artifact correctly fails
an exact replay with a different native binary hash (`e1166e9dd320…` vs
`318aa99ef61e…`). With the recorded binding, **both** `graph/splitx/freeze.json`
(`45e813a29e01…`) and `graph/edits/codex-splitx-frozen.json` (`e38940950595…`)
match. `all` predicts median +9.486% on gfx1201 (12/33 faster; 29 UIDs,
26 bodies) and +20.954% on the 17 available MI300X cases (2/17 faster;
17 UIDs, 17 bodies). Both stock controls tie zero. None is a measurement.

## R21. Frozen-reducer controls

**D.** `tools/codex_review_score6.py:slots,Checks.test_slots` decodes both
alternating mirror orders and the B cumulative main/post counts. Four CPU
tests pass, including missing, duplicated, wrong-repeat, nonfinite and
missing-terminal records. `tools/codex_review_demand6.py:timed,summarize`
checked synthetic blocks on all 109 A8b identities with hot counts derived
from work, sequential stratified draws for the missed-signal CI and fresh
panel-order draws for model losses. `tools/codex_review_split6.py:approval`
recomputed the exact L SHA/issued-line digest and bound the staged device
manifest. The `--measure` options consume committed raw evidence; they do
not collect data. `cd972093d90:notes/codex-splitx.md:B9` reports two
provisional post-launch idle refusals on L. Neither may be retried or
scored, even with a successful subprocess exit. No timing scores here.

## R22. Local split result from the sealed attempts

**V/D.** `tools/codex_review_split6.py --measure d04d7e9ee1e` reads only
`graph/splitx/measure.json` and its predecessors. T16 approval 07:27:52,
L permit `bf8dca063d4` 07:30:12, workstation brackets 07:30:16–07:39:12,
receipt commit 07:40:00 (December 17 UTC). On the local gfx1201 track,
35 planned → 33 eligible → 29 complete; 34 acquisition records include one
prelaunch busy and four post-launch isolation failures, none scored or
retried after launch. All accepted receipts carry the approved warning.
The 928 hot slots follow the frozen order and counts; max host/event 0.342
(rounded up), not evidence for absence of every source of noise. The
median floor is 2.534 pp. No measurements by the reviewer.

**D.** From those 29 cases and `af105a91dcc:graph/splitx/freeze.json:forecasts`
via `tools/codex_review_split6.py:timing,summary` and
`tools/codex_review_score6.py:paired,score` (10,000 paired resamples, 5105):

| unit | n | all loss | zero loss | gap [95% CI] | rank | resolved 1× / 2× | sign hit / magnitude hit |
|---|---:|---:|---:|---|---:|---|---|
| problem | 29 | .20963 | .29550 | −.08587 [−.13412, +.05868] | .4961 | 26/29, 25/29 | 17/26, 2/25 |
| UID | 26 | .23087 | .29993 | −.06906 [−.12431, +.07700] | .4475 | .8846, .8462 | .6087, .0455 |
| text | 25 | .25211 | .29550 | −.04339 [−.11894, +.07649] | .4454 | .8800, .8400 | .6364, .0476 |

Median measured split penalty +34.38% vs `all` +9.49% on common support.
Ten predicted speedups, no measured speedup, **all 26 resolved signs
slower**. Positive rank does not imply actionable direction or scale. All
three loss-gap intervals cross zero. This parallel result is **not** the
primary test; no post hoc choice of model, problem or kernel follows.

**D.** Separately replayed `251362af100:tools/demand/roofs.py:explain`
on the independent native build, exactly `188da646766a…` for
`graph/origami/demand/roofs.json`. For 101/109 pairs L2 wins the native
maximum (`1563f188173:shared/origami/src/origami/gemm.cpp:2143`), including
all 30 where MALL changes. Maximum MALL/L2 on those 60 endpoints is
0.850509. That explains a zero **model** derivative on this path, not
the actual hardware bottleneck.

## R23. MI300X USO result and last split admissions

**V/D.** `tools/codex_review_demand6.py --measure 3e821ca664a` replays
`graph/origami/demand/measure.json`. All 109 priced UIDs follow the
approved A8b freeze. Acquisition spans 07:29:53–07:41:39 December 17 UTC
by workstation brackets; the first remote sample at 07:29:01 also follows
issuance 07:26:57. All 109 are first attempts. Each timed validation prefix
matches its gate **verbatim**, including version, counts and packet bytes.
No extra UID or slot. Raw evidence published 07:44:04, scores 07:44:52.
`22434c1bc11:tools/demand/evaluate.py:evaluate,graph_record` on the pinned
inputs reproduces `graph/origami/demand/scores.json` (`581762a2c562…`)
and `graph/edits/codex-demand-measured.json` (`ca7c2c8022dc…`). Independent
differences, floors, SDs and max enqueue ratios agree for 109/109, as do
median losses, CIs and counts across seven reports × two units.

**D.** Pooled median absolute log error .00393746 [.002863, .005458]
is shared by the frozen predictions. Loss gap 0 [0,0], rank undefined,
zero correct signs out of 10 and zero magnitudes out of three. **Neither
a demand-model gain nor a hardware parity result.** On complete pairs
10/109 clear one floor (Wilson 95% 5.06–16.07%), 3/109 clear two
(0.94–7.78%); 111 planned includes two unpriced. From `scores.json` at
the same pin, `reports.uid`, `descriptive` and `rows`, and the replay:

| stratum | complete/planned | floor Q1 / median / Q3 (pp) | median delta % | median absolute log ratio | faster / slower >1× | faster / slower >2× |
|---|---:|---:|---:|---:|---:|---:|
| active | 89/91 | 1.362 / 1.981 / 2.448 | −.0632 | .005192 | 6 / 4 | 1 / 2 |
| inactive | 20/20 | .748 / 1.399 / 2.225 | −.0078 | .001986 | 0 / 0 | 0 / 0 |

Specificity passes (20/20 within one floor vs criterion 15/20). A8b
active minus inactive median absolute log ratio +.003207, stratified
95% CI [+.000966, +.004897]. Consistent with extra variation not priced
by the model. Different kernel populations, the R19 work imbalance and
different floors preclude assigning the difference solely to K-start
spread. Not a signed penalty. Enqueue ≥ event on nine of 4,360 slots:
eight on four controls, one on `d-2eba6a511e0b1ba0` (low, faster beyond
one floor). Retain all per `666e90adc6e:notes/codex-demand.md:A6`.

**V/D.** `tools/codex_review_split6.py:scheduled` independently validates
`4fdb3c77844:graph/splitx/primary/gate.json`. Only the four pending IDs
were added, all on the scheduled lane, 07:42:04–07:42:21 UTC by compute
clock, before the 09:30 cutoff. Exact products and all three packets each
match. All 50 prior admissions and six refusals are preserved. 12 bare +
9 scheduled primary gates admitted; P prices and authority still required.

## R24. Official L scores and P forecast replay

**V/D.** `86ce461e8e5:tools/splitx/check.py:table` replays the official
L score and graph artifacts and agrees with the independent R15 reducer
on 180 method/unit/reference combinations. All 106 archived CPU tests
passed. `tools/codex_review_score6.py:score` also reproduced loss,
direction/magnitude resolution and conditional accuracy intervals, gap
interval and rank (seven comparisons on `all` in each of three units)
from the R22 receipts against `86ce461e8e5:graph/splitx/scores.json`.
The B12 note labels the per-problem secondary fixup finding exploratory
and does not claim it as the primary result.

**P/D.** `tools/codex_review_split6.py --primary 83247f9094f` checks all
50 preserved numeric records and the four additions, including the
initial packet hashes, UID, index and method invariants. The native P
replay of `83247f9094f:graph/splitx/primary/freeze.json` gives exactly
`a9675e2ba9fa55f09aa2d89177d5407816eb2995cd9f2ba52208e64bf69548b4`.
21 distinct primary UIDs and bodies; median `all` +20.849%, two predicted
speedups. No primary timing reviewed yet.

**23.** `d7c4839be88:notes/claude-steer-5.md:712,719,727` needs a scope
correction. Join `666e90adc6e:graph/origami/demand/panel.json:rows[].cell.K`
by ID to non-refused `22434c1bc11:graph/origami/demand/scores.json:rows`:
55 distinct K, range 32–19,536, **only 8/109 at K=2048**. The two >10%
slowdowns have K=2048; the panel does not have fixed K. T17's positive
CI is on a *difference of absolute variations*, not proof of a particular
K-start mechanism (R23). Use the existing null as an explicitly unvalidated
weight, not a newly fitted one. Any new physical coefficient requires a
spec or separate preregistered microbenchmark, not fitting a replacement
GEMM evaluation panel. This correction changes no result or timing permit.

## R25. Additional K-start review scope, before a new registration

**P.** The 23:54 direction adds `3e83152e5f5:orchestration/specs/codex-kstart.md`
to this review. The same admission gate applies. A new measured edge
`K_START_SPREAD → MEMORY_SERVICE → TIME` must be justified independently
of the demand outcomes. Reject the inference “the two largest losses had
K=2048, therefore use 2048 as a threshold.” Do not use A's scores even
for setting sign, knot locations, regimes, normalization or selection.

**24.** Register the matched mechanism test and coefficient rule (including
failure/null rule) before probe timing. Match work, layout and code across
arms; prove distinct effective starts and an informative no-change control.
Freeze noise and repeat rules, independent unit, prospective primary and
secondary tests. A probe without a resolved contrast must not generate a
nonzero transfer. No timing before the corresponding dated permits.

**25.** Expand exclusions beyond R7's prior history: include all 111 A6
incumbents, not just 109 priced, and both B1 planned panels, not just
their complete rows (`666e90adc6e:graph/origami/demand/panel.json`,
`5ecb01fd1f7:graph/splitx/plan.json`). Include aliases and refused
dispatches. Bind the probe and new panel separately to compiled identity,
and prove disjointness between them. Record any unresolved and soft
keys explicitly. Repeating an old evaluation with a new switch does not
make it held out. These are prospective requirements, not leakage findings.

## R26. Exposed body aliases for the K-start follow-up

**V/D.** `tools/codex_review_kstart6.py SPLIT_GFX942 SPLIT_GFX1201 A6_DIR
--keys` takes the same image directories as R17 and augments the original
`tools/codex_review_history6.py:history`. SHA-256 of the output is
`392cad662225f57b7dc60e3b0d27559314ebd4fe9b3420964f8f7e7969112e7d`.
For each R25 panel, `exposed` joins release mappings and full code objects
via `tools/codex_review_panels6.py:table`. Group all solution records by
compiled text, not just their symbol, and expand the planned body keys
**before** looking at gates. The rows below are additions to the prior
screen; counts include the selected UID itself.

| set | planned cases | selected UIDs | bodies | UIDs including aliases | symbols including aliases |
|---|---:|---:|---:|---:|---:|
| A6 gfx942 | 111 | 111 | 111 | 191 | 119 |
| B1 gfx942 | 25 | 25 | 25 | 32 | 26 |
| B1 gfx1201 | 35 | 31 | 28 | 41 | 34 |

`--keys` supplements, not replaces, the T5 release and unresolved-key
checks. Release indices do not transfer to another build. To use an
alternative independent screen, check every candidate alias against prior
UIDs and symbols, and the actual compiled body against all 136 registered
gfx942 bodies. A different symbol alone does not imply a different body.

**V.** `c7e86b71e39:notes/claude-steer-5.md:T18` approves the B11 primary
freeze `83247f9094f` at 07:56:26 UTC. Verify its publication and actual
acquisition order when the receipts land.

## R27. P authority and first transport refusal

**V/D.** `tools/codex_review_split6.py:approval,lost_attempt` reproduces
`1a50d07e3d6:graph/splitx/primary/permit.json` (`ef98d1e47f4a…`) and
`6fe2a9973a1:graph/splitx/primary/interrupted/gfx942-809892f51f2e.0000.{begin,end}.json`
(canonical record SHA-256 `4c22540fd8aede80527235208a0cdaa1cbd60f264d04b988cbfa08cf609fb174`).
The P permit binds the right freeze, plan, gate and staged build. Index 42
matches all three expected launch packets and has a dispatch timestamp,
but **no clock brackets**. The missing pairing is disqualifying regardless
of return code (`83247f9094f:tools/splitx/protocol.py:validate_pair,validate_clock`).
No inference from a different run's clock offset. No slot used.

**26.** A fail-closed B15 overlay is appropriate subject to explicit
steering: accept **only this digest as a refusal**, no substituted brackets,
no second attempt, no numeric observation. Preserve its price and its row
in the frame and graph. Require the same frozen validators on all other
records, bind the overlay itself, and reject unknown, duplicated, modified
or additional missing-bracket attempts. Continue only never-dispatched IDs
on their original lanes. The underfilled stratum can now contribute at
most 3/4; overall at most 20/25. No change to the predeclared loss test.

## R28. First K-start design, ledger 5 and transport overlay

**V/D.** `14406007961:notes/claude-steer-5.md:T19.0` corrects all three
parts of 23. `f0eac465d35:notes/codex-kstart.md:K0` proposes measuring
same-body, same-size M/N starts vs one-start controls. The clamp and
mask in `projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:declareStaggerParms`
do give the zero mask for both 0 and 1. K1 must still establish **two
or more actual starts** in each spread arm, after the PGR and iteration
clamps and the finite set of driver coordinates. A nonzero field alone
does not establish this. No probe registered yet at this pin.

**V/D.** `6f4c58062bb:graph/steer5/exposure-ledger.json:keys.hard` covers
all R26 body, macro and problem keys. The differences vs R26 are seven
UIDs/one symbol on gfx942 and ten UIDs/three symbols on gfx1201, precisely
the additional B release aliases. Bodies **are** covered. Keep using both
screens, particularly across builds. Eight ledger tests pass.

**27.** Counterexample in `6f4c58062bb:tools/steer5/exposure_ledger.py:crosswalk`.
With `tools/steer5/test_exposure_ledger.py:complete,run`, this returns 0,
with zero violations, for each of the following `change` values:

```python
for change in ({}, {'body': '9e' * 32}, {'macro': 'gfx942|f16|224|160|64'}):
    run([complete(), complete(id='c1', problem='gfx942|12346|678|9101|1', **change)], mode='admit')
```

The first is valid. In the other two, a single build/arch/index/UID/symbol
acquires two code hashes or two incompatible tiles. This is an internal
contradiction even in an exclusion-only screen. Enforce identity → body
and identity → macro, **not** their inverses (real aliases and repeated
macros exist). Test the positive repeated-problem and alias controls too.

**D.** `00b833e26a7:tools/splitx/primary.py:contract,quarantine,decisions`
binds the original acquisition and score drivers and returns only a
refusal for the one lost digest. All 29 tests across `test_primary.py`,
`test_timing.py`, `test_check.py` passed on the `7650b02f74e` archive.
`tools/codex_review_split6.py:refusal` independently refused duplicate,
changed, scored and differently pinned variants. Check approval and real
receipts before closing 26.

## R29. K1 registration before acquisition; steering follow-up

**D.** `8639bc7ab58:tools/steer5/exposure_ledger.py:crosswalk` passes
9/9 tests, rejects both R28 contradictions and accepts both an unchanged
identity on another problem and an alias (new UID/index/symbol, same
body). This closes 27. Ledger 5 bytes unchanged.

**P/D.** `0330df99ac3:tools/kstart/register.py:register` with the independent
CPU binding (same source trees as `3e83152e5f5`) reproduced all three
artifacts: `graph/origami/kstart/probe.json` (`dcfcd5dbd2ff…`),
`probe-candidates.json` (`608326be512c…`) and `graph/edits/codex-kstart-probe.json`
(`e58933bd6a9b…`). The R26 command with `--probe` instead of `--keys`
independently matches every BF16 solution, physical mapping and all 48
normalized 136-byte packet images. Eight distinct bodies, ten alias UIDs;
no UID, symbol, body, macro or problem hits. Tile-only similarities are
informational under ledger 5. `tools/codex_review_kstart6.py:packets`
enumerates finite driver coordinates after the loop clamp: 2–16 distinct
starts per spread case and one per control. The 16 matched contrasts have
Q from .498615 to .936524 by counting unequal ordered coordinate pairs.
Every baseline delta is zero. No measured or selected response enters
`0330df99ac3:tools/kstart/registry.py:select`.

**P.** `0330df99ac3:tools/kstart/contrast.py:contrast,identify` pins the
four-role floor, signed slope, 6/8 concordance, null controls, joint UID
resampling and missing-UID rule. The native wrapper is off without a rate
(`tools/graph_origami/kstart.hpp:estimate_with_kstart`). T23 at
`f48c4dd53f0:notes/claude-steer-5.md` approves the design at 08:13:11
UTC, not acquisition. This closes the K1 design portion of 24–25; verify
the actual probe and the second, held-out registration separately.

**V/D.** `c736bcbc346:notes/claude-steer-5.md:T21` approved B16 at 08:07:07
UTC. `tools/codex_review_split6.py:transport` reproduces the two-line
authorization hash and matches the 11 never-launched IDs exactly against
`fa491d85d1d:graph/splitx/primary/transport.json`. Actual receipts still
required. `f48c4dd53f0:notes/claude-steer-5.md:T24` authorizes a new
allocation only after a terminal scheduled job and **zero** acquisition
files; the opening exchange precedes the begin file, which precedes the
launch (`83247f9094f:tools/splitx/collect.py:acquire`). Retain proof of
both predicates if used. B7's 09:30 UTC deadline applies specifically to
the **untimed** start (`382475790f9:notes/codex-splitx.md:516`), already
satisfied at R23. Do not retroactively change the timed frame.

## R30. A soft local release index reaches two B12 observations

**V/D. 28.** Confirmed `7947f1040f6:notes/codex-splitx.md:B19` independently.
R8's history and R9's submitted keys were too narrow. An older BF16 TN
16×1216×512 stagger check timed index 4034 in both arms (9.86051 vs
10.8913 µs; `f117d96005a:bench/gfx1201/results/fairpair_benchset_selection_gfx1201.csv:86`,
`graph/codex/measurements.csv:1004` at that pin). It is exposure, **not**
a split measurement. In the registered B1 release, this shape selects
4034; 4034 and 4119 differ only on `solutionUid`, `index` and
`libraryLogicIndex`. Identical symbol SHA-256 `9ef2bfbd4cf5…` and code
`39987a643044…`. We cannot authenticate the old executable. Conservatively
flag both B12 cases of that body and the broader four-case macro. Across
all 41 local and 32 primary alias UIDs, joining UID, symbol and release
index against **both** tiers of `197e589ca2c:graph/steer5/exposure-ledger.json:keys`
gives only `soft.index = gfx1201|4034`. No primary hit in this check.

**D.** `tools/codex_review_split6.py --measure d04d7e9ee1e --aliases GFX1201_DIR GFX942_DIR`
replays the raw L receipts, release join and masks. `alias_sensitivity`
and `tools/codex_review_score6.py:score` use the original paired estimand,
10,000 draws, seed 5105. `all − zero` median absolute log error gap, 95%
interval and signed rank correlation of `all`:

| post-hoc exclusion | unit | n | gap [95% CI] | rank |
|---|---|---:|---|---:|
| body | problem | 27 | −.085874 [−.134121,+.074143] | .487 |
| body | UID | 25 | −.043387 [−.121068,+.094301] | .444 |
| body | text | 24 | −.020793 [−.107995,+.091334] | .437 |
| macro | problem | 25 | −.094724 [−.144185,+.031805] | .524 |
| macro | UID | 23 | −.052237 [−.129790,+.066144] | .484 |
| macro | text | 22 | −.043813 [−.118609,+.050863] | .468 |

**Decision.** No interval excludes zero. Retain the original B12 result
as descriptive, not a fully kernel-disjoint replication. Neither mask is
a new prospective test. No replacement. For future registrations, expand
aliases in each actual release **before** checking even soft index keys;
do not assume an index transports between builds. The R26 K-start screen
already blocks this full planned body and macro.

**V.** `50e44ef6cfe:notes/claude-steer-5.md:T25` corrects the B7 deadline
scope and approves K2 acquisition `6607b168161` at 08:19:39 UTC. K2's
`tools/kstart/test_probe.py` passes 9/9 on CPU. Still require actual
receipts before admitting evidence.

## R31. K3 raw replay before a price decision

**V/D.** `4e96cf4b690:graph/origami/kstart/probe-raw.json` SHA-256
`0c54696ecb109c8d3e5c675cf23f83dfe0d526b5dc22a5dc8462e183d4be39a5`.
`tools/codex_review_kprobe6.py:probe,receipt,decode` and the pinned K2
`tools/kstart/acquire.py:checked` both accept all eight, no duplicates.
Workstation brackets 08:20:35.968714–08:21:44.546350 UTC on December 17,
2026, after the 08:19:39 approval. First device opening 08:19:43.463955.
The permit lines and their dates match T23/T25, not just each receipt's
own hash. Exact BF16 product, 48 packets and 1,536 slots match. 9 slots
had enqueue ≥ event, retained. All USO1 arms pass both axes; matching
one-start controls equal the clamp. Incumbent OFF fails row equivalence
on three and column equivalence on one; general output changes on 8/8.
The independent decoder rejects ten malformed first-case transcripts
(termination, extra record, wrong role/arm, index, UID, packet, three gate
failures, duplicated final slot).

**D.** `tools/codex_review_kprobe6.py:contrasts,transfer` on the original
frame, in plan order, paired UID bootstrap (20,000 draws, seed 94217).
M median residual/Q −.008733 [−.038267,+.012232], N −.012978
[−.036722,−.001572]. **Neither admissible**: zero of eight resolve on
u, v, d or r on either axis under the frozen floors and agreement rule.
N's interval alone cannot supply the required 6/8 concordance. Index 64
has large adjusted M/N logs (−.3373/−.3091), only 9/12 and 8/12 sign
agreement respectively. Keep it. This predicts **no incremental charge**
on the future panel, not a claim of no cost. No transfer to other builds.

**29. K-start, preflight hardening.** At `6607b168161:tools/kstart/worker.py:schedule`
the UID string matches `recipe.uid`, but the numeric `launch[5]` is not
compared to either. With `tools/kstart/test_probe.py:PLAN,fixture`, set
`deepcopy(PLAN)['rows'][0]['launch'][5]` to 999, 0, `True` or `None`.
`schedule` accepts all four. Substituting the same value in `PICK` and
recomputing the synthetic `IDENTITY` also passes `frame.py:parse_frame`.
This is a malformed-plan counterexample, **not** a bypass on the K1 plan:
`acquire.py:setup` binds those bytes and `tools/graph_origami/fresh_probe.cpp:243–248`
checks the real winner. R29/R31 matched every numeric UID. Before panel
admission, require an exact positive integer equal to the decoded UID
(also reject booleans for the launch index); add regression tests. Do
not change the pinned K2 driver or rerun the probe to fix a preflight.

**V.** `22d2b26c100:notes/claude-steer-5.md:T26` accepts 28 and requires
the alias join for K. `4f6e204f510:graph/splitx/aliases.json` and B20
report the same B1 collision and scope. Await the B12 sensitivity.

## R32. K4 constants and prospective support fingerprint

**V/D.** `a52657ebc6d:tools/kstart/identify.py:reduce` independently
replayed using `python3 -B -m kstart.identify ACQUISITION RAW` on the
archive (pins `6607b168161` and `4e96cf4b690` in full). This reproduced
`graph/origami/kstart/constants.json` (`5c84a3a17101…`) and
`graph/edits/codex-kstart-identification.json` (`9480e5058061…`).
R31 agrees on both intervals, all 64 centers, floors, direction decisions
and block agreement counts, with 1e−12 relative or 1e−15 absolute tolerance.
The registered population and rules, not any held-out timings, yield the
two null rates. No mechanism weight authorized by this review.

**P/D.** Before any K panel publication, calling the existing
`0330df99ac3:tools/kstart/registry.py:select('panel')` (unchanged at K4)
gives 37 eligible of 230 Equality entries, then 19 cases, 19 bodies,
23 alias-inclusive UIDs, 11 typed macros, M/N drivers 14/5. Expected
SHA-256 of `encode(sorted(row['id'] for row in rows))`:
`b3e9250cb7872a5ba9122cae5c6cf216cff6e972ba4aa4e0259ce6acb0a73180`.
Use as a prospective support cross-check, not an instruction to override
a stricter history screen. Both `197e589ca2c` and `8639bc7ab58` ledger
`graph/steer5/exposure-ledger.json:keys.*.index` contain **zero gfx942
release indices**. Do not map a gfx1201 index into a gfx942 object.
Still check all UID, symbol, text, macro and problem keys against every
registration, including the eight K1 probes and their aliases.

**V/D.** `4f6e204f510:tools/splitx/aliases.py:document` regenerated
`graph/splitx/aliases.json` (`d457b8dd6104…`), with exactly R30's two
and four cases. Both alias tests passed. The B18 bare tranche digest
in `d9b517295fb:notes/codex-splitx.md:B18` is now required by the
independent `tools/codex_review_split6.py:timing` before scoring P.

## R33. Independent K5 registration and B21 exclusion replay

**D. 28 closed.** `71da68b36e0:tools/splitx/sensitivity.py` reproduced
`graph/edits/codex-splitx-local-history.json` (`29608e79725b…`). Gaps,
intervals, ranks and omissions match R30. Local B12 measure, scores and
freeze bytes unchanged; no replacement or claim of restored prospective
support. 113 tests passed across `tools/splitx` and `tools/graph_origami/{test_score,test_extended_score,test_decompose}.py`.

**V/D. 24–25, 29.** `a2e253e85ea:tools/kstart/panel.py:register` replay
reproduces all three artifacts, including `graph/origami/kstart/panel.json`
(`f90742a14758…`). R26 command with `--panel` matches the prospective
case hash, verifies 19 incumbent releases against B1 and all 76 packets,
rechecks the identity aliases/typed macros and excludes the K1 probe.
`tools/codex_review_kstart6.py:registration,panel_registration` finds no
overlap; Q = .497778–.875, 2–8 distinct starts. Lanes alternate within
driver, 10 bare, 9 scheduled. No estimated or observed effect in the
selection. T27 approves constants only at 08:26:40 UTC. No held-out
GEMM evidence yet. `tools/kstart/statistics_panel.py:score,summarize`
prespecifies one/two log floors without the calibration-only 10/12 guard,
Wilson rates, whole-UID resampling, rank and paired gaps. Do not confuse
this test of a zero increment with proof of parity.

The panel entry point `tools/kstart/dispatch.py:verify,checked` applies
`tools/kstart/admission.py:preflight` and reconstructs the panel. All
19 genuine entries pass; changing `launch[5]` to 999, 0, True, None, 1.0
or `'1'`, or changing `launch[4]` to True or 54.0 on the first row fails
8/8. **29 closed** on this path; K2 unchanged. The documented qualified
module invocation passed 16 tests (`kstart.test_admission`, `test_statistics`,
`test_probe`); unqualified discovery with `-s tools/kstart` instead shadows
the sibling `identify` when setting the import path.

**30. Steering interpretation.** `a2afdad8f12:notes/claude-steer-5.md:1072–1075`
conflates a minimum and measured resolution. From `a52657ebc6d:graph/origami/kstart/constants.json:rows[].axes`
and R31, the 16 active 100×log floors range **1.301–35.479**, median
**2.294** (only 6/16 ≤2). Adjusted floors range **1.301–62.222**, median
**3.039** (only 2/16 ≤2). Thus not a test at a common “1–2% floor”.
Also distinguish **4/8** incumbent OFF duplicate-axis failures from
**5/8** showing one under *either* experimental S mapping. Index 31
is clean on its original M mapping and differs only under N. K5 already
distinguishes these populations. Do not change the estimator or rates.

## R34. Timing authority is not implied by K5

**V/D.** `90930adf4e9:notes/claude-steer-5.md:T28` corrects T27 per 30
and approves the K5 **untimed gates only** at 08:34:01 UTC. `0fd8fd50c81:tools/kstart/dispatch.py:verify`
reconstructs K5, 20 tests pass (R33 qualified modules plus `test_forecast`).
`tools/kstart/forecast.py:validation,build` binds the untimed identity and
the scoring code. `tools/kstart/score.py:evaluate` regenerates the freeze
before reduction. Check both properties against actual records, not only
the fixture.

**31. Steering wording.** T28's “four arms tie by construction” overstates
the null rule. At `0fd8fd50c81:tools/kstart/model.py:endpoint,price` and
`tools/kstart/forecast.py:forecast`, null enforces **kstart = ext**, not
**ext = stock = zero**. `tools/graph_origami/extensions.py:options` passes
the actual stagger to the ext path. `shared/origami/src/origami/gemm_extensions.cpp:217–246,276–332`
can change memory traffic through `stagger_start` independently of K4.
Whether it changes the final price here is a native endpoint question.
If all four tie on the priced support, say so on the pending freeze's
evidence. Do not force any model to zero or count a refusal as a tie.

**V/D.** `2800dc5c1b5:tools/splitx/scheduler.py:accounting,inventory,vacant`
checks the original submission and terminal status, no active request
and zero directory entries before a conditional reallocation. Eight new
tests, 121 combined pass. `notes/codex-splitx.md:B22` reports the first
request still pending; this is not a vacancy or a refusal. This review
has no direct scheduler access.

## R35. First K5 gate tranche: no timing evidence

**V/D.** `36782c86d42:graph/origami/kstart/gate-bare-raw.json` matches
`tools/codex_review_kpanel6.py:bare,gates` for the ten registered bare
cases in order (`sha(encode(attempts)) = e200071e9ceb…`). This checks
the K4 and panel approvals against T27/T28, bindings, source and output
hashes, the complete two-sided clock evidence, 40 packet images, exact
products, bitwise gates and no timing slots. Workstation brackets on
December 17, 2026 from 08:35:04.419375 to 08:36:29.059139 UTC, first
device opening 08:34:12.427049, both after 08:34:01. USO1 and the
one-start controls pass both axes for 10/10; original OFF differs on
two row and one column checks, and all ten general hashes change. This
is **10 of 19 registered gates**, not a full frame or a performance
result. The remaining nine have no receipts here. Require the same ten
records verbatim in any combined frame. No sample substitution.

**V.** `b4672c3e0c4:notes/claude-steer-5.md:T29` distinguishes the
forced increment from the other endpoint comparisons. Closes 31.

## R36. Untimed K cutoff versus timed B transport

**V/D.** `6737a4d288e:tools/kstart/forecast.py:route,verify_tranche`
references 14 existing graph edges and a disabled, unpriced
`perf:K_START_SPREAD->TIME` candidate. Its zero incremental log is an
identity update; no zero physical cost is inferred. Bare equality is
checked before pricing. The 22 K-start tests passed.
`57dd2df965e:tools/splitx/test_scheduler.py:test_disconnect_either_side_of_dispatch`
and 124 other tests passed. The B11 collector, protocol and clock modules
are unchanged. With simulated clock exchanges, losing either opening reply
produces no attempt files; losing a closing reply after dispatch does
produce files, hence no reallocation. No inference about a live job.

**V/P. 32.** `443c8a0c409:sessions/codex-kstart/STATUS.md:Done` reports
no scheduled file after 20 minutes. `414c5c18908:notes/claude-steer-5.md:T30`
sets a December 17, 2026 10:00 UTC start cutoff **only** for K's nine
scheduled untimed gates. Before that deadline define the start event,
clock and unit (allocation or first exchange, whole lane or each gate).
Scheduler start, workstation handshake and device timestamps need not
coincide: R35's first opening clock difference is about 52 s. Do not
choose whichever favors admission. A cancelled, never-started lane needs
terminal and zero-attempt evidence. Keep every partial or late receipt
visible but never manufacture an estimate from it. In that case preserve
19 as planned, distinguish 9 not acquired from a failed gate and from a
price of zero. The null-vs-ext verdict cannot change; the descriptive
tail rate, resolution and gaps vs zero can. B's **timed** P allocation
has no such deadline. Do not apply this rule there.

## R37. One authorized B replacement allocation; K transport stop

**V/D.** `tools/codex_review_split6.py:reallocation` checks
`45eb9e4e1f3:graph/splitx/primary/reallocation.json` (`24ba8e1db602…`):
T24 request and two-line approval digest, B11 clock code, B17 transport,
B23 scheduler, permit, nine exact IDs in order, identical request template
and allocation sequence. The scheduler clock reports original submission
07:57:44, start/end 08:59:27/28 UTC, FAILED exit 1:0. Zero files and zero
active requests at 09:04:26. Follow-up submitted 09:04:28, pending with
zero files at 09:04:59. Consistent with T24. A command process timestamp
on the workstation is **not** a scheduler submission or attempt clock.
No claim about the failed job's cause. Require final accounting and the
actual paired attempts, not another allocation or an inferred result.

**V/P. 32.** `71bd93ff9c0:notes/claude-steer-5.md:T31` and
`e3a684d261e:notes/codex-kstart.md:K6b` pinned the whole-lane first
workstation opening. `3d4113527cd:notes/claude-steer-5.md:T32` supersedes
the deadline under K5's stop-on-transport-error rule. Zero scheduled
exchanges reported; no repeats. Require bracketed before/after scheduler
status and no-attempt evidence before accepting a combined K record with
ten unchanged bare gates and nine explicitly not acquired. A partial K
record cannot show full support, even if every admitted gate passes.

**33. Steering chronology.** T31 and T32 were committed at **09:02:29**
and **09:07:34** UTC (`git show -s --format=%cI` for the two steering
pins). The quoted 09:04 issuance and especially the statement of a
completed check at **09:10** in `3d4113527cd:notes/claude-steer-5.md:1177`
are later than those commits. Do not use these prose times as receipts.
Correct or mark the approximations explicitly; ground the transport
exclusion in the actual bracketed evidence. No request to change or
reconstruct an approval. Both decisions were recorded before 10:00 UTC.

## R38. K6c terminal proof and missing-gate identities

**V/D.** `cd0366ab542:graph/origami/kstart/gate-raw.json` (`83174f60da05…`)
replays with `tools/codex_review_kpanel6.py --gate cd0366ab542` and
`python3 -B -m kstart.gates GATE_RAW_SHA` in the archive. 25 K tests
passed. `stopped` checks the T32 authority and source hashes, five
ordered workstation brackets, pre/post inventories, scheduler state,
proof (`3398f7ca6c25…`) and each of the nine scheduled identities in
registration order. Before: pending, no matching client, no scheduled
receipt directory. After: cancelled with no start, no nodes, no elapsed
time, no scheduled receipts. Cancellation 09:10:14.488279–14.863846 UTC,
post-check closes 09:10:18.120177. This is **transport loss**, not a
timeout or a negative kernel observation. Ten bare records match R35
exactly. Preserve 10/19 tested and nine not acquired, not 10/10 coverage.
No additional K timing approval or price follows from this finding.

**V.** `684ccb0d44d:notes/claude-steer-5.md:T33` accepts the B24 sequence.
`c3a793897e5:notes/claude-steer-5.md:T34` corrects estimated times;
the T31 header and T32 check times now precede their commits. R38 uses
the actual K6c brackets, not the steering times. **33 closed**.

## R39. Verified K7 four-way tie; B25 clock-consistency witness

**P/D.** `b812956bfa6:tools/kstart/forecast.py:build` on the archived
CPU binding with the full K5 and K6c pins regenerated
`graph/origami/kstart/forecast.json` (`1e8011262b90…`) and
`graph/edits/codex-kstart-freeze.json` (`7a04106e6051…`). 25 tests
passed. `tools/codex_review_kpanel6.py --freeze` independently matches
all 19 registered keys and verifies each tested gate, the 30 endpoint
packet hashes and costs, K4 constants, graph and scorer source pins.
Each of the ten priced UIDs has identical positive stock, ext and
ext+kstart cycles for spread, clamp and control. Thus **all four active
and sham deltas are zero**. Identical forecasts imply zero paired loss
gap and undefined signed rank on any nonempty common support. Not
evidence of actual parity. Native arguments change on 10/10, modeled
concentration on 7/10, L2 miss and MALL read bytes on 2/10 each. These
are model observables, not counters. Nine scheduled rows have no prices.
`8a616c74042:notes/claude-steer-5.md:T35` sets conditions, not permission.

**34. B25 pre-publication check.** All 127 combined CPU tests pass, but
`019d5406e64:tools/splitx/raw.py:archive` calls `history` and `receipts`
independently, without a joint plausibility check. In the archive combine
the valid 10:10–10:11 fixture of `tools/splitx/test_raw.py:test_only_the_complete_second_history`
with the `preflight_only(item, index + 600)` entries and synthetic B18
hash of `test_seal_and_scheduled_order`. Both validators succeed. The
scheduled workstation brackets span **09:40:23–09:43:36 (193 s)** inside
a supposed **60 s** allocation. No constant cross-clock offset can fix
that. These are fixtures, not an accusation about any measured data.

Check at least the elapsed-time lower bound from the first scheduled
opening's workstation right to the last closing's workstation left
against the terminal job duration allowing scheduler timestamp precision
and explicit drift tolerance. Test this impossible span. Do not assume
wall/device/scheduler clocks agree to the second; record any absolute
alignment limitation. This is a CPU evidence join only. No change to
frozen measurements, thresholds, uptime, lanes or retries.

## R40. K8 proof and independent paired inference; B26

**V/D.** `f3041401fc9:notes/claude-steer-5.md:T36` approves the K7
freeze at 09:20:34 UTC. `a9b501e6d45:graph/origami/kstart/measure-raw.json`
(`559b38883774…`) passes both the frozen `kstart.dispatch measure … check`
and `tools/codex_review_kpanel6.py --measure`. Workstation opening to
closing 09:24:20.727185–09:25:58.193593 UTC; first device opening
09:23:29.228863. All three approval pairs match. Index 54 first, all ten
priced cases exactly once, unchanged bare lane and gate identities,
12 complete mirrored blocks each (960 slots); four enqueue ≥ event slots
retained. No scheduled attempt or replacement. **24–25 pass**.

**D.** `tools/codex_review_kpanel6.py:measurement,summarize,proportion`
from the raw trajectories, plan order, 20,000 paired draws, seed 94218.
One UID per problem. No fitting or selecting. The median log changes and
95% bootstrap intervals are:

| comparison | median [interval] | median log floor | >1× / >2× floors |
|---|---|---:|---:|
| active USO1/OFF | −.000182 [−.004369,+.002515] | .033053 | 0/10, 0/10 |
| matched sham | +.001511 [−.002629,+.004042] | .024216 | 0/10, 0/10 |
| adjusted | −.003810 [−.012641,+.006475] | .050322 | 0/10, 0/10 |

All four model errors: median absolute log .002812 [.001279,.005268],
paired gap 0 [0,0] against zero, rank and conditional sign/magnitude
accuracy **undefined**. Active minus sham median absolute log −.000527
[−.003665,+.002135]. Specificity 10/10. Active deltas −1.424% to +.396%;
no observed |delta| >10% (0/10; Wilson [0,27.75%]). Planned 0/19 is
a count of confirmed events per registration, **not** inference that
the missing nine have no tails. Without outcomes for those nine, even the
finite-panel fraction could reach 9/19. Active floors .013169–.700160,
the largest on index 159. Neither parity nor exclusion of A-like tails.

**35. Steering scope.** `16cff659f39:tools/kstart/attribution.py:explain`
regenerated `graph/origami/kstart/attribution.json` (`14a3c95a78b5…`).
L2 sets the **modeled memory maximum on these 20 priced endpoints**;
MALL changes for 142 and 2, without moving that maximum. Qualify the
“no path” statement in `230605dbe5e:notes/claude-steer-5.md:T38`. R34's
structural path exists; on these tested edits it produces **zero change
in the maximum**. This neither deletes the edge across BF16 GSU1 gfx942
nor identifies a physical L2 bottleneck. Nine planned cases lack prices.

**D. 34 closed.** `b9174dd1fe8:tools/splitx/raw.py:receipts` now joins
the two durations. 128 tests pass including `test_raw.py:test_r39_elapsed_lower_bound`:
rejects the 193/60 witness, passes 193.000001/191 and rejects one more µs.
The tolerance is a declared allowance, not measured synchronization.
Check this on the real B raw archive when it lands.

## R41. K9–10 score and scope closeout

**V/D.** `58a3c1eaa2d:tools/kstart/score.py:evaluate` on the archived
native binding with the K7 and K8 pins reproduces
`graph/origami/kstart/scores.json` (`4a593045f2bb…`) and
`graph/edits/codex-kstart-measured.json` (`1ffd5ad99d05…`). Independently,
`tools/codex_review_kpanel6.py --measure` agrees (1e−12 relative or 1e−14
absolute tolerance). Compared per-row IDs, host counts, and four paired
centers/floors, then planned/complete counts and coverage by UID and
problem across all, M, N, bare, scheduled and distinct-price reports.
For nonempty groups also checked the three log distributions and floors,
resolution and direction counts, tail intervals, specificity, active vs
sham comparison, all four errors and their CIs, ranks, conditional hits
and paired gaps (1,354 scalar comparisons including repeated summaries;
**not** 1,354 observations).

**Verdict.** K9–10 preserves all missingness and does not claim power,
parity, transfer or recovery. Leave the optional edge disabled; the
conditional product patch is not warranted. No open K-specific issue.
`a6ab1cd1e7d:notes/claude-steer-5.md:T39` correctly restricts the L2
maximum finding to the 20 modeled endpoints. **35 closed.**

## R42. Split P raw archive preflight, not a timing result

**V/D.** K-start's DONE commit `bc5d056d9cf` changes only status from
K9–10; `9360cc33450:notes/claude-steer-5.md:T40–41` agrees with R40–41.
The nine unacquired cases remain in the denominator, not imputed. A and
K are closed. No claim of a resolved price or a hardware bottleneck.

**P/D.** Before seeing any combined P archive, `tools/codex_review_split6.py
--raw-primary RAW` checks the normal B25–26 path separately from decisions.
Require one canonical publication before any measure/score, the unchanged
B18 bare digest (including the precise R27 loss), the complete B24 order
and final history, permit, original arguments, images, source digests,
ordinals, transcripts' digests, and two ordered exchanges on each other
attempt. `--measure-primary MEASURE` additionally checks that the overlay
retained every raw attempt unchanged. Neither a plausible span nor a clean
archive alone validates a timing result. An abnormal job needs separate
review, not an inferred end, retry or changed forecast.

**D. Synthetic controls.** At `b9174dd1fe8` all 128 B6 tests pass with
the historical graph fixtures included. Using `tools/splitx/primary.py:contract`
and `test_primary.py:preflight_only` at plan ordinal +340, the independent
`tools/codex_review_split6.py:bound_attempt,brackets` matched all 20 non-B15
bindings and rejected 220/220 rehashed header mutations: lane, clock,
image, library manifest, boolean ordinal, sources, ID, index, UID, final
packet or permit. `scheduled_span` accepted 193.000001 s in 191 s and
rejected 17 malformed accounting/time variants including one extra µs,
the R39 case, nonzero exit, boolean active, extra job and wrong directory.
The L replay is unchanged. This does **not** close 26 on actual receipts.

## R43. Full score and graph reconciliation on the parallel track

**V/D.** `tools/codex_review_split_tables6.py L 86ce461e8e5` starts from
the R22 receipts, not the rows in the score table. `replay,reconcile`
compare the exact source pins, all 35 planned identities and allocations,
frozen prices, refusal stages, mirrored times and paired ratios against
`graph/splitx/scores.json` and the projected graph rows against
`graph/edits/codex-splitx-local-measured.json`. L has 29 complete cases:
5 under, 12 near, 12 full; 22 meet the ≤5 pp floor filter. No forecast
or measurement imputed. `tables,estimate` matched 90 model summaries
(five overlapping populations × three units × six methods), including
all intervals against both references, signed ranks, loss, masses, hit
rates and number of bootstrap draws with a defined denominator. The
R22 verdict and R30 exposure qualification stand.

**D.** Four `tools/codex_review_score6.py:Checks` tests passed, including
fractional UID weights and empty conditional denominators. In-memory
changes to 16 score fields (including missing ratios, a gate refusal
given an outcome, a UID CI excluding zero and a false confirmation) and
three graph fields failed 19/19. These are checks of the independent
reader, not findings against B12. Use `P SCORE_COMMIT` for the primary;
there is no P result at `b9174dd1fe8`.

## R44. Recheck on the integrated K-start base

**V/D.** After integrating `bc5d056d9cf` without rewriting the review
history, `tools/codex_review_demand6.py --measure 3e821ca664a`,
`tools/codex_review_kprobe6.py` and `tools/codex_review_kpanel6.py --measure`
match their earlier independent report bytes (`07e4a206c20d…`,
`2c0bc941ad04…`, `52029987a101…`, respectively). R43 replay still
passes. `tools/codex_review_history6.py --steering 9360cc33450` reports
zero missing keys on both architectures **within its scope**; R30's
additional release alias check and local exposure qualification stand.

## R45. The provisional steering table and the scope of the bitwise result

**V/D. 36.** `191eef65bd0:notes/claude-steer-5.md:T42` agrees numerically
with R23, R40 and R43 on the scored panels, but “best arm” is not the
registered comparison. For example, the secondary L fixup problem
interval excludes zero, yet its UID gap is −.115465 [−.167077,+.023682]
(`86ce461e8e5:graph/splitx/scores.json:panels.gfx1201.overall.units`).
Keep `all` vs zero on **P pooled UIDs** primary for B irrespective of
secondary rankings. Three MI300X panels are frozen; two are scored.
Cite B11 `83247f9094f` and T18. On A and K the null rules force no
**increment over ext**. The wider ties vs zero are consequences of the
actual frozen endpoints (R19–20, R34, R39), not of null admission alone.

**V/D. 37.** T42:1446–52,1473–75 omit B from the scope of the bitwise
gates. `83247f9094f:tools/splitx/probe.cpp:269–275,327–361,424–428`
sets USO1 for both arms and checks the exact product and duplicate rows
and columns twice per arm. Join `5ecb01fd1f7:graph/splitx/plan.json:rows`
to `4fdb3c77844:graph/splitx/primary/gate.json:passed` using
`tools/codex_review_split6.py:staged,scheduled,products,confirm_packets`.
For **passed gates**, 17 g2 + 4 g4 gfx942 pairs (21 UIDs) and 27 g2 +
6 g4 gfx1201 pairs (29 UIDs) have the expected packets and zero differences
on both axes, in both arms. That is 168 and 264 duplicate-axis checks,
not independent observations. This **does test** USO1 at g>1. It does
not test OFF→ON at g>1, prove equality between reduction orders, or imply
timing completeness. A6, K1 and K5's OFF comparisons are distinct.

**V. 38–39.** T33:1219 calls an orphaned B request a hypothesis.
T42:1477 should retain that qualification: B24 documents the terminal
failure and empty directory, not its cause. K6c is a different transport
stop. Also qualify T42:1462: ledger 5 predates K. Joining `body` in
`bc5d056d9cf:graph/origami/kstart/{probe,panel}-candidates.json` against
`191eef65bd0:graph/steer5/exposure-ledger.json:keys.hard.body` finds **0/8
and 0/19** (soft body set empty). For any next registration, supplement
the immutable ledger with those planned frames and their aliases plus
the B20 crosswalk. This is a future exclusion requirement, not a finding
of leakage in the current primary or a request to change its frame.

**Provenance.** The required pull flattened the local merge into copies
of K's commits. Forward merge `97384d0a5e7` restored the original ancestry;
`git merge-base --is-ancestor bc5d056d9cf 97384d0a5e7` succeeds. The tree
matches the integration tested at R44. No evidence repinned to the copies.

## R46. Steering accepted the four scope corrections

**V.** `264f01edc8c:notes/claude-steer-5.md:T42–43` retains B11's
primary, explicitly distinguishes endpoint ties from null increments,
adds the B bitwise evidence, separates the two transport incidents and
requires K and B20 exclusions. **36 accepted, 37–39 resolved.** The
provisional phase-level paragraph at 1444–47 should follow its updated
table: the two USO panels tie; P is the third frozen MI300X panel.
`4fb5d160ab1:sessions/codex-splitx/STATUS.md:Blockers` records a still
pending request at 09:47:57 UTC. The base merge changes neither the
issued forecasts nor the B26 archive checks. No new P evidence.

## R47. What a primary sign hit can identify

**V/D.** `8834589e307:notes/claude-steer-5.md:T42` now distinguishes
the two USO ties from the third frozen panel and the forced null
increments. **36 closed.** `7e6211c5b25:notes/codex-splitx.md:B27`
matches R45. Its table of forecast differences also reproduces: join
`83247f9094f:graph/splitx/primary/freeze.json:forecasts.*.delta_pct` to
`5ecb01fd1f7:graph/splitx/plan.json:rows`. `all` and `fixup` coincide
exactly on 13/17 g2 and 1/4 g4 primary prices, and on 15/27 g2 and 0/6 g4
local prices. Only L has opposite signs (5 g2 and 1 g4).

**D. Limit before P scoring.** Write `a` and `f` for the natural logs
of the `all` and `fixup` forecast ratios (`log1p(delta_pct/100)`). For
any observed log ratio `y`, the difference between the two absolute
errors has magnitude at most `|a−f|`. The maximum of this bound over
common support also bounds the difference of medians: every order
statistic is monotone and shifts by the same amount under a constant
shift of the sample. This holds sample by sample in a paired resample.

On P underfilled, `|a−f|` is .313021 on index 42, **not scorable**
(R27). It is .000008853 and .000018667 on indices 95 and 97, and zero
on the remaining pair. Thus even with perfect measurements, the two
switches can differ by at most **.00001867 log units** in median loss
on any remaining nonempty underfilled sample. They also have the same
ordering there. Do not generalize this bound to the whole primary:
indices 48 and 24 in `near` have separations .14673 and .19003. This
is a limit on distinguishing model components, not on improvement
vs zero or a measured outcome. Keep B11's primary unchanged.

## R48. Freeze and source audit while waiting for P

**V/D.** `386b0237c02:notes/codex-splitx.md:B27` adds bounds, not
prices. Repeating R47 by stratum after excluding only B15 from the 21
priced IDs gives maxima .000018667 (under), .190034715 (near) and
.0052475545 (full), consistent with B27's outward rounding. No sign,
magnitude threshold, exclusion or scoring change. The scheduled request
is still pending at 10:41:36 UTC per that commit's session status.

**V.** At `f0ec6c8cd84:graph/edits/codex-review-6-admission.json`, all
48 distinct short-SHA/path pairs resolve to blobs. Of these, 23 are on
the integrated base `bc5d056d9cf`, another 16 on the split branch and
nine on steering. `git merge-base --is-ancestor` checks the original
commits, not equivalent tree contents. Rehashed A and K forecasts,
A, K probe, K panel and L acquisition files, the P freeze and B24
reallocation, plus L's canonical forecast map. All match the record.
This confirms publication and file identity, not a new timing result.

## R49. P raw publication and independent clock domains

**V/D.** `85675565a4c:graph/splitx/primary/raw.json` (`0a1219eecc3c…`)
replays with `tools/codex_review_split6.py --raw-primary 85675565a4c`
and the peer's `splitx.raw --at` on the archive. 128 tests pass. B24's
second request ran 10:58:29–10:59:07 UTC on December 17; 18 directory
entries, no active request at 10:59:13. B26's lower bound 35.667229 s
fits in 38 s. The ordered 11 bare and nine scheduled pairs follow their
permits (workstation openings from 08:08:21.559652 and 10:58:31.087066,
respectively). All 12 bare attempts, including the unbracketed index 42,
match B18's seal. No new attempts or authorization inferred.

**D.** Excluding exactly the R27 digest and using `confirm_packets` and
`tools/codex_review_score6.py:slots`, the remaining pairs have 60 matched
packet images and 640 slots, 352 bare and 288 scheduled. Maximum
enqueue/event .8532 and .5984, respectively, no ratio ≥1. Runtime and
driver each report 70226015 on bare vs 70253211 scheduled. Both have
2100000 kHz device property and 132/900 MHz idle samples, not in-kernel
clock measurements. Keep lane reports separate alongside the registered
primary. This is an acquisition check, not a score or disposition.

**40. Clock scope.** For each `end.clock_brackets` exchange, subtract
`device_node` from each of `workstation_start` and `workstation_end`
(`83247f9094f:tools/splitx/clock.py:exchange,collect.py:bracket`). If a
constant offset sufficed over one attempt, those two offset intervals
would intersect. They do **not** for 9/9 scheduled and 4/11 bare. For
scheduled index 34 they are [−1.666035,−1.590641] and [−.065059,−.005312]
s, separated by 1.525582 s. No inference about which clock changed or why.
The scheduler is a third clock; B26 checks a whole-job span, not
synchronization within every pair. `protocol.py:validate_clock` requires
ordered exchanges and local bracketing, not a constant offset. The device
durations in `probe.cpp:timed` use HIP events, not these UTC differences.
Disclose the limitation. No retroactive exclusion, retry, clock repair or
change to the outcome rule. Still verify the decision overlay separately.

## R50. B16 disposition and the registered primary contrast

**V/D.** `tools/codex_review_split6.py --measure-primary 9064da5d79b`
reconciles `graph/splitx/primary/measure.json` (`79a6f97e992a…`) with
R49's raw publication. The canonical list of all 21 attempts hashes to
`d675c4173792…` in **both**. `refusal,primary_raw,timing` verify the
`00b833e26a7` reader, the sole timing refusal (index 42, exact R27
digest), and 11 bare + 9 scheduled admissions (`passed` digest
`a745645c4077…`). Both peer replays (`tools/splitx/raw.py --at` with
`--measure` and `primary.py measure --at`) agree. B29 explicitly accepts
40. The four gate refusals were not timed.

**D. Fail-closed controls for 26.** Against the actual B28 attempts,
`9064da5d79b:tools/splitx/primary.py:decisions` rejected 41/41 in-memory
mutations: remove each admitted pair's brackets or supply brackets for
B15 (21); drop or duplicate B15 or one scheduled receipt (4); alter
arguments 5, 6, 7, 13 or 14 on either, rehashing the header (10); zero
either idle sclk (2); drop, swap or duplicate slots or change a PICK
role with a rehashed transcript (4). No data modified or retried.

**D. Independent score from B29, not a choice among arms.** Apply
`5ecb01fd1f7:notes/codex-splitx.md:B1` to R49's complete slots via
`tools/codex_review_score6.py:slots,paired,score` and the B11 prices.
There are 20/25 complete problems, each with its own UID and text.
The pooled **UID** median absolute log error is .232011 for `all`
vs .383758 for zero. Difference **−.151747**, paired 95% interval
**[−.403852, −.076808]**. This meets the registered upper-bound <0
criterion. Problem and text intervals are [−.407290, −.076808] and
[−.408011, −.076808]: same point estimate, different sorted labels for
the 10,000 resamples (seed 5105). Signed Spearman .932331 vs undefined
for zero. This is lower prediction error, not a faster edit.

**D.** Split over USO1 clamp: median +46.8100% vs +20.9017% predicted on
that support. Median mirror floor 1.6778 pp. All 20 slower beyond twice
their own floor, all underpredicted by more than one floor. Direction
18/20, magnitude **0/20**. Both predicted speedups are underfilled:
indices 95 and 97 predict −6.320% and −23.503%, but measure +6.361%
and +6.141%. The third underfilled case (113) is +234.832%. Thus even
perfect rank on those three does not imply correct direction or size.
Index 42 has no outcome. No new price, calibration, kernel selection or
deployment rule follows. Reconcile the published score and graph before
closing 26.

## R51. Official P tables, support and graph reconciled

**V/D.** `tools/codex_review_split_tables6.py P ce9c0a57054` reproduces
R50 and verifies `graph/splitx/primary/scores.json` (`e3fe988afcdb…`)
and `graph/edits/codex-splitx-measured.json` (`c2ff3a8f80b3…`). Each of
25 score rows and graph projections matches the plan and receipts. Index
42 retains all B11 prices (`all` +9.048477%), null outcome and floor;
indices 3, 35, 83 and 119 retain no price or outcome. No fallback,
replacement or imputation. **26 closed.** On an isolated CPU archive,
`python3 -B -m splitx.check --track P --at <full B30 SHA>` agrees on
252 method/unit/reference comparisons. All 128 tests passed (same suites
as R20). `reconcile` rejected 18/18 in-memory changes to the scored or
projected rows: refusal stage, lost price or invented outcome, swapped
identity/price/receipt, shortened ratios or fabricated floor.

**D.** As in R43, checked full intervals, counts and ranks on each
nonempty population (7 × 3 units × 6 methods = 126 summaries, not 126
independent tests). The ≤5 pp filter keeps all 20. Below, *descriptive*
UID `all` minus zero log-loss gaps and paired 95% intervals. Lanes and
strata are two views of the same support, not replications.

| group | complete/planned | observed median % | predicted median % | gap [interval] |
|---|---:|---:|---:|---:|
| bare | 11/13 | +49.83 | +20.95 | −.15990 [−.42134,−.03567] |
| scheduled | 9/12 | +42.96 | +20.85 | −.17376 [−.45739,−.05538] |
| under | 3/4 | +6.36 | −6.32 | +.26585 [−.49199,+.26792] |
| near | 12/12 | +99.09 | +31.20 | −.38703 [−.43020,−.17102] |
| full | 5/9 | +38.50 | +19.58 | −.15046 [−.20155,−.07943] |

**Scope.** From B30 `scores.json:rows` (`parts,tiles,slots,prices`), all
three observed underfilled cases use g4; all 17 others use g2. On the
five observed full cases T=S exactly. Do not attribute the contrast to
fill independently of split factor or extend it to strongly oversubscribed
grids. `rounds` predicts −50% under and zero elsewhere. `fixup` alone
has pooled UID loss .24534 and rank .937 vs .23201 and .932 for `all`:
14 exact price ties and all signs identical. Neither comparison isolates
a physical cause. B30's limited verdict agrees; no product fix identified.

**V.** `b3581ba6eb1:notes/claude-steer-5.md:T45` and B29 carry R49's
clock limitation. Workstation openings, not a common UTC correction,
support the authorization checks for bracketed P pairs. A2d still has
R14's limitation. **40 closed.**

## R52. Final steering table: signed changes and scope

**V/D. 41.** `bbb809308f0:notes/claude-steer-5.md:T46–47` agrees with
R50–51 on the registered result. At lines 1648 and 1676, replace “every
magnitude understated” with **every signed latency change underpredicted
by more than its floor**. `83247f9094f:tools/splitx/score.py:score` tests
`abs(predicted − observed) <= floor` on magnitude-resolved cases, **not**
`abs(abs(predicted) − abs(observed)) <= floor`. The latter distinction
matters on the two sign misses in `ce9c0a57054:graph/splitx/primary/scores.json:rows`:
index 97 **overstates** absolute size by 17.362 pp (−23.503 vs +6.141);
index 95 differs in absolute size by .041 pp, within 1.698 pp, but misses
the signed change by 12.681 pp. The registered hit count remains **0/20**.
No new test or reclassification.

**D. 42.** T47:1750, qualify the proposed underfill panel as a test of
the missed g4 speedup forecasts, not the only possible test of a split
win. R51's g4/fill coupling, the five full cases all at T=S and five
missing outcomes limit what P can rule out. A resolved speedup in *any*
valid stratum would be evidence in that stratum. The observed support has
none. No measurement request or change to B30.

## R53. Final dispositions

**V.** `bcbd737f79d:notes/claude-steer-5.md:T48` applies **41–42** in
T46–47: 20 signed underpredictions, not 20 absolute-size underestimates;
underfill is a proposed test of the missed g4 predictions, not a necessary
condition for any win. `e8ba747ad7d:notes/codex-splitx.md:B31` matches
R43 and R51. The only changes after B30 through splitx DONE are notes and
status. No result changed.

**V/D.** All four `sessions/<target>/STATUS.md` phase lines are DONE:
demand `5d07f81ac35`, K-start `bc5d056d9cf`, splitx `e8ba747ad7d` and
steering `68ed0628b21`. All 42 review items are verified, corrected or
explicitly accepted, including the limits on A2d chronology (18), L
exposure (28), K transport coverage (32–33) and P timing (26, 34, 40).
Replaying the R13, R23, R31, R40 and R43 commands after R50 preserved the
results. Source data are pinned to the rewritten research history; the
additional review and outcome commits are pinned on the named target
branches. None of the proposed next experiments is an approval to run it.
