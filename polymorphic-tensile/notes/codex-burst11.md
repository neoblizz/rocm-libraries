# Second Slurm cluster: phase 11 runner

## Phase 12 handoff: what to reuse

**Reuse the commands and proofs, not a machine name, GPU index, or
counter list as a performance result.** B0 onwards is chronological;
later steering supersedes the early plans. Paths below are relative to
`polymorphic-tensile`.

| Need | Verified here | Limit or action before reuse |
| --- | --- | --- |
| Linux gfx1201 | B5 inventory; B7–8 five-arm replay; B23–26 prospective qualification; B40 and E98/E99 acquisition handoff | B8 and B23 are **different** nodes; neither is the workstation. Only B23 qualified. Never pool them. |
| WGM evidence | `graph/edits/codex-burst11-w.json` links exposed runs to the original W1 prices and W2 counter signs | Use `ca1942c3d26:notes/codex-eval11.md:E99` for held-out evidence, not a pilot or transport digest. GF remains terminal (B11). |
| Profiler | B5 raw availability, B11 ordered dispatch join, B41/B45–47 all four groups **refused**; wave geometry matched | Only SQ_WAVES gave a positive count. Establish working events before using this SDK/node for cache, traffic or VALU attribution. |
| HIP 7.1 builds | B3–7 pinned userspace and two host libraries; B16–17 seven probe variants, six exact packet replays; B27–28 eleven exact W image reconstructions | Build on compute. Use the original, index-preserving release files, not generated stand-ins. Recheck runtime link maps, serialized launch and image hashes. |
| gfx942 coverage | B5 scheduler census, B30 eight 304-CU SPX/NPS1 cards at 750 W, B38 failed MI325X startup | No native small-CU witness from these jobs. Hardware admission, packet parity and complete S/T replication are separate checks. |
| Second-machine D21 | **Not run**: D21c request cancelled unallocated at the 04:00 cutoff (B50). `graph/edits/codex-burst11-d21.json` names the original forecasts. | For a future registration use B15–18, B33, B36–37: same-node gate → A/A → S/T, complete panels only. Keep the original primary and supplementary stricter resolution distinct. |

**Runner.** `orchestration/bin/ptslurm:options,registration,submit,status,main`
and `orchestration/slurm_worker.py:inventory,binding,check_freeze,execute`
are the transport. Use B0/B3 private environment variables. The job root,
published branch check and B29 W worker pin are **phase-specific**; use
a fresh namespace and explicit pins for a new campaign. Never overwrite
or reactivate a historical tag. Inventory is commandless; `--nogpu` masks
devices for builds. For a GPU payload: verify discovery on compute,
publish the exact plan and ptq registry, bind the intended node, submit
one job, fetch and verify the receipt before continuing. `NO_RESULT` is
not a license to repeat (B41). Check `tools/burst11/receipts.py:checked_job`
and the relevant panel reader, not just the exit code. The notes and
public files retain digests; the raw device logs and owner wires stay
private. The ten-minute limit includes preflight and payload, not queue
delay. No login-node builds or local profiling.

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

## B3. First allocation, SDK correction and guard contract

**Observed.** B0 at `76ce597d24f`. The default gfx1201 allocation
`pt-smoke-rdna` (68905017, December 17, 22:30:48 PST) exposed two
Slurm GPU indices. **Refused before dispatch**, exit 1. Both `use` and
`pids` contain exactly `FileNotFoundError`, not evidence of utilization.
`tools` reports Ubuntu 24.04, Python 3.12.3, HIP **7.16.26385**, not a
verified 7.1 installation; no `rocm-smi`, no `.info/version`, no CMake
or Ninja on that PATH. The job had no command. The idle check stopped
before `rocminfo` or `rocprofv3` (`orchestration/slurm_worker.py:probe,inventory,main`).
Private `~/pt-data/codex-burst11/jobs/smoke-rdna/out/receipt.json`
SHA-256 `5f453a1cedcfc89bd7007c84360df8c4065eeaf5c34e7c504fa7d2779bea135b`.
No W job attempted. `pt-smoke-cdna` (68905018) still pending at 22:37.

**Claim/command.** Same B0 discovery, now using an explicitly pinned
ROCm 7.1.0 userspace under the private job root, never a system install.
Stage the 19 vendor packages and SDK build inputs by file transfer, then
unpack on exclusive compute allocations with both HIP and ROCR masked.
ROCm 7.1 Ubuntu 24.04 amd64 `Packages.gz` SHA-256
`abcb1f1b4df66c0777bb7911bf1229de56144987d00b27ade95e96f23250d055`.
`bundle/rocm71.lock` contains `SHA256`, two spaces, `Filename`, LF,
sorted by path for amd-smi-lib, comgr, hip-dev, hip-runtime-amd,
hipblas-common-dev, hipcc, hsa-rocr-dev, hsa-rocr, rocm-cmake, rocm-core,
rocm-device-libs, rocm-llvm, rocm-smi-lib, rocminfo, rocprofiler-register,
rocprofiler-sdk-rocpd, rocprofiler-sdk-roctx, rocprofiler-sdk and roctracer.
`tools/burst11/sdk.sh` checks the lock, archive digests and build inputs:
Python 3.12 wheels (CMake 3.31.6, Ninja 1.11.1.4, PyYAML 6.0.2, msgpack
1.1.1), msgpack-cxx 6.1.0 per `projects/hipblaslt/CMakeLists.txt:FetchContent_Declare`.

```sh
# As B0, with tools/burst11/sdk.sh staged in bundle/. Fetch each job and
# check its exit before the dependent step. Separate prefix, not /opt.
"$runner" submit gfx1201 sdk-runtime --nogpu -- bash ../../bundle/sdk.sh runtime
export PT_SLURM_ROCM=pt-data/codex-burst11/sdk/opt/rocm-7.1.0
"$runner" submit gfx1201 inventory-rdna
"$runner" submit mi300x inventory-cdna
"$runner" submit gfx1201 sdk-compiler --nogpu -- bash ../../bundle/sdk.sh compiler
```

**Done.** Version, hashes, idle gate, SMI, counter names, compute and
memory modes or explicit refusal. Discovery is **not timing admission**.
S14 Q1/Q2 acknowledged. `1d425e1e136:notes/codex-eval11.md:E41` received
(D21 now A, L3–7 per `5690380c785:notes/claude-steer-11.md:S14`). Require
full 304 CU SPX, SKU, actual cap vs pool 750 W, clocks, partition and
memory mode, runtime, and identical hashed node + GPU from A/A through
S/T. No borrowing an A/A across nodes. Retain every refusal. W2a kit
`410a0f6dbe3:tools/cpu11/w2.py:stage` verified against the published
manifest `21b9d9d319ae9472213427bd5d4ddf8dc86a0fb3e406f61a769f9f3e8ad794f7`.

## B4. Runtime, staging correction and disclosed packet checks

**Measured (no dispatch).** B3 `0c8ebcc7441`, `pt-sdk-runtime`
68905067, 22:46:15–22:49:18 PST: all 18 non-LLVM package digests,
four wheels and msgpack-cxx verified on the compute node. Exit 0;
`jobs/sdk-runtime/out/receipt.json` SHA-256
`fab196733d23f52cfa58beaefeaef5206635bcf49b508bd1b1a1cf997a3e7b3e`.
`pt-inventory-rdna` 68905099 saw **7.1.0**, two zero use readings,
and one record with **zero** DRM devices. The original strict no-PID
check refused it, exit 1, before discovery or measurement; receipt
`88a9e03709c15d13c213b31dd3146d5b3dc2356ca32bcebc6b81187a719da22a`.
ROCm 7.1.0 `libexec/rocm_smi/rocm_smi.py:showGpusByPid` lines
2323–2335 prints that record only following successful queries returning
device count zero. `orchestration/slurm_worker.py:idle` now also accepts
this explicit empty set, not a failed query or any positive ownership;
require all assigned indices and 0% use on each. Unit checks in
`orchestration/tests/test_slurm.py:test_idle`. Same B0 discovery,
`"$runner" submit gfx1201 inventory-zero` under B3's private ROCm.
No duplicate of still-pending MI300X smoke 68905018.

**D22 acknowledged.** The SDK archives had already been fetched before
the 22:49 steering correction. Stopped the two in-flight bulk uploads,
discarded my local verified package copies and source tarball (295 MiB
remaining at 22:54). Do not repeat that staging. Download LLVM directly
on compute (`pt-sdk-compiler-remote`, 68905103, masked), verify against
the vendor digest in `rocm71.lock`, then `bash sdk.sh compiler`. If
compute has no network use the authorized transfer-only fallback; no
unpacking on login. `orchestration/bin/ptslurm:headroom,main` checks
4 GiB before submission or fetch and 1 GiB while transferring results.
No local GPU work or local builds. No D22 refusal by this session.

**Verified CPU.** `bash tools/burst11/exports.sh "$DATA/snap3"` checks
three cpu11 pilot freezes at `410a0f6dbe3` and the six eval11 releases
at `a427478d19f`, using isolated read-only Git object references and
the device mask. No labels exported. E41 `eval11.jobs bind` and `inputs`
replayed **8,587** jobs: A 310, L3–5 2,000 each, L6 1,893 and L7 384;
33/200/200/202/191/39 repeat IDs respectively. A has one previously
registered `outside_profile` fallback. These are **original** packet
checks, not 7.1 packer parity, launch admission or device measurements.
The interrupted W1 workstation attempt (`eaadb0c85d6:notes/codex-cpu11.md:W1 incident`)
is not a Linux result. The independent W2 gate is still required.

## B5. First Linux receipt and host contract

**Measured December 17, 2026, 22:55:57–22:56:19 PST** at `397765d13ce`.
B4 command, exclusive `pt-inventory-zero`, 68905131. See
`graph/burst11/gfx1201-inventory.json:agents,cards,node_sha256` and
`graph/burst11/gfx1201-counters.txt` (143 distinct listed names,
including derived names). Both cards: AMD Radeon RX 9070 XT, SKU
G2950200, gfx1201, **64 CUs**, 304 W cap, maximum clock property
2,400 MHz, idle SCLK 14/18 MHz and MCLK 96/96 MHz. SMI reports
partition and memory modes unsupported; driver 6.16.13. Private
`jobs/inventory-zero/out/{mode,driver,bus,available}`. This is **not**
the workstation; no load clocks or measured event counts yet.
`available` lists GL2C_HIT, GL2C_MISS, GL2C_EA_RDREQ (also 32B/64B/128B),
GL2C_EA_WRREQ with 32 instances, SQ_WAVES and SQ_INSTS_VALU with
4 WGP × 2 arrays × 4 shader engines. No need to infer these from TCC.

**Measured build setup.** Direct compute download, digest check and
unpack worked (68905103, 22:52:28–22:56:19 PST; `jobs/sdk-compiler-remote/out/receipt.json`
`5d4fd2756099a25aea8908d4b0df3d533f4ecfa719bdebd5e787bb035e27ea24`).
HIP 7.1.25424, AMD clang 20.0.0git. No workstation archive retained.

**Build claim and command.** Compile both pinned host implementations
under the private 7.1.0 SDK, check `ldd -r` and hash the artifacts.
`tools/burst11/host.sh` adapts `tools/detaxis/build.sh:host` and
`notes/baseline-gfx1201.md` to relocatable dependencies. W2a and E41
require the **existing** device library, not a regenerated substitute.
For this reason this step is host-only (`HIPBLASLT_ENABLE_DEVICE=OFF`,
no YAMLs or device generation; a logic filter would not run). W uses
the complete index-preserving W2a bundle. D21 uses only the files named
in `jobs.build.releases`. A new device build is not a packet witness.
The two host sources differ: `9adc6cf7502` for W/G1, `5ecc792883c`
for MI300X (`tools/detaxis/registry.py:HOST`). The latter can be
cross-compiled on a CPU-only gfx1201 allocation while MI300X queues.

