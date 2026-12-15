# Existing agentic flows and instructions in the hipBLASLt / TensileLite space

Survey of the agent guidance, skills, harnesses and agent-relevant workflows that already exist in
rocm-libraries, as of fork branch polymorphic-tensile (based on develop 9adc6cf). Paths are relative
to the repo root. Items outside the sparse checkout were read with
git ls-tree -r --name-only origin/develop and git show origin/develop:<path>.

How to search without widening the sparse checkout: do not run git grep over history or the whole
tree in a partial clone (it downloads missing objects one by one; see shared/stinkytofu/harness/clone.md).
Use git ls-tree and git show, or search the working tree.

## Summary: what to read first

1. projects/hipblaslt/AGENTS.md and projects/hipblaslt/AGENTS_reference.md: build and test entry points.
2. projects/hipblaslt/tensilelite/AGENTS.md and tensilelite/AGENTS_reference.md: the three-phase
   tuning pipeline, test commands, supported targets.
3. projects/hipblaslt/harness/HARNESS.md, ab.md, PROFILING.md: how an agent verifies a change
   (CPU asm A/B first, GPU perf A/B only where asm differs), measurement rules, confidentiality rule.
4. shared/stinkytofu/harness/compare.md and clone.md: exact tier-1 asm comparison procedure; sparse-clone git caveats.
5. projects/hipblaslt/TESTING.md (performance and tuning-coverage sections) and tensilelite/TESTING.md.
6. projects/hipblaslt/skills/hipblaslt-pr-quality/SKILL.md: review rules, including a worked StaggerU example.

## A. Agent guidance files

### AGENTS.md (repo root)
- What: entry point for agents in the super-repo. Maps where guidance lives (component AGENTS.md,
  skills/, .github/instructions/), describes the layered PR-quality skills, and has a skill catalog.
- Tells agents: start with the guidance closest to the files you change; component guidance wins;
  prefer repo scripts, TESTING.md and pre-commit; never post to GitHub/Jira for someone without
  showing the exact text; never weaken tests to get CI green; default branch develop, branch naming
  users/<github-username>/<branch-name>.
- Relevance: index of everything below. The catalog lists tensilelite-mutation-rerun under hipBLASLt.

### projects/hipblaslt/AGENTS.md (CLAUDE.md is a symlink to it)
- What: hipBLASLt agent guide. CLAUDE.md -> AGENTS.md (git mode 120000).
- Tells agents:
  - Runtime flow: hipblasLtMatmul -> hipblaslt.cpp -> rocblaslt_mat.cpp -> tensile_host.cpp ->
    TensileLite host -> lazily loaded code objects; kernel chosen per size from heuristic logic files.
  - Build: run invoke build from projects/hipblaslt, e.g. invoke build -ca gfx942; flags include
    -f/--logic-filter to scope the device-library build (e.g. -f 'gfx942/Equality/*'), -t no-tensile.
  - Gotchas: host-only builds cannot run matmul; rebuild hipblaslt-test after editing clients/tests/data YAML;
    full device-lib builds are slow, use --logic-filter.
  - Conventions: SPDX license headers on new files; Conventional Commit PR titles; PR body template with JIRA ID line.
  - Points to harness/HARNESS.md for verification order and to tensilelite/AGENTS.md before editing codegen.
- Relevance: build commands for any experiment that rebuilds a library with modified logic.

### projects/hipblaslt/AGENTS_reference.md
- Raw cmake build, cmake presets (hipblaslt host-only, gemm-libs device-only, tensilelite, rocisa),
  test commands (cmake --build build --target tensilelite-device-libraries, then hipblaslt-test),
  HIPBLASLT_TENSILE_LIBPATH must point directly at the dir with TensileLibrary_lazy_<arch>.dat,
  known_bugs.yaml mechanism.

### projects/hipblaslt/tensilelite/AGENTS.md (CLAUDE.md is a symlink to it)
- What: TensileLite agent guide.
- Tells agents:
  - Three-phase workflow: BenchmarkProblems (generate candidates, build with rocisa, benchmark) ->
    LibraryLogic (pick best kernel per size, write heuristic logic YAML/MsgPack) -> ClientWriter.
    Entry point tensilelite/bin/Tensile.
  - Key modules: KernelWriter.py (assembly emission), SolutionStructs/Solution.py (parameter
    validation and properties), Contractions.py (problem taxonomy incl. stream-k), Common/
    (global parameters, architecture tables), Components/, create_library/.
  - rocisa: C++ assembly module, invoke rocisa for editable install; staleness check on _rocisa.so.
  - Gotchas: tox -e unit vs tox -e py3 (client build); two test trees (tensilelite/Tests YAML tests vs tests/ C++ gtest).
- Relevance: Solution.py and Common/ are where tuning parameters and their validity rules are defined,
  the starting point for building the parameter graph. LibraryLogic is the "tuning" step we want to replace analytically.

