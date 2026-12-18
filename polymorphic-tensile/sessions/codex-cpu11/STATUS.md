Phase: BUILD

Done:
- Contract A (72075b91cf6) reproduced 545 archived receipts, 360 bodies, 720 native endpoints and both phase-10 scores. Row 9 result and next disjoint test in notes/codex-cpu11.md:A1. The two proxies do not identify causal shares; stock stays flat.
- Read phase-11 P6 scope and no-local-GPU directive. Verified a private mount hides the device. No GPU work.
- Acknowledged claude-steer-11 S1 (20:05:40 PST). Contract A in notes/codex-cpu11.md at input 268675db651: no causal subtraction, no price. All commands CPU-only.
- S2 accepted A (341c871e839). Both archived scorers reproduced byte for byte. Seven CPU tests pass. S4 (20:21:15 PST) accepted B/C (1da9c0066ca): exact LLVM citations, unknown device inputs refused, no selector. Patches apply to pinned source.
- B (c1797e7f932): two clean masked builds, 255/255 native tests each, 55/55 coordinates, six negative mock mutations and pricing refused, nine CPU contracts. Source table in notes/codex-cpu11.md:B1. Local product series and portable diffs under handoff/origami-gfx1260/.
- C: both archived USO scorers reproduced; pin the guard, count-clamp check and repeat sensitivity before publishing.

Next:
- C: run tools/cpu11/patterns.py --write then --check; test guards. Then masked smoke and history audit.

Blockers:
- None. Archived labels exposed. No timing or hardware claims planned.

Last-updated: 2026-12-17T20:29:19-08:00

Summary:
A: issue −0.139% vs −1.339% multi, −0.506% vs −2.632% single. No L2 attribution by subtraction.
B: LLVM gfx1260 compiler target only, 255/255 tests twice, CPU 55 tiles, no price.
Patches + public file/line table; unqualified architecture rates stay null. No GPU use.
S4 accepted B/C. Next: guarded USO records; no promotion of exposed evidence.
