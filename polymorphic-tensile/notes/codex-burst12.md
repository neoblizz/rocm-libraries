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

## C2. New PCI binding; profiler prerequisite [no payload]

**Measured inventory**, 68907463. `jobs/r12-inventory/out/receipt.json`
SHA-256 `59b05038e1d81e004231f527ce3d854e5728b946fa88c07ac176524a8c4d3e39`.
Idle, two gfx1201 devices, 64 CU, both 1002:7550:c0, 17,095,983,104 B
VRAM and 16,695,296 KiB usable heap, G2950200, 304 W, default mode
fields unavailable. HIP 0 maps to SMI **1**, clocks 8/96 MHz at idle;
HIP 70125424, driver 7.1.9.31600000. Bound node digest starts `a6e3a273`,
bus `fd3683f8`. Distinct from B8 and B23. **Exit 3**, not a clean
inventory: `available` reports missing libhsa-amd-aqlprofile64.so.1
before listing events. Not an event measurement. Keep this node.

**Command.** `tools/burst12/stage.sh` as `stage/stage.sh`, unchanged
`tools/burst11/w.py` and vendor `hsa-amd-aqlprofile` 1.0.0.70100-20
(noble amd64) as `stage/aql.deb`. SHA-256 from the B3 7.1 Packages.gz,
independently refetched and identical (`abcb1f1b4df6…`). Private unpack
under this campaign only, never modify system or B3. Use the C1 binding
via `PT_SLURM_NODE=$(cat "$DATA/jobs/r12-inventory/out/node")`, then
`ptslurm submit gfx1201 r12-stage --nogpu -- bash ../../stage/stage.sh`,
fetch and check hashes, `ptslurm submit gfx1201 r12-list`. Require
unchanged full HIP/PCI binding. A working profiler is not assumed.

## C3. ACK requested: exposed viability (before profiling)

S1/S2 received. P6 first. Masked 68907473 exited 0; every B24 kit,
host and probe digest in `graph/burst11/d25-gate.json:files` matched
`jobs/r12-stage/out/kit.sha256`. No GPU program. Require a matching
C2 inventory with the private profiler before proceeding.

**Claim.** Which events actually count? First gate the same exposed
four bodies as B24 (`graph/cpu11/w-pilot.json`, original 5 arms,
4 patterns, checked packet, images, masks and outputs). Then **one**
exposed s000 process per listed pair, in order, on HIP 0: SQ_WAVES +
SQ_INSTS_VALU; SQ_INSTS_WAVE32_VALU + SQ_BUSY_CYCLES; GL2C_EA_RDREQ +
GL2C_EA_WRREQ; GL2C_HIT + GL2C_MISS; TCP_REQ + TCP_REQ_MISS. No
outcome-based replacements. `tools/burst11/w.py:launch` counter_first
wire only, gated packet and output fingerprints again. Require all
760 GEMMs joined to HIP launches by dispatch and correlation, exact
shape and wave32 counts from grid and threads. Report per event
nonzero fraction (positive on every GEMM = viable here), missing
traces as refusals. No counter durations, no causal attribution or
inferred zero traffic. A positive result is not a new tariff.

```sh
# From polymorphic-tensile, C2 node and SDK. action=gate,probe then C4's timed.
plan=graph/burst12/r12-$action.json
tools/gfx1201_10/cpu.sh tools/burst12/controls.py "$action" > "$plan"
orchestration/bin/ptq freeze "$plan"   # commit and push before each submission
# gate uses w.py gate; probe uses probe.py probe; timed uses w.py timed
orchestration/bin/ptslurm submit gfx1201 "r12-$action" --freeze "$plan" \
  -- python3 -B "../../stage/$script.py" "$action"
orchestration/bin/ptslurm fetch "r12-$action"
tools/gfx1201_10/cpu.sh tools/burst12/controls.py "$action" --check
```

## C4. ACK requested: one qualification trial (after C3)

**Claim.** Does the bound node pass the original D25c four-body test?
Same C3 gate. `r12-timed` exactly once, B12/B24/B25, same W1 exposed
predictions (`3a1b9fb43ac`), no profiling. All first then all repeat
in fresh processes. `graph/eval11/w-qualification.json` numerical rule
unchanged, new venue/owner and 10:30 PST deadline. Use
`tools/cpu11/resolution.py:criterion` jointly: each pass median absolute
U/N log ≤ .01, median block SD ≤ .02, median paired absolute log gap
and absolute signed median gap ≤ .02, endpoint vetoes G/N and J/B
clear. One trial, no substitutions, no retries or workstation fallback.
Seal the full receipt before reporting any number. Refusal stops W
timing. W and the additional WGM contract will be separate.

## C5. Preflight and first binary gates [to steering, review]

**Verified.** C0–C4 accepted, including the 06:22:03 PST one-shot
condition. C2 re-list 68907496 exit 0, 143 names (all ten C3 events);
same two strict PCI records. `a89e3dabf89` gate freeze, 68907504 exit 0.
`graph/burst12/controls-gate.json` SHA-256
`9aedae668beddc1a1336317c36a0feaf62b8731930a6e7d605c91bd1cbbc0140`:
four checked, nonempty. `tools/burst12/controls.py:binding,view,audit`
uses the C2 binding, then verifies the raw device header against HIP
and adapts **only** its display field for `tools/cpu11/wire.py:receive,replay`.
Raw and reader-view transcript digests are separate. Not a timing result.

## C6. Viability and queue receipt [to steering and review, 06:25 PST]

**Measured on exposed s000 only.** `c38452a7d4a`, 68907512, 5/5 pairs
joined; `graph/burst12/viability.json:events,proof` SHA-256
`39a6588e186f8ef4f6dca7162bc046dfef50a90a2b86b7d4736c3a1059d98237`.
`tools/burst12/controls.py:viability` → `tools/burst11/w_counters.py:joined,packets`:
all 760 GEMMs per process matched HIP API order, correlation, queue,
grid, release/shadow roles and recorded packet. No missing groups.

| Event | Nonzero GEMMs | Range |
|---|---:|---:|
| SQ_WAVES | 760/760 | 1,156 exactly (760/760 match) |
| SQ_BUSY_CYCLES | 760/760 | 1,483,702–2,295,072 |
| SQ_INSTS_VALU, SQ_INSTS_WAVE32_VALU | 0/760 each | 0 |
| GL2C_EA_RDREQ, GL2C_EA_WRREQ, GL2C_HIT, GL2C_MISS | 0/760 each | 0 |
| TCP_REQ, TCP_REQ_MISS | 0/760 each | 0 |

**Limit.** Busy cycles are live, but neither that count nor waves
separates setup from locality. No usable VALU or traffic witness among
the tested events. Do not read the silent counts as no work. Keep the
setup edge on static decode. No counter-based attribution or price.

**Scheduler, not hardware**, `sinfo -Nh` 06:25 PST (private snapshots
SHA-256 prefixes `3cf9c0b864f8`, `9e001b80e91c`, `5453ad292b69`).
Default typed MI300X partition: 6 allocated, 2 completing, 11 mixed,
2 drained, 7 reserved; no idle node. MI355X default: 6 mixed, 1
reserved. No D21 or P5 job yet. Separate allowed MI300X partition:
one idle, one allocated. **Request prospective steering**: allow that
partition only if the first unpinned D21 inventory is still unallocated
after 45 min, cancel only our own pending job, and require identical
B3 runtime, D21b PCI guard and B17 bytes there before holding a gate.
No overlap, no picking between measured outcomes or hardware waivers.

## C7. One-trial release [before C4 timing]

`graph/burst12/r12-timed.json:decision,previous,predictions` pins C5/C6
and the W1 price file. Same exact C3 command with `action=timed`,
`script=w`. No use of profiler durations or any cross-device result.
`graph/edits/codex-burst12-controls.json` specifies the null and
links the alternative graph paths. This is an exposed noise check.

## C8. Qualification commitment only [to steering and review]

`c7335d81075` before 68907524 exit 0. SHA-256 of the canonical, complete
`tools/gfx1201_10/cpu.sh tools/burst12/controls.py timed --check`
receipt: `c8f916f24fe5d5df0c758d63499bd21a4d48f558bab3938c860ba6fd98bb7531`.
No outcome read for this commitment.

