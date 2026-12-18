# GA3 on the incumbent, phase 10 (December 17, 2026)

Paths relative to `polymorphic-tensile/` unless starting at `projects/` or `shared/`.
Only cost edges change. No kernel substitution, tuning or dispatch policy.

## 1. Pressure without a new reduction, GA2 [CPU replay, post hoc]

R21's missing arm already has a physical interpretation in the exposed
component traces. `tools/busyrate9/reduction.py:price` calls Origami once
per clock with the same launch. `reduction.cpp:service` returns both
`active.cycles` (native post still paid) and `total` (post replaced,
write floor imposed). Take the **original** bill at the pressure clock,
not F2 minus a fixed correction, and cross both endpoint clocks with
both post models. Call this fourth arm **Fp**. No pressure on an
unsupported instruction class. `tools/ga3_10/factorial.py:factorial,deltas`
checks both identities against the original F0/F1/F2 ladder. The cost is
one additional scalar read per endpoint given these diagnostics, with
zero new device work, memory or packing.

`graph/ga3-10/pressure.jsonl` (442 distinct bodies) and
`graph/edits/codex-ga3-10-pressure.json:results`.
Median absolute log-ratio errors on previously measured strict GA2 edits.
Rows labeled add/remove are disjoint within each panel, not new tests.

| Exposed | Bodies | F0 | Fp | F1 | F2 |
|---|---:|---:|---:|---:|---:|
| C | 256 | .33205 | .19222 | .23211 | .12231 |
| C add | 128 | .15973 | .16059 | .08677 | .07664 |
| C remove | 128 | .48266 | .22159 | .37989 | .15613 |
| D | 186 | .29953 | .20657 | .29337 | .18011 |
| D add | 105 | .15846 | .14874 | .13028 | .12416 |
| D remove | 81 | .53177 | .24143 | .46063 | .19607 |

**Reading:** the pressure-only comparison helps chiefly on removal.
Fp−F0 95% descriptive intervals C [−.17570, −.10504], D [−.15961,
−.01767]; on addition **both include zero**. With pressure already in
place the additional service change F2−Fp gives C −.06991 [−.10211,
−.04882], D −.02647 [−.05677, +.00921]. These are differences of
medians in 10,000 paired plan-order body resamples, seed 10021. Do not
subtract those effects to infer stage durations. This analysis cannot
retroactively make Fp a blind forecast on C or D.

After the leave-one-UID-out GSU drift, mirror and two-run small-effect
checks, Fp signs are 253/256 and 181/186, but predicted-gain precision
is **0/3** and **0/5**. F2: 254/256 and 184/186 signs, **0/2** and
**0/2** gains. No cell qualifies for automatic enablement. See
`tools/ga3_10/factorial.py:observations,resolve,metrics` and the graph
record's `evidence.sources` for the frozen components and the physical
first-pass and repeat pairs, including AG aliases of strict ST. Reproduce
with `PYTHONPATH=tools python3 -B -m ga3_10.factorial` then
`PYTHONPATH=tools python3 -B -m pytest -q tools/ga3_10`.

## 2. Real GA3 input binding [verified, before new timing]

`tools/ga3_10/frame.py:exposed` replays published P20 at `380f41c9e88`,
not choices inferred from names: the complete packed table SHA-256 is
`8bad1afb3064851180a1b48d09b092864b6e3afa286c0468e06f85e247a9221c`.
Keep exactly those admitting all four g=1,2,4,8 launches; take natural
S for 1 where applicable, otherwise forced 1, and each forced split once.
528 different bodies (116 natural-one, 412 natural-split, including
non-power-of-two natural counts) × four protected USO1 packets. No E data.
Pool preflight: eight free devices at the initial `ptpool.sh gpus`
snapshot. No trace decoder in the ROCm library tree; no installation or
machine changes. No private harness database configured.

## 3. Attribution contract [prospective, before any profiling]

