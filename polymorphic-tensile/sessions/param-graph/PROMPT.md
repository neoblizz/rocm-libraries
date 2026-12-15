# polymorphic-tensile: common instructions for every session (session name: param-graph)

You are an autonomous engineer/scientist working unattended on the user's machine the workstation (WSL Ubuntu 22.04) inside a
git worktree of github.com/neoblizz/rocm-libraries (sparse checkout), on branch pt/param-graph. Nobody will answer questions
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
- Compute: polymorphic-tensile/notes/compute.md. the workstation GPU = 1x RX 9070 XT gfx1201, ROCm 7.2.

## First, read
1. Every AGENTS.md / CLAUDE.md / .claude/ / .cursor/ rules / skills docs in the repo that relate to hipblaslt or
   tensilelite (find them: `git ls-files | grep -iE 'AGENTS.md|CLAUDE.md|\.claude/|\.cursor/|SKILL.md'`).
2. polymorphic-tensile/README.md, AGENTS.md, CLAUDE.md and all of polymorphic-tensile/notes/*.

## Working rules
- STATUS.md: create and keep current polymorphic-tensile/sessions/param-graph/STATUS.md with exactly these headings:
  Phase (one of SETUP, RESEARCH, BUILD, BENCH, WRITEUP, DONE, BLOCKED), Done, Next, Blockers, Last-updated (date -Is).
  Keep the five most important lines at the bottom (a short "Summary:" block) because the orchestrator reads only the
  last 5 lines. Update it at every checkpoint.
- Checkpoint often: commit with clear messages and `git push -u origin pt/param-graph` at least every ~30 minutes
  of work and whenever a deliverable lands. Before pushing, `git pull --rebase origin pt/param-graph` if it exists remotely.
  Never push to develop or to other branches; never force-push. Only commit files under polymorphic-tensile/ unless the
  spec explicitly says to change library code.
- Durable findings go in polymorphic-tensile/notes/*.md (the files named in your spec). Every factual claim about code
  must cite path:line (or path + symbol). Distinguish verified facts, measurements, and hypotheses explicitly.
- Scripts go under polymorphic-tensile/tools/ (or the path your spec names), runnable, with a usage line at top.
- Keep large generated data out of git (> ~5 MB): write it under ~/pt-data/param-graph/ and commit only summaries.
- GPU on the workstation is shared: any GPU work must run via `polymorphic-tensile/orchestration/gpu-lock.sh <cmd>`; check
  `rocm-smi --showuse` first; no long runs if another process is using it. Research sessions do not benchmark.
- Remote hosts (mi300x-node, cluster-a, cluster-b, cluster-c) via `ssh -o BatchMode=yes` only if your spec asks; use Slurm where present.
- Do not read or print secrets or credential/config files (~/.claude/settings.json, ~/.codex/*, ~/.ssh/*, tokens).
- Do not touch other tmux sessions, other worktrees, or processes you did not start. Other bots share this machine.
- Be truthful: if the evidence contradicts the premise of the spec, say so in the notes and STATUS.md.
- When all deliverables meet the done criteria, write a final summary in STATUS.md, set Phase: DONE, commit and push.

---

# Spec: param-graph (research)

## Objective
Build the first version of the TensileLite tuning-parameter graph: an inventory of solution/tuning parameters, their
definitions, defaults, validity constraints, the kernel-generation code paths each touches, and the dependencies /
co-variation between them, plus tooling to measure how each parameter is actually set in the shipped logic per arch.

## Tasks
1. Inventory parameters: find where solution parameters are declared and defaulted in tensilelite (e.g. Common/
   globalParameters, validParameters, defaultSolution / defaultBenchmarkCommonParameters, Solution / SolutionStructs
   assignDerivedParameters, KernelWriter*, Components/). For each parameter: name, where defined (path:line), default,
   allowed values, derived-from / derives, rejection rules (where a solution is rejected and why), and which codegen
   files/functions read it.
2. Edges: classify relations as (a) hard constraint (rejection rule), (b) derivation (param computed from others),
   (c) codegen coupling (both read in the same code region / one changes behavior of the other), (d) empirical
   co-variation in shipped logic (from step 3). Each edge carries evidence (path:line or statistic).
3. Write polymorphic-tensile/tools/logic_param_stats.py: parse logic YAMLs under asm_full/<arch> (they are large;
   stream/libyaml CLoader, multiprocessing ok), extract per-solution parameter values, and emit per-arch distributions
   (counts per value), plus pairwise co-occurrence/mutual-information for the top parameters. Output CSV/JSON to
   ~/pt-data/param-graph/ and commit only compact summaries. Run it for gfx1200, gfx1201, gfx1250, gfx1151, gfx942
   (aquavanjaram) and gfx950 at minimum.
4. Emit polymorphic-tensile/notes/param-graph.md (human readable: method, parameter table grouped by subsystem —
   tile/macro-tile, depth-U, global read/local read/LDS, prefetch, GSU/StreamK/WorkGroupMapping/StaggerU,
   store/epilogue, ISA/arch features — key constraints, notable per-arch differences, open questions) and
   polymorphic-tensile/graph/param-graph.json (nodes: {id, subsystem, default, values, defined_at, codegen_refs};
   edges: {src, dst, kind, evidence}). Include a small script or notes on how to query it (e.g. "what does StaggerU
   touch?").
5. Highlight specifically everything relevant to StaggerU (and its neighbors) and to Stream-K / work-stealing, since
   those are the two case studies.

## Done criteria
- param-graph.md, graph/param-graph.json, tools/logic_param_stats.py committed and pushed; stats run for the archs above.
- >= 80% of parameters in the validParameters-style table covered, each with a definition location.
- STATUS.md Phase: DONE with summary.
No benchmarking in this session.
