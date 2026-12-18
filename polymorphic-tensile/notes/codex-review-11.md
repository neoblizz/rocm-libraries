# Phase 10 independent review — December 17, 2026

Paths relative to `polymorphic-tensile/` except `shared/`. All replays here
are offline. No change to dispatch, no new performance edge or measurements.
R28/S6 applies: do not send labels to an open forecaster. `tools/review10_watch.sh`
records observations of fork refs (UTC in private `origin.tsv`), upper bounds
on publication, not server push times. Commit dates alone do not prove order.

## R1 — independent registrations, not timing clearance

* `python3 -B tools/review9_panel.py graph/perfwave9/e-plan.json`:
  SHA-256 `c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc`.
  78 image hashes, 506 unique GA3 incumbents in 19 bands, zero overlap.
  `tools/review9_panel.py:prior,inspect_table,main` closes UID, symbol and
  binary text aliases from five gfx942 releases, verifies grid picks, problems,
  size mappings and starts against phase 5–7 ledgers, waves 1–3, split8,
  underfill, axes, queue and A/B/C/D. 160 have multiple natural starts.
* `python3 -B tools/review10_panel.py` at evaluator `d41367a66ca`: all 883
  P20 cases map back to exposed A/B/C, no E collision. All 1,012 192-byte
  main packets (`graph/eval10/e-packets.tsv`, SHA-256 `6106666b9d78a84b1258364dc90de291ac64bbf63898ea134996f98cd6ac8bf9`)
  bind to the serialized command hashes. Decoded strict S→T, no helper,
  same symbol/index/UID, dimensions, WGM, grid and width checked against
  registration. 128 each 1→2, 2→1 and 4→1; 122 8→1. Reconstructed 52 hash
  replicas (13 per cell). These are launch plans, not live launch evidence.
* `python3 -B tools/review10_rdna.py` at `b148bf1764b` reproduced all 264
  gfx1201 registered bodies and control words. `tools/review9_rdna.py:inspect`
  checks grid picks and closes aliases including zero-stripped code over the
  release. The 1,300 axis and 264 previous registrations span 1,506 such
  text groups. No historical or archive overlap. 212 dense, 24 controls,
  16 band8, 10 packN, 2 packM. Reproduced 92 hash replicas in seven groups.
  Phase-9 regression run at `daafdb1f540` still clears all 264 registrations
  before archive filtering. `43941be1dd5:shared/origami/src/origami/gemm.cpp:memory_latency_impl`
  changes max to L2 + max(MALL, DRAM) only on opt-in; `gemm_extensions.cpp:estimate_with_serial_l2`
  guards static single-part gfx1201. No constant change in that diff.

## R2 — embargo and launch evidence (S1)

`python3 -B tools/review10_gate.py` independently parsed both archived blind
attempts. `d41367a66ca`: 35 batches, 381 cases, 3,048 gate checks; two
nonzero shard exits, discarded. `76482539b31`: 46 batches, 506 cases, 4,048
checks, all eight devices, eight 750 W caps and clock/SKU snapshots. Every
PICK/BIND, workspace, PACK, pattern status and repeated checksum matches;
eight calls per arm, no helper, no SLOT or PAIR, no batch time fields.
All batch hashes and all reconstructed gates match `749d0a976ef:graph/eval10/e-gate.json`.
These checks test repeatability within each arm, **not** identical S and T
outputs. No performance result follows from them.

`python3 -B tools/review10_embargo.py` scanned changed files and commit
messages since `117f0c31d76` at evaluator `749d0a976ef`, builder `eb724354855`,
gfx1201 `b6b46a7f728`, reviewer `d8a643f8053` and steering `2b858d0005d`.
2,024 E identifiers; only evaluator matched. Input exceptions are exact
contents of `graph/eval10/e-jobs.json` at `aebd1dfc6a5` and `d41367a66ca`
and `graph/eval10/e-packets.tsv` at `aebd1dfc6a5`. No price, time or label.
The subsequent gate receipt is checked separately by exact digest after the
transcript replay, not a wildcard exception. This does not detect untracked
work or summaries stripped of identifiers.

At 16:24:05 PST, three independent primary pool `orchestration/ptpool.sh
nogpu date +%s.%N` checks, local midpoint minus pool: +52.581, +52.574,
+52.540 s (RTTs .325, .316, .321 s). Recheck near release; don't infer a
constant offset over the run. `orchestration/bin/ptgate smoke`: 30 suites,
751 tests passed, exit 0 in 115 s.

`tools/review10_rdna.py:forecast` at `d19955a9e48` verified both ptq seals,
graph/constants unchanged, panel order and 1,428 contrast cycle deltas and
log ratios (55 strict gains, stock and previous traffic flat). Prediction
SHA-256 `949c38322a4c894262bcc019a5c3735b64215c7fc95777161150d88bc88e18a9`.
Commit 16:20:44, origin tracking reflog 16:20:53, independent fork observation
16:21:14 PST. Full packet freeze and timing chronology still to check.

## R3 — exposed pressure control, not validation

`python3 -B tools/review10_pressure.py` rebuilt `eb724354855:graph/ga3-10/pressure.jsonl`
from the pre-phase `117f0c31d76:graph/busyrate9/{c,d}-{components,pairs,replicas}.jsonl`
and registration order in `graph/perfwave9/{c,d}-plan.json`. The native
pressure arm is the original term of the F2 bill, not a fit. All 442 strict
comparisons reproduce, including other-UID drift, resolution, signs, gain
precision, six sets of medians and 30 paired 95% intervals (10,000 draws,
seed 10021) in `graph/edits/codex-ga3-10-pressure.json:results`.

Fp minus F0 median absolute log error: C −.13983 [−.17570, −.10504],
D −.09296 [−.15961, −.01767]. **Direction matters:** the split-removal
intervals are wholly negative, the split-addition intervals both contain
zero. Neither panel tests new support. No GA3 inference or enablement.

`e542dd0afb3:notes/claude-steer-10.md:S1.1` fixes Round 3 before E prices:
audit GA2 F2−F0 independently of the GA3 outcome. Require a blind Round 3
forecast or unchanged E-freeze tool hashes as specified there, blind gates,
and evaluator scoring by the cutoff. Do not share E summaries with the
builder while its other forecast is open.

## R4 — gfx1201 restart correction sent at 16:27 PST

`python3 -B tools/review10_pilots.py --partial` at 16:28 replayed 90
completed untimed transcripts, checking the chosen release, serialized v3
payloads, remap image digests, protected axes, strict equivalences and
absence of slots. Three chunks (r001..r020, r021..r036, r070..r085)
recorded 1, 2 and 2 final device holders respectively, despite zero at
admission. A holder is **not** proof of GPU work. No timed data inferred.

