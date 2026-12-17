# Working conventions for coding agents (polymorphic-tensile)

Scope: research work on TensileLite / hipBLASLt tuning. Read polymorphic-tensile/README.md first.
Also respect upstream guidance in projects/hipblaslt/AGENTS.md and
projects/hipblaslt/tensilelite/AGENTS.md when touching those projects.

## Read the existing agent instructions first

Before building, testing, benchmarking, or changing hipBLASLt/TensileLite code, read the existing
agent guidance (inventory and summaries: polymorphic-tensile/notes/existing-agentic-flows.md):

1. AGENTS.md (repo root): where guidance and skills live.
2. projects/hipblaslt/AGENTS.md (+ AGENTS_reference.md): build (invoke build, --logic-filter), tests, PR conventions.
3. projects/hipblaslt/tensilelite/AGENTS.md (+ AGENTS_reference.md): tuning pipeline, modules, test commands.
4. projects/hipblaslt/harness/HARNESS.md, ab.md, PROFILING.md: verification order (CPU asm A/B before GPU),
   perf measurement rules, shared-machine and confidentiality rules.
5. shared/stinkytofu/harness/compare.md and clone.md (read with git show origin/develop:<path>): asm comparison, sparse-clone caveats.
6. projects/hipblaslt/TESTING.md and tensilelite/TESTING.md: what CI does and does not measure.
7. projects/hipblaslt/skills/hipblaslt-pr-quality/SKILL.md before proposing any upstream change.

Reference those files rather than copying them. Where they conflict with this file, the component
docs win for component matters; project-specific rules here win for polymorphic-tensile workflow.

## Where things live

- Repo root: ~/polymorphic-tensile (WSL on the local workstation). Sparse checkout of fork
  origin = neoblizz/rocm-libraries; upstream = ROCm/rocm-libraries.
- Work branch: polymorphic-tensile. Never commit to or push develop.
- All project artifacts (notes, scripts, analysis) go under polymorphic-tensile/
  unless a change to library/generator code is required; keep such changes minimal and documented.
- Push only to the fork (origin). Do not open PRs against ROCm/rocm-libraries
  without explicit approval from Muhammad.

## Research discipline

- Verify, don't assume: confirm parameter names, defaults, and meanings from the
  source (TensileLite code, logic YAMLs) and cite file paths/lines in notes.
- Separate facts (measured or read from code) from hypotheses; label hypotheses.
- Prefer analytical reasoning and small, targeted measurements over large sweeps.
  Record every benchmark: host, GPU/arch, ROCm version, commit, command, result.
- Keep a running log in polymorphic-tensile/notes/ (one file per topic or dated log).
- Do not claim performance results that were not measured.

## Environment

- Coding agents on the workstation: Claude Code (claude) and Codex (codex), both configured
  to use the AMD LLM gateway (llm-api.amd.com). They need the AMD VPN connected.
- GPUs: the workstation has an RX 9070 XT (gfx1201, RDNA4). Remote GPU hosts (MI300X, MI355X, MI210 pools) are
  listed only in the untracked ~/pt-local/compute.md (check availability; some need VPN).
- Other agents/users share the workstation: do not kill processes or modify files outside this repo.

## Git hygiene

- Small, descriptive commits. Don't commit build outputs, large generated data, or secrets.
- Don't rewrite pushed history without approval.

## Table of contents (2026-12-17, practices.md)
- North star and standing rules: orchestration/specs/_common.md (top).
- Practices: orchestration/specs/practices.md.
- Commands: orchestration/bin/ptpool (GPU pool, per-GPU lock, detached workers, nogpu mode), orchestration/bin/ptq
  (ledger, scoreboard, freeze), orchestration/bin/ptgate (smoke tier, short output), orchestration/launch.sh (PT_EFFORT).
- Library-scale sample: orchestration/libsample/ (sample_logic.py, libsample_worker2.py, freeze.json).
- Current state: notes/decisions.md (latest entries), orchestration/ledger/ledger.jsonl.
- Dead ends: fitted semi-analytical edge weights did not beat the zero predictor on magnitude (phases 3-7); see notes.