### projects/hipblaslt/tensilelite/AGENTS_reference.md
- Test commands (tox -e py3 -- tensilelite/Tests -m common; tox -e unit; running a single YAML),
  custom cmake, lint, make co to rebuild assembly from tensile-out without rerunning,
  scripts/memwatch.py for device-library build memory, cmake options, supported targets:
  gfx900, gfx906, gfx908, gfx90a, gfx942, gfx950, gfx1010-1012, gfx1030, gfx1100-1102, gfx1200/1201, gfx1250.
  Note: gfx1260 is not listed, and no file under projects/hipblaslt or shared mentions gfx1260.

## B. Verification harness (agent workflow)

### projects/hipblaslt/harness/HARNESS.md
- Applies to projects/hipblaslt/** incl. tensilelite. Says only how to verify a change; component docs win.
- Rules for every task: fetch origin develop at start and report new commits touching files in scope;
  outward actions (push, PR, tracker) only when the developer says so; respect other users of shared
  machines (stop if a resource is held, SIGTERM before SIGKILL); confidentiality (see below);
  optional private database via $HARNESS_DB; the A/B flow is a default the developer may override;
  mind memory (cap parallelism, one heavy job at a time, never build baseline and candidate at once).
- Confidentiality rule 4: no host names, ssh aliases, internal URLs, hardware-specific bug notes or
  machine-specific thresholds in tracked files, logs, results or notes. Check before pushing.
  (Our notes/compute.md and AGENTS.md mention machine names; review before anything goes upstream.)
- Read-when table points to shared/stinkytofu/harness/{compare,state,clone,DATABASE,MAINTAINING}.md.

### projects/hipblaslt/harness/ab.md
- A/B flow for changes that produce asm. Phase 1 targeted A/B (does the change work), phase 2
  regression A/B over the whole perf set.
- Tier 1 CPU: asm A/B with TensileLite --cpu-only, baseline vs candidate; identical asm means identical
  performance, skip GPU. Tier 2 GPU: only for inputs where tier 1 differs; check correctness before perf;
  a difference of at least one SD needs human review.
- Pattern check against database entries; snapshot (.ambr) golden discipline.
- Relevance: directly useful for StaggerU removal. Removing StaggerU changes generated asm, so tier 1
  can cheaply enumerate which kernels/configs change at all, and tier 2 is then limited to those.
  For logic-only tuning changes (choosing a different existing solution) asm does not change, so the
  A/B flow does not apply as written; say so and use normal tests/benchmarks.

### projects/hipblaslt/harness/PROFILING.md
- Required fields of a tier-2 result: baseline_commit, candidate_commit, gpu, runtime/driver version,
  clocks, repeat_count, noise_sd, benchmark_set, pattern_check_result.
- Exclusive GPU; compare in the same time window on the same GPU at the same clocks; measure noise SD fresh;
  validate correctness with NumElementsToValidate before timing; benchmark the set together; SQTT capture
  with rocprofv3 --att.

### shared/stinkytofu/harness/ (referenced by the hipBLASLt harness; outside sparse checkout)
- compare.md: tier-1 procedure. Tensile --cpu-only --gpu-targets <arch> <yaml> <workdir>; label
  normalization (random label hashes); tools/ab-compare.py; baseline-vs-itself check; ROCISA_BACKEND
  (stinkytofu vs rocisa) must match the layer edited; separate worktrees and venvs for baseline and
  candidate. Phase 2 inputs: perf YAMLs under
  projects/hipblaslt/tensilelite/tensilelite/Utilities/tensile_generator/perf_yamls/<variant>/{maf,mab,medium};
  ask the developer which variant. In this tree perf_yamls only has gfx1250 (46 files) and gfx1250_96wgp (11).
- clone.md: sparse/partial clone caveats (fetch may print bad tree object from background gc; verify FETCH_HEAD; no git grep over history).
- state.md: progress.md is an append-only handoff log between sessions; results.json and progress.md are gitignored and may hold confidential info.
- Also HARNESS.md, ab.md, DATABASE.md, MAINTAINING.md for StinkyTofu itself.

## C. Skills

### projects/hipblaslt/skills/hipblaslt-pr-quality/SKILL.md (+ prose-style-context.md)
- Overlay on rocm-pr-quality (base lives in ROCm/TheRock). Scope: projects/hipblaslt/** and shared/stinkytofu/**.
- Notable rules: regression tests must run in shared CI; test levels C++ unit -> TensileLite pytest ->
  client/API -> integration -> perf; .ambr characterization goldens (classify the red, surgical updates,
  ADR for behavior changes, stable-arch gfx908/gfx90a/gfx942 golden changes are a regression signal);
  device/arch coverage for codegen changes; hazard-safety change class for stinkytofu waits/scheduling;
  stale-base on high-coupling files (KernelWriter*.py, SGPR lifetime, Components/*) requires rebase and re-run;
  validator-vs-data coupling (Common/GlobalParameters.py allow-list vs YAML fixtures); waiver W-TUNE for tuning-only PRs.
- Worked example: PR #7796 "StaggerU for TDM" merged on a stale base after #7750 changed
  KernelWriterAssembly.py, causing a gfx1250 compile fault. Illustrates coupling around StaggerU.
- Relevance: if changes are ever proposed upstream, follow this; the coupling notes matter for StaggerU edits.

### projects/hipblaslt/skills/tensilelite-mutation-rerun/ (SKILL.md, references/, scripts/)
- Offline mutation testing (mutmut) to find gaps in TensileLite characterization coverage. Opt-in, not a gate.
- Relevance: low for our goals; useful only if we need to judge how well characterization tests pin codegen behavior.

### .github/instructions/hipblaslt-pr-quality.instructions.md (outside sparse checkout)
- Copilot code-review instructions, applyTo projects/hipblaslt/** and shared/stinkytofu/**; points at the skill above.

### Other skills in the repo (not hipBLASLt-specific)
- skills/worktree-venv: per-worktree Python venv; referenced by the tier-1 compare procedure.
- skills/split-to-stack, skills/therock-local-build, skills/github-ci-pr-quality.
- Other projects' agent docs (projects/hipdnn, projects/miopen, rocKE, rocblas .cursorrules) exist but do not govern hipBLASLt.

## D. StinkyTofu (instruction scheduler / hazard passes used by TensileLite codegen)
- shared/stinkytofu/AGENTS.md, CLAUDE.md, src/transforms/asm/dag/AGENTS.md, .claude/skills/{stinkytofu-guide,worktree-venv},
  .cursor/skills/add-logical-ir-instruction. Relevant only if a change touches scheduling/hazards of generated asm.
- shared/rocroller/AGENTS.md points to docs/ai-rules.md.

## E. Tuning workflows and tooling (not written for agents, but they are the existing tuning flow)

- projects/hipblaslt/tensilelite/tensilelite/Utilities/tensile_generator/README.md: config generator
  (beta). From hipBLASLt logs (HIPBLASLT_LOG_MASK=32) generate tuning YAMLs, run bin/Tensile, merge results
  with Utilities/merge.py --no_eff into library/.../Logic/asm_full/<arch>/... This is the brute-force tuning loop.
- projects/hipblaslt/utilities/geko/: GEKO GEMM Kernel Optimizer; Ductile genetic-algorithm backend or
  exhaustive TensileLite grid search; dense search; benchmark mode.
- projects/hipblaslt/utilities/QuickTune/: offline per-workload tuning with hipblaslt-bench from captured logs.
- projects/hipblaslt/docs/how-to/how-to-use-hipblaslt-offline-tuning.rst, how-to-use-hipblaslt-tuning-utility.rst,
  use-logging-heuristics.rst.
- shared/origami/: "Analytical Solution Selection for GEMM Kernels"; predicts and ranks candidate
  configurations. Not in the sparse checkout. TensileLite has src/OrigamiOLC.cpp. Highly relevant as an
  existing analytical model to compare against or build on (read shared/origami/README.md via git show).

## F. Testing strategy docs
- projects/hipblaslt/TESTING.md: PRs are not benchmarked; perf is measured nightly outside the repo
  (gfx950 only, about 76.8k problems); no clock pinning in that lane; tuning coverage is measured by hand;
  build-time validation of library logic via TensileLogic --check-all (chip IDs, matrix instructions,
  work-group shapes, XCC mapping); kernel corpus testing.
- projects/hipblaslt/tensilelite/TESTING.md: unit vs characterization tests, logic-corpus consistency tests,
  build-time logic validation.
- Relevance: no perf gate exists, so any "no regression" claim needs our own controlled measurement
  following PROFILING.md. Logic validation is a cheap CPU check for modified tuning data.

## G. Branches and PRs (upstream ROCm/rocm-libraries)
- Upstream has about 4900 branches; 87 are copilot/*. Agent-related names include claude/charming-hypatia-g3um77,
  users/kkyang/harness-session-hook, users/amd-jmahovsky/cccl_ai_skills, users/yraparti/update_agents.md.
  Not inspected in depth.
- PR #15543 (merged): harness(hipblaslt/stinkytofu): add an agent verification harness. PR #8254 (merged):
  hipBLASLt PR Quality skill overlay. PR #10686 (merged): tensilelite mutation rerun skill. PR #7128 (merged):
  AI agent guidance files for hipblaslt/tensilelite.
- Relevant to case studies (branch/PR names only, content not reviewed):
  - StaggerU: open PRs #17802 (gfx950 Equality StaggerU=0 conversion + SU0 retune merge), #16958 (emit no
    stagger code when stagger is always 0), #15552, #17723, #14784, #16060; merged #17615, #16169
    (turn StaggerU off under uniform summation order). #17802 is close to our case study 1 (remove StaggerU and retune).
  - Stream-K / work-stealing: many branches, e.g. users/davidd-amd/tensilelite-streamk-ws-fix,
    vmijovic/streamk-rdna-findings (contains docs/campaign-archive with gfx1100 tuning-campaign reports on
    Origami catalog distillation and StreamK; research records worth reading).

## H. Not found
- No .claude/, .cursor/, .codex/ directories or copilot-instructions under projects/hipblaslt, tensilelite,
  projects/hipblas-common, cmake, or the repo root (copilot guidance is in .github/instructions/).
- No agent instructions specific to gfx1260.