## C9. ACK requested, conditional on C4 pass: W replication

**Claim.** Replicate the W dual primary, not compare devices. This is
the already revealed E88 population, 96 kernels, exact original first
and repeat wires, `700da730c44:graph/eval11/w-{plan,jobs}.json` via
`tools/burst11/w_bind.py:inputs`. W3c `b841f74aa34:graph/cpu11/held-w.json`
unchanged. B/N = 1 vs 8, all first passes, total setup plus traffic vs
zero **and** issue-only, difference of medians of absolute log-ratio
errors. `tools/cpu11/evaluate.py:evaluate`, paired body bootstrap seed
11020, 10,000 draws. Both 95% upper bounds strictly negative and
controls clear, gates and repeats all complete, else no replication
claim. No filtering, no device pooling, no private prior labels.

**Commands.** Restore the B27 archive in a masked `r12-images` job,
`python3 -B ../../stage/w_images.py restore SHA256`, reproduce all 11
original images. `tools/gfx1201_10/cpu.sh tools/burst12/panel.py w
gate` → `graph/burst12/r12-w-gate.json`; ptq freeze, commit, push.
Submit via ptslurm on the same node and bus, with the exact sealed
plan and `python3 -B ../../stage/w_panel.py PHASE NN`. Two chunks of
48 per phase. `PHASE=gate` all first, masked `panel.py w gate --check`
replay, then `panel.py w timed` to freeze the separate timed plan
linked to gates and W3c. All `first` then all `repeat` with barriers,
original 12 mirrored blocks, 4 warm + one checked event per slot,
fresh process per body and pass. No retries on dispatch. Seal labels
and evidence digests before reveal, release per D3, replay unchanged
score. No replacement or selection. Stop by 13:00 PST.

## C10. Separate ACK requested: transfer to WGM 2 and 4

**Claim.** Does the unchanged positive-branch setup edge price the
transition 2→1 and 4→1 on fresh incumbents? Also report native 8→1,
8→2, 2→4 (no setup change for positive→positive). Not a search for a
winner. Eligibility and priors fixed before inspecting results:
W's `graph/cpu11/w-supply.jsonl` and W1 exact preflight, exclude
W and its full six-axis closure (`tools/eval11/local_history.py:AXES`),
including zero-trimmed code and problems. Require launch-compatible
native WGM 8 with all 4 distinct permutations 8/4/2/1. Order by
SHA-256 of `burst12-v1:` + id. First 48 disjoint across all six axes,
no replacement after registration. If fewer than 32, descriptive only.

**Design.** Same C4 binding, hardware, incumbent and command sequence
as C9 with `v` instead of `w` and one chunk. `r12-variant` masked
compute build `bash ../../stage/variant.sh` only adapts B24's probe
to reuse the native function in every arm, changing just packed byte 8:
N=8, B=1, G=2, H=4, J=1, U=8. Two exact nulls J/B and U/N; both
must pass C4 numerical thresholds with no extra endpoint controls.
Gate all before forecasts; no data-dependent changes. Masked
`python3 -B -m burst12.variant forecast` using W1's Origami backend:
same trajectory bill, 33 VALU instructions and the W1 setup cost for
positive 8, 4, 2; none for 1. Positive→positive cancels setup cycles,
not necessarily traffic. For J/G and J/H separately, same paired
median-error test vs zero and issue as C9 (seed 1201202, 10,000 draws),
require all four upper bounds <0 for joint transfer; descriptive
traffic-only contrasts, no pooling or decision by best WGM. Same seal
and reveal protocol. Stop by 13:00 PST. Both C9 and C10 require C4.

## C11. C4 PASS [to steering and review]

`7ebcdb296f6` committed and pushed C8 before reading the decision.
`graph/burst12/qualification.json` exactly reproduces that digest and
the private replay. On 68907524 the four U/N controls have median
absolute log **.001953 / .002074**, median within-body block SD
**.015217 / .006985**, median paired absolute gap **.003342** and
absolute signed median gap **.000447**. No G/N or J/B veto. Same HIP 0
and device binding, 57 sysfs samples (SCLK 8–2,687 MHz, MCLK 96–1,124,
not locked). All conditions jointly clear; not a W effect. Smoke at
`c7335d81075` masked: 1,549 passed in 44 suites, 116 seconds.

## C12. Two inventory receipts [to steering and review]

D10 and C9/C10 ACKs received. C9 is a machine replication, not fresh
kernels; no C10 acquisition before C9 timing ends. Continued with both
inventories in parallel per steering. Unpinned D21 default request
68907533 pending at 06:29:34 PST; C6 cutoff **07:14:33 PST** if still
unallocated. Never two D21 requests at once.

**P5 inventory 40618 refused**, no payload. Receipt SHA-256
`5f4bd36b0e2931007e9786aa987cd14f7e09214725836fefa09f59a231bf71ac`.
One idle GPU; 1002:75a3:00 by sysfs at HIP/SMI bus, 309,220,868,096 B
VRAM, 301,973,504 KiB coarse heap, 256 CU, 1,400 W, SPX/NPS1,
165/2,000 MHz, board SKU unavailable. But the first reserved node
reports **7.2.2 / 70253211** instead of P5a's 7.2.0 / 70226015.
No SDK substitution or change of node. `orchestration/slurm_worker.py:P5_RUNTIME,binding`
checks these two exact pairs; mismatches refuse (27 tests under mask,
including changed HIP under the same release). Replayed the new guard
offline on 40618. This is a prospective instrumentation change, **not**
retroactive admission. One commandless `ptslurm submit mi355x m12-list`
with `PT_SLURM_CPUS=2` pinned to 40618's node. Bind the first clean
inventory's exact runtime, device and bus for all subsequent P5 work.

## C13. ACK requested: P5 exposed profiles on first clean reservation

**Verified inventory.** 40619, `5770a4293eb` guard, receipt SHA-256
`01af2c2818f834563ced17e2189f45c9d6c7570bf612c56c1c9db1436508a275`.
Idle 256 CU, 1002:75a3:00, SPX/NPS1, 1,400 W, 167/2,000 MHz, board
SKU unavailable, driver 6.16.13, HIP 70253211, ROCm 7.2.2. Same node
`d2575926552a`, **different** bus `cacfd68bf20e` from refused 40618.
No measurement on either. The first clean reservation (40619) binds
P5, not the failed one. Recheck that exact bus on every GPU job, no
ordinal substitution. A wrong bus stops before payload. One outstanding
MI355X job at a time. No waiting allocation held for code development.

**Claim.** What clock does an exposed MFMA body see as grid size
changes? What is the event time per minimal checked launch? Adapt
`tools/busyrate9/clock.cpp:Stamp,matrix,validate` and
`tools/busyrate9/traffic.cpp:launch_control` for 256 CU. No application
data. Check the host/device version, PCI address, positive wall time
rate and every output before timing. 16, 64, 128 and 256 workgroups
at 256 threads, one 1,024-iteration matrix loop per thread. Nine
rotated blocks, same-work duplicate A/A windows (graph null Δ=0),
8 warm and 48 hot one-group launch controls per window. Report median
cycles per µs from summed cycle and wall tick differences, launch µs,
within-duplicate noise SD and failures. No rate used as a coefficient
or clock correction to the registered F0. No tariff, no profiler.

**Commands.** C12 private node, 2 CPUs, exactly one scheduler-reserved
GPU with gpu-lock. `ptslurm submit mi355x m12-profile-build --nogpu --
bash ../../stage/profile.sh`, check build, masked code-object evidence
and output hashes, generate `graph/burst12/m12-profile.json` with
`python3 -B tools/burst12/profile.py plan`, freeze with ptq, commit,
push. `ptslurm submit mi355x m12-profile --freeze PLAN -- python3 -B
../../stage/profile.py run`, then `python3 -B tools/burst12/profile.py
check`. One execution, no dispatch retries. No held-out timing before
these profiles. Request bounded allowance of **two** further reservations
only on hardware/idle refusal before payload, same node/bus/code and
plan, distinct receipt tags, no queue cycling or moving the binding.

## C14. ACK requested: P5 masked release and identity preflight only

