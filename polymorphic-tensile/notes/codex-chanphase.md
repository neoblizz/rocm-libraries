# Does one measured channel per 2 MiB page suffice on MI300X?

Paths below are relative to `polymorphic-tensile/`. `T/` = `tools/chanphase/`,
`G/` = `graph/origami/chanphase/`. Scope: `orchestration/specs/graph-predict-7.md`, item 3.

**Decision (P13). Keep USO1 → TIME unpriced on gfx942.** The original
reader stopped at its callback guard (P7–P8). The separately approved
replacement returned every tag, but one request counter total was below
the registered minimum (P12–P13). Neither capture can test the predicted
zero channel-label errors. This is missing evidence, **not** evidence of
a wrong address law or a zero performance effect. The graph record is
`graph/edits/codex-chanphase-fenced-stop.json`. Replay from this directory:
`PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.invalid`.
The **separate, post-refusal** P17 description found no mismatch on
the 255 fully supported pages; it does not turn P13 into a pass.

## P0. What is frozen before new counters

**Replayed, not prospective.** `tools/usotail/readout.py:report` reproduced
`cbd8eb1b83a:graph/origami/usotail/reader-result.json:rule` byte for byte
from `31d4b6c271b:graph/origami/usotail/reader-raw.json`: 288 + 1,144
wrong channel labels. The first 19 XOR columns in `rule.diagnostics`
come from single-dword probes of byte bits 2 through 20, not GEMM times.
Retain only these columns. On the two old allocations, 29 page starts
per pool were observed. Among the other offsets only 351 per pool have
a matching observed page start. Conditional on those starts the low-bit
law has zero errors there (`T/test_phase.py:test_historical_overlap`).
This is exploratory and in part in-sample. It cannot validate new pages.

**Hypothesis.** A cache channel (TCC instance) observed on the first
dword of a page on one compute die (XCD) is a four-bit phase. Predict
that page's other labels as `phase XOR relative(offset within page)`
on the same XCD. No shared origin across pages, dies or allocations.
The zero-error requirement does not depend on the cause of the earlier
failure. The reader is not a physical address decoder.

**Graph edit.** `graph/edits/codex-chanphase-reader.json` adds a candidate
`PAGE_PHASE` input in place of unverified high virtual bits on the
`K_START_SPREAD → POW2_K_ALIAS → L2_SERVICE → TIME` path. This tests an
input, not a time price. Only a pass permits considering the remaining
T13 steps in `notes/claude-steer-6.md`. The prospective price remains
T14's *relative* after-only L2 multiplier, not a new regression or a
selection strategy (`tools/usotail/price.py:predict,roof`). No change
to structure, incumbents, weights, patterns or product code.

## P1. Request `probe` and `acquisition` on this commit, reader only

**Fresh allocation test, no GEMM.** `G/reader.json` pins a single run
of `T/driver.cpp:main` on the bare MI300X lane, GPU 1. `T/operands.hpp:Operands`
allocates two live 512 MiB pools. In aligned 256 MiB windows A and B
each own 128 MiB in the first pool, C owns the second window. All 256
pages are read on the actual operand pointers before any value fill;
the probe overwrites the sampled words. End of lifetime invalidates
the phases. Any subsequent GEMM must measure its **own live buffers**
and cannot consume this test's phases as constants. C is measured too;
it is not part of the proposed A/B first-chunk load statistic.

**Prediction and refusal.** `T/phase.py:sites,channel,score` fixes all
positions and labels conditional only on the first 256 dispatches,
one anchor per page on all eight XCDs. Confirm on the exact 960 U13
sites (`tools/usotail/reader.py:offsets`), 16 additional dwords per
page in different 128 KiB strips, each page's last dword and all
anchors again. In 5,824 dispatches there are 5,254 distinct nonzero
within-page challenges and 314 rechecks of anchors. Forecast **zero**
errors among 42,032 challenge labels and separately 2,512 rechecks.
Do not count the fitting anchors or treat XCDs as independent trials.
Require READ and REQ to agree on a ≥90% peak on every XCD, every
dispatch. Require all 16 labels among the non-anchor challenges on
**each** page and XCD. Any violation stops the mechanism before GEMM,
not a license to refit the masks. A malformed capture is not a valid
negative or positive observation.

