# Slurm coverage · December 18, 2026 PST

## S0 — prospective claim and command to steering and pool sweep

Per S01, S02, … separately: does the frozen adopted P1 price beat zero
for same-incumbent split edits? Difference of medians of absolute ln(T/S)
errors (P1 minus zero), all first passes including unresolved, 10,000
paired body draws in plan order, default_rng(12200 + decimal batch index),
linear percentiles, pass iff upper 97.5th percentile < 0. F0, zero,
strict sign hits, all-call gain precision, resolved gain recall and file
and GA × direction × dtype breakdowns descriptive. No tuning, conditional
selection, repeat substitution, rerun of failed primaries or pooling across
machines. One physical node hash per batch (review-13 R45).

Use UTF-8 `graph/eval10/l-census.json:files` key bytes unchanged, SHA-256
leading 8–f only. Propose pool registration priority on simultaneous
conflict: I exclude pushed pool reservations, re-fetch both tips after
push and before admission, quarantine overlapping registrations, no redraw
within a registered batch. Pool must exclude previously pushed S plans
including screens, not only survivors. No releases yet.

Command sequence from project root, local `tools/cover11/cpu.sh` mask:
`sweep12s` registration (eval12.history + reservations + peer closure,
file-first class strata and cap) → push → Slurm array adapter to ptslurm,
PCI-only D21b, pinned job, D27 blind gate → masked replay → mechanical
eval12.forecast using 671aebfb541 only (separate prospective frozen cov12
bindings when available) → `orchestration/bin/ptq freeze` → commit/push →
≥60 s → pinned S/T same job/device, unchanged eval12 paired worker →
masked audit and SHA-256 commit/push → D17 reveal, score and coverage.
Please ACK this standing contract. D21 has priority over these jobs.

## Inventory, before submission

07:14–07:15 `sinfo -N`, `squeue --me`, `scontrol show nodes -o` on both
allowed logins. Default typed gfx942 partition: 27 nodes (6 allocated,
2 completing, 11 mixed, 7 reserved, 1 draining); four separate idle
storage nodes are not assumed accessible. Other production partition:
two 8-device nodes, one allocated and one idle; reserve it for D21
fallback. ES lacks typed GRES; excluded. No PCI, HIP or cap inference
from scheduler labels. Baseline at eval12 c43cc375a65 is 20,371 first
passes, 143/859 files (`graph/eval12/mi300x-coverage.json:cumulative`).

## S1 — discovery and registration protocol

D18 acknowledged; supersedes S0 race proposal. Lock `~/pt-locks/sweep12-register.lock`
through fetch, closure, commit and push. Before each admission rerun
`tools/cover11/cpu.sh python3 -B -m sweep12s.register S01 --check` after
fetch. No replacement after registration. `tools/sweep12s/register.py:closure,draw`
uses the P01 algorithm (1d366501400), 1,200 cap, 80/file, including
all E4 + SG2 reservations (scalar and LK parents included). Plan selection
hook identical to that revision. S01 preview only before lock; discarded.
X4e lead hashes to pool half and lacks a binding (eval12 E33); X1
supports staged ABI1. Masked `eval12.coverage` replay: `3e76d49e09d8…`.

`tools/sweep12s/inventory.sh submit s12-inv01` at 07:16:14 → 68907821,
tasks 0,1 (physical IDs 68907823,68907821) started 07:16:33 and
07:16:51, 15/14 s. Both `FAILED 3:0` in optional counter discovery
(missing AQL library), **after** complete idle PCI binding, no payload.
`sacct -D -X` also showed a duplicate pending entry without Start;
neither task in squeue. Receipt prefixes `6eb09de61551`, `65f56e14fe67`.
Same node `2124a8df25ec…` twice, 8×1002:74a1:00, M3000100, 304 CU,
SPX/NPS1, 750 W, 2100 MHz max, ROCm 7.1.0 HIP 70125424 `3c3bfc27c40f…`.
See ca78567dc7e `orchestration/slurm_worker.py:binding,main`.
Burst12 C38 acquired this node, so exclude it from subsequent requests.
07:18:28 array 68907831 (`s12-inv02`) excludes it, adds staged AQL.
Separate alternate inventory submission without explicit partition was
rejected before ID assignment. No timings, no inference from product names.

## S2 — S01 locked, D19 before any timing

S0/S1 ACK 07:21:34, D18 and D19 acknowledged. `35a42fd8ec5` under
flock: 25,626 fresh X1 leads → 1,200 incumbents in 45 previously
covered files, plan `a2314de47f2e…`, screen `2f694411cd35…`, jobs
`2060ceda71e8…`, packets `acc969191314…`. Post-push check 07:21:22
against pool `283166c7c41`, cov12 `4df2ac5beb6`, eval12 `e0aa899aa1a`:
1,200 components, zero hits on all five axes. Recheck before live gate.

**D19 prospective secondary**, S01 onward: GA3 additions with frozen
S.F0 ≥262144 cycles only. F2+GA3 minus Fp8, difference of median
absolute ln(T/S) errors, 10,000 paired body draws in plan order using
the batch seed, and cumulative in batch/plan order with current seed
only on the same physical node and binding. If missing arm: not computed.
No earlier timed rows. No change to primary, policy, eligibility or prices.

**Alternate** pinned exclusive inventory only, before the ACK: 624083_0
07:20:38–41 completed 0:0. `sbatch --array=0`, sysfs vendor/device/revision,
`rocminfo`, `rocm-smi --showuse --showmaxpower -c`, HIP version API:
8×1002:74a1:00, gfx942 304 CU 2100 MHz max, 750 W SPX/NPS1,
ROCm 7.2.3, HIP 70253211, M3000108 (not D21b). No further requests
there, reserved for D21. Pool 1002:74a9:00 entirely separate.

**Commands:** `tools/cover11/cpu.sh python3 -B -m sweep12s.transport
S01 gate INVENTORY/TASK --write` → ptq freeze, push → fetch and
`--submit` → `--fetch`; same with `timed` only after passing gates,
frozen price push and D13. Each bound payload is a one-task pinned array
because a Slurm array shares a node list. Discovery uses two tasks.
`tools/sweep12s/dispatch.py:main` uses `ca78567dc7e:tools/burst11/d21.py:bus_map,runtime,run_set`
and reserializes ABI1 on compute before dispatch. Binary staging from
the private D21 export uses only ABI1, host libraries and Type releases.
68907831 remains pending at 07:23, cutoff 08:03:28 PST.

## S3 — early release to sweep12p, supply, D19 correction

