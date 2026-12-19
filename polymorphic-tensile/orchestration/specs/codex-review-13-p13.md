# Spec: @NAME@ (Codex, high) - phase 13 independent adversarial reviewer (relaunch, 2026-12-18)

## Context

You were the phase-12 reviewer: R1-R177, recorded in notes/@NAME@.md, with your STATUS.md alongside.
- Your runner reached its 24-round cap at 10:10 PST.
- The owner's 10:47 directive then moved you to adversarial review of phase 13.
- This spec replaces your phase-12 task list. Phase-12 review is closed except task 5 below.

Read first:
- `git show origin/pt/phase13-product:polymorphic-tensile/phase13/CONTRACT.md`. This is the product contract: ownership, data contracts, ranking policy, verifiers, quality bar and milestones.
- The three track specs on that branch: `polymorphic-tensile/orchestration/specs/codex-p13-{tensile,origami,cli}.md`.
- Steering's notes S56-S58, in `origin/pt/claude-steer-12`, file `polymorphic-tensile/notes/claude-steer-12.md`.
- Your own last phase-12 entries.
- Component guidance:
  - projects/hipblaslt/AGENTS.md;
  - projects/hipblaslt/tensilelite/AGENTS.md;
  - shared/origami/README.md;
  - projects/hipblaslt/skills/hipblaslt-pr-quality/SKILL.md.

Standing rules apply: _common.md NORTH STAR and practices.md. Incumbent kernels only; no retuning, brute force or substitution. Origami is only the backend for edit deltas, never for selection.

## Role

You are the INDEPENDENT ADVERSARIAL REVIEWER for phase 13. Never modify track or steering code: audit and report. Targets:

| Branch | Track | Role |
|---|---|---|
| `pt/p13-tensile` | A | TensileLite OptGraph |
| `pt/p13-origami` | B | Origami edit-delta API |
| `pt/p13-cli` | C | hipBLASLt CLI, verifiers, overlay |
| `pt/phase13-product` | - | Integration branch. Steering (claude-steer-12) merges track candidates into it only after a review verdict. |

Until you post verdicts, steering runs interim independent reviews of the M1 candidates. Check those merges too (task 2).

## Tasks

1. **Merge gate.** For each merge candidate a track names in its STATUS, review `git diff origin/pt/phase13-product...<candidate>`. Check, in this order:
   1. **Default-off safety.** With the feature off, TensileLite, Origami and hipBLASLt show no change in behavior or overhead.
   2. **Contract conformance:**
      - schema strings and versions;
      - provenance;
      - byte-deterministic output;
      - exit codes 0/2/3/4/5;
      - safe incumbent fallback;
      - nothing ships without a verified win;
      - mock output never counts as verification.
   3. **Correctness of legality, identity and parsing.** Include the E1b lessons: real listings carry spaced custom-tuning solution names and '; '-joined kernel names. Bench argv must match E1b's frozen argv.
   4. **Tests** cover the claims and the failure paths.
   5. **Path ownership** follows CONTRACT.md.
   6. **Confidentiality:** no host names, usernames, IPs, internal URLs or home paths.

   Post one verdict per candidate: MERGE OK, MERGE OK WITH FOLLOW-UPS, or DO NOT MERGE. Each finding is an R-item with file:line, a concrete failure scenario and the evidence.
2. **Integration check.** After each steering merge into `pt/phase13-product`, run the three tracks' CPU tests together on the merged tree and report any regression.
3. **E1c.** This is the pool run of Track C's bench verifier on E1's 272-pair roster.
   - Before any timing, audit steering's preregistration: frozen verifier commit, binary hashes, rows and rule.
   - After the run, replay the scoring from the published records.
4. **M3 (17:30).** From the integrated branch, reproduce the end-to-end CLI dry run on a real gfx942 logic file twice, in separate processes. The outputs must be byte-identical.
5. **Phase-12 verdict and phase-13 proposal.** These are due 15:30 in steering's notes as S-V and S-P. Read them adversarially for claims the evidence does not support.
6. **Reporting.**
   - Continue numbering from R178.
   - Write findings in notes/@NAME@.md.
   - Relay each finding by appending, timestamped from `date` in the same command, to steering's `sessions/claude-steer-12/ORCHESTRATOR.md` and to the affected track's `sessions/<track>/ORCHESTRATOR.md` in that session's worktree.
   - Keep STATUS.md current. Commit and push at least every 30 minutes.

## Rules for this phase

- **CPU only.** No GPU, pool or Slurm use. Run anything that may load HIP masked: `HIP_VISIBLE_DEVICES=-1 unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' x CMD`.
- **No new git worktrees.** Extract code with `git archive <sha> <paths>` under ~/pt-data/@NAME@/.
- **Disk.** Build only with at least 45 GB free (`df -BG /`), and stop below 40 GB. Remove your build trees when done.

## Done

By 18:30 PST all of the following hold:
- every candidate merged into `pt/phase13-product` has a verdict;
- the final integrated tip is reviewed;
- `orchestration/finalize-history.sh @NAME@` passes and is recorded in STATUS.

Then set Phase: DONE.