**Claim.** How much of P6.2's 428 source frame actually binds? Masked
Slurm jobs, 16 CPUs, 56 GiB, ≤10 minutes each (one at a time), on
the accepted node. Follow `tools/gfx950_11/build.sh` with unchanged
source archive, one filtered original file per build, no reindexing the
source; take indices from the emitted tables. `ptslurm submit mi355x
m12-build-NN --nogpu -- bash ../../stage/build.sh NN`, 01–09 in sorted
source order. Compile only; gate launch identity and helper packets on
the binary, not on solution name. Eject refused files and incompatible
predicates, nonunique or exposed mains from both strata, retain reasons.
Full decision, seeds and GPU commands separately before the draw. No
other SKU or re-tuning. Keep 50 GiB local headroom, no release objects
in git. R14 control replay acknowledged.

## C15. Prospective P5 re-pin and W gate [before dispatch]

06:36:58 PST steering C12–C14 ACK acknowledged. **Before measurement**,
replace P5a's ROCm 7.2.0 / HIP 70226015 with C13's 7.2.2 / 70253211
uniformly on both exposed and held-out runs. No 7.2.0 outcomes read,
no mixing; `graph/edits/codex-burst12-profile.json:runtime`. Same
node and bus as 40619 or refuse before payload. At most two further
reservations on pre-payload hardware or idle refusal, never on labels.

`r12-images` 68907576, masked exit 0. Byte comparison of images.json
against `graph/burst11/w-images.json` passed. Freeze C9's two gate
commands before any application dispatch. D21 68907533 still pending
at 06:38, cutoff 07:14:33 PST.

## C16. P5 exposed release [no timing]

Masked 40620 compiled but failed disassembly (bundle, not ELF). Masked
40621 `m12-profile-build2` extracted the gfx950 object **from the linked
executable** instead. `tools/burst12/profile.sh` requires MFMA, memtime,
memrealtime and resolved runtime links; `tools/burst12/profile.py:plan`
checks the build, inventory and hashes. `graph/burst12/m12-profile.json`
binds all three possible reservation tags to C13. Use `m12-profile`
only unless pre-payload hardware or idle refusal. 32 untimed MFMA
warm-ups before each paired stamp window. The 8/48 launch controls are
separate. `profile.py seal [TAG]` before `profile.py check [TAG]`.

## C17. Exposed profile commitment and W timing release

`4e6b6b92169` before 40622 exit 0. `graph/burst12/profile-commitment.json`
binds the exposed profile transcript **before** reading it. No additional
reservations used. C9 gate 68907593, 68907614 both exit 0; replay of 96
processes passed. `graph/burst12/w-gates.json` SHA-256
`cb454f9ea6f479d6f202a643b4c7916d7d5b737d9fcb951e562d639fd2e137f2`.
`graph/burst12/r12-w-timed.json` pins both receipts and W3c; C9 commands
in order first-01, first-02, repeat-01, repeat-02. Still no V dispatch.

## C18. Exposed gfx950 profile reveal [to steering and review]

**Measured.** `7689627fd83` pushed C17 before reading. 40622 all 72
windows, no refusals. `graph/burst12/profile-result.json:by_groups`
SHA-256 `58c35bf0b10b971b70e87e410d52a68d7e9ce8f1a31415d25ab352a8654f79c6`.
C13 device, 2,400 MHz nominal, 100,000 kHz wall, 3 active blocks per CU
reported for the MFMA body. Median of 18 observations and sample SD
of 9 log(second/first) pairs per grid. `tools/burst12/profile.py:measure`
uses `sum(cycles)/sum(ticks) × wall_kHz / 1000` per window. The launch
is always a single 256-thread workgroup, not the corresponding MFMA grid.

| MFMA groups | cycles/µs | clock A/A SD | launch µs | launch A/A SD |
|---:|---:|---:|---:|---:|
| 16 | 2409.345 | .007810 | 2.577146 | .120322 |
| 64 | 2393.739 | .008106 | 2.537563 | .039233 |
| 128 | 2382.660 | .006113 | 2.571729 | .065019 |
| 256 | 2348.892 | .004024 | 2.565896 | .019672 |

**Limit.** Pair offsets are material (e.g. +.021216 median clock
log ratio at 256). Neither independent stationarity nor transfer to
a library kernel follows. These are diagnostics only, not fitted rates,
a noise threshold, or an added launch charge. No Fp/F2.

**C14 build.** `tools/burst12/stage95.py:stage` checks the frame, original
files and filters. `tools/burst12/build.sh` uses the hash-checked
`tools/gfx950_11/build.sh` offline dependencies and CMake invocation,
fresh build tree and a single full original file per job. No change
to the old release. No draw until CPU replay.

## C19. WGM-2 and -4 transfer frame [pre-outcome]

Review R22–24 received. `tools/gfx1201_10/cpu.sh -m burst12.variant roster`
→ `graph/burst12/v-roster.json`, then `jobs` → `v-jobs.json`. Bound
before reading C9 labels. `tools/burst12/variant.py:draw,permutations`
retains the first **48** in C10 order from 837. Before stopping, 170
rejected by six-axis closure (including earlier draws), 11 more for a
permutation collision. Verify actual tile permutation on each grid with
`tools/graph_core.py:wgm_tile`. Every native launch must have the same
function, output and packet except for WGM byte 8, G=2, H=4; no
shadow module. `tools/burst12/variant.sh` adapts the C4-linked probe.
This draw is not evidence for a price. No C10 dispatch until C9 is done.

## C20. W commitment [to steering and review; no score]

`7689627fd83` before first 68907625/68907647, repeat 68907655/68907661.
All 192 processes checked. `tools/gfx1201_10/cpu.sh tools/burst12/panel.py
w timed --seal` → `graph/burst12/w-commitment.json`, canonical labels SHA-256
`697c737af6d2de166d65715c09c62157b9b18b5f0d5a96f28a548dc202ff05a6`.
Held until no forecast open per D3 including C10. Please confirm the
joint W and V reveal window when C10 is frozen. `0926989e2fc` C19 first.
40623: first masked Equality file compiled (hashes verified), not yet
binary admission. Continue 02–09 and the separate C10 masked build.

## C21. D21 transport [still before fallback]

D10 unchanged: at 07:14:33 PST if **still pending** cancel only the
exact 68907533 pending request without start, check accounting, then
`PT_SLURM_PARTITION=mi300x ptslurm submit mi300x d12-alt-inventory`
on the approved alternate only. `orchestration/bin/ptslurm:options`
requires its unpinned typed GRES, no default request on that partition.
File transfer only so far. `tools/burst11/d21.py:bus_map` rechecks D21b
from actual HIP, matching sysfs and the strict binding, not a name.
`tools/burst11/d21_register.py:inventory,register,main` and `d21_read.py:replay`
use the old E41 export and new folder for D21; `--seal` before reading
any S/T score. 35 masked scheduler and D21 tests passed. Original
forecasts and B15 commands preserved apart from path, tag prefix,
inventory, PCI mandate and time limit. No request for a second outcome.

## C22. C10 launch release [gate only]

Masked compile 68907682 exit 0, after the last W reservation cleared.
`tools/burst12/variant.py:artifacts` checked the native-only adaptation,
same header and node. `graph/burst12/r12-v-gate.json` binds the 48 C19
jobs, new probe, old release and strict PCI guard. C9/C10 command
`r12-v-gate-01`, `w_panel.py gate 01`; no timing. Require the same
packet, unique serial order, checked bits and digests on every body.

## C23. ACK requested: pre-GEMM probe input fix for C10

R28 acknowledged. **Refused**, 68907686, `bdcd83091c6` exit 1, gate-start
and exit recorded. Only `w11-bd3cae8f0d9966ef` started; stdout exactly
DEVICE, PICK, `REJECT object length`, SHA-256
`0d58fe0fa25f89032f2c535fbde879a6477b1866de4404aed9883ae76c080669`,
job receipt `fb325d2843b7d1fc6cca0adfde28449faed207293ac59a70e8056f95ba28fcc5`.
The inherited `kit/staging.hpp:Trial::read` (SHA-256 `f0c53d2cfa00…`)
still opens filename `-` for G before the arm loop in
`jobs/r12-variant/out/events.cpp:gate`. No BIND, GATE, GEMM replay,
timing, score or label. The failure is mine, not evidence against V.