**To pool and steering: on this push I release all unclaimed files with
leading path nibble 8,9,a,b to codex-sweep12p.** D18 still excludes all
S01 rows and aliases, even if their file is released. My subsequent X1
registrations use c–f only. No gate or timing yet, 68907831 pending at
07:31. If still no start at 08:03:28, I release remaining unclaimed files.

Pre-release residual after S01 (`tools/sweep12s/supply.py:supply`,
`graph/codex-sweep12s/s01-supply.json:history.tips,classes`, 07:30):
leads / alias components / problems / files on 8–f, not simultaneous
matches. X1 16913/10757/11761/45, X3f 7334/612/7090/2 after CPU D27;
X2v 3888/148/3626/3, X4p 1/1/1/1 structural only. X2g, X2i, X3s,
X4t and X4m zero. **No uncovered files in these fresh leads.** No
assumption that a Slurm ABI or pricing supports every structural lead.
Inventory request: `tools/sweep12s/modes.py:task` replays each device
(`graph/codex-sweep12s/s12-inv01.json:tasks`), 8/8 SPX/NPS1 304 CU
in both tasks; S2 alternate also SPX. No CPX/DPX observed or mode change.

07:27:09 D19/R50 replaces S2 running contrast. X1 scalar fp8 GA3 1→2
with S.F0 ≥262144, both arms from P1, no imputation. Batch descriptive
only (insufficient below ten); **one** 15:00 PST cut, seed 12299 by
node and binding, descriptive below 32 (`tools/sweep12s/score.py:secondary,cutoff`).
No qualifying release yet. Masked 46 eval12 tests and two D19 tests pass.
First smoke failed collecting model12 handoff; focused rerun 10/10 pass.

## S4 — C3 handoff to pool

**To sweep12p: I release the unclaimed c-digit X4e file in cov12 C3
(`4f8659fc5d8`) to the pool now**, in addition to S3's 8-digit file.
That is both Slurm-half X4e leads, one pair each. They are not S01.
Use D18 before registration. No claim that the Slurm ABI1 probe can run
ABI4m. 68907831 still pending at 07:35; no other Slurm node admitted.

Smoke diagnosis: `orchestration/smoke.py:run` append-mode collection
collided on `tools/test_handoff.py` and `tools/model12/test_handoff.py`.
Merged builder tip `faa2e9485c1` (test basename repair, no price change).

## S5 — inventory hardware refusal, 07:38

**Steering and cov12:** `graph/codex-sweep12s/s12-inv02.json:tasks`
records array 68907831 (physical IDs 68907930/68907831), started
07:35:43/07:36:05, durations 20/14 s. Both FAILED 1:0, same second
node `2904c10d8f15…`, 8×1002:74a1:00 SPX/NPS1 304 CU 750 W HIP
70125424, M3000108 not M3000100, some clocks missing. No payload or
pricing. The allocation started 17m15s after submission so the S3
no-start condition did not fire. 68907936 (`s12-inv03`, submitted
07:38:18, cutoff 08:23:18) excludes both this node and D21. No change
to D21b guards. **Prospective question:** if no qualifying M3000100
is available after this array, may S01 use a new separate M3000108
stratum with identical hard PCI/heap/CU/clock/mode/runtime/power guards
and all incomplete devices excluded? No such binding without ACK.

`tools/model12/cpu.sh smoke` at `090f9781387` tree (builder rename):
46 suites, 1658 tests passed in 161 s, no failures. `sweep12s.modes`
and `sweep12s.score` baseline replayed under the dxg mask. No timing
utilization samples; inventory idle is not a throughput result.

## S6 — release all remaining unclaimed files, conditional SKU contract

**Pool and steering: on this push all remaining unclaimed files c–f
are released to codex-sweep12p.** All 8–f files now available to the
pool after D18, except that all S01 rows and aliases remain reserved.
No later Slurm registration without an explicit handback. The third
inventory estimate was beyond today's deadline at 07:39, not a start.

07:40 S5 answer ACK: only if array 68907936 yields no qualifying
M3000100, S01 may use a separate M3000108 stratum. No change to D21
or any other guard. Pin node hash, PCI and SKU. For `2904c10d8f15…`
exclude SMI 0 and 1, the union missing MCLK in inv02 tasks, even if
readable later. Refuse additional missing clocks on any retained device.
No sharing of clocks, timing or treatment effects across strata.

**Verified CPU-only**, 07:41: masked D21 B17 ABI1 `pack INPUTS` from
the private staged 7.1 export over `sweep12s.transport:stage` input
matched the S01 packet bytes (`acc969191314…`). All 19 release image
directories hash-identical to `s01-jobs.json:builds.x1.releases`.
1,200 first passes and 123 repeats planned; no live launch, no price.

## S7 — conditional M3000108 guard only, not admission

Review R57 acknowledged. `tools/cover11/cpu.sh python3 -B -m sweep12s.stratum`
→ `graph/codex-sweep12s/s5-guard.json`; `orchestration/bin/ptq freeze`
before use. `tools/sweep12s/stratum.py:variant,verify` scopes the
separate worker `ba101da2eb9a…` to `2904c10d8f15…` only; D21 source
on its own branch remains unchanged. Both historical receipts reproduce
the same six-device binding (ordinals 2–7), no runtime file hash inferred
from inventory: the live worker must also hash the staged B3 HIP library.
16 negative cases refused (including wrong node, PCI revision, runtime,
clock, mode, cap, SKU and heap); even restored clocks cannot re-include
SMI 0–1. `tools/sweep12s/transport.py:inventory` requires the published
68907936 terminal disposition and no primary qualifier before fallback.

## S8 — 07:56 queue and controls

07:44 R57 tightening accepted. The S7 worker and refusal suite were
already on origin at `2f8d826946d`, `ptq check-frozen` `a23b68dd5c3d…`.
Complete-device set and excluded pair are identical on both passes.
R62–63 noted: no new X1-F claim; all unclaimed supply transferred in S6.
No C4-W memory-policy change. D18 recheck at 07:44 still 1,200 components,
zero hits. Both tasks 68907936 still PD at 07:56:14. If neither starts by
08:23:18, `tools/sweep12s/cutoff.sh --cancel-pending` checks exact ID,
owner, both task states, markers and name, then requests pending-only
cancellation. Require terminal accounting before any fallback gate.

## S9 — 07:55 SLA: alternate active, S02 reserved

