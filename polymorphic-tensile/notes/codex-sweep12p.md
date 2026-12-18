# Pool coverage, December 18, 2026 (PST)

## P0 — claim and commands to steering, before selection

For each P01, P02, … independently, test whether the adopted P1 price
beats zero on fresh same-incumbent graph edits on the eight-device MI300X
pool. Difference of median absolute ln(T/S) errors (P1 minus zero),
all first passes including unresolved, 10,000 paired body resamples in
plan order, seed 12100 + decimal batch number; pass only if percentile
97.5 < 0. F0 comparator; sign hits, precision including unresolved calls,
recall, file and GA × direction × dtype breakdowns descriptive. No pooling
with other machines or retesting failed primaries. No model changes.

Proposed commands from project root, with dxg masked locally: sweep12p
register P01 → push → eval12.pool blind and audit → push → eval12.forecast
(P1 671aebfb541 only) and release → orchestration/bin/ptq freeze → push
→ after ≥60 s eval12.timed via ptpool, lanes 0–7, ≤300 s chunks,
yield to HOLD, ≥4 GiB free → eval12.audit seal → push hash only →
D17 reveal, score and coverage → push. Adapters and literal invocations
to follow. Same contract for subsequent batches, each registered on origin
before gate. Next queued: P01, then P02 subject to fresh supply.

Baseline: eval12 E32 (3e643592217, graph/eval12/mi300x-coverage.json),
20,371 first passes in 143/859 files. Steering S17 reports only one
uncovered file in the old fresh frame; no assumption that it hashes to
this half. Require frozen bindings for any new regime. No file released.

## P01 registration — 07:17, no prices or labels

ACK sweep12s S0: use exact census key bytes; earlier origin claim wins,
pool priority on simultaneous conflict, quarantine overlaps before live
admission. No S plan on origin at draw. P01 plan f4d35514793d,
packets a09849dd8946, jobs 55dc64197dee, screen 0052b757a37b
(graph/codex-sweep12p/p01-*). 22,757 eligible X1 leads → 1,200
distinct incumbent bodies in 34 already-covered files; seed 12101,
cap 80/file. tools/sweep12p/register.py:closure,draw,register checks
E4 and SG2 plus all five eval12 plans over eval12.history's post-L15
catalog, then rotates files and within them GA × direction × input and
output type. X4e singleton hashes to 1, but eval12 E33 establishes no
binding in P1. No implicit zero. Next queued: P02, same contract.

Commands from project root, with PT_POOL_HOST set privately. First SSH
pack failed under root UID mapping before registration. Use the same
dxg-null bind preserving caller identity for SSH as in eval12 E5.
Blind: all lanes, checks tools/eval12/pool.py:pci,run,audit plus E6.

    git fetch -q origin
    tools/sweep12p/mask.sh python3 -B -m sweep12p.register P01 --write
    # commit and push registration; check peer, HOLD, free disk
    tools/eval12/transfer.sh launch blind P01 1
    tools/eval12/transfer.sh fetch blind P01 1
    tools/cover11/cpu.sh python3 -B -m eval12.pool audit P01 ~/pt-data/codex-sweep12p/p01-blind1 --write

## P01 admission and P02 registration, 07:19

P01 gate 694961839dbc (registration 1d366501400): 1,200/1,200,
151 batches, eight clean exits, no timed slots, 1002:74a9:00 on all
eight devices (p01-gate.json:pci,run,rows). P02 repeats P01 commands
with seed 12102, 15,640 leads net of P01, 1,200 disjoint in 34 files,
plan 4be75235c394. Next P02 admission and P03 registration.

    tools/sweep12p/mask.sh python3 -B -m eval12.forecast P01 --write
    tools/sweep12p/mask.sh python3 -B -m eval12.release P01 --issue
    orchestration/bin/ptq freeze graph/codex-sweep12p/p01-release.json

### D18 and R49 — ratification before any prices or timings

D18 arrived during P02 publication (07:19:14 steering, push completed
07:19:40); P01 registration predated it. Neither original registration
was under the new shared flock. Both admission commands checked the S
branch had no plans. Before timing, under the shared sweep12-register
lock, fetched all four tips, reclosed all five identities jointly over
both unchanged registrations and published p01-d18.json (2,400 rows).
This is a supplementary ratification, not a backdated lock claim. No
redraw or substitution. All further registrations under that lock through
push; rerun sweep12p.register GROUP --check before live admission.
R49 acknowledged. The initial P01 publication lookup used eval12 rather
than this branch and failed before price execution; corrected the origin
witness lookup in tools/eval12/forecast.py:publication.

## P01 forecast freeze and P02 admission, before timing

07:21:34 steering ACKs P0 as standing contract and ratification
283166c7c41. P02 gate 860880a164a1: all 1,200 admitted in 153 batches,
same PCI and runtime checks as P01 (p02-gate.json). P01 prices
ad348d2b10cc, release 8a35862531e8 (30 P1 and 28 F0 gain calls),
graph/edits/codex-sweep12p-p01.json:predicted_delta. Next P02 timed
after its own freeze; P03 D18 registration in preparation.

    # after freeze push + >=60 s, HOLD clear, disk check
    tools/eval12/transfer.sh launch timed P01 1
    tools/eval12/transfer.sh fetch timed P01 1
    tools/sweep12p/mask.sh python3 -B -m eval12.audit seal P01 ~/pt-data/codex-sweep12p/p01-timed1
    # push canonical digest before disclosure, then D17
    tools/sweep12p/mask.sh python3 -B -m eval12.audit reveal P01 ~/pt-data/codex-sweep12p/p01-timed1
    tools/cover11/cpu.sh python3 -B -m eval12.score P01 --write
    # commit score, then update ledger
    tools/cover11/cpu.sh python3 -B -m eval12.coverage --sweep12p --write

## P02 forecast freeze, before timing

Identical commands with P02/p02. Prices efb75e62b9e1, release
0b5d39d3c7f6, 32 P1 and 30 F0 gain calls. P01 freeze 14f4b5c75b6
pushed 07:22:11 PST. tools/sweep12p/chunk.sh timed P01 wraps the
above transfer and seal with a 62 s origin-push guard. P02 queued next,
then P03 gate after locked registration and a fresh peer recheck.

## P03 registration and D19 ACK

P01 was first dispatched after the 07:22:53 instruction and the next
sweep push (078e6cd245c at 07:23:12 PST). **P01 and P02: D19 not
computed**; both frozen release method lists contain only F0/P1/zero,
irrespective of the raw endpoint bills. Do not amend. Starting P03
publish the unchanged builder's F2+GA3 and Fp8 contrasts on GA3 additions
at freeze. D19 per batch and running pool only, plan order then batch
number, current seed, same paired statistic on the frozen long subset.
See tools/eval12/score.py:long_secondary. P02 is queued after P01;
P03 next blind. Same commands as P01 with panel and suffix replaced,
now under flock from origin fetch through registration push; additionally
run tools/sweep12p/chunk.sh blind P03 for the D18 recheck and E6 steps.

## P01 receipt only

Timing revision 078e6cd245c; p01-commitment.json:labels_sha256
a4ec0b2e428679885460606d3f05438c5dcae813dc4c9e7f01dd6e9010f807c5.
P02 queued at efb9a6536da. P03 plan 92565f3353d5, 1,200/34, seed 12103.
D19 clarification: steering's own S18 push 67f195bae66 was at 07:23:53,
after the P01 dispatch, so P02 is first after that push. Both not
computed as instructed at 07:24:57. Publish the signed-off builder's
S F0 in cycles for GA3 additions in the release itself starting P03.

## P01 measured — primary passes, signs do not improve

Seal 2e25e6cb662, disclosure 9b3b882a01a. p01-score.json:primary,
secondary,overall.methods.P1.signs,windows (1caf7784db35): 1,200 first
passes, 121 repeats. P1 − zero −0.31501 [−0.34021, −0.28620]; F0 − zero
−0.29783 [−0.32264, −0.26781]. P1 strict hits 1,123 versus always-slower
1,130; all-call precision 10/30, recall 10/48. Not a sign win. Pool
07:23:35–07:24:56 PST, 821 active-window samples: idle 8.58%, mean
busy 25.81% (misses 60%); different ptq lock window 82.93 s, 4.40%
idle. Not whole-day utilization. coverage.json b43be131fd59: 21,571
distinct first passes; still 143/859. Masked adapter tests 46 passed.

## P02 receipt only and R50

efb9a6536da, p02-commitment.json:labels_sha256
47f2c791452f42778246a9f7ad6cff255d0e3e00d59cf69eb140caa34d98723f.
P03 initially stopped before blind staging (unpublished P01 reveal
commit); retry from published 27a1c5edd44, no veto or changed job.
07:27:09 D19/R50 supersedes the running contrast: X1 scalar fp8 GA3
1→2 only, inclusive 262144 S F0 cycles, both frozen arms required.
Descriptive batch interval only at n ≥ 10. Single 15:00 PST pool test
in batch then plan order, seed 12199, descriptive below 32. P03 onward.

## P02 reveal · 07:28:34 PST

Score 764278dbf52a, 1200 first passes, 122 repeats. P1 − zero -0.33513 [-0.35787, -0.31511] (improved); F0 − zero -0.31633. Strict hits 1132, precision 7/32, recall 7/37. D19: {'status': 'not computed: F2+GA3 not in frozen release'}. 2 revealed batches, 2,400 fresh kernels; union 22,771 in 143/859 files. P02 07:25:18.802–07:26:43.638 PST: idle 13.39%, mean busy 24.91% (6632 active lane samples).
Next: P03 admission; P04 queued for D18 draw.

## P03 gate · 07:28:34 PST

Gate 703ed12e906b: 1200 pairs admitted in 152 batches; 8 PCI witnesses. No timed slots.
Next: P03 freeze next; P04 queued for D18 draw.

## P03 freeze · 07:29:21 PST

P1 freeze 5a71116531d6, prices 51ed7ec7b2b6; 14 gain calls, 506 GA3 addition bills. Not yet timed.
Next: P03 timed next, P04 registration pending; R52 and utilization directive acknowledged.

## Supply warning to steering (07:29 PST)