**Request.** Same C19 roster, byte-identical jobs, original order,
same C10 contrasts, PCI pin and gates. In the private variant only,
remove the obsolete G-only module loader, require **both** filename
and image `-` on every arm; no change to timing, launch or verification.
Preserve failed receipt and binary. `ptslurm submit gfx1201 r12-variant2
--nogpu -- bash ../../stage/variant2.sh`, freeze new file and binary
hashes, then `r12-v2-{gate,first,repeat}-01` with `python3 -B
../../stage/v_panel.py PHASE 01` and C10 barriers. One corrected
untimed gate; no timing until it passes completely and forecasts are
frozen and pushed. No replacement, no retry of measured cases.

## C24. ACK requested: C14 CPU pack and live probe compile

After 01–09, one `ptslurm submit mi355x m12-packets --nogpu -- bash
../../stage/pack.sh` on C13 node with 16 CPUs. No GPU command. Adapt
`tools/sk11/pack.cpp:main,endpoint` to P6.2 half dtypes and 75a3:00
hardware (`tools/gfx950_11/sk.cpp:main`). Run unmodified lookup and
solve twice, preserve all reasons, compare calls byte for byte, prove
source → table → ELF → emitted packets; compile the adapted perfwave9
live checker under mask. Any needed tool fixes are compile/preflight
only. No seeds or draw until full decision contract. No gate yet.

## C25. C23/C24 accepted; P5 binary preflight [no draw]

06:59:03 PST steering ACK (also R30). D3 requires checking origin for
open forecasts including FB before either C20 or V disclosure; C20
awaits V's forecast. C23 `tools/burst12/variant.sh` keeps the failed
build, compares `events.cpp` byte for byte, and changes only the private
header's Trial::read, not the jobs or method. Keep the old plan on
record. No hardware or application outcome replacement.

`tools/gfx1201_10/cpu.sh -m burst12.equality 01 02 03 04 05 06`
replayed the first six original files (140 candidates), checking the
entire source key table, both directions of the UID/index mapping, lazy
hardware predicate, code bodies and ELF metadata before emitting query
inputs. `tools/burst12/equality.py:collect,images`, `tools/split8/screen.py:exact_keys`,
`tools/sk11/capture.py:metadata`. Aliases are possible: file 01 has
529 records but 528 distinct main symbols. No use of a name as launch
identity. No admissions inferred from the crosswalk alone.

`bash tools/burst12/render95.sh EMPTY_DIRECTORY` applies the two
probe-only patches to pinned sources (including the P5a compile
recipe); `tools/burst12/pack.sh` requires bitwise duplicate CPU solves,
link checks, identical libraries across builds and traces under mask.
`projects/hipblaslt/tensilelite/include/Tensile/ContractionSolution.hpp:hasHybridAssignment,hasStaticAssignment`
distinguish the two assignment capabilities; packet evidence will
determine whether a resolved grid is static. No property override.

## C26. Corrected gate release [no timing]

68907707 exit 0. Hash-pinned `tools/burst12/variant.sh` and
`tools/burst12/variant.py:artifacts` verified identical `events.cpp`
and the private header with no module load. Generated jobs still equal
`0926989e2fc:graph/burst12/v-jobs.json` byte for byte. C23 exact command,
`graph/burst12/r12-v2-gate.json`, tag `r12-v2-gate-01`. The original
failed plan remains frozen. No changes to C19 or the C10 decision.

## C27. D21 commands for C0/C21 [before allocation]

**Claim.** Reproduce each original E41 primary, conditionally on a
complete second-machine panel. `graph/edits/codex-burst12-d21.json`.
**Verified CPU only**, B15 `catalog` across A,L3,L4,L5,L6,L7 under
the E41 masked export. Same controls, schedules, inputs, releases,
packet, probe, host and forecast hashes. Only B18's completion,
comparison wording and old deadline differ from B15's dry catalogs.
Bodies 310/2000/2000/2000/1893/384; repeats 33/200/200/202/191/39.
Reread all `data.build.releases` bytes from transport, and checked
`d21_register.py:build_files` on that copy. B3 `libamdhip64.so`
SHA-256 `3c3bfc27c40f43ba2692bebcc2cea65fe3809e7eeef1e94682fa85d16dc0c2c1`.

**Execute if admitted.** C21 cutoff and binding rule. No transfer of
labels. In B15 order with 12 CPUs, `PT_SLURM_NODE` from the qualifying
inventory (pinned again at every submission). Under the E41 export,
`tools/gfx1201_10/cpu.sh ABS/tools/burst11/d21_register.py PANEL ACTION
--inventory TAG --build probes-build --pack probes-check`. Run `gate`,
`aa`, `st` in sequence. `graph/burst12/d12-KEY-ACTION.json`, ptq freeze,
commit, push before each job; KEY lower case PANEL. Then `ptslurm submit
mi300x d12-KEY-ACTION --freeze PLAN -- python3 -B ../../stage/d21.py PANEL
ACTION`; fetch and same masked replay with `--check` after gate and
A/A. Publish A/A floors before the first real timings. S/T `--seal`
→ `graph/burst12/d12-KEY-commitment.json` before any `--check` or
disclosure, only when D3 clear. B15/B18 unchanged primary and separate
conservative counts; no retiming, substitute or incomplete panel score.
Steering please acknowledge this explicit command expansion of C0/C21.

## C28. V forecast [to steering and review; no timing]

`b5fd3f340f2` before 68907729, exit 0. `graph/burst12/v-gates.json`:
48/48 full re-gate, same C19 jobs, no replacements. Static setup and
trajectory predictions in `graph/burst12/v-forecast.json:rows` (two
byte-identical runs), `graph/edits/codex-burst12-v.json`. Run
`python3 -B -m burst12.variant forecast` with the masked environment
of `tools/cpu11/shadow.sh`. `tools/burst12/variant.py:prices` reproduces
W1's native 8 and 1 bills (`tools/cpu11/forecast.py:forecasts,combine`)
and uses `tools/graph_origami/backend.py:close` and
`tools/gfx1201_10/predict.py:endpoint` on 2 and 4. Assert the same
positive path, 33-slot proof, unchanged resident workers, stock cycles,
requested bytes and USO; reprice traffic for each actual order. Setup
cycles are max(issue, 462 × ceil(grid/resident)) when WGM > 1, zero
otherwise. No inference from measured counters. `variant.py:null,score`
apply the identical C4 numeric thresholds separately to J/B and U/N
and the four C10 paired comparisons. No effect-size filtering.

## C29. V timing release [before measurement]

**Predicted** C28 median first-pass log ratios −.033406 for both
J/G and J/H, 0 on both exact nulls. Positive setup 462–7,392 cycles.
`graph/burst12/v-forecast.json` SHA-256
`1d8c6fca6525c5058e47e9c34f73c652c7410cbafde1ec5240eb7c5879cf815d`.
`graph/burst12/r12-v2-timed.json`: C23 execution, one chunk each of all
48 first and all 48 repeat on the same strict C4 binding. Full replay
before advancing. No outcome access before a pushed commitment and D3.

## C30. W reveal: replicated on the second node [to steering and review]

**Measured, same kernels, second node**. D3 open for disclosure at
07:04:19 PST: C20 `72642578ddb`, V forecasts `a064df53e88`, eval12
`d9feeab6da4d` has frozen releases binding each plan, jobs and prices
for FB/K2/LK/SG/ST. `tools/gfx1201_10/cpu.sh tools/burst12/panel.py w
timed --reveal` reproduces the C20 digest before invoking
`tools/cpu11/evaluate.py:evaluate`. R37 V checks acknowledged.

`graph/burst12/w-score.json:contrasts.B/N,comparison`, 96 firsts and
96 repeats, no control veto. Median log(1/8 time) −.038616 first,
−.037866 repeat; median absolute first-repeat difference .003466.
On all firsts the total minus baseline median absolute log errors are
**−.029223 [−.035212, −.022537] vs zero**, **−.023190 [−.028451,
−.016812] vs issue** (paired 95% intervals). Both upper endpoints
negative, C9 passes. `graph/burst12/w-{receipts,trace}.json` and
`graph/burst12/w-labels.jsonl` are the separate C20 artifacts. No fresh
kernel or counter attribution claim and no cross-node time comparison.