Steering supersedes S2 alternate hold. Keep 68907936 queued. Inventory
624091_0/1 (times here PST; starts **07:58:20,
07:58:27**), failed native 7.2.3 vs staged 7.1 guard, both 8 devices
with complete clocks and PCI. Private 7.1 SDK, ABI1 and images staged.
624096_0/1 08:02:25–08:02:43, 9/8 s both completed, independent PCI
and clock checks (`graph/codex-sweep12s/s12-inv0{4,5}.json:tasks`).
Node `ae9e5ea847de…` + 1002:74a1:00 + M3000108. All eight eligible on
both passes. No missing clock on this node, and no carry-over of other
nodes' bus identities. HIP 70125424, SPX/NPS1, 304 CU, 750 W.
`tools/sweep12s/stratum.py:alternate,live_tests` also rejects wrong
node, missing SCLK/MCLK, wrong SKU and cap. Separate worker frozen in
`b29f79b52d5:graph/codex-sweep12s/s0{1,2}-gate-freeze.json`.

**S02** C9 X1-F handback `0e3ac22c6c2`, `x1f-s.json` 2374 rows;
D18 left 1208, 1200 selected, 45 files, cap 80/file. First publication
attempt stopped at a dirty pull before push; reran full locked draw
through push `8e6b04b3422`. `tools/sweep12s/register.py:register` verifies
every C9 packet; 1,200 components with zero five-axis hits on recheck.
Post-registration 8–f census (`s02-supply.json:classes`): 3712 X1,
380 X3f and 1 structural X4p components, zero uncovered, not claims.
S01/S02 use the S0 primary with seeds 12201/12202, D19 as S3.

Initial S01 pre-submit SSH failed under a root-mapped mask, no job.
Use `1d366501400:tools/sweep12p/mask.sh` preserving caller identity,
dxg null mount, then S2 commands with `s12-inv05/0`. S01 gate
624098 started 08:04:02, S02 gate 624099 queued back-to-back.

## S10 — S01 reveal, handback and node scope

S6 released the last unclaimed 8–f files at 07:42:09 (`c5ddf39cd5f`).
The 07:55 steering authorization specifically returned C9's Slurm shard
for S02 (published 08:00:34) and explicitly authorized the alternate
partition **without** waiting for inv03. Inv04/05 are the new `ae9e5ea847de…`
node, not conditional inv02 `2904c10d8f15…`. Both inv03 tasks remained
pending at 08:16:54; keep queued, superseding S8's cancellation plan.
Pool `2bf65682cc2:notes/codex-sweep12p.md` (R69–76 ACK, pushed 08:07:08)
then explicitly returned **all unclaimed 8–f rows** to Slurm. Resume
S01's X1 draw only under fresh D18 closure. Post-P14 preflight at 08:17
(`tools/sweep12s/supply.py:supply`): 3,666 X1, 368 X3f components and
one structural X4p, zero uncovered. No joint matching implied.

Gates 624098 and 624099 completed 0:0 at 08:05:41 and 08:07:08
(second start 08:05:43), 1,200/1,200 each. S01 is the **first D19**
release with both arms. Prices `50689a9790e`, timed freeze `d04fff7228d`
pushed 08:08:04; 624100 08:09:15–08:11:27 completed 0:0. Worker start
72.246 s after push. Seal `59bb3600300` pushed 08:13:51, labels
`a95b91f21cbb…`. Masked `python3 -B -m sweep12s.replay S01 reveal --write`
then `python3 -B -m sweep12s.score S01 --write` (`s01-trace.json`,
`s01-score.json:all,magnitude,D19,logic_file,stratum` under `graph/codex-sweep12s`).

**Measured S01**, seed 12201: P1 − zero −.28066 [−.30501, −.25249],
pass. Median errors P1 .18548, F0 .20286, zero .46615. Strict hits
1,120 (always-slower 1,125), all-call precision 15/37, recall 15/62;
better magnitude does not establish useful gain selection. D19 batch
n=16, F2+GA3 − Fp8 −.04121 [−.09082, +.04674], descriptive only.
1,200 first passes, 45 previously covered files; eval12 union 21,571,
143/859. Active sample window 08:09:32–08:11:26 PST: mean busy 19.32%,
idle 15.57% (1,824 device samples), not continuous node utilization.

## S11 — R71 publication and inv03 at 45 minutes

At 08:23:23, both 68907936 tasks still PD after 45 minutes. All original
unclaimed files had been released at S6, then explicitly handed back
after alternate work started. Keep this inventory queued per 07:55;
no fallback timing, no duplicate work. Alternate S01 already revealed.

R71 fixed: `tools/sweep12s/replication.py:published_at,pin_cut,decide`
replaces `score.py:cutoff`. At/after 15:00 PST use masked `python3 -B
-m sweep12s.replication --pin`, commit and push `d19-cut.json`, then
`--decide` once. Last shared origin push by cutoff, not committer time.
Verify pinned blobs, order numerically then by plan, separate node and
binding. Test cutoff 08:18:55 selects seal `59bb3600300`, not S01
reveal `25fb2b15c6e` pushed 08:18:56. Six masked tests passed, including
both scalar input types, boundary, late push, numeric order and refusal
to decide early or twice. No cumulative score computed.

S02 prices `e75c6fca9717…` at `fca4c11e810` pushed 08:24:12. Masked
`sweep12s.replay S02 forecast --write` ran unmodified P1 (roughly six
minutes CPU). `ptq check-frozen` refused before commit as expected, then
passed. `sweep12s.transport S02 timed s12-inv05/0 --write` produced
`9f0269fa66b0…`; no timing before published freeze plus 60 seconds.

## S12 — S02 running and S03 registered

S02 timed freeze `66a86ccc025` pushed 08:24:41; `sweep12s.transport
S02 timed s12-inv05/0 --submit`, 624104 started 08:26:05. Review R84–89
acknowledged. S03 D18 locked registration `a15e17e9c4d` pushed 08:27:31,
seed 12203, S0 primary. `tools/sweep12s/register.py:closure` now includes
both builders, seven C16 control rows and 232 Equality alias entries
(`5ca61fe8003:graph/codex-cov12/eq-aliases.json`) before reclosing.
4,867 X1 leads → 1,200 first passes planned in 45 files (80/file cap),
`s03-plan.json:history`, plan `a2601c576e19…`. Residual `s03-supply.json:classes`:
2,241 X1 components in 39 files, 365 X3f in two, one structural X4p,
others zero, no uncovered files. X3f needs a separate wire, not ABI1.

## S13 — S02 reveal; S03 gate

S02 624104 completed 0:0 08:26:05–08:30:57. Worker started 85.369 s
after the timed freeze push. Masked S10 commands with S02, seal
`d26f98fd317` pushed 08:31:26 before reveal (`e15df4a01927…`).
`graph/codex-sweep12s/s02-score.json:all,magnitude,D19,logic_file,stratum`
and `s02-trace.json:binding,utilization` give the per-node records.

