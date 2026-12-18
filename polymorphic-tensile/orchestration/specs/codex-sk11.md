# Spec: @NAME@ (Codex, max) - phase 11: gfx942 Stream-K (GA4) workspace-removal edge (S28 P2, third extension; exposed first; held-out L15 only if ready)

Why now: S28 P2 extends the frozen interface in this order: operand/output types, then scale/aux ABI, then the
FreeSize and StreamK families. The first two are done (cover11, xcov11, tcov11). gfx942 has about 61,300 GA4
(`_GlobalAccumulation: PartialsBuffer`, Stream-K) solution entries: 35,373 in the 100 StreamK files, 22,419 inside
GridBased files and 3,512 in Experimental. None are inside the frozen interface, which binds static GA2/GA3 only.
codex-gfx950-11 P1b (`945f7980906`, notes/codex-gfx950-11.md on origin/pt/codex-gfx950-11) established from the
shared host source:
- GA4 incumbents are Stream-K with stored GSU 0, and the split is the host's Stream-K decomposition.
- The only same-UID, same-code-object, runtime-argument edit is the **available workspace, ample -> zero**. It is a
  removal, p > 1 -> 1, with separate strata for tree (inline fixup) and parallel (plus a conversion kernel).
  There is no symmetric 1 -> 2.
- Origami's `static_region_model` can bill a resolved static pair (F0 only; no pressure clock for Stream-K).
Phase 11's sign wins were all removals, so this removal-only edge is worth pricing. The MI300X pool is the instrument
we trust; build the edge here first (gfx950 is phase 12).

Read: notes/codex-gfx950-11.md P1b and tools/gfx950_11/ga4.py (merge origin/pt/codex-gfx950-11 read-only to reuse
them); notes/claude-steer-11.md S24 (D27, D27a) and S1; notes/codex-eval11.md (registration, gates, P7, the untimed
identity preflight E74-E78); notes/codex-tcov11.md D27 predicate binding (tools/tcov11/predicates.py);
tools/graph_origami/extensions.py (`static_region_model`); orchestration/specs/practices.md; orchestration/bin/ptpool,
ptq and ptgate. Phase-11 files live on their owners' branches: `git fetch origin`, then
`git show origin/pt/<owner>:polymorphic-tensile/<path>`, or merge those branches read-only.

Standing rules apply (_common.md NORTH STAR, practices.md): incumbent kernels only, no retuning, no brute-force search,
no substitution, Origami never for selection (only as the backend for graph edge-weight deltas: delta = Origami(after
edit) - Origami(before edit) on the same incumbent kernel); structural edges fixed; constants from specs or
microbenchmarks, never fitted to evaluation sets; freeze predictions (commit + push hash) before any timing; held-out
panels kernel-disjoint from calibration; launch identity from the serialized launch, never kernel names; no host or
cluster names in tracked files (hosts only via untracked ~/pt-local/compute.md); never print secrets; never
develop/upstream; push only pt/@NAME@. MI300X work only on the 8x pool through orchestration/bin/ptpool (per-GPU lock,
750 W cap; record power cap, clocks and SKU) in chunks of at most 10 minutes with a HOLD check before each, at most 5
minutes while a frozen forecast waits for timing, and yield at once to eval11's HOLD (D19). No workstation GPU, no
second Slurm cluster (codex-burst11 owns it), no MI355X cluster (codex-gfx950-11 owns it). rocprofv3 never on the
workstation. Disk (D22a): keep at least 50 GB free on the workstation (`df -B1G --output=avail /` before every build,
download or capture); keep builds on the pool, not here. Use the consolidated tools (bin/ptgate smoke, bin/ptq, ledger
tool) and keep the gate green. Claim-and-command contract agreed with claude-steer-11 (via
sessions/@NAME@/ORCHESTRATOR.md and your notes) before each pool experiment. Never end a round just to wait for
steering. Commit-reveal (P7): you make no forecast on phase-11 panels other than your own and never read held-out
labels; record every kernel you time by identity so held-out panels can be kernel-disjoint from it.

Tasks (in order; each ends at its done criterion):
1. Census (CPU). Classify every gfx942 GA4 entry by family and file: Hybrid or StaticGrid; tree or parallel geometry
   under ample workspace at batch 1; strict USO1 and the capability cuts in P1b; every serialized problem predicate
   bound (D27). Report the supply for the removal edit (native p > 1 under stock ample workspace) by stratum.
   Done: census JSON and a note with counts and refusal reasons, in cover11's format.
2. Edit and packets (CPU, HIP masked). For a few exposed incumbents in each stratum, serialize the launch under ample
   vs zero workspace. Show the same UID, code object and main; p > 1 -> 1; workspace bytes; launch count; and any
   refusals. The live top1 under ample workspace must be the incumbent, and the zero-workspace launch must keep it.
   Done: packet witnesses and unit tests. Post the claim before task 4.
3. Price (CPU). `static_region_model` F0 before and after (the delta) and the zero arm on the task-1 supply.
   Dynamic and unresolved cases abstain, with the reason. Done: deterministic prices and tests.
4. Exposed timing (pool). At most 100 exposed bodies across both strata, S vs T, with a per-GPU A/A floor, through the
   consolidated worker. Done: exposed effect sizes, the noise floor and the exposure list.
5. Held-out L15, only if tasks 1-4 pass by 03:15 PST. Propose it to steering and eval11. Suggested primary F0 - zero
   on GA4 removals, pass iff the upper 95% bound < 0, strata as secondaries; seeds 9421115/11015 unless eval11 says
   otherwise. It must be kernel-disjoint from your task-4 exposures. eval11 registers and times it (P7); you forecast.
6. Deliver notes/@NAME@.md: a phase-12 P4 plan (Stream-K edge on gfx942, then its gfx950 transfer with
   codex-gfx950-11's plan), with supply, prices, measured noise and what failed.

Deadlines: task-2 claim by 2026-12-18 01:45 PST; first results 02:30; L15 proposal by 03:15; DONE by 05:30
(steering's verdict cites your notes). Keep STATUS.md (Phase/Done/Next/Blockers/Last-updated/Summary) current, commit
and push at least every 30 minutes; run orchestration/finalize-history.sh @NAME@ before DONE.
