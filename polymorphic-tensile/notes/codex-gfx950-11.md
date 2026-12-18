# P5a: can the same forced split be priced on gfx950?

## P0. S21 contracts, December 18, 2026 PST (before experiments)

**Scope.** `notes/claude-steer-10.md:S27–S28`, phase-11 steering S21
(23:58 PST local instruction) and `afd09006678:notes/codex-eval11.md:E1,E9`.
Paths below are relative to `polymorphic-tensile/` unless repo-rooted.
No registration, held-out forecast, outcome access or timing on another
device. No tuning or choice by price. No change of generated assembly:
edit the runtime packet of the same protected incumbent. A CPU screen
is not a packet, a live admission or a performance observation.

**I.** One short Slurm inventory only, allowed before P1/P2. Can a real
allocation attest the SKU, gfx architecture, PCI chip row, CU count,
clocks, cap, partition mode, SDK, HIP and profiler availability under an
opaque node binding? Report nulls and refusals; no profiling or GEMM.
One outstanding submission, at most ten minutes. Slurm control and
transfers only on login. Raw logs, job identifiers and placement stay
private. Any later job needs its own claim, command and steering ack.

```sh
# PT_SLURM_HOST privately set to the allowed MI355X login.
bash tools/gfx950_11/inventory.sh submit
bash tools/gfx950_11/inventory.sh status
bash tools/gfx950_11/inventory.sh fetch
```

`c4352337187:orchestration/bin/ptslurm:TYPES,options` lacks MI355X and
requests a whole node. For inventory use one Slurm GPU for ≤3 minutes,
the same private submit/status/fetch boundary and the pinned
`orchestration/slurm_worker.py:idle,devices,hip_identity` (Q1). Match
the single visible SMI and HIP bus before reading the PCI device ID;
do not infer it from the family name or the old allocation reported in
`notes/feature-enable.md:702`. No kernel or timing command is accepted.

**P1.** Count files, solution entries, ExactLogic keys and strata,
including explicit first refusals, before any draw. Separate default
GridBased, Equality, other families and all variant directories. For
supported ABIs, count source candidates and distinct identities by
GA and direction for S (automatic) → T (1 if S > 1, else 2), protected
USO1 batch 1. Report the gap to serialized admission rather than
promoting names or stored GSU fields to packet evidence. Reference:
`11ac30621f5:tools/cover11/census.py:census` and
`fe2922b85f7:tools/add11/g1.py:census`. Due 01:30 PST.

**P2.** On a small disclosed, excluded set only, replay G1's analytical
path on gfx950. Publish F0, F2, F2+GA3 and zero or an explicit missing
constant/support refusal. No trained NN or borrowed fit. Verify endpoint
geometry, PCI sensitivity and repeatability. Freeze the graph edit and
all identities before live validation. No cluster experiment other than
I is authorized by this section.

```sh
export PYTHONPATH=tools:tools/demand HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=''
python3 -B -m gfx950_11.census --write --ledger
python3 -B -m gfx950_11.price --write
python3 -B -m unittest discover -s tools/gfx950_11
orchestration/bin/ptgate smoke
```