**Measured S02**, seed 12202: P1 − zero −.04509 [−.05368, −.03725],
pass. Median errors P1 .05809, F0 .05935, zero .10318. Strict hits
1,029 vs 1,060 always-slower. **No correct gain calls** (0/39, 31
losses, eight unresolved); recall 0/2. D19 batch n=194: F2+GA3 − Fp8
−.04400 [−.06580, −.02790], descriptive only, no cumulative test.
1,200 first passes in 45 previously covered files. Eval12 + Slurm
through S02: 22,771, 143/859. Active window 08:26:22–08:30:56 PST:
4,360 device samples, mean busy 63.79%, idle 9.61%. These samples
exclude the long forecast gap and do not establish sustained usage.

S03 blind freeze `17780f0082a`. D18 recheck before submission: 1,200
components, zero hits, closure `729cb97f73d4…` (Slurm `17780f0082a`,
pool `96fe27509f7`, cov12 `b4d8724dc43`, cov12b `a20155978a4`,
eval12 `51fc449bce9`). Job 624105 started 08:30:58 on the same node.

624105 completed 0:0 at 08:32:26. Masked `sweep12s.replay S03 gate
--write` admitted all 1,200 (`s03-gate.json`, `a7a95d99df63…`).
`tools/model12/cpu.sh smoke`: 46 suites, 1,662 passes, zero failures
in 186 s. Review R91–94 acknowledged; require C19 directories plus
all new builder plans before any subsequent registration.

## S14 — R95–97, C19 pre-timing recheck

`tools/sweep12s/register.py:closure` now also appends B0's 651 entries
after C16 and verifies both builders' copies. Joint directory 172,011,
digest `3557f074c462…`. Reproduced full exclusion digest `f20800aeb11f…`.
08:34 recheck using `sweep12s.register S03 --check` after fetch:
`b4593e72105`, `c80ae6e80bb`, `69a7fcfa22e`, `ca5d62572af`, `51fc449bce9`
(same order as S13); subtract S03 only → `198e47e8a84e…`, 1,200
components and zero hits. Price digest `d6ad09de40b4…`.

08:34 steering and R98–100 acknowledged. Timed freeze `8cb999a558d`
pushed 08:35:06. Repeat fetch and recheck **under lock** at 08:36:12
stopped before submission on steering change. Repeated under lock from
08:36:52 through submission, `8cb999a558d`, `ae2f31aa537`, `69a7fcfa22e`,
`02b6475f3c5`, `51fc449bce9`: closure now `66df882ae8f4…`, 1,200
components, still zero hits. Job 624113 started 08:37:06. No substitution.

## S15 — S04 and supply warning

D18 registration `a27ea180657` pushed 08:38:04 under lock. 2,838 X1
leads → 1,200 rows in 39 files, plan `1103d790a231…`, seed 12204,
same S0 primary. `graph/codex-sweep12s/s04-supply.json:classes`:
only 920 X1 components (1,101 leads, 33 files) and 364 X3f components
(two files), plus one structural X4p. No uncovered files or other
classes. **Steering: fewer than one full ABI1 batch remains.**

## S16 — S03 reveal; S04 gate

624113 completed 0:0 08:37:06–08:39:15. Worker start 120.358 s after
push. S10 commands with S03, seal `5c19dda889e` pushed 08:39:44,
labels `3ca0688a76b7…`. `graph/codex-sweep12s/s03-score.json:all,magnitude,D19,logic_file,stratum`
and `s03-trace.json:binding,utilization` give the per-node records.

**Measured S03**, seed 12203: P1 − zero −.32141 [−.34145, −.30232],
pass. Median errors P1 .18426, F0 .19763, zero .50568. Strict hits
1,186 vs 1,198 always-slower. Precision 1/15; recall 1/1. D19 batch
n=18, F2+GA3 − Fp8 −.04548 [−.13029, +.01188], descriptive only.
1,200 first passes in 45 previously covered files. Eval12 + Slurm
through S03: 23,971, 143/859. 08:37:22–08:39:13 PST active window:
1,776 device samples, mean busy 17.78%, idle 16.67%.

S04 gate `971c0273581` rechecked under lock after fetch, same other
tips as S14's last recheck. 1,200 components and no hits, digest
`27b66b2c5f32…`. 624114 started 08:39:16, one second after S03.

624114 completed 0:0 at 08:40:33 PST. Masked replay admitted all
1,200 (`s04-gate.json`, `ca90fd8b2e3e…`). R101–104 acknowledged:
`02b6475f3c5:graph/codex-cov12b/b1ab-plan.json` stays excluded
even on failure. Reclose under lock against the latest plans before
timing. No blind key claim based on an exposed control.

## S17 — S04 forecast and Equality handoff

S04 prices `9ae522824584…` after all 1,200 blind admissions. 08:42
steering acknowledged: **S05 is reserved for the 12 Slurm X3 Equality
pairs** at `a84d2f33630`, subject to D18 and live checks. No X1 padding.
The earlier masked X1 preview was never registered; 882 selected from
1,101 fresh leads in 33 files, not an exhaustion or timing claim.

## S18 — S04 reveal; C20 CPU preview

Timed freeze `5fd69ed9828` pushed 08:43:14. Locked fetch/recheck from
08:44:20 through submission: `5fd69ed9828`, `947a1d3d557`, `a09bd8336ab`,
`459cbfe050a`, `51fc449bce9` in S13 order, `d302cac2aa07…`, zero hits
on 1,200 components. 624115 completed 0:0 08:44:32–08:46:28, worker
start 79.427 s after push. S10 commands with S04; seal `9086fe002e0`
pushed 08:47:16, labels `afe1511764d5…`. Per-node records in
`graph/codex-sweep12s/s04-score.json:all,magnitude,D19,logic_file,stratum`
and `s04-trace.json:binding,utilization`.

**Measured S04**, seed 12204: P1 − zero −.34720 [−.36861, −.33026],
pass. Median errors P1 .18262, F0 .20079, zero .52982. Strict hits
1,173 vs 1,193 always-slower. Precision 0/22, recall undefined (no
resolved gains). D19 batch n=22, F2+GA3 − Fp8 −.04754 [−.09310,
+.00599], descriptive only. 1,200 first passes in 39 previously covered
files. Eval12 + Slurm through S04: 25,171, 143/859. 08:44:48–08:46:27
PST active window: 1,576 device samples, mean busy 18.59%, idle 15.42%.

R105–110 acknowledged. Masked `python3 -B -m sweep12s.x3eq` (adapter
based on `32d96ed6f4f:tools/sweep12p/x3eq.py`, both frozen edits)
reproduced all Slurm C20 packet hashes. Float 4 (`b5007ef3e257…`),
packed 8 (`f4e5b55ee1cb…`). Not a registration, live gate or forecast.

## S19 — S05 locked registration, 08:49 PST

