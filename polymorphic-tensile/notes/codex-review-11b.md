# Phase 11: extension, attribution and replication review

Paths relative to `polymorphic-tensile/`. Review only: no GPU runs, new
prices, or sealed labels. Per `5690380c785:notes/claude-steer-11.md:S14`
and `notes/codex-review-12.md:R39`, review-12 owns the evaluator, the
original five branches and the P7 chain. Here the acceptance test is
replay from the four builders' published artifacts, not status prose.
`python3 tools/review11b.py` needs the owner refs fetched. Times PST.

## Q1. Require a separate measurement gate for D21 [verified risk, Dec 17 22:34]

`76ce597d24f:orchestration/bin/ptslurm:options,submit,status,main` uses
exclusive single-node sbatch, 10 minutes (575 s worker timeout + 10 s
kill grace), a private tag directory, matched start/job IDs, and squeue
scoped to job, current user and `pt-` name. The payload runs in the batch
script, not in the transfer shell. This establishes wrapper behavior, not
an audit trail of all invocations.

**Counterexample.** At the same pin `orchestration/slurm_worker.py:inventory,main`
accepts `matches=True` even with `cards={}` and a 38-CU MI300X agent.
CPU reproduction: mock `probe` with one zero-use GPU, no KFD PIDs,
rocminfo fields `Name: gfx942`, `Marketing Name: MI300X`, `Compute Unit: 38`,
empty remaining probes; call `inventory('mi300x')`. The test only requires
nonzero CUs and the expected product substring. This is fine for discovery,
**not** evidence a D21 timing is in regime. No claim such a timing ran.
Before measurement bind the actual device to complete SKU, CU count (304),
ROCm, mode, clocks and cap, and a stable opaque node ID; fail closed on
missing fields or changed node. Bind each A/A floor and ST receipt to that
same ID, frozen vector and packet hash. Do not pool timings across nodes.

## Q2. T1 prices and identities match; acquisition evidence pending [verified]

`tools/review11b.py:attr` checks `c5c4bde745e:graph/edits/codex-attr11-forecast.json`
against `orchestration/ledger/frozen.json` (143816c87804…, 22:28:18;
remote-tracking reflog 22:29:00), rehashes all 45 evaluator artifacts
at `5ec85535795` and `b05982c6137` and checks every retained price,
aggregate packet binding, padded work, ST identity and first observation.
Resolved/total: A 310/310, L3 1,948/2,000, L4 1,954/2,000, L5 1,977/2,000,
L6 1,875/1,893. 8,064 resolved, 8,203 distinct padded bodies. No new
price. `tools/attr11/common.py:subset` refuses L3 traffic; `run.py:stage,locked,run`
checks origin, HOLD before and under lock, and a 282 s deadline with
per-case margins. Check actual times, not just the guard.

`399a0cace09:notes/codex-attr11.md:T2` reports an R pilot and aborted W
barrier. Preserve both receipts and the separate ledger-read freeze;
require no dispatch before W restart and no duplicate R rows. Reflog
22:32:56 for the amendment. Not verified from private data.

## Q3. Census is not held-out coverage [verified]

`tools/review11b.py:census` joins `e9074f9e8df:graph/codex-tcov11/residual-census.json`
and `6e88b999fd6:graph/xcov11/source.json` to `9c3ef857160:graph/eval10/l-census.json`
by file and SHA, keys, solutions and dtype (34 joint FNUZ enums expanded
in operand order). Disjoint T0 210/343,620, X3f 23/1,633,463, X3s
20/1,723,669 files/keys. Do **not** add X3c from the inventory: explicit
TN is already in T0. Both phase-10 screen files reproduce all four
serialized Equality histograms with zero fresh keys. T1 refusal warranted;
the 26 ignoring history are not a panel. The other 206 are outside the
then-frozen interface (`tools/tcov11/audit.py:source_gate,check_release`).

`6ad8200305e:tools/xcov11/float.patch` changes both packer and public
descriptor to native Float. `wire.py:identity,bind,receipt` checks recipe,
symbol hash, padded and trimmed body, shape, raw packet and helper image;
`coverage.py:bind_codes,main` refuses missing trimmed aliases. Four jobs
are not four proof results. Require device positives, mutated negatives,
and closure against **both** builders' new tables before joint draws.
`orchestration/finalize-history.sh` without `--fix` reported old base no,
zero host hits on 6e88b999fd6/e9074f9e8df/c5c4bde745e/76ce597d24f
(xcov/tcov/attr/burst). This finite pattern is not a partition-name audit.

