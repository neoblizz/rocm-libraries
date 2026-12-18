# Spec: @NAME@ (Codex, max) - phase 11: gfx950 (MI355X) transfer groundwork (S28 P5a; CPU first; no held-out timing)

Why now: phase 11 has no test of the forced-split price on a new device (GF on gfx1201 ended descriptive only, S19).
S28 P5 is the gfx950 transfer. The allowed MI355X Slurm cluster had no idle node at 2026-12-17 23:57 PST, so a
scored panel tonight is unlikely. Your job is to make a phase-12 held-out gfx950 panel registration-ready.

Read ~/pt-local/compute.md (untracked: use only the allowed MI355X Slurm cluster listed there; the forbidden/retired
cluster stays banned), shared/origami/include/origami/hardware.hpp (gfx950 constants and PCI chip-id variants),
notes/claude-steer-10.md S27-S28, notes/claude-steer-11.md S1 and S19-S21, notes/codex-add11.md (G1: the gfx1201
Origami price path, your closest precedent), notes/codex-eval11.md (registration, gates, timing kit),
notes/codex-burst11.md (ptslurm, the Q1 node guard, SDK on compute), orchestration/libsample/.

Phase-11 files live on their owners' branches (claude-steer-11, codex-eval11, codex-add11, codex-cover11,
codex-xcov11, codex-tcov11, codex-burst11): `git fetch origin`, then `git show origin/pt/<owner>:polymorphic-tensile/<path>`,
or merge those branches into yours (read-only; never push to them) when you need their tools.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no brute-force search,
no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after
edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; constants from specs or
microbenchmarks, never fitted to evaluation sets; freeze predictions (commit + push hash) before any timing; held-out
panels kernel-disjoint from calibration; launch identity from the serialized launch, never kernel names; no host or
cluster names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never
develop/upstream; push only pt/@NAME@. Cluster work: ssh -o BatchMode=yes to the login node and Slurm only
(sbatch/srun; nothing heavy on the login node; builds and runs on compute nodes); never touch other users' jobs; at
most one pending job of ours at a time; jobs of at most 10 minutes so they can backfill. No MI300X pool use and no
workstation GPU use (S19 D25: no held-out timing on the workstation; you need none). rocprofv3 never on the
workstation. Disk (D22): check `df -B1G --output=avail /` before every build or download; start only with >= 4 GiB
free, stop under 1 GiB; keep toolchains and builds on the cluster (at most 1 GB on the workstation). Use the
consolidated tools (bin/ptgate smoke, bin/ptq, ledger tool) and keep the gate green. Claim-and-command done contract
agreed with claude-steer-11 (via sessions/@NAME@/ORCHESTRATOR.md and your notes) before each experiment. Never end a
round just to wait for steering. Commit-reveal (P7): you make no forecast on any registered phase-11 panel and never
read held-out labels; everything you time is exposed calibration, recorded by kernel identity so a phase-12 panel
can be kernel-disjoint from it.

Tasks (in order; each ends at its done criterion):
1. Census (CPU). gfx950 logic files in the tree: GridBased first, then Equality; list the Origami, Range and the
   128cu/id75a3/id75a8 variant directories separately. Keys, and which files the frozen phase-11 interface binds as
   is (types, scale/aux ABI), and the GA2/GA3 supply for the forced split edit S -> T (S = automatic split; T = GSU 1
   if S > 1 else 2; strict USO1; protected batch-1 launches), by direction. Done: census JSON + note with counts and
   refusal reasons, in cover11's format.
2. Price (CPU). Origami's analytical gfx950 path on the incumbent for F0, F2, F2+GA3 and zero (Fp only if a gfx950
   clock profile exists from specs or microbenchmarks; otherwise declare it unavailable). Reuse add11's G1 code path.
   Determine which gfx950 constant variant (PCI chip id) the MI355X nodes report. Done: deterministic prices on a
   small exposed control set, with unit tests.
3. Access and inventory (MI355X cluster). One inventory job: SKU, CU count, power cap, clocks, partition mode, ROCm
   and HIP version, rocprofv3 availability, opaque node binding (the Q1 guard pattern). Done: receipt, or a
   documented refusal.
4. Build (compute nodes only). hipBLASLt/TensileLite for gfx950 with --logic-filter limited to the files task 1
   selects; record versions and hashes. Done: artifacts plus one untimed correctness run on an exposed control, or a
   documented blocker.
5. Optional, only after 3-4: a few exposed GA2/GA3 controls timed S vs T on one node with an A/A floor, to size
   noise and effects for phase 12.
6. Deliver notes/@NAME@.md: a phase-12 P5 plan with a registration-ready panel design (strata, supply, primaries
   F0 - zero on GA3 and (F2+GA3) - F0 on GA2 additions; seeds left to the evaluator), node needs and the measured
   noise.

Deadlines: first results 2026-12-18 01:30 PST, DONE by 2026-12-18 05:30 PST (steering's verdict cites your notes).
Keep STATUS.md (Phase/Done/Next/Blockers/Last-updated/Summary) current, commit and push at least every 30 minutes; run
orchestration/finalize-history.sh @NAME@ before DONE.
