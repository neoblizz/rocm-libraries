# Phase 7 review: what can the optimization graph predict on new kernels?

Paths are relative to `polymorphic-tensile/` unless stated otherwise.
V = verified at a commit, D = CPU derivation, M = peer measurements,
H = hypothesis. This review never authorizes launches, selects kernels,
fits prices or changes the structural graph. The admission rule is in
`graph/edits/codex-review-8-admission.json`.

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