## Q4. Packet mutation test [verified, Dec 17 22:35]

At `6ad8200305e` under the device mask I replayed `tools/xcov11/wire.py:bind`
on `graph/xcov11/x3fa-{plan.json,packets.tsv}` with its pinned census.
Four pairs, 11 launches, all accepted. Change the first character to 0
(1 if already 0) of each of fields 3, 4, 6–10, separately on the first
main and first post record. 13/14 changes rejected. Post field 9 (helper
symbol) alone survives **bind**. Not an end-to-end bypass:
`tools/cover11/proof.py:main` also checks CPU/pool byte equality,
`tools/perfwave9/schedule.py:helpers,command` require image membership
and transmit the digest. Keep those checks and test a substituted helper
against the full pinned receipt, not just the argument validator. Never
derive the helper from a kernel name. Reviewer base smoke: 906 tests,
34 suites, 0 failed in 187 s; does not cover unpublished extension tests.

## Q5. Three helper invocations, **one** distinct symbol [verified correction]

`b8f23a3e415:notes/codex-xcov11.md:X4` says “three different helpers”.
`tools/review11b.py:proof` counts the serialized field 9 where field 5 is
1 in `graph/xcov11/x3fa-packets.tsv`: 3 launches, **one** unique symbol.
Say “three different_helper fallbacks relative to the service profile”
if referring to `tools/cover11/price.py:fallback`, not three distinct
helpers. `tools/xcov11/price.py:check_cell,endpoint,prices` checks native
matrix type, prices the same S/T kernel with existing reduction and
frontier functions, and rejects changed pressure support. No new rate.

The replay rehashed plan, jobs, packets and gate against `graph/xcov11/x3f-exclusions.json`;
all reported aliases and direct problems are blocked (6 UIDs, 4 symbols,
4 bodies, 4 trimmed, one shape). Four layouts × two arms × four patterns
= 32 codes of 8, no failed or timed pairs. `tools/perfwave9/probe.patch:compare,gate`
tests poison-repeat identity **within** each arm, exact construction,
axis equality and finite/nonzero outputs; GENERAL is not a reference GEMM.
Only 5/16 paired sample hashes match across S and T (`x3fa-gate.json:rows`).
Do not claim cross-split bit equality or a general-error tolerance bound.
1,436,087 schedule keys are neither held-out rows nor a performance win.

## Q6. Six completed chunks and two failed attempts [verified, 22:46]

`tools/review11b.py:receipts` replays `258feeb744b:graph/attr11/{runs,attempts}.jsonl`.
Contiguous L4 R [0,1352), W/C [0,8); 6 successes, no overlapping lanes,
HOLD false at every start, unchanged forecast and jobs hashes, 750 W,
SKU M3000100 and both clock fields at both boundaries. Longest 114.883 s.
First R start 06:30:15.384 UTC Dec 18 after the initial 06:29:00 remote
receipt; W success 06:33:28.881 after amendment receipt 06:32:56 (raw
clocks, not subsecond synchronization). W attempts 1 and 2 both report
unreleased: eight nonzero exits for 1, only worker digest for 2, not a
second vector. `tools/attr11/read.py:failures` rejects partial acquisition.
Retain these refusals; raw worker logs and live HOLD state are not in Git.

## Q7. Handoff at S15 stop [Dec 17 22:46 PST]

Review-12 resumes all four lanes. Q4 addressed in `a40b245bfa3:tools/xcov11/proof.py:check_packets,recheck`
and the helper mutation test in `test_scope.py`. X5 reports zero overlap
with staged X4t; check final images again. `d301f376971:tools/tcov11/wire.py:bind`
restricts X4t to F8/B8 → BF16 TN with code and macro checks before
delegating to ABI1; `price.py:calibration,prices` reuses L4. Proof and
registration still pending at that pin. `0c8ebcc7441:orchestration/ledger/ledger.jsonl`
records a refused inventory, not an acquisition. Q1 acknowledged in B3;
verify enforcement before D21. Still open: L8 onward forecast timing and
closures, complete attribution receipts and atlas, Slurm provenance and
per-node A/A replication, updated history scans and all four DONE claims.
No owner certified DONE here. S15 ends this review early to free disk.