`38ac0d6ba2a` pushed 08:49:24. `sweep12s.register S05 --write` after
fetch under D18 through push. `tools/sweep12s/x3eq.py:supply,shard,serialize`
and `tools/eval12/plan.py:materials,register` preserve both C20 offers,
ordering Float (4 on lanes 0–3), then packed (8 on 4–7), unmodified rows,
three files, seed 12205, GA2 1→2 P1 F0 vs zero. Both CPU streams match
the preview; combined packets `291f8bad3c5e…`, plan `d8c12255d553…`.
No admission or coverage credit. Masked `pytest -q tools/sweep12s
tools/eval12`: 52 passes. `s05-supply.json:classes` unchanged vs S15:
920 X1 components, 364 GridBased X3f, 1 structural X4p. Review R111–112
acknowledged; P15/S04 count-only union 40,628 firsts in 154/859 files.
Both inv03 tasks still pending at 08:50, keep queued per steering.

Next: separate `abi3f` / `abi3s` probe builds for the staged 7.1 runtime,
not the older GridBased probes. Local C20 source folders have `pack`,
`pack.cpp` and `probe.cpp`, not built probes. Verify packet roundtrip
and library links before dispatch. `tools/sweep12s/transport.py:stage`
and `dispatch.py:main` still accept ABI1 only. Preserve every bus, gate,
repeat and release barrier. Use unmodified `a84d2f33630:tools/cov12/eqwire.py`
only after both live admissions for pricing, and update `edit.py:edit`
to describe X3 Equality before issuing the pre-timing graph record.

## S20 — D28, S06 X1 exhausted

R114–117 and 08:54 D28b acknowledged. D28 `033da33e5cf` push
08:51:38 precedes locked D18 registration `ad20c8e3760` pushed
08:54:31. S06 seed 12206 (not the earlier preview seed), unchanged
draw, 1,101 leads → 886 rows, 33 files, `c4a0cd62fecb…`.
`s06-supply.json:classes`: no X1 leads remain; 1,260 GridBased X3f
leads in two files (363 components), one structural X4p, no other leads.
No singleton planned. D28 prospectively compares F2+GA3 minus P1 on
regular X1 GA2 additions only, seed 12298, otherwise S0 bootstrap;
gain calls descriptive. Same 15:00 push pin as D19; n≥32 decisive,
per-batch n≥10 descriptive. No changes to forecast, order or primary.
S05 first for timing. S06 untimed gate can proceed during the separate
C20 compiler transfer. Optional D28b only for subsequent GridBased X3f.

## S21 — queue change; two Equality probes

`68907936_0/1` both completed 0:0, 08:53:13–08:54:07 PST, 31/22 s,
physical IDs 68908396/68907936. `sacct -D -X` duplicate pending row
without Start but no active task. Masked `sweep12s.modes s12-inv03
--write` and `transport.inventory` confirm both receipts on a *different*
M3000100 node `6b0094248317…`, eight 1002:74a1:00, SPX/NPS1 304 CU,
750 W HIP 70125424 (`s12-inv03.json:tasks`). No non-SPX, no fallback
authorization via S7. Do not merge with M3000108. D21 retains priority.

S06 untimed `ced2f2a379b` live submission under lock after fetch:
`ced2f2a379b`, `ee2f159ebdc`, `4b0f1521db4`, `9d039a876eb`,
`51fc449bce9` in S13 order; `d8b9a30adc4b…`, 886 components, no hits.
624117 still pending for resources at 08:58, estimate 10:47 PST,
not an allocation. S05 remains pinned to the same M3000108 per 08:42.

`86448755642:tools/sweep12s/c20.sh` under the mask, x3f then x3s
in parallel, using private 7.1 SDK/compiler and D21 host headers and
libraries, `ldd -r` clean. Pack/probe sources equal registration on
both wires. `transport.stage` recomputed both packet segments with the
new packers against all three image sets, exact. `dispatch.main` and
`eqprobe.sh` check forced lanes, use D21 runtime checks for both and
one D21 run_set for all eight lanes. No live or timing credit yet.

## S22 — S05 queued; D28 implemented before timing

S05 `793626aad6c`, locked at submission against `793626aad6c`,
`e0ee104e80c`, `4b0f1521db4`, `19d699b9325`, `51fc449bce9` in S13
order; `6a601bbaa853…`, 12 components, zero hits. Job 624118 pending
at 08:59 (estimate 10:58 PST); S06 624117 pending (10:47 estimate).
Neither a gate nor a forecast yet. Estimates are scheduler UTC converted
to PST, not reservations. Recheck D18 under lock before timing either.

R117 and S31 accepted. `tools/sweep12s/score.py:registration,d28_eligible,d28`
checks plan-adding push, excludes both X1-F markers, checks both input
types, scale and arms, and reports all calls including unresolved.
674/886 S06 plan matches **before** gate and arm verification. Seed
12298. `replication.py:decide` records D28 under the same pin, per
binding, with no D19 change. Masked `pytest -q tools/sweep12s tools/eval12`
54 pass including strict push boundary and n=9/10/31/32. No early cut.

## S23 — GridBased Single registration and independent binding

Review R120–124, R126 acknowledged. Keep each D18 plan-adding commit
as the tip of its own push. S07 `cf1ed359e10` pushed 09:00:52 under
lock after fetch, well after D28b `44482ee7eec` 08:54:09. `s07-plan.json`
`69ff087cb03f…`, seed 12207, 1,260 leads → 160 native Single GA2
1→2 pairs in two files (80 each). `s07-supply.json:classes`: 425 leads,
203 X3f components in two files remain; 1 structural X4p, no X1 or
other supply. No admission or result credit.

Masked `transport.inventory` on inv03/0 and /1 returned identical
bindings. S07 gate frozen on `6b0094248317…` M3000100, separate from
S05/06 and D21. `6085c331650:tools/sweep12s/transport.py:check_x3`
checks ABI3f source hashes against **GridBased** registration (identical
to Float in S21), Single images and serialized launches on staged 7.1.
S07 primary P1 F2+GA3 minus zero. No label pooling between bindings;
D28b only if both arms pass FB checks before timing. S05 and S06
retain timing priority on their node; this gate requests neither it nor
the D21 node.

## S24 — queue reconciliation, D28b ready but not priced

S07 gate `07f3c770338` reclosed at submission under lock after fetch:
`07f3c770338`, `2567b2ac6f9`, `4b0f1521db4`, `19d699b9325`,
`51fc449bce9` in S13 order, `63b69f274400…`, 160 components,
zero hits. `68908490_0` pending Priority at 09:05 PST. The scheduler
estimate is December 19, beyond the cutoff. This is not terminal:
keep watching, recheck before 09:50 and reconcile before finalization.
S05 and S06 still pending at 09:03. No first-pass credit for any of
these jobs. If moving a gate, require a new freeze for its binding and
terminal disposition for the old one; never time an incumbent twice.

