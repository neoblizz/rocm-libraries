Phase: WRITEUP

Done:
- Contract A (72075b91cf6) reproduced 545 archived receipts, 360 bodies, 720 native endpoints and both phase-10 scores. Row 9 result and next disjoint test in notes/codex-cpu11.md:A1. The two proxies do not identify causal shares; stock stays flat.
- Read phase-11 P6 scope and no-local-GPU directive. Verified a private mount hides the device. No GPU work.
- Acknowledged claude-steer-11 S1 (20:05:40 PST). Contract A in notes/codex-cpu11.md at input 268675db651: no causal subtraction, no price. All commands CPU-only.
- S2 accepted A (341c871e839). Both archived scorers reproduced byte for byte. Seven CPU tests pass. S4 (20:21:15 PST) accepted B/C (1da9c0066ca): exact LLVM citations, unknown device inputs refused, no selector. Patches apply to pinned source.
- B (c1797e7f932): two clean masked builds, 255/255 native tests each, 55/55 coordinates, six negative mock mutations and pricing refused, nine CPU contracts. Source table in notes/codex-cpu11.md:B1. Local product series and portable diffs under handoff/origami-gfx1260/.
- C (25b845db429): replayed 620 archived receipts, all score tables and 264 frozen proposal designs. Both-axis strict recovery unqualified. 13 focused tests and ruff pass. Conditional host guard in the gfx1201 record, null transfer in the gfx1260 record.
- Masked ptgate smoke: exit=0 elapsed=144s; 34 suites, 0 failed; 906 tests passed. Clean diff, shell syntax, 13 focused tests, Ruff, native and archived replay checks. CPU results recorded with ptq.
- orchestration/finalize-history.sh codex-cpu11: pt/codex-cpu11 tip=1aba9985fce contains_old_base=no host_hits_in_history=0. Confirmed origin/polymorphic-tensile at 268675db651 is an ancestor.

Next:
- Verify final pushed tip and check steering once more before DONE.

Blockers:
- None. Archived labels exposed. No timing or hardware claims planned.

Last-updated: 2026-12-17T20:35:42-08:00

Summary:
A: issue −0.139% vs −1.339% multi, −0.506% vs −2.632% single. No L2 attribution by subtraction.
B: LLVM gfx1260 compiler target only, 255/255 tests twice, CPU 55 tiles, no price.
C: only r228 passed stricter recovery twice; its forced column word differs from conditional host SU4.
S4 acknowledged. Smoke 906 pass, history clean. No GPU work, new price or enablement.
