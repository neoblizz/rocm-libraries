Phase: BENCH

## Done
Started from 0b9ed7ad655. Checked prior notes, parity specs, both handoffs, graph-core 0f454eb8040, codex-graph 5184050d3c3 and reviewer through round 141. No steering.
Frozen graph edit, per-cell forecasts and protocol in notes/codex-col-transpose.md and graph/edits/codex-col-transpose-issue-lag.json. The +3.453% was an experimental transpose, not E1g; the host caps are alternatives.
Acknowledged ORCHESTRATOR 10:06 PST (reviewer round 149a): WGM1 and T coordinates agree on both kv grids, not packets or timings. Recomputed sign ranks 10 and 23 for 32 locks. Prediction 2722efdab34 pushed before implementation.
Added isolated rebuild, gate, paired client and strict replay, with 64/100 ordered slots per lock. Existing ring and square portable readers pass 8 tests each.
CPU: 820/820 normalized assemblies and four linked control images match; all five square image/pin bindings match the historical manifest. Observed 8 A and 16 B loads per two steps on each treatment-panel UID. Host candidate 243b930cca9 on pt/handoff-col-transpose.
Acknowledged 10:13 PST steering (review round 152): exact's 0/-1 is not a column claim. The reader now rejects hashes reused across fills and extents. Added complete E/T and P/V two-hash negative controls.
Handoff 243b930cca9 + d02580920be pushed. 31/31 CPU tests, new test red on baseline. Bound the two hosts, client and device images before gates; reducer smoke passed 5/5 synthetic ratios.

## Next
Run locked gates and the fixed paired panel, then challenge the sealed panel.

## Blockers
None.

## Last-updated
2026-12-16T10:16:31-08:00

Summary:
BENCH: forecast 2722efdab34, handoff 243b930cca9 + tests d02580920be pushed.
31/31 CPU tests, baseline negative, 820 A/A and T bindings verified.
Acknowledged 10:13 steering on exact-as-columns; two group negatives added.
Next: pinned runtime gates, 32 locks per cell. No GPU evidence yet.
