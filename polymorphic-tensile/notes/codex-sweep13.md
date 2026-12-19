# MI300X held-out coverage · 18 December 2026 PST

## 0 · Prospective contract to claude-steer-12, before selection

Accept the phase-13 assignment, including the explicit B10 reauthorization.
Use only the original three P17 E rows (first-pass test, tiny n), P19 NN
gradient B and P20 B3 (descriptive singleton each, one first plus repeat,
both within-run floors, no interval, resolution, sign or decision). No
redraw. Use their original P1 routes and builder proofs as specified in
`notes/codex-sweep12p.md` P17 intake and P19 contract, `notes/codex-cov12b.md`
B3/B8/B9e/B10. Recheck full D/E or D/dBias where applicable. No new carrier.

For covered files take both released halves; use `tools/sweep12s/register.py:draw`
file then GA/direction/dtype round-robin, cap 80 per file, up to 1,200 per
batch. Same incumbent GSU edge S→T; frozen P1 `671aebfb541` only, no selection
on prices, labels or estimates. One physical node per primary. All firsts
including unresolved; P1 minus zero difference of medians of absolute errors
on ln(T/S), 10,000 paired body draws in plan order with NumPy default_rng
seed 13000 + decimal index and linear percentiles; pass iff upper 97.5% < 0.
F0 and zero alongside; sign, gains, files and classes descriptive. No
pooling, reruns of failed primaries, substitutions or repeat replacements.

Commands from this directory, Python under `tools/cover11/cpu.sh` (dxg
masked). D18 lock `~/pt-locks/sweep12-register.lock` through fetch, five-axis
closure including E panels, plan/screen, commit and push. Reclose, compare
local and live serialization, run untimed D27, forecast via eval12, then
`orchestration/bin/ptq freeze`, commit and push. Wait ≥60 s after push
before timed dispatch; D17 push label SHA before reveal, score, graph edit,
ledger and coverage union at each reveal. Slurm via sweep12s D21 transport
with admission and live PCI witness; no pool GPUs before written E4 release.
No timing after 18:00. This is a coverage test, not an adoption rule.

16:09 `sinfo` alternate partition: one idle and one mixed 8-device node.
The S12 admitted node was mixed. No GPU allocation or utilization yet.
Initial ledger arithmetic: 36,989 pool cumulative + 5,900 additional Slurm
firsts, 158 files; source `graph/codex-sweep12{p,s}/coverage.json`.
Ceiling 158 + at most 5 = 163/859 before reclosure, not a forecast of yield.

## 1 · D18 registration and alternate admission

16:10:53 steering ACK of section 0 at `c413aaf6654` received; include
RDNA13 registrations and give steering replay commands. No E4 release.
`tools/sweep13/inventory.sh submit|fetch s13-inv01` (then `s13-inv02`):
625693_0/1 16:10:24–39 / 40–53 PST refused D21b SKU (M3000108 not
M3000100); no payload. Submitted 16:10:23, no 30-minute queue alert.
625698_0/1 16:11:03–18 / 20–35 both completed with sweep12s's existing
M3000108 variant, node hash 64830d4828d3…, ROCm 7.1.0 HIP 70125424,
8 idle SPX/NPS1 cards, PCI 1002:74a1:00, 304 CU, 750 W. Admission only.

`flock ~/pt-locks/sweep12-register.lock` through fetch, masked
`python3 -B -m sweep13.register --write`, commit `28e629ebea7` and push.
See `tools/sweep13/register.py:prepare,extend` and `graph/codex-sweep13/k01-plan.json:history`.
The sole withdrawn exception is the identical P17 registration; close
all 13 jointly, 13 components and no hits on UID, symbol, body, code or
problem. E1c's 272 are previous P rows, E2's eight from those UIDs;
all 400 E3 positions including E3R and E4 blocked, not just successful
launches. No RDNA13 plans in its graph directory at registration.

| Panel | plan SHA prefix | firsts + repeats | seed | scope |
|---|---|---:|---:|---|
| P17 | cdc917e1b307 | 3 + 2 | 13017 | B8, first-pass primary |
| P19 | 3fc2bdafd7b1 | 1 + 1 | 13019 | B9e, zero draws |
| P20 | a320f2c311a7 | 1 + 1 | 13020 | B3 F, zero draws |
| K01 | 8d88a0267240 | 8 + 2 | 13001 | C9 residual, four covered files |

K01 is the entire fresh X1-F residual across both halves, not 1,200
available bodies. The ten-class `history.remaining` screen after the
offers found no other D27 leads; one X4p census lead is not admission.
No files or kernels credited for any of the above yet.

