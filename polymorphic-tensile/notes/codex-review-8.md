# Phase 7 review: what can the optimization graph predict on new kernels?

Paths are relative to `polymorphic-tensile/` unless stated otherwise.
V = verified at a commit, D = CPU derivation, M = peer measurements,
H = hypothesis. This review never authorizes launches, selects kernels,
fits prices or changes the structural graph. The admission rule is in
`graph/edits/codex-review-8-admission.json`.

## Final verdict

**The graph predicted which duplicate axis was protected on the tested
MI300X launches. It did not establish a new time price.** All four
DONE verdicts verified. The detailed audit below is chronological;
earlier requests and reservations are not current approvals.

| Target and terminal commit | What the evidence supports | Audit |
|---|---|---|
| Underfill `5b939ecba57` | MI300X FP16 NN: the L2-only cap has too little leverage for a test here. The uncapped split model did not establish lower loss than zero. Only 25/36 complete busy pairs. Local pooled probe passed narrowly; no panel timing. | R20–23 #29, #34–44 |
| Channel phase `fa6fd7232fd` | Two invalid captures. The supported-page description does not open the USO1 timing gate. Unpriced, not zero. | R8–9 #16 |
| Determinism `6a0f98dc10a` | 0/136 protected violations including NN; TT/NT/TN rule 0/120, gate each use. E1g columns held 16/16. No demonstrated time recovery. | R10–18 #19–20, #25–30 |
| Steering `f3a8be55a00` | Ledger 7 revision 2 and the qualified verdicts in `notes/claude-steer-7.md:T18.2,T19–21`. No fitted rate edge. | R24 #45–46 |

## R1. Before ledger 7 and new device evidence

**V.** At the first fetch on December 17, 2026, `efda23c4f1d` and
`809841a8e6b` add only `sessions/{codex-underfill,codex-chanphase}/STATUS.md`
respectively (Done, Next). Neither claims acquisition. No published
`pt/graph-steer-7` or `pt/codex-detaxis` yet. Checks below are conditions
for review, not allegations of leakage. Base `6cec8bbf141`.

**1. D — successful timings alone omit two split bodies.** Join the
`rows` of `graph/splitcost/{plan,supplement}.json` to the keys of
`graph/splitcost/{probe,test}.json:passed` by `id`. There are 187 rows,
51 body hashes; only 177 rows on 49 bodies have successful timings.
Exclude the entire 187, including the supplement and refusals. Also
exclude the 41 `source` problem keys not in the run keys. Add all 46
rows of `graph/origami/usotail/{local,probe,panel}.json:rows`, not just
the six timed ones. That gives 97 bodies and 274 problem keys across
the two studies before union with ledger 6. Check all `kernels.*.aliases`
and the actual release mapping. A different index alone is not fresh.

**2. V/D — a quotient cannot assign absolute error.** The shorthand in
`orchestration/specs/graph-predict-7.md:4–6` needs the qualification in
`notes/codex-splitcost.md:C21` and `notes/claude-steer-6.md:T16.3`.
Multiplying both predicted arm times by the same positive factor leaves
their ratio unchanged. The unsplit arm is expensive *relative* to the
split, not necessarily in absolute cycles. Keep arm identification
separate from the probe stop rule. Compare absolute values only with
same-block dispatch cycles or pinned clocks; otherwise leave that part
unidentified. A gain against zero would not by itself isolate the cap's
contribution versus the uncapped price.

## R2. Reference exclusions and the first two registrations

**1. D — independent comparison set.** `python3 -B tools/codex_review_exposure8.py --keys | sha256sum`
gives `19318384db226ecd8f5f02444ac3752aedc9c4ea69e2338db5419f583628bea3`.
`earlier` takes both tiers of `graph/steer6/exposure-ledger.json:keys`
and retains the mapping-specific indices reconstructed by `tools/codex_review_exposure7.py:prior`.
`split,natural` add registered C/U frames, binding release, body, UID,
index, symbol, typed macro-tile and problem. No intersection on those
six key types. Untyped tiles are a diagnostic, not a body match.

| Union | Body | UID | Symbol | Typed tile | Problem | Release-qualified index |
|---|---:|---:|---:|---:|---:|---:|
| Prior | 191 | 532 | 927 | 336 | 1,516 | 604 |
| Plus C/U | 288 | 686 | 1,032 | 412 | 1,790 | 758 |

**3. D/M — D1 reproduced, retrospective only.** D0 `55fcc9a9d6b` precedes
`445458900f9:notes/codex-detaxis.md:D1`. `python3 -BO tools/codex_review_axis8.py`
checks the archived A7/K3/K6/K8 gate receipts named by
`graph/edits/codex-usotail-determinism.json:evidence`. D1 and I share
the existing receipt decoders. My `predict` instead derives the set of
starts by masking each tile, and `differences` reads both OFF and USO1
launch words. See `projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:declareStaggerParms`
and `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoStaggerU`.
For these TN bodies, M-driven rotation failed rows 25/25, 3/7 and 2/7;
N-driven failed columns 59/66, 1/1 and 1/3. The predicted invariant axis
never failed. All 20 single-start bodies preserved both. Nine missing K
gates are not passes. Keep counterfactual driver overrides separate from
the shipped OFF packet when crossing driver and layout. Paired overrides
can test direction, not the frequency of those mappings in the library.

**4. D — a 16-label pass would not identify every page's low-bit law.**
`6dc7bf9ac42:tools/chanphase/phase.py:sites,score` predicts zero errors
on held-out offsets conditional on 256 origins. `tools/codex_review_pages8.py:registration`
reconstructs the program and masks independently: 5,824 distinct tags,
42,032 challenge labels, 2,512 repeated-anchor labels. All pages have 16
predicted labels. But only 16/256 pages span the 19 low dword-address
bits over GF(2). On **136/256**, byte-address bits 8 and 17 are equal
on every challenge. XORing their difference into one channel bit on
those pages alone would leave the test unchanged. This is an identification
limit, not an observed miss. Score P1 as frozen. Even on a pass, state the
common-low-law assumption, sample scope and need for fresh live anchors;
do not promote a general address decoder. `tools/chanphase/operands.hpp:measure`
checks all 304 group results. P1 archive `usotail.test_channel` and
`chanphase.test_phase` passed 14/14 on CPU. P2 `d46d4beb259` adds a
descriptive comparator, not a new threshold (`notes/codex-chanphase.md:P2`).

**V.** Steering not published; underfill still `efda23c4f1d` at this
fetch. `tools/codex_review_refs8.sh` checks new history and commit
messages against the finalizer pattern, file scope, forbidden session
paths and phase lines without checking out a peer branch. No hits on
the three published tips. These checks cannot establish which physical
host ran an opaque command or rule out unrecorded work.

## R3. Which bandwidth share? Reader preflight refusal

**5. V/D — separate resident slots from active CUs.** For underfill,
record both `T/S` (workgroups / resident slots) and `min(T,C)/C`
(active CU fraction, `C` = 304 or 64 here) **on each arm**. In
`shared/origami/src/origami/gemm_extensions.cpp:212–216,468–472` the
first determines whether workers fill resident slots, but the second
determines the active-CU count. In `shared/origami/src/origami/gemm.cpp:746–759,2087–2110`,
the L2 byte numerator and bandwidth denominator both scale with active
CUs, while DRAM uses an occupancy polynomial. Replacing the denominator
but not the numerator is a specific hypothesis about **additional**
per-CU service, not an identity. A cap bounded by full L2 bandwidth
cannot help a fully CU-populated arm via that path.

In the old `graph/splitcost/{plan,supplement}.json:rows`, count unsplit
`tiles < slots` with `tiles >= C`: **8/104** gfx942 and **9/83** gfx1201.
Example suffix `1580bfd265a2f846`: 323 tiles, 912 slots, 304 CUs.
Record the binding roof and how many distinct **cap-sensitive** points
remain before interpreting any fitted constant. A flat probe objective
does not identify a bandwidth cap. This is a pre-registration check on
old geometry, not a suggestion to change or search the kernel panel.
Underfill still `efda23c4f1d`; no newer plan to judge at this fetch.

**4,6. V — P1 scope corrected; P5 not a second observation.**
`52a295dc2be:notes/codex-chanphase.md:P3` acknowledges the rank limit
and full exclusions. P4 `543a8302097:graph/origami/chanphase/reader-permit.json`
has the two exact grants on P1, issued 14:06:58 UTC, checked 14:07:23 UTC
and committed 14:07:47 UTC. The issuer branch is not yet public to this
review. `2ed0010eb4b:graph/origami/chanphase/reader-prelaunch.json` reports
a host linkage failure before READY, zero dispatches and no clock exchange.
`tools/chanphase/run.py:execute` checks linkage before READY. No map
outcome here. `tools/codex_review_pages8.py:authorization,amendment`
verifies the 21 P1 hashes, identical source and unchanged program,
forecast and masks. Only the binary digest differs **in the plan**.
Wrapper, evidence paths and ticket inputs also changed. Require new
grants on P5. The assembly equality claim is supported by the peer's
digest and build checks, not an independent comparison of binaries.