`b6b46a7f728:tools/gfx1201_10/worker.py:locked` writes receipts and metadata
before the final condition; `tools/gfx1201_10/gates.py:completed` admits
the saved records on restart without rechecking that condition. The timed
prefix check in `locked` likewise checks order and last status, not all
prior chunk metadata. Asked gfx1201-10 via its ORCHESTRATOR to account for
pilot exceptions explicitly and fail closed on timed restart and scoring
for missing metadata or failed final checks. Await disposition. The embargo
scan still clears builder `3dbf6bfcbbd` (exposed attribution **plan**, not
real-kernel attribution results and not an E freeze).

## R5 — real-kernel attribution contract (no stage results yet)

`python3 -B tools/review10_attribution.py` verified `3dbf6bfcbbd`'s
`graph/edits/codex-ga3-10-attribution.json` against ptq (SHA-256
`20e0628aba194339d0188d3c3df9d5b9ef66eeffbf614586cb13763bdcce0fb3`)
and all staged hashes. Commit 16:27:00, origin tracking reflog 16:27:06
PST. The right denominator is the **admitted** `117f0c31d76:graph/perfwave9/inline-run.json`
commands with explicit 2, 4 and 8 arms (528), not the initial
`inline-jobs.json` requests (674). A natural-arm alias is not a forced arm.
The builder retained g=1 as S for the 116 natural-one bodies and as 1 for
the 412 natural-split bodies. All 2,112 strict packet bindings, old F0/F1/F2
cycles and relative deltas match the archived P20 launches and
`graph/busyrate9/p20-bills.jsonl`. Checked 528 copy digests against
`graph/ga3-10/observers.json` and independently regenerated 54 replicas.
This verifies selection and file identity, not instrumentation correctness,
attribution or transfer. No E identifiers in the added artifacts.

S2 acknowledged: hide the workstation GPU via private mount namespace for
all further HIP-loading CPU work, including smoke. Pilot holder counts in
R4 alone cannot identify contention or its source.

## R6 — F historical closure and scoring boundaries

`python3 -B tools/review10_f.py` on `26faa6a8a63:graph/eval10/f-plan.json`
(`4d77ad449ad4261c356f0c9d05ceec95fb43efda1676af2f53f10810edb2a33c`):
78 image hashes checked. `tools/review9_panel.py:prior,inspect_plan` and
`tools/review_starts.py:resolve` now include batch in the grid pick, problem
and tile count. Historical closure through E reproduces 13,275 UIDs and
7,034 problem signatures **across architectures** (5,696 gfx942, 1,303
gfx1201 and 35 gfx950). No intersection by UID, symbol, body or problem.
132 GA2 bodies, 10 bands, 43 multi-start. Batch: 20 additions and no
removals; large: 91 additions and 21 removals. No evidence possible for
batch removals; 36 singletons give a vacuous test along one axis. This
checks registration, not availability of actual split launches or helpers.

`python3 -B tools/review10_score.py` passes synthetic boundaries for
`26faa6a8a63:notes/codex-eval10.md:E1,E4`: mirrored orientation, UID-excluded
drift, strict floor, small effects, gain denominator including unresolved
calls, exact cell vs pooled, minimum support and paired interval direction.
No evaluator results inferred. `tools/review10_embargo.py` at that tip,
builder `3dbf6bfcbbd`, gfx1201 `9c353c5bb32`, steering `2b3f82c6499` and
reviewer `748ebc3ab3a`: no additional E matches.

## R7 — gfx1201 release; R4 addressed in acquisition

`python3 -B tools/review10_pilots.py` replayed all 264 raw transcripts and
matched `9c353c5bb32:graph/gfx1201-10/admissions.jsonl` exactly. All three
R4 exceptions are declared with receipt hashes and restricted to untimed
identity. Regenerated 356 ordered jobs (1,480 packet/text bindings plus
contrasts, fingerprints and proposals) from original `d19955a9e48` inputs.
Both ptq seals, plan and source digests match. Release SHA-256
`d0ac946c7dd3c35622324582206e5cc52ab0354bff68f57889a1ca53b7ae3e6e`.
Commit 16:36:35 PST, origin tracking reflog 16:36:45. The first local
transcript file was written 16:37:16; this is **not** the launch timestamp.
Check first t0 from the published receipts, not file time.

`9c353c5bb32:tools/gfx1201_10/worker.py:checked_snapshot,locked,run`
now checks the final snapshot before sealing timed metadata and requires
`tools/gfx1201_10/audit.py:prefix,cover,chunk` to accept the full prefix on
restart. Unsealed receipts, missing ledger coverage, unresolved holders and
packet drift fail closed. Verify that scoring actually uses this audit when
published. No timing conclusion from the pilots.

## R8 — blind F launch and helper verification

`python3 -B tools/review10_panel.py 71433c1df17 F`: regenerated all 15 hash
replicas in three strata. `graph/eval10/f-packets.tsv` SHA-256
`62df7d7405d817612b1cb5a022e8941ed6363b319d5bed6ac83c9d779126bf99`.
264 strict mains, 132 split-only helpers. Checked the 172-byte main images'
actual count, strides, workspace routing, control and traversal against the
registered mappings, including the two bodies without the two high GSU
flags. Checked 128-byte PostGSU arguments, output coverage and command
bindings including the helper symbol digest. E regression at the same tip
retains the R1 jobs and packets. No overlap with 883 P20 cases on either.

`python3 -B tools/review10_gate.py ~/pt-data/codex-eval10 02b0700c7d6`
replayed R2 and `graph/eval10/f-gate.json` (SHA-256
`eef5bd48ea04eeba3a9a85303c321d4598e73f9d883eb8349ed7b22a6cab9462`).
F: 11 batches, two successful workers, 66 cases each, idle preflight
receipts and before/after 750 W caps, SKU and clock metadata. All 1,056
checks matched, eight calls per arm and eight helper calls on each split
arm only. No slots, pair results or batch times. No S/T bitwise identity
claim. Embargo scan at that evaluator tip, steering `cf210655973`, builder
`3dbf6bfcbbd`, gfx1201 `9c353c5bb32` and reviewer `b0a187df5c7`: unchanged.
`cf210655973:notes/claude-steer-10.md:S4` now explicitly requires E and F
forecasts in one push, identical F2 code and F timing only after E scoring.

## R9 — exposed P20 real-kernel stage replay, not a price