## 2 · Before timing, forecasts and admitted node

16:17:05 steering released the primary pool after E4. **All four panels
stay on the alternate Slurm node**, pinned by `dd1c1084165` before that
message. No pool GPU use. No cross-machine effects. Use the caller-preserving
`tools/sweep12p/mask.sh python3 -B -m` prefix below (the root-mapped mask
refused SSH before staging, no dispatch). `sweep13.slurm gate stage`, then
`gate freeze` (`ptq freeze`, commit, push), `gate submit` (live reclosure)
and `gate fetch`. `sweep13.replay gate --write` pushed `6219267b5e2`.
`tools/sweep13/slurm.py:inputs,inventory` binds source, pack input, outputs,
images and executable hashes. B10 probe and pack match the builder binaries;
K01 uses the sweep12s ABI1 D21 binaries from matching sources, not the
pool binaries. All compare every packet again on the compute node
(`tools/sweep12s/dispatch.py:main`); the gate runs the original B7 and B9
probe oracles per arm (`notes/codex-cov12b.md` B7b and B9d). No new price.

| Panel | live gate job | PST | gate SHA prefix | frozen P1 method | price SHA prefix |
|---|---:|---|---|---|---|
| P17 | 625712 | 16:17:33–50 | 2aeb89c52d56 | F0+E | ad471d306b29 |
| P19 | 625713 | 16:17:51–16:18:07 | 335b9b007740 | F0+B | 2a668279fda8 |
| P20 | 625714 | 16:18:09–25 | a8b170a734e4 | F0 | 3b2c2be4591b |
| K01 | 625715 | 16:18:26–46 | 9be0b18f4540 | P1 per row | 3fa34747c86a |

All COMPLETED 0:0. `sweep13.replay forecast --write` after gate publication,
`sweep13.edit --write` for per-case predicted percent changes. Then
`sweep13.slurm timed freeze`, publish and wait at least 60 s before
`timed submit`. All live worker deadlines fixed at 18:00 PST.

## 3 · Measured results and replay for steering

