Phase: BENCH

Done
- 778 A/B registrations, graph/stock/zero prices frozen before labels; no prior UID/symbol/text/problem overlap.
- S1–1.3 ACK. First results P4, 12:34: 5,046 physical SU/USO/GSU/WGM contrasts. B embargo verified before release.
- Smoke steering ACK: merged 3da32409cae. 650 tests, 27 suites green (145 s).
- S2–2.1 ACK: 5,078 queue contrasts on all eight, 7 abstentions counted. C CPU-only registration and separate replication rule in P5–P7.
- Separate A replication freeze 624b9d77… retains all prior prices and gates, shifts each GPU by +1 mod 7. No C labels.
- S2 replication and graph records complete P8. R9 ACK: queue is new edit, same sample, 771 timed / 778 submitted.

Next
- CPU-only C replay/prices and release guard. Verify denominators, focused tests, final smoke. Timing C conditional only.

Blockers
- None. No forecast for C verified yet, no C GPU work.

Last-updated: 2026-12-17T12:53:46-08:00

Summary:
C READY graph/perfwave9/c-plan.json SHA 5119dbe89424… 512 balanced 128 each, 96 new. EMBARGOED, NO launch.
C exclusion 10585 UID, 6684 symbols, 5902 texts, 5830 problems. Max dim 65536 for GA2 support. See P7.
SK 771/778 (279/286 new) timed all eight. Q log .0405 vs .0741 (new .0399/.0649); slower vote stronger.
R9 ACK. R: 229/378 within max floor (59/95 new), GSU 89/89 reproduce, SU only 7/16. Graph weights P8.