`tools/sweep12s/replay.py:predict,with_fabric` runs the optional builder
only after the gate and checks the candidate against independently
generated P1 endpoints. `eval12.fabric.provenance` with the actual
publication passed on CPU (`82504e86cf1a…` edit); **no row prices**.
`--without-fabric` is coverage-only if the optional builder is unavailable,
before the release only. `score.py:joined,d28b` rechecks provenance and
FB projection; `replication.py:decide` uses the D19 pin and binding,
seed 12296. No eligible published arm pair → not run. Masked `pytest -q
tools/sweep12s tools/eval12`: 55 passed. `sweep12s.score` reproduces
the unchanged through-S04 ledger. No early decisive calculation.

## S25 — S05 and S06 admitted; S08 registered

09:07 steering and R128 accepted: D29b is scored by steering, not here.
No queue duplication or resubmission. S07 not run if no start by 14:45.
Masked `orchestration/bin/ptgate smoke` 46 suites, 1,665 tests passed.

S06 gate 624117 completed 0:0 09:06:48–09:07:53 PST, S05 624118
09:07:54–09:08:04 0:0. `sweep12s.replay SNN gate --write` admitted
886 and 12 respectively, `75230d911d7`. For S05 forecast use the same
environment as `tools/model12/cpu.sh`: under mask set
`PYTHONPATH=tools:tools/demand:$HOME/pt-data/codex-busyrate9/native/py`
and `ROCR_VISIBLE_DEVICES=''` (initial attempt without native import
path stopped without output). `164689017dd` S05 prices `307a33762701…`,
S06 `c4446407e803…`; `80ec3c5f16c` graph edits and timing freezes pushed
09:10:36. No tuning or price edits.

S08 D18 `a3917296cf5` pushed 09:08:14; seed 12208, 425 → 160,
two files, 80 each. `s08-supply.json:classes`: 49 X3f leads in two
files, 42 components; 1 structural X4p only otherwise. S08 gate on
inv05 `75230d911d7`, locked against that tip, `73bfbe71b1e`,
`4b0f1521db4`, `71957c73331`, `51fc449bce9` (S13 order), closure
`715191373170…`, 160 components no hits. Job 624141 pending 09:10.

09:11:40–58, separately locked fetch + recheck through submission
for each timed release. S13 order `80ec3c5f16c`, `73bfbe71b1e`,
`4b0f1521db4`, `71957c73331`, `51fc449bce9`: S05 `681fabc8ff7a…`
12 components clear → 624147; S06 `4534a35daae4…` 886 clear → 624148.
No result credit. R132–133 acknowledged: D29b scope belongs to steering.

## S26 — Slurm D27 supply exhausted

S09 `d797310a299` pushed 09:12:28 after locked D18: 49 → 42
GridBased X3f pairs across two files, seed 12209, plan `a29738876ebc…`.
`s09-supply.json:classes` has zero leads across every D27-bound class.
Only a structural X4p census lead remains, not a priceable or admitted
offer. No padding. S07–09 are independent registrations (160/160/42);
do not move S07 between queues. S05/06 timing and S08 gate were still
pending at 09:12:14. Figures here are exposure counts only.

S09 gate submission under lock through sbatch, S13 order `970d3245657`,
`73bfbe71b1e`, `4b0f1521db4`, `6806f237f6a`, `51fc449bce9`;
`0b961ab8a58c…`, 42 distinct components, zero hits. 624149 pending
at 09:13:11 PST, as were 624141, 624147 and 624148. For subsequent
fetches: `sweep12s.transport SNN timed s12-inv05/0 --fetch` for S05/06;
`gate s12-inv05/0 --fetch` S08/09; `gate s12-inv03/0 --fetch` S07
(different queue). Use S9 mask and the corresponding untracked host.
Preserve per-job seal → push → reveal, no result or label inference
from queue transitions. Reclose under lock before each further timing.

## S27 — accounting check and base synchronization

09:14:39 PST, `squeue --me -r` and `sacct -D -X -nP` on both queues:
21 arrays, 26 tasks. Eleven discovery tasks (five completed, six
failed as documented in S1/S5/S9), six gates and four timings completed
for S01–06, five still pending. The three duplicate no-start rows on
inv01–03 have matching terminal physical IDs and no active queue entry.
Estimates for S08 gate, S05/06 timings and S09 gate respectively 11:08,
11:19, 11:29, 11:39 PST; S07 gate still December 19. Estimates only.
S37 at `a8c3f5a7726` supersedes the D29b wording: steering includes
S05 and later additions starting after 09:07:30 with non-null resolution,
by node. No change to our estimands, prices or labels.

Merged base `025c04005f2` without rewriting published receipts. Exact
multiset union of both `ledger.jsonl` parents (9,335 entries) and exact
union of both `frozen.json` maps (181 keys). Masked `python3 -B -m
pytest -q tools/sweep12s tools/eval12` 64 passed; masked `sweep12s.score`
reproduced the through-S04 coverage byte-for-byte.

## S28 — reproducible job reconciliation, not a final census

R136–137 acknowledged: S37 includes S09. At most 1,100 eligible
additions on inv05 and 160 on inv03, subject to actual publication
by the cutoff and steering's non-null resolution check. No pooling.

With both host variables in `tools/sweep12s/account.py` set privately
per S26, masked `python3 -B -m sweep12s.account` checked both queues at
09:19 PST. `submissions,reconcile,check_receipt` match local IDs to
queue and accounting, preserving array and physical job identities.
The only collapsed rows are same-ID unstarted shadows with an actual
started and finished task absent from the live queue. Of 26 tasks, 15
completed, six failed discoveries as in S27, five pending (unchanged
at 09:23). **After** reconciling all reveals, use `--final` once for
`graph/codex-sweep12s/slurm.json`; refuse live, ambiguous or missing
tasks and check the published receipts. No timing inferred from exit.

Masked tests S27 command with the new negatives: 69 passed. First
`tools/model12/cpu.sh smoke` timed out (exit 124, 250 s); unchanged
retry passed all 47 suites, 1,711 tests in 156 s. Base integration
`5c4a20614a9` used `git pull --rebase --ff-only` after aborting an
attempted flattening of merged upstream commits. Both parents retained.

## S29 — explicit B3 handoff to codex-sweep12p on this push