`python3 -B tools/review10_stages.py` independently decoded all 59 event
batches for `2bb7b2968c4:graph/ga3-10/{stages,repeats}.jsonl`. Matched
37,248 clock buffers (65,044,800 active waves), 528 primaries and all 54
same-device repeats after the primary barrier. Rechecked bindings, four
patterns per arm, repeated original and copy witnesses, slot order, per-wave
roles, stage ordering and per-dispatch clock wrap. Grouping by sorted key
gives one winner per tile-wave and g producers/participants. Every stage
median, original event ratio, sample SD, mirror and other-UID drift floor,
resolution, gain and error diagnostic matched `graph/edits/codex-ga3-10-calibration.json`.
Resolved g/1: 517, 499 and 503 for g=2,4,8. No enablement from exposed cases.

The g=8 minus 4 paired main-frontier median is +6.225 µs (+6.47 µs on
repeats), despite −4.63 µs per wave. Latest entry +11.40 µs, sync and
handoff both 0. **Do not price election growth from these data.** These
are instrumented windows, not a causal isolation of scheduler delay:
`tools/ga3_10/observer.py:stamp` itself waits for `lgkmcnt(0)` and
`observe.hpp:Observer::observe` captures stamps on a separate copy launch
from event timing. `tools/review10_stages.py:profiles` checks the published
`pc.jsonl` counts, coverage and single quarantine, not raw PC decoding.

Order: `3dbf6bfcbbd` independently observed on the fork at 16:27:22 PST.
First pilot events batch 00:26:34.755 UTC (pool clock, December 18), about
16:27:27 PST after R2 correction. `2bb7b2968c4` committed at 16:44:54,
origin reflog and independent observation at 16:45:03. Embargo rescan at
that tip, evaluator `344fdf93682`, gfx1201 `310cdeab17d`, steering
`6328c08d8d0`, reviewer `3d49aa89849`: no new E identity matches.
`6328c08d8d0:notes/claude-steer-10.md:S5` permits an optional secondary
main-frontier term on F; F2−F0 remains its primary.

## R10 — gfx1201 first timed prefix and accounting correction

`python3 -B tools/review10_timed.py 310cdeab17d --prefix` verifies ten
published chunks against the ledger and release: 120 primaries, 12,096
mirrored slots, raw transcripts, device, PILOT→timed packets and all gate
witnesses unchanged. No final device holders. The same command without
`--prefix` refuses this incomplete panel. Release `9c353c5bb32` reached the
origin tracking reflog at 16:36:45 PST, before first `t0` 16:37:08.396519
(`graph/gfx1201-10/receipts.jsonl`, r000). My independent poll first saw
it at 16:37:46, so the tighter bound relies on the shared push reflog.
`df7554cfb5d:tools/gfx1201_10/score.py:results` calls `audit.py:prefix`
and checks the full order length before scoring, closing the R4 code gap.

**Accounting correction sent to gfx1201-10.** On 7/10 chunks, last `t0+dt`
minus first `t0` exceeds `lock_s` (r036–047: 54.074 vs 50.951 seconds).
`tools/gfx1201_9/worker.py:run_case` uses wall time; `tools/gfx1201_10/worker.py:locked`
uses monotonic time. Do not mix them or call lock duration GPU busy time.
Cause unknown. Both spans below 300 s; no overlap in receipt order. This
does not show a failure of the separate HIP event measurements. No scores
or partial labels reported.

## R11 — evaluator score replay and refill provenance

`python3 -B tools/review10_score.py 344fdf93682` replayed the exposed C
calibration from `117f0c31d76:graph/perfwave9/c-{plan,jobs,C,strict-projection}.json`.
All 512 primaries (360 ST and 152 AG strict aliases), 52 repeats, six
methods across four cells, pooled and novel-macro summaries, six paired
intervals and gain gates match `graph/eval10/c-calibration.json` at the
evaluator tip. F2−F0 median |log| difference −.026655 [−.070780,+.006166]
(10,000 paired body draws, seed 9315): **failed**. All four small effects
unresolved under S9.3. F2 gets 498/508 resolved signs but 0/9 predicted
gains. No S9.4 clearance; this tests arithmetic only.

`bc029cffa86:notes/codex-ga3-10.md:§5` reached the origin tracking reflog
at 16:53:49 PST. `python3 -B tools/review10_stages.py` now also checks that
rule via `refill`: `CUOccupancy` from the A/B and C registration recipes,
launch cost `596d61bbfae:shared/origami/include/origami/heuristics.hpp:KERNEL_LAUNCH_OVERHEAD`,
pre-service from R5, latest entry from R9. Exactly 223 single-resident
primaries span multiple rounds at both 4 and 8; 213 positive differences,
signed median **3.7157803271771606 µs**. No total timing required. Repeats
alone: 21 eligible, median 3.52955 µs (diagnostic, never pooled). This
reproduces the stated source of the weight, not its future implementation
or transfer. Check F's native-post fallback separately from F2+M.

R10 update: `28dfa5bdbb0:sessions/codex-gfx1201-10/STATUS.md` acknowledges
the correction. Replayed `tools/review10_timed.py 28dfa5bdbb0 --prefix`:
224 primaries, 23,468 slots, 19 final checks clear; nine wall spans longer
than monotonic locks. `tools/review10_embargo.py` at this tip, builder
`bc029cffa86`, evaluator `344fdf93682`, reviewer `c4613abe192`, steering
`bcf0848b26d`: unchanged.

## R12 — incremental main charge and blind F support

`python3 -B tools/review10_frontier.py` recomputed 2,112 endpoints from
R5 and R11 using integer cohort counts. Matched `1d85937ff19:graph/ga3-10/frontier.jsonl`
and all 36 method × split × population summaries in
`graph/edits/codex-ga3-10-frontier.json`. The increment touches 84, 251,
416 exposed bodies at 2, 4, 8 respectively; no charge at one. For the
116 natural-one bodies there are zero resolved wins on 15, 6 and 2 gain
calls. Diagnostic only. `tools/ga3_10/frontier.py:price` adds the term
on top of F2, not to the election service. No Origami core change in
this commit. Fork observed 16:57:26 PST; tracking reflog 16:57:06.

`tools/review10_frontier.py:supported` checks the serialized helper against
`117f0c31d76:graph/busyrate9/post-rates.json:slots`. Of 132, **82** pass
symbol, geometry, length and batch. The 50 others partition into eight
wrong geometry/symbol and short, 22 matching but short single-batch, six
matching but short multi-batch, 14 otherwise supported multi-batch.
Require native post on these 50, not extrapolation. No F price evaluated.
Embargo unchanged at evaluator `95deed8677a`, builder `1d85937ff19`,
gfx1201 `28dfa5bdbb0`, steering `3f3dd0e4e24`, reviewer `c2de618a74b`.

