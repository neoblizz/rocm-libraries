# polymorphic-tensile: common instructions for every session (session name: staggeru)

You are an autonomous engineer/scientist working unattended on the user's workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/staggeru. Nobody will answer questions
mid-run: make reasonable decisions, record them, keep going.

## Project goal
Introduce a new optimization into TensileLite/hipBLASLt's existing tuned kernel stack *analytically* instead of by
brute-force retuning. Model the tuning-parameter space as a graph (parameters, validity constraints, dependencies, and
how they affect performance) so we can predict which solutions a change affects and how to re-tune them with minimal
measurement.
- Case study 1 (now): remove StaggerU from the RDNA libraries (needed for deterministic RL: zero logP difference; the
  belief is that StaggerU makes numerics run-to-run/shape dependent; verify that rather than assume it) and adjust
  tuning so there is no performance regression, with minimal benchmarking.
- Case study 2 (later): add work-stealing / Stream-K to the MI300X (gfx942) library without regressions.
- Product end goal: produce good gfx1260 libraries without brute-force tuning.

## Repo map
- hipBLASLt: projects/hipblaslt ; TensileLite: projects/hipblaslt/tensilelite
- Shipped logic YAMLs: projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/<arch>
  (RDNA: gfx1103, gfx1150-1153, gfx1170/1171, gfx1200, gfx1201, gfx1250; also gfx950, aquavanjaram=gfx942)
- Project folder: polymorphic-tensile/ (README.md, AGENTS.md, CLAUDE.md, notes/, orchestration/, sessions/)
- Compute: local GPU = 1x RX 9070 XT gfx1201, ROCm 7.2. Remote hosts: untracked ~/pt-local/compute.md only.

## First, read
1. Every AGENTS.md / CLAUDE.md / .claude/ / .cursor/ rules / skills docs in the repo that relate to hipblaslt or
   tensilelite (find them: `git ls-files | grep -iE 'AGENTS.md|CLAUDE.md|\.claude/|\.cursor/|SKILL.md'`).