**Checks.** `T/build.py:build` appends the new host reader to the
tagged U13 callback and kernel prefix. CPU comparison of the two
`usotail_map` assembly bodies through `s_endpgm` found no difference
(SHA256 `c0eee065212d0bfe0691fff12ad65df51ecfe6453b4b2335cd59f121696ff6d2`).
Every group must return 512 times the unique one-based dispatch ordinal.
`T/phase.py:decode,peaks` requires both full 8 × 16 matrices, the U13
copy/launch/copy dispatch sequence and at least 304 × 512 events per
metric globally. `T/run.py:setup,execute,transport,validate,receipt`
binds the registration, steering ticket, inputs, runtime, device,
script, schedule, output, and paired clocks. Use detached transport,
`orchestration/gpu-lock.sh` and `tools/usotail/service.py:resource,attempt`
for the shared locks, idle gap, SMI and busy-process checks. Compare
approvals on the workstation clock only. Publish raw before decoding.
No performance measurement or calibration on outcomes.

**Exclusions.** Review-8 R1 #1: exclude every C and U frame including
untimed entries, source-only problems and aliases. P1 has **zero**
incumbent keys, UIDs or library launches (`G/reader.json:incumbent_keys`).
Any future GEMM step needs ledger 7, a fresh disjoint cohort and separate
authorization. No local counters. Harness database unset; pattern check
skipped. CPU replay from `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools:tools/demand
python3 -B -m usotail.readout
python3 -B -m chanphase.build "$HOME/pt-data/codex-chanphase/rebuild"
python3 -BO -m unittest usotail.test_channel chanphase.test_phase
```

## P2. CPU audit before acquisition

The P1 registration is `6dc7bf9ac42c00d5f6d32d1e7c1673358a4b66c0`.
No reader or decision rule changed. `T/readout.py:old_rule` recovers the
19 low columns directly from the U13 raw probe. If the new conditional
rule passes, also report **descriptively** how often the old 26-column
law with a single phase per pool and XCD misses the same labels, including
its original 960 sites (`T/readout.py:compare`). No model selection:
this comparator never rescues or rejects the new rule. `T/test_readout.py`
checks a known map plus an isolated change to B's origin and round-trips
a full synthetic 5,824-dispatch counter file. These are tests of the
analysis, not observations. No device evidence yet.

## P3. Support before acquisition (review-8 R2 #1, #4)

**Verified scope, not new thresholds.** Having all 16 channel labels
does not exercise all 19 offset bits independently. The challenge
addresses together span 19 dimensions over binary XOR, but only 16 of
256 pages individually have rank 19. On 136 pages, bits 8 and 17 agree
on every sampled address. A page-specific rule that flips a channel
bit when those two address bits differ could evade the test. Thus even
a pass would support predictions **only on sampled sites**, conditional
on fresh live anchors and assuming a common low-bit law for extrapolation.
No general decoder, physical placement attribution or price follows.
See `T/support.py:rank,document`, `G/reader-support.json` and
`2d6feda8dd3:notes/codex-review-8.md:R2`. Keep P1 frozen.

**Exposure accounting.** `T/exposure.py:phase_six` joins the committed
187 C rows (including 41 additional source problems) and 46 U rows,
checking each release-qualified index, UID, symbol, body and declared
aliases. This gives 97 bodies, 154 UIDs and 274 problems **before**
union with earlier ledgers. It is a prerequisite audit, not admission
of a new GEMM. `G/reader-support.json:incumbent_keys` is empty. Replay
with `PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.support`.

## P4. Reader ticket, before launch

Steering T0 (corrected heading 06:06 PST) authorized `probe` and
`acquisition` on P1, both issued December 17, 2026, 14:06:58 UTC.
`G/reader-permit.json:approval,inputs` pins the lines checked at
14:07:23.842947 UTC, including the immutable schedule generator and
decoder. Only the single detached, locked reader on physical GPU 1;
no automatic retry or other device work. Publish before decode.
T0 confirms there is no ledger dependence for this no-GEMM step.
Additional checks: `python3 -B -m pytest -q -p no:cacheprovider
tools/chanphase tools/usotail` (26 passed) and
`python3 -B tools/graph_core.py check` (passed).

## P5. Pre-READY refusal; request fresh `probe` and `acquisition` on this commit

