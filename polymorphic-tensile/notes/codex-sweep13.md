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
