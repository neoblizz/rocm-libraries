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