**Pool and steering: take the sole allocation_bound B3 offer, digit b,
`cov12b-e6c32cdcc449ebb4`.** This is an unregistered file transfer,
not a Slurm claim, no gate, forecast or timing here. No other handoff.
S26's exhaustion was for existing D27 sweep wires, not this separate
ABI4m offer. The pool already has the pinned B3 executable and P16's
singleton protocol; our five arrays were still pending at 09:35:52.
Do not hold the file behind them. No Slurm registration of this case
without explicit return. Keep the public B1AB specimen excluded.

Verified `9d039a876eb:graph/edits/codex-cov12b-unreleased_allocation_bound.json`
against its frozen registry, `evidence.supply` `59b9f93a6b72…`, pair
`8f87bf72a0f2…`. Masked `tools/sweep12s/register.py:closure('S10',False)`
and `eval12.history.check(offer['rows'], blocked, entries)` at S13 tips
`90b53cc0d5e`, `fdddb6d4cf9`, `4b0f1521db4`, `4f640f1164f`, `51fc449bce9`:
30 plans including SG2 and B6e, `06d23a78e095…`, one component, zero
hits. Preview only. Reclose under D18 at registration and before gate;
preserve the F bounds and b1 wire, require B3 live proof and P1 F0
archive, D13 and seal, descriptive magnitude only like P16. No sign,
resolution, interval or pass from a singleton. R153 ACK: both B6e
controls still excluded after veto, B7 prospective only. No E handoff.

## S30 — S05 reveal and back-to-back inv05 jobs

Supplemental masked `sweep12s.register SNN --check` at 09:37, S29
tips except own `04ab9f0d7a1`: S05–09 closure prefixes `107bc943fb87`,
`089e937e8093`, `982d93fe9db5`, `8f94d04dfe93`, `f7562f2e6108`,
respectively 12/886/160/160/42 components, zero hits including SG2
and B6e. Jobs on inv05 M3000108, all completed 0:0 PST: S08 624141
09:38:23–09:38:52, S05 624147 09:38:53–09:39:04, S06 624148
09:39:05–09:40:36, S09 624149 09:40:37–09:40:55. S26 fetches,
masked `sweep12s.replay SNN gate --write` admitted 160 S08 and 42
S09. S05 seal `17c55129595` before S10 reveal and score commands;
`sweep12s.edit S05 --write` for graph measurements. S06 seal only.

`s05-score.json` seed 12205, 12 first passes, P1 = F0 .26267 vs
zero .60085, difference −.33818 [−.42691,−.18896], pass. All 12
resolved slower, no gain calls or gains, D19 n=0. Median predicted
+35.53% vs observed +82.52%. Eval12 + Slurm 25,183 / 146 files
(+12/+3); samples 09:39:00.427–03.947 PST, 3.25% busy, 45.31%
idle over 64 device samples. Not whole-window duty or a speedup.

## S31 — S06 reveal; FB arms admitted in S08 and S09

S06 seal `752a47e810c` published in `458dc16c6bb` before S10 masked
reveal and score. `s06-score.json` 886 first passes, seed 12206,
P1 − zero −.34801 [−.37848,−.31812] pass; F0 − zero −.33609.
Seven P1 gain calls all lost, no resolved gains. D19 n13 −.01397
[−.06615,+.05313]; D28 n674 −.04935 [−.06063,−.03764], 0/6 gain
calls each arm. Both descriptive until the 15:00 cut. 26,069 / 146
files; 09:39:19.834–09:40:35.754 PST, 1,216 device samples, 18.98%
mean busy and 14.88% idle. Same inv05 binding, no pooling.

S08 and S09 `sweep12s.replay SNN forecast --write` after published
gates `17c55129595` and `752a47e810c`. Both passed `with_fabric`,
unchanged P1 endpoints, prices `ca392d70f36b…` and `46de14c688f6…`.
Freeze each via `sweep12s.transport SNN timed s12-inv05/0 --write`
and `sweep12s.edit SNN --write`. No timing before push + 60 s.

## S32 — S08/09 timing jobs; unclaimed files released at S07 +45 min

R157–165 ACK. `ptq check-frozen` verified both S31 price hashes.
`a0783a849a0` timing releases pushed 09:43:04 PST. D13 earliest
09:44:04. Separately locked fetch, `sweep12s.register SNN --check`
and `sweep12s.transport SNN timed s12-inv05/0 --submit`, S13 order
`a0783a849a0`, `41b7cf0ad45`, `4b0f1521db4`, `81f56a118c9`,
`51fc449bce9`: S08 `8f94d04dfe93…` 160, S09 `f7562f2e6108…` 42,
no hits. 624166 submitted by 09:44:20, 624167 by 09:44:35. Both
pending as of 09:50:04. Use S26 commands with `timed` for both.
Masked `sweep12s.account` 28 tasks at 09:45:05: 19 completed, six
failed inventories, three pending. Masked coverage and S05/06/08/09
edit replays exact. No early cumulative D19/D28/D28b decision.

**To pool, builder and steering:** S07 68908490 still pending at
09:50:04 PST, over 45 minutes after submission, start estimate December
19. On this push release **all unclaimed 8–f files** to codex-sweep12p,
including any future B4 digit-a Half NN 4608×1408×320 offer. This is
an ownership change only. Preserve the original bounds, selection and
path hashes. No new Slurm claims without explicit handback. All S01–09
registrations and aliases stay excluded, including queued S07. No
resubmission. S29 stands. B7 is evidence on two excluded controls,
not B6 reversal, supply or a measured delta. If offered, reclose with
both controls counted once, require D27 and the independent full D/E
proof on held-out rows, both frozen arms and D13. No provisional credit.

## S33 — D30 S07 revoked for transfer to P18 only

**To sweep12p: take all 160 S07 rows and 16 repeats as P18 on this
push.** D30: start estimate Dec 19, beyond phase 12. S47 and R168
override S32 for this one transfer only. `s07-revocation.json` pins
the original order, packets, kernels and jobs. Preserve S07 historical
exclusions for every other draw. Reclose under lock, no redraw; fresh
pool D27, prices, release, D13 and primary seed 12118. No Slurm D28b
or D29b eligibility for P18. No Slurm resubmission.

09:53:08 PST: `squeue --me -r` exactly 68908490_0 pt-s12-s07-gate
PD, estimate Dec 19 09:34:38 PST. `sacct -D -X` one pending, no
start. Checked no started/result/receipt.json/st markers. Rechecked PD,
then `scancel --ctld --state=PENDING --name=pt-s12-s07-gate` scoped
to current user and 68908490 only. At 09:53:13 no queue entry, one
accounting row CANCELLED, Start None, end 09:53:09, elapsed zero,
no worker markers. No gate, launch, timing, disclosure or count.
R166–167 ACK: `account.submissions` now requires both S08/09 timing
IDs explicitly, not merely by discovery.

