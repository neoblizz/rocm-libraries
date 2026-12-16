Phase: BENCH

## Done
Started from 0b9ed7ad655. Checked prior notes, parity specs, both handoffs, graph-core 0f454eb8040, codex-graph 5184050d3c3 and reviewer through round 141. No steering.
Frozen graph edit, per-cell forecasts and protocol in notes/codex-col-transpose.md and graph/edits/codex-col-transpose-issue-lag.json. The +3.453% was an experimental transpose, not E1g; the host caps are alternatives.
Acknowledged ORCHESTRATOR 10:06 PST (reviewer round 149a): WGM1 and T coordinates agree on both kv grids, not packets or timings. Recomputed sign ranks 10 and 23 for 32 locks. Prediction 2722efdab34 pushed before implementation.
Added isolated rebuild, gate, paired client and strict replay, with 64/100 ordered slots per lock. Existing ring and square portable readers pass 8 tests each.
CPU: 820/820 normalized assemblies and four linked control images match; all five square image/pin bindings match the historical manifest. Observed 8 A and 16 B loads per two steps on each treatment-panel UID. Host candidate 243b930cca9 on pt/handoff-col-transpose.
Acknowledged 10:13 PST steering (review round 152): exact's 0/-1 is not a column claim. The reader now rejects hashes reused across fills and extents. Added complete E/T and P/V two-hash negative controls.
Handoff 243b930cca9 + d02580920be pushed. 31/31 CPU tests, new test red on baseline. Bound the two hosts, client and device images before gates; reducer smoke passed 5/5 synthetic ratios.
Locked gates passed 5/5 before timing. kv8192 P observed 01200001/08010001, 365/366143595750346751, 512x128. All column arms bitwise; A/N sensitive and repeatable. Both coordinated exact-as-columns mutations now fail closed on actual gates.
Reviewer 154a confirmed 0/43 corruptions admitted. Structural pattern and CPU-only matcher validated against merged graph IDs and exact forecasts, with an extra clamp-boundary exclusion for unseen shapes.

## Next
Finish all 160 interleaved short timing acquisitions before scoring. Challenge sealed evidence and write the pattern and handoff.

## Blockers
None.

## Last-updated
2026-12-16T10:21:51-08:00

Summary:
BENCH: 5/5 locked bitwise gates passed. Forecast 2722efdab34, candidate 243b930cca9.
kv8192: observed P 01200001/08010001, P=V, E=T, A/N 137472 differences.
10:13 steering addressed: both whole-group negatives rejected on real gates.
Fixed panel 77/160 acquired at checkpoint; structural rule committed, timing not scored.