**No measurement.** The one detached T0 transport, after P4 ticket
`543a8302097`, ended at the dynamic linkage check in
`6dc7bf9ac42:tools/chanphase/run.py:execute`. No READY, clock handshake,
request, reader launch or counter record. `G/reader-prelaunch.json`
records the workstation window 14:07:51–55 UTC, zero dispatches,
the subsequent detached CPU-only diagnostic on **both** clocks and
the exact `ldd -r ./frame` error: `undefined symbol: __isoc23_fscanf,
version GLIBC_2.38`. The node has glibc 2.35. There is no remote receipt
directory or local request. This is not a failed map. No retry under T0.

**Remedy.** On the same node, CPU only, devices hidden, compiled the
*identical* `T/build.py:source` bytes with `hipcc --offload-arch=gfx942
-std=c++17 -O3 frame.cpp -lrocprofiler-sdk -o frame`, also generating
`--cuda-device-only -S` assembly. `ldd -r` clean. The complete assembly
and device function both compare byte for byte to P1. `G/reader-abi.json`
differs from `G/reader.json` **only in binary SHA256**. `T/run.py:original`
checks the prior ticket and refusal, unchanged plan fields and unchanged
sources including `T/phase.py`. Staging goes to an independent directory.
`graph/edits/codex-chanphase-reader-abi.json` repeats the P1 forecast;
the first thresholds and decoder stand. Request both grants on this
new pin for one reader transport only. No GEMM, timing or automatic retry.

## P6. Ledger 7 and new permit, before acquisition

**Steering T1.** `T/exposure.py:ledger` checked the official ledger at
`22a3ab2d44c` against P3 and ledger 6. No missing bodies, typed tiles,
problems, UIDs or symbols; all P3 keys of those kinds are hard.
`G/ledger7.json` binds both sources and the ledger digest. This does
not authenticate a new candidate against a release or authorize a
GEMM. No incumbent set in P5; `admit` requires a **nonempty** list.
T1 reserves only the exact 40 U2 TT rows for item 3 (`tools/steer7/exposure_ledger.py:check`
at that steering pin). The six local rows remain excluded. Replay
with `PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.exposure`.

**Steering T2, review-8 R3 #6.** P5 changes the binary digest in the
plan, and the staging paths, inputs and evidence binding in the host
wrapper. T0 spent. New `probe` and `acquisition` issued at 14:15:10 UTC
on `2ed0010eb4bd8fdcdabece915233b145b0685306`. `G/reader-abi-permit.json`
binds the 22 inputs. One detached reader, GPU 1 only. No GEMM or timing.
P4's 26 tests passed again. No change to P3's coverage limitation.

## P7. T2 spent: raw rejection, not a channel observation

**Measured execution status, no label analysis.** After ticket
`59c96fff07b`, one detached locked reader on an MI300X node, GPU 1,
exited 1 with `REJECT dispatch sequence` after 422 successful `CHECK`
lines. The 423rd launch reached the check after stop-context, before
copy-back (`T/operands.hpp:Operands::measure`). No evidence of that
ordinal's group results. Workstation bracket 14:16:03.971942–14:16:08.126383
UTC, device bracket 14:15:13.162975–14:15:17.605370 UTC, December 17,
2026. These clocks are **not** converted. See `G/reader-rejected.json:rejected`
for both handshakes, launch, request, clocks, outputs and hashes.

`tools/usotail/service.py:attempt` packs counters only on status zero;
the rejected record has null `pmc` and `pmc_sha256`. A separate detached,
read-only retrieval found a **nonempty** file: 774,144 bytes, 421
`DISPATCH` headers. Its retrieval hashes match before transfer, after
transfer and locally (`G/reader-rejected.json:retrieval_log`). The file
is **not** bound in the original end receipt. It is retained only in
`orphaned_bytes`, never substituted for a valid `pmc`. `T/quarantine.py:package,rejection`
check the two transcripts and require the frozen validator to refuse.
No accepted sample; no masks, offsets, tests or registration changed.

**Stop under T0/T2.** Counter records exist. No retry, phase score,
old-law comparison, GEMM, timing, pricing or recovery. A malformed
capture is neither validation nor falsification of the conditional law.
Review-8 R4 #7–8: no reserved-key exception used, no incumbent exposed.
The P6 check is ledger coverage, not a claim about admission behavior.

## P8. Verdict: USO1 → TIME unpriced; per-page phase not identified on a fresh allocation