2. polymorphic-tensile/README.md, AGENTS.md, CLAUDE.md and all of polymorphic-tensile/notes/*.

## Working rules
- STATUS.md: create and keep current polymorphic-tensile/sessions/staggeru/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/staggeru` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/staggeru` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/staggeru/ and commit only summaries.
- The local GPU is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (listed in ~/pt-local/compute.md) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

## Steering and confidentiality
- At every checkpoint, check polymorphic-tensile/sessions/staggeru/ORCHESTRATOR.md (untracked; may appear at any time).
  If present, it is steering from the orchestrator and overrides this spec where they conflict. Acknowledge it in STATUS.md.
- Confidential details stay out of tracked files (same as shared/stinkytofu/harness/HARNESS.md rule 4): no host names,
  ssh aliases, internal URLs, usernames, or IPs in anything you commit. Host-specific info lives only in the untracked
  ~/pt-local/compute.md (read it when you need remote compute). Refer to machines generically ("the local gfx1201
  workstation", "an MI300X node") in notes.

## Existing harnesses and models to reuse (read before designing your own)
- polymorphic-tensile/notes/existing-agentic-flows.md (inventory of the repo's agent docs).
- projects/hipblaslt/harness/{HARNESS.md, ab.md, PROFILING.md}: the A/B and profiling methodology. Follow PROFILING.md
  for any performance measurement.
- shared/stinkytofu/harness/{HARNESS.md, compare.md, clone.md, state.md, ab.md}: compare flow. Key practice: do a CPU
  assembly diff first to find which kernels a change actually alters; run GPU A/B only on those kernels.
- shared/origami: the analytical GEMM solution-selection model already in the repo. It is the natural base for our
  analytical model; prefer extending it over inventing a parallel one.
- Upstream PR ROCm/rocm-libraries#17802 "gfx950 Equality StaggerU=0 conversion + SU0 retune merge" is close to case
  study 1 on gfx950. Read it with: `GH_TOKEN=$(gh auth token -u neoblizz) gh pr view 17802 -R ROCm/rocm-libraries` (and
  `gh pr diff`; never print the token; do not switch the global gh account).
- Upstream branches (remote "upstream"): vmijovic/streamk-rdna-findings (docs/campaign-archive: gfx1100 Origami
  distillation + Stream-K campaign reports) and users/davidd-amd/tensilelite-streamk-ws-fix. Read with
  `git fetch upstream <branch>` then `git show` / `git diff` without checking them out.

---

# Spec: staggeru (research)

## Objective
Deep dive into StaggerU and its neighbors (StaggerUStride, StaggerUMapping, any WorkGroupMapping / GlobalSplitU /
GSU algorithm / StreamK interactions) so we know exactly what removing it from the RDNA libraries means, whether it
actually affects numerics, and how to re-tune affected solutions analytically with minimal benchmarks.

## Questions to answer (with path:line citations)
1. Semantics: what does StaggerU do in the generated kernel (start offset of the unroll/K loop per workgroup, wrap
   logic, how stride/mapping are computed, which kernel args/SGPRs it uses, runtime vs compile-time parts, how the
   host side sets the stagger value — check hipBLASLt/TensileLite host code for staggerU kernel args too).
2. Numerics: does StaggerU change the order of K-dimension accumulation? Reason it through: if each workgroup still
   accumulates the full K range but starting at a different offset (rotated), floating-point summation order changes,
   so results can depend on the stagger value — and the stagger value can depend on workgroup id / problem size.
   Determine whether the result is run-to-run deterministic (same shape, same kernel) and whether it differs across
   shapes/batches/solutions for the same row. Contrast with GSU (multiple workgroups on K with atomics or a
   reduction kernel) and StreamK which may be the real non-determinism sources. Report truthfully; design a tiny
   numerical experiment (to be run by the baseline session) that would confirm it.
3. How to disable: is there a global/codegen switch, a solution parameter value (StaggerU: 0), library-logic edits,
   or a runtime env/flag? What happens to kernels (code size, VGPR/SGPR usage, instruction scheduling) when disabled?
   Is it cheap to regenerate only those kernels?
4. Statistics: for each RDNA arch (gfx1103, gfx1150-1153, gfx1170/1171, gfx1200, gfx1201, gfx1250) — number of logic
   files, solutions, fraction with StaggerU != 0, value distribution of StaggerU/StaggerUStride/StaggerUMapping,
   correlation with tile size, depth-U, GSU, data type, and transpose layout. Do the same for gfx942/gfx950 briefly
   for contrast. Put a reusable script in polymorphic-tensile/tools/staggeru_stats.py (outputs to ~/pt-data/staggeru/).
5. Performance theory: why does StaggerU help (channel/bank conflicts on memory controllers / TLB / MALL partition
   camping when many WGs read the same K-offset concurrently)? Which shapes/layouts benefit most? On RDNA4 (gfx1201)
   what memory-system facts (channels, interleave granularity, L2/MALL) matter? Cite sources (code comments, docs,
   commit messages; web public docs allowed).
6. Analytical re-tuning plan: propose how to remove StaggerU and pick replacement settings without full retuning,
   e.g. (a) classify affected solutions by predicted sensitivity (stride pattern of K-reads vs channel interleave),
   (b) for each class pick candidate compensating params (WorkGroupMapping, swizzle, tile shape, PrefetchGlobalRead,
   different solution from the same logic file that has StaggerU=0) using the param graph, (c) a minimal benchmark set
   (representative shapes per class) to calibrate, (d) acceptance test (no regression > X% on a defined shape set,
   bitwise determinism checks). Estimate the number of benchmarks needed vs brute force.

## Deliverables
- polymorphic-tensile/notes/staggeru.md (answers to all questions, verified vs hypothesis marked).
- polymorphic-tensile/tools/staggeru_stats.py + compact summary table in the note.
- A short "experiment requests" section for the baseline/bench session (exact GEMMs and what to compare).

## Done criteria
All six questions answered with citations; stats for gfx1200/gfx1201 at minimum, ideally all RDNA archs; plan
written; committed, pushed; STATUS.md Phase: DONE. No benchmarking in this session (CPU-only analysis is fine).

## Addendum (orchestrator): build on prior work
- PR ROCm/rocm-libraries#17802 (gfx950 StaggerU=0 conversion + SU0 retune merge) is required reading: summarize its
  method (how solutions were converted, what was retuned, how they validated "no regression", tooling used, results),
  cite files, and design the RDNA plan as an adaptation of it (what carries over, what differs for gfx1200/gfx1201).
- Use shared/origami as the analytical selection model in your re-tuning plan where it fits.
- Measurement plan must follow projects/hipblaslt/harness (ab.md, PROFILING.md) and the stinkytofu compare flow: first a
  CPU assembly diff (generate kernels with StaggerU as shipped vs StaggerU=0 for the RDNA logic) to identify which
  kernels actually change; only those go to GPU A/B. If generating a handful of kernels on CPU is feasible, do it for a
  few representative gfx1201 solutions and report the diff (CPU-only; no GPU).
- Also read vmijovic/streamk-rdna-findings and users/davidd-amd/tensilelite-streamk-ws-fix for related RDNA findings.