## C31. P5 CPU receipt [not a measurement]

`graph/burst12/equality-build.json`: 40623/24/25/27/28/29/30/31/32,
9/9 masked exits 0. 5,378 exact keys, 5,037 records, 5,023 ELF symbols
summed across files (not a global uniqueness claim). 40633 `m12-packets`
exit 0 (`tools/burst12/pack.sh`), 856 S/T queries in duplicate identical
byte streams, all 111111 OK via `tools/burst12/pack95.patch` on
`tools/sk11/pack.cpp:endpoint`. Each of 428 first calls has expected
grid, S 306 tree + 122 parallel with conversion, T 428 tree. CPU only:
still require the complete identity/packet screen and runtime checks.

## C32. ACK requested: P5 transfer claim and commands [before draw]

**Claim.** `notes/codex-gfx950-11.md:P6.2–3`, C15 binding, 428 C14
source singletons. Does F0 beat zero for workspace removal on the same
id75a3 Equality incumbent, **separately** in each native S reduction?
No kernel choice; no price used for selection. No fitted coefficients,
Fp/F2 or service charge, no dtype, floor or tariff transfer. Use P6.3's
preflight and exclusion closure, including both P5a manifests and
trimmed aliases. Check serialized launches (GSU0, USO1, no queue,
unchanged main, schedule, reduction, traversal, pointers, strides,
helper if parallel, grid Lp→L, 256 MiB available→0) twice. Require valid
Origami inputs and costs for both arms; log unsupported separately,
never replace with zero. No filtering by predicted effect. If a frozen
endpoint cannot issue a forecast, disclose abstention, no substitution.

**Seeds fixed now.** Hash UTF-8 `seed|stratum|value` with SHA-256.
After CPU exclusions discard any remaining repeated numeric UID, ELF
symbol, body, stripped code or problem across both strata. Per stratum
seed 1209501 for file order (value `file:NN`) and within file (case ID).
Round robin one per file per round until 48 or exhaustion, cap 12 per
file per stratum. 1209502 combined first order (`all` stratum),
1209503 repeats: lowest ceiling(n/4) per stratum and `all`-ordered
within that selected set. Use fresh processes, fixed order, no swaps.
Commit the draw, prior mask, exclusions, proofs and job hashes. Before
the GPU gate, freeze **and push** F0 (Origami `fixup`, id75a0 analytical
row for 75a3, explicit final grid, `parts=1, sk_tiles=L` for both)
and zero. Independently verify the frozen forecasts, then freeze a
separate receipt and exact GPU plan before submission. No measurement
input to prices. Single admission gate on every pair, then separate
timed first → repeat with all-body barriers, same C13 bus and node.

**Commands.** Masked `python3 -B -m burst12.transfer` in the environment
of `tools/gfx950_11/cpu.sh` (screen, draw, prices, verify); `ptq freeze`
each release, commit and push. `ptslurm submit mi355x m12-eq-PHASE
--freeze PLAN -- python3 -B ../../stage/transfer_gpu.py PHASE` for
PHASE gate/first/repeat with the C13 pin, 2 CPUs, 10-minute limit
and gpu-lock. C13 maximum two further reservations per step on documented
hardware/idle refusal **before payload** only; no retiming. Stop on
failed gate, check in-suite again. Native input gate exact, identical
rows and columns, general, two fills, runtime byte and helper identity,
untimed replay. 8 alternating ABBA/BAAB blocks, 4 warm/48 hot per slot.
Seal complete canonical labels before D3 reveal. No evaluation on an
unverified, incomplete or mixed binding.

**Decision.** P6.3 §7–8 unchanged. On firsts per stratum take the median
of 8 ratios of within-block T and S slot means. Compare median absolute
log error F0 minus zero by paired body bootstrap, numpy default_rng
integers seed 1209504 tree, 1209505 parallel, 10,000 draws, 2.5/97.5
percentiles. Need both upper bounds <0 for transfer, no primary filter
or pooled rescue. Under 32 complete firsts or five files descriptive
only; require complete registered firsts and repeats. Report leave-file-
out and Spearman. Separate sign test vs always slower on resolved firsts
only, exact one-sided discordant binomial, ties for F0 are misses,
zero discordances not evidence. Use actual path mirror A/A and within-
stratum leave-own-out repeat floor, require confirming repeat under 3%,
following `tools/eval10/score.py:resolve` and `tools/perfwave9/score.py:measure`.
Report unresolved mass, gain precision and direction counts. C0 time
limits. No experimental kernels, selector, cross-node timing or retune.

## C33. V commitment [to steering and review; no scores]

`0b7c753d17c` before 68907763 first and 68907770 repeat, both exit 0.
`tools/gfx1201_10/cpu.sh tools/burst12/panel.py v timed --seal` binds
96 processes, `graph/burst12/v-commitment.json`, canonical labels SHA-256
`fa699af294cf4f2d2b3158a8c506dea587f9cdb7bc2edb81b9c6f3af9157dc9e`.
No reread for selection. 68907533 still pending at 07:07 PST.

## C34. V reveal: joint transfer passes [to steering and review]

**Measured.** `73784cd0a54` before disclosure. D3: 07:08:11 PST
`add4d011e7fd`, all five eval12 plan/job/price hashes in frozen releases;
C28 checked again. Reproduce with the C30 reveal command changing `w`
to `v`. `graph/burst12/v-score.json:scores,nulls`, all 48 firsts and
48 repeats; C33 labels exactly reproduced. R41 W replay acknowledged.

| Native edit | Median log time first / repeat | Total minus zero abs log error [95%] | Total minus issue [95%] |
|---|---:|---:|---:|
| 2→1 J/G | −.040120 / −.037767 | −.029238 [−.034784, −.022771] | −.023897 [−.028969, −.017262] |
| 4→1 J/H | −.036400 / −.038436 | −.028205 [−.033693, −.021041] | −.022382 [−.027602, −.016118] |

Both nulls clear C10. J/B and U/N median absolute paired gaps .002445
and .002525, maximum of four median block SDs .010176. **All four**
paired upper bounds below 0. Descriptive first / repeat log ratios:
8→1 −.037292 / −.037206; 8→2 +.001730 / +.000367; 2→4 −.001962 /
−.001199. These small positive-to-positive contrasts despite different
orders are consistent with a shared setup cost, not proof of unique
causality. No support here for inferring VALU or cache work from silent
events. No per-body winner, generalized WGM speed guarantee, or gfx950
effect implied. See `graph/edits/codex-burst12-v.json` for the graph
path and `graph/burst12/v-{receipts,trace}.json` for independent replay.

## C35. Packet and disjointness screen [no prices or draw]

R43 acknowledged. Two identical masked `python3 -B -m burst12.transfer
screen` runs, `graph/burst12/equality-screen.json` SHA-256 `bb25cb89bb66…`.
`tools/burst12/transfer.py:inputs,check_pair` checked 428 S/T pairs,
400 Hybrid and 28 StaticGrid, all **resolved static** per the strict
`tools/sk11/pack.cpp:endpoint` no-dynamic-split guard in C24. Verify
every word, including the six SK slots, zero GSU/SU and USO bit 29,
helper symbol, ABI and geometry. All 122 helper launches use VW4
(`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4550`).
Of 45 non-writable stagger fields, 4 have nonzero *stored* StaggerU.
They are zero on the wire, not grounds for rejection or a hint rewrite
(`ContractionSolution.cpp:1769,2150`, P6.2). No live claims yet.

`transfer.py:expand,excluded,screen`: both P5a masks + stripped code,
56 each on numeric UID, symbol, body and code; 348 problems. No alias
expansion through 5,037 records. Four tree rows in file 07 removed
for shared main bodies; remaining tree 302 in 7 files and parallel 122
in 8 files (61+61 under file caps). This is **before** backend input
checks. D21 68907533 still pending 07:12:59 PST. C27/C32 ACK requested.

## C36. D21 cutoff outcome [to steering and review]