**Invalid capture, not a failed XOR prediction.** The first unchecked
site was ordinal 423, legacy A, page 0, byte offset 8,448. This is
where the *host guard* stopped, **not** a channel mismatch on any XCD.
After raw publication `8edbb1d3770`, the frozen `T/phase.py:decode`
rejected the quarantined bytes for missing final newline **before the
first matrix** (`T/stop.py:report`). No prefix scored or repaired. Of
42,032 forecast challenge labels and 2,512 anchor rechecks, zero were
scored. Error counts and first errors by role, page or XCD are **null**,
not zero. `G/reader-stop.json` is the refusal record.

**What the guard proves.** `T/operands.hpp:48–57` tests `captured ==
ordinal` immediately after HIP synchronization and profiler context stop.
`tools/usotail/reader.cpp:75–106` increments the atomic only at the end
of the record callback. Thus the checked count was not 423. The guard
does not log the value. The error path flushes stdout and calls `_Exit`
(`tools/usotail/reader.cpp:21–29`), bypassing the normal counter flush
(`T/operands.hpp:61`); 421 on-disk headers are **not** the callback count.
**Hypothesis, not diagnosis:** a callback may have still been writing
when the host checked. The receipt cannot distinguish a delayed callback
from loss or duplication. A future, separately registered instrument
could wait with a deadline for the exact matching callback, check its
dispatch identity, fail on gaps or duplicates, and persist the last
issued and completed ordinals even on rejection. No such change or
further device run here.

**Graph consequence.** `graph/edits/codex-chanphase-reader-stop.json`
preserves the P5 forecast and blocks `PAGE_PHASE → POW2_K_ALIAS →
L2_SERVICE → TIME`. No mechanism input to price, no measured time
delta, no zero imputation. Do **not** change the existing weights,
structural edges or patterns. No padded gates, 2×2 probe, forecast
panel, H1/H2 or product patch. The prior U16 high-bit failure remains a
different experiment; this one says nothing about physical placement.

**CPU replay.** Steering corroborates both grants at
`e43c3e8e50b:notes/claude-steer-7.md:T0.3,T1`. From `polymorphic-tensile/`:

```sh
export PYTHONPATH=tools:tools/demand
python3 -BO -m chanphase.quarantine verify 8edbb1d3770fdacc3414ec92951aa2459bfc2251
python3 -BO -m chanphase.stop
python3 -BO -m chanphase.support
python3 -BO -m chanphase.exposure
python3 -B -m pytest -q -p no:cacheprovider tools/chanphase tools/usotail
python3 -B tools/graph_core.py check
ruff check --no-cache tools/chanphase
```

30 tests passed including refusal, tamper and splice cases in
`T/test_stop.py`; graph self-check and lint passed. Stop record and
graph edit replayed byte-for-byte. No live device access in replay.

## P9. T3/T4: header-only diagnosis; P8 applies to P7, not a final item verdict

**Decision.** Steering T3/T4 (`b00f95a1c6c:notes/claude-steer-7.md:T2`)
verified P7 and permits registering **one** outcome-blind replacement.
Neither section grants a launch. P8 remains the refusal record. Its
parser stopped on file framing; no matrix or label was extracted. Keep
P7 blind until the replacement is scored. The P7 subset then gets a
single descriptive read only and cannot change the decision.

**Verified metadata.** `T/metadata.py:headers` and `G/reader-headers.json`
check all available `DISPATCH` headers and show the 400–423 window:
IDs 1 through 1,261 in steps of three, kernel 11, queue 1, agent
handle 37,188, no exceptions among 421 headers. Tag 422 was 216,064,
as expected. Neither header 422 nor 423 survived. There is no observed
ID jump, queue switch or internal launch in that prefix, but it stops
short of the failing guard. As P8 explains, **the broken invariant is
callback completion count at host inspection**, not an observed ID gap.
The leading hypothesis is an unfinished callback: the host never waits
for the atomic increment after `tools/usotail/reader.cpp:receive` writes
the metrics. Missing callbacks remain possible. Preserve the exact ID
test and never infer ID from arrival time or renumber the stream.

Replay: `PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.metadata`.

## P10. T3 amendment: request new `probe` and `acquisition` on this pin

**Scope.** Review-8 R5 #10–11 (`571a8e6b6d1`) confirmed the P7/P8
refusal. T3/T4 **amend the one-attempt rule after that refusal**. This
is not a continuation of the old ticket. Request one fresh process and
allocation on physical GPU 1 for the reader only, no GEMM or timing.
No matrix or label from P7 seen. A second invalid capture ends item 3
unpriced: two invalid captures. An error on a valid capture ends it
unpriced with the failing labels. No other replacement.