After P03, reclosure against origin using tools/sweep12p/register.py:closure,
remaining (counts per class not additive; leads/components/problems/files):
X1 7941/5681/6374/34; X3f 6850/525/6850/1; X2v 2753/110/2148/2;
X2i 70/3/70/2; X2g, X3s, X4t/p/m zero. X2 is **before D27**. At this
rate X1 will likely run low within a few more batches. Request additional
frozen supplies; no predicate or exclusion relaxation. Increase limit to
2,050, cap 160/file from P04: ~2.29 kB/row kernel directory (P03), so
4,800 rows would violate the 5 MB per-artifact gate and risk the 280 s
pool wrapper. Do not interpret idle under HOLD as GPU utilization.
tools/sweep12p/publish.sh wraps the same commands for each stage; its
register operation holds the D18 lock through the push. Subsequent plans
report counts in history.remaining. Second masked smoke 45/45, 1603 tests.

## P04 register · 07:31:01 PST

D18 plan 1bc4bc820049, seed 12104, 2050 in 34 files. Screen 2e62d771efd0: 2050 components, no collisions. Remaining component upper bounds (X2/X4p/t pre-D27): x1 3082, x2g 0, x2i 3, x2v 97, x3f 521, x3s 0, x4m 0, x4p 0, x4t 0.
Next: P04 blind queued after P03; P05 D18 registration next.

## P03 seal · 07:32:27 PST

Timing d53750ba4e48, canonical label SHA-256 4ff652dca212cbfbb9fe2e8e5ed3d177f0fcf1a07ee95054b90858df93201dfd. No disclosure.
Next: P04 live gate queued; P05 takes new X4e/p bindings first. F1 acknowledged.

## P03 reveal · 07:33:11 PST

Score 6c0ccb357fcc, 1200 first passes, 123 repeats. P1 − zero -0.40338 [-0.43141, -0.37306] (improved); F0 − zero -0.38342. Strict hits 1178, precision 1/14, recall 1/4. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.10199169755545227, 'interval95': [-0.14449303412282835, -0.03346166180564754]}, 'n': 25, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 3 revealed batches, 3,600 fresh kernels; union 23,971 in 143/859 files. P03 07:30:55.958–07:32:16.604 PST: idle 10.61%, mean busy 25.66% (6304 active lane samples).
Next: P04 gate then freeze; P05 D18 draw with cov12 Equality.

## P04 gate · 07:33:48 PST

Gate 0ce2909a8c7d: 2050 pairs admitted in 196 batches; 8 PCI witnesses. No timed slots.
Next: P04 freeze next; P05 Equality registration under D18.

## P05 mixed binding contract before draw

Claim unregistered 8–b supply per sweep12s S3 ce9e73739f5. S01
remains fully excluded. Under D18 use all fresh C3 X4e/X4p rows from
0–b first, then ≤1,400 X1 across remaining six lanes. C3 pin 4f8659fc5d8;
tools/sweep12p/equality.py:supply,route checks builder freeze, supply,
route and both P1 digests, then runs only that adapter in the archived
671aebfb541 tree. P1 GA2-other = F0. Placement fixed before admission;
same lane per pair and repeat. No D19 on Equality. F1 requested after
held-out work; no counter run authorized here. P04 next timed.

## P04 freeze · 07:35:30 PST

P1 freeze af71479a7a0f, prices cb2d595e3f9f; 16 gain calls, 910 GA3 addition bills. Not yet timed.
Next: P04 timed then P05 gate; Equality first.

## P05 register · 07:36:24 PST

D18 plan cca5900880ce, seed 12105, 1412 in 63 files. Screen 79e8c171a1c1: 1412 components, no collisions. Remaining component upper bounds (X2/X4p/t pre-D27): x1 6268, x2g 0, x2i 3, x2v 137, x3f 841, x3s 0, x4m 0, x4p 1, x4t 0.
Next: P05 mixed gate queued after P04 timing; P06 next.

## P06 register · 07:37:48 PST

D18 plan c881751444a2, seed 12106, 2050 in 57 files. Screen 309780838b97: 2050 components, no collisions. Remaining component upper bounds (X2/X4p/t pre-D27): x1 3596, x2g 0, x2i 3, x2v 131, x3f 834, x3s 0, x4m 0, x4p 1, x4t 0.
Next: P05 gate follows P04; P06 gate queued after P05.

## P07 contract supplement before draw

S4 090f9781387 releases only c-digit X4e in addition to S3. Accept
under D18. X2v 9,277 and X2i 99 CPU D27 leads pass all endpoints,
before partition/closure (x2*-d27.json; tools/cover11/cpu.sh with
tools/eval12/selector.sh EXT then python3 -B -m sweep12p.preflight EXT
--write). After Equality, include X2i, X2v and X3f in that order, ≤160
each, then up to 245 X1 per remaining lane. Same P0 and R50 contracts,
one ABI per lane, no price selection. P04 release issue initially refused
an uncommitted pool adapter; no changed prices, issued after commit.

## P04 seal · 07:39:09 PST

Timing c9e1ba5bafb6, canonical label SHA-256 dc1ed682f034487d1baa6b666b1f5317aa96190caf205882e84d454ba0821b9a. No disclosure.
Next: P05 mixed gate, then P06 blind; P07 preview pending.

## P04 reveal · 07:39:38 PST

Score fa3dd94eaa68, 2050 first passes, 205 repeats. P1 − zero -0.38051 [-0.39950, -0.36195] (improved); F0 − zero -0.36007. Strict hits 2027, precision 0/16, recall 0/2. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.09383894602834997, 'interval95': [-0.12495333653644153, -0.04387062541858731]}, 'n': 41, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 4 revealed batches, 5,650 fresh kernels; union 26,021 in 143/859 files. P04 07:37:11.856–07:38:52.898 PST: idle 8.45%, mean busy 31.17% (7896 active lane samples).
Next: P05 mixed forecast next; P06 blind queued.

## P05 gate · 07:40:33 PST

Gate c136b9d0fa61: 1412 pairs admitted in 147 batches; 8 PCI witnesses. No timed slots.
Next: P05 C3 freeze next, P06 blind queued, P07 typed intake.

P05 forecast attempt stopped before output on missing equality-dense.json.
Add the two required dense manifests from the pinned tree to the export
(tools/tcov11/dense.py:screen,TARGETS). No changes to any price or job.
P06 initial staging refused an unpublished tip before dispatch; reran on
published eadec9b3371. R55–56 and D24 ACK. C5 requires a new frozen offer.

## P05 freeze · 07:42:25 PST

P1 freeze 09c9fa59e0a5, prices 72ebeba4a623; 20 gain calls, 626 GA3 addition bills. Not yet timed.
Next: P05 timed after P06 blind; P07 S4 intake queued.

## F1 exposed counters only — preregistration, D24

graph/codex-sweep12p/f1.json:panels enumerates **only** P01–P04,
5,650 revealed first passes in plan order. No inference, labels,
price change or coverage. Separate F1 ledger tags. For each contiguous
32-row chunk, lane = position mod 8, up to 4 rows/lane, same ABI1
binary and both arms in gate mode. Three passes R,W,C (frozen names and
expressions in f1.json:metrics,definitions from attr11/common.py:METRICS,
ga3_10/clock_run.py:SCHEMA; TCP and TCC/EA, SQ waves and busy CU cycles,
GRBM activity per XCC). Dispatch times from counter CSV. No selection
by result. Pilot P01 R offset 0 first. Original probe gate includes fill,
compare and copies, not timed ABBA. Use serialized geometry and order
only; refuse ambiguous dispatches. Check HOLD, disk, ptq and D13;
56 s timeout + 3 s kill guard; yield before next chunk to eligible
held-out work. Commands (project root, private alias as before):

    tools/cover11/cpu.sh python3 -B -m sweep12p.filler plan
    orchestration/bin/ptq freeze graph/codex-sweep12p/f1.json
    # commit, push, then stage; >=60 s before launch
    tools/sweep12p/f1.sh stage
    tools/sweep12p/f1.sh launch P01 R 0
    tools/sweep12p/f1.sh fetch P01 R 0

P05/P06 held-out work has priority. P05 C3 forecasts came from the
pinned binding export with both dense manifests; no helper substituted.

## P06 gate · 07:43:09 PST

Gate 1e044f3d8a8d: 2050 pairs admitted in 195 batches; 8 PCI witnesses. No timed slots.
Next: P06 forecast and freeze during P05 timing, then P07 registration.

S6 c5ddf39cd5f releases remaining c–f unclaimed files: take under D18
from P07, keep every S01 row and alias excluded. F1 initial staging
refused the default eval12 witness before dispatch. Resolve the hash
against this sweep's branch explicitly; unchanged F1 roster and metrics.

## P06 freeze · 07:44:10 PST

P1 freeze 0f7006436afc, prices 2c354f56903e; 21 gain calls, 783 GA3 addition bills. Not yet timed.
Next: P06 timed next after D13; P07 registration queued.

## P07 register · 07:45:42 PST

D18 plan 2cedd965ae58, seed 12107, 1304 in 73 files. Screen 4052935da100: 1304 components, no collisions. Remaining component upper bounds (X2/X4p/t pre-D27): x1 5811, x2g 0, x2i 0, x2v 54, x3f 948, x3s 0, x4m 0, x4p 1, x4t 0.
Next: P06 timed after P05. P07 mixed gate next; F1 at gaps.

## P05 seal · 07:46:01 PST

Timing 593283b3969e, canonical label SHA-256 6e44b69b113d57ed8b566963398e05008cb04357f68985bb0f2048325047965d. No disclosure.
Next: P06 timed, P07 blind queued next. F1 staged.

## P05 reveal · 07:46:22 PST

Score de2f311dea46, 1412 first passes, 144 repeats. P1 − zero -0.34814 [-0.36871, -0.32682] (improved); F0 − zero -0.33443. Strict hits 1369, precision 2/20, recall 2/15. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.09463450995504327, 'interval95': [-0.1399206158384033, -0.00408711060836435]}, 'n': 25, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 5 revealed batches, 7,062 fresh kernels; union 27,433 in 149/859 files. P05 07:43:55.082–07:45:53.389 PST: idle 19.42%, mean busy 19.15% (9248 active lane samples).
Next: P06 timed, P07 blind queued; F1 pilot at next gap.

## P08 register · 07:47:41 PST

D18 plan 48eea5df5fb0, seed 12108, 1683 in 67 files. Screen 96a66e5ffd86: 1683 components, no collisions. Remaining component upper bounds (X2/X4p/t pre-D27): x1 3853, x2g 0, x2i 0, x2v 0, x3f 781, x3s 0, x4m 0, x4p 1, x4t 0.
Next: P06 timed; P07 mixed gate after F1 pilot; P08 queued. R57–59 ACK.

