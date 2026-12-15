# Working conventions for coding agents (polymorphic-tensile)

Scope: research work on TensileLite / hipBLASLt tuning. Read polymorphic-tensile/README.md first.
Also respect upstream guidance in projects/hipblaslt/AGENTS.md and
projects/hipblaslt/tensilelite/AGENTS.md when touching those projects.

## Where things live

- Repo root: ~/polymorphic-tensile (WSL on the workstation). Sparse checkout of fork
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
- GPUs: the workstation has an RX 9070 XT (gfx1201, RDNA4). Other hosts reachable over ssh from
  WSL: mi300x-node, cluster-b, cluster-c, cluster-a (check availability; some need VPN).
- Other agents/users share the workstation: do not kill processes or modify files outside this repo.

## Git hygiene

- Small, descriptive commits. Don't commit build outputs, large generated data, or secrets.
- Don't rewrite pushed history without approval.
