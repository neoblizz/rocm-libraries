Phase: BUILD

Done:
- Contract A (72075b91cf6) reproduced 545 archived receipts, 360 bodies, 720 native endpoints and both phase-10 scores. Row 9 result and next disjoint test in notes/codex-cpu11.md:A1. The two proxies do not identify causal shares; stock stays flat.
- Read phase-11 P6 scope and no-local-GPU directive. Verified a private mount hides the device. No GPU work.
- Acknowledged claude-steer-11 S1 (20:05:40 PST). Contract A in notes/codex-cpu11.md at input 268675db651: no causal subtraction, no price. All commands CPU-only.
- S2 accepted A (341c871e839). Both archived phase-10 scorers reproduced byte for byte at 1da9c0066ca. Native work replay rejected a non-integer subtraction at s050; check exact endpoint sums, no change to slot count. Seven CPU tests pass. B/C contracts in notes/codex-cpu11.md.
  1. Replay only archived phase-10 WGM pairs. Separate the issue-only counterfactual and traversal/L2 evidence; bound or explicitly decline causal shares, no fitted price. Run python3 tools/cpu11/attribute.py --check.
  2. Resolve public gfx1260 constants in Origami, reject missing pricing inputs, exercise an offline mock, keep stock behavior. Run tools/cpu11/replay.sh and CPU unit tests with /dev/dxg hidden.
  3. Check guarded graph edit/recovery records for both targets with python3 -m unittest discover -s tools/cpu11 and orchestration/bin/ptgate smoke in the same private namespace.

Next:
- B: native public-ISA-only entry as a portable series against pinned Origami; C: guarded graph recovery evidence. Continue CPU work while checking steering.

Blockers:
- None. Archived labels exposed. No timing or hardware claims planned.

Last-updated: 2026-12-17T20:17:22-08:00

Summary:
S2 A complete: issue −0.139% vs −1.339% multi, −0.506% vs −2.632% single.
109 / 29 unchanged lower-model cases still gain. No causal fraction, no new price.
CPU-only 545 receipts + 720 native endpoints. No timing. Future test in A1.
B/C proposed: public LLVM entry by 02:30, guarded USO graph and final checks by 06:00.