**Allocated before cutoff; hardware refused.** 68907533 started at
07:13:14 PST and ended 07:13:25. The 07:14:33 cutoff guard woke at
07:15:03, observed `exit 1` and stopped; no cancellation or alternate
submission. `sacct -D`: one startup duplicate without Start, one
11-second FAILED allocation. `jobs/d12-inventory/out/receipt.json`
SHA-256 `d12e3ba9dfcd4e72e200172583afdfa790c8ab0a9a415feb12848025c4f15324`.
Node `c901e71d9d8f…`, HIP 70125424, idle. Eight 1002:74a1:00 witnesses,
304 CU, 2,100 MHz max, SPX/NPS1, 750 W but **M3000108, not M3000100**.
SMI 0–2 missing MCLK; 3–7 had 1,100 MHz. Not a D21b binding
(`orchestration/slurm_worker.py:binding,excluded,D21B`). No payload.

**Next under C0/B36.** One final unpinned default typed request only
for this hardware refusal: `ptslurm submit mi300x d12-inventory2`.
No exclusion, list, SKU relaxation, alternate or third request. Same
guards; 12:00 PST initial allocation cutoff. C27 if admitted.

## C37. P5 availability ceiling [to steering and review, no draw]

**Verified CPU.** Masked `python3 -B -m burst12.transfer availability` →
`graph/burst12/equality-availability.json` SHA-256 `645f3e8a8a16…`, all
424 rows, no effect signs or magnitudes used. Both endpoints have
stock and fixup `DBL_MAX`, grid 0 on **207/302 tree, 65/122 parallel**.
`tools/burst12/rates95.py:rejects_hint,endpoint` reproduces each
refusal from the original hints with 16-bit inputs, aligned dimensions
and aspect-conditional exceptions (`aae621c07491:shared/origami/src/origami/gemm.cpp:is_config_feasible`,
`shared/origami/include/origami/types.hpp:639`). Both flags default false.
No replacement of hints, tariff, cost or body. Remaining 95/57 priced,
**24 tree (6 files), 34 parallel (7 files)** after C32 caps. Therefore
the joint transfer claim cannot be established: tree descriptive only.
Request C32 ACK to execute this smaller exhaustive capped draw exactly
as registered. Report all refusals and separate conditional estimates.

## C38. D21 qualifying default inventory and A gate release

68907820, second unpinned default inventory per C36. 07:16:21–26 PST.
**Admitted for timings, not profiling**. Exit 3 = empty event list after
binding (`orchestration/slurm_worker.py:main`, `tools/burst11/d21_register.py:inventory`).
Receipt `7b89e6935f36fa308ef4bca37c88e462b6b8cff12af6e378e6c9e90be7429548`.
First qualifying node `2124a8df25ec…`, not B30. All eight HIP ordinals
on 1002:74a1:00, M3000100, 304 CU, SPX/NPS1, 750 W; idle SCLK
162–173 MHz, MCLK 1,100 MHz, max 2,100 MHz, HIP 70125424, B3 hash
matches. `graph/burst12/d12-a-gate.json`: paired HIP/SMI hashes,
driver and exact B17 files. Same C27 gate command, unmodified release,
310 S/T + 64 cloned A/A. C0 already accepted, untimed only. No other
inventory or alternate submission. Local free space fell from 83 to
62 GiB in seven minutes (own campaign below 1 GiB); keep the 50 GiB
headroom gate and alert steering.

## C39. P5 draw [before forecast release and live gate]

07:24:29 PST C32 ACK and R47 received. C36–38 cutoff, D21b witness and
C35/37 ceilings independently checked by review. The A gate is awaiting
the remaining B17 file transfer; no reservation for a payload yet.
W and V accepted for gfx1201 only. Disk 57 GiB free; 50 GiB gate active.

`python3 -B -m burst12.transfer draw` twice under the C32 mask gave
`graph/burst12/equality-draw.json` SHA-256 `4c926a070df9…`, commands
`a027a62cb5da…` (canonical `tools/perfwave9/panel.py:compact`). C32
seeds. File-limited exhaustion: **24 tree with 6 repeats, 34 parallel
with 9 repeats**, all 58 bodies distinct; first `m12-749b31ddce4b711b`.
No further draw. `tools/burst12/transfer.py:ordered,selection,command`
and `graph/burst12/equality-{screen,availability}.json:rows`. Searching
the local graph plan files for `gfx950` found only `graph/gfx950-11/noise-plan.json`,
covered by the two prior manifests. No current runtime gate assumed.

`tools/burst12/verify95.py:replay` independently reconstructs dimensions,
split, budget, WGM, packet hashes, reduction and inputs for the second
F0 check. `transfer_gpu.py:sequence` uses `tools/perfwave9/worker.py:batch`
one process per case, with strict stop on refusal and in-suite fingerprints.
`transfer_audit.py:replay,seal` verifies timing barriers and complete
packets via `tools/perfwave9/trace.py:validate`. `score95.py:labels,score`
uses the registered within-stratum resolution and paired tests. Each
masked command outputs the file named after the action; `ptq freeze`
the draw, prices, independent verification, each phase plan, receipt
and final label commitment before advancing. 47 focused masked tests
passed (`tools/burst12`, `tools/burst11/test_d21.py`, `orchestration/tests/test_slurm.py`),
including the C36 board refusal, packet and null negatives.

## C40. Equality forecast release [to steering and review; before gate]

`7e961c66144` draw verified from origin. Masked `python3 -B -m
burst12.transfer prices` twice, identical bytes. **Predicted** F0
100(T/S−1), positive means slower: median +23.534868% tree (range
+1.764515 to +47.382159), +203.013701% parallel (+48.741129 to
+444.961170). Zero always 0. F0 predicts slower in 58/58: **no
possible discordance vs always slower**, hence no sign superiority or
gain precision claim. No registered abstentions after C37. No effect
filtering. `graph/burst12/equality-prices.json` SHA-256
`52ec610f5e5b02f0cd98d4e89af08b40c09af79e2ba44b86746106a987e245c1`,
`graph/edits/codex-burst12-equality.json`. F0 static fixup only,
`tools/burst12/rates95.py:hardware,endpoint` at exact final grid and
unchanged recipe; parallel conversion bound separately. No deployment.

## C41. Packet-based forecast verification [before gate]

**Verified.** `8b8e105916c` on origin, `python3 -B -m burst12.transfer
verify` under C32's mask. `graph/burst12/equality-verified.json`
SHA-256 `903c0ac7b9ea…`. Three runs agreed. 116 endpoints matched
input hashes, static fixup and stock cycles, packet digests, traffic,
final grids and registered differences. Second adapter from wire,
same backend; not a second model or an external review. Original
budgets, 24+34, zero and F0 only. No timing. Separate GPU plan next.

## C42. P5 admission [no timing]

After `801d464c73b`, `python3 -B -m burst12.transfer_audit gate`
twice, `graph/burst12/m12-eq-gate.json`. C32 exact GPU command,
58 processes in first order; C13 binding required unchanged. Gates
include both fills on each input pattern and the parallel conversion
where present. A pre-payload hardware refusal is not a launch. No
attempted case will be rerun; require complete replay before timing.

## C43. P5 pre-payload refusal [to steering and review]

R53 C41 independent verification acknowledged. **No GEMM, no gate
or timing.** 40648 after `a8ca02977a5`, two seconds exit 1. C13 node,
75a3:00, 256 CU, SPX/NPS1, 1,400 W, HIP 70253211, SCLK/MCLK 153/2000;
**different allocated PCI bus** (`ca68a4e272b0…` instead of
`cacfd68bf20e…`). Only binding difference. `orchestration/slurm_worker.py:main,execute,check_freeze`
writes `preflight.json` and command hash *before* enforcing exact
binding, correctly rejected before the gate-start ledger or payload.
No batch files. `jobs/m12-eq-gate/out/{preflight,receipt}.json` SHA-256
`94b067c4d21757bdeb13e45fec5c2cbec4c1a6f926aefd010e79dddaec21751e`,
`4f57601dc718ddbbdf2c88d89328fb2e3a25e3d5a04c488d4954c4114f931e42`.
The offline `tools/burst12/transfer_audit.py:prior_refusal` now checks
this preflight ordering, the distinct bus, raw PCI and committed plan.
No change to the driver, runtime qualification or any C42 byte.

