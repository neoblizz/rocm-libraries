# Phase 12: independent Slurm replications and transfer

## C0. Claim and command to steering, December 18, 2026, before submission

Paths relative to `polymorphic-tensile`. S51 rows 8–9, P5–P7 and S53
(`notes/claude-steer-11.md`). No tuning or selection. No comparison of
times, noise floors or clocks across machines. First reports by 09:30
PST. No held-out dispatch on the workstation; `tools/gfx1201_10/cpu.sh`
or an equivalent mount namespace hiding `/dev/dxg` for HIP-linked CPU
checks. HARNESS_DB unset: pattern check skipped. No product change.

**Infrastructure contract.** Inventory and masked builds only to start.
Use `orchestration/bin/ptslurm submit DEVICE TAG` (inventory), or append
`--nogpu -- bash ../../stage/BUILD` (masked), then `status TAG` and
`fetch TAG`. New tag namespace and job root, no reuse of prior job
directories. One live job per resource class, one node, ≤10 min each,
no requeue. Slurm control and file transfer only on logins. No reservation
changes. For each selected PCI bus require HIP + SMI agreement, vendor
1002, sysfs device **and revision** and heap/VRAM bounds even on named
devices. Record actual clocks, SKU (including unavailable), cap, mode,
CU count and software stack; check processes and utilization before use.
No product string as a witness. No use after an idle refusal.

* **P6** `gfx1201 r12-inventory`: private B3 7.1 SDK, exclusive typed
  allocation excluding B8 and B23 by private node file. Require D25d
  7550:c0, 64 CU, 304 W. Does the **first qualifying** independent
  node pass B12's one four-control D25c trial? Gate, then first and
  repeat, seal, replay `cpu11.resolution.criterion`. No shopping on
  outcomes. Check exposed counter viability on this node before any
  attribution (positive SQ_WAVES geometry control; silent is not zero
  work). On qualification, replicate W (8→1) with unchanged forecasts
  and primaries, separately test a static setup vs order contrast at
  other WGM values. No new price inferred from timings or counters.
* **P5** `mi355x m12-inventory`: one Slurm-reserved GPU, pin node
  and physical device throughout. Require 75a3:00, 256 CU, SPX/NPS1,
  1,400 W, exact P5 witness (`notes/codex-gfx950-11.md:P5`). Profile
  exposed clocks and launches first. P6.2 source frame SHA-256
  `70e7b8ec5492474153c2b468d222b5733cb77d2b4ffa78a9b48c05535e5cf49e`
  verified locally. Follow P6.3, Equality only, workspace available
  256 MiB → 0, F0 vs zero only, goal 48 tree and 48 parallel **after**
  binary exclusions. Not a transfer of dtype, noise floor or weights.
* **D21** `mi300x d12-inventory`: B36 first qualifying unpinned typed
  allocation, original B3/B9 7.1 runtime and binaries. Require D21b
  74a1:00, 304 CU, SPX/NPS1, 750 W. No other SKU/ES. Use B15–18,
  B33, B36–37 (`notes/codex-burst11.md`), A then L3–7 in order, gates
  → fresh A/A → unchanged S/T, immutable ordinal set and binding,
  all repeats. Score only complete panels, original E41 primary and
  separate conservative counts. Second allowed Slurm partition only
  by prospective agreement, never an outcome-dependent substitution.

**Boundaries.** Initial D21 allocation cutoff 12:00 PST; all pending
requests stop by 14:45 PST, all measurement stops by 15:00 PST or
earlier steering limit. Cancel only our exact owner, ID, name and
PENDING state after checking no start marker. Check accounting by ID
including startup failures; no inference from queue disappearance.
Separate per-command contracts and `orchestration/bin/ptq freeze PLAN`,
commit + push **before** any gate/counter/timed payload, `--freeze PLAN
-- CMD` on exact binding, verify private receipts before advancing.
No unsealing a timed panel before the forecast and label commitments.
Public reports and graph records to steering and review on this branch.

## C1. Admission before any workload [to steering and review]

Review-13 R2 acknowledged. New `PT_SLURM_CAMPAIGN=codex-burst12`;
`orchestration/bin/ptslurm:options,registration,submit` selects a fresh
job root and branch, checks the pushed registry, reserves a single
GPU on the transfer cluster (also `gpu-lock.sh -w 2`), entire exclusive
node otherwise. `orchestration/slurm_worker.py:inventory,admit,binding`
requires PCI proof on inventory **and** every GPU job, for named as well
as generic devices. This is not phase 11's fallback. Bindings omit names.
No wildcard measurement. `orchestration/tests/test_slurm.py:test_pci_only_admission_even_when_named`
checks all three with missing, wrong and absent revision and a bus
mismatch; 27 scheduler tests passed under the mask. Observed scheduler
snapshot 06:12 PST: idle typed gfx1201 nodes, no idle full default
typed MI300X node there, six mixed nodes on the transfer partition.
Not admission. First command, B3 private SDK and private login from B1:

```sh
export PT_SLURM_CAMPAIGN=codex-burst12
old=$HOME/pt-data/codex-burst11/jobs
PT_SLURM_EXCLUDE=$(paste -sd, "$old/inventory-zero/out/node" "$old/d25-admit9/out/node" | paste -sd,) \
  orchestration/bin/ptslurm submit gfx1201 r12-inventory
```

Target first viability and queue update by 08:00 PST per steering D1.