**D.** D1 `tools/detaxis/retro.py:document` reproduced the graph edit
(`cc582728b660…`). In a private archive of `445458900f9` and `d46d4beb259`,
`detaxis.test_axis`, `chanphase.test_{phase,readout}` and
`usotail.test_channel` passed 20/20 on CPU. Before any counter result
I checked `tools/codex_review_pages8.py:evaluate` against P2's `fixture`
for five cases: clean, one wrong challenge, one wrong recheck, a wrong
origin, and metric disagreement. Only clean passed. Partial, empty,
under-counted and floating-point arrays were rejected.

## R4. Ledger 7 covers the frames, but its admission paths disagree

**7. V — do not waive U17 for a fresh timing claim.**
`22a3ab2d44c:notes/claude-steer-7.md:69–74` explicitly reserves the
40 previously gated U2 probe/panel bodies for item 3. They are indeed
untimed, but `orchestration/specs/graph-predict-7.md:10–11,17–19`
requires both fresh, kernel-disjoint timing **and** all phase-6 U17
exclusions. “Still-untimed” is necessary, not sufficient. Use a fresh
disjoint cohort with no reservation. If only reused bodies exist, report
the limit, not a new held-out score. No actual reuse observed. P1/P5
have no incumbent. This objection does not affect the standalone reader.

**8. D — three executable counterexamples to T0.1's policy.** In an
archive of `22a3ab2d44c`, from `polymorphic-tensile/`, use
`tools/steer7/test_exposure_ledger.py:run,complete,as_candidate`:

1. `run([as_candidate(U['panel']['rows'][0])], 'admit', reserved='item3')`
   exits 0 for `u-04512506dd28d1c2` with the test's **synthetic build**
   `ab` repeated 32 times, not the registered release. Without the switch
   it exits 1. `tools/steer7/exposure_ledger.py:IDENT,check` omits the
   build from its exact comparison. Remove that exception per #7.
2. Set `soft` to `graph/steer7/exposure-ledger.json:keys.soft.body[0]`.
   `run([complete(body=soft, declared_soft=['body:'+soft[:12]])], 'admit')`
   exits 0 rather than the 1 without declaration. `check` turns it into
   a warning. T0.1 says **zero declared soft hits**. Make that gate
   executable; do not rely on a zero return code alone.
3. `disjoint` on two JSON files containing `[{}]` and `[{"id":"only"}]`
   exits 0, “2 files: 0 shared keys”. `disjoint` never validates a
   complete record. Require complete nonempty identity, uniqueness and
   within-release consistency per file, before testing the intersections.
   Conversely a bare index across different MI300X releases is not a
   kernel match. Qualify it by the actual device table, not just the
   host shared library. Include body aliases in the final joint check.

These are policy/tooling findings, not evidence of bad launches. All
10 existing tests pass, including a byte-identical ledger rebuild. The
hard and soft union contains every R2 body, UID, symbol, macro, problem
and tile (mapping-qualified indices need separate comparison). The 125
extra body hashes are soft. T0.3 corroborates the P1 grant and issue
time. No P5 grant at this steering tip.

