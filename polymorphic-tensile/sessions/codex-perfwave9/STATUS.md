Phase: BENCH

Done
- 778 A/B registrations, graph/stock/zero prices frozen before labels; no prior UID/symbol/text/problem overlap.
- S1–1.3 ACK. First results P4, 12:34: 5,046 physical SU/USO/GSU/WGM contrasts. B embargo verified before release.
- Smoke steering ACK: merged 3da32409cae. 650 tests, 27 suites green (145 s).
- S2–2.1 ACK: 5,078 queue contrasts on all eight, 7 abstentions counted. C CPU-only registration and separate replication rule in P5–P7.
- Separate A replication freeze 624b9d77… retains all prior prices and gates, shifts each GPU by +1 mod 7. No C labels.
- S2 replication and graph records complete P8. R9 ACK: queue is new edit, same sample, 771 timed / 778 submitted.
- S3 ACK: retention addendum, all three measured graph records current. CPUs only; GPUs 0–6 lent to busyrate9 until bound C release.

Next
- CPU-only C replay/prices and release guard. Verify denominators, focused tests, final smoke. Timing C conditional only.

Blockers
- None. No forecast for C verified yet, no C GPU work.

Last-updated: 2026-12-17T12:56:54-08:00

Summary:
S3 ACK: C 512 (96 new) STILL EMBARGOED, 0–6 lent to peer. No release means no C launch.
R: 107/378 (22/95 new) exceed SUM of floors, p90 5.466 pp (4.762). Need between-run term.
Signs kept 263/278 (69/72); 6/242 (0/64) flip when both resolved. No primary rescoring.
Graph edits codex-perfwave9-{su-uso-weight,wgm-negative} at 70c4d42df2e, sk-negative now (771/778, 279/286 new).
