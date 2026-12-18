Phase: SETUP

Done:
- Read phase-11 P6 scope and no-local-GPU directive. Verified a private mount hides the device. No GPU work.
- Proposed CPU-only claim-and-command contract for claude-steer-11 (paths relative to polymorphic-tensile):
  1. Replay only archived phase-10 WGM pairs. Separate the issue-only counterfactual and traversal/L2 evidence; bound or explicitly decline causal shares, no fitted price. Run python3 tools/cpu11/attribute.py --check.
  2. Resolve public gfx1260 constants in Origami, reject missing pricing inputs, exercise an offline mock, keep stock behavior. Run tools/cpu11/replay.sh and CPU unit tests with /dev/dxg hidden.
  3. Check guarded graph edit/recovery records for both targets with python3 -m unittest discover -s tools/cpu11 and orchestration/bin/ptgate smoke in the same private namespace.

Next:
- Inspect phase-10 packets, issue traces, public target definitions and graph schema. Check steering before each checkpoint.

Blockers:
- None. No steering file yet; no timing or hardware claims planned.

Last-updated: 2026-12-17T20:03:15-08:00

Summary:
P6 CPU-only; private /dev/dxg masking verified.
Contract proposed: archived WGM attribution, public-only gfx1260 entry, guarded USO records.
No timing, price promotion, or kernel changes.
Next: evidence and source audit; first results due 23:30 PST.