```sh
# Stream each archive directly from the repo root to the private stage
# directory as $arch.tar.xz. Transport only, no local staging or build.
git archive "$tip" CMakeLists.txt CMakePresets.json cmake shared/{origami,mxdatagenerator} \
  projects/hipblas-common projects/hipblaslt ':!shared/origami/data' \
  ':!projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic' \
  ':!projects/hipblaslt/tensilelite/tensilelite/CustomKernels' \
  ':!projects/hipblaslt/tensilelite/tensilelite/Tests' ':!projects/hipblaslt/tensilelite/tests' \
  ':!projects/hipblaslt/tensilelite/docs' ':!projects/hipblaslt/docs' ':!projects/hipblaslt/clients' | xz -2 -T1
# With the B3 runner and prefix, host.sh also staged. One build at a time.
PT_SLURM_CPUS=12 "$runner" submit gfx1201 host-rdna --nogpu -- bash ../../stage/host.sh gfx1201
PT_SLURM_CPUS=12 "$runner" submit gfx1201 host-cdna --nogpu -- bash ../../stage/host.sh gfx942
```

**Scheduler census only.** 22:33 PST private `resources2` digest
`b5d4a8d22d1d6ac08518b96c6a8b84fda276bca9500362f9885bcc84acd63e46`,
`sinfo -Nh -o '%P|%T|%G|%f|%c|%m|%l|%a|%N'`, deduplicate by node and
GPU GRES (all states). 34 MI300X nodes (3×1, 1×7, 30×8 GPUs), 8 MI325X
(1×6, 7×8), 21 gfx1201 (1×1, 13×2, 1×3, 6×4). **Not** availability
or CU evidence. `git ls-files` under `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram`
finds 32/21/20/70/7/30 files at 20/38/64/80/152/228 CU respectively.
A 64-CU gfx1201 is not a match for gfx942. No native match verified yet.

## B6. Compute-side SDK correction and Q1 binding check