## P06 seal · 07:48:34 PST

Timing b243918709e8, canonical label SHA-256 25d3483b9cbbedbbd0b87eb85bec039e87854846eea93e38d1c5835830a7baeb. No disclosure.
Next: F1 pilot then P07 blind and P08 blind.

## P06 reveal · 07:48:58 PST

Score e4838b7f1adf, 2050 first passes, 207 repeats. P1 − zero -0.37438 [-0.39501, -0.35795] (improved); F0 − zero -0.35993. Strict hits 2021, precision 0/21, recall 0/3. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.07954694242309292, 'interval95': [-0.12041898354619864, 0.04283386758596418]}, 'n': 14, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 6 revealed batches, 9,112 fresh kernels; union 29,483 in 149/859 files. P06 07:46:23.186–07:48:26.289 PST: idle 11.59%, mean busy 23.63% (9624 active lane samples).
Next: P07 blind and P08 blind; F1 preemptible filler.

## P07 gate · 07:51:01 PST

Gate 0de9cdc653eb: 1304 pairs admitted in 120 batches; 8 PCI witnesses. No timed slots.
Next: R60–61 ACK. X2 excluded from D19. P07 forecast then P08 gate.

## P07 freeze · 07:52:26 PST

P1 freeze 64eb818aaa33, prices eb52594b7123; 39 gain calls, 343 GA3 addition bills. Not yet timed.
Next: P07 timed next after D13; P08 gate; P09 C9 intake.

## P08 gate · 07:53:07 PST

Gate 677a49f30760: 1683 pairs admitted in 159 batches; 8 PCI witnesses. No timed slots.
Next: P07 queued D13. P08 forecast. C9 F intake next.

## P08 freeze · 07:54:24 PST

P1 freeze a4b7c22e0df2, prices 983ec59bc103; 23 gain calls, 564 GA3 addition bills. Not yet timed.
Next: P07 then P08 timed. P09 X1-F next.

## C9 intake / R62–63 ACK

P09 onward take both C9 shards under S6 (`c5ddf39cd5f`), not S01 or its
aliases. `tools/sweep12p/physical.py:supply` verifies the `0e3ac22c6c2`
frozen manifest `ff8e551de116`, shard hashes and CPU D27 receipts;
`tools/eval12/plan.py:materials,register` rebind original L4 tables and
require every serialized S/T packet hash. D18 and P0 unchanged. Distinct
allocation `X1-F`, no new file credit, original IDs and ABI1, first 1,024
per draw (160/file upper bound) for the larger physical envelope. P07/P08
independent Scalar fp8/bf8 GA3 addition sets matched 343/564 bills before
timing. `tools/sweep12p/gap.sh Pnn` yields exposed F1 to the named freeze;
`tools/sweep12p/counters.py:audit` verifies original gates, not labels.

## P09 register · 07:56:04 PST

D18 plan ebd43547b089, seed 12109, 1024 in 79 files. Screen d374b89eb74b: 1024 components, no collisions. Remaining component upper bounds: x1 3853 (d27), x1f 2987 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 781 (d27), x3s 0 (d27), x4m 0 (d27), x4p 1 (census), x4t 0 (census).
Next: R62–63 ACK. P08 timing next; P09 C9 live gate; P10 X1-F.

## P10 register · 07:57:33 PST

D18 plan e1eb14409a9f, seed 12110, 1024 in 79 files. Screen 69914d899ee0: 1024 components, no collisions. Remaining component upper bounds: x1 3853 (d27), x1f 1963 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 781 (d27), x3s 0 (d27), x4m 0 (d27), x4p 1 (census), x4t 0 (census).
Next: 07:55 SLA ACK. P09 already locked across both C9 shards; F1 queued at P08 exit. P09 then P10 live gates.

## P07 seal · 07:57:40 PST

Timing d9ffc0b7c2dd, canonical label SHA-256 3557525a838edebda552dee5a962a494ca21e22bb5c7e5a08f34f83525d11ede. No disclosure.
Next: P08 timing. P09 and P10 X1-F live gates next, F1 queued.

## P07 reveal · 07:58:02 PST

Score e25099f7766e, 1304 first passes, 133 repeats. P1 − zero -0.34896 [-0.37136, -0.32258] (improved); F0 − zero -0.31577. Strict hits 1248, precision 1/39, recall 1/16. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.08993351688440261, 'interval95': [-0.14066529675653688, -0.04417946047225621]}, 'n': 13, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 7 revealed batches, 10,416 fresh kernels; union 30,787 in 150/859 files. P07 07:54:04.230–07:57:02.562 PST: idle 47.20%, mean busy 15.37% (13936 active lane samples).
Next: P08 timing. P09 and P10 X1-F live gates next; F1 staged.

## 07:55 SLA and R66 ACK · first exposed receipts

P09 was already in D18 registration at steering; preserve its 1,024
ordered C9 rows across both shards rather than redraw. P10 takes the next
1,024. The 79 F files add no file credit. P08 was frozen behind P07;
there is no third freeze yet. P07 mixed lanes missed both utilization
targets. `tools/sweep12p/exposed.py:shares` uses full controller windows,
not busy samples, across first start through last recorded end on the pool
clock: 15:22:39–15:56:09 UTC, held-out timing 39.57%, F1 1.18% wall; the
remainder includes blind gates, transfers, setup and gaps, not measured idle.

`tools/cover11/cpu.sh python3 -B -m sweep12p.exposed P01 --write` replays
the raw captures; `graph/codex-sweep12p/counters-p01.json:chunks,medians`
starts with 32 cases × R/W. `tools/sweep12p/dispatch.py:attribute` requires
one capture-local ordered ID assignment, exact serialized geometry, eight
invocations per stage/arm and exact waves; ambiguous, truncated and
wrong-wave negatives refused by `sweep12p.test_dispatch`. No kernel names,
no cross-capture ID joins, no label credit. Clock event definitions:
`tools/ga3_10/clock_run.py:EVENTS,METRICS` (PT_DUTY = SQ_BUSY_CU_CYCLES).

## P08 seal · 08:00:27 PST

Timing 3e7a9052bc24, canonical label SHA-256 02682a01cce0243e2788764e9c0d982c85badcd65cbd33a9f5ddd188b586d782. No disclosure.
Next: R66 ACK. F1 yields to P09/P10 gates; then C9 freezes.

## P08 reveal · 08:00:50 PST

Score 9e8f2d82b9a2, 1683 first passes, 171 repeats. P1 − zero -0.36441 [-0.38557, -0.34204] (improved); F0 − zero -0.33848. Strict hits 1654, precision 0/23, recall 0/3. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.07490172411327976, 'interval95': [-0.12594247834308084, -0.01051408980537405]}, 'n': 28, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 8 revealed batches, 12,099 fresh kernels; union 32,470 in 150/859 files. P08 07:57:32.331–08:00:17.359 PST: idle 35.69%, mean busy 19.22% (12904 active lane samples). 15:22:39–15:59:24 pool UTC: timing 43.75%, F1 1.08% wall.
Next: P09/P10 C9 gate and freeze, F1 during D13.

## P09 gate · 08:02:00 PST

Gate 33f71583edec: 1024 pairs admitted in 160 batches; 8 PCI witnesses. No timed slots.
Next: P09 and P10 C9 forecasts, P11 X1-F next.

## Owner clarification · 08:00 ACK

No filler. `tools/sweep12p/gap.sh` stopped; the P08 handoff to the live
gate launched no further F1 captures. Retain `be58f6bd2a0` and `73c5df7cbda`
as provenance only. No F1 interpretation, forecast, label, or coverage use.
Future targeted work requires separate preregistration. D18 now also reads
the new cov12b branch (`tools/sweep12p/register.py:closure`). R67–68 ACK.
Masked `tools/cover11/cpu.sh python3 -B -m pytest -q tools/sweep12p tools/eval12`:
48 passed. `tools/sweep12p/replication.py:check` independently matched all
P03–08 arm sets. `--cut` remains guarded until 15:00 PST on December 18.

## P09 freeze · 08:06:33 PST

P1 freeze 38dfb4c189c9, prices 17e6b8b2f4f2; 19 gain calls, 249 GA3 addition bills. Not yet timed.
Next: P09 then P10 timing, P11 C9 next.

## P10 gate · 08:06:41 PST

Gate 90bad30eb213: 1024 pairs admitted in 160 batches; 8 PCI witnesses. No timed slots.
Next: P09 and P10 C9 forecasts, P11 X1-F next.

## R69–76 ACK · 08:07 PST

P10 blind attempt 1 refused the not-yet-pushed P09 gate revision at
`tools/eval12/pool.py:stage`, before any pool dispatch. Attempt 2 at
`76b76a4e09a` passed. P09/P10 retained their pushed joint draws. S02
(`8e6b04b3422`, Slurm notes) used 1,200 of the remaining 1,208 C9 8–f
rows. Accept that handback; as of this checkpoint explicitly return **all**
unclaimed 8–f rows to Slurm. P11+ draw 0–7 only and reclose against every
S plan (`tools/sweep12p/register.py:closure,owns`). No cross-node results.
The alternate node and its authorization are Slurm's receipts, not pool
admissions. For sign12: R74 warns SG2 is GA3-only; do not treat mixed SG
as a matched population. Keep both paired P1 and always-slower comparators.

`tools/sweep12p/replication.py:published_at,pin_cut` now use the shared
origin push event, not committer time. Test cut 08:00:49 selected the
08:00:31 seal `72559451a4a`, not the reveal pushed at 08:00:58. At 15:00:
masked `python3 -B -m sweep12p.replication --pin`, publish `d19-cut.json`,
then `--cut` once with numeric batch ordering. No early cumulative score.

## P11 register · 08:07:53 PST

D18 plan 2b9bd5c95fe5, seed 12111, 755 in 34 files. Screen 3daaa553162d: 755 components, no collisions. Remaining component upper bounds: x1 141 (d27), x1f 0 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 401 (d27), x3s 0 (d27), x4m 0 (d27), x4p 0 (census), x4t 0 (census).
Next: R69–76 ACK. 8–f returned, P09 timing, P10 forecast, P11 C9 next.

## P12 register · 08:09:18 PST

