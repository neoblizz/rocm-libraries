Phase: BENCH

Done
- 778 A/B registrations, graph/stock/zero prices frozen before labels; no prior UID/symbol/text/problem overlap.
- S1–1.3 ACK. First results P4, 12:34: 5,046 physical SU/USO/GSU/WGM contrasts. B embargo verified before release.
- Smoke steering ACK: merged 3da32409cae. 650 tests, 27 suites green (145 s).
- S2–2.1 ACK: 5,078 queue contrasts on all eight, 7 abstentions counted. C CPU-only registration and separate replication rule in P5–P7.
- Separate A replication freeze 624b9d77… retains all prior prices and gates, shifts each GPU by +1 mod 7. No C labels.
- S2 replication and graph records complete P8. R9 ACK: queue is new edit, same sample, 771 timed / 778 submitted.
- S3 ACK: retention addendum, all three measured graph records current. CPUs only; GPUs 0–6 lent to busyrate9 until bound C release.
- R11 ACK: P9 diagnostics separate raw predicted gains from repair attempts. No automatic enablement, no C rule change.
- S3.1 ACK: R2 fixed P10 on original A GPUs; same 378 pairs, 263 UIDs. Historical freezes reproduce byte-for-byte.
- P10.1: R2 complete after R11, 2,115 arm gates, 26.27 s / 22.40% direct idle. No GPU locks held.

Next
- C CPU-only readiness and release guard, focused tests and final smoke. No launch unless peer release is verified.

Blockers
- None. No forecast for C verified yet, no C GPU work.

Last-updated: 2026-12-17T13:04:58-08:00

Summary:
S3.1 R2: SAME GPUs exceed SUM of mirrors 95/378 (20/95 new); p90 drift 5.026 pp (4.307).
A/R 107/378 (22/95 new), R/R2 100/378 (22/95). Device change not necessary. Between-run term needed.
A/R2 retained 266/278 (71/72), flipped 6/255 (0/68) resolved twice. Primaries unchanged.
No locks held; peer has priority. C 512/96 new remains embargoed pending bound release by 17:00 PST.
