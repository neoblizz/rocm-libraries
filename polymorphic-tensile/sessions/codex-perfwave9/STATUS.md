Phase: WRITEUP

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
- C complete 512/512, 3,230 primary + 359 separate replica pairs. Ledger current. 34 focused tests PASS.

Next
- C drift sensitivity and macro intervals, final smoke and history check. All eight free.

Blockers
- None. Peer confirmed locks released.

Last-updated: 2026-12-17T13:30:53-08:00

Summary:
C READY: graph/perfwave9/c-C.json:rows and c-C-pairs.jsonl are primary. :replicates separate. All 512 (96 new).
GSU .23150 vs .59755 (new .24511 vs .52566), rho .800 (.800). 503/512 vs slower 509/512. WGM 0/263 (0/31).
Release 8f992552be3. 58f70794b42 c-launch.json (worker hash only) before 13:25:33 PST start. All eight free.
359 replicas, 53 outside summed floors (10/39 new). 255.87 s, 21.31% idle. No pooling. 34 tests pass.