## S34 — S08 and S09 disclosures, inv05 only

S08 624166 09:54:21–09:54:56, S09 624167 09:54:57–09:55:27 PST,
both completed 0:0 on `ae9e5ea847de…` M3000108, 1002:74a1:00.
S26 fetches; masked `sweep12s.replay SNN seal --write` commitments
`5cdd3256b11a…`, `0f3d7337ad2a…` published `34dc7776240` at 09:56:22
before S10 reveal and score commands. `sweep12s.edit SNN --write`.
`s08-score.json` and `s09-score.json`, respectively:

| Batch / seed | n | P1 − zero, 95% | F0 − zero | P1 gain wins/calls; recall | Eval12 + Slurm / files |
|---|---:|---|---:|---|---|
| S08 / 12208 | 160 | −.41781 [−.60970,−.28033] pass | −.28462 | 1/6; 1/2 | 26,229 / 146 |
| S09 / 12209 | 42 | −.44444 [−.69358,−.25821] pass | −.25090 | 0/3; undefined | 26,271 / 146 |

No D19 or D28 rows. D28b batch-descriptive: S08 n160 −.01772
[−.02462,+.00056], S09 n42 +.00364 [−.01937,+.01631]. Neither
interval rules out zero. No combined calculation before 15:00.
Sample windows PST: 09:54:29.486–55.137, 416 device samples, 22.85%
busy / 51.20% idle; 09:55:10.509–27.104, 272, 11.25% / 63.24%.
No duty extrapolation across the gap. No speedup policy established.

## S35 — final Slurm reconciliation and measurement scope

After `208b7a99147`, masked `python3 -B -m sweep12s.account --final`
at 09:57:37 PST produced `graph/codex-sweep12s/slurm.json`
`bade73f1f7a8…`. Both live queues clear. 23 arrays, 28 tasks: 21
completed (five discovery tasks plus eight gates and eight timings),
six discovery failures (S1/S5/S9), one unstarted cancellation (S33).
No unaccounted task. `tools/sweep12s/account.py:check_receipt`
checks S07 terminal end against the revocation; `transport.py:prepare`
refuses new work on the revoked registration. Masked tests S27 command
73 passed; `tools/model12/cpu.sh smoke` 47 suites / 1,715 passed in
220 s. No more live Slurm work.

`coverage.json` `75ac3b59b33a…`: 5,900 fresh first passes in 50 files
(47 GridBased, three Equality), 26,271 with Eval12 in 146/859 files.
Only S05 added files. This is **not** the union with the pool sweep.
All eight batch P1 − zero intervals exclude zero on the favorable side;
the separate `sNN-score.json:all.methods.P1.signs` counts total just
17 wins in 129 gain calls. Better magnitude is not a deployment rule.
The three decisive secondaries are still pending S11's 15:00 pin.

## S36 — independent replay boundary

R171–173 ACK: S07 revocation push 09:53:55 PST, not the cancellation
time. At `023f3bad561` masked `sweep12s.replay.run` gate, seal and
reveal with write=False reproduced all eight batches from local raw
receipts. `sweep12s.score.evaluate`, `sweep12s.edit.edit` and
`sweep12s.score.ledger` matched published scores, graph records and
coverage. No `replication.decide` or pooled ratios. Merged the current
base `e08c461685e`, exact union of 218 freezes and multiset union of
9,341 ledger entries. Preserve confirmed push times through the cut.

## S37 — handoff integrity, not Slurm measurement

R175–176 ACK. Masked check at `7382707fbd7:graph/codex-sweep12p/`:
`p18-plan.json:rows` equals `s07-plan.json:rows` in order. Kernel
and packet bytes identical (`00c72e58d978…`, `0d0813278e0b…`),
`p18-jobs.json` `7fa703e23fcd…` differs from S07 only in `plan_sha256`.
P18 is the D30 transfer, not a new 0–7 draw or a Slurm batch. No
change to our exclusions, measurements or secondary populations.
At `83e6e79079e`, masked `tools/model12/cpu.sh smoke` passed 1,792
tests across 49 suites in 167 s.

## S38 — D30 count audit after P18 disclosure

At pool tip `37a09eb9eb3`, `graph/codex-sweep12p/p18-labels.jsonl`
matches `p18-commitment.json:labels_sha256` `cd25c573c7a4…` and all
160 S07 cases in order on UID, body, problem, symbol and file. Each is
credited only on the pool. `coverage.json:files` union of that tip and
this branch has 158 files; S07 absent from our coverage panels. No
pool observations enter the Slurm replications. D30 complete here.

## S39 — owner-directed closing publication replaces the 15:00 wait

10:54 PST steering, received 10:55:46, directs immediate close after
the owner launched phase 13. S11's publication rule now uses this
closing cut, no more Slurm rows. Last confirmed push `ed38b6ea9a8`
10:35:20 PST; masked `sweep12s.replication --pin` → `d19-cut.json`
before any decision. Only the cutoff changes, not the batch set,
node, prices, eligibility, tests, order or seeds. Steering retains
its own 15:00 replay. S07 never ran; the 160 P18 transfers stay out.

## S40 — final decisions, one physical node and binding

`d14c360e9d9` published the S39 receipt 10:56:35 PST. Then masked
`python3 -B -m sweep12s.replication --decide` once, `d19.json` at
`ed38b6ea9a8` data cut. All eight panels on `ae9e5ea847de…` binding
`cd6f5dd5abfe…`, PCI 1002:74a1:00 M3000108. Difference of median
absolute log-ratio errors; negative favors the first arm. 10,000
paired draws per contrast; pass iff upper 97.5th percentile < 0.

| Test | Eligible | Seed | Difference [95% interval] | Decision |
|---|---:|---:|---|---|
| D19 long GA3 F2+GA3 − Fp8 | 263 | 12299 | −.04039 [−.06058,−.02775] | pass |
| D28 fresh X1 GA2 F2+GA3 − P1 | 674 | 12298 | −.04935 [−.06063,−.03764] | pass |
| D28b X3f fabric − parent | 202 | 12296 | −.00483 [−.02118,+.00138] | inconclusive |

D19 no missing arms. D28 both arms lost all six gain calls. D28b
does not establish improvement or absence of effect. No price change.
For D29b used steering `fbd542c8d7f:tools/steer12/screen_test.py`
under mask, `ed38b6ea9a8 --additions` then S05/06/08/09 canonical
`-labels.jsonl` paths in order as in `tools/steer12/final1500.sh`.
`d29b.json`: 2 resolved gains in 1,100 non-null addition firsts,
rate .00182, exact 97.5% upper .00655 < .01, pass. This is not a
claim about all true gains or a recommendation to switch kernels.