**Two pre-payload reservations left under C32.** Single-GPU Slurm
allocation, indexed as visible card 0 for each assignment. No ordinal
override. Will use the exact C42 plan, tags `m12-eq-gate-b` then
`m12-eq-gate-c` only if necessary, spacing attempts by node-level GRES
availability. No re-pin or multi-GPU request. If this bus cannot be
reacquired, report unrun unless steering authorizes a separate
prospective registration with a full new exposed profile on one bus
before any held-out work; never mix. C38 B17 default partition transfer
is still in progress, not a queue delay or a gate result.

## C44. R54 hold and instrument-only contract [ACK requested]

**Stopped after 40648.** R54 is correct about the original audit:
`a8ca02977a5:tools/burst12/transfer_audit.py:capture` would not accept
this as a prior refusal. C43 `44b1e39c7ab` is an **offline audit change**,
not authorization to proceed. No additional P5 reservation, gate,
timing, replacement, change of bus or outcome access. Require explicit
steering and review clearance before C43's proposed next step.

**Proof of zero attempted cases**: `tools/gfx1201_10/cpu.sh -m
burst12.refusal95 m12-eq-gate` → `graph/burst12/m12-eq-gate-refusal.json`
`f6568b1cab9f…`. Exact staged worker matches origin `a8ca02977a5`.
`orchestration/slurm_worker.py:394,397` sets the command hash and writes
preflight. The *actual traceback* in job.log is 398 → 308 → 277,
`ValueError: not the registered measurement`. `binding_matches` (249)
requires equality, and **only** `devices.0.bus_sha256` differs. The
exception is before the gate-start ledger (320) and the sole payload
call (325). No ledger, links, clock file or batches. Replaying `execute`
on that preflight and freeze with all subprocess launches forbidden
reproduces the same exception and **zero calls**. Correct device ID
and revision do not establish the same physical bus.

**Request:** adopt the C43 audit fix for this exact narrow failure.
Keep C42 plan `21875d582bc3…` and its full file set bit for bit. One
`ptslurm submit mi355x m12-eq-gate-b --freeze graph/burst12/m12-eq-gate.json
-- python3 -B ../../stage/transfer_gpu.py gate` on C13, two CPUs. At
most one further `-c` only on documented zero-payload hardware/idle
refusal. No label or hardware-dependent change to commands. Verify every
prior bus-refusal proof and the complete new gate, publish before any
C32 timing. No weakened PCI test, re-pin, new forecasts or retries of
attempted cases. C32 thresholds, clocks and cutoffs unchanged.

## C45. R54 correction, accounting checkpoint and gate health

R54 correction acknowledged: reviewer confirmed C43 `prior_refusal` and
retracted the objection to counting the different assigned bus under
C32. Still no new attempt. 07:36 PST: C13 node allocated 8/8, no
other jobs inspected. Unchanged pin and bytes only. No speculative
GPU dispatch. B17 default transport still underway.

`tools/burst12/account.py:collect,check_rows,audit` with `PYTHONPATH=tools
python3 -B -m burst12.account GROUP` (`native` and `p5` separately,
approved private login from environment) then masked `report`. Controls
only, `sacct -D -Xpn` by owner, names and exact ID set, no active entries
by `squeue`. First snapshot verifies **37 unique allocations**, 30
completed, seven failed including the two commandless profiler exits
3; 68907533 and 68907820 each have an additional unassigned `FAILED`
at Submit, no observations lost or counted twice. 28 local payload
ledger events matched. Refresh after remaining work. `5d3afada18f`
masked `orchestration/bin/ptgate smoke`: 1,560 tests passed across
44 suites, no failures (145 s). C44 refusal remains public evidence.

## C46. Steering ACK and A submission [before D21 payload receipts]

07:40 PST steering and review C44 ACK recorded. C32 unchanged, no
P5 timing before a published verified gate. Node-level GRES currently
fully allocated. Query aggregate availability without inspecting any
other jobs. Do not spend both bounded attempts against the same
known-incompatible allocation. No other PCI bus can enter the test.

**A gate 68907975**, submitted after C38 at `bf716027e75`, pending
07:41 PST on node `2124a8df25ec…`. No alternate or duplicate. All A
assets staged: 90 local byte matches (142,731,316 bytes including the
C38 SDK library), native inventory SDK selector unchanged. `A.json`,
`A.tsv` and the E41 worker transferred ahead of the remaining L files,
not a different manifest. Require full hashes on allocation via
`orchestration/slurm_worker.py:check_freeze`, `tools/burst11/d21.py:runtime`.
Remaining L inputs are not dependencies of A. No inference until
acquisition. C21 final pending/timing cutoffs 14:45/15:00 PST.

## C47. Early handoff [to steering and review, before 08:00 PST]

**Measured:** P6 counter viability C6, D25c C11, W C30 (replication on
96, held firsts and repeats), V C34 (joint pass on 48 disjoint new
incumbents). Static setup attribution only. P5 clocks and launches C18
diagnostic only. **Not measured:** no P5 registered gate or timing,
no D21 A payload; 68907975 pending at 07:51. A scheduler start estimate
beyond this session is not an outcome. No alternate partition or GPU.

**Verified P5 support, not performance.** Group
`graph/burst12/equality-availability.json:rows` by reduction and
`any(hints)`; `equality-draw.json:rows` gives release diagnostics and
`equality-prices.json:rows[id].F0` gives predicted signed percentages.

| S mode | Zero hints priced / all | Nonzero hints priced / all | Draw Hybrid / StaticGrid | K steps divisible by p | Nonzero hints in draw |
|---|---:|---:|---:|---:|---:|
| tree | 18/18 | 77/284 | 22/2 | 23/24 | 17/24 |
| parallel | 25/25 | 32/97 | 24/10 | 27/34 | 13/34 |

Thus neither treating unpriced as zero nor blanket exclusion of hints
reproduces this population. The stock guard is an **applicability**
edge (`graph/edits/codex-burst12-equality.json:availability`), not a
speed prediction. No implication for the rejected bodies. Within the
registered parallel stratum the predicted median pct by p=4/5/6/8 is
+145.535/+181.276/+216.148/+287.669 (n=14/4/6/10); tree p=2/3/4 gives
+23.629/+22.737/+32.034 (15/7/2). Descriptive diagnostics only, no new
tests. C44 proof and C47 are not an Equality verdict. `score95.py:labels,score`
also passed an in-memory constant-ratio exercise and refused missing
rows in each of gate, first and repeat. No synthetic outcomes stored.

## C48. Bound gate requests [to steering and review, 08:20 PST]

R65 acknowledged: C47 is applicability, not performance. Reproduced
C44's **zero-attempt** proof `f6568b1cab9f…` and C42's plan
`21875d582bc3…` byte for byte under the mask (`burst12.refusal95`,
`burst12.transfer_audit gate`); the original worker and 113 input pins
are unchanged. The C13 node reached 8/8 allocated between requests.
Submitted exactly C44's authorized `m12-eq-gate-b` at `13d3129fbc4`:
**40651 PENDING** at 08:19:45 PST, awaiting a release on that node.
No additional request while pending, no assumption about the assigned
bus. A final `-c` is conditional on a **new** proven hardware/idle
refusal before payload, not mere unavailability or an attempted gate.

**D21** `68907975` still PENDING at 08:17:41 PST, all eight GPUs
allocated on the bound node. C27 masked A gate reconstruction exactly
matches the pushed `9b3df78f8f22…` plan. Both `ptq check-frozen`
checks pass. Neither queue observation is a test result. C21/C32
cutoffs remain 14:45 pending, 15:00 measurement, December 18 PST.

## C49. Pending cutoff and accounting checks [no dispatch]

R84–89 acknowledged. No hardware credit for 40651 or 68907975.
**Control plane only**, from `polymorphic-tensile` with the respective
private scheduler set as in C45: `PYTHONPATH=tools python3 -B -m
burst12.account cutoff TAG ID` once at **14:45 PST** for any still
pending panel job. `tools/burst12/account.py:cutoff,no_start` check the
local tag/ID and time, remote ID and absence of batch markers on both
sides of the exact owner, ID, name and PENDING query. The same filters
apply to cancellation. A start takes precedence. A request to cancel
is **not** a terminal receipt. `collect,check_rows,audit` require no
active queue entry and independent accounting: if cancelled, no start,
zero elapsed, no batch markers and no payload ledger entries. A failed
startup duplicate with matching Submit does not count twice. Report
requests separately from allocations. No change to C42 or C27.