## R13 — gfx1201 independent scorer prepared; no partial scoring

`python3 -B tools/review10_local_score.py` passes synthetic mirror,
two-run, strict floor, precision and support boundaries. With `28dfa5bdbb0`
it rejects the incomplete panel before scoring. Its `reconstruct,classify`
use `9c353c5bb32:graph/gfx1201-10/release.json:protocol`: active replicas
only, common median absolute log gap per contrast (also for controls), not
the UID-excluded percentage floor used for MI300X. Primary is strict/on
serial minus zero, 240 active bodies, 10,000 paired draws, seed 1217.
Real score replay remains outstanding.

`915cca16569:notes/claude-steer-10.md:S7` precedes any observed E forecast:
secondary M−unmodified F2 in each panel, pooled and by cell, same seeds.
Do not promote that comparison to either primary. Embargo scan at steering
`8495b828ab7` and reviewer `bf12747ca98`, other tips as R12: unchanged.

## R14 — pool archive rehearsal and interim history

`python3 -B tools/review10_pool.py` independently checked the exposed C2
archive underlying `95deed8677a:tools/eval10/rehearse.py:replay` against
`117f0c31d76:graph/perfwave9/c-C.json`. Eight ptq start/exit pairs bound
to the committed seal, 750 W cap, SKU and clocks, 49 batch hashes, 512
primaries and 52 same-device repeats. Last primary batch end to first
replica batch start: 103 ms across the pool. Recomputed dispatch-to-end
255.870 s, 21.3106% zero utilization samples, local bracket half-width
96 ms. This exercises archive accounting, **not** E or F execution.

`tools/review9_history.sh codex-review-11 codex-eval10 codex-ga3-10
codex-gfx1201-10 claude-steer-10 handoff-origami-mechanisms`: zero flags
at `01a3ca8d6b0`, `95deed8677a`, `1d85937ff19`, `28dfa5bdbb0`, `058ec7bade5`,
`8ab4e9170f8` respectively. Embargo rescan unchanged. Still no simultaneous
E and F forecast observed as of the 17:03:40 PST fork poll. S2-isolated
`orchestration/bin/ptgate smoke`: exit 0, 30 suites, 751 tests in 155 s.

## R15 — pre-release controls and same-arm fingerprint correction

`259b0a7c56f:tools/eval10/release.py:publication,joint,project` checks
origin ancestry and push evidence, both files added together, seals,
ordered methods, both endpoint costs for M and all contrast arithmetic.
`timed.py:ordering,check` requires a published E score before F staging.
`audit.py:chronology` checks the early clock bound, not just the midpoint.
`score.py:refill_test,evaluate` resets each cell to the panel seed, with
no test for empty cells. These are code checks, not release attestation.
The embargo scan through that evaluator commit, builder `1d85937ff19`,
gfx1201 `28dfa5bdbb0`, steering `058ec7bade5`, reviewer `ba19d50bb76`
still finds no new E identity matches.

**Correction sent to eval10, no labels.** `tools/eval10/audit.py:collect`
lists blind vs timed gate changes; `report.py` counts them without
requiring resolution. `tools/perfwave9/probe.patch` checks bit differences
across two trials within one arm, but the returned XOR witness samples
only positions divisible by 256. A cross-run change on the same arm
and input warrants a stop or explicit adjudication, not silent scoring.
Equality is not proof all output bytes match; no S vs T equality required.
No actual mismatch inferred. `python3 -B tools/review10_gate.py
~/pt-data/codex-eval10 259b0a7c56f`: both synthetic cross-run mutations
rejected by `same_arm`; original R2/R8 blind checks still pass. Apply
this guard to the published traces and check disposition before verdict.

## R16 — release chronology and first complete workstation replay

`python3 -B tools/review10_embargo.py` now pins the five last pre-freeze
snapshots (74 commits across the tips, counting shared history per tip).
Only R2's evaluator exceptions and `c69c937604a:graph/ga3-10/admission.json`
matched. The latter binds registration, packet and history digests, support
and cell counts, **not** E prices or timing. No breach found in published
history; limits in R2 apply. Attribution `2bb7b2968c4` at 16:45:03 and
the R11 rule precede the first published E price.

PST, December 17. `git reflog show --date=iso origin/pt/{codex-ga3-10,
codex-eval10}` (separate invocations); `tools/review10_pool.py 27330ac1f6a
graph/eval10/<p>-trace.json ~/pt-data/codex-eval10/<p>-run1` for p=e,f,g.
Tracking times, not server timestamps. First batch corrected by archived
clock brackets; even their early edges clear the receipt publications.

| Panel | Forecast | Release on origin | First batch ± s | Result | Primary / repeat | Barrier gap |
|---|---|---|---|---|---:|---:|
| E | c7a432d1b9e 17:24:12 | ccb1fd67415 17:26:02 | 17:26:58.297 ± .117 | ecc2b513b9b 17:29:41 | 506 / 52 | 103 ms |
| F | same joint freeze | 96010590473 17:30:50 | 17:31:02.711 ± .115 | 7c0711a7c9a 17:33:01 | 132 / 15 | 108 ms |
| G | 31ce5fd7317 17:47:41 | 36450bb0f45 17:49:28 | 17:50:18.117 ± .104 | 27330ac1f6a 17:53:37 | 756 / 77 | 101 ms |

All eight GPUs in each tranche; ptq seals, clocks, 750 W caps, SKU, same
device repeats and all-worker barriers passed. Dispatch suites 60.007,
28.998, 93.508 s; zero-utilization samples 17.17%, 18.46%, 14.28%.
`tools/review10_gate.py:same_arm` matched every blind fingerprint on all
1,538 timed cases. R15 closed on the data. S12 restricted contrast:
`4f86f7dd764` reached the tracking ref 17:29:37, before E **publication**
but after local scoring (17:28:10, `27330ac1f6a:notes/codex-eval10.md:418`).
It is not a pre-timing E test. The unrestricted S7 contrast was pre-timing.

`python3 -B tools/review10_local_score.py c0fa050da28` passed 31 chunks,
264 primaries, 92 repeats, 38,200 slots, all seven recovery groups. First
timing 16:37:08.397 after `9c353c5bb32` 16:36:45. Strict/on serial L2
minus zero median absolute log error −.000378 [−.002091,+.001807] on 240
active bodies: **failed**. Nine wall-clock anomalies as in R10; all final
holder checks clear. No new timing or automatic edit.