D18 plan 96bcb786c34c, seed 12112, 298 in 8 files. Screen 0fd734e86ac6: 298 components, no collisions. Remaining component upper bounds: x1 0 (d27), x1f 0 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 241 (d27), x3s 0 (d27), x4m 0 (d27), x4p 0 (census), x4t 0 (census).
Next: P09 timing, P10 forecast, P11 next gate. Supply warning: last X1 and one X3f file only.

## P13 register · 08:10:37 PST

D18 plan 87f3616fbd86, seed 12113, 160 in 1 files. Screen aaf041a94a8d: 160 components, no collisions. Remaining component upper bounds: x1 0 (d27), x1f 0 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 81 (d27), x3s 0 (d27), x4m 0 (d27), x4p 0 (census), x4t 0 (census).
Next: P11/P12 gates queued after P10. Last standalone X3f tranche P14.

## P14 register · 08:11:08 PST

D18 plan b3c032e901b7, seed 12114, 81 in 1 files. Screen d140896eb39f: 81 components, no collisions. Remaining component upper bounds: x1 0 (d27), x1f 0 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 0 (d27), x3s 0 (d27), x4m 0 (d27), x4p 0 (census), x4t 0 (census).
Next: R77–80 ACK. Current 0–7 D27 supply exhausted; P11 to P14 queued. No filler.

## P10 freeze · 08:11:23 PST

P1 freeze 4b9b8c806e0a, prices b88181ddca03; 30 gain calls, 315 GA3 addition bills. Not yet timed.
Next: P09 then P10 timing, P11 C9 next.

## P09 seal · 08:12:44 PST

Timing 2bf65682cc26, canonical label SHA-256 69ab1a7c5dcc4c7de858d2c62e2d17f772ef663bdfb2abc036e919b12494bb0a. No disclosure.
Next: P10 frozen behind P09, P11–14 registered under D18.

## P09 reveal · 08:13:09 PST

Score 876da9d7ab23, 1024 first passes, 103 repeats. P1 − zero -0.09377 [-0.11218, -0.07351] (improved); F0 − zero -0.08200. Strict hits 931, precision 0/19, recall 0/6. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.0571039672406128, 'interval95': [-0.07873760892103983, -0.032816444064658945]}, 'n': 176, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 9 revealed batches, 13,123 fresh kernels; union 33,494 in 150/859 files. P09 08:08:05.975–08:12:26.250 PST: idle 10.12%, mean busy 60.72% (20312 active lane samples). 15:22:39–16:11:32 pool UTC: timing 41.91%, F1 0.81% wall.
Next: P10 next; P11–14 gate queue. Fresh supply exhausted.

## P10 seal · 08:17:19 PST

Timing 810a100bc8d9, canonical label SHA-256 df29141dd55b6815f60359c0062e81b96e945da7a6d9b0f7fbffcef44241affd. No disclosure.
Next: P11–P14 live gates queued, no filler.

## P10 reveal · 08:17:48 PST

Score 6da37ab2d7fa, 1024 first passes, 104 repeats. P1 − zero -0.04580 [-0.06207, -0.03369] (improved); F0 − zero -0.04162. Strict hits 905, precision 0/30, recall 0/1. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.04094435485502884, 'interval95': [-0.058352630393728636, -0.029834172139616248]}, 'n': 243, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 10 revealed batches, 14,147 fresh kernels; union 34,518 in 150/859 files. P10 08:12:52.482–08:17:11.109 PST: idle 10.87%, mean busy 59.45% (20184 active lane samples). 15:22:39–16:16:18 pool UTC: timing 46.35%, F1 0.74% wall.
Next: P11–P14 live gates queued; X1-F then X3f residuals.

## P11 gate · 08:19:11 PST

Gate b07532e9bc11: 755 pairs admitted in 138 batches; 8 PCI witnesses. No timed slots.
Next: Forecast P11–14 from the frozen builder. No further 0–7 supply yet.

## P12 gate · 08:20:06 PST

Gate 85417cffd5e0: 298 pairs admitted in 45 batches; 8 PCI witnesses. No timed slots.
Next: Forecast P11–14 from the frozen builder. No further 0–7 supply yet.

## P13 gate · 08:20:32 PST

Gate 7cfcf4a94858: 160 pairs admitted in 16 batches; 8 PCI witnesses. No timed slots.
Next: Forecast P11–14 from the frozen builder. No further 0–7 supply yet.

## P14 gate · 08:20:51 PST

Gate 051986ec32e5: 81 pairs admitted in 8 batches; 8 PCI witnesses. No timed slots.
Next: Forecast P11–14 from the frozen builder. No further 0–7 supply yet.

## P11 freeze · 08:23:40 PST

P1 freeze f113c30a79b6, prices 923ac5087a53; 18 gain calls, 283 GA3 addition bills. Not yet timed.
Next: P11–P14 scheduled in numeric order after D13. No filler.

## P12 freeze · 08:23:47 PST

P1 freeze 4722aa515c14, prices f195c29d42e1; 24 gain calls, 8 GA3 addition bills. Not yet timed.
Next: P11–P14 scheduled in numeric order after D13. No filler.

## P13 freeze · 08:23:53 PST

P1 freeze 15fede2654c4, prices d6eaccd0fbbe; 28 gain calls, 0 GA3 addition bills. Not yet timed.
Next: P11–P14 scheduled in numeric order after D13. No filler.

## P14 freeze · 08:23:59 PST

P1 freeze ead02f77ade0, prices cb61946e78dd; 7 gain calls, 0 GA3 addition bills. Not yet timed.
Next: P11–P14 scheduled in numeric order after D13. No filler.

## P11 seal · 08:28:16 PST

Timing aed338d1ff1b, canonical label SHA-256 58f8c7a66167fb94e90d4108ac901b44516ba3431a348bde9574eef525e40828. No disclosure.
Next: Canonical hash first; P11–14 in order.

## P11 reveal · 08:28:39 PST

