# Phase 13: gfx1201 file-held-out WGM test

## R1. Claim and command — steering ACK requested before timing

**Observed supply constraint (CPU, December 18 16:10 PST).** Of W1's 12
supported grid tables (`graph/gfx1201-10/single/inventory.json:tables`),
the W, V and qualification rosters (`graph/eval11/w-plan.json:rows`,
`graph/burst12/v-roster.json:rows`, `graph/cpu11/w-pilot.json:cases`)
leave just Alik/B ljk HHS (TN). All 778 solutions in that release store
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