**Host change.** `T/fence.py:source` inserts `T/fence.hpp:CallbackFence`
into P5. Arm exactly the next ordinal before starting the context. A
callback must atomically claim that ordinal **once** with dispatch ID
`3i−2`, then flush before posting completion. After HIP synchronization,
wait for that exact completion **before** stopping the context (2 s
deadline). The original post-stop equality check stays. Rejection logs
issued, claimed and completed counts. Gaps, duplicates and timeout
still fail. No extra launches, dropped sites or renumbering.

**CPU evidence.** `T/test_fence.cpp:simulate` holds the 423rd increment
until the waiting host releases it. The old predicate fails at 422
completions. The fenced trace is identical to synchronous execution on
all 5,824 dispatches. This simulates a sufficient failure mode, not
proof that P7 lost no record. `T/test_fence.py` checks every decoded
synthetic matrix against the reference, source order, negative cases,
the partial diagnostic boundary and an exact unchanged prediction.
The three fence tests and the ten P1/P2 tests passed. CPU-only rebuild
as in P5, with devices hidden, workstation window 14:24:53–56 UTC,
remote window 14:24:01–04 UTC. Clean `ldd -r`; the entire device
assembly compares byte-for-byte to P5 (`G/fenced-build.json`,
`T/fenced.py:register`). `G/fenced.json` differs from P5 only in
`compiled` and `binary`. `graph/edits/codex-chanphase-fenced.json`
differs from the P5 forecast only in the plan evidence pointer.

**Protocol.** `T/fenced.py:setup,transport,execute,receipt` pins 38
inputs and uses a new exclusive archive and staging directory; same
detached transport, guards, device, two clocks and `T/run.py:validate`.
Ticket on origin before launch; raw on origin before **any** decoding.
`T/replacement.py:report` uses P1 `T/phase.py:score,decode` unchanged
and preserves the descriptive-only comparator. No law or threshold
change; the P3 rank limitation stands. No exposure of a ledger key.

**P7 remains separate.** Only after the complete replacement score is
published and reproduced can `T/diagnostic.py:once` open P7 for a single
descriptive analysis. The 1,264 newline boundaries and missing final
newline allow 420 complete three-line dispatch groups after two headers.
Discard the entire incomplete group. In an isolated module instance,
bind only the schedule to sites 1–420 (all 256 anchors and 164 subsequent
sites). Keep the decoder and scorer bodies unchanged. A synthetic test
shows the full decoder still rejects that prefix. Do not interpret the
subset as a full replay, reuse its labels or let it rescue any result.

```sh
export PYTHONPATH=tools:tools/demand
python3 -BO -m unittest chanphase.test_fence chanphase.test_readout chanphase.test_phase
```

## P11. T5 permit before launch

