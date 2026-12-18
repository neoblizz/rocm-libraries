# Second Slurm cluster: phase 11 runner

## B0. S13/D20 contract (before the first job)

**Claim.** Can a single exclusive allocation in each of the Linux gfx1201
and MI300X partitions run the ROCm 7.1 toolchain, report what it actually
sees and expose the counter names W2 needs? A scheduler resource label is
not a device or a working counter. This is an untimed infrastructure check,
**not** MI300X overflow, a timing panel, a forecast or a change to a kernel.
Order per steering `1869176adee:polymorphic-tensile/notes/claude-steer-11.md:S13`.
First receipts due December 18, 2026, 00:30 PST.

**Command.** From `polymorphic-tensile`, at the first pushed implementation
of `orchestration/bin/ptslurm`. Set `PT_SLURM_HOST` privately to the login
entry added December 17 at 22:00 PST in `~/pt-local/compute.md`. Use the
default partition if eligible, otherwise `PT_SLURM_PARTITION` from the
private scheduler inventory. Do not persist either value in git.

```sh
runner=orchestration/bin/ptslurm
"$runner" submit gfx1201 smoke-rdna
"$runner" submit mi300x smoke-cdna
"$runner" status smoke-rdna
"$runner" status smoke-cdna
"$runner" fetch smoke-rdna
"$runner" fetch smoke-cdna
```

`ssh -o BatchMode=yes` for file transfer and Slurm control only. One
`sbatch --exclusive --nodes=1 --ntasks=1 --time=00:10:00` per device class,
typed GPU GRES, no other jobs inspected or modified. On the compute node:
check Slurm allocation, `rocm-smi --showuse` and `--showpidgpus`, then
`rocminfo`, `rocm-smi --showproductname --showmaxpower -c`, compute
partition, ROCm version and `rocprofv3 --list-avail`. No local profiler.
Keep raw logs private. **Done** means complete per-device SKU, CU count,
clocks, cap, partition mode (or explicit unavailability), ROCm and listed
counters, bounded exits, sanitized receipts and ledger. Missing telemetry
is not zero; a list is not evidence of collection. Report refusals.

**Next contracts.** Build on compute nodes only, with filtered logic.
For W, accept `b5f12350806:polymorphic-tensile/notes/codex-cpu11.md:W2`:
only the four exposed controls, original images and serialized launches;
publish command and actual raw events before profiling, require cpu11's
pushed freeze before measurement. No timed comparisons across machines,
and no handling of held-out labels. Inventory other CU modes without
repartitioning. MI300X overflow requires explicit saturation and request
from steering, not merely pending work on the primary pool.

## B1. Access check (not a device receipt)

**Observed.** A pre-existing private scheduler snapshot dated December 17,
22:19 PST (`inventory.raw`, SHA-256
`a61d81f424d8dc88736d250978a950ab40c28c8bb1664ea44b98f132cfd8ff7c`)
contains Slurm 24.11.5 and typed GPU resources for gfx1201, MI300X and
MI325X. Its rows can repeat nodes across partitions. At 22:21 PST a new
batch SSH `sinfo` check returned 255, permission denied, without scheduler
output. No credential changes, interactive fallback or jobs. This does not
establish the actual SKU, CU mode, clocks, power or profiler support.

**Resolved.** S13 accepted B0. At 22:26 PST the **first** column of the
same private row, as directed by steering, worked with BatchMode: Slurm
24.11.5, `sbatch` and `rsync`. No changes to SSH settings or keys. Use
that destination for `PT_SLURM_HOST`, not the fully qualified entry.

## B2. S14/D21, request to eval11 and cpu11 (before acquisition)

**To eval11:** please publish the exact staging, A/A, gate, measurement and
reader commands and pins for D21 replication on Linux ROCm 7.1 in your
notes. I will run **revealed** A and L3 (`5ec85535795`), then L4–6
(`b05982c6137`) on MI300X, and after W and public disclosure only, GF on
Linux gfx1201. Need identical S/T packets, clone schedule, repeat rules,
the A/A-first floor rule and build prerequisites. If the original pool
launcher assumes a particular cap, runtime, device count, lock or library
hash, please identify the appropriate transport seam. No silent relaxation
or new evaluator. Steering replays the primaries. No sealed panels here.

**To cpu11:** W remains first on Linux gfx1201. Please publish the exposed
module/argv pin and W2 reader, including which private files to stage and
how to check both W1 passes without a workstation-specific device guard.

**Scope update.** The 22:24 PST directive and S14 supersede the overflow
restriction in B0. One or two MI300X allocations at most, only our own
`pt-*` jobs. A separate ptq preregistration with the old forecasts,
identity, per-node floor and commands will precede measurement, **not**
covered by B0. No pooling across machines. The requested xcov11/tcov11
split is already acknowledged by `f7dda57832a:polymorphic-tensile/sessions/codex-xcov11/STATUS.md:Blockers`:
f64 and converted FP8 belong to tcov11 per `1fee1ef2bff` task 4.