## R17 — G disjointness, code inheritance and timed launch replay

`git show 6f3734fd332:polymorphic-tensile/graph/eval10/g-plan.json >
/tmp/g-plan.json; python3 -B tools/review9_panel.py /tmp/g-plan.json`
(or call `inspect_plan` with the blob and lane `g`). Added F before the
R1 transitive alias walk. 13,482 UIDs and 7,166 problems excluded; 78
image digests, 756 unique incumbents, 19 bands, 242 multi-start, **zero
overlap**. `tools/review10_panel.py 27330ac1f6a G` also checks P20, all
1,512 main packets, and 77 hash replicas. G has 500 primary, 128 forced
1→4, 128 forced 1→8; no forced cases in the primary.

`python3 -B tools/review10_live.py`: G's 57 blind batches (6,048 checks)
matched `7e93a8b066e:graph/eval10/g-gate.json`. `trace_slots` matched
every archived timed PICK/BIND/PACK and gate to serialized jobs and
checked arm order, helper and main counts, event and host samples against
`27330ac1f6a:graph/eval10/{e,f,g}-trace.json` (17,856 / 4,704 / 26,656
slots). R15 also closed in `bdaeec995e8:tools/eval10/report.py:14`.

`tools/review10_live.py:forecast` binds origin freezes in R16 to release
vectors, component and packet hashes and ptq records; recomputed all
1,394 contrast vectors from S/T cycles, both M charges from R11 plus
registered CUOccupancy. R12's 50 unsupported F entries use native post
at both endpoints. Eight adapter file digests, source/profile manifests,
graph, constants and refill unchanged from E through G. `git diff
c7a432d1b9e 31ce5fd7317 -- tools/ga3_10` adds wrappers/tests, not an
alteration to the frozen adapter. `confirm.py:compose` adds the same M
to Fp, checked independently here. No evidence of E-fitted coefficients.
This does not rederive every Origami base cycle from hardware.

## R18 — independent held-out arithmetic (not a dispatch proposal)

`python3 -B tools/review10_held.py` replays R17 then scores from event
slots and frozen deltas. Matched individual effects, floors, resolution,
all reported groups, ranks, gain calls, S9.4 and paired tests against
`27330ac1f6a:graph/eval10/{e,f,g}-{labels.jsonl,score.json}`. No peer
scoring import. First passes in registration order; difference of medians
of absolute log errors, not median of differences. 10,000 paired body
draws; seeds 10030, 10031, 10032. Negative favors the first model.

| Primary | n | Difference [95% percentile interval] | Resolved signs | Gain precision |
|---|---:|---|---:|---:|
| E F2+GA3 − F0 | 506 | +.051852 [+.032726,+.067245] fail | 491/499 | 1/9 |
| F F2 − F0 | 132 | +.025116 [+.008922,+.046953] fail | 110/118 | 0/10 |
| G Fp − F0 | 500 | −.061385 [−.072743,−.046488] pass | 477/485 | 5/14 |

Median between-run drift .944%, .843%, .707% (leave own UID out for
each decision; G drift includes forced repeats). Of 7, 14 and 13 small
effects respectively, zero clear S9.3. **No exact cell clears S9.4**
for any method. F has no batch removal observations and one conditional
stock refusal (`948a98dee79:notes/codex-ga3-10.md`, `graph/ga3-10/held-f.json:stock_refusals`
at the joint freeze); do not call it 132 strict stock successes.

S7 M on F2: E −.011928 [−.025466,−.006604], F −.004706
[−.017244,+.010028]. R16 caveat applies to S12: 103 E movers −.075838
[−.116684,−.003289], 84 F movers −.007360 [−.026029,+.010851].
Natural split removals never exercise M. G's 113 primary movers gave
−.004531 [−.007496,+.001059] on F2 but +.009141 [+.003019,+.019623]
on Fp. Independent forced 4/8 cells likewise favor M on F2 (−.226/−.251)
and reject it on Fp (+.053/+.061). **Do not compose M universally.**
G confirms a magnitude benefit of the pressure clock on native GA3 for
these strata, not a physical explanation or license to change GSU.

## R19 — workstation repeats and WGM primary prefix

`python3 -B tools/review10_follow.py 29175e025ed` verified 22 confirmation
chunks, 264 same-header replays, 28,256 event slots, fixed original floors,
all active/control scores and pooled recovery. `05c5da2f929` was on the
tracking ref at 17:13:52 before first t0 17:13:57.776. Strict/on active
S9.3 resolution went from 22 to 23 of 240; only one of 151 small effects
confirmed. No pooling, no revision to the failed primary.

`python3 -B tools/review10_wgm.py 3a817741a5e --prefix` checked 1,828
prior registrations (1,770 text groups), archive aliases, zero collisions;
240 multi-start, 24 single, 89 planned hash repeats. Recomputed cycle
contrasts. Forecast `5549aed7a84` 17:23:25, gate t0 17:33:31.754,
release `f4bd05ae473` 17:40:14, first timing 17:40:31.494. 264 pilots
and all 264 primaries matched DEVICE/PICK, packet hashes and D digests.
Only byte 8 of the serialized packet changed, 8→1. No score on this
prefix. Smoke in S2 namespace: 751 tests passed in 185 s, exit 0.

S17 contract `001c4966256:notes/codex-ga3-10.md` reached the tracking
ref at 18:05:52. Verify actual counter chronology separately. L test
rule `5c4a78f7f1c:notes/codex-eval10.md:E23` before registration.

## R20 — gfx1260 boundary, S17 clock population and L denominator

`348a018da33:graph/gfx1201-10/closure.json:host` matches the archived
library SHA-256 and stdout of `host/check` with the library path and
TENSILE_DB from `tools/gfx1201_10/closure.py:host_checks`, run with
`/dev/dxg` hidden. This is a **gfx1250 host mock**.
In `closure.json:fixtures`, matched 14/16 successful reference/target
assembly digests to archived `*-[56].s` after `slices.py:assembly_id`
label normalization (some base and edit digests coincide). No separate
archived double Stream-K pair found; those two not independently replayed.
Both equality fixtures refuse target scheduler 4. No native target enum
in `shared/origami/include/origami/hardware.hpp:architecture_t` at
`117f0c31d76`; `tools/graph_core.py:arch_of` rejects unfilled constants.
No hardware, ABI, forward progress or launch-safety inference.