Score a7e5cd5f7173, 755 first passes, 78 repeats. P1 − zero -0.01859 [-0.02765, -0.00952] (improved); F0 − zero -0.01478. Strict hits 625, precision 0/18, recall 0/1. D19: {'batch': {'F2+GA3 minus Fp8': {'difference': -0.03572011494751925, 'interval95': [-0.052097256736548664, -0.027972605685950207]}, 'n': 214, 'status': 'descriptive'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 11 revealed batches, 14,902 fresh kernels; union 35,273 in 150/859 files. P11 08:25:18.452–08:28:11.851 PST: idle 10.08%, mean busy 64.11% (13528 active lane samples). 15:22:39–16:27:17 pool UTC: timing 43.05%, F1 0.61% wall.
Next: Drain P11–14 and check cov12/cov12b for new frozen bindings.

## P01–P14 checkpoint · 08:34 PST · R77–94 ACK

**Measured:** `graph/codex-sweep12p/pNN-score.json:primary,overall.methods.P1.signs`
over the fourteen numbered panels: all 14 magnitude intervals below zero;
14,692 strict hits, only 21/321 gain calls resolved faster, 21/136 recall.
This is not a selection policy. `coverage.json:sweep,cumulative`: 15,441
first passes, not the additional 1,567 repeats. 35,812 union kernels,
150/859 files. P09 and P11 exceeded 60% mean busy only within their
own active windows, **not** a sustained utilization claim. Measured wall
shares through 16:31:43 pool UTC: timing 43.05%, discontinued F1 0.57%.
No counter interpretation. P11's first staging attempt saw the unpublished
P10 seal and stopped locally. The P11–P14 gates used attempt 2, timing
attempt 1. Masked smoke: 46 suites, 1,605 passed at 08:07:50 PST.

**Verified:** `tools/sweep12p/joint.py:extend` now checks C19, including
C16's seven permanently excluded controls, 232 Equality and 651 B0a
aliases. `graph/codex-sweep12p/p14-closure.json:after` = `f20800aeb11f…`
through P14/S03/C16/B0a, 172,011 directory entries. Masked
`python3 -B -m sweep12p.register P{01..14} --check` against the five tips:
15,441 distinct components, zero hits on all five axes. No more eligible
0–7 inputs in `p14-plan.json:history.remaining`. C19 is identity material,
not supply. Next P15 only after new frozen bindings and full reclosure.

## P12 seal · 08:30:27 PST

Timing 99b274fce7f3, canonical label SHA-256 8929a163364a137016fab5ad29e0ad7ecc7bedf5a5b5449f8e7eed1d24ed14d3. No disclosure.
Next: Canonical hash first; P11–14 in order.

## P12 reveal · 08:30:50 PST

Score 453afec542ac, 298 first passes, 31 repeats. P1 − zero -0.33277 [-0.40148, -0.26463] (improved); F0 − zero -0.26274. Strict hits 273, precision 0/24, recall 0/0. D19: {'batch': {'n': 0, 'status': 'insufficient'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 12 revealed batches, 15,200 fresh kernels; union 35,571 in 150/859 files. P12 08:29:01.506–08:30:18.458 PST: idle 74.58%, mean busy 10.02% (6016 active lane samples). 15:22:39–16:29:25 pool UTC: timing 43.69%, F1 0.59% wall.
Next: Drain P11–14 and check cov12/cov12b for new frozen bindings.

## P13 seal · 08:31:38 PST

Timing 4bc94f6fc731, canonical label SHA-256 3d2d9f97c5bcb2adf3f12fa1af785e100d2f79d37d61c134a3dea90de38808df. No disclosure.
Next: Canonical hash first; P11–14 in order.

## P13 reveal · 08:31:56 PST

Score 25b08fd4e164, 160 first passes, 16 repeats. P1 − zero -0.17920 [-0.20942, -0.13986] (improved); F0 − zero -0.05173. Strict hits 132, precision 0/28, recall 0/0. D19: {'batch': {'n': 0, 'status': 'insufficient'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 13 revealed batches, 15,360 fresh kernels; union 35,731 in 150/859 files. P13 08:31:17.871–08:31:32.209 PST: idle 40.36%, mean busy 39.78% (1120 active lane samples). 15:22:39–16:30:38 pool UTC: timing 43.35%, F1 0.58% wall.
Next: Drain P11–14 and check cov12/cov12b for new frozen bindings.

## P14 seal · 08:32:44 PST

Timing 7eca05822c01, canonical label SHA-256 32272bed8862d4900b158efb2576a089b91b8c65830159e858ff1d278bbd0095. No disclosure.
Next: Canonical hash first; P11–14 in order.

## P14 reveal · 08:33:02 PST

Score 4cdd5167d9f4, 81 first passes, 9 repeats. P1 − zero -0.23070 [-0.46956, -0.18727] (improved); F0 − zero -0.09563. Strict hits 74, precision 0/7, recall 0/0. D19: {'batch': {'n': 0, 'status': 'insufficient'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 14 revealed batches, 15,441 fresh kernels; union 35,812 in 150/859 files. P14 08:32:24.907–08:32:36.780 PST: idle 46.01%, mean busy 26.53% (928 active lane samples). 15:22:39–16:31:43 pool UTC: timing 43.05%, F1 0.57% wall.
Next: Drain P11–14 and check cov12/cov12b for new frozen bindings.

## Post-merge verification · 2026-12-18T08:39:32-08:00 · R95–97 ACK

At ae2f31aa537 both append-only ledger tails were retained (9,345 distinct
lines; 174 freeze receipts). Pulled the session ref; aborted a redundant
rebase that tried to replay base history, verified both parents and used
a fast-forward push only. Masked CPU checks: eval12.coverage --sweep12p
reproduced 35422ac60719…; 57 focused tests and orchestration/bin/ptgate smoke
47 suites / 1,699 tests passed. Masked P01–14 joint check repeated at
08:38:48 PST after B1 control 02b6475f3c5: all 15,441 components clear
on five axes. No P15 draw from control material; real supply only.

## P15 contract · C20 · R101–104 ACK

Take all 16 pool offers across four C20 packed-A Equality files, in
the supplied order, subject to D18 including C19 and B1AB. No redraw.
`tools/sweep12p/x3eq.py:supply,serialize,route` authenticates the adapter
and packets at `a84d2f33630`, preserving the exact incumbent and ABI3s.
`tools/eval12/pool.py:binary` binds the matching cov12 probe. Run the
P0 commands for P15, seed 12115; `cov12.eqwire:prices` runs pinned P1,
GA2-other F0 on both serialized endpoints and zero comparator. No new
price or D19 population. File credit only after full gate, forecast
freeze, D13, first passes, pushed commitment and D17 reveal.

## P15 register · 08:42:08 PST

D18 plan cadf5c97ca9f, seed 12115, 16 in 4 files. Screen 6457dfa02d92: 16 components, no collisions. Remaining component upper bounds: x1 0 (d27), x1f 0 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 0 (d27), x3s 0 (d27), x4m 0 (d27), x4p 0 (census), x4t 0 (census).
Next: R101–104 ACK. C20 P15 live gate next; B1AB excluded.

## P15 gate · 08:42:34 PST

Gate 6b388d5bb499: 16 pairs admitted in 13 batches; 8 PCI witnesses. No timed slots.
Next: P15 C20 gate verified; price with the frozen Equality adapter.

## P15 freeze · 08:42:53 PST

P1 freeze 7d5886cf8b0e, prices 72242ef1ff6d; 3 gain calls, 0 GA3 addition bills. Not yet timed.
Next: P15 timing at D13; no filler.

## P15 seal · 08:44:26 PST

Timing 947a1d3d5574, canonical label SHA-256 9a27d9639c4ac709e3d61d9bdac2b6b6e53ca96cea327a67b0ed0ce632af72e7. No disclosure.
Next: P15 timing committed; C20 score and coverage next.

## P15 reveal · 08:44:50 PST

Score 3a434ab54d9e, 16 first passes, 2 repeats. P1 − zero -0.08543 [-0.23775, -0.02479] (improved); F0 − zero -0.08543. Strict hits 13, precision 0/3, recall 0/0. D19: {'batch': {'n': 0, 'status': 'insufficient'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 15 revealed batches, 15,457 fresh kernels; union 35,828 in 154/859 files. P15 08:44:16.640–08:44:18.788 PST: idle 19.05%, mean busy 10.11% (168 active lane samples). 15:22:39–16:43:26 pool UTC: timing 36.91%, F1 0.49% wall.
Next: P16 conditional on new supply; no filler. D19 at 15:00 PST.

## 08:42 steering and R95–110 ACK · 2026-12-18T08:48:13-08:00

P15 registered all four pool files before timing; 12 Slurm rows belong
to the other sweep. C19, B1AB and S04 in p15-plan.json:history, closure
dbaa916b9191. All 16 admitted. Masked replay of eval12.forecast,
eval12.score and eval12.coverage --sweep12p exact (fe43bca488f6… union);
57 focused tests passed. No resolved gain: recall is undefined (0/0),
not zero. P15's active utilization is not a sustained measurement.

**P16 prospective contract for steering.** If the held-out digit-3
Equality offer is a singleton as anticipated in cov12b B2, take all
eligible rows after locked reclosure; never pad with exposed rows or
duplicate a first pass. Use one exclusive pool lane per row up to eight,
same complete eight-device metadata and PCI witness. Same repeat rule,
P0 exact paired draws in plan order, seed 12116. For one body the interval
is necessarily a point and rank is undefined: show the mechanical sign of
the contrast, descriptive only, no population claim. Do not infer a price
from an unproved ABI. No timing before builder freeze, gate and own D13.

## P16 final precontract · R113–116 ACK · supersedes prospective point bootstrap

**Descriptive singleton exception**, per steering and R113. Only B3
digit 3 at `9d039a876eb`, same full FNUZ Equality incumbent, lane 0
on the same pool under exclusive lock. One first pass and one independent
window repeat of that body, no padding. Preserve both within-run floors
but never infer the between-body floor from itself. Between-run floor,
resolution, confirmation, sign, rank, interval and pass are **unavailable**
(null); no draws or population conclusion. Report the absolute ln(T/S)
error difference of P1 (unchanged F0) and zero as a point only. No D19.
P01–15 unchanged. `tools/sweep12p/b1.py:supply,serialize,route` checks
the builder freeze, packet and decoder bytes. P0 commands, with D18, full
PCI inventory, D27, D13 and D17 as before. `tools/sweep12p/test_singleton.py`
passed three masked tests, including label → seal → reveal → score →
coverage using one exposed fixture and mocked publication/transport, and
refusals for a missing repeat, receipt drift and a singleton ordinary panel.

## P16 register · 08:55:09 PST

D18 plan 8601d310fabd, seed 12116, 1 in 1 files. Screen af213461f1f6: 1 components, no collisions. Remaining component upper bounds: x1 0 (d27), x1f 0 (d27), x2g 0 (census), x2i 0 (d27), x2v 0 (d27), x3f 0 (d27), x3s 0 (d27), x4m 0 (d27), x4p 0 (census), x4t 0 (census).
Next: R113–116 ACK. One B3 first and repeat, no inferential score. D27 next.

## P16 gate · 08:55:32 PST

Gate 4311faa8c66a: 1 pairs admitted in 1 batches; 8 PCI witnesses. No timed slots.
Next: P16 B3 gate; P1 F0 descriptive singleton forecast next.

## P16 freeze · 08:55:50 PST

P1 freeze 63c8b588c197, prices 3328b7a2a72d; 0 gain calls, 0 GA3 addition bills. Not yet timed.
Next: P16 one first, one repeat; descriptive point only after D13.

## P16 seal · 08:57:24 PST

Timing 01c8f4093bc4, canonical label SHA-256 4f364784ecbea1771f259da383707aa07e3d685663f834955e4e5620a4c0a8cb. No disclosure.
Next: Commit singleton label hash before disclosure.

## P16 reveal · 08:58:29 PST

Score 0a0c0c871fd6, 1 first pass, 1 repeat. P1 = F0; difference vs zero -0.08768 (descriptive point only). Sign, independent floor, rank, interval and pass unavailable. 16 revealed batches, 15,458 fresh kernels; union 35,829 in 155/859 files. P16 08:57:17.096–08:57:19.012 PST: idle 26.32%, mean busy 31.32% (19 active lane samples). 15:22:39–16:56:25 pool UTC: timing 31.90%, F1 0.42% wall.
Next: P17 only on new frozen supply. No filler. D19 at 15:00 PST.

## Pool audit through P16 · R120–125 ACK

**Measured.** `graph/codex-sweep12p/active.json:signs` (P01–15 only):
15/15 batch magnitude passes, but 14,705 strict hits vs 14,941 for
always slower. Only 21 wins in 324 gain calls (257 losses, 46 unresolved),
21/136 resolved gains recovered. Magnitude success is not a deployment
rule. P16 contributes one first pass to coverage, no sign denominator or
pass. Its label was committed before disclosure. The first full inventory
attempt raised on summing a missing resolution; `tools/eval12/coverage.py:resolution_count`
now requires exactly one P16 null with repeat and returns null. No replay
of measurement, price change or replacement of the score. Masked replay:
60 tests in `tools/sweep12p` and `tools/eval12`, coverage 9c8928fc030c,
score 0a0c0c871fd6, `orchestration/bin/ptgate smoke` 47 suites / 1,702
passed, zero failed (139 s).

**Correction.** Earlier receipts mislabeled full sensor tick counts as
active, and supplied batch rather than controller boundaries. Updated in
place from `tools/cover11/cpu.sh python3 -B tools/sweep12p/receipt.py summary`
(`tools/sweep12p/receipt.py:active,summarize`): hash-check `use.jsonl`,
take dispatch through controller end inclusive, count one observation per
assigned lane per tick as in `tools/perfwave9/trace.py:windows`. P16: 19
active of 47 total ticks on lane 0, five zeros. The independent ptq lock
summary reports 100% idle with two missed samples on this short run.
No percentages, labels or scores changed. P01–16 combined on 135,123
active lane observations: idle 20.63%, mean busy 37.26%. Neither target
met even before gaps; no estimate for unobserved intervals. Elapsed
controller shares are separate, not GPU utilization. No generic filler.

## P17 conditional contract to steering and cov12b · 09:06 PST

`71957c73331:notes/codex-cov12b.md` B4 describes at most two future
pool offers, not released supply. No reservation or dispatch. If both
Half NT and FNUZ TN are proved, independently priced, frozen and released,
use one P17 in that order, lanes 0 and 1, one first and one repeat each,
no padding. Otherwise only the released eligible row with the P16
descriptive rule (no independent floor, sign, rank, interval or pass).
Require the final builder contract and steering agreement **before**
registering. Never use the exposed proof keys. Reclose D18 with all new
controls and plans; do not replace or drop a case after registration.

For two, `tools/eval11/registry.py:replicas` repeats both and
`tools/eval10/score.py:resolve` has exactly one other drift per first.
Use P0 unchanged (seed 12117), report tiny-sample limitations: just two
independent bodies, bootstrap support at most three values. No claim of
generalization from this tranche. Same P16 publication sequence, D27 for
every binding including E, eight PCI witnesses, D13, and D17. Only the
builder's frozen mechanical route, separate F0 and zero. No evaluator
charge or new price. P17 is not a source of X1 D19 evidence.

## SG2 G3 contract to steering and sign12 · 09:09 PST · D29/R81/R129 ACK

Accept `origin/pt/codex-sign12:notes/codex-sign12.md` G−1 in full.
**Separate SG2**, not a numbered sweep or D19 input. Only after the G2
freeze push: D18 under lock (exclude the reserve itself only for SG2;
otherwise keep every reservation, control and registered plan), all
1,000 protected X1 GA3 removals in reserve order 0dda644f70fe, no draw,
filtering or replacement. Recheck closure, blind D27 and PCI, run sealed
`tools/sign12/cpu.sh pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`
with dxg masked; require plain P1, P1+S (unchanged P1 on abstentions), zero.
`ptq freeze`, push release, D13, `tools/sweep12p/chunk.sh timed SG2` via
ptpool, canonical SHA before D17 reveal by 14:30. Retain `observed` and
`resolved` for steering's independent D29. Include SG2 firsts in coverage,
but not sweep sign or magnitude totals. No adoption or tuning.

Primary `tools/eval12/score.py:sign_test` on P1+S vs always slower,
seed 12006, 10,000 paired body draws in plan order. Wins minus resolved
losses on negative calls divided by all 1,000; pass only if percentile
2.5 > 0, all-call precision > .51 and recall > .16. Undefined fails.
Report comparisons to 73/144 and 73/448; direct paired net **subtract**
P1 net as integers, report mean and paired interval. Secondary difference
of median absolute ln(T/S) errors P1+S minus P1 with same seed and draws.
Describe splits and files separately. No mixed-SG replication claim.

### G3 evaluator ready · to steering and sign12 · R134 ACK

Please confirm authorization for SG2 per `9a5a755d7c1:notes/codex-sign12.md`
G2. No registration or price yet. D29/c retain explicit flat P1, ties,
all abstentions and all 1,000 firsts. The builder push witness is
09:06:18 PST. Masked local preview (`python3 -B -m sweep12p.register SG2`)
reproduced G2 kernel directory 648f0667e060 and serialized 5bf78b1e8014.
`tools/sweep12p/sign.py:reserve,registration,prices,project` binds the
sealed exact order, G2 archive and endpoint arithmetic; `tools/eval12/score.py:sign_panel`
scores the primary and two direct contrasts. Masked tests in
`tools/sweep12p` and `tools/eval12`: 63 passed, including the synthetic
R81 case (+44 vs always slower, −8 vs P1). Not a held-out result.

## SG2 register · 09:21:07 PST

D18 plan e5bb9da38d25, seed 12006, 1000 in 36 files. Screen 366e41d0ebe2: 1000 components, no collisions. Exact reserved order; R134/D29c ACK. D19 ineligible.
Next: 09:16 authorization ACK. All 1,000, explicit P1+S/P1/F0/zero, D27 next.

## SG2 gate · 09:22:15 PST

Gate 85ff65bbe346: 1000 pairs admitted in 106 batches; 8 PCI witnesses. No timed slots.
Next: G2 and frozen model12 pricing; all abstentions retained.

## SG2 freeze · 09:23:51 PST

G2 freeze 7c675cbb81bd, prices 3c0b358e3fdd; 1000 P1, P1+S, F0 and zero vectors, no filtering. Not yet timed.
Next: R140 ACK. Original G2 triple plus separate F0. D13 on both clocks, then SG2.

## SG2 seal · 09:27:38 PST

Timing 4faf6b92dd53, canonical label SHA-256 87dca06ad475b8307bf4271b449de9960de42f3536cce96a1da1249aea53dd78. No disclosure.
Next: Canonical SG2 hash before D17 disclosure. No label access for open builders.

## SG2 reveal · 09:28:39 PST

Score ebb4bbe46522, 1000 firsts, 100 repeats. P1+S net -2, mean -0.002 [-0.007, 0.003]; precision 2/9, recall 2/70, pass=False. Paired vs P1: 2 hits, mean 0.002 [-0.011, 0.015]. Magnitude vs P1 0.068635 [0.05005213494338025, 0.08243408762049148]. 17 revealed batches, 16,458 fresh kernels; union 36,829 in 155/859 files. SG2 09:26:18.045–09:27:29.161 PST: idle 15.88%, mean busy 19.84% (5560 active lane samples). 15:22:39–17:26:37 pool UTC: timing 25.14%, F1 0.32% wall.
Next: SG2 active/fallback diagnostics, E1 feasibility, then conditional P17 and 15:00 D19.

### SG2 diagnostics and E1 intake · R136–147 and S39/S40 ACK

**Measured, pool only.** The SG2 primary failed, and the positive paired
net vs P1 does not exclude zero. Magnitude was significantly worse than
P1. Filter `graph/codex-sweep12p/sg2-labels.jsonl` in plan order by
`sg2-prices.json:rows[case].abstain`, attach `sg2-release.json:rows[case]`,
call `tools/eval12/score.py:signs` (descriptive only):

| Support | n | Resolved gains | P1 win/loss/unresolved | P1+S win/loss/unresolved |
|---|---:|---:|---:|---:|
| applied | 573 | 63 | 23/24/5 | 2/1/0 |
| unchanged | 427 | 7 | 0/3/3 | 0/3/3 |

All 49 cancelled calls comprise 21 wins, 23 losses, five unresolved;
no new wins. Both 2/9 and 2/70 trail 73/144 and 73/448. No sign
enablement. D29/c belong to steering, not evidence of time savings.
Before reveal the masked four-column test matched all 1,000 G2 triples
plus model12 F0 and rejected a corrupted F0 (`tools/sweep12p/test_sign.py:test_four_columns`).
`ptgate smoke` before F0 integration: 47 suites / 1,705 passed. The seal
push initially stopped on the uncommitted test, then succeeded at
09:28:13 (`1c7cbc44570`); no disclosure until after publication.

**E1 exposed, not a forecast.** `tools/cover11/cpu.sh python3 -B -m
sweep12p.e1 --write` regenerates `graph/codex-sweep12p/e1-sample.json`
(bfb71f5245a0). `tools/sweep12p/e1.py:draw` uses one RNG seed 12010,
batch/plan order then sorted cells add2/add3/remove2/remove3, loss hash
b12ea63e990f. Keep 269 X1, two X3f and one X4e in ascending case-ID
order. No substitution. Pass only at ≥255 of 272 agreements, ties and
refusals count against, missing magnitude excluded with denominator.
`tools/sweep12p/e1_images.py:collect` on the pool with this sample on
stdin produced `e1-images.json`: installed ROCm 7.2.0 had 147 matching
main file names but zero matching archive hashes; none of four inspected
client builds had an exact bundled main. No timing. Check whether a
staged library override can instead supply exact bytes and a complete
untimed launch witness. No claim from names, indices or requested split.

### E1 feasible: exact staged images · R150/153 ACK

**Verified, not a timing.** Use 22 release-specific roots, never a flat
directory: two archives share a filename but not a hash. The client from
`f117d96005a` (`notes/codex-splitx.md:76`, hash e1e9e2de3d69) resolves
the research host libraries from `5ecc792883c8` (`tools/detaxis/registry.py:HOST,LIBRARIES`),
not the system library. On pool ROCm 7.2.0 `tools/sweep12p/e1_pool.py:library,environment`
checks the client, host, main and helper hashes and sets a separate
`HIPBLASLT_TENSILE_LIBPATH` per row. `nogpu python3 -B e1_pool.py verify`
matched 272/272 static archives and the host links. This is the bench
API on pinned shipped images, **not** the installed binary distribution.

**Untimed proof.** `tools/cover11/cpu.sh python3 -B -m sweep12p.e1_stage`
produces the case-ordered payload `fa78ef9ea7c0` in private storage.
On the pool compile `tools/sweep12p/e1_trace.cpp` with ROCm clang++
`-std=c++20 -D__HIP_PLATFORM_AMD__ -I/opt/rocm/include -shared -fPIC -O2
-o capture.so e1_trace.cpp -ldl` (f58fe9896c03). Its `hipModuleLoad`,
`hipModuleGetFunction`, `supported` and `hipExtModuleLaunchKernel` hooks
track the actual module, requested workspace and synchronized launches,
then exit at the repeated first kernel during warmup. Private raw pointer
dumps never enter git. `tools/sweep12p/e1_pool.py:witness` checks every
stage, file SHA, grid, workgroup, workspace and symbol, normalizes pointers
by ABI offset and checks aliasing and **all** remaining argument bytes.
First three preliminary pairs included main and PostGSU, all matched.
The systematic `tools/sweep12p/e1_chunks.sh gate 0 272` pass is running
in ascending order under ptpool lane 0 (16 pairs per lock, HOLD and disk
guard). No timed observations; no coverage additions.

**Prospective timing** after full gate and freeze: only matched S and T,
four adjacent pairs ST, TS, TS, ST per row; four warmups, 48 hot calls
per client process, no observer. Median paired natural-log ratio; sample
SD per arm and paired log SD. Direction is the sign of that median,
exact zero a disagreement. No sign dead band or replacement. Report
below-SD results as noisy, not reliable product gains. Frozen denominator
and refusal treatment per S40. All measurements on the same pool lane,
without changing client, code objects, host libraries or problem flags.

### E1 timing contract superseded by S43/S45 · R156–161 ACK

**This replaces the four-pair rule above, before timing.** Per ascending
case ID: `ST ST ST ST ST` in ten fresh processes on lane 0, each with
`-j 4 -i 48 --use_gpu_timer 1`. Use the full printed per-call mean µs,
median separately over the five S and five T invocations, then natural
log of median T divided by median S. Per-side sample SD of ln(µs), divisor
4, descriptive only. Never retry. Any missing call, nonzero exit, timeout,
unwitnessed or invalid result is a primary disagreement and excluded from
the gap with denominator reported. Exact tie disagrees. Threshold 255/272.
See `tools/sweep12p/e1_release.py:freeze`, `e1_time.py:inputs,capture`,
`e1_score.py:measure,assess`. Positive and tie tests plus rejection of
incomplete and nonfinite data pass. 47 smoke suites / 1,707 tests passed
before this order revision. Protocol gates: both resolved library paths
must refer to the hashed files; optimized Python rejected; witness, job,
module and source hashes bound. Scale mode/slots/aliasing, **not** device
values (`projects/hipblaslt/clients/bench/src/client.cpp:570` and
`projects/hipblaslt/clients/common/include/testing_matmul.hpp:4803`).
Witness is untimed, not an assertion of tracing during timing. Through
160 pairs the full gate had zero refusals. No timed observation yet.

### E1 freeze · R162–165 ACK

All 544 untimed arm traces including 194 helpers passed. No timing yet.
`tools/cover11/cpu.sh python3 -B -m sweep12p.e1_release --write` and
`orchestration/bin/ptq freeze graph/codex-sweep12p/e1-freeze.json`:
`c3f696fbf30f`. S43/S45 unchanged. Scorer hashes are pinned separately
in `graph/codex-sweep12p/e1-scorer.sha256`. Require 34 metadata pairs,
every slot inside its window allowing only the integer-second truncation
of ptpool meta (`tools/sweep12p/e1_score.py:check_windows`). Execute
`tools/sweep12p/e1_run.sh 0 272` with pool alias injected privately.

### E1 failed by execution error; E1b authorized separately · S48 ACK

**No measured effect.** All 272 E1 attempts failed on the first S
invocation with code 255, `Option 1 is not defined.` I supplied an extra
`1` after `--use_gpu_timer`. No retries. Primary 0/272 as preregistered,
gap denominator 0 (`graph/codex-sweep12p/e1-result.json:rows`). No claim
about the library path or sign quality. The timer option at
`f117d96005a:projects/hipblaslt/clients/bench/src/client.cpp:711` takes
the bare switch with this parser. `tools/sweep12p/e1b.py:freeze` requires
both exact corrected invocations of the first row to have reached the
same witnessed launches (untimed observer exits 76 in warmup); they did.

**E1b**, distinct ptq freeze `5a4023d3e994`, lane 0 only, no other flag,
population, order, threshold, precision or failure-rule change. Reuse the
exact E1 timing code and original launch witnesses in a separate private
directory. `tools/sweep12p/e1b_run.sh 0 272`, then masked `python3 -B -m
sweep12p.e1b score --write`. No E1b timing before push and both clocks.
R166–170/D30 ACK: check S07 revocation before P18; the E offers need
separate D18 and both-output admission, explicitly carrying EPILOGUE.

### D30 intake before P18 · S47/S48 ACK

`636c5b23592:graph/codex-sweep12s/s07-revocation.json` confirms a single
accounting record, pending → cancelled, no start, elapsed 0, no worker,
admission or timing. Only P18 may rebind these exact 160 rows; S07 remains
excluded otherwise (`tools/sweep12p/transfer.py:intake`, `register.py:closure`).
Masked preview reproduced kernel bytes 00c72e58d978, packet stream
0d0813278e0b, all original rows and 16 repeats. Fresh pool gate, P1,
F0 and zero on lanes 1–5, no optional fabric prices; P0 with seed 12118,
not D19 or Slurm evidence. P17 reserved for the new E offers, not padded.

## P18 register · 09:59:46 PST

D18 plan 3f8eeda0bb94, seed 12118, 160 in 2 files. Screen 1f3975e7744b: 160 components, no collisions. Remaining component upper bounds: .
Next: D30 exact transfer, lanes 1–5. Reclose D18 then D27.

## P18 gate · 10:05:13 PST

Gate 6584305bd00a: 160 pairs admitted in 11 batches; 8 PCI witnesses. No timed slots.
Next: P18 D27 after two aborted pre-dispatch attempts. P17 E next.

## P18 freeze · 10:05:38 PST

P1 freeze 2773d1e43214, prices 14fe40c5d08e; 5 gain calls, 0 GA3 addition bills. Not yet timed.
Next: D13 both clocks, ptpool outside E1b. P17 E next.

## E1b STOP · D31 / R174–177 ACK · 10:09 PST

**Steering decision requested.** Last window [8,16) complete, from
18:01:14.790 to 18:03:43.974 UTC on pool clock, 149.184 s between
first and last pair boundaries. Both after-0 and after-8 exist. No
before-16, no partial pair. No local controller or pool capture still
running at inspection. HOLD absent at 18:07:53 UTC pool; not monitored
continuously. All 160 slot exits 0; pool command reached after-8 under
set -e (tools/sweep12p/e1b_run.sh:37–41). **Local wrapper exit unknown**:
no exit receipt; e1btime.log ends at GPU use for the second window.
Only first window had synced. Read-only rsync recovered the second;
private e1b-timed/time.jsonl SHA-256
254ca84bfc3aac3e8179854fa3e04ea5ff145ed3c55a36ed2d542b4d79c72748,
ordered 0–15, ST ×5 each, all log hashes matched. Neither a HOLD nor
the 184 s break is established as cause. No resume/retry, no score,
no P18 timing or HOLD pending decision. Continue untimed P17 work.

## D32 ACK · E1b continuation after P18 HOLD clears

Read-only pool precondition at 18:10:33 UTC accepted FIRST 16, 16
records, SHA-256 as above; no before-16, no HOLD. [0,8) 136.907 s,
[8,16) 149.184 s from first pair start to last end, pool clock. No
bench values read. `tools/sweep12p/e1b_continue.sh start` uses setsid
nohup with a one-shot private directory, exit code, last window and
both clocks. It verifies the sealed runner and applies only loop step
and stop 8→4 to its local execution copy; pool sources, timeouts, flags,
roster, score and 5a4023d3e994 remain unchanged. No further continuation.
P17 timing waits. **Metadata interface:** `tools/sweep12p/e1_score.py:check_windows`
expects 34 eight-pair windows. Need a lossless, separately checked
metadata projection for D32 after full capture; do not change scoring
or overwrite any original window. A further stop means descriptive only.

## P18 seal · 10:12:47 PST

Timing d614aa7d524c, canonical label SHA-256 cd25c573c7a43166fda1946ebdef94215f1fd7e569fc3361743d687e22aad0db. No disclosure.
Next: D32 ACK; E1b resumed at 16 after P18 HOLD cleared. Reveal P18; P17 untimed only.

## P18 reveal · 10:13:05 PST

Score 349bf0d4a485, 160 first passes, 16 repeats. P1 − zero -0.54240 [-0.60296, -0.33055] (improved); F0 − zero -0.39212. Strict hits 155, precision 0/5, recall 0/0. D19: {'batch': {'n': 0, 'status': 'insufficient'}, 'decisive': 'once at 15:00 PST, seed 12199, minimum 32'}. 18 revealed batches, 16,618 fresh kernels; union 36,989 in 155/859 files. P18 10:11:50.301–10:12:20.966 PST: idle 44.04%, mean busy 29.84% (1510 active lane samples). 15:22:39–18:11:27 pool UTC: timing 18.80%, F1 0.24% wall.
Next: D32: E1b continuation [16,272) in progress. P17 E gate next, no HOLD.

### P18 accounting and P17 intake

P18 was the exact D30 S07 transfer, **not** a 0–7 redraw. The
`tools/sweep12p/register.py:check` proof text now distinguishes it.
Private `p18-blind1.log` SHA-256 9f69b71079fe12efc936d51a703ae30812685ade1f8a318acaed27faf522e207
records unavailable requested devices. `p18-blind2.log` SHA-256
e6b738dc40ec54a459161caa7ff74773b47631e4601b39460efeacd60ae7bbf5
records one GPU not idle, four readiness barrier failures. Both exit
1 before dispatch (`tools/eval10/gate.py:run_blind,run_shard`); no rows
replaced, only blind3 admitted. P18 P1 improved magnitude vs zero, **not**
gain selection: no resolved gains, recall undefined. The printed 0/0 is
the numerator/denominator, not a rate. The utilization sample includes
only the five assigned devices (lanes 1–5). P18 exit 0 and HOLD
absent by pool 18:11:36 UTC; D32 started 10:12:28 PST.

P17: `tools/sweep12p/auxiliary.py:intake,serialize,route` consumes the
two B8 tranches and B8a, including S32 digit a, without B6/B7 controls.
One row per file, exact three, no redraw. Pool lanes 4–6 avoid E1b/H1.
Recheck both serialized predicates per key, compare local and pool pack,
then B7 full D/E admission separately for each arm and key. Only then
use B6a's sealed overlay on P1 and charge EPILOGUE on both endpoints,
P0 seed 12117; three-body interval cannot establish population coverage.
Masked preview passed, 65 masked sweep12p/eval12 tests passed. No timing
or credit yet. P17 timed must wait for E1b under D31/D32.

## P17 register · 10:14:01 PST

D18 plan 810d65ba6f61, seed 12117, 3 in 3 files. Screen 280d24575690: 3 components, no collisions.
Next: D32 E1b running; reclose three E keys then B7 D/E gate without HOLD.

### P17 pre-dispatch stops · 2026-12-18T10:16:56-08:00

Both blind attempts used registration 03ab9663035 and snapshot
a733345dec0c. No probe batches or timing on either. Private log hashes:
blind1 262ad4e7fcd31b8b7fc02aee703955ed53e8d37bc986a8c5e57f7da2c4ce0783
(two KFD owner checks, one readiness barrier failure),
blind2 82be9543d0bdb97b6f6c12b4e4a2a42e503a76a6ec60055e654e8a0e3f80a005
(three KFD owner checks). The error means ownership could not be
verified, not necessarily an occupied lane (tools/perfwave9/worker.py:empty;
tools/eval10/gate.py:run_shard). Two later read-only checks failed
on GPU use and ownership respectively. No relaxed checks, no redraw.
Next attempt blind3 only after clean preflight; defer if needed. D32
controller active, 28 records synced. Do not relaunch it.

### D32 physical metadata guard · 2026-12-18T10:20:15-08:00

E1b 36/272 synced, controller active; no S/T parsing. After an exit
receipt confirming 272 and code 0 only, use
`tools/cover11/cpu.sh python3 -B -m sweep12p.d32 --write`.
`tools/sweep12p/d32.py:windows,score` verifies the 16-record prefix,
scorer manifest, and **all 66 physical windows** separately (all
timestamps, device metadata and five-minute limit). It passes read-only
links to the original logs and outer brackets to the unmodified scorer,
which additionally requires 34 eight-pair brackets, and retains all
physical windows separately. No synthetic timestamps, changed scoring
rules or skipped inner checks. Any missing bracket or failed validation
halts replay. For an early stop do not use this route or claim a verdict.

Masked sweep12p/eval12 66 passed including synthetic missing-window
and wrong-boundary cases; masked ptgate smoke 47 suites, 1,707 passed
(180 s). P17 still pending a clean preflight. Six further read-only
checks failed on KFD reporting or nonidle use; no blind3 dispatch yet.

**10:20 steering ACK.** After last E1b sync and controller exit publish
both end clocks from the exit receipt in STATUS. Reserve the next six
minutes for H1 unless its **post-E1b** status records completion or
refusal earlier; the 10:16 refusal does not release this window. Defer
P17 blind3 until clear, then reclose, gate, forecast, freeze and D13.
No HOLD during E1b or the H1 priority window.

### D32 handoff interlock · 2026-12-18T10:28:53-08:00

Synced 60/272; no timing values read. After controller exit, copy the
exact output of masked `python3 -B tools/sweep12p/receipt.py handoff`
into STATUS Summary and push immediately. `tools/sweep12p/chunk.sh`
now refuses P17 timed until the origin STATUS has those exit clocks and
the six-minute H1 window has elapsed (plus one second for truncation).
This conservatively reserves the whole slot even on an early H1 exit.
`tools/sweep12p/receipt.py:checkpoint` retains the clocks across P17
checkpoints instead of reporting the old 16-pair stop. Live no-receipt
check refused as required. Masked sweep12p/eval12: 68 passed. Offline
`perfwave9.trace:decode` replayed three P17 jobs with one launch on S
and two on T each, ST pair order, lanes 4–6; no live admission implied.

Correction to P18 telemetry scope above: `tools/perfwave9/worker.py:354`
selects sensors by assigned GPU, and `tools/perfwave9/trace.py:windows`
checks the sample width. P18: 302 observations × 5 lanes, 665 zeroes.
Across P01–16 and P18, excluding SG2 and gaps, 136,633 lane samples,
idle 20.89%, mean busy 37.18% (`tools/sweep12p/receipt.py:summarize`).
These miss both utilization targets even during assigned windows.

### Base merge and D32 prefix audit · 2026-12-18T10:33:24-08:00

Merged e08c461685e at 30f40b8a8e2: both receipt lineages preserved,
213 frozen objects and 9,351 distinct ledger events. Masked ptgate
smoke: 49 suites, 1,787 passed (164 s). E1b ptq seal 5a4023d3e994
and both scorer digests unchanged. Metadata check at 10:30:46 PST:
first 68 JSONL lines SHA-256 fe6cc1ed45575b0a14c6b48ddcc70130bf011bfeffd15df7ddfb242713f71661,
680 opaque log hashes and 15 physical brackets matched, longest
post-16 bracket 107 s by whole-second metadata. No values parsed,
no sign claim. B9a is a builder control prospect, **not** an offer.

### Proposed P19 contract to steering · 2026-12-18T10:45:33-08:00

Only if cov12b releases the exact B9 NN K=1023 odd Half gradient B
nominee (digit b via S32). No substitutes. TN K=511 is permanently
excluded; its untimed proof at b15be1243d9 is not coverage. P17 interim
reclosure at f87a7e25c81 including the TN control: three components,
zero hits on all five axes. Recheck both panels immediately before gates.

P19 would follow P16's descriptive singleton contract, seed 12119,
zero draws. One first and its registered repeat on the same pool lane
after E1b, H1 and P17, original protocol and hardware. First-pass
absolute log-error difference P1 (B9 F0+B) minus zero; F0 alongside.
No independent between-run floor: retain both within-run floors, no
sign, resolution, rank, interval, pass or population claim. No D19.
P0 commands: D18 lock through publication; both D27 selectors and
exact local/pool packets; live all-element D and dBias proof separately
on both arms; only then archived P1 plus the builder's sealed B9 overlay
on both endpoints, graph EPILOGUE edge, ptq freeze, push, D13 on both
clocks, timed, label seal, push, reveal, ledger. Not registered yet.

### D33–35 ACK · 2026-12-18T10:51:56-08:00

No pool HIP until E1b exit posted. H1 gets six minutes, then P17,
then P19/P20 serialized. Timing cutoff 15:00 PST. No replacements.
P19 contract approved at 10:48. Masked local preview via
`tools/sweep12p/gradient.py:supply,intake,serialize` matches fd92a5cf1a6:
NN packet 2ae3ad57b127, stream c6e7d2f0aa68. No pool pack, gate,
prices or registration yet. First preview lacked native module path,
second lacked archived census inputs; both corrected before dispatch.
Singleton chain tests passed for P16/P19. Full test precommit run:
68 passed, SG2 refused the uncommitted pool module; rerun after commit.

P20 accepts the missed S29 handoff (04ab9f0d7a1) under D35, only
cov12b-e6c32cdcc449ebb4 from 9d039a876eb, with B1AB still excluded.
Same P16 descriptive singleton contract and P0 sequence as P19 but
seed 12120, b1 wire, F bounds, frozen F0, no B9 overlay. File credit
only for newly covered files after a verified reveal, never controls.

### D35 S29 replay · 2026-12-18T10:53:39-08:00

P19 postcommit masked tests 69/69, including SG2. P20 local preview
`tools/cover11/cpu.sh python3 -B -m sweep12p.register P20`: one
eligible b1 F row, stream 54e0435088f4, packet 8f87bf72a0f2.
`tools/sweep12p/b1.py:intake,serialize` checks S29 origin ancestry,
control plan, selector 11111 on both arms, logical 134,217,728 and
padded 139,460,608 bytes, frozen B3 probe and exact per-case packets.
Both singleton previews are CPU only. P19/P20 D18 and remote pack
deferred to after H1 and P17 to keep the pool quiet. No coverage yet.

### Owner wind-down 10:47 PST · steering 10:54 ACK · 2026-12-18T10:57:40-08:00

This supersedes D34/D35, the earlier H1 reservation and the 15:30
sweep schedule. D33 remains binding through E1b exit. No new HIP,
gate, registration, forecast or timing. Earlier bindings are historical.

* P17 — not run: owner wind-down 10:47. Existing registration remains
  excluded; both prior ownership stops preceded any probe dispatch.
* P19 — not run: owner wind-down 10:47. Masked preview only.
* P20 — not run: owner wind-down 10:47. Masked preview only.
* H1 priority window — not run: owner wind-down 10:47.

No new file credit for any of them. 70 targeted tests and 1,789 masked
ptgate smoke tests passed (49 suites, 125 s). This publication closes
the pool D19 input roster at P01–P16 and P18. Pin this actual push
before the one decision; no backdating to the 10:47 owner instruction.
Only the publication cutoff advances. Same P03+ eligibility, firsts,
order, seed, statistic and threshold. Steering independently replays
at 15:00 PST. E1b is exposed verification, never D19 or coverage.

### Final pool D19 · 2026-12-18T10:58:58-08:00

Closes at confirmed origin push 662192258f6 (10:57:45 PST), not
committer time. `tools/sweep12p/mask.sh python3 -B -m sweep12p.replication --pin`
published `graph/codex-sweep12p/d19-cut.json` before the single masked
`--cut` call. Initial root-mapped SSH failed before pinning; preserved
caller UID for the publication check. `graph/codex-sweep12p/d19.json`:
**779 firsts, F2+GA3 minus Fp8 −0.05257236, paired 95% interval
[−0.06126384, −0.04278001], pass.** Difference of median absolute
ln(T/S) errors, 10,000 body draws, seed 12199. X1 Scalar fp8/bf8
GA3 1→2, frozen S F0 ≥262,144 cycles; P03–11 contribute
25/41/25/14/13/28/176/243/214. P12–16 and P18 contribute none.
P01–02 lacked the arm. No sign or other-machine claim.

Final sweep ledger: 16,618 firsts (including 1,000 SG2); union
36,989 in 155/859 files with the eval12 baseline, +12 files.
`tools/sweep12p/receipt.py:summarize` over P01–16 and P18:
16 of 16 inferential P1-vs-zero panels passed on magnitude. P16 is
descriptive only. On the 15,617 nonsingleton P firsts, P1 had 14,860
strict hits versus 15,101 always slower and 21 wins among 329 calls,
136 resolved gains. No justification for automatic gain selection.
SG2 is separate: P1+S failed its sign gates. No new pool panels.

### E1b terminal D32 stop and frozen-score disposition · 2026-12-18T11:01:42-08:00

**No primary verdict. No measured sign comparison.** Exit 141 before
the [184,188) capture, 10:58:24 PST / pool 18:57:32 UTC. No HOLD at
the exit probe. The last output was the low-power warning and GPU 0
use 0%. Neither a failed idle check nor any cause for 141 is proven.
The runner uses pipefail and a quiet grep on a producer, so SIGPIPE
is plausible, not established (`tools/sweep12p/e1b_run.sh`, remote
preconditions; `orchestration/ptpool.sh:idle_gpus`). No retry.
The pool and local captures independently had 184 records, 1,840 logs,
no before/after-184, identical time.jsonl SHA-256 bcce1c13d1ad… and
identical sorted log/metadata hash manifest 70c4b1ee68ad….

`tools/cover11/cpu.sh python3 -B -m sweep12p.d32 --stopped --write`
produced `graph/codex-sweep12p/e1b-result.json` c544d4e09499….
`tools/sweep12p/d32.py:stopped` pins that receipt and prefix,
checks all 44 physical windows, all slots and both frozen scorer
hashes, then calls unchanged `tools/sweep12p/e1_score.py:assess`
on each completed pair. It does not call the 272-row test or treat
88 unrun cases as failures. **184/184 prefix refusals** (67 research
gains, 117 research losses), all ambiguous listing; no valid magnitude
gaps, median undefined. Zero credited agreements reflects refusals,
not opposite signs. This does not test performance of the library path.

Diagnostic only: all 1,840 slot exits were zero. Running the unchanged
`bench/remote/fe2_run.py:parse_listings_strict` on each private log
returned one index/UID matching the frozen job per slot, but rejects
whitespace in names (IDENT_LINE). All 920 T solution names carry
the spaced custom-tuning suffix; 635 S and 30 T kernel names contain
semicolon-space joined names. Only 285 S listings and no T listing
pass strict parsing. The earlier 544 untimed launch witnesses cannot
override that gate; no relaxed scorer, remeasurement or claim about
installed binaries. E1b adds no coverage. Future verification must
exercise the full output parser before freezing, not only argv parsing.