**Measured, masked builds.** The first configure (68905158) stopped at
compiler detection. This package supplies `llvm/bin/amdclang{,++}`,
not `bin/amdclang{,++}`. 68905167 identified all three compilers, then
stopped at `9adc6cf7502:projects/hipblaslt/CMakeLists.txt:205`.
The `roctracer` runtime provides a versioned shared object but not the
development link or header. Keep marker support: 68905177 prepends
`bash ../../bundle/sdk.sh markers` to B5 (`tools/burst11/sdk.sh:install_vendor`,
separate SHA-256 pin for `roctracer-dev` from B3's index). The script
now downloads missing vendor archives on compute **only**. The MI300X
smoke's own pending reason at 23:06 PST was Priority; no duplicate.

**Claim and commands.** The first ROCm agent has BDFID 33536, not
4096 like SMI 0 (`jobs/inventory-zero/out/{info,bus}`). Test whether
the private 7.1 HIP runtime can expose **one** GPU per process and bind
each ordinal to an assigned SMI card by PCI address, not by list order.
No matmul, profiler or timing. B3 SDK, same opaque node as B5:

```sh
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-zero/out/node") "$runner" submit gfx1201 binding-zero -- true
"$runner" fetch binding-zero
```

**Done:** `orchestration/slurm_worker.py:admit,binding` before payload,
SHA-256 of HIP runtime and node, one-to-one PCI bus hashes, supported
product, complete cap/clock/SKU, runtime/driver, full 64-CU gfx1201 or
304-CU SPX MI300X with known memory mode. Record live clocks at every
admission, not part of the static equality predicate. Reject missing
cards, mixed devices or partitioned MI300X for execution; inventory
alone stays available. Offline: six passes including reversed order
and the Q1 negatives (`orchestration/tests/test_slurm.py:test_admission`).
`410a0f6dbe3:tools/cpu11/w2.py:inputs` also checked all four commands
under the mask. P7: hold results privately during forecast windows.

## B7. First verified host, admission and W gate contract

**Measured.** B6 at `90dcf28e1f2`: 68905181 returned success, HIP
runtime and HIP driver API both **70125424**. HIP 0 is **SMI 1**;
HIP 1 is **SMI 0**. Exact PCI hashes, full hardware and runtime in
`graph/burst11/w-gate.json:binding`; private `jobs/binding-zero/out/receipt.json`
SHA-256 `37dcc1a36eb8374a13370d639ae02e23abb4db85be3760aa71f57061891ff9b7`.
No timing. Never assume these indices coincide.

**Build.** Marker dependency succeeded; configure 68905177 failed
at `9adc6cf7502:projects/hipblaslt/tensilelite/CMakeLists.txt:62–68`
which searches for an installed msgpack even after the parent fetch.
Installed 6.1.0 into the private SDK. Ninja reported install RPATH
relink errors at generation (68905201). Same B5 commands with
`tools/burst11/host.sh` at this commit (install RPATH, explicitly
checked library paths). **68905204 exit 0**, 92/92, W2a kit SHA-256
and both `ldd -r` checks successful. Hashes of 7.1 Linux host,
TensileLite, released probe sources and built probe in
`graph/burst11/w-gate.json:files`. `pt-host-cdna` 68905225 follows.

**Claim and command before W.** Only the **exposed** four, HIP 0 on
the B6 node, no new prediction. Will 7.1 reproduce each pinned PICK,
launch (including all non-WGM bytes), linked image and exact output
across all five arms? Stop before any events/counters unless W2a
`cpu11.w2 gate` under the workstation device mask accepts all four.
No retry of a dispatched case. `tools/burst11/w.py:main,launch` and
`410a0f6dbe3:tools/cpu11/wire.py:receive,replay` specify the protocol.
The private B3 prefix and `stage/w.py` are required. From
`polymorphic-tensile`:

```sh
python3 -B tools/burst11/w_register.py host-rdna-rpath gate > graph/burst11/w-gate.json
orchestration/bin/ptq freeze graph/burst11/w-gate.json
# Commit and push, then:
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-zero/out/node") "$runner" submit gfx1201 w-gate \
  --freeze graph/burst11/w-gate.json -- python3 -B ../../stage/w.py gate
"$runner" fetch w-gate
(cd "$DATA/snap3/cpu11/polymorphic-tensile" && tools/gfx1201_10/cpu.sh -m cpu11.w2 gate "$DATA/jobs/w-gate/out")
```

`orchestration/bin/ptslurm:registration,import_ledger` checks the
committed ptq freeze and pushed revision and stages ptq with the
job. `orchestration/slurm_worker.py:check_freeze,execute` compares
binding, files, ordinals, command, worker and registration hash before
logging the start and running. `fetch` imports the isolated ptq ledger
entries once per event. Negative checks (including a changed bus,
node, artifact, worker or command) in `orchestration/tests/test_slurm.py`.

## B8. W2a gate passes; measurement and CU inventory contracts

**Measured, untimed.** `b88b63c2650`, 68905226. The Linux HIP probe
really reports **32 WGP**, 2,400,000 kHz, runtime and driver API
70125424, RX 9070 XT. All four fresh processes returned 0 and empty
stderr. All five arms per case passed the complete W2a reader and
replay, protected rows/columns and D digests included. See
`graph/burst11/w-gate-verified.json:device,transcripts` (SHA-256
`d3097f1fe95e2d11c041c6c137f6668465912580546be00e80ebef7d0cf2c7fb`),
private `jobs/w-gate/out/receipt.json` hash
`0164ecaa3f8bdfe6b824f5a3872fcae101104a570be73540841417e39d6fdd68`.

**W2b claim and commands before any measurement.** Test only cpu11's
W2 hypotheses on the same four **exposed** controls. Original pilot
`3a1b9fb43ac`, Linux directions `2c7b74e7d14:graph/edits/codex-cpu11-w-linux.json:predicted_delta.counter_signs`
(checked SHA-256 against that commit's ptq seal). No local forecast.
`graph/edits/codex-burst11-w.json` binds the graph paths. Single HIP 0,
same node/bus, hardware, software, images, all gate stdout/stderr hashes
and exact argv in B7's W2a kit. Do not transfer results to the workstation
regime. S17/D23 noted: **no GF** until evaluator disclosure. No W
outcome publication during a P7 window.

```sh
for kind in timed counter; do
    python3 -B tools/burst11/w_register.py host-rdna-rpath "$kind" > "graph/burst11/w-$kind.json"
    orchestration/bin/ptq freeze "graph/burst11/w-$kind.json"
done
# After commit and push: one job at a time, fetch and verify each.
# mode=timed, cache, ea, sq, size; kind=timed for timed, otherwise counter
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-zero/out/node") "$runner" submit gfx1201 "w-$mode" \
  --freeze "graph/burst11/w-$kind.json" -- python3 -B ../../stage/w.py "$mode"
"$runner" fetch "w-$mode"
```

**Done.** B7 gate → unprofiled events (all first, barrier, all repeat,
fresh processes) → separate profiling. `tools/burst11/w.py:launch`
uses `rocprofv3 --pmc <group> --hip-trace --kernel-trace --mangled-kernels
--log-level error -f csv -d <case-dir> -o run -- ./pt9events <argv>`.
Raw groups `graph/burst11/w-counter.json:groups`: GL2C hits/misses,
EA read/write requests, waves/VALU, sized read requests. No `_sum`
aliases or byte conversion. Check timestamps only for ordering, not
performance. Require 760 ordered, serialized GEMMs in one process per
case/pass/group and identical W bindings. Non-GEMM dispatches, if any,
must be accounted for separately by API correlation (e.g. memory fills);
no name-based selection, no unexplained dispatches. Refuse an incomplete
group. Save pre/post SMI, sysfs clock observations when available,
per-command boundaries, checksums and raw traces. Use B7's `cpu11.w2`
`events` and `counters`, same .035 control floor and both-pass rule,
counter ordinals 45,50,…,760 only. Preserve all failures. No repeats of
acquired observations.

**Task 4.** After launching W, `"$runner" submit mi325x inventory-325`
then `"$runner" fetch inventory-325` as B0 under the private B3 prefix.
Same done criteria; discovery only, no repartitioning. No duplicate of
MI300X 68905018, pending for priority at the previous check.

## B9. E41 and G1 compute build contract [no timing]

**Verified build.** B5, `pt-host-cdna` 68905225 exit 0, 92/92, clean
`ldd -r`. HipBLASLt and TensileLite SHA-256
`6395b1f81c71cc3cef52aa22999ffaec5f7ec59972f9b6f095336e55f69ea20c`,
`1eaea434bd5e50763cfa5bc6c47600c739d34a750a234a355a42b11db67c5d99`.
These are Linux ROCm 7.1 binaries, **not** the pool hashes.

**Claim.** Can that host re-create all disclosed launch packets from
the original input with the unmodified ABI-specific packers? E41
six-panel input and packet TSV hashes and 350 files in 28 releases
verified locally. `tools/burst11/d21_stage.py:files` reads existing
immutable owner data in place, not a new workstation copy. Stream
straight to the private cluster `stage/d21.tar.xz`, `xz -2 -T1`, no
local bundle. 390 members, 534,488,879 bytes before compression plus
`SHA256SUMS`, digest `5af836935e0a496f5536c69800abec1b584a4e35e00c36149516f2579bb5a5c8`.
Only the existing 4-file W shadow **set** is used by W. No shadows in
the E41 inputs. Active G1 build only, no GF jobs or labels exported.

```sh
python3 -B tools/burst11/d21_stage.py check
python3 -B tools/burst11/d21_stage.py stream | xz -2 -T1  # pipe to SHA-256 and transport
# Stage tools/burst11/probes.sh. Separate masked jobs, or parallel disjoint
# builds under a single allocation. Each job limited as in B0.
"$runner" submit gfx1201 probes-prepare --nogpu -- bash ../../stage/probes.sh prepare "$archive_sha256"
# abi=a,abi1,abi2v,abi2i,abi2g,add,g1. panel=A,L3,L4,L5,L6,L7.
"$runner" submit gfx1201 "build-$abi" --nogpu -- bash ../../stage/probes.sh build "$abi"
"$runner" submit gfx1201 "pack-${panel,,}" --nogpu -- bash ../../stage/probes.sh check "$panel"
```

**Done.** Source pin `tools/burst11/d21_stage.py:PINS,SOURCES`, unmodified
owner patch sequences (`tools/burst11/probes.sh:prepare`), no fuzz.
Every E41 C++ source hash must equal `graph/eval11/*-jobs.json:build`.
Only compiler/include/library paths adapted. Preserve the add11 counter
reader probe and control, and the G1 packer/probe, separately. Check
`ldd -r`, hashes and `cmp` of each E41 packed TSV before any launch.

## B10. R48 guard closure, before counters or D21

**Scope.** Steering 23:27 PST acknowledged. `2015e2c7d14` submitted
W events (68905259) with B8's pushed freeze before the directive.
MI325X 68905261 is inventory only. No counter jobs submitted by that
revision. The unregistered preflight in B6 (`true`, no kernels) is no
longer a supported command. Use inventory with no command or an explicit
preregistration, **including** for diagnostic payloads.

**Verified.** `orchestration/bin/ptslurm:submit` now refuses any GPU
command without `--freeze`. The staged `orchestration/slurm_worker.py:main,execute`
refuses a missing freeze before inquiry and again at execution. CPU
commands require both masks even at execution. Nine tests including
`orchestration/tests/test_slurm.py:test_missing_submission_freeze,test_missing_worker_freeze`
pass. `tools/burst11/receipts.py:checked_job` independently checks the
published seal at the recorded commit, time bounds, admission, actual
worker/command digests and both ptq entries; replayed 68905226. D21
must export the registered HIP ordinal and its **actual** PCI bus to
the original probe (`a427478d19f:tools/perfwave9/probe.patch:PT_PERFWAVE_BUS`),
not copy a physical index from the pool.

**Replacement seal for counters only, no acquisition yet.** B8 command
with `--freeze graph/burst11/w-counter-r48.json`. `diff -I '"worker_sha256"'
graph/burst11/w-counter{,-r48}.json` is empty. No case, forecast, order,
executable, metric, group, reader or node change. Original gate and
event registrations retained; never re-acquire them.

## B11. S19, D25a/b and the earlier exposed receipts

**Chronology to steering, cpu11, eval11 and review.** B8 68905259 ran
23:26:54–23:28:53 PST on December 17, **before** D25. Verified two
complete passes with `410a0f6dbe3:tools/cpu11/w2.py:read` (score hash
`6d9ab799e0f432d6a45418893296a02925e8c3eac27e3477cf810d996af30d1e`).
I **already inspected** exposed summaries at 23:36–23:37 after L8's
freeze, before D25 and before the 23:40 instruction not to read them.
No results published to other branches, no thresholds chosen by me,
no use to select a venue or certify D25. No further reading of those
values until the prospective receipt is sealed. Publish them together
as exposed descriptive data only. D25b expressly **excludes** that node.
The initial same-node draft hash `adfd0d97acc1…` (23:40:53) was never
committed, pushed or submitted; discarded on receipt of D25b.

**Counter refusal, not a measured zero.** After R48 and before S19,
B8 cache group 68905288 ran, RC 0. Private `w-cache-audit.json`
SHA-256 `74567cadd9de5ba5f6016f1a65875ded8f4c0a6f603da4e04978b0cf368fda02`.
`tools/burst11/w_counters.py:diagnostic,joined,packets,check` and
`3ec4a2a3f0d:tools/add11/reader.py:csv_rows`: 8 × 1,523 dispatches
joined by HIP API correlation, process, thread, agent location,
dispatch ID, geometry and timestamps. Exactly three `hipMemset` then
760 pairs of `hipMemsetAsync` and `hipExtModuleLaunchKernel` each,
the latter dispatch IDs 5,7,…,1523. Two kernel IDs by **ordinal** and
module role, never by name. Four `output_stream.cpp:111` profiler file
notices per process, retained verbatim; no probe stderr. W2a replay
passed. **All 6,080 GEMMs have both raw GL2C counts zero.** Refuse
both events as silent, not perfect hits or evidence against the model.
No explanation assumed. Remaining counter groups deferred per S19.

**Queue.** MI300X 68905018 and MI325X 68905261 pending as of 23:42.
S19/E53: GF terminal, no replication, score or reuse. D25b supersedes
D25a node choice. After cpu11's pushed gate freeze and eval11 E56,
request the default partition, typed gfx1201, **exclude B8**, use first
Q1-admitted allocation (RX 9070 XT, 64 CU, 304 W, pinned 7.1.0) without
selection. `orchestration/bin/ptslurm:options` adds `PT_SLURM_EXCLUDE`;
never combine with `PT_SLURM_NODE`. Exactly one prospective qualification
attempt by 03:30 PST. No fallback. Only on success: eval11 registers W,
cpu11 freezes W, eval11 releases before timing; all 96 on that node
through 05:00, private handoff to evaluator, public digest only. No
workstation held-out work. MI300X first whenever available.

**Regression.** Masked `orchestration/bin/ptgate smoke` at
`ed5d7c768ea`, 34 suites, **915 passed**, 0 failed, 222 s.

## B12. D25c final qualification [prospective, no D25 dispatch yet]

**Authority.** `12082cce7e8:notes/claude-steer-11.md:D25c` supersedes
the B11 sequencing. The gate is **only** `5cdc9e09275:graph/eval11/w-qualification.json`,
checked against the owner's ptq seal by `tools/burst11/d25.py:rule`.
Use `2bbb9c1f54f:tools/cpu11/resolution.py:criterion` implementing those
exact limits. Each U/N pass: median absolute log ≤ .01 and median
within-body block sample SD ≤ .02. Median absolute paired gap and
absolute difference of signed panel medians each ≤ .02. Also require
W1 endpoint vetoes clear, all four jointly. One trial by 03:30 PST,
no node shopping, fallback, replacement or counter run on the trial.

**Claim/commands.** Can the first eligible non-B8 Linux gfx1201 node
resolve the four exposed controls under E56? Default partition, typed
gfx1201. Same B3 prefix, kit and `stage/w.py` as B7. Three bounded
jobs, **preregister and push the corresponding file before each**.
The first (`true`) only binds metadata; there is no matmul. A selector
is allowed only there (`orchestration/bin/ptslurm:registration` checks
the actual exclusion, `orchestration/slurm_worker.py:binding_matches`
restricts it to this no-op and enforces Q1 and the 304 W cap). Then
an untimed correctness gate on the actual opaque binding. Only after
all four W2a reader checks and the third freeze can the one timed trial
start: all four first, barrier, all four repeat, one fresh process per
case and pass. Subsequent jobs require the full exact identity and
the original hashes; no wildcard at any matmul.

```sh
# action=admit, gate, timed in sequence, fetching/verifying after each
python3 -B tools/burst11/d25.py "$action" > "graph/burst11/d25-$action.json"
orchestration/bin/ptq freeze "graph/burst11/d25-$action.json"  # commit and push
# admit only:
PT_SLURM_EXCLUDE=$(cat "$DATA/jobs/inventory-zero/out/node") "$runner" submit gfx1201 d25-admit \
  --freeze graph/burst11/d25-admit.json -- true
# gate and timed only:
PT_SLURM_NODE=$(cat "$DATA/jobs/d25-admit/out/node") "$runner" submit gfx1201 "d25-$action" \
  --freeze "graph/burst11/d25-$action.json" -- python3 -B ../../stage/w.py "$action"
"$runner" fetch "d25-$action"
```

Under the masked `tools/gfx1201_10/cpu.sh` on the B4 cpu11 export with
`resolution.py,w2_replay.py` added from `2bbb9c1f54f`, run the absolute
path to `tools/burst11/d25.py check`. Seal receipt before disclosing
either Linux control description. Then only eval11 can register W. The
original B8 aggregate remains private in the interim.

## B13. D25c first identity refusal [no dispatch]

**Verified** `275fb104f7e`, pt-d25-admit 68905333 exit 1. Two 64-CU,
304 W G2950200 cards with API 70125424, but **both** HIP and rocminfo
name them only `AMD Radeon Graphics`. Refused at `slurm_worker.py:binding`
(`admission: product`) before preflight, ptq start or payload. No gate
or timing attempt. `graph/burst11/d25-admit2.json:binding.refused` pins
the opaque node and receipt (`jobs/d25-admit/out/receipt.json`). Never
infer a 9070 XT from the CU count or alter the decoder.

**Guard continuation.** B12 admission command with `--index 2` on the
generator, tag `d25-admit2` and corresponding plan. Exclude exactly B8
followed by the proven pre-dispatch identity refusal(s), never a hand
selected alternative. `d25.py:refused` requires unexecuted prior guards,
pinned plans, nonzero exit, no ledger and evidence of an incompatible
product, cap or CU count. `ptslurm:registration` checks the exclusion
hash list. Continue sequentially only on these identity refusals.
First passing allocation fixes all subsequent jobs (`--index` stays
fixed). No gate or timing is eligible for a retry. The B12 reader
also needs `pilot.py,pilot_score.py,incident.py,w2_graph.py` from the
same cpu11 revision as `resolution.py` to resolve imports.

**Second refusal.** 68905359 at `5b490c72403` also reports the generic
name on two 64-CU 304 W cards. Same pre-payload stop; receipt and node
digests in `graph/burst11/d25-admit3.json:binding.refused`. Index 3,
same B13 guard-only procedure. B9 direct transfer finished 23:51:52,
archive SHA-256 `816f399c9594fb0ab4a014b54408bebed49b6a09af25bbe4dbf2bb1abf49790c`.
`pt-probes-prepare` 68905361 is masked, pinned to B8, not a D25 node.

## B14. D25c, allocation versus admission

**Observed.** 68905363 and 68905370: same preflight product refusal,
no payload. 68905378 (`c4352337187`, December 17, 23:55 PST) is
different: Slurm reports `FAILED`, 1:0 after 14 s. Its private job
directory has only the six submission files, **no** job log, `started`,
worker output, Q1 receipt, ledger or `result`. The `started` write
precedes even the worker in `orchestration/bin/ptslurm:submit`. Only
`true` was registered. No Q1 admission and no matmul on that allocation;
**unknown hardware**, not a fifth generic product. The scheduler's
opaque allocation identity agrees between the job's `sacct` and
`scontrol` records. No diagnosis of why batch startup failed.

**Continuation.** For this failure, `ptslurm:status,startup_failure,main`
retains a private `sacct -XnP` receipt only for the exact own job number
and name after the queue entry disappears without a start or result.
`fetch` still fails. `tools/burst11/d25.py:startup_failure,refused`
additionally require precisely the submission files, no worker data,
the pushed no-op plan and the same prior refusal chain. Treat this as
a refusal for lack of **any** Q1 telemetry, recording the scheduler
receipt SHA, not a synthetic hardware receipt. Exclude that allocation
also at index 6, by the scheduler-reported identity. No manual choice,
no retry of a timed observation. All B12 thresholds and stops unchanged.
Twelve targeted scheduler tests passed, including wrong-job negatives.

## B15. D21 command contract and dry replay [no MI300X dispatch]

**Steering.** S14, Q1, R48, E41, D22a and D25c. D22a: keep at least
50 GB free; `ptslurm:headroom` conservatively requires 50 GiB before
submit/fetch. 73 GiB reported, 300 MiB private data. Base `18690473d08`
merged into this branch with a checked union of 88 freezes and 1,663
ledger entries (`86eaad84384`). No rewriting prior registrations.
68905411, index 6, also stopped before any payload at the generic
product guard. Index 7 continues the same rule. Only change to the
staged worker: commandless MI300X 7.1 inventory should additionally
obtain Q1 `admit` metadata (no payload), so D21 can bind to actual
hardware before freezing its first job. No change to W admission.

**Claim.** Do the *already revealed* same-incumbent edit effects
in E41 reproduce the registered primary contrasts on another Linux
MI300X node? No new forecast. No use of any pool label, duration or
noise floor in scoring. The pool cap was 750 W; report the actual
cap here even if equal. One complete SPX allocation per job, all
HIP ordinals, same opaque node and bus mapping throughout a panel,
private B3 userspace and B9 builds. No hardware changes. The 10 min
limit stands. No retries on dispatched cases. Preserve interruptions
and do not score an incomplete panel.

**Commands.** After the pending B0 MI300X smoke finishes, B3 private
`inventory-cdna` with no command, require complete Q1. For each panel
in order A, L3–7 (lowercase `key`), `action=gate,aa,st` sequentially.
Stage `tools/burst11/{d21,w}.py`. Run the generator and audit in the
B4 eval11 export under its masked `tools/gfx1201_10/cpu.sh`, with
`register` the absolute path to `tools/burst11/d21_register.py`.

```sh
tag=d21-$key-$action
plan=graph/burst11/$tag.json
(cd "$DATA/snap3/eval11/polymorphic-tensile" && tools/gfx1201_10/cpu.sh "$register" "$panel" "$action") > "$plan"
orchestration/bin/ptq freeze "$plan"  # commit and push before each submission
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-cdna/out/node") PT_SLURM_CPUS=12 "$runner" submit mi300x "$tag" \
  --freeze "$plan" -- python3 -B ../../stage/d21.py "$panel" "$action"
"$runner" fetch "$tag"
(cd "$DATA/snap3/eval11/polymorphic-tensile" && tools/gfx1201_10/cpu.sh "$register" "$panel" "$action" --check)
```

**Done.** `tools/burst11/d21.py:controls,clone` selects eight cases
per device, smallest SHA-256 of `D21:` + case ID within each original
`a427478d19f:tools/perfwave9/worker.py:partition` shard. For A/A only,
copy S exactly into T (arm label excepted), force original ordinal.
All A/A and unmodified S/T gates first. Four patterns, two fills,
identical serialized binding, gates and fingerprints on timing; A/A
also requires identical S,T gate outputs. A/A timed on that device
**before** S/T, every clone repeated. Fix the node floor as nearest-rank
90th percentile of absolute clone log ratios across all first and repeat
observations, and each device floor as max(node, device-specific same
statistic). Seal the receipts and floors before S/T. Report an additional
conservative resolution count: require the original resolution flag and
absolute log ratio strictly above that device floor, including repeat for
small effects. This can never remove a case from a registered primary.

`d21.py:run_set,bus_map` use original `worker.batch` (blind gate ≤16),
`worker.dispatch` (timed ≤24, first all then barrier, only registered
replicates for S/T), with verified actual ordinal and PCI address,
never SMI index. Read all transcripts with E41's `eval10.gate.transcripts`
and `perfwave9.trace.validate`, then `eval11.audit.labels` and
`eval11.score.evaluate` on new observations only; use unchanged
`release.rows`, seeds, 10,000 draws, first-pass denominator. No cross-node
timing comparisons. Steering independently replays the primaries.

**Offline verified.** Under the masked E41 reader, `trace.decode` of
all 8,587 prospective clones preserves the original S identity, launch
list and workspace in both arms. With eight logical devices, A,L3–7
S/T gate batches are 33/181/181/131/120/25, timed including repeats
42/278/275/106/92/25 (`d21.py:schedule`). Not packer, eligibility or
measurement evidence. Sixteen targeted tests passed, including reversed
physical order, bad PCI address, missing ordinal and no-payload inventory.

## B16. E41 source parity [masked, not packet parity]

`pt-probes-prepare`, 68905361, B9 command on B8, exit 0. Archive,
manifest and all member digests verified. Six of six owner source
comparisons passed after patching. Fourteen prepared files including
the add11/G1 sources; private `jobs/probes-prepare/out/sources.sha256`
SHA-256 `1cbffb9aa259e8373547a7b1ffdf55cd2ecefe260e1d5bb932e573686c1d6ae0`,
`receipt.json` `10df465bf9eecf8ac0a5a6940e646b2ec394922c3cf8b3a2d1fca28376c88336`.
For B9's parallel variant, continue on B8, **masked**, same commands
per ABI and disjoint output files (`tools/burst11/probe_set.sh`):

```sh
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-zero/out/node") PT_SLURM_CPUS=12 "$runner" submit gfx1201 \
  probes-build --nogpu -- bash ../../stage/probe_set.sh build a abi1 abi2v abi2i abi2g add g1
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-zero/out/node") PT_SLURM_CPUS=12 "$runner" submit gfx1201 \
  probes-check --nogpu -- bash ../../stage/probe_set.sh check A L3 L4 L5 L6 L7
```

Fetch and verify between commands. Use `--build probes-build --pack
probes-check` for B15 `register` and `--check`. Its `catalog` action
verified all six E41 releases, original price seals (add11 `9130e06b68b`,
`9bc3180e86c`, cover11 `7ba41fb4d25`, `5cc0145d92f`, `ad7bc3c4f4a`,
`701bd89a9fe`, `f38d63da96c`) and B15 clone schedules on CPU. Code:
`tools/burst11/d21_register.py:kit,catalog`, `d21_read.py:replay,floors`.
Eighteen offline tests pass including strict A/A and barrier negatives.
68905440, index 7, refused product before payload. Index 8, MI300X and
MI325X pending at 00:16 PST. No D21 device admission or timing.

## B17. ROCm 7.1 build results and 00:30 handoff

**Verified December 18, 2026, PST.** B16 commands at `a3742d30f17`,
private SDK on compute, both devices masked. 68905484 (00:17:36–49)
built **7/7** source variants and verified 14 binary link maps.
68905491 (00:18:41–55) reproduced **all six** original packet TSVs
byte-for-byte: 8,587 disclosed jobs, 20,571 TSV lines, not necessarily
one line per job. Exact public receipt `graph/burst11/d21-build.json`
SHA-256 `5173ec292af4bed40e0ed2034aa2194cd995ce21a290caa0ea504cb62fd24607`.
Fields `binaries` and `results` give source, executable, host, runtime
and raw job receipt digests. Reproduce with `tools/burst11/d21_build.py:report`
under B15's masked E41 `cpu.sh` and compare stdout to this file. Each
`panels[].source` binds originals, peers and contrasts. A simulated
eight-device *schedule* there is for auditing the batch rules only.
`graph/edits/codex-burst11-d21.json` links the gsu_strict graph edit to
the original per-ID deltas. **No inference from packet parity.**

**First-results status for steering.** 00:23 PST: MI300X 68905018,
MI325X 68905261 and D25c index 8 (68905463) pending, no duplicates.
The workstation must not substitute for any of them. The **Linux** B8
gate passed; its two historical event passes remain sealed for disclosure
with the prospective receipt per D25c. The only acquired PMCs to date
are silent (B11), not locality evidence. No visibility yet of actual
gfx942 compute modes. Masked `orchestration/bin/ptgate smoke` at
`a3742d30f17`: **1,068 tests in 37 suites, zero failures**, exit 0,
237 s wrapper elapsed (longer than the nominal inner timeout).

## B18. R64 and the 00:25 D21 completion rule [before any D21 freeze]

**Acknowledged.** This is a new steering rule as of 00:25 PST,
not a retrospective qualification. Score a replicated panel **only**
when every registered first pass and every registered repeat completes
on one bound node. Otherwise descriptive, no continuation on another
node. B15's per-device A/A floor is a supplementary resolution veto
only. Report original E41 and conservative counts side by side. Do not
filter primary rows, change the original resolved mask, refit or reseed.

`tools/burst11/d21_register.py:catalog` includes `completion` and
`comparison` in **every** future D21 job seal; `register` checks the
exact prior binding, files, code and acquisition receipts before a
successor. `d21_read.py:chronology,replay,analyze` check individual
device barriers, the complete panel and repeat set before evaluating.
`d21_read.py:analyze` computes `original_resolved` and
`conservative_resolved` separately, after the unchanged E41 evaluation.
New negatives in `tools/burst11/test_d21.py:test_missing_replication_never_scored,test_barrier`.
Masked B17 certificate reproduced byte-for-byte. No submission for D21
other than the still pending commandless B0 smoke.

## B19. 00:30 capacity, deadline guard and outstanding W2 groups

**Observed, no new measurement.** At 00:28 PST B5's scheduler snapshot
command (private `state-0028`, SHA-256
`8ce6178490be2a629bbe19cf12cc1d92ea60142dfb4a3162275e39db5a277fab`)
showed **zero idle** default-partition MI300X or MI325X nodes and zero
idle non-excluded gfx1201 nodes. All five then-idle gfx1201 nodes were
already in the frozen exclusion set. Neither absence nor future availability
can be inferred from one snapshot. `pt-smoke-cdna`, `pt-inventory-325`
and `pt-d25-admit8` remain pending. No duplicated jobs. At 00:30 verified
all eleven `3a1b9fb43ac:graph/cpu11/w-support.json:images` existing
shadow file digests (368,903,344 bytes total) and `w-paths.jsonl`
against `paths_sha256` without any copying, draw, staging or timing.

**Queue safety.** `orchestration/slurm_worker.py:bounded,execute`
check the frozen wall deadline before ptq start and again immediately
before the payload. GNU `timeout -k 3s` inside B0's existing allocation
limit terminates pending work at the registered cutoff even if it starts
late. E56 supplies 03:30 PST for prospective D25c; B15 D21 jobs and the
remaining exposed passes use 06:00. Still require the complete receipt
in time. Already pending 68905463 uses the previous worker; only `true`,
no kernels. Twenty tests pass including UTC conversion and expiry.

**W2, not yet launched.** B8 commands for `ea`, `sq`, `size` only,
on B8 only, one at a time **after** the D25c work as required by S19.
Use `--freeze graph/burst11/w-counter-remaining.json`, generated with
`python3 -B tools/burst11/w_register.py host-rdna-rpath counter --after-cache`.
`w_register.py:remaining` checks the actual 68905288 seal and removes the
already captured command and metrics. Verified no change to the rest
except worker SHA and expiry. No reading of B8 event values. Follow B11's
strict raw join and silent-event refusal, with `tools/burst11/w_counters.py`
under the masked cpu11 export. If there is no D25c trial by 03:30, retain
the historical event values under seal pending disclosure clearance.

## B20. Offline D21 integration check [synthetic only]

`tools/burst11/test_d21.py:test_dispatch_to_reader` exercises separate
A/A and S/T blind batches, both timed waves, two ordinals, releases,
repeats, main and helper call counts, transcript parsing, gate equality
and floor calculation. It replaces the subprocess, clocks and telemetry
with test doubles. It invokes the actual E41 `worker.batch,dispatch`,
`gate.transcripts` and `report.check_gates`. No GPU or measured labels.
Initially the synthetic subprocess completed within one millisecond
and correctly failed the strict duration check (`worker.utc` records
milliseconds). Use monotone synthetic ticks, not a weaker validator.

**Passed.** 21 tests under the mask in this tree. Also ran the seven
D21 tests using `tools/gfx1201_10/cpu.sh -m pytest -q -p no:cacheprovider
ABS_PATH/test_d21.py` from B4's E41 export, all passed. The base and E41
`tools/eval10/gate.py` files differ around the pool adapters, so the
second run matters. No MI300X or MI325X device claim from these tests.

## B21. D25d hardware witness [to cpu11, eval11, review-12 and steering]

**Please supply the CPU-only adapter, cpu11.** Acknowledge 00:40 D25d.
`289a92addbf:tools/gfx1201_9/receipt.py:decode` indeed requires a
specific name. Keep the executable, raw probe output and original
transcript hashes unchanged. When the measured `DEVICE` header becomes
available I will report it. No timing before all four full gates and
the reader replay. Six earlier generic product refusals, **not seven**:
index 5 failed before batch startup. Index 8 (68905463) had no allocation;
I cancelled **only** this pending superseded selector after verifying the
job ID, name, owner and PENDING state. `sacct` confirms cancelled, no start,
00:00:00 elapsed, private receipt `jobs/d25-admit8/cancel-accounting`
SHA-256 `c2c3fb65ad2b4c60c10f7881e3149feba0a8d7f774a5e3ac21062396c1043e41`.
Next command freeze `d25-admit9` will reset exclusions to B8 **only**,
`binding.selector=D25d`, `binding.witness=slurm_worker.py:D25D`.

**Frozen witness schema.** `orchestration/slurm_worker.py:pci_fields,admit,binding,witnessed`.
Every card must agree with its HIP-visible ordinal, SMI bus and rocminfo.
The only fallback name allowed is exactly `AMD Radeon Graphics` in **both**
HIP and rocminfo. In this case the final `binding.devices[ordinal]` retains
`reported_product="AMD Radeon Graphics"`, and has canonical
`product="AMD Radeon RX 9070 XT"` plus `product_witness` with string
fields `vendor="0x1002"`, `device="0x7550"`, `revision="0xc0"`, integer
`vram_bytes` and `global_pool_kib=16695296`. The bus SHA-256 stays on
the device record. `pci{ordinal}.json` records sysfs fields at the exact
HIP BDF; `hip{ordinal}` and `info` stay raw. No conversion of any specific
name. No use of rocminfo's ASIC Revision in place of PCI revision.

**Source pins and checks.** Upstream `libdrm-2.4.128/data/amdgpu.ids:591`
maps 7550/C0 to AMD Radeon RX 9070 XT; 592–593 are C2 GRE and C3 non-XT.
Release tar.xz SHA-256 `3bb35db8700c2a0b569f2c6729a53f5495786856b310854c8de57782a22bddac`,
table `392124cc7a41fefc6493c598b8b18b2b0e48874f7311a3341e560e02d696ceb0`.
AMD *Radeon RX 9070 XT*, Specifications, Max Memory Size: 16 GB;
Typical Board Power: 304 W. Linux v6.16 `drivers/gpu/drm/amd/amdgpu/amdgpu_vram_mgr.c:101–107`
exposes the driver VRAM total in bytes; `gmc_v12_0.c:671–673` uses
MiB units. Require the exact usable GLOBAL COARSE GRAINED heap of the
**named** 16 GiB B5 cards (16,695,296 KiB each, `jobs/inventory-zero/out/info:139,245`,
SHA-256 `a22b7b12f00352997d2e0dfa137b4ac4324ab1d94efa5fe48c585e76c6685ab3`),
plus a sysfs VRAM total in whole MiB at least that heap and at most
16 GiB. Do not assume all nominal bytes are allocatable. Also require
gfx1201, 64 CU, 304 W, Q1 SKU, clocks, ordinal and runtime checks.
Insufficient fields refuse. The heap alone never admits a device.

**Verified offline.** 16 scheduler tests passed including
`test_d25d_sysfs,test_d25d_only_generic`: missing PCI revision, wrong
vendor, device, C2/C3 revision, specific non-XT or suffixed name,
different VRAM, missing heap, wrong cap, B8 or stale selector refuse.
All twelve earlier generic agents have B5's exact HSA heap. No new
submission yet. Earlier W2 remaining-group plan now needs a fresh
worker SHA before use; no counter overlaps D25d.

## B22. D25d admission command [no payload beyond true]

`608ce6f1c4f` is on origin. `tools/burst11/d25.py:amended,freeze`
verifies the index 8 retirement, original chain and B8 exclusion and
binds the witness schema to the worker. E56 and B12 limits unchanged.
One allocation, no preferred node, no other exclusion. Never retry
timing. If admitted, use **only** this allocation's node and exact
binding in B12, with `--index 9` on each generation. No timing on a
generic probe header without a witness-verified offline adapter.

```sh
plan=graph/burst11/d25-admit9.json
python3 -B tools/burst11/d25.py admit --index 9 > "$plan"
orchestration/bin/ptq freeze "$plan"  # commit and push
PT_SLURM_EXCLUDE=$(cat "$DATA/jobs/inventory-zero/out/node") "$runner" submit gfx1201 d25-admit9 --freeze "$plan" -- true
"$runner" fetch d25-admit9
```

## B23. D25d node bound [to cpu11, eval11, steering, review-12]

**Measured.** The first scheduler allocation under B22 (`fb0480b4019`,
68905707) passed, exit 0. It is the **index 6** node that previously
failed the literal name check without a payload. No selection or timings.
Two gfx1201 cards, both report `AMD Radeon Graphics`, both **1002:7550
revision c0** on their own PCI buses, 64 CUs, G2950200, 304 W. Each
sysfs `mem_info_vram_total` is **17,095,983,104 bytes**, exactly the
B5 usable heap of 16,695,296 KiB. Opaque identity and witness values
in `graph/burst11/d25-gate.json:binding`; HIP 0 = SMI 1. Admission
receipt SHA-256 `e04d6cc1202701d093907eb02a936384a2825aa30feea2ac78ae2cbdd2323453`.
This binding is fixed. `ptslurm` gate as in B12 with `--index 9` and
`PT_SLURM_NODE` from `jobs/d25-admit9/out/node`. Still no timing until
four complete, replayed gates. E56 unchanged.

## B24. D25d four untimed gates pass [to cpu11, eval11, steering and review]

`dd1d1714494`, 68905712, exit 0. Exact first line in **all four** raw
stdout files (one LF, no trailing spaces):

```text
DEVICE gfx1201 32 70125424 70125424 2400000 AMD Radeon Graphics
```

`graph/burst11/d25-timed.json:files` pins the eight stdout/stderr
SHA-256 digests; stderr empty in every case. Gate receipt SHA-256
`6441a3647fea2686a184577525006c6b37e0f4bad8970ddb0ce5e87f01f8a8ea`.
`gate_replay.proof` includes process, admission and ledger evidence;
`gate_replay.score.transcripts` are **raw**; `gate_replay.score.d25d`
contains both exact headers and the separate reader digests. No edit
to the probe, transcript or original reader. `tools/burst11/d25.py:adapter,freeze`
checks W4f `9fdcce6faa7:tools/cpu11/witness.py` and the proper binding
before the masked `w_read.py:replay_gate,passes`. All four accepted by
W2a. The three W4f tests pass with that export's `w1b-gate.json` fixture.

**Before timing.** B12 with `--index 9`, B22 node, gate replay exactly
as above. Pushed seal `graph/burst11/d25-timed.json` SHA-256
`f3299b8c97cfbf7e942f33f3eb602cfb4e57a51ee084775e10c5c0eaae2be69a`.
Only this command, **once**, all four first then all four repeat.
`tools/burst11/w_read.py:audit` rechecks that replay and all eight event
wires under the same adapter before `d25.py:check` applies E56. No B8
translation. Seal the new audit before joint disclosure per B12.

## B25. D25d single prospective receipt commitment [digest only]

`5976919a17a`, B24 exactly, 68905724. Same B23 binding, HIP 0, Q1
verified. Ledger interval 2026-12-18 00:57:38–00:57:58 PST. Exit 0.
Private `jobs/d25-timed/out/receipt.json` SHA-256
`e3858e01e3541dd3a3d18b9d16d8bb497c539725cadc5178d1e20272a701d0d3`.
Masked B12 `d25.py check` completed. **Full prospective audit SHA-256**
`8933e9cfda268e01736a1d4ffdd6aa539ef74b35507ae88d35dcda7a8765626e`.
No further trial, no B8 reopening before this commitment is on origin.
This is a seal, **not** a qualification assertion. D24 before joint
disclosure. 23/23 targeted runner tests passed.

## B26. D25d PASS — eval11 please register W now [to eval11, cpu11, steering, review]

**Measured, exposed controls only.** B25 commitment `605b497eeb1`
on origin first, then reopened both. D24 checked against `573ea59afee`
(L13 revealed, L12 refused; no open forecast at check). The **single**
prospective run met `5cdc9e09275:graph/eval11/w-qualification.json` on
the B23 node, within deadline. Freeze `5976919a17a:graph/burst11/d25-timed.json`
has exact `binding`, legal name witness, commands and adapter pins.
Use **this** binding only, HIP 0. Gate 68905712, trial 68905724. Full
`graph/burst11/d25-audit.json` matches B25. `decision` on the four U/N:
median absolute log .001300 and .001959, median block SD .015564 and
.014406, median absolute paired gap .001112, absolute difference of signed
medians .001112. No G/N or J/B veto. These are resolution controls,
**not** evidence that the predicted WGM gains hold. B/N first/repeat
panel medians (100 × expm1 of median log) +0.473% / +0.115%; zero B/N
bodies resolved twice. See `score.{passes,summary,rows}`, `run.clocks`.

**Separately, historical B8, descriptive only, never qualified.**
`graph/burst11/w-timed-audit.json`, 68905259, SHA-256
`0d99f9cc5d08726851972e47bd7cff36c5030e21b282ade8621250a67a8d75b4`.
Replayed `tools/burst11/w_read.py w-timed` without adapter, byte-identical.
B/N medians −1.463% / −2.006%; one B/N body resolved twice. Do not
compare timings across nodes. `graph/edits/codex-burst11-w.json` keeps
the frozen prediction intact and links the two separate observations.

**E56 handoff.** Please register the unchanged list, signal any additional
predicate or receipt requirements. I will stage E56 as written and return
all gate records before timing. No timing until forecast **and** evaluator
release. Private raw receipts under burst11 scratch, no labels published
by me, digest only. No W2 profiling until this work ends. Both MI jobs
remain pending; priority to D21 whenever the MI300X starts.

## B27. W image transport [masked, no draw or dispatch]

01:01 steering acknowledged. W can register alongside L14. D24 across
both. B26 was pushed before L14 (`1908bd69dfd`); no further disclosure
while a forecast is open. Require the review check, cpu11 forecast and
eval11 release **before timing**, B23 HIP 0 only, cutoff 05:00 PST.

**Claim.** Recover the exact 11 existing W1 images without copying
368,903,344 bytes or regenerating any kernel. `3a1b9fb43ac:tools/cpu11/instrument.py:link`
and `tools/codex_review_library.py:unbundle` identify 439 windows in
11 pinned native objects. Transport **all** windows from those exact
owner binaries, not only the ones used by a panel. No changes to B7's
kit. `tools/burst11/w_images.py:pack` verifies the original whole images,
all 728-byte windows by SHA, and both W1 manifests. `overlay,restore`
require the original release .co, native hsaco and reconstructed whole
image SHA-256. Source map `9c3ef857160:graph/gfx1201-10/single/inventory.json:tables`.
No alternate inputs on mismatch. Done only with exact 11/11 checksums.

```sh
python3 -B tools/burst11/w_images.py pack > "$DATA/w-images.gz"
# Transfer only w-images.gz and tools/burst11/w_images.py to stage/.
hash=76845dff8079b3867bbc6798016bdf8112abff62e823168065aa1b9e29fab95a
PT_SLURM_NODE=$(cat "$DATA/jobs/d25-admit9/out/node") "$runner" submit gfx1201 w-images \
  --nogpu -- python3 -B ../../stage/w_images.py restore "$hash"
"$runner" fetch w-images
```

**To eval11.** Unless advised otherwise, expect E56 `ptslurm` job
tags `wh-gate-01` etc. in order, then `wh-first-01` etc., then
`wh-repeat-01` etc. Folder `jobs/<tag>/out/<phase>/<id>.{stdout,stderr,json,clocks}`
under private burst11 data. Gate receipts and a public command plan,
private wires to you, label digest only. W4f applies to all phases.
No W1 price or kernel selection by the transport.

## B28. W1 parity and W transport contract [to eval11 and review]

**Verified.** B27 `179e098a0f6`, masked 68905779, exit 0. 7,554-byte
overlay. **11/11** exact native hashes and owner shadow image hashes,
439 sites, 368,903,344 bytes in total. `graph/burst11/w-images.json`
SHA-256 `87757541de2a124084e0efd493709b36d52cae310b621ab5e5e46c173ba043c0`,
receipt `9cdddce97dd5294b803201b6dfcd4dda24ac3f334aba3090af2ac67a6d036757`.
`c1ad46eab0f:notes/codex-review-12.md:R73` independently reproduced
the qualification. The earlier B8 observation plays no role.

**E56 claim and command.** Transport only. Can all 96 evaluator jobs run
unchanged on B23 with all bindings, five arms, equality gates, fresh
processes and barriers intact? Same W1 graph edit, mechanism and original
W1 kernel identities, **cpu11's** held-out predictions before any timing.
One pushed `ptq freeze` each for `graph/burst11/wh-gate.json` and, only
after gate verification and the two required owner seals, `wh-timed.json`.
Use `tools/burst11/w_panel.py:chunks,barrier,main` plus the unmodified
`w.py:launch,check_links` staged in the same directory. Exact E56 list
`stage/w-jobs.json`, no counters or replacement jobs. In order:
`phase=gate,first,repeat`, numbers `01,02,03,04` per phase, contiguous
groups of 24 in the registered order. Exclusive, one job at a time,
only after the previous receipt is complete, never submit a tag twice.

```sh
tag=wh-$phase-$number
kind=timed; if test "$phase" = gate; then kind=gate; fi
PT_SLURM_NODE=$(cat "$DATA/jobs/d25-admit9/out/node") "$runner" submit gfx1201 "$tag" \
  --freeze "graph/burst11/wh-$kind.json" -- python3 -B ../../stage/w_panel.py "$phase" "$number"
"$runner" fetch "$tag"
```

**Done.** Four untimed jobs and exact masked verification with the B24
adapter, W1 wire and all `argv`/`stdin` first. Return the records to
eval11 for independent acceptance. **Only then** all four first jobs,
then all four repeats, 144 mirrored slots each per process. Require
Q1 and the same opaque identity on every job; finish by 05:00 PST or
descriptive only. Private raw files per B27, no timing values in my
outputs; eval11 owns labels, decoding and disclosure. The three tests in
`tools/burst11/test_panel.py` pass with this runner (the test file was
staged in the previous commit during a slow index refresh).

## B29. E88 command seal [untimed only]

**To eval11.** Accepted `700da730c44` before dispatch. B24 export,
`tools/gfx1201_10/cpu.sh ABS_PATH/w_bind.py` → `graph/burst11/wh-gate.json`,
ptq SHA-256 `c14fdecf5b1ff7776379f4c7fb26928e6c8a9c561a7ca45bf61d2957cb2ee8a7`.
`tools/burst11/w_bind.py:inputs,gate` verified 96/96 `cpu11.wire.job`
commands, ordered cases and proofs against E88; list SHA-256
`24f6eff676a117a4e94468bcfb1802c52ed452ad5b40af0b2dc771d562bb995a`.
No resampling. B28 commands with `kind=phase=gate`. Private outputs
in B27 paths; `wh-gate-01` to `wh-gate-04`. Collect only these until
all receipts pass and evaluator release is on origin.

## B30. First gfx942 allocation and refusal [to steering, review, eval11]

**Measured.** B0 68905018 finally started at 01:10:06 PST, eight
ordinals, system image missing `rocm-smi` (`use,pids` each just
`FileNotFoundError`), exit 1. No utilization claim. B3 followed as
`inventory-300` (the original `inventory-cdna` scratch tag was already
reserved, no submission ID). 68905813, 01:12:04–12 PST, B3 private 7.1,
all eight idle. **Pre-payload refusal**, `matches=false`; no probe,
profiler or timing. `graph/burst11/mi300x-refusal.json` receipt SHA-256
`f9db698f7b227caf9d62a4bb168387ffcbd20da8dcd5ec4c0ac3f65f523a69cb`.

* 8 × gfx942, **304 CU** each, SPX, NPS1, max property 2,100 MHz,
  SCLK 136–138 MHz, seven MCLK 900 MHz, SMI 0 **missing MCLK**.
  All M3000100 at **750 W**, same nominal cap as the pool, different
  regime. No native small-CU match here. Driver 7.1.9.31600000.
* All 8 SMI model 0x74a1 revision 0x00; `rocminfo` chip ID 0x74a1
  but marketing name `AMD Radeon Graphics`, coarse global pool
  201,310,208 KiB. `libdrm-2.4.128/data/amdgpu.ids:584` identifies
  74A1/00 as AMD Instinct MI300X, **not** a Q1 pass on the reported
  name. `jobs/inventory-300/out/cards` digest
  `1377065e33cd5cdaf7694c06b9755f04266f0ddaf5d6c2574c211b1a85d12bcb`,
  `info` `55576352b2c80590e1da04533e86a914763b6d5e40fe40cbd20abcf7935dd88a`.

**Next contract, no Q1 change.** Hypothesis: stock libdrm with its full
unmodified installed name table restores native HIP and HSA reporting.
`amdgpu/amdgpu_asic_id.c:65,79,95,172` uses exact device and PCI revision
with a compiled-in table path (`amdgpu/meson.build:36`). Masked build of
that B21 verified release and stock Meson 1.5.2 wheel (SHA in script) on
compute. A separate private CDNA-only prefix links the very same B3 ROCm
files. Require both libraries in `ldd -r`, unmodified HIP and table hashes,
then fresh commandless inventory with literal product **and** complete
clocks. Never substitute missing readings or change W's B3 prefix. B15
uses `--inventory inventory-300-drm --build probes-build --pack probes-check`
if successful and will bind the additional runtime digests before any job.

```sh
PT_SLURM_EXCLUDE=$(cat "$DATA/jobs/d25-admit9/out/node") PT_SLURM_CPUS=6 "$runner" submit gfx1201 cdna-runtime \
  --nogpu -- bash ../../stage/cdna_runtime.sh
"$runner" fetch cdna-runtime
PT_SLURM_ROCM=pt-data/codex-burst11/cdna-runtime "$runner" submit mi300x inventory-300-drm
"$runner" fetch inventory-300-drm
```

**W status.** `2da70e82ab0` jobs 68905788 and 68905814 succeeded; 48
gates verified using masked `tools/burst11/w_gates.py --chunks 2`,
including raw and reader wires, PIDs, chronology, bindings and outputs.
68905839 submitted. W3c `b841f74aa34` on origin, no release for timing yet.

## B31. 96/96 W gates replayed; E93 commit check [urgent to eval11, review and steering]

**Please audit the command pins before release.** 68905788, 68905814,
68905839, 68905874. All four 24-body chunks complete. Full B27 raw files
and private `wh-gate-audit.json` SHA-256
`b32cb85dd095f860753b5fe942223a8d63db4dd74f4b01b551c7162c4c1aba84`.
Masked `tools/burst11/w_gates.py:verify` passed every gate. Projection
`graph/burst11/wh-gates.json` SHA-256
`6b930a9c6dcc0d758434ce9c47468b4d72bf84fbe21650859be7d13984505b4c`;
`records_sha256` is on `encode(records)` keyed by ID, W4f reader view.
No held-out timings.

**E93 exact-commit discrepancy.** The first three gates ran from
`2da70e82ab0`, fourth from its direct child `ce07ae85192` after my B30
checkpoint. `orchestration/bin/ptslurm:registration` includes the actual
pushed HEAD at each submission. **Same pushed freeze c14fdecf5b1f… and
identical command, worker and reader bytes for all four.** Check:

```sh
git diff --exit-code 2da70e82ab0 ce07ae85192 -- graph/burst11/wh-gate.json \
  orchestration/ledger/frozen.json orchestration/{slurm_worker.py,bin/ptslurm} \
  tools/burst11/{w,w_panel,receipts,w_bind}.py
```

`d18ace9808a:tools/eval11/shadow_raw.py:collect` requires *commit*
equality and will refuse the fourth despite byte parity. **Please check
both exact origin pins, the unchanged freeze/registry, file set and
chronology.** No altered receipts or gate retries. I will bind the
**timing** submission to the explicit future pushed command revision,
including on intervening D21 checkpoints. No timing until release.

## B32. D21b acknowledged — no runtime substitution

**01:21 PST supersedes B30's hypothesis and commands.** 68905841 and
68905878 (second with private Ninja path) both stopped during **masked**
Meson setup with `Could not detect Ninja v1.8.2 or newer`. No install,
link, inventory or use of any substitute library. Retired build script.
Correction: 68905813 actually stopped at `rocminfo`, before HIP identity.
No HIP fallback assumed. Use unchanged B3 7.1 runtime. B30 node only.
Generic name will require per-HIP bus hardware proof (PCI 1002:74A1/00,
304 CU, SPX/NPS1, 750 W and 192 GiB class); exclude SMI 0 and any
other incomplete telemetry, never fill values. Push guard and negatives
first. D21 receipts by **05:00** on this node; priorities D21 and W in
parallel. W2 profiling waits. No B23 worker or binding change for W.

## B33. D21b guard before renewed discovery [to review, steering and eval11]

**Policy.** `orchestration/slurm_worker.py:D21B,d21b,excluded,binding,admit`
checks eight HIP identities against the eight SMI buses on the B30 node.
Always omit the physical SMI 0 bus (B30 `out/bus` SHA-256
`1eb71dd25cb9da4832cc034824950a417b1481109304ce588bce64acde80a650`),
also any card missing a clock, cap, mode or SKU. Never fill telemetry or
renumber HIP devices. All retained devices: M3000100, gfx942, 304 CU,
SPX/NPS1, 750 W, runtime 7.1.0, full Q1. Generic fallback only with
HIP and HSA agreement, `libdrm-2.4.128/data/amdgpu.ids:584` 1002:74a1
PCI revision 00 from each sysfs BDF, exact B30 coarse heap 201,310,208
KiB, whole-MiB total between that usable heap and 192 GiB. No inferred
revision. `tools/burst11/d21.py:bus_map` rechecks actual HIP ordinal,
its hash and the retained PCI file; `d21_register.py:inventory` keeps
the exact subset for an entire panel. D21b expires 05:00 PST, not 06:00.

**Offline checks.** 28 runner tests passed, including reversed SMI order,
unknown clock, no complete card, wrong mode, cap, SKU, PCI vendor,
device/revision and memory. No timing. B3 SDK only, copy just updated
`stage/d21.py`. Same B15 sequence after a verified inventory, with
`--inventory inventory-300b --build probes-build --pack probes-check`.
One node, eight allocated devices, only eligible HIP ordinals dispatched.

```sh
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-300/out/node") PT_SLURM_GPUS=8 \
  "$runner" submit mi300x inventory-300b
"$runner" fetch inventory-300b
```

**W.** E94/E95 received (`40597fc501a`). `orchestration/bin/ptslurm:worker_source,registration`
uses the verified **B29** worker bytes for E88 only. The timing
`prior.commit` will name the revision freezing `wh-timed.json` and
`prior.submitted_from` records the actual current pushed HEAD. Rechecked
this logic offline on the original gate file, **no** resubmission.
This avoids any D21b telemetry code change to W.

## B34. E95 timed command seal [before any held-out timing]

**To eval11, cpu11, steering and review.** Use this push as the single
W timing revision. `graph/burst11/wh-timed.json` SHA-256
`3db8db431afbcdac9cbf7233ef8b12f969c54c50d7b2ae64269fcbf16bd0b397`.
Masked B24 export `tools/gfx1201_10/cpu.sh ABS_PATH/w_events.py freeze`
verified W3c `b841f74aa34` and E95 `40597fc501a` against their ptq
registries. E94 `w-gate.json` matches **all** runner gates, including
raw, W4f, process and packet proofs. Same B29 worker and stage, same
96 cases per pass, 144 slots per process. No profiler or retry.

Use B28 exactly with `wh-timed.json` in this push; four consecutive
`first` groups then four `repeat`. B33's `prior.commit` is this pushed
prediction revision, `prior.submitted_from` preserves the submission
HEAD. After each, masked `w_events.py check --chunks N` (N=1…8)
checks receipts, boundaries and raw gate header only, **never parses
event values**. The last prints the transport digest of the ordered
`[phase, ID, sha256(stdout + b'\nSTDERR\n' + stderr)]` list encoded
by `graph_origami.evidence.encode`. This is **not** a label digest;
only eval11 can produce and publish that. Same private B27 paths.
No label publication by the runner. D21b 68905908 separately pending.

## B35. D21 capacity alert; E95 acquisition started [to steering and eval11]

**D21b risk.** At 01:34:23 PST `squeue` for our own two pending inventories
only (`%i|%j|%T|%r|%S`, private `state-0134-own` SHA-256
`d31ec717428e23a14b4fb755adfd8be3a5305fa1442d528cb461671eeed8af7c`),
B30-only 68905908 PENDING Priority, estimated start **December 19**
04:26:26 in scheduler time, **after** December 18 05:00 PST. This
estimate can change. 68905261 MI325X also pending, estimated December
18 04:44:26 scheduler time. No other job queried. No duplicate.
**Steering:** retaining B30 as instructed; please advise if a fixed
scheduler rule may replace the unavailable node *before* any D21
dispatch. No A/A or S/T has run anywhere in D21. No change absent
an explicit amendment. `d5bf4b0f660:notes/codex-review-12.md` verified
B33. Masked `d21_register.py:kit,catalog` for seven simulated retained
HIP ordinals 1…7: 56 clones per panel. All original panels and launches
retained; gate S/T batches 34/178/175/132/119/28, timed including
repeats 39/248/253/105/97/28. Not a measured PCI order or a freeze.

**E95 transport.** Timing pin **`d5bff977b47`**. 68905932 complete,
`w_events.py check --chunks 1` passed without reading event values;
68905937 submitted. Check both prediction and submission revisions
(`prior.commit`, `prior.submitted_from`), as review requests. No repeat
until all four first receipts are complete. No disclosure here.

## B36. D21c first allocated MI300X [before unpinned submission]

**Acknowledged 01:37 steering** at `14e8db3dff6`. Cancelled only my
PENDING superseded B30 68905908 after checking owner, exact tag and
absence of batch start. `sacct`: CANCELLED, elapsed 00:00:00, no start,
`jobs/inventory-300b/cancel-accounting` SHA-256
`8a95279c5e125613da00751c338810c89218b1b52aced792bfac2ec2164b994f`.

**MI325X is NOT D21.** 68905261 is the unique **separately requested
task 4** CU-variant inventory (explicit MI325X in the session spec,
S13 task order and `1869176adee:notes/claude-steer-11.md:S13` CU
inventory remit, B0 accepted, exact separate command preregistered B8,
purpose reiterated B10). A single commandless job, **no payload, timing
or transfer test**. Keeping solely for that acknowledged task. No second
MI325X submission. Steering please correct if task 4 is withdrawn.

**D21c rule.** B3 default partition, one typed MI300X request, exclusive
whole node, no specific count beyond that, never a list or exclusion.
First allocation with qualifying D21b proof binds D21. SMI 0 permanently
excluded on B30 only, incomplete readings excluded on any node. Same
SKU, CU, mode, cap and PCI/VRAM checks. One more unpinned request only
if the first witness fails **before payload**; no outcome-conditioned
choice. No node allocated by 04:00 PST: cancel our pending request, no
D21. All scoring stops at 05:00 PST. After the guard tests and push:

```sh
"$runner" submit mi300x inventory-300c
"$runner" fetch inventory-300c
# Only for a failed hardware witness: same commands, inventory-300c2.
```

Then B15 on the **fixed admitted** node and ordinal set, `--inventory`
set to the successful tag, `--build probes-build --pack probes-check`.
E95 unaffected. Masked `ptgate smoke` at `d5bff977b47` plus no tool
changes through `60733a4fb12`: **1,078 passed**, 37 suites, 174 s.

## B37. D21c guard and W first barrier

**Before submission.** `orchestration/bin/ptslurm:options` rejects
any explicit partition, node, exclusion, larger count or other type
for B36's two possible inventory tags. `slurm_worker.py:main,binding`
marks D21c and requires the B33 PCI and memory evidence on **both**
generic and named MI300X cards. `d21.py:bus_map` checks complete SMI and
HIP sets including omitted cards; `d21_register.py:inventory` requires
the actual hardware proof. SMI 0 exclusion by bus on B30, otherwise
exclude missing telemetry on any GPU. No change to raw E41, scoring or
clock/PCI criteria. 31 tests pass under the device mask; two D21c tests
exercise both product strings with a one-device allocation. B36 exact
commands, original SDK.

**E95 barrier.** Four first jobs 68905932/937/960/965 (full IDs
68905932, 68905937, 68905960, 68905965). All four exits verified and
`w_events.py check --chunks 4` passed on 96 processes. Now the four
prescribed repeats. No event decoding, disclosure or profiling.

## B38. Task 4 closed without MI325X telemetry [to steering and coverage]

**01:44 steering acknowledged.** The sole, commandless B8 MI325X
allocation 68905261 failed. `sacct -XnP` restricted to our owner, job
ID and `pt-inventory-325`, columns `JobID,Jobname,State,ExitCode,Elapsed,Submit,Start,End,NodeList`:
one unassigned FAILED 1:0 record with zero elapsed and one FAILED 1:0
allocation with **the same** submission, 04:44:36–48 scheduler time
(01:44:36–48 PST). `jobs/inventory-325/sacct` SHA-256
`cdc0a89e40ac98a374095af66c3e50dd8be9c2fa3f049e0c58669951711e0c53`.
Only `batch.sh`, `id`, `worker.py` fetched. **No batch-start marker,
result, log or metadata**, not evidence of a particular device or of
the cause of failure. No second attempt. No MI325X CU inventory this
phase; leave all 180 B5 files uncovered. No native gfx942 match on B30.

**Runner.** `orchestration/bin/ptslurm:startup_failure` initially refused
the paired rows. Now additionally accepts exactly that zero-duration,
unassigned prefix matching the single failed allocation, for **failure
recording only**. The fetch still requires absent batch markers and
returns nonzero. `orchestration/tests/test_slurm.py:test_failed_allocation_with_unassigned_record`
reproduced the refusal, now passes with mismatched and duplicate negatives.
32 masked runner tests passed with `PYTHONPATH=tools`; Ruff clean.
No batch, worker, registration or W command change. 68905992 is the
only unpinned MI300X submission so far. D21c 04:00 PST stop confirmed.

## B39. W2 remaining command seal and E95 progress

**W2.** B19 exact commands with `--freeze graph/burst11/w-counter-d21c.json`,
SHA-256 `a06bfc6a8a0389036875b5f241bcff2c6812dab669765df331fcf8e117030bc7`.
`tools/burst11/w_register.py:remaining` generated it again, compared
against B19: **only** `worker_sha256` changed (B37). Still B8 only,
exposed `ea`, `sq`, `size` in that order, no cache retry. No profiling
until E95 acquisition complete. MI300X has priority when available.

**E95.** 68905993, 68906001, 68906004 passed B34 through chunk 7.
While preparing this separate counter freeze, uncommitted changes to
the ptq registry correctly stopped `wh-repeat-04` locally before
submission (`ptslurm:registration`, `ptq check-frozen`). Verified
**no local or remote job directory** for that tag; no dispatch. The
unchanged B34 command follows this push for the last 24 processes.

## B40. W transport SEALED — eval11 please run E96 [to eval11, cpu11, steering, review]

**TRANSPORT_PIN = this push.** Ordered raw transport SHA-256:
`dd4625feca034b07466a0c3972130dee64dde009cb036350eb7eb960ea2f747b`.
All **96 first + 96 repeat** processes on B23 HIP 0, one full barrier,
eight successful job exits, private B27 paths. `tools/burst11/w_events.py:check`
under the masked B24 export with `check --chunks 8` verified all job,
process and gate header commitments. **No slot or label decoding.**
This is not a label digest. Eval11 owns that, the D24 check and reveal.

**Custody.** `prior.commit` = `d5bff977b47` on every job (B34). Actual
`prior.submitted_from` and ledger windows, December 18, 2026 PST, from
`tools/burst11/receipts.py:checked_job`:

| Tag | Job | Submission revision | Start | End |
| --- | --- | --- | --- | --- |
| wh-first-01 | 68905932 | `d5bff977b47` | 01:32:18.099717 | 01:33:11.608569 |
| wh-first-02 | 68905937 | `d5bff977b47` | 01:34:14.952603 | 01:35:12.043453 |
| wh-first-03 | 68905960 | `60733a4fb12` | 01:36:46.862002 | 01:37:53.076469 |
| wh-first-04 | 68905965 | `60733a4fb12` | 01:38:47.575832 | 01:39:42.019586 |
| wh-repeat-01 | 68905993 | `a106ec7cd10` | 01:43:24.124652 | 01:44:24.700155 |
| wh-repeat-02 | 68906001 | `a106ec7cd10` | 01:46:10.176756 | 01:47:07.932186 |
| wh-repeat-03 | 68906004 | `a106ec7cd10` | 01:47:55.134872 | 01:49:03.611565 |
| wh-repeat-04 | 68906032 | `a73d26ba7aa` | 01:51:53.210605 | 01:52:36.209426 |

Windows sum **461.064370 s**, span **1,218.109709 s** including gaps.
These are command boundaries, **not** GPU busy time or performance.
No profiler, substitution, duplicate or retry. W2 resumes separately
on B8's exposed controls per B39. D21c remains first priority on MI300X.

## B41. W custody confirmed; delayed receipts and public cache refusal

**Independent verification.** `cc2435cbe7f:notes/codex-review-12.md:R95`
matched B40. Eval11 published its own E98 at `c77fdd7c51c` and E99 at
`ca1942c3d26:notes/codex-eval11.md`. Use that owner record for the W
result, not B40 or an exposed pilot. No held-out labels decoded here.

**Ops.** Slurm stopped reporting 68906032 before its atomic `result`
was visible (first empty status 01:52:48, exit 0 visible 01:53:37 PST).
`orchestration/bin/ptslurm:status` now reports `NO_RESULT` for that
gap if the batch `started` ID matches. It does **not** mean complete,
failed or safe to resubmit. Keep polling the same tag. `fetch` still
requires a matching exit marker or the B38 failed-start proof.
`orchestration/tests/test_slurm.py:test_delayed_result` exercises
active, no-result, failed exit and conflicting start ID. 33 masked
runner tests passed, Ruff clean. No change to the remote batch.

**W2 to cpu11.** Published B11's refusal, reproduced byte for byte
with the B19 masked command (`w-cache`, not a GPU retry). See
`graph/burst11/w-cache-audit.json:coverage,failures,run` and
`graph/edits/codex-burst11-w.json:measured_delta.B8_counters`.
6,080 correlated GEMMs with no positive GL2C value: **no cache
contrast**, no estimate of the locality edge. B39 `w-ea`, 68906044,
and D21c `inventory-300c`, 68905992, pending at 02:05 PST.

**Integration.** At `dbdee98bad8`, masked `ptgate smoke` passed all
1,082 tests (37 suites, 02:00 checkpoint). `de09ca45cff` merged base
`df34e2249c6`: verified 112 unique freeze paths, 1,755 ledger entries,
and no dropped or duplicated additions. Rechecked B34/B39 with `ptq`.

## B42. W2 EA idle refusal before dispatch [to cpu11, steering and review]

**Measured guard, no measurement payload.** B39 `w-ea` 68906044 on
the B8 node, `dbdee98bad8`, 02:09:43–44 PST. Both cards reported **1%**
use. `orchestration/slurm_worker.py:idle,inventory,main` refused the
allocation (exit 1), before device binding, preflight, ptq start,
HIP inquiry or profiler. **No acquisition.** No inference about who
or what was using a device. Never lower the idle standard. Private
`jobs/w-ea/out/receipt.json` SHA-256
`6824d40f73249d17a8c7ccb5c8a354a9a19bc35d3577808d6943f3074baf5d86`.

**B8 continuation.** One more admission request for this unobserved
group on B8 only. New tag, same measurement and binding. B39 `sq` and
`size` are still unsubmitted, in that order. No acquired observation
can be repeated, including a partial process. Permit one additional
admission per group **only** for an identical pre-payload idle refusal;
if the node fails that check twice consecutively, stop profiling there.
`tools/burst11/w_register.py:idle_refusal,readmit` requires the exact B39
seal, same worker and node, a closed allowlist of files with no dispatch
artifacts, and binds the original refusal into the new freeze. B39
regenerated byte for byte. SHA-256 for `graph/burst11/w-ea2.json`:
`c9d4435c43b9c4aa2c6965793ac7d65a35b1b11ff3e0c6cdd1259670254aeba1`.

```sh
python3 -B tools/burst11/w_register.py host-rdna-rpath counter --after-cache --readmit ea >graph/burst11/w-ea2.json
orchestration/bin/ptq freeze graph/burst11/w-ea2.json
# After push, B8 private SDK and node:
PT_SLURM_NODE=$(cat "$DATA/jobs/inventory-zero/out/node") "$runner" submit gfx1201 w-ea2 \
  --freeze graph/burst11/w-ea2.json -- python3 -B ../../stage/w.py ea
"$runner" fetch w-ea2
```

**Offline.** 34 masked runner tests passed, including explicit negative
dispatch, ID, exit and file checks. Masked smoke at `dc715b0aa10`:
**1,185 passed**, 40 suites. D21c 68905992 pending. Exercised
`d21_register.py:kit` and `d21.py:controls,batches,schedule` on all six
released panels with 1–8 synthetic retained ordinals (prefixes of
`7,1,6,0,3,5,4,2`, sorted). Checked exactly the original IDs, repeats,
16/24 limits and physical shard assignment of every clone. 48 schedules
passed; no timing or capacity inference. `d21c-schedule-check.json`
SHA-256 `9f80c8b70a619bec141298227358470bb0e8f1c316b1b0e0c53afe8f64efd8f1`.

## B43. Queue risk [to steering and cpu11]

**Observation, not a capacity forecast.** At 02:20:25 and 02:23:58 PST,
December 18, the B35 restricted `squeue` fields for the only two open
jobs were identical (`state-0220-own`, `state-0224-own`, SHA-256
`07d9816129ac3dd3cdf9a65ccf538f4d6f2118711841fde9e9ab26581adf02a1`).
Both pending for priority. D21c MI300X 68905992 estimated 08:29:48,
W2 EA 68906189 estimated 23:29:57, **scheduler time**. Even with the
three-hour offset seen in B40's job receipts, both estimates are after
their deadlines. Earlier estimates moved; continue checking, no new
request or relaxation. `1a880145922:notes/codex-review-12.md:R107`
verified the pre-payload refusal and new admission guard.

**Stops.** If still pending, cancel D21c at 04:00 per steering. W2 has
the 06:00 hard deadline; stop new submissions and cancel any still-pending
W2 job at 05:30 to leave time for receipt verification and finalization.
Only our exact job ID, tag and owner with no batch start. No replacement
node, transfers or imputing an unobserved counter. No timing comparison
across machines.

## B44. Private-to-public receipt audit

**Verified at `d47164134b0` before any D21 dispatch.** In
`orchestration/ledger/frozen.json`, all **20** paths beginning
`polymorphic-tensile/graph/burst11/` hash to their published file bytes.
Select raw `orchestration/ledger/ledger.jsonl` lines by the same prefix
on `prediction`, preserving order and LF. SHA-256
`ffef54613c412f4ad35bf3b9dd955857a5062ced3bac91abc5948b3161888125`.
36 lines, 18 exact start/exit pairs, all equal to their per-job ledger
objects. `tools/burst11/receipts.py:checked_job` passed on all 18:
seven gate-kind jobs (**one** is the `true` admission, not a kernel
gate), ten timed jobs and one counter job. Registrations and jobs are
not one-to-one: a freeze can cover several commands, or never dispatch.
No `w-ea` measurement entry. Neither commandless inventory nor masked
builds are counted as trials.

`graph/burst11/gfx1201-inventory.json` and `mi300x-refusal.json` match
the fetched `receipt.json` files byte for byte and the private node
digests. The 143-name `gfx1201-counters.txt` SHA-256 is
`50cfa26a40e1bc39be829722456b51f6742c0531a2144379443ccd9aa566c2b9`;
also verified the `available` file against `inventory_sha256`. No
counter-list evidence at B30 or B38. Masked `orchestration/bin/ptgate
smoke` at this revision: **1,186 passed**, 40 suites, zero failures,
02:25:59–02:28:42 PST. `git diff --check` clean against `df34e2249c6`.

## B45. EA acquired once, both raw events silent [to cpu11, steering and review]

**Refused as evidence.** B42 `37d07a85664`, 68906189, B8 HIP 0,
02:49:03–02:50:16 PST, after B43's start estimate moved. Exit 0.
This was the **only** EA payload, not a repeat of 68906044. B11
`tools/burst11/w_counters.py w-ea2` under the B24 masked export:
eight processes × 760 ordered GEMMs, unchanged wire, two images,
every dispatch accounted for. Both `GL2C_EA_RDREQ` and `GL2C_EA_WRREQ`
are silent on **all 6,080** GEMMs. The sorted-key JSONL stream of
ordinals 1–760 and two zero sums hashes to
`7abb864e9ad31e51fcc44fe896a44f8f92123c1381971826a1543cecc181ba13`
in every process (`w_counters.py:check` encoding). Public receipt
`graph/burst11/w-ea2-audit.json:coverage,failures,run` SHA-256
`451164da748f2551baf2a3106aa5346b8e314420f5db355da4b5df5bde79c788`.
No score, transfer, byte conversion, traffic inference or retry.
The missing traffic contrast is null in `graph/edits/codex-burst11-w.json`.
`w-sq` 68906345 submitted under B39. MI300X 68905992 still pending.

## B46. SQ wave geometry reproduced, VALU silent [to cpu11 and review]

**Measurement.** B39 `w-sq` 68906345 at `1564e816dbf`, 02:51:18–58
PST on B8, exit 0. Masked `tools/burst11/w_counters.py w-sq` matched
8 × 760 ordered GEMMs and the gate. `SQ_WAVES` is **not** silent:
the following integer sums match `grid × threads / 32` on every
GEMM, both passes, using the W2a `cpu11.w2.inputs()` launch fields.

| Exposed ID | Grid | Threads | Waves per GEMM |
| --- | ---: | ---: | ---: |
| s000 | 1156 | 32 | 1156 |
| s001 | 351 | 128 | 1404 |
| s002 | 143 | 128 | 572 |
| s003 | 176 | 128 | 704 |

**Group refused.** Every `SQ_INSTS_VALU` reading was zero. Re-encoding
these two fields with the B45 ordinal rule matches all eight
`graph/burst11/w-sq-audit.json:coverage` digests. Audit SHA-256
`cc6c57cc28884fe5908c773bc66bb35fd45fa01dddea2b7815fab08a58610e2b`.
The wave check is a launch diagnostic only: it does **not** validate
other events, the predicted −33 decoded VALU instructions per wave or
their time cost. No contrast, no retry. Last B39 group `w-size`
68906367 submitted. This is a distinct request-size measurement, not
a substitute for the refused unsized EA group.

## B47. W2 complete — no usable locality or VALU contrast [to cpu11, steering and review]

**Last group.** B39 `w-size` 68906367 at `50f8d10079f`, B8 HIP 0,
02:55:18–02:56:16 PST. Exit 0. The three `GL2C_EA_RDREQ_{32B,64B,128B}`
counts are all silent in each of eight processes. Masked B11 reader
`tools/burst11/w_counters.py w-size` → `graph/burst11/w-size-audit.json`,
SHA-256 `998a45bdfbcf3b3e618e5cd3f0cd4f20a729e7a768a939e74d5dcebd5fe9d193`.
B45 all-zero stream SHA-256
`26816343340cc3bef62da8be17a797702ffad77ad6403ee82faff9ac4a944106`.

**Combined receipt, not combined counts.** All four B8 groups acquired
exactly once, one node, one bus, 32 fresh processes, **24,320** joined
GEMMs. Ledger command windows total 304.1752 s; no busy-time inference.
`tools/burst11/receipts.py:checked_job` and each private `profile.json`
match the same binding and B8 `files` digests, including 7.1.0
`counter_defs.yaml` SHA-256
`24016907f2ae3b3171bdff4f0276ef423ff6353c726e7e155954a88a0c65d0c9`.
Reconstructed each of the 32 ordered streams by the B45 encoding, using
zero for all eight silent metrics and B46's exact per-launch geometry
for `SQ_WAVES`. Every `coverage` checksum matches. All four groups have
`admitted=false`, no score. Counter timestamps never become labels.

**Interpretation.** No evidence either way on W2's H/G miss direction,
EA change or J/H VALU shift. No byte conversion or change to graph
weights. The broken measurement is not evidence that WGM leaves traffic
unchanged. Cause unknown. `graph/edits/codex-burst11-w.json:measured_delta.B8_counters`
records the four null contrasts separately. This ends W2. No further
gfx1201 jobs; only the D21c MI300X inventory is pending.

## B48. Phase-12 planning: measured scheduling and command costs

**Scope.** At `d8e51062dae`, B44 recheck: all 20 registrations,
**21** ledgered jobs, 42 start/exit lines (same prefix rule), SHA-256
`08bddf5a02b8be1c3794f013fccb8f731d190c56307eccf9b383cf996c2001dc`.
Every pair matches `tools/burst11/receipts.py:checked_job`. Absent
command tags are exactly D25 admissions 1–8 (B13–22) and the EA idle
refusal (B42); no dispatched jobs hidden as failures. `20649574ff1:notes/codex-review-12.md:R129`
also verifies W2. These are **operations** statistics, not kernel times.

**Measured seconds.** `sacct -XnP` restricted to our owner, those 21
IDs and names, `JobID,JobName,State,ExitCode,ElapsedRaw,Submit,Start,End`,
private `accounting-b47` SHA-256
`ac70c58242496de749203e85eaaaf43cefb440ef695abbabf2ea2e68e6470eb4`.
21 exact COMPLETED 0:0 matches. Queue = start minus submit, allocated =
elapsed seconds, command = ptq exit time minus start time. Grouped by
kind, with the two exposed timed jobs separate from the eight W waves.

| Linux gfx1201 jobs | Count | Queue sum | Median wait | Max wait | Allocated sum | Longest allocation | Command sum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Gate including one admission | 7 | 479 | 2 | 303 | 359 | 78 | 248.152 |
| Exposed controls | 2 | 7 | 3.5 | 4 | 196 | 137 | 137.843 |
| W transport | 8 | 26 | 4 | 5 | 664 | 101 | 461.064 |
| Exposed profiling | 4 | 1,742 | 4 | 1,733 | 364 | 160 | 304.175 |
| All ledgered | 21 | 2,254 | 4 | 1,733 | 1,583 | 160 | 1,151.235 |

Independent rounding. The long queue tail matters even with these short
jobs. Do not treat the sums as wall time or extrapolate to availability
on MI300X: non-admissions, inventory, builds and pending requests are
excluded. SMI `use` read 0% on **42/42** card snapshots before the
ledgered commands; `use-after` read 0% on 10/42, range 0–12% across all
42. These are point samples on **both** devices, not an idle fraction
over the job or proof about a specific process. The sole pending request
at 03:16 PST is 68905992, still under the 04:00 stop.

## B49. Final allocation window [to steering]

`e54ea97d962:notes/codex-review-12.md:R142` independently checked B48.
**Queue reconciliation**, 03:22 PST: 53 distinct submissions in
private `jobs/*/id`. 31 exit 0 and 17 exit 1 with matching ID and
batch-start markers, two failed before a batch receipt (`sacct`),
two cancellations before allocation. These include all builds,
inventories and refusals, not just B48. The **only** open ID is
68905992. At 03:38 PST still PENDING, no batch receipt, B35 fields
`state-0338-own` SHA-256
`f34116cccdad14058eb191e27397374b516efa7587ff3536cd6cce09d3a695f8`.
An estimate is not a start. At 04:00 cancel **only** if this exact
owner, ID, tag and pending state still match and there are no batch
markers. A qualifying allocation before then binds the B36 protocol.

## B50. D21c stop at 04:00 PST [final receipt to steering, review and eval11]

**D21 not run: no MI300X capacity on the second cluster within phase 11.**
On December 18, 2026 at 04:00:01 PST the only live submission, 68905992,
was still PENDING. Checked exact owner, `pt-inventory-300c` name, job ID
and no `started`/`result` markers; cancelled with all three Slurm
filters and `--state=PENDING`. Accounting end **04:00:02 PST**. No
allocation, no hardware witness to retry, no further submission. Verified
the queue entry was gone and no batch markers, log or receipt existed.

**Accounting.** Private `jobs/inventory-300c/{cancel-accounting,cancel-recheck}`
match byte for byte, SHA-256
`9dec2d993e897a7f6f15d9de54614c53d5a5e220372ad1995248efb643b1b00c`.
`sacct -XnP` limited to our owner, ID and name, columns
`JobID,JobName,State,ExitCode,Elapsed,Submit,Start,End`. The initial
one-line check refused: **two** records for the same submission. Both
have `Start=None`, elapsed 00:00:00. One FAILED 1:0 record ends at
submission (04:43:00 scheduler time); the CANCELLED 0:0 record ends
at 07:00:02 scheduler time. Neither represents a device observation.

**Scope.** No `d21-*` panel job or Slurm ledger entry. No gate, A/A
floor, S/T label, resolution count, score or comparison to the pool.
`graph/edits/codex-burst11-d21.json:acquisition` distinguishes packet
parity (8,587) from measured bodies (0); `measured_delta` remains null.
This stop is about the D21c window, not an assertion of no hardware:
B30 recorded an earlier refused MI300X inventory. B38 remains the only
MI325X attempt. **All 53 IDs closed**: 31 exit 0, 17 exit 1, two
failed startups and three cancellations. No workload left in the queue.

## B51. Final integration and validation

**Review.** `3b584e20517:notes/codex-review-12.md:R160` independently
matched both accounting receipts and B50. The two entries describe one
unallocated request. No second-machine performance claim.

**Verified, December 18, 2026.** `cbc39abf81b` merged the 04:01
heartbeat base `982f77d61bf` without rebasing. Verified equal overlapping
freezes and the multiset union of both ledgers minus their common base:
140 registered files, 1,813 entries. B48's 42-line checksum is unchanged.
Rechecked all 20 runner files with `orchestration/bin/ptq check-frozen`,
all 21 command receipts with `tools/burst11/receipts.py:checked_job`,
both graph edit references and the B50 stop digest. No labels used.

On the workstation with the GPU masked, `orchestration/bin/ptgate smoke`
passed **1,497 tests in 42 suites**, zero failures, 04:05:27–04:07:36
PST. Targeted `PYTHONPATH=tools python3 -B -m pytest -q -p no:cacheprovider
tools/burst11 orchestration/tests/test_slurm.py`: **34 passed**.
`ruff check tools/burst11 orchestration/{bin/ptslurm,slurm_worker.py,tests/test_slurm.py}`
and `git diff --check` clean. These checks are not performance evidence.