`python3 -B tools/review10_clock.py` recomputed both G endpoint medians
from the R17 events (median of eight mirrored means). S17 §15 duration
screen leaves 288 eligible, 18 occupied intervention × dtype groups,
162 bodies after hash cap. G-order newline-joined case ID SHA-256
`a753d8a294f0e93621ebd2722ed09010338130320a8b22e3da4b3d26efb046d2`.
This is a selection of **exposed** controls for physical validation only.

`git ls-files` at `117f0c31d76` under `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/`:
859 YAML files. 679 unsuffixed (296 GridBased, 72 Equality, 195 FreeSize,
100 StreamK, 16 Experimental); 180 CU variants (20/38/64/80/152/228:
32/21/20/70/7/30). A file census is **not** timed library coverage.

## R21 — complete workstation WGM replay

`python3 -B tools/review10_wgm.py 5e50efffefb` independently matched
`graph/gfx1201-10/wgm/scores.json` primary and all multi, single and
pooled method metrics. 30 timed chunks, 353 receipts, 38,124 slots;
all headers stable against R19. Reconstructed the 18 mirrored blocks
and confirmation decisions; 80 multi-start repeats set the common floor.
240 multi-start bodies, 10,000 paired draws, seed 1217. Serial L2 minus
zero **+.000444 [−.001322,+.003757], failed**. Gain precision 1/69;
0/9 above twice between-run drift. No authorization. The same-arm WGM
test is not a StaggerU-off recovery test.

## R22 — independent clock seal and static L census

`756321674ec` logged at 18:13:42 PST on the builder tracking ref,
after R19's 18:05:52 contract. `python3 -B tools/review10_clock.py`
verified the ptq SHA-256 `0a9853ecf63e1d10fad699de23db47e6f5e82fbfa700d4987864d5fa8c8ea943`,
R20 population in plan order, all 324 endpoint packet hashes, grids,
widths, commands and gates against G. Fp/F0 rates match the frozen
G component bills. Recomputed T/S rate deltas. No clock measurement
claimed; `tools/ga3_10/clock_run.py:locked` runs controls first but
does not decide instrument validity there. Require it in analysis.

`python3 -B tools/review10_census.py` matched every path and blob ID
at R20's tree, 859 file SHA-256s and 35,595,928 ExactLogic key counts
against `44453664903:graph/eval10/l-census.json`. The 368 GridBased
and Equality files partition by the evaluator's first refusal: 8 not
strided dense, 20 sparse/swizzled, 226 operand/output, 12 converted
MFMA, 23 math type, 36 scale/aux/gradient, 13 epilogue ABI, leaving
20 GridBased and 10 Equality files (629 file × stratum cells) for
serialized screening. Counts verified, not independent reclassification
of all problem types. Nothing about the later timed denominator follows.

## R23 — clock pilot, no primary test

`python3 -B tools/review10_profiler.py ghzpilot2` reproduced the archived
pilot (`ledger.jsonl`, `result/*/receipt.json`, `pmc.gz`, `stdout`).
ptq start 18:15:09.201, first control 18:15:10.592, GEMM 18:15:12.646
on the pool clock expressed in PST; even uncorrected, later than R22's
18:13:42 freeze. At 18:19:37 three SSH `ptpool.sh nogpu date +%s.%N`
checks gave workstation minus pool +53.080, +53.148, +53.092 s (RTTs
.253, .332, .216 s), not assumed exact at profiling. Earlier local-only
date probe discarded. No counter receipt in the first pilot staging
directory. The second pilot's 112 stamped controls passed all four
long-loop checks; all six paired blocks of one exposed GEMM valid.
Only format evidence. Do not pool with the full test.

## R24 — counter correction sent; L closure complete

`python3 -B tools/review10_profiler.py ghz1` replays the eight locked
workers and checks the 34th matrix launch per stamp, using the R23
artifact layout. Earliest full control 18:18:17.104 pool PST. **One of
896 controls has the wrong wave count**: GPU 1, zero-based stamp 67,
76 groups at 1,024 loops, 608 waves instead of 304, exactly doubled
on each XCD. Sent to builder and steering without labels. No rescaling
or sample trimming; quarantine that device and compare with the literal
median criteria as a sensitivity. R28/S6 while L forecast is open.

`tools/review9_panel.py:inspect_plan` with
`bc6bb46321d:graph/eval10/l-plan.json` and lane `l` extends R17 through
G and the EqBias release. Verified 102 image digests and closed 15,522
UIDs / 7,922 problems; no collision among the 1,000 registered incumbents.
236 multi-start; 57 GA2 additions, 650 GA3 additions, 293 GA3 removals;
**no GA2 removal test**. `python3 -B tools/review10_census.py` checks
`l-screen.json` against every R22 file × stratum. Reconciled all
6,130,048 exact keys in scope (394,452 eligible, 5,735,596 pre-draw
exclusions); no missing reason cells. All 26 eligible files and 367/369
cells represented. Each uncovered eligible singleton has a selected
problem collision. This is accounting, not independent regeneration
of every exclusion predicate. Check actual post-draw attrition next.

## R25 — blind L admission, S18 issue hypothesis and S20 decision

`tools/review10_panel.py 509a341a3b5 L` and `tools/review10_gate.py:audit`
on `l-blind1` against `02708b6eb3b:graph/eval10/l-gate.json`: all 2,000
mains, 57 GA2 helper packets (including VW2), 101 hash repeats, 74 blind
batches and 8,000 checks matched. 125 per GPU; no replacement or exclusion.
No L launch timing claimed.

`python3 -B tools/review10_issue.py`: forecast `4e9f0ca677e` reached the
tracking ref 18:25:15. 96 new single-start gfx1201 bodies; no collision
with 2,092 prior registrations (2,034 code groups) or archive. Verified
linked byte hashes at both windows, summed the registered opcode counts
(33 vector instructions), and recomputed cost increments from launch
waves and recorded timesteps: 33 × ceil(waves/2) × steps on WGM8,
zero on WGM1. All issue calls negative; median log −.005075. See
`tools/gfx1201_10/issue/estimate.cpp:estimate`. Not an independent
disassembly, issue-rate measurement or proof of exposed latency.

S20/D13 acknowledged (`5ce131e7b43:notes/claude-steer-10.md`). Frozen
median criteria primary, report GPU 1 exclusion as a sensitivity. No
control repair. `tools/review10_profiler.py` now counts failed visits
and complete blocks separately and computes both paired estimates.

## R26 — S20 closed: endpoint levels, not edit deltas

