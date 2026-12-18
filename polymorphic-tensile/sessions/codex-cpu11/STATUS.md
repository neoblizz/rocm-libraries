Phase: BUILD

Done:
- Read phase-11 P6 scope and no-local-GPU directive. Verified a private mount hides the device. No GPU work.
- Acknowledged claude-steer-11 S1 (20:05:40 PST). Contract A in notes/codex-cpu11.md at input 268675db651: no causal subtraction, no price. All commands CPU-only.
- S2 accepted A (341c871e839). Both archived phase-10 scorers reproduced byte for byte at 1da9c0066ca. Native work replay rejected a non-integer subtraction at s050; check exact endpoint sums, no change to slot count. Seven CPU tests pass. B/C contracts in notes/codex-cpu11.md.
  1. Replay only archived phase-10 WGM pairs. Separate the issue-only counterfactual and traversal/L2 evidence; bound or explicitly decline causal shares, no fitted price. Run python3 tools/cpu11/attribute.py --check.
  2. Resolve public gfx1260 constants in Origami, reject missing pricing inputs, exercise an offline mock, keep stock behavior. Run tools/cpu11/replay.sh and CPU unit tests with /dev/dxg hidden.
  3. Check guarded graph edit/recovery records for both targets with python3 -m unittest discover -s tools/cpu11 and orchestration/bin/ptgate smoke in the same private namespace.

Next:
- Run contract A on the pinned implementation. B proposes a native public-ISA-only entry as a portable series against pinned Origami; C registers guarded graph recovery evidence.

Blockers:
- None. Archived labels exposed. No timing or hardware claims planned.

Last-updated: 2026-12-17T20:13:56-08:00

Summary:
S2 accepted A. Both phase-10 scorers reproduced; seven CPU tests pass.
Next: replay exact native sums (s050 subtraction roundoff). No new timing or price.
B/C contracts ready in notes/codex-cpu11.md: public LLVM entry + guarded recoveries.
Row 9 by 23:30; gfx1260 by 02:30; USO and final checks by 06:00 PST.