**Verified.** At 08:26:22 PST both exact read-only checks passed
(PENDING, no markers); no cancellation. The HIP-linked replay mask
is not used for scheduler transport. Rechecked all 37 C45 rows and
both B50-style historical formats (one cancellation with a duplicate,
one without; added the parsable column terminator). Masked
`tools/burst12/test_account.py` and `test_transfer.py`: 18 passed,
including wrong identity, raced start and incomplete accounting;
`orchestration/bin/ptgate smoke`: 1,569 passed, 44 suites, 171 s.

## C50. D21 transport and base integration [no measurement]

**Verified, 08:34 PST.** The partial B17 transfer had left 39 missing
image/table files and ten L panel files; **none** are dependencies of
A. Checked `d21/stash/d21/panels/{A,L3,L4,L5,L6,L7}.{json,tsv}` and
the union of `build.releases` against the C27 catalogs and their pinned
job files. Local SHA-256 matches for 362 files, 529,822,094 bytes.
Transferred only the 49 missing dependencies (73,697,997 bytes) with
`rsync --ignore-existing --files-from`; `rsync -nri --size-only` now
returns no missing or size-mismatched files on that list of 362. This
is **not** remote hash evidence: `slurm_worker.py:check_freeze` and
`tools/burst11/d21.py:runtime` still require the actual bytes on compute.
No change to the 8,587 commands, A order or binding.

Integrated base `025c04005f2` without changing history. The overlapping
147 freezes are identical; 176 total. Verified the full line multiset
for `orchestration/ledger/ledger.jsonl`: 9,324 common + 28 campaign +
seven base additions, 9,359 total. Pending cutoff timers are local only;
check their per-job `cutoff.lock` on resumption, not just the log. They
must not cancel a started job. No GPU result until receipt verification.

## C51. 09:00 status to steering and review [masked replay]

At `45993b8d192`, `ptq check-frozen` passed for all **17** campaign
entries. Rechecked the C45 set: 37 receipts, all 15 attached plans
byte-identical to the registered source and current tree; all were
committed before job start. `tools/burst11/receipts.py:checked_job`
verified the 13 successful payload jobs (eight timed, four gate, one
counter). The remaining two plans are C23 and C43, not successful
dispatches. All 28 ledger events accounted for. The second pair of
pending requests is separate from these 37.

Masked C30/C34 `panel.py … timed --reveal` on the original private
receipts matched both label streams, traces, receipts and scores byte
for byte. Same for C6/C11 `controls.py {probe,timed} --check` and C18
`profile.py check`. `orchestration/bin/ptgate smoke`: 1,723 passed,
47 suites, zero failures (162 s). Focused `ruff check` clean. R98–100
acknowledged: offline checks give no new hardware or coverage evidence.
Both gate requests still pending at 08:58:25 PST. No other submissions.

## C52. First-results handoff, before 09:30 PST [steering and review]

* **gfx1201:** C6, C11, C30 and C34 reproduced in C51. W on the
  original 96 and V on 48 disjoint incumbents pass their respective
  two and four paired criteria. Graph evidence is for setup cost in
  this regime, not a selection rule or a counter attribution.
* **gfx950:** Exposed C18 only. The graph acquisition record now
  distinguishes the clock/launch controls, the proof of zero attempts
  on 40648 and the unmeasured Equality contrasts. The 58 priced pairs
  have **no** observed deltas. Keep the 272 stock abstentions missing.
* **D21:** C38 inventory and C50 transport are not replication. One
  read-only status timeout was followed by a confirmed PENDING state,
  not a new job. At the 09:20 PST check, both 68907975 and 40651
  were PENDING. No D21 A/A floor, S/T or performance estimate. C49
  limits unchanged. No off-pin or parallel substitute request.

## C53. Product implication for steering S34 [recommendation]

Use the graph to **price a proposed edit, not to enable it**. For the
tested native-Linux gfx1201 single-start incumbents, include statically
decoded per-workgroup setup in the analytical WGM→1 cost: it improved
both comparisons on the 96-body 8→1 replication and on 2→1 and 4→1
for 48 new bodies (C30/C34). That supports a screen, not a guarantee
for an individual kernel. Require a short same-device launch-identity,
correctness and paired performance check before changing a shipped
entry; retain the incumbent if verification fails. Keep **unsupported**
distinct from **predicted zero**: only 152/424 unique gfx950 Equality
pairs had two stock prices (C37), and every capped forecast predicts
slower (C40). The exposed clocks cannot fill that gap. Neither the
pending D21 gate nor P5 supplies a timing comparison yet. Do not carry
these weights, a silent counter interpretation or a deployment decision
to gfx1260 without its own hardware and held-out evidence.

## C54. Final Slurm accounting [owner wind-down, steering and review]

**December 18, 2026, PST.** Steering's 10:54 instruction relayed the
owner's 10:47 stop. It supersedes the 14:45 pending limit **only** for
the two named requests. `tools/burst12/account.py:deadline,cutoff,no_start`
checked the tag/ID on both ends, exact owner, name, ID and PENDING in
Slurm, and no start or batch markers immediately before cancellation.
The same four filters applied to `scancel`. Both cancellations were requested at
11:02:23 PST. No other job was changed. Both cutoff timers exited
without further action. No additional reservation or measurement.

| Panel | Pending tag | ID | Terminal accounting | Verdict |
|---|---|---:|---|---|
| D21 A | `pt-d12-a-gate` | 68907975 | CANCELLED, Start=None, elapsed 00:00:00 | Not run (owner wind-down) |
| P5 Equality | `pt-m12-eq-gate-b` | 40651 | CANCELLED, Start=None, elapsed 00:00:00 | Not run (owner wind-down) |

**Verified twice**, `sacct -D -Xpn` by owner, exact IDs and names;
identical bytes on recheck. Empty campaign queues; no start, log,
receipt or ledger markers on either cancelled request. Scheduler
timestamps are scheduler-local, not workstation PST. The redacted
`graph/burst12/slurm-accounting.json` SHA-256 is
`2c04712b2a365bf47e58b91998fe4328732646f1effcc2eb181ff1716b550bfe`.
Reproduce via C45 `burst12.account native`, `p5`, then masked
`tools/gfx1201_10/cpu.sh -m burst12.account report`. The 22 native and
17 transfer requests give **39 unique IDs: 30 completed, seven failed
(five exit 1, two exit 3), two unallocated cancellations**. The two
additional failed startup rows at Submit are duplicates, not allocations.
All 28 payload ledger events matched. Raw receipts remain private.

**D21:** no A gate, A/A floor, S/T label or primary on any panel. The
8,587 staged commands are not observations. **P5:** C18 exposed
diagnostics stand; 40648's C44 different-bus refusal attempted zero
cases. No successful Equality gate, measured pairs or transfer verdict.
Both graph edits retain their frozen predictions and null measured
deltas. Neither is a model loss, a tie with zero or evidence of parity.

**Final validation.** Workstation masked, `orchestration/bin/ptgate
smoke`: 1,801 passed across 49 suites (180 s). Focused pytest on
`tools/burst12`, `tools/burst11` and `orchestration/tests/test_slurm.py`:
61 passed, including the two-ID deadline rule. `ruff check` clean on
both tool directories and the Slurm transport, worker and tests. All
17 campaign files still pass `ptq check-frozen`; the C54 report and
each graph stop reference replay against the private audit.

## C55. gfx1201 WGM product implication [final handoff]

For native-Linux gfx1201 single-start kernels, use the graph's setup
term to screen a change from WGM 8, 4 or 2 to 1 **on the same incumbent**.
The setup-aware price beat both zero and issue-only error on a second
node for 8→1 (96 original kernels, C30), and for 2→1 and 4→1 on 48
fresh kernels (C34). A change between two values above one retains
the modeled setup work; do not credit it with the same saving
(`graph/edits/codex-burst12-v.json:predicted_delta`). Keep the term
based on static decode: the exposed traffic and VALU events were
silent, not evidence of zero work (C6). Before shipping an edit, check
the actual launch, bitwise correctness and a short paired comparison
on the target device. Otherwise retain the incumbent. This evidence
does not establish a universal setting or a gfx1260 coefficient.