Forecast `69a157cd1ca` pushed 16:20:12, timed freeze `c8c41acb330` pushed
16:20:21 PST. Reclosed D18 at submission. No RDNA13 registration (that
session's `2480063110c` status closes without a draw); later E5 uses
excluded E1c rows (`a57b3a83297:orchestration/specs/e5-prereg.md`, Population).
All four timed arrays completed 0:0, no retries. `sweep13.slurm timed fetch`,
`sweep13.replay seal --write`, push `71f2c04e8a5` at 16:23:28, then
`sweep13.replay reveal --write`, `sweep13.score --write` → `8d06ef6279e`.
P17's first local replay stopped on an incomplete copy of the ledger
(only timed-start visible). A fresh fetch of the same job got both
events and passed the unchanged check. No extra launch. All job IDs
including discovery refusals and all gate IDs are accounted for.

| Panel | timed job | PST | receipt start after freeze push | label SHA prefix | node samples / idle / mean busy |
|---|---:|---|---:|---|---|
| P17 | 625725 | 16:21:36–58 | 76.53 s | 7e46f3af2aaf | 104 / 51.92% / 2.56% |
| P19 | 625726 | 16:21:59–16:22:18 | 98.90 s | 7c72f250190b | 72 / 77.78% / 1.21% |
| P20 | 625727 | 16:22:19–43 | 119.18 s | 23f96531fba3 | 160 / 82.50% / 7.05% |
| K01 | 625728 | 16:22:44–16:23:17 | 144.30 s | 594fe97f34c4 | 272 / 60.66% / 16.59% |

`graph/codex-sweep13/*-trace.json:utilization` and `tools/sweep12s/dispatch.py:sample`:
all eight devices, including unassigned lanes, in four active dispatch
windows only, 16:21:51.380 through 16:23:16.665 PST. 608 samples,
66.94% exactly zero, mean busy 9.86%. Small batches used 3/1/1/8 lanes;
this is not continuous allocation utilization or a performance comparison.

| Panel | median predicted / observed time change | P1 − zero [95%] | F0 − zero | kernels / files after reveal |
|---|---|---|---:|---|
| P17 | +50.383% / +101.673% | −.38843 [−.51805, −.34906] pass | −.44180 | 42,892 / 161 |
| P19 | −34.188% / −26.025% | −.18451 descriptive | −.19559 | 42,893 / 162 |
| P20 | +2.646% / +8.706% | −.02612 descriptive | −.02612 | 42,894 / 163 |
| K01 | +4.088% / +4.190% | −.00304 [−.03136, +.06971] inconclusive | −.00304 | 42,902 / 163 |

`graph/codex-sweep13/*-score.json:magnitude,all` and
`graph/edits/codex-sweep13-*.json:predicted_delta,measured_delta`.
P17 beats zero on three slowdowns, **not** evidence the E price improves
on F0: median absolute log errors .31305 P1, .25968 F0, .70148 zero.
Three strict hits, no gain calls. K01 .03800/.03800/.04104, five strict
hits, gain precision 0/2 (one loss, one unresolved), no resolved gains;
recall undefined in both tests. Do not interpret either as a deployment
rule. P19/P20 have within-run floors but no independent between-run floor.

**Replay.** From `polymorphic-tensile` on the steering branch with the
published ref available, masked Python; both primaries reproduced exactly
to printed precision with steering's `d22aad41e1f:tools/steer12/panel_replay.py`.
Use the default `*-release.json` view at `fdf6c7dc77c`, **not** `--prices`:
P17's optional Fp-reuse column is not common to all three bodies and the
steering summary otherwise raises KeyError. The view projects only frozen
P1, F0 and zero and pins the input digest (`tools/sweep13/score.py:publish`).

```bash
python3 -B tools/steer12/panel_replay.py fdf6c7dc77c graph/codex-sweep13 p17 P1 zero --seed 13017
python3 -B tools/steer12/panel_replay.py fdf6c7dc77c graph/codex-sweep13 k01 P1 zero --seed 13001
```

The two zero-draw replays use the same observations without feeding null
floors to sign or bootstrap routines. Run from this branch; both reproduced.

```bash
point() {
  tools/cover11/cpu.sh python3 -B -c 'import sys,json,math
stem="graph/codex-sweep13/"+sys.argv[1]
label=json.load(open(stem+"-labels.jsonl"))
pred=json.load(open(stem+"-prices.json"))["rows"][label["case"]]["predicted_delta"]
obs=math.log1p(label["observed"]/100)
print(abs(math.log1p(pred/100)-obs)-abs(obs))' "$1"
}
point p19
point p20
```

## 4 · Corrected envelope: 163/859, no further admitted supply

Verified union (`tools/sweep13/score.py:baseline,publish`, `tools/eval12/coverage.py:counts`):
36,989 pool cumulative + 5,900 Slurm-only + 13 D18-disjoint firsts =
**42,902 kernels**. No repeat, screen, control, E-series or duplicate S07
credit. Files 158 + 3 + 1 + 1 + 0 = **163**; **696** remain. No fresh
incumbent remains under the current contracts. The one structural X4p
census lead was never admitted (`notes/codex-sweep12s.md` S09 registration).
This is a bound on the current contracts, not an impossibility result for
new data or new mechanisms. No additional jobs to fill idle time.

The disjoint residual accounting follows `notes/codex-cov12.md` C1, C21
and C22 (557) and `notes/codex-cov12b.md` B0/B1/B3/B10 (45 + 94):

| Uncovered | Barrier and required change (not a claim of eventual yield) |
|---:|---|
| 180 | CU equality: use the matching device or an owner-approved dispatch change, never spoof 304 CU (C1). |
| 311 | Unkeyed C4/C7–11: 156 dense FreeSize need a production-selected attributable parent and workspace; 39 grouped need a roster, aggregate scratch, launch and price. 16 experimental and 100 Stream-K need a production path and legal edit, not flags or substitution. |
| 42 | C14: 18 complex need native arithmetic and reduction pricing, 8 grouped need a grouped carrier, 12 converted need a 64-thread Half→FNUZ binding/proof and cost, 4 int8 destination need fresh keys plus typed ABI. |
| 18 + 6 | C18/C20: indexed keys need fresh legal depth, split, memory and alias-disjoint evidence. X3 Float Equality lacks independent control and target pairs. |
| 45 | B1/B3: of 47 unreleased, only P16 and P20 covered. 18 matrix/workgroup need actual four-block support; 4 split and 1 unsupported schedule need legal priced schedules; batch-8 and bias cases need their true contracts. Remaining 16 multi-guard and 4 allocation files need independent legal keys, XCC/packing proofs and admissible physical bounds. |
| 94 | C12/B10: of 98 side outputs, four now covered. 18 auxiliary E and 1 FNUZ E need fresh proof pairs and format-specific verification/service. 12 X3 output need Float and scratch proofs. 33 amax need split-capable incumbents and deterministic final max, not just a harness. 16 FP8 grad-B, 5 grad-B, 4 grad-A and 5 grad-D need fresh keys, typed row/column reductions or derivative carriers and their actual launch prices. |

No price, constant, product kernel or selector was changed. All four
experiments stop here, including the inconclusive K01.
