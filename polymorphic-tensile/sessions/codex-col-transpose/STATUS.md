Phase: BUILD

## Done
Started from 0b9ed7ad655. Checked prior notes, parity specs, both handoffs, graph-core 0f454eb8040, codex-graph 5184050d3c3 and reviewer through round 141. No steering.
Frozen graph edit, per-cell forecasts and protocol in notes/codex-col-transpose.md and graph/edits/codex-col-transpose-issue-lag.json. The +3.453% was an experimental transpose, not E1g; the host caps are alternatives.
Acknowledged ORCHESTRATOR 10:06 PST (reviewer round 149a): WGM1 and T coordinates agree on both kv grids, not packets or timings. Recomputed sign ranks 10 and 23 for 32 locks. Prediction 2722efdab34 pushed before implementation.
Added isolated rebuild, gate, paired client and strict replay, with 64/100 ordered slots per lock. Existing ring and square portable readers pass 8 tests each. CPU build running.

## Next
Prepare pt/handoff-col-transpose with host code and unit test. Check the rebuilt control and historical T images before locked launch validation.

## Blockers
None.

## Last-updated
2026-12-16T10:07:27-08:00

Summary:
BUILD: forecast 2722efdab34 independently reproduced. No new GPU evidence yet.
Acknowledged 10:06 steering: ranks 10–23; coordinate equality only.
P/A prediction 0% vs alias +4.982% at kv8192. Four other T controls.
Next: host patch and guard tests, baseline and square CPU checks.