S1 accepted. Use only the 528 exposed bodies above. `graph/edits/codex-ga3-10-attribution.json`
pins the staged files, pilots and 54 hash-selected repeats. `graph/ga3-10/attribution-prices.jsonl`
contains F0/F1/F2 predicted g/1 deltas before the new captures, in latency
percent, plus F2 component prices at 2,100 model cycles/µs. `tools/ga3_10/contract.py:references`
checks all 2,112 endpoints against `917600935d9:graph/busyrate9/p20-bills.jsonl`.
**Hypothesis:** the 4→8 elected path incurs more unhidden handoff than
F2's g-independent sync per output round. Test this alongside competing
stages, including increased waves of split main work. Do not fit any
coefficients to end-to-end ratios. No E prices until after publishing
the real event split, the term it supports, tests and exposed replay.

**CPU check.** `tools/ga3_10/extract.py:extract,disassembly` checks 20
release objects, descriptor entry and full ELF body per packet identity.
No source rebuild: `tools/ga3_10/observer.py:marks,assemble,verify_code`
puts observation blocks *outside* each frozen instruction stream. A
one-word branch at each site displaces a verified non-PC-relative
instruction into its block, then returns after the original instruction
unless it was an exit. All 528 modified streams reproduce their originals
byte-for-byte when those displacements are reversed, with both directions
of each branch checked. 404 bodies have nine sites, 124 have two additional
sites for optimized direct output. See `graph/ga3-10/observers.json:sites,regions`.
One early CPU attempt found a live s91 and was refused. The final design
uses s92–101, increasing the descriptor's SGPR allocation, not VGPRs or
LDS. The descriptor, relocated entry and symbol metadata are for the
measurement copy alone. Two stores write 32 B per wave *after* the final
stamp. Branches, draining waits, reserved registers and those stores
perturb execution. Report copy/original event inflation; do not equate
instrumented latency to the shipped cost.

**Wall stages.** Read the low 32 bits of `s_memrealtime`, subtract
modulo 2³² within a capture, use the reported device wall-clock rate.
`observer.py:marks` places cuts at common entry, post-summation GSU
check (or optimized direct epilogue), wave-key calculation just before
the role test, partial-store drain before the atomic, winner entry,
reducer end (or unsplit direct output), drained exit. Elected and fixed
paths differ: g=2's fixed last part polls without writing its own partial;
g>2 writes on every wave and elects per synchronizer. See
`projects/hipblaslt/tensilelite/tensilelite/Components/GSU.py:GSUOn.gsuThreshold,lastGsuWgBusyWaiting,GSUSynccodegenOptPreamble`.
For each wave key require g producers including the winner and exactly
one reducer. Measure per-wave main and writer intervals; compare the
winner's own wait with the time from **last** producer ready to winner
entry for that key. Keep read/add combined. Report per-body medians and
paired growth, not sums of overlapping waves. For a dispatch view compare
the maxima of successive completion frontiers and check ordering. Missing
or inconsistent markers reject the capture; no outlier replacement.

**Acquisition.** `tools/ga3_10/observe.hpp:Observer`, `observe.patch`,
`build.sh` extend P20's actual launch interposer. Capture the live grid,
function and normalized packet; both poison replays of the copy must
match the incumbent elementwise on exact, identical-row, identical-column
and general inputs before events. A failed arm stops its batch.
`Observer::observe` rotates the four g arms through eight mirrored
blocks in one process on one device. Alternate original/copy order,
four warm and 16 hot per slot per version, then a separate per-wave
capture per visit, 16 per g. For original g/1 use the median of ratios
of mirrored means, block SD and larger median mirror gap. Repeat 12/116
and 42/412 after all primary passes; apply the §1 other-UID log-drift
and two-run rule separately by g. Pilot passes validate the instrument
only. Only primary events contribute to the scientific comparison.

**PC check.** `tools/ga3_10/capture.py:batch` profiles the unaltered
incumbent separately with stochastic 8,192-cycle sampling and dispatch
trace. The four g arms share a process per body and the same GPU as the
stage experiment, with eight gate and 24 extra launches each. Require
dispatch grid, loaded entry, ELF range and decoded PC. Count samples
within the pinned half-open regions; wave residency is not duration.
No ATT per S1. `capture.py:stage,run,locked` uses published Git objects,
`ptq timed` and `ptpool.sh` with per-device locks, idle checks and a
barrier. GPUs 0–5 only after the evaluator's blind pass. ROCm 7.2,
MI300X, 750 W only. No changes to the installed stack.
