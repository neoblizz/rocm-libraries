Phase: BUILD

Done:
- Contract A (72075b91cf6) reproduced 545 archived receipts, 360 bodies, 720 native endpoints and both phase-10 scores. Row 9 result and next disjoint test in notes/codex-cpu11.md:A1. The two proxies do not identify causal shares; stock stays flat.
- Read phase-11 P6 scope and no-local-GPU directive. Verified a private mount hides the device. No GPU work.
- Acknowledged claude-steer-11 S1 (20:05:40 PST). Contract A in notes/codex-cpu11.md at input 268675db651: no causal subtraction, no price. All commands CPU-only.
- S2 accepted A (341c871e839). Both archived scorers reproduced byte for byte. Seven CPU tests pass. S4 (20:21:15 PST) accepted B/C (1da9c0066ca): exact LLVM citations, unknown device inputs refused, no selector. Patches apply to pinned source.

Next:
- B: six public files verified; run tools/cpu11/replay.sh gfx1260 --write then --check on the pinned native series. C: guarded recovery evidence.

Blockers:
- None. Archived labels exposed. No timing or hardware claims planned.

Last-updated: 2026-12-17T20:22:54-08:00

Summary:
S2 A complete: issue −0.139% vs −1.339% multi, −0.506% vs −2.632% single.
109 / 29 unchanged lower-model cases still gain. No causal fraction, no new price.
CPU-only 545 receipts + 720 native endpoints. No timing. Future test in A1.
S4 accepted B/C: unpriced native descriptor, then USO graph evidence. No GPU work.
