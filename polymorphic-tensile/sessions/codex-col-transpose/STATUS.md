Phase: WRITEUP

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
Completed 160/160 short timing locks (11,392 mirrored slots), zero retries or discarded slots. Portable archive 8d2a7eab45b5, CSV and 7/7 evidence suites. Reviewer 154b independently matched the five gates.
kv8192 measured P/A +0.562% [0.308,0.786], N/A SD 0.479 pp. P/T -3.300%, P/E -5.061%: partial recovery, not parity. Do not enable. T/A on the four other pins: +0.642/+0.642/+0.635/-2.936%; all signs survive the N denominator, but those nulls are shifted.
Panel b6ef2b61077 pushed. Independently recomputed all 46 contrasts. The edit and pattern reproduce from the same sealed rows. Notes separate T from E1g, report order sensitivity, and explain why the graph has no further priced edit here.
Pushed measured records 0d9dfc345b8 and handoff f9355fa7d13. Acknowledged 10:30 and 10:32 steering: independent replay matches, all timed calls carry the documented warning, null bias and serial sensitivity reported. Last gate ran before timing; table commit followed timing start.
Rechecked first/last kv8192 P/A +0.785/+0.321%, kv2048 T/A lag-one r=0.608. Adjacent-pair P/A +0.477% [-0.108,0.785] crosses zero but still fails the original parity band. Not proof of a beyond-floor slowdown. All five T/A signs survive pairing.

## Next
Mirror the sensitivity caveat on the product series, recheck steering, validate both tips and finalize history.

## Blockers
None.

## Last-updated
2026-12-16T10:33:18-08:00

Summary:
WRITEUP: 160/160 locks, 5/5 column gates. Partial recovery; DO NOT ENABLE.
kv8192 P/A +0.562% [0.308,0.786], null SD 0.479 pp; predicted 0%.
P/T -3.300%, P/E -5.061%. Four T/A controls +0.642/+0.642/+0.635/-2.936%.
10:30/10:32 acknowledged: clustered P/A [-0.108,0.785], sign weaker, no parity.