**Amendment, not a continuation.** T5 granted `probe` and `acquisition`
on `4c6e09ffbafef45a0a49cbdf6a9eeb35bca282e3` at 14:33:46 UTC.
`G/fenced-permit.json:approval,inputs` binds all 38 inputs. Rechecked
all 13 P10 CPU cases, both prior tickets refused for this registration.
One fresh reader, no GEMM or timing. No P7 labels or matrices inspected.
T5 leaves this no-incumbent registration on ledger 7 revision 1;
any later incumbent registration requires revision 2 (`5f05f6ef22d`),
no reservations, zero hard or soft hits, alias normalization (review-8
R6 #12) and joint disjointness.

## P12. Replacement raw publication, before decode

**T5 spent.** Ticket `640f4a1743f` on origin before the detached, locked
GPU 1 reader transport. `G/fenced-raw.json:attempts[0]` binds the P10
request to both clock brackets, exact output (5,824 checks + END),
empty stderr, exit 0 and the compressed raw bytes and SHA256. December
17, 2026, UTC: workstation 14:34:30.653253–14:34:37.885346, device
14:33:38.208106–14:33:46.014869. No conversion; authorization ordering
uses the workstation only. `T/fenced.py:receipt` accepted the envelope.
This is not a label verdict. No P7 or P10 matrix or label read yet.

## P13. USO1 → TIME unpriced: per-page phase not identified; two invalid captures

**Frozen decision.** The P10 amendment is invalid **despite** completing
the dispatch sequence. The only permitted replacement is spent. Neither
capture supplies a zero-error result or a label-error count. No third
attempt, relaxed threshold, omitted dispatch, mask change or pricing.

| Registration | Outcome | Evidence |
| --- | --- | --- |
| P1/P5 | P1 linkage refusal before READY. P5 reached ordinal 423; callback-count guard failed before copy-back. 422 tags checked; no bound PMC. | `2ed0010eb4b:G/reader-prelaunch.json`, `8edbb1d3770:G/reader-rejected.json`, `94b6d19df87:G/reader-stop.json` |
| P10 replacement | 5,824 tags checked. Complete counter structure; one metric total below the frozen minimum. | `c757f3efc25:G/fenced-raw.json`, `G/fenced-invalid.json:replacement` |

**Measurement.** `T/phase.py:peaks` requires at least 304 × 512 =
155,648 events per metric per dispatch. At ordinal **5,436**, a stripe
on **C, page 120, byte 431,020** within the page, `TCC_REQ` totals
**140,158** (15,490 short): 19,954 on each of XCDs 0–6 but just 480
on XCD 7. `TCC_READ` totals 159,328, with 19,916 on each XCD. This is
the sole below-floor metric among 11,648 matrices. The counts do not
identify why. This is not a callback timeout, a demonstrated channel
mismatch or grounds to exclude C after seeing the data.

**Replay.** `T/invalid.py:report` requires the P10 scorer to raise
`fewer events than reader loads` and `T/invalid.py:counts` checks every
P1-decoded matrix for total support, not a label score. Both outputs
reproduce with `PYTHONPATH=tools:tools/demand python3 -BO -m chanphase.invalid`.
`graph/edits/codex-chanphase-fenced-stop.json` preserves the exact P10
prediction, with null label and time measurements. Do not infer zero
cost, install `PAGE_PHASE`, or open the T13 gates. No incumbent exposure,
GEMM timing, product fix or recovery pattern. P7 descriptive analysis
remains sealed: the published **score** required by `T/diagnostic.py:once`
does not exist. P13 is an invalidity record, not that score.

## P14. Refusal checks and exposure scope

**Verified.** `T/test_invalid.py` tests the difference between a clear
peak and sufficient counts. Even at 100% peak share, a one-event deficit
in either metric raises the frozen error. The count audit rejects missing,
extra and malformed rows and refuses to invent a failure on a complete
synthetic stream. The P13 replay matches `e288d1b1890` byte-for-byte
under optimized Python. All 36 `tools/chanphase` and `tools/usotail`
tests passed with the P8 command; graph self-check and lint passed.

**No incumbent keys.** T5 leaves the reader on ledger 7 revision 1.
I compared `graph/steer7/exposure-ledger.json:keys` at `22a3ab2d44c`
and `5f05f6ef22d`: canonical `tools/graph_origami/evidence.py:encode`
digests match for both `hard` (`00526ad84002…`) and `soft`
(`d34e6c2fcd47…`). Review-8 R7 #15: a host library digest is not a
device mapping digest. No index, alias, soft hit or reserved key needs
admission here. Review-8 R7 #11 independently reproduced the device
assembly comparison and checked P11 (`d5eb48ecd3e:notes/codex-review-8.md`).

## P15. Independent verdict check

**Verified by review-8 R8 #16** (`b40a361ee4a:notes/codex-review-8.md:R8`).
The independent `tools/codex_review_pages8.py:receipt,histograms,invalid`
at that revision found exactly the P13 shortfall, with neither a missing
XCD nor a duplicate coordinate, and verified both P13 digests. Its
`--invalid` mode verifies **refusal only**. R8 ran 33 tests at P13;
P14 added three. Both P8 and P13 stand. I also rechecked the issued
lines against the original steering text with `tools/kstart/worker.py:authorize`
and P11's `approval.checked` time; both matched. No published score
exists to open the unbound P7 file for label analysis.

## P16. P10 descriptive (support-restricted) — rule before the one look

**T6 accepted P13 and released GPU 1.** No third attempt. P7 stays
sealed. T6 permits one CPU-only description of the P10 bytes, **not**
a rerun of the registered test. The motivation is to direct future
instrument work. This rule is post-refusal; it cannot change P13,
estimate a time effect, validate the reader, or authorize T13.

**Restriction.** Keep a page iff its anchor **and every site** meet
304 × 512 events globally per dispatch on **both** metrics. `G/fenced-invalid.json`
fixes the excluded set: **C page 120**, including all 20 dispatches
at one-based ordinals 249, 1,140, 5,433–5,449 and 5,817. No selection
on any label, confidence or error. `G/p10-descriptive-plan.json` pins
that exact set, original P1 law, P10 forecast, raw bytes and P13
refusal. No descriptive result is in this commit.

**Mechanics.** `T/descriptive.py:once,retained,describe` requires
this registration on origin, makes a single exclusive opening record,
and applies the original full-stream decoder. It rejects any different
support failure. Only in a private instance of P1, bind the retained
schedule and dense indices for its anchor arrays. C pages 121–127
become indices 120–126; each page keeps its own anchor and its original
within-page offsets. No scorer code changes. Preserve the exact scorer
counts and first errors and also map witnesses back to original
ordinals and pages. Expected support: 255 pages, 5,804 dispatches,
2,040 anchor labels, 41,888 challenge labels and 2,504 anchor rechecks.
All three **synthetic** `T/test_descriptive.py` cases passed (whole-page
exclusion, adjacent-page error preserved, extra exclusion refused).

## P17. P10 descriptive (support-restricted)

**Descriptive only.** After `ba04e36be21` was on origin, the one
authorized CPU look used `T/descriptive.py:once` on the P10 stream.
The P16 rule removed C page 120 in full. `G/p10-descriptive.json:scorer`
reports the following for the 255 retained pages. No labels from P7.

| Role | challenge | challenge_wrong | anchor_recheck | anchor_recheck_wrong | dominance_failures | unscorable |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A | 11640 | 0 | 688 | 0 | 0 | 0 |
| B | 9376 | 0 | 568 | 0 | 0 | 0 |
| C | 20872 | 0 | 1248 | 0 | 0 | 0 |
| Total | 41888 | 0 | 2504 | 0 | 0 | 0 |

`first_errors: []`; `original_first_errors: []`. Minimum distinct
channel labels per retained page and XCD: 16. Minimum peak shares:
`TCC_READ` 0.976706827309237, `TCC_REQ` 0.9748471790760598. Result
SHA256 `ec7c12c66f288ad9196f6c4efa2fb049fba2c034958cb284bc1f0dada154f817`.

**Interpretation.** No disagreement observed on this subset. That makes
reliable counter capture worth addressing before changing the low-bit
law. It says nothing about the excluded page, other allocations,
unsampled offsets, physical page placement or performance. P3's rank
and common-law limitations remain. This subset was defined **after**
the full capture failed. It is not a held-out pass or a second chance
to open the graph path.

## Final verdict and what would move the answer next

**USO1 → TIME unpriced on MI300X: per-page channel phase not identified.**
Two invalid captures: P5 callback-count guard at ordinal 423/5,824;
P10 `TCC_REQ` support below floor at ordinal 5,436/5,824, localized to
XCD 7 (P13). Neither is a verdict on the law. Review-8 R8 #16 verified
P13; steering T6 accepted it. `PAGE_PHASE` is not installed, and no
change is made to `POW2_K_ALIAS → L2_SERVICE → TIME`, the incumbent
kernels or the bitwise guarantees. No GEMM, time measurement, cost
estimate or recovery to hand off. The following are proposals only:

1. **Pre-register bounded support recovery.** Keep the P10 callback
   fence. Only a below-floor count on either metric may trigger another
   read of that same site in the same process and live allocation. Fix
   the limit in advance, retain every attempt and take the **first**
   fully supported sample, never the best label. Invalidate for short
   support only if all allowed reads are short. Identity failures,
   malformed records and actual label errors still stop immediately.
2. **Prefer measuring the addresses the price consumes.** On the live
   natural and padded A/B buffers, measure every address of each
   first-wave workgroup's first DepthU chunk at its actual K start.
   Use the page law as a cross-check, not as an extrapolator. This
   removes dependence on the P3 rank gap (16/256 pages individually
   spanned all 19 bits; 136/256 never separated bits 8 and 17).
3. **Only a fresh zero-error result can resume T13.** Then, with new
   approvals: padded bitwise gates, the 2×2 contention probe, a freeze
   of stock/ext/ext+alias/zero, and one held-out test on fresh bodies.
   Pin ledger 7 revision 2 or later, require zero hard and soft hits and
   joint disjointness including aliases. All comparisons keep the same
   tuned incumbent; no search, substitution or fitted test constants.
