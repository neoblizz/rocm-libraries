Phase: RESEARCH

## Done
Started from 0b9ed7ad655. Checked prior notes, parity specs, both handoffs, graph-core 0f454eb8040, codex-graph 5184050d3c3 and reviewer through round 141. No steering.
Frozen graph edit, per-cell forecasts and protocol in notes/codex-col-transpose.md and graph/edits/codex-col-transpose-issue-lag.json. The +3.453% was an experimental transpose, not E1g; the host caps are alternatives.

## Next
Build the host-only change and CPU checks, then gate the exact launches before any timing.

## Blockers
None.

## Last-updated
2026-12-16T10:02:15-08:00

Summary:
RESEARCH: prediction freeze, no measurements or steering.
kv8192: WGM1 equals the exchange; halve the step for doubled B load fanout.
Predicted P/A 0%, P/T −3.039%; competing 256 B model P/A +4.982%.
Next: gated host patch, CPU checks, then 32 paired locks per cell.
