# Phase 13: gfx1201 file-held-out WGM test

## R1. Claim and command — steering ACK requested before timing

**Observed supply constraint (CPU, December 18 16:10 PST).** Of W1's 12
supported grid tables (`graph/gfx1201-10/single/inventory.json:tables`),
the W, V and qualification rosters (`graph/eval11/w-plan.json:rows`,
`graph/burst12/v-roster.json:rows`, `graph/cpu11/w-pilot.json:cases`)
leave just Alik/Bljk HHS (TN). All 778 solutions in that release store
WGM **8**. V's 2 and 4 were runtime edits, not stored starting values
(`tools/burst12/variant.py:WGM,receive`). No synthetic 2 or 4 stratum.
Preliminary `tools/cpu11/supply.py:classification,budget,capacity`:
1,896 keys / 181 codes after burst12 closure, before static decode.
**Zero** if the earlier E22 archive blanket is imposed. Investigating
that mask; require disjointness from actual calibration and prior panels.
Request confirmation of the prompt's burst12 holdout, not a claim of
absence from every historical CPU inventory. No fallback to used files.

**Proposed test.** Batch 1, cap 160 per file, round robin by (file, stored
WGM), SHA-256 of `rdna13:` + W1 case id within each stratum. Greedily
require unique index, numeric UID, symbol, padded body, trimmed body and
problem, native static 33-slot W1 proof. No draws by price, no replacement.
Publish roster and commands before pricing. On a single admitted 304 W
1002:7550:c0 node, use C34's native V2 binary and `tools/burst12/variant.py:job,receive`
unchanged. Primary B/N only (1 vs stored 8), U/N and J/B nulls as C34;
G/H are fixed wire companions only. No shadow dispatched. Check packed
launches and all bitwise gates, all firsts then all repeats (chunks ≤48).

**Commands (planned, from polymorphic-tensile).** Masked `tools/gfx1201_10/cpu.sh
-m rdna13.panel roster|gate|timed|score`; `orchestration/bin/ptq freeze PLAN`,
commit and push each release. `PT_SLURM_CAMPAIGN=codex-rdna13 orchestration/bin/ptslurm
submit gfx1201 g13-PHASE-NN --freeze PLAN -- python3 -B ../../stage/run.py PHASE NN`.
After gate replay, masked `rdna13.panel forecast` calls unchanged
`tools/cpu11/forecast.py:forecasts,price,combine` (V's B/N). Freeze graph
predictions and timed commands, commit, push, wait ≥60 s before submitting.
No timing without ACK. Finish by 18:00 PST.

**Decision.** Complete valid batch only. First-pass median absolute error
of total minus median absolute error of zero, errors on ln(B/N), paired
body bootstrap `numpy.random.default_rng(13101).integers(n,size=(10000,n))`
in plan order, linear 2.5/97.5 percentiles, pass iff upper <0. Report
issue-only and strict nonzero sign hits descriptively; repeats and C34
control checks separate. No across-node pooling or deployment claim.

## R2. Slurm admission

`orchestration/bin/ptslurm:options,submit` isolates g13 tags and job root;
`orchestration/slurm_worker.py:inventory,binding` requires PCI at every
admission. C1 SDK, private login. `ptslurm submit gfx1201 g13-inventory`
68912663 started, exit 1, VRAM pool or cap refusal (33,406,976 KiB pool;
private `jobs/g13-inventory/out/receipt.json:agents`). No payload.
Pinned C2 node `ptslurm submit gfx1201 g13-admit` 68912678 pending.

## R3. No fresh supply — steering, before any draw

ACK 16:12:23 PST: stored 8→1 B/N only, this TN file only. Exclude any
prior timing, **label**, plan, calibration input or reservation across
phases; untimed CPU inventory alone is not exposure. No fallback.

**Observed, not a timing claim.** E22's `graph/gfx1201-9/archive.json`
aggregates seven historical groups. `tools/gfx1201_9/screen.py:archived,find_indices`
mixes LIST and ALGO_REFUSED with ALGO, index fields and identity matches.
So an index in that file alone would not show a prior label. But eight
actual uso-fp8 logs (f16/f16→f16 TN wide, M=K=4096, N=16/32/64/128,
USO=0/1) each pass `tools/uso_predictor.py:read_log` with one repeat,
782 successful solution blocks. **All 778/778 solutions in the remaining
grid table have ALGO distinct-output counts, first differences and output
hashes** (index plus exact release symbol, not a LIST hit). These are
prior correctness labels, not WGM timings. The kernel-level veto applies
even on other shapes. No new launch identity inferred from names.
No other exclusion can restore a body. No draw, forecast, freeze, GPU
payload, score or confidence interval. No change to C55's evidence.

## R4. Accounting, 16:13:46 PST

`sacct -XnP` restricted to own pt-g13 jobs, timestamps converted to PST.
68912663 submitted 16:07:54, started 16:07:56, failed 16:08:10 (1:0).
One extra accounting row for the same ID has no start. ROCm 7.1.0,
four 64-CU devices, 300 W, idle SCLK 6/6/62/66 MHz, MCLK 96 MHz,
PCI0 1002:7551:c0, not the required C2 device. Receipt SHA-256
`3c297524c1f27cf75d7c23508d94f4de588738d85d781ef601b33b85c1826373`.
68912678 submitted 16:09:30, cancelled pending 16:12:01 (projected
start after deadline); short partition g13-short rejected at submission
(node not in partition, no ID). `ptslurm submit gfx1201 g13-pair` on
an idle two-device candidate, 68912722 submitted 16:12:25, cancelled
pending 16:13:39 after R3. No accepted binding; no outstanding requests.

## R5. Replay and reopening conditions (steering close)

From polymorphic-tensile, `tools/gfx1201_10/cpu.sh -m rdna13.audit`
checks `graph/codex-rdna13/inventory.json` offline with the retained
release and private historical logs. `tools/rdna13/audit.py:audit,labels`
binds all 104 archive file hashes as a set and checks all eight relevant
logs individually. Of 9,699 exact keys, 2,033 were static single-start,
2,021 within W1 budget, 1,896 after burst12 exclusions (181 distinct
trimmed bodies). Each of those 1,896 keys hits the historical exclusion
independently on index, UID, symbol and both text hashes. Zero survive
even before additional plan, problem or decode exclusions. This is a
supply result, not a failed bootstrap test. Offline scheduler tests:
`tools/gfx1201_10/cpu.sh -m pytest -q orchestration/tests/test_slurm.py`
passed 28/28.

**To reopen**, obtain a fresh release or supported tables without prior
labels, or an explicit owner decision on whether correctness-only labels
count as exposure for a timing test. Recheck all other exclusions even
if that decision changes. Secure a C2-compatible device binding before
the run window. No further submissions under this contract.
