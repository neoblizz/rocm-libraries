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
- S3.2 ACK: P11 freezes C 512/96 new, all prices, jobs and 52-UID repeat (13 per cell). Peer release checker ready.
- C gate after peer array: 512/512 pass, 3,474 arms; no durations per case or batch, zero timed slots. Locks free.
- P12: 30 focused CPU tests green; independent reduction of all 10,124 DP/queue pairs and C embargo/corruption cases.
- P12–13: full archived replay PASS, smoke 680/680 in 149 s. Macro-cluster audit and its 31st focused test PASS.
- S3 review-10 ACK: independent verification of peer 1d39f7aea2a, observed 13:22:29, exact 512 IDs / 4,766 terms.
- First C controller refused before any probe/lock/ptq start. Fixed registration shadowing; 32 focused tests pass.

Next
- Stage amended C worker, verify complete admission on CPU, then all eight via ptq. Publish first and repeat separately.

Blockers
- None. Peer confirmed locks released.

Last-updated: 2026-12-17T13:25:08-08:00

Summary:
Review-10 S3 ACK: independently bound held-c.json 6e16c1e3… to peer 1d39f7aea2a on origin.
Observed e36cc1210df 13:22:29, verified 13:23:11. 512/512 IDs, bodies, UIDs and all 4,766 terms match.
Controller refused before any locks or probes; refreeze f031cc21… changes worker digest ONLY vs 50ee0fae9f2.
Release 8f992552be3, prices 7280c1d7e95. Next 3,230 primary + 359 replica pairs, 512 kernels / 96 new.