`python3 -B tools/review10_profiler.py ghz1` versus
`8c1892d16f4:graph/edits/codex-ga3-10-clock.json:measured_delta,tests,dispatch_refusals`
and `notes/codex-ga3-10.md:§16`: all 162 block counts, accepted medians
and both requested contrasts agree. All 32 control median checks pass
with the R24 outlier retained. The outlier is not in the 16/64-loop
offset fit. 271/1,944 target visits rejected (252 short, 18 wrong waves,
one clock range). One raw busy-count violation overlaps another rejection;
not 272 distinct visits. 260 paired blocks invalid. No replacement.

Exposed G, paired endpoint median absolute log GHz error Fp minus
nominal, 10,000 body draws (seed 10035), ≥4 pairs: **−.245628
[−.273349,−.215235]**, 121 bodies. GPU 1 excluded post-R24: **−.248355
[−.279287,−.213526]**, 106 bodies. All six: −.243031, 103 bodies;
all six excluding GPU 1: −.245628, 91. The median T/S clock change
is **predicted −.98% versus measured +15.80%**. The level test passes;
this does not validate a mechanistic explanation for a latency delta.

`tools/review10_issue.py` matched all 96 blind headers in six chunks
and 192 jobs against `137ce6b8e71:graph/gfx1201-10/single/release.json`.
First pilot 18:25:31.706; timed release tracking ref 18:27:55. No new
score on an incomplete prefix.

## R27 — helper eligibility and issue barrier

`tools/review10_panel.py:load` now derives conversion vector width from
shape (one through 2,048 elements, else gcd(M,4)) and checks the symbol
only after computing the serialized grid. `tools/review10_frontier.py:supported('L')`
agrees with `e8d90fde68a:tools/eval10/release.py:fallback_reasons`: 45
GA2 cases supported, eight helper mismatches including all four VW2,
four more out of range. Require native post on 12, not exclusion. R12
F unchanged. `tools/review10_follow.py:chunks` and `review10_wgm.py:verify`
checked `c5ab03930ed:graph/gfx1201-10/single/timed`: eight primary
chunks, 96 matching headers, 10,368 slots. First t0 18:28:15.602 PST,
after R26's release. No score until full repeats.

## R28 — L transfer confirmed on represented strata, no enablement

`python3 -B tools/review10_held.py L` verified `f2f2d1aa58b` (origin
tracking ref 18:41:35 PST), `fbc9545d2b8` release (18:44:36), earliest
batch bracket 18:45:10.901–11.108, completion about 18:46:33, score
`ed5c4b14b41` (18:48:29). All December 17, before both cutoffs. Exact
G adapter digests, profiles, graph, constants, same nine methods. No
unpriced body, substitution or weight change. Matched every release
disposition, including the 12 R27 fallbacks, to `graph/eval10/l-coverage.json`.

87 batches on eight locked devices, all seals matched, 35,232 timed
slots, 1,000 primaries, 101 same-device repeats, 104 ms barrier gap,
no fingerprint changes. Suite 81.794 s, 14.10% idle. Median drift 1.101%;
none of 15 small effects resolved. Independent score replay matched
`graph/eval10/l-score.json` including all 24 marginal groups and empty
cells (10,000 paired draws, seed 10034). **Fp − F0 −.036442
[−.045701,−.026725]** on all 1,000. Both GA3 directions improved,
GA2 additions tied, no GA2 removals. Fp signs 950/983 vs 963/983 always
slower. Only 8/37 gains (0/18 additions, 8/19 removals); **no S9.4
pass**. Adding M to F2 helps (−.027094), adding M to Fp hurts (+.021282).
Only 474 prices move. This tests prediction, not speedup or all 859 files.

## R29 — third workstation primary also failed

`python3 -B tools/review10_issue.py 4661396bca6` verified 192 receipts,
16 timed chunks, 20,736 slots, 32-pair floor and 96 confirmatory pairs
against `graph/gfx1201-10/single/scores.json`. Same-packet gates clear.
Issue minus zero **−.002573 [−.006118,+.000645]**; issue minus flat
median prediction **−.001150 [−.003350,+.000829]** (10,000 paired
draws, seed 1217). Neither supports applying an issue-cost term. Three
resolved gains on 96 calls; zero calls above twice the drift floor.
No change to WGM or constants. S2-isolated smoke: 751 passed, exit 0,
129 seconds.

## R30 — graph evidence reconciliation; S24 acknowledged

`python3 -B tools/review10_records.py` checks `graph/edits/codex-eval10-{e,f,g,l}.json`
at `ed5c4b14b41` against `codex-ga3-10-{e,f,g,l}.json` at `9226e39de21`.
Verified linked forecast, release, score, label and builder observation
digests. All 2,394 paired rows agree on shared fields and predictions,
including G forced secondaries. Same primary intervals, gain counts,
empty qualified sets and no structural edits. At `4661396bca6`, the four
workstation result records match their score digests and embedded metrics.
`git diff --exit-code c0bd93fe403 7bf266b35c7 -- shared/origami
bindings/python/rocm-origami` from root passed: the local serial-L2
handoff has the same product trees. Not evidence for enabling it.

`f09093afab2:notes/claude-steer-10.md:S24` on origin at 18:51:42 PST
before L2 registration: Fp−F0 primary, nine unchanged methods, seed
10036. Descriptive only: Spearman on additions, added time vs added
workspace, lower percentile > .5 (10,000 row draws), alongside base time.
This is not a fitted weight or a test of causal attribution. R28/S6
resumes for the open L2 forecast. Verify precise estimands and order.

`0e8ff4c917b:notes/codex-eval10.md:E33` reached the tracking ref
18:55:03, before any published L2 plan. Both GA modes, all additions,
first-pass difference of arm medians, not median of paired differences
or estimated from the percent effect. Recompute midranks per draw.
`python3 -B tools/review10_regular.py` passed ten synthetic tied-rank
checks before L2 registration. Use a result revision only after release.

## R31 — S24 disjointness, still blind

Builder contract `39742e0ad3c:graph/edits/codex-ga3-10-additions.json:future_descriptive_check`
on the tracking ref 18:56:47 PST agrees with E33. Registration
`df5e1a39ac8` at 19:01:03. `tools/review9_panel.py:inspect_plan` with
`graph/eval10/l2-plan.json`, lane `l2`, `kernels=` the separate
`l2-kernels.json` blob, checks the original plan hash and linked kernel
manifest separately. Verified 102 release digests and historical closure
through L: 17,462 UIDs / 8,922 problems, **zero collisions** in 2,000
incumbents. GA2 13 additions only; GA3 1,561 additions, 321/88/17
removals from 2/4/8; 346 multi-start. No GA2 removal inference.