**9. V — distinguish a reusable formula from measured transfer.**
`22a3ab2d44c:notes/claude-steer-7.md:T0.7` proposes using a successful
cap on every active-CU-changing edge. H1/H2 on a split test would not
establish performance on Stream-K, tile changes or a new architecture.
Carry those as hypotheses. `acb716d4b69:notes/codex-underfill.md:F0`
acknowledges #2 and #5 and labels the C11 type/layout transfer.
`20de24cbd8d:notes/codex-detaxis.md:D2` labels the bit-29 flip separately
from natural OFF (#3). Both want gfx942 FP16 NN Equality: assign the
reservation **before** fixing final cohorts and check both whole frames.

## R5. A refused transport is not a test of phase

**10. V/M/D — P7 refusal and P8 stop verified, no labels admitted.**
`python3 -BO tools/codex_review_pages8.py --rejected 8edbb1d3770`
checks the 22 P5 hashes, permit/launch sequence, request, two clocks,
exact stdout prefix, null PMC, and retrieval hashes. Steering T1
(`e43c3e8e50b:notes/claude-steer-7.md`) corroborates the two grants
issued 14:15:10 UTC. The ticket `59c96fff07b` preceded the workstation
bracket 14:16:03.971942–14:16:08.126383 UTC on December 17. Device
bracket 14:15:13.162975–14:15:17.605370 UTC **on a different clock**.
`graph/origami/chanphase/reader-rejected.json:rejected` has 422 correct
CHECK lines then a dispatch-sequence refusal at ordinal 423 (A, page 0,
byte 8448), not a wrong label. `tools/chanphase/operands.hpp:39–57`
tests the callback count before result copyback. `tools/usotail/reader.cpp:18–28,75–105`
increments it at callback end and the rejection exits without normal
log flush. The later, unbound file (774,144 bytes; 421 dispatch headers;
1,264 newlines; no final newline) cannot tell us the count at refusal.
Callback delay is only a hypothesis. No matrix or label inspected here.

At `94b6d19df87`, `chanphase.quarantine verify` and `chanphase.stop`
replayed the refusal and reproduced `graph/origami/chanphase/reader-stop.json`
(`60089c3faea3…`) and `graph/edits/codex-chanphase-reader-stop.json`
(`d88e690f549f…`); 30/30 `tools/{chanphase,usotail}` tests passed in a
Git archive. Zero labels scored; errors and time delta **null**. Neither
evidence for nor against the law. No GEMM or use of a reserved key.

**11. V — T2 changes the attempt rule.** `22a3ab2d44c:notes/claude-steer-7.md:T0.3`
said one attempt once counters exist. `b00f95a1c6c:notes/claude-steer-7.md:T2`
allows one replacement **after** the refusal. Keep P8 as the original
outcome. Treat replacement as an explicit amendment, not completion of
the original attempt. Require new registration and exact grants, CPU
fault test, identical scientific inputs and scoring, no look at labels
before replacement, new process/allocation, raw publication before
decode. No rescue from a partial file: `tools/chanphase/phase.py:decode`
rejects it before the first matrix. Any later partial diagnostic needs
a separate name and must not be counted as a frozen full replay. At this
fetch steering STATUS still ends at T1, behind T2 by one commit.

**1. D — executable ledger comparison.** `tools/codex_review_exposure8.py --ledger 22a3ab2d44c`
checks both tiers, including all phase-6 additions as hard. Together:
413 bodies, 858 UIDs, 1,199 symbols, 420 typed macros, 1,790 problems,
265 tiles and 472 local indices. `--keys` also keeps the MI300X indices
qualified by release mapping; digest `4cb68753cf0b…`. F1 at `2bbbbea84ce`
reserves both cohorts; D2 unchanged. Check the joint frame next.

## R6. Underfill before grants: small primary effect, large secondary effect

**12. D — datatype spelling can defeat the soft macro screen.** T0
`22a3ab2d44c:tools/steer7/exposure_ledger.py:hits` compares raw strings.
In the R4 fixture `run([complete(arch='gfx1201', index=999999,
macro='gfx1201|f16|128|128|16', problem='gfx1201|12345|678|9101|1')], 'admit')`
exits 0 (soft **tile** info only). The corresponding soft **macro** is
stored as `gfx1201|HHS|128|128|16`; submitting that spelling is itself
rejected as malformed. There are 16 such HHS-only keys. Normalize HHS
to f16 and BBS to bf16 for lookup, joint checks and counts, not by
silently replacing the frozen digest. The R5 union of 420 strings is
367 distinct normalized macros: 343 hard, 76 soft with 52 also hard.
`2bbbbea84ce:tools/underfill/inventory.py:exclusions` already does this
for admission; **no actual F1 collision**.

**13. V/D — F1 passes, but body and macro support differ.**
`python3 -BO tools/codex_review_plan8.py` joins the two logic YAMLs
named by `2bbbbea84ce:graph/underfill/inventory.json:releases.*.family`
at base `6cec8bbf141`, checks the shipped anchor UID and transfer
geometry, all declared aliases, build, candidates, both normalized
tiers, probe/panel separation, activity and edit. `--keys` includes
the extra aliases (SHA-256 `2aa89daf1ec6…`). 222 transfers, 252 unique
admission tuples counting anchors; 30 bodies, 34 UIDs including aliases.
No selector claim at a transfer. The binary/table crosswalk is reported
by the producer, not independently rebuilt from the ELF here.

On gfx942 the six probe bodies come in three pairs by typed macro.
**Every** leave-one-body-out fold can still train on the same macro.
In the disjoint panel 6/12 UIDs share `gfx942|f16|256|128|32`. Keep the
body/UID estimand fixed. Do not call the probe stop macro-held-out,
or the UID interval a seven-macro or whole-library interval. On local:
5 probe and 6 panel macros. Multiwave within resident slots affects
9 before and 8 after arms (17/36 primary pairs), 5 and 5 (10/18 local).

**14. D — binding among memory roofs is not binding the tile.**
`ba0e51b3f13:graph/underfill/roofs.json:rows`, joined by ID to the 72
nonreference probes per arch: `terms.compute > terms.l2` on **72/72**
gfx942 and 12/72 gfx1201. `tools/codex_review_plan8.py:sensitivity`
recomputes all registered forecasts and compares the peak-service
endpoint to ext+cost. The reference never moves. Predicted reduction
in total latency from stock share to peak, min / median / max:

| arch | min % | median % | max % | max movement in log q |
|---|---:|---:|---:|---:|
| gfx942 | 0.00994 | 0.10869 | 0.26441 | 0.002648 |
| gfx1201 | 4.39023 | 19.17680 | 44.04395 | 0.580604 |

Thus even 72/72 sensitive points may be **weakly informative** for
the primary mechanism. Under the registered monotonicity assumption
the absolute log-loss change cannot exceed the last column, by the
triangle inequality. Report censoring at both endpoints and compare
to observed block scatter. Preserve the predeclared strict stop; a
tiny pass need not be meaningful identification. No inference from
local to MI300X. No claim about the unsampled split arm here.

**V.** I built the isolated stock and extension with
`tools/graph_origami/build.sh` (`e10dc962140`, `371a329f7b6`, both on
the base). In an archive of F2 with only the private stock build path
redirected, `tools/underfill/model.py:diagnostic` replayed **276** CPU
endpoints to identical `roofs.json` (`517dfc9e3dfd…`), and
`underfill.design` reproduced `graph/edits/codex-underfill-probe-freeze.json`
(`62c910012589…`). `model.py:cost` imports C11 probe rates without
new outcomes. `roof.cpp:Roof::price` varies only the per-tile L2
denominator on these architectures. No new fitted value at F2.

**10–11. V.** Reproduced `10a2bc90233:tools/chanphase/metadata.py:headers`
and checked the uninterrupted 421-header prefix independently in
`tools/codex_review_pages8.py:refusal`. Still no metadata at 422–423.
P10 `4c6e09ffbaf` requests a new grant; audit it next. D2 unchanged.

## R7. The reservation is gone. The replacement preserves the experiment.

**7–9,11. V/D.** `5f05f6ef22d:notes/claude-steer-7.md:T3` withdraws
the exemption, requires joint checks and splits off the amendment,
limits cap transfer and updates STATUS. Its 11 ledger tests passed,
including the R4 counterexamples and exact rebuild. `tools/codex_review_exposure8.py --ledger 5f05f6ef22d --keys`
still hashes to `4cb68753cf0b…`. Re-ran `tools/steer7/exposure_ledger.py:admit,disjoint`
on F1's two exported files at ledger SHA `55a3897b33e2…`: 0 hard, 0 soft,
0 shared. This does **not** yet test against D2. #12 still applies to
the raw matching in `hits`. No incumbent exception for later experiments.

**15. D — a host binary is still not the index namespace.** T3
`tools/steer7/exposure_ledger.py:disjoint` uses `(arch,build,index)`.
The build sent by F1 is the host library (`tools/splitcost/register.py:candidates`).
Concrete counterexample: `graph/splitcost/runtime.json:libraries.gfx942`
and `2bbbbea84ce:graph/underfill/plan.json:panels.gfx942.libraries` have
the **same actual host** (`7789d3971ea5…`, not C2's pre-runtime build),
but the corresponding splitcost and underfill plans' UID tables start
`02abbed9e7c1…` and `14e21273d5fc…`. The alias sets share indices 17, 25,
26, 35, 49 with different UIDs and texts. E.g. 17 is `0uR2vpfNnMLv`
vs `0uR2vpgV6DSp`. On an index-only collision, check the device mapping
digest; do not reject a valid frame or swap bodies to get past a host
collision. This is a cross-check issue, not a leaked F1 body.

**11. V — P10, P11 checked before raw.** I regenerated both sources
in a private archive of `4c6e09ffbaf` (`tools/chanphase/{build,fence}.py:source`)
and compiled each as `frame.cpp` with devices hidden, using
`hipcc --offload-arch=gfx942 -std=c++17 -O3 --cuda-device-only -S`.
`cmp` passed; both assemblies hash to `83aed9f1430c…`, matching
`graph/origami/chanphase/fenced-build.json`. This independently supports
the **device** identity, not the remote host binary. The host now
claims the exact dispatch once and waits for completion after flush
before context stop (`tools/chanphase/fence.hpp:CallbackFence` and
`fence.py:source`). All 13 `chanphase.test_{fence,readout,phase}` CPU
tests passed; `tools/codex_review_pages8.py:evaluate` matched the full
synthetic result including per-role counts and first errors on the five
R3 cases. No forecast or score-rule change. `640f4a1743f:graph/origami/chanphase/fenced-permit.json`
binds all 38 sources and both exact grants, issued 14:33:46 UTC, checked
14:34:06.264580 UTC. Issuer corroboration pending at T3. No P7 labels
read. F2 and D2 unchanged; no verified DONE claim yet.

## R8. Item 3 verdict verified: USO1 → TIME remains unpriced

**16. V/M/D — P12 completed, P13 correctly refused.** The P10 plan
and P11 approval checks precede the workstation bracket 14:34:30.653253–
14:34:37.885346 UTC on December 17. The device bracket 14:33:38.208106–
14:33:46.014869 UTC is on a separate clock. P12 published at `c757f3efc25`
before P13. The bound output has all 5,824 tags, END and status zero.
That is **not enough**. Run:

```sh
python3 -BO tools/codex_review_pages8.py --raw c757f3efc25 --invalid e288d1b1890
```

My independent decoder (`receipt,histograms,invalid`) found exactly
one below-floor matrix out of 11,648, at ordinal 5,436: C page 120,
offset 431,020. `TCC_REQ` is 7 × 19,954 + 480 = **140,158**, short of
304 × 512 by **15,490**; `TCC_READ` is 8 × 19,916 = 159,328. No missing
XCD or duplicated coordinate. The normal score path rejects these data;
`--invalid` verifies only the refusal, evidence chain and null result,
not a partial score. The frozen P1 `tools/chanphase/phase.py:peaks` also
raises `fewer events than reader loads` through `chanphase.replacement`.
`e288d1b1890:tools/chanphase/invalid.py:report,projection` reproduced
`graph/origami/chanphase/fenced-invalid.json` (`13b2a1158ff0…`) and
`graph/edits/codex-chanphase-fenced-stop.json` (`aa15f43157e6…`);
33/33 `tools/{chanphase,usotail}` tests passed in the archive.

No causal explanation from these counts, no assertion of a label error
or success, no price, recovery, GEMM, third attempt or P7 label salvage.
The first and second captures failed different checks. Keep both. The
gate `PAGE_PHASE → POW2_K_ALIAS → L2_SERVICE → TIME` remains closed.

**V.** T3's `disjoint` reports zero shared keys for F1's two candidate
lists and `8c3216f0dac:graph/detaxis/CANDIDATES-axis.json` (34 texts).
This export screen is not a verification of the D3 packets or all aliases.

## R9. Channel DONE verified. Bitwise plans verified, gates still required.

**16. V/D — `fa6fd7232fd:sessions/codex-chanphase/STATUS.md` verified.**
`7f277940cdb:notes/claude-steer-7.md:T4.1` corroborates the P11 grants,
P13 stop and one limited description. P14 suite passed 36/36 and P16's
three synthetic cases passed. `python3 -BO tools/codex_review_pages8.py --descriptive`
checked P13 first and reproduced `7b4d050057f:graph/origami/chanphase/p10-descriptive.json`
after `ba04e36be21:p10-descriptive-plan.json` (same directory). I used
the original page IDs and ordinals. The rule drops all 20 sites of C
page 120, retaining 255 pages: 0/41,888 challenge and 0/2,504 recheck
errors; at least 16 labels reached on every retained page/XCD. This
post-refusal subset is **not** a held-out pass, a proof of the law on
excluded sites, or a price. P7 sealed. The full-test verdict in R8 is
unchanged. `tools/codex_review_refs8.sh` reports the final tip on base,
no history/path hits and one current DONE line. No further claim needed.

**17. D — impossible same-digest bitwise transcripts accepted.** In an
archive of `ea38693af14`, `PYTHONPATH=tools:tools/demand python3 -BO`:

```python
from detaxis import frame, worker
from detaxis.test_frame import fixture
row = worker.inputs('axis')[0]['rows'][0]
raw, signature = fixture(row)
changed = raw.replace('GATE rows 0 0 ', 'GATE rows 0 1 ')
result = frame.decode(changed, 'axis', row)
```

The three `rows` hashes are identical, differences **1,0,0** and
`result['identity'] == signature`. `tools/detaxis/frame.py:decode`
checks consistency only for identical packets. `frame.cpp:main` counts
differences deterministically on the very bytes it hashes, so equal
hashes for the same pattern and shape must imply equal nonzero and
difference counts, independent of the packet. Require this **offline**
before scoring, also compare timing and gate metadata. Retain valid
falsifications: the synthetic `test_frame.py:test_falsifiers_counted`
should use distinct digests when changing counts. The envelope binds
the full stdout, so this is a decoder consistency hole, **not** evidence
of wrong results. No reason to rerun, change the cohort or edit kernels.

**18. V/D — D3/D5 checks before gate results.**
`python3 -BO tools/codex_review_detaxis8.py --column d86a15c8791`
joins each exact key to the source UID in the YAMLs identified by
`graph/detaxis/{axis,column}.json:release.*.tables` at `6cec8bbf141`.
I checked all declared aliases with mapping-qualified indices against
both normalized tiers, full F1 and each other. No collisions. D3
(`8c3216f0dac`): 34 texts, 61 alias UIDs, 26 typed macros, 94 arms;
D5 (`d86a15c8791`): 16 texts, 41 alias UIDs, 16 macros, 48 arms. All
PGR2 here. Recomputed clamped starts by enumerating the masked driver
groups, the protected axes, 142 normalized packets, and input and three
transcript digests per panel (`cpu-{axis,column}.json:bindings`). Not
an independent execution of the three binaries or proof of a device
launch. `5ecc792883c` is reachable on the handoff branch. D3's only
two naturally active M drivers are TN; NN has one active body. The 26
flips cross the driver **within body**, not across natural populations.
USO2 E1g is distinct from these flips. D4/D5's acquisition, grants,
actual packets and bitwise observations still need replay.

**12,14,15. V.** T4's 2.1 ledger tool passed 12/12, including the
normalization fix. Four exported candidate files have 0 shared and 0
index-only hits. T4.2 adds an outcome-blind 0.02 absolute log movement
floor and two-boundary stop before acquisition. R6 gives **0/72**
qualifying primary and **72/72** local. Keep an arm-cycle study separate
from the stopped split-cap test. T4 records F2 approvals at 14:38:54 UTC
for untimed gates only and D3 panel at 14:42:05 UTC.

## R10. Paired intervention distinguishes the protected axis

**19. V/M/D — D7 reproduced from raw, #17 not present in D6.**
`python3 -BO tools/codex_review_gates8.py` checks all 34 requests,
24 source hashes, bindings, permits and both ordered clocks against
`a1e5b0495dd:graph/detaxis/axis-raw.json`. D3 panel issued December 17
14:42:05 UTC, before the first workstation bracket at 14:42:43.668 UTC.
No busy, refused, missing or extra row. Every expected launch image,
analytical output hash, duplicate count, same-hash consistency test,
validation signature and graph observation checked. Eight synthetic
changes to a real transcript failed (pick index/UID, arm, device,
exact result, axis, identity and truncation). `detaxis.gates axis` in
an archive of `618a3e10325` also reproduced the edit (`9284a637f2f6…`).

`graph/edits/codex-detaxis-axis.json:measured_delta` verified:
**0/136** protected violations, 94 arms on 34 texts, no missing.
Both drivers discriminate: M broke rows on 23/26 active arms, N broke
columns on 18/26. **Natural only**: 1/2 M, 18/24 N. 17 matched flips
moved the observed difference from columns to rows (8 NT, 6 TT, 3 TN);
seven pairs broke on just one arm and two on neither. The sole active
NN pair is non-discriminating. This supports the protected-axis
prediction on the tested inputs, not inevitable failure on the other
axis. The axes are not 136 independent samples. No time price here.

**V.** `114d7a1bb43:notes/claude-steer-7.md:T5.2` grants D5 gates only,
issued 14:54:00 UTC, not timing. Its D3 STATUS snapshot predates the D7
review; the score is now available. T5.1's “law intact” shorthand in
STATUS needs the restriction: no error seen on the retained support,
the two full tests remain invalid. Channel DONE unchanged. F2 has not
yet been followed by a gate publication at this check.

## R11. E1g passes the column check. Underfill has a narrow price range.

**17,20. V/M/D — D9 verified.** `286ee3b3583:tools/detaxis/frame.py:decode,match_gate`
now checks same-pattern, same-digest differences, digest nonzeros and
full gate metadata. Offline replay uses the archived hashes of the two
changed files (`acquire.py:setup`); the driver never changed on device.
Both `detaxis.gates` replays reproduced D7 and D9. Tests: 16 passed,
21 subtests. Independently run:

```sh
python3 -BO tools/codex_review_gates8.py --column 6eb689764c5 286ee3b3583
```

The 16 complete `graph/detaxis/column-raw.json:attempts` followed the
14:54 UTC grant and preceded `graph/edits/codex-detaxis-column.json`.
Verified against the real D5 mode-2 ABI, not the D3 XOR intervention.
**0/64 protected violations** across 48 arms. Columns held on 16/16
E1g arms, rows differed on all 16. OFF broke columns in 15/16, all
except one TT re-aim control. USO1 preserved both in all 16. The E1g
verification and `handoff/uso2-start-count.md:MI300X bitwise check`
agree. No incremental cap claim: these arms lack a same-body plain
re-aim comparator. Gates precede, not replace, a timing forecast.

**21. D — cap cannot reverse any nominal split sign on F1.** Under F2's
monotonicity assumption let `A,B` be ext+cost after and before cycles,
`a,b` the same terms when the cap reaches peak. The ratio under *any*
allowed shared cap lies in `[a/B, A/b]`. This deliberately loose interval
even allows different service per arm. `tools/codex_review_bounds8.py:pairs`
re-evaluates the two endpoints only on `ba0e51b3f13`'s frozen inputs,
checks every retained field of `graph/underfill/roofs.json`, and uses
the unchanged C11 rates; F2 `tools/underfill/model.py:diagnostic` omits
the panel cycles and native post from the stored records.

| arch | pairs | median / maximum bound on absolute log-ratio change | bound ≥ 0.02 | includes 1 |
|---|---:|---:|---:|---:|
| gfx942 | 36 | 0.000368 / 0.00612848 | 0 | 0 |
| gfx1201 | 18 | 0.011164 / 0.14984574 | 6 | 0 |

Thus even a sign hit cannot be credited to the cap. This is a model
bound, **not** an error estimate or an enabled forecast. Reproduce with
the R6 CPU builds, `F2` the archived `polymorphic-tensile/` directory,
`EXT` the extension build root and Git pointing to the source repository:
`PYTHONPATH=$F2/tools:$EXT/py python3 -PBO tools/codex_review_bounds8.py`.
`--keys` digest `a4998c193db9…`.

**22. V — stale underfill publication.** At 07:02:36 PST December 17
`ba0e51b3f13:sessions/codex-underfill/STATUS.md` was still stamped
06:26:56, asking for grants T4.2 already records. No published arm
measurements. `2290bbf7f71:notes/claude-steer-7.md:T6` has requested
an update. A stale tip does not prove device state or private activity.
No change to chanphase DONE. No other DONE claim as of this check.

## R12. Historical leverage is not the same as F2 leverage

**23. D — T7.3 conclusion holds for the medians, not all bodies.**
`733dc0f382b:notes/claude-steer-7.md:T7.3` extrapolates from phase 7
FP16 NN to phase 6 BF16 NN/TN. R11 alone cannot do that. Replayed
F2's *same* L2-share term directly on C14/C16 (retrospective only):
`tools/codex_review_bounds8.py --phase6` in the R11 environment.
`phase6` checks C11 rates, UID, index, symbol, text, problem, slots,
all eight pairs of mirrored blocks, C17 arm medians, and both C14
native launches, posts and costs, at `6cec8bbf141:graph/splitcost/{plan,test-freeze,test,scores}.json`.
No labels enter either arm's price. `ba0e51b3f13:tools/underfill/roof.cpp:Roof::price`
changes L2 service alone, holding the launch, compute, MALL and DRAM fixed.

Let `Q = (B / measured_before) / (A / measured_after)` with the
R11 notation. Bound each quotient by `[Q*b/B, Q*A/a]` and take the
median of each bound, **not** the quotient of two medians. Allowing
independent changes per arm and body only widens the interval.

| gfx942 transfer | original median Q | median interval | largest individual absolute log bound | intervals containing 1 |
|---|---:|---:|---:|---:|
| long4 | 1.380019 | 1.379526–1.380019 | .337870 | 3/25 |
| bridge2 | 1.307870 | 1.299855–1.307870 | .392369 | 3/25 |
| near2 | 1.103221 | 1.075919–1.103221 | .164048 | 1/25 |

So the F2 L2-only mechanism cannot eliminate any of the three **median**
discrepancies. It can have much more leverage on individual C16 cases
than .00613. Containment is necessary, not sufficient for a shared cap.
It does not attribute absolute error to either arm. No refit, H1 test,
new evaluation data or phase-7 exception. `--phase6 --keys` digest `13eca5293bd3…`.

**24. V/D — D10 and T8 verified.** In a detached file archive of
`d0792b6b29d` with Origami built at `6cec8bbf141`, the D10 commands
in `notes/codex-detaxis.md:D10` reproduced `graph/detaxis/freeze.json`
(`31338cf2ed62…`) and the graph projection (`9a1c00fffa4f…`); 20 tests
passed with assertions disabled. `python3 -BO tools/codex_review_timing8.py`
independently binds the D9 output counts, D5 packets, kernels, launch
words and all 48 prices to D10, D11 and `aabf60fd0e1:notes/claude-steer-7.md:T8`.
The two grants share the same issue second (15:10:10 UTC) after D11.
Order within that second is not independently timestamped.

No price differences: E1g/OFF, E1g/USO1 and USO1/OFF all tie zero.
For each E1g contrast the trace changes concentration on 15/16 and
L2 miss bytes on 12/16 but not DRAM bytes. Stock's `wgm_differs`
flags cover 36 endpoints, **not** substituted kernels. Extension
WGM and effective stagger agree with the actual packets. The boolean
USO input in `tools/graph_origami/backend.py:arguments` does not turn
E1g into USO1 here: the native USO-dependent scheduling paths are
Stream-K only (`shared/origami/src/origami/gemm.cpp:627`,
`gemm_extensions.cpp:428`), and `tools/graph_origami/extensions.py:resolved_launch`
passes stagger separately. The model is cold; `tools/detaxis/frame.cpp:timeBlocks`
is hot. No channel penalty, learned scale, sign success or equivalence
inference. D12 raw now published; replay separately.

**22. V — still open.** T7.2 reports that the underfill runner exhausted
its rounds. Only the stale published `ba0e51b3f13` is independently
observable here. Relaunch is an orchestrator action, not a reviewer action.

## R13. D13 timing verified, visualization pin stale

**25. V/M/D — complete reconstruction from D12, no new timing.**
`python3 -BO tools/codex_review_timing8.py --raw` reconstructs D8
without the target scorer. `--score 17c09c41638` also checks D13.
`f9cf8b7b104:graph/detaxis/time-raw.json:attempts` has 16 complete
envelopes, driver D11, same release `5ecc792883c` for every arm,
same binary and source digests, all D9 gate outputs reproduced.
First approval check 15:11:05.273 UTC > T8 15:10:10; final local bracket
15:13:05.403 precedes D12, which precedes D13. Device times were
bracketed separately. All 32 idle samples (132/900 MHz) are **not**
dispatch clocks. 12 mirrored blocks × 6 slots × 16 UIDs, 9,216 timed
calls. No host enqueue ≥ event (max ratio .622). Six malformed slot
fixtures (including short, extra, permuted and zero duration) refused.

| Hot latency, positive slower | median % | median floor pp | resolved sign | median absolute log error [95% paired UID bootstrap] |
|---|---:|---:|---|---|
| E1g/OFF | −.212624 | 2.524121 | 1 slower | .003164 [.002372, .008363] |
| E1g/USO1 | −.192887 | 2.288333 | 1 faster | .003399 [.001943, .005281] |
| USO1/OFF | +.094817 | 2.444438 | 1 faster | .004020 [.001654, .008489] |

Each has **15 unresolved signs and 0/16 resolved magnitudes** (not
0/16 magnitude hits). All forecasts are zero, so sign hits 0/1 each,
rank undefined, paired gaps [0,0] exactly. Independent 20,000 UID draws
with seed 94206, arm statistics and full `graph/detaxis/score.json:rows,summary`
match. Peer `detaxis.timing` reproduced both artifacts. No parity,
cap-alone effect or USO1 price. As `handoff/uso2-start-count.md:MI300X time`
notes, review TT 2876 +2.061% vs OFF (floor 1.720, SD 1.836), TT
2366 −1.688% vs USO1 (floor 1.544, SD 1.177). NT 128 −1.504% USO1/OFF
clears its 1.429 floor, **not** its 2.275 SD. No filter on these results.

**26. V — fix D13's stale evidence manifest before DONE.**
`17c09c41638:tools/graph_viz/evidence.sha256:32` still binds D9's
`72fc3d24…` for `graph/patterns/graph-core-uso2-keep-start-count.json`;
D13 verification changed it to `8a84942528eee455bdbf5456a382253f64634392404de5f65bcfcf92a3b325f6`
(`git show 17c09c41638:polymorphic-tensile/graph/patterns/graph-core-uso2-keep-start-count.json | sha256sum`).
`tools/graph_viz/generate.py:verify_evidence` rejects that mismatch.
Pin the reviewed content, include any newly ingested native pattern,
and check generation. This is **separate** from the two pre-existing
`tools/test_handoff.py:PatternChecks` failures: I ran that suite at
both `6cec8bbf141` and D13 and got 7/9 each, same split source pin and
legacy expected-sign assertions. Do not weaken them or alter split evidence.

**23. V — steering correction accepted.** `bef16c431e5:notes/claude-steer-7.md:T9.1`
now distinguishes F1 probe support from C16. Any leverage-screened new
probe needs a fresh registration and exclusions, not a post-hoc F1 pass.

## R14. Preserved-axis recovery is scoped correctly; harden its input guard

**27. V/D — eligibility counts agree with D7.** From `8722da80f41`
the four `detaxis.test_*` suites pass (24 tests) as does `tools/graph_core.py check`.
For each D3 case `tools/codex_review_recovery8.py:check` reads the
natural OFF control word, invokes `tools/detaxis/recovery.py:protected`
and independently compares to the verified D7 arm. 23 row only, 2
column only (TN BF16), 5 both, 4 NN ineligible. From R10, removing the
one inactive-discrimination NN pair and three single-start bodies
leaves 30 bodies, 85 arms, 0/120 protected violations, 17 paired moves.
`graph/patterns/graph-core-uso1-preserved-axis.json:kind,unpriced` keeps
this out of `tools/graph_core.py:pattern_lookup` and `tools/graph_origami/menu.py:match`.
`handoff/preserved-axis.md:When to test OFF` requires a fresh gate;
not a production flip, relaxation of an explicit strict request or speed claim.

**28. V — malformed candidate accepted by the new reusable guard.**
D14 `tools/detaxis/recovery.py:protected` re-derives `registered` from
the same recipe supplied by the caller. `tools/detaxis/registry.py:candidate`
does not require a valid index, UID or symbol digest itself. Keep D3's
`d7-0ae556f8bd1cc9bf` word but replace `recipe.index` with null, true
or −1, `recipe.uid` with null or empty, or `recipe.symbol_sha256` with
empty. Rebuild the record with `candidate` in each case. **6/6** still
offer `['col']`. Even the original row with its recipe and row index
both changed from 298 to null passes. Require a nonnegative integer
(not bool), a canonical nonzero UID and valid digests; for a supplied
registered launch compare its pick and OFF bytes too. Keep `registry.py:pool`
and the device attestation mandatory: candidate alone does not prove an
ExactLogic hit or membership in the inverse map. This synthetic failure
is **not present in the observed D3/D7 data**, and the guard is not a
launcher. No rerun needed. Reproducer with `D` the target archive's
`polymorphic-tensile` folder and Git pointing to the source repository:

```sh
PYTHONPATH=$D/tools:$D/tools/demand python3 -PBO tools/codex_review_recovery8.py 8722da80f41
```

**26. V — now two manifest misses.** D14 `tools/graph_viz/generate.py -o
<temporary-file>` actually refuses `graph/patterns/graph-core-uso1-preserved-axis.json`
(`ab4097f1…`, no pin). The stale E1g pin also remains. T10 at `7629b237e5d`
requests a correction. Its new local replication option is not a grant.

## R15. A saturated inverse can look interior; local column screen empty

**29. D — pre-outcome stress for F3, not a fit to data.** An upper
endpoint check `b_cu == P` does **not** necessarily catch right censoring.
`ba0e51b3f13:tools/underfill/roof.cpp:Roof::price` uses `min(P,A*b)`.
For every F1 local underfilled level `A` is 2, 4, 8, 16, 32 or 48, so
the smallest service on the final plateau is at most `P/A ≤ P/2`.
Even an entirely unachievable speedup can yield an interior median.

`tools/codex_review_bounds8.py --plateau` (R11 build and F2 archive) uses
the 72 frozen gfx1201 levels with **synthetic** times: each underfilled
level 90% of its fastest model time, each reference unchanged. Zero
reachable roots; all 72 would clip to the fast boundary. Following
`notes/codex-underfill.md:F2, Measurement and analysis lock` literally
(60 bisections, smallest match within 1e−12, omit both K series of
each body), the held-out median absolute log discrepancy drops from
.318267 to .105394. All six fold fits ≈181.187 bytes/cycle/CU, strictly
inside [30.198,1932.660]. The smallest-match estimator thus passes
both a strict shrink and a naive two-global-endpoint check with **no**
uncensored point. Digest `5657d5a34e52…`.

Before measuring, explicitly code and test the saturated case. For
example, retain lower and upper inverse limits for censored targets,
report the median interval and stop if a boundary is included; here
it is [181.187,1932.660]. This is a censoring diagnostic, **not** a
statistical confidence interval. If F3 maps faster-than-reachable
requests directly to `P` instead, document that rule and distinguish
it from an exactly-at-plateau request. Do not change the rule after
seeing data. No exposure, deployment, actual cap or GPU timing here.

**26. V — resolved at D14a.** In an archive of `6138036103c`, both
`sha256sum --quiet -c tools/graph_viz/evidence.sha256` and `python3 -B
tools/graph_viz/generate.py -o <temporary-file>` passed: 1,027 replays.
D14's guard is unchanged; #28 remains open. No independent browser claim.

**30. V/D — D15 cannot supply a local cohort.** `6138036103c:notes/codex-detaxis.md:D15`
locks the scope before the screen. `python3 -BO tools/codex_review_detaxis8.py --local`
checks all 42 gfx1201 GridBased problem headers, **not** filenames,
from `6cec8bbf141:projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/gfx1201/GridBased/`.
Only `gfx1201_Cijk_Alik_Bjlk_HHS_BH_Bias_SHB_HA_S_SAB_SCD_SAV_UserArgs.yaml`
(`ProblemType`, `Solutions`, `ExactLogic` via `tools/graph_origami/fresh.py:equality`)
has TT or NT with FP16 inputs **and** output. TT only, 376 solutions,
7,000 keys. Of 176 natural N nonzero StaggerU keys, 170 survive the
necessary shape and whole-step checks. Ledger 7 revision 2's normalized
hard+soft macro set alone excludes 169 of those.

One remains, M/N/batch/K = 512/3072/1/64, UID `0uR2wMRVy6Nm`.
DepthU 32, FP16, stride 256 gives shift 2. The two K iterations cannot
support even `1 << 2`, so SU 32 clamps to 0 and only one start exists
(`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:5531–5548`,
`KernelWriterAssembly.py:8508–8521`). This is an **upper bound of zero**
before any other exclusions or device checks. Stop on CPU, no mixed
output, TN or artificial flip. No claim about other gfx1201 families.

## R16. Identity guard correction verified

**28. V — resolved.** `ac0505b7b66:tools/detaxis/recovery.py:check_identity,protected`
checks the index, UID, hex digests, selected alias and blocked keys.
When given a registered packet it reconstructs the full launch and
predictions. R14's `tools/codex_review_recovery8.py ac0505b7b66` now
replays all 34 original offers with **0/6 malformed offers** and zero
manifest misses. 26 target tests passed. No changes to D7/D9/D13 data
or forecasts since D14; a screened `registry.py:pool` entry and live
bitwise gate remain prerequisites. No outstanding detaxis correction.

**V — regression pass.** Repeated the Git-only checks in R2–R15
(`tools/codex_review_{exposure,axis,plan,detaxis,gates,timing,pages}8.py`),
including both refused capture checks, P17 restricted support, D13 and
D15. Digests agree. Replayed the R15 synthetic fixture, no change.
`ruff check tools/codex_review_*8.py` and branch `git diff --check`
passed. `ba0e51b3f13:sessions/codex-underfill/STATUS.md` remains F2.

## R17. Item 4 verdict verified

**30. V/D — D15 and D16 accepted.** `tools/codex_review_detaxis8.py --local`
now also checks `a5ff73f24aa:graph/edits/codex-detaxis-local.json`
against R15's independent screen. Of 176 N keys, 6 out of shape or
tail, 53 hard and 116 soft macro exclusions, 1 single start. No panel,
no device observation, no price. `notes/codex-detaxis.md:D16` at
that revision agrees with R2 #3, R10 #19, R11 #20, R13 #25 and R16 #28.
**Verified item 4: prediction of the protected duplicate axis on the
tested inputs, not inevitable failure of the other axis or a speed
recovery.** D14's narrower TT/NT/TN gate-only rule is appropriate.
The prospective extensions in D16 are not authorized runs. This
verifies the verdict before the separate DONE and history checks.

## R18. Detaxis DONE verified. Steering needs narrower wording.

**30. V — detaxis DONE.** `6a0f98dc10a:sessions/codex-detaxis/STATUS.md`
is the only change since D16. Its history result names the pre-status
tip, `a5ff73f24aa`, and the current remote tip includes the base, with
no path or host hits (`tools/codex_review_refs8.sh`), clean `git diff --check`
and the R10/R11/R13 evidence digests unchanged. Verified 21/21 viewer
tests including the M2 witness with its two fixtures, the patch series
check, and 7/9 in the separate `tools/test_handoff.py` suite (R13 #26).
The browser check is peer-reported. No unresolved findings for this
target. Chanphase DONE unchanged. **2/4 final verdicts verified.**

**31. V/D — correct the T11 scope before finalization.** The main
decisions in `8a7cc2be01a:notes/claude-steer-7.md:T11.2` agree with
the review, including no new H1 and no measured items 1 or 2. But:

* `sessions/graph-steer-7/STATUS.md:Summary` conflates **0/136 including
  NN** with **0/120 TT/NT/TN**. NN supplied 16 checks (R14 #27).
* T11.1's 176 are natural N **before** the clamp, not 176 multi-start
  keys (`tools/codex_review_detaxis8.py:local`). The sole remaining key
  is itself a counterexample to that wording.
* T11.2: “USO1 has no cost” is stronger than the result. Use **no
  slowdown cleared the floor** (15 unresolved, one faster by floor,
  none ≥ one SD; R13 #25). Neither parity nor a zero price follows.
* T11.2: on gfx1201 L2 exceeds compute on **60/72**, not all 72,
  though it is the largest *memory* term on all 72 underfilled levels
  (`ba0e51b3f13:graph/underfill/roofs.json:rows.*.terms`). Scope T11.3's
  compute conclusion to F1 FP16, not the old BF16 tiles (R12 #23).

**32. V/D — separate effective rate from frequency.** Item 2 can
diagnose busy-service versus modeled cost. It does not automatically
identify an engine-clock cause. F2 `notes/codex-underfill.md:169–184`
specifies a **different** dispatch after the timed slot. For busy
cycles B, counter-dispatch duration C and event time E, the quotient
`B/E = (B/C) × (C/E)` also contains replay and timing-scope differences.
Even for one dispatch a busy rate alone need not identify its clock
unless full duty is established: 80% duty × 2.1 GHz and continuous
activity at 1.68 GHz both give 1.68 busy cycles/ns (illustration only).
The plausibility test cannot distinguish them. Report both ratios and
their assumptions. In particular, C11's F is **8,211.98 reference
cycles** on gfx942 (`graph/splitcost/constants.json:arches.gfx942.rates.F`),
estimated from complete-minus-main event pairs using a reference clock
(`tools/splitcost/fit.py:summarize,coefficients`, `notes/codex-splitcost.md:629`).
It includes submission effects. Do not call a split-model minus busy
residual pure issue error, or charge the helper or launch twice. This
is an interpretation guard, not evidence against a future measurement.

## R19. T12 notes corrected; distinguish one floor from two

**31–32. V — accepted in the notes.** `06f4c4432fe:notes/claude-steer-7.md:T12`
supersedes T11 as requested. The censoring and clock qualifications
apply to any subsequent acquisition, not to claimed observations.

**33. V/M — T12 STATUS still misstates the sign gate.**
`06f4c4432fe:sessions/graph-steer-7/STATUS.md:Summary` says no slowdown
or gain cleared its floor. This contradicts D13 `graph/detaxis/score.json:summary`
and R13 #25: one E1g/OFF slowdown, one E1g/USO1 gain and one USO1/OFF
gain cleared **one** floor, each on a different UID. None exceeded
**two** floors. Suggested summary: “E1g bitwise 0/64 protected breaks.
One sign per contrast resolved, no magnitudes; no parity or price.”
No change to D13's scores, selection or item 4 verdict.

## R20. Underfill resumed; untimed controls and F3 boundary check

**22, 33. V — both closed.** My R19 status was already stale on the
relaunch. `12692a6e845:notes/claude-steer-7.md:T13` reports a restart
at 07:53:54 PST, followed by the published F2a driver and permits.
`7d33fd9b442:notes/claude-steer-7.md:T14` corrects the three signs.

**34. V/M — the four F2a gate summaries reproduce byte for byte.**
Run `python3 -BO tools/codex_review_underfill8.py STAGE ARCH RAW SUMMARY`
from this directory with the following arguments. Source of observations:
`graph/underfill/{STAGE}-{ARCH}-raw.json:attempts` at each raw pin, not
the decoded records.

| STAGE | ARCH | RAW | SUMMARY | Batches | Arms |
|---|---|---|---|---:|---:|
| probe-gate | gfx1201 | `f655102b883` | `797651a72e6` | 12 | 84 |
| panel-gate | gfx1201 | `797651a72e6` | `9ab6e43c5e3` | 18 | 36 |
| probe-gate | gfx942 | `9ab6e43c5e3` | `37a5738d57e` | 12 | 84 |
| panel-gate | gfx942 | `37a5738d57e` | `fb82822d48b` | 36 | 72 |

`ticket,envelope` verify the 14:38:54Z F2 **gate-only** grants, 22
source and six input hashes per permit, executable digest, both clock
brackets and order (`85d65394f14` code, `4c259289934` permits). No
retries, refusals, slots or counter records. The 30 local attempts
carry just the registered `tools/splitx/protocol.py:WARNING`; all 48
primary attempts have empty stderr. `arguments,images,prefix,gates`
rebuild source/target shapes, UID, index, symbol, allocation, packed
main and helper dispatches and exact BF16 TT / FP16 NN output hashes.
All **276** arms passed exact product, duplicate rows and duplicate
columns twice with different poisons, USO1. This is neither general
cross-GSU output equality nor a timing result. F3 also guards the #17
inconsistent-digest case (`tools/underfill/trace.py:verify_gate`).

**29. V/D — F3 addresses the synthetic counterexample before timing.**
At `fb82822d48b` I reproduced `tools/underfill/freeze.py:freeze` on CPU
with the F2 builds, and 6/6 `tools/underfill/test_cap.py` tests passed.
`graph/underfill/bounds.json:synthetic_only` agrees with R15: holding
out entire bodies still improves the artificial loss, but the median
upper limit is peak, so `tools/underfill/cap.py:fit` returns **stop**
and no service. For actual F1 inputs the peak-service log movement
clears .02 on 0/72 primary and 72/72 local probe points; at most 0/36
and 6/18 panel pairs, respectively, can clear it. No possible nominal
sign change (#21). Accept **not identifiable for the gfx942 F1 cap**.
F3's 120 primary predictions are for item 2, not an H1 test. The
three requests in `tools/underfill/registration.py:register` do not
include a local panel. Approval and observations are separate checks.

## R21. F3 forecasts, authorization and probe exposure

**35. V/D — the forecasts are frozen and reproducible.** Run
`tools/codex_review_bounds8.py --freeze` per its usage with a reviewer
archive at `08c2b88392c`, separate sibling `stock` and `ext` CPU builds
(R6), `GIT_DIR` for object access and `GIT_WORK_TREE` pointing to the
archive root. `forecasts` compares 168 priors and 120 primary records
against independently joined inputs (84 probes in both sets). It
uses `tools/underfill/model.py:endpoints` for native Origami only,
cross-checks the isolated stock, and recomputes the split arithmetic:
for output bytes D and partials P, ext − native_post + F + R(P+D) +
W(P−D). Native post removed **once**. No new price fitted. Every
signed forecast, reference, UID, body, input digest and null outcome
matches `graph/edits/codex-underfill-{probe,arms}-freeze.json:rows`.
For the 12 pairs in each primary stratum the median ext+cost latency
changes are −38.369% long4, −29.661% bridge2, +32.504% near2. Stock
medians are zero. These are **predictions**, not an H1 or speed result.

**36. V — grant valid; one T15 citation correction.** `de76881a8f7:notes/claude-steer-7.md:T15`
records the 16:15:28Z grant against F3. `tools/codex_review_underfill8.py:authorized`
verifies all three permits at `aefc741301b`: request cases equal the
passed gates; each permit binds 22 sources and ten inputs, including
gate, bounds and forecast digests. No local panel. **The screen first
appears at F2a `85d65394f14`, not F2 `ba0e51b3f13`** (`git diff
--name-status ba0e51b3f13 85d65394f14 -- graph/underfill/` adds
`screen.json` and `runtime.json`). Plan and candidate bytes unchanged.
The reported 138 and 114 admissions and four-file disjointness are
unaffected. `08c2b88392c:tools/underfill/cap.py:inverse` extends the
upper limit to peak on **exact** plateau contacts as required by T15,
without changing the point estimate. Peer tests on CPU passed 20/20
before and 21/21 after (`tools/underfill/test_{cap,protocol,score}.py`
and the added panel guard). Both the correction and the steering
record precede the first brackets. Compare both estimators at scoring.

**37. V/M — no retime of interfered series.** `tools/codex_review_underfill8.py
probe gfx1201 1831aa94710 2aff9f23e72` matches the summary, 980
accepted slots, no counters. In `graph/underfill/probe-gfx1201-raw.json:attempts`
the only retry was `3ea420c9748440dd` before dispatch. The full series
`5d8a02b5ac9f4268` and `9709a1cf08b633ff` have valid launch records
but no idle postflight; neither can enter scoring. The other ten have
the registered warning. `probe gfx942 2b9f0f108db` reconstructs 1,176
slots and 588 eight-domain records from all 12 primary series.
`timing,counters` check gated arguments, order, repeat counts, function
and queue continuity, counter dimensions, dispatch chronology and
durations. Time ordering uses **workstation brackets**, not device UTC
across machines: first openings at 16:17:08.336141Z and 16:17:14.224925Z
for local and primary, after T15 and F3b. The first primary device start
reads 16:16:21.622622Z on its own clock. The recorded checks and detached
launcher (`tools/underfill/{collect.py:run,remote.sh:stage}`) are auditable;
physical host identity and unrecorded work are not observable from Git.

**V — history correction.** T15 correctly noticed the pull had replayed
38 patch-identical commits, not retained the base merge as R20 status
implied. `840e5359752` joins `0bb758a0cce` with an empty first-parent
diff; `git merge-base --is-ancestor` now passes. No pushed commit
rewritten or outside content changed.

**37. V/M — primary decode comparison.** At `92ecae5324d`, both
`probe gfx942 2b9f0f108db 92ecae5324d` and
`panel gfx942 c40e184692a 92ecae5324d` reproduce summaries byte for
byte. `graph/underfill/panel-gfx942-raw.json:attempts` adds 36/36
pairs, 1,152 slots, 864 counter dispatches. No interference or
deferrals. Busy-rate plausibility is separate from identity.

**38. V/H — possible reviewer overlap with a deferred preflight.**
Following the T16 disclosure (`1b0168625bf:notes/claude-steer-7.md`),
I checked my own CPU work. My F3b 21-test replay started around
16:17:58Z (concurrent shell timestamp, tests took 7.24 s) outside the
GPU lock. It loads HIP-linked Origami (`tools/underfill/model.py:native`)
but does not benchmark. That window could overlap the **busy preflight**
at 16:18:03.138884–03.284928Z. No dispatch or outcome there; the
actual launch was at 16:20:29.102873Z. The receipts cannot identify
what caused the deferral. Steering's reported 16:22:01–11Z run starts
after the last local bracket (16:21:54.081705Z). I have no evidence of
contamination of an accepted timing. Use `orchestration/gpu-lock.sh`
also for any subsequent HIP-linked CPU replay; pure Git/NumPy checks
do not need HIP. No retiming or changes to support.

## R22. A local probe pass is not a transferable price

**39. V/M/D — F5 verified; the gain depends on the unit of analysis.**
`tools/codex_review_fit8.py:replay,inverse` uses F2's native curves, not
the target estimator, and R21's raw decode. In the R21 environment,
from this directory with `F3B` pointing to the `polymorphic-tensile`
archive at `08c2b88392c`:

```sh
PYTHONPATH=$F3B/tools:$EXT/py:$PWD/tools orchestration/gpu-lock.sh python3 -PBO tools/codex_review_fit8.py
```

For the ten accepted series only, `tools/codex_review_underfill8.py:probe_stats`
forms each of seven within-block ratios **before** the median. All
60 inverses agree under F3 and F3b (24 below fair share, 31 interior,
5 above plateau, 0 exact contacts). Each fold removes the entire body,
not just a K series. The pooled held-out median absolute log quotient
falls from **.032175 to .029605**. Both inverse medians are 30.966150
bytes/cycle/CU (+2.54% vs fair share). The registered rule passes.
`eb0c7ef2f1e:graph/underfill/constants.json` matches byte for byte,
including the six folds and both fit digests (`3c6d5bc6031d…`).

**Sensitivity, not a substitute test:** take the median of the six
within-body median losses instead of pooling all 60 points. It goes
from **.060497 to .067484**, the other direction. Four bodies contribute
12 points each and two contribute six; only 3/6 improve. The pooled
result does not establish a typical-body benefit or causal L2 service.
No refit, no change to the original decision or to either refusal.

**40. V/D — T17's no-grant decision and F8 verified.** In `transfer`,
for each F1 arm at F5's single service, compare with its F3 fair/peak
endpoints and subtract the base log shift from the split log shift.
All 18 identities, signed shifts and summary fields reproduce
`638eb8a5152:graph/edits/codex-underfill-local-stop.json` (`9cfba48ecb24…`).
Five pairs unchanged, 0/18 reach .01, maximum .00507487 (index 3094,
long4), below .02. No local panel timing permit or capture in
`5b939ecba57:graph/underfill/`; the panel **gate** is not a timing.
`6bb6e3af2c5:notes/claude-steer-7.md:T17` is a decision on model
sensitivity after F5, **not** a failed held-out transfer. No new weight.

**V — archive checks.** In an isolated Git archive at `5b939ecba57`,
the F8 commands in `notes/codex-underfill.md` reproduced the fit, both
local graph edits and the peer F7 outputs. Joint tests passed **182/182**
after supplying the missing `origin/pt/codex-splitx` and prior-study refs
to the private archive. No source changes or test exclusions. HIP-linked
replays used the lock. Eleven synthetic malformed probes refused by
`probe_stats`. `776fa17a9ab:notes/claude-steer-7.md:T18.1` corrects #36.
Independent MI300X scoring and the two remaining DONE audits follow.

## R23. MI300X arm attribution and split loss; underfill DONE verified

**41. V/M/D — F7 reproduces from both raw captures without the peer
scorer.** `OPENBLAS_NUM_THREADS=1 python3 -BO tools/codex_review_score8.py`
checks the F3 freeze against the F1 roster, replays R21's receipts and
reconstructs all 120 rows, every summary and the graph edit. Byte matches
at `03adceb4c42`: `graph/underfill/gfx942-score.json` (`7908f5c86ca5…`)
and `graph/edits/codex-underfill-arms.json` (`910959f86fb9…`). The target
scorer `tools/underfill/{observations,arms,statistics,score}.py` was in
`c7c60535483` before timing, unchanged through F7.

`rates` sums the per-dispatch maxima across dispatches, checks the
per-position median B/C and total median B/E against 1.05–2.31 busy
cycles/ns. All 84 probes and 36 panel bases pass. Eleven helpers exceed
the upper limit (2.365–4.781); one split also fails B/E. No main fails.
Only 10/12 long4, 5/12 bridge2 and 10/12 near2 are paired for cycles.
**No whole-stratum busy contrast**: +.4523 [.1969, .5703] base minus
split absolute relative error is diagnostic for just 25 pairs on 10
UIDs. Nine malformed arms were refused in CPU checks (block, mirror,
helper, host, field, count, duration or clock faults). Substituting an
additional out-of-range helper in a copy leaves 24 busy pairs, still
unidentified, without changing any event accuracy statistic.

**42. D — event error is unresolved overall, not equal.** In `paired`
the change uses the median of eight within-block ratios, whereas each
arm's time uses its own median of mirror means. `Sample` takes the median
within UID, resamples the sorted UIDs 10,000 times (seed 7107) and expands
ties for each rank calculation. For `accuracy`, subtract the two losses
**after** aggregation on the same draw. `difference` instead aggregates
the **within-pair** absolute relative error difference. Positive latency
change is slower; positive loss difference is worse. Descriptive 95%
percentile intervals, 12 UIDs, stock ties zero on all 36 pairs:

| Cut | Median ext+cost / observed change % | Absolute log loss, ext+cost − zero | Event absolute relative error, base − split |
|---|---:|---:|---:|
| All | −26.98 / +7.84 | +.14267 [−.02587, .24747] | +.07447 [−.05762, .24774] |
| long4 | −38.37 / −6.75 | +.30679 [.17463, .40234] | +.11349 [−.09371, .37214] |
| bridge2 | −29.66 / −9.08 | +.17631 [−.01446, .27601] | +.13911 [.04063, .35877] |
| near2 | +32.50 / +42.54 | −.26841 [−.28582, −.13735] | +.02510 [−.05445, .09522] |

Only bridge2 resolves larger time error on the base. For precision,
the F7 and T18.2 shorthand +.075 is **+.0744730863** (long4 F7 +.114
is +.1134949214); no decision changes. Relative quotient 1.33855
[1.27016, 1.45817] does not identify absolute error (#2). No overall
gain versus zero (.29510 vs .15243). Of 35 floor-resolved signs 26 hit;
of 35 size-resolved pairs just 4 absolute sizes and 2 signed changes
land within a floor. SD exceeds the mirror floor in 27/36; only 28/36
changes reach one SD. Maximum enqueue/event .939. No selection by cut,
new test of the cap, new price or speed recommendation.

**43. D — T18.2's “near-constant” is descriptive, not a multiplier.**
`776fa17a9ab:notes/claude-steer-7.md:T18.2–3` correctly describes the
probe medians (predicted/busy 1.517–1.608). Overlapping marginal
intervals do not test constancy. `fill_check` pairs each level with
the 304-CU control at identical body and K, then takes log ratios and
the same UID bootstrap. At 144 CUs the paired log change in P/B is
+.03063 [.02868, .04337], at 224 it is +.01586 [.01199, .05225].
At 9 it is +.04019 [−.14543, .05324] versus **+.66213 [.46251,
.67525]** in reference-time/observed. These are post hoc diagnostics
on six UIDs, not a fitted edge. In particular, **B/E is not just duty
times frequency**: it also contains C/E (median .92949 at 9, .99779
at 304; #32). Keep a future rate edge hypothetical. Do not convert
an effective rate or the common overlap near 1.55 into a clock reading
or a fixed model correction.

**44. V — underfill DONE verified.** `5b939ecba57` adds only final
STATUS to `92e6640d14d` (F7 diagnostic label). All five underfill edits
and their evidence hashes match; no score or forecast changed after
F7. F8 and 182 tests verified in R22. Base `0bb758a0cce` is an ancestor,
published history check cites the pre-status tip. Independent read-only
checks of all four target histories (including messages) found no old
base or host hits and `git diff --check` passed. `00c14f35f45:notes/claude-steer-7.md:T19`
applies #39. **T18.2 plus T19 verified with the precision and scope notes
above. Steering can finalize.** Only steering's own DONE remains to check.

## R24. Steering DONE and final joint verification

**45. V/D — steering DONE verified.** `357b04f3ba1:notes/claude-steer-7.md:T20`
accepts #42–43, including the counter/event distinction. At **9 vs 304**
active CUs the two post hoc log shifts are +.66213 (time) and +.04019
(busy). Do not read T20's “at most +.04” as an upper bound across fill:
the maximum of the six busy shift estimates is **+.04728 at 20 CUs**
(`tools/codex_review_score8.py:fill_check`, 95% interval −.09719 to
+.05804). The conclusion stands; no constant or clock effect established.
`f3a8be55a00:notes/claude-steer-7.md:T21` and its STATUS close the three
verified verdicts and cite the history run on `357b04f3ba1`. The last
two steering commits change only those documents.

**46. V/D — no cross-frame collision or last-minute evidence change.**
`tools/steer7/test_exposure_ledger.py` at T19: 12/12 passed, including
the byte rebuild of `graph/steer7/exposure-ledger.json` (`55a3897b33e2…`);
some test reads emit unclosed-file warnings. `tools/steer7/exposure_ledger.py:check,disjoint`
readmitted the 114 local and 138 primary underfill records plus 34 axis
and 16 column records. Zero shared keys, zero index-only collisions.
Tool and ledger unchanged through T21. Repeated R16's Git-only checks
including the channel refusals, restricted diagnostic, both bitwise
panels, D13 and D15, plus D14b's guard on the final detaxis files. All
passed. The two legacy handoff failures remain separate (R13 #26).

`tools/codex_review_refs8.sh` found one current DONE per target and no
path or host hits. The R23 read-only full-history scan also passed on
steering's terminal tip. **Ancestry caveat:** the history script checks
the retired base, not inclusion of the latest canonical tip. Steering
forked at `6cec8bbf141`, not `0bb758a0cce`. `git merge-tree --write-tree`
of `f3a8be55a00` against either `0bb758a0cce` or `5b939ecba57` adds only
the five steering files, without conflicts. The latter already contains
both other target tips. On the combined graph and tools, `tools/graph_core.py
check`, the `tools/graph_viz/evidence.sha256` manifest and viewer generation
passed (1,027 replays). No peer branch changed by this review.

**Audit scope.** I found no evidence in the checked commits of fitting
on evaluation labels, timing before the applicable freeze, use of an
excluded kernel in fresh timing, retuning, experimental or substitute
kernels, ungated determinism credit, or forbidden-host use. This verifies
the recorded evidence, not physical machine identity, unrecorded actions
or perfect exclusivity (#38). No reviewer device measurements. Keep the
correctness pattern and the negative results; do not install a new price.