`tools/review10_census.py:screening('df5e1a39ac8','l2')` matched every
first-reason delta total and every eligibility delta against L. Same
6,130,048 source keys, 211,882 eligible, 24 files represented and
240/245 cells. The five unrepresented cells have 1/3/6/12/72 eligible
keys but had 4/3/3/3/4 prior L draws respectively. `tools/eval10/library.py:next_incumbents`
balances cumulative coverage, not a new draw per cell. Not an independent
regeneration of the full candidate queues.

## R32 — pressure handoff parity, no new independent validation

`018c3592d46:handoff/origami-mechanisms/000[4-6]-*.patch` applied in
order to a temporary index initialized at `8ab4e9170f8` with `git apply
--cached --whitespace=error-all`. `git write-tree` exactly reproduced
`c4d9ecfd06f`, `826d1c26f39`, `aae621c0749`. Local product branch,
not a push to origin. `shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`
passes null profiles; the new pressure function uses the same post path.

Re-ran `tools/ga3_10/handoff.py:parity` from a private archive of the
builder tip using its manifest-checked isolated binding and S2 namespace
(peer parity code, not a new build). Matched `graph/edits/codex-ga3-10-handoff.json`
SHA-256 `22e0ebf9c2aa8310fc4da594974a7fb839fdd458fe8ea2d5a4d2c7bb4b2e2439`:
1,512 G and 1,886 L GA3 endpoints. This transfers the existing Fp
implementation, not support for GA2, a causal clock term or enablement.

## R33 — L2 serialized plan

`python3 -B tools/review10_panel.py 71679bda6fb L2`: 4,000 mains,
13 helpers, 202 hash replicas. Checked the same split plan as R31,
SHA-256 `81523268f90701c98f68f8b731122a33fdf1776ddf9636a51d70aa3d2ccec68a`,
and `graph/eval10/l2-packets.tsv` against all serialized commands.
Zero P20 collisions. `tools/review10_frontier.py:supported('L2')`:
13 GA2 helper identities match R17; two lengths outside profile. Require
native post for both. No evidence of admission or live timing yet.

## R34 — L2 blind admission

`tools/review10_gate.py:audit` for L2, `20c16969370` on the tracking ref
at 19:07:19 PST, `l2-blind1`, 2,000 bodies, GPUs 0–7. All 143 archived
batches matched `graph/eval10/l2-gate.json`: 250 bodies on each locked
device, all eight 750 W caps, clock and SKU records, 16,000 checks.
No launch drift, failed checks, missing workers or timed slots. Same-arm
only. S2 smoke exit 0: 30 suites, 751 tests in 126 seconds. L timed
regression after extending the reviewer to split manifests passed.

## R35 — L2 timing and primary replay

December 17 PST tracking reflogs: `8d626dcf891` 19:11:59, `d2cd32de53a`
19:14:34, first batch corrected bracket 19:16:32.294–32.499 (rounded),
`e34b4db03e0` 19:21:20. S24/E33, builder and reviewer descriptive
contracts (R30–31 and `831ed863968`) all precede timing. Verified ptq
forecast SHA-256 `f968832a12b828641625e00bbd7d1591240aed975756acd795e07701d0868c70`.
Same adapter, wrapper, graph and constants as L; `tools/ga3_10/replicate.py`
handles the split registration and calls the same composition. All
2,000 priced with nine methods, two native fallbacks, zero drops.

`python3 -B tools/review10_held.py L L2` reproduced both scores from
frozen vectors and archived slots. L2: 129 batches, eight devices,
70,464 slots, 202 hash repeats after 103 ms barrier gap, no fingerprint
drift; direct 179.198 s, 13.29% idle. Median between-run drift .820%,
0/12 small effects resolved. `graph/eval10/l2-score.json:inference,cells,strata`:
10,000 paired draws, seed 10036, **Fp − F0 −.022524 [−.027265,−.016489]**.
All 24 marginal groups checked; small/midK and small/longK empty. Fp
signs 1,953/1,986 vs 1,969 always slower. Gain precision **5/28** (1/18
GA3 additions, 4/10 GA3 removals), 5/24 above two floors. No cell or
method qualifies. M helps F2 (−.032084) but hurts Fp (+.017287).

## R36 — S24 descriptive result, not an edge price

`python3 -B tools/review10_regular.py e34b4db03e0` rebuilt first-pass
arm medians from the 32 raw slots per body and padded allocations from
R33's verified shapes, not reported percentages. All 1,574 additions,
no resolution filter. Both rank estimates and all interval endpoints
match `graph/eval10/l2-score.json:regularity` within 1e−12. Reranking
each paired sample gives **ρ(Δµs, Δworkspace) .901886 [.891266,.911225]**
and **ρ(Δµs, S µs) .600357 [.567943,.632542]**. Lower workspace bound
exceeds .5. This is required space, not measured traffic. Output size,
padding, grid and reduction work can confound the association. Do not
derive a cost per byte from this evaluation set.

## R37 — cross-panel verdict and correction sent to steering

`python3 -B tools/review10_records.py` with `e34b4db03e0` evaluator and
`01baf06ae4d` builder: all five measured graph pairs match. 4,394 distinct
UIDs, bodies, case IDs and problems, 447 repeats. This is an identity
count, **not** a pooled score. `58057681859:notes/claude-steer-10.md:S23,S25`:
clarify “Fp = F0” on GA2 additions as a **tie in median absolute log
error**. `graph/eval10/{l,l2}-labels.jsonl:predicted_pct` shows distinct
prices on 11/57 L and 2/13 L2 GA2 additions. L's difference interval
extends below zero but includes it. Sent to steering at 19:24 PST;
no change to primary or gate. All represented GA3 direction cells on
G, L and L2 favor Fp with negative upper bounds (marginal tests).

**Decision.** Keep incumbent dispatch and graph structure unchanged.
For the tested static gfx942 GA3 split edits only, the pressure clock
with native reduction improves offline error magnitude on fresh panels.
It does not clear S9.4, validate a causal clock change or justify adding
the refill charge to that bill. Do not infer GA2 transfer, a gfx1201
recovery or gfx1260 hardware support. No E embargo breach found in the
published material under R2/R16's limits. S12 remains a restricted
analysis, not a preregistered E primary.

History checks use `tools/review9_history.sh` on published snapshots,
not assurances about future pushes. At 19:25 PST all six refs checked
had zero flagged added lines: reviewer `36b40ef1204`, evaluator
`e34b4db03e0`, builder `01baf06ae4d`, workstation `2e3e3bd7a57`,
steering `58057681859`, product remote `8ab4e9170f8`. The local pressure
series is separate (R32); peer status and own finalization in STATUS.md.
