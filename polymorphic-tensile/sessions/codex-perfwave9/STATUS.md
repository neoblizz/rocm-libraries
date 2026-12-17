Phase: DONE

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
- Review-10 R16 ACK. Reproduced peer F2–F0 strict −.02665 [−.07078,+.00617], missed primary. No promotion.
- Final smoke 684 tests in 28 suites passed (99 s). P15–16 C intervals, repeat sensitivity, overall suite time and idle.
- S4/D5 ACK: P17 fresh GA2-only D registered; C failed primary stays separate. Identical seeded stream and four-axis closure.
- D pre-gate commitment 83573881…, 1,428 physical comparisons, 144 repeated on 20 UIDs. 36 CPU tests pass.
- D 186/186 and 1,272 arms passed blind gates. ptq 9b1c1c0c… recorded; no timing, no GPU locks held.
- Peer 597d43f9400 observed 13:45:22 PST. P17.3 verified exact D prices/186 IDs, 1,800 terms and unchanged C engine.
- R18–19 ACK. D complete, released 1f30bd53335 before first batch 13:46:49 PST. P18 strict F2−F0 independently replayed.
- D 186/186 passed, 1,428 first-pass + 144 separate repeat pairs, 120.79 s and 18.59% idle on eight GPUs. Locks released.
- D published ad88035f208. 43 focused tests and Ruff pass, including independent slot reduction over 14,782 primary pairs.
- CPU smoke 693/693 (28 suites, 114 s); P12 replay through D passed. S5 ACK: D accepted, P19 fixes E's CPU-only registration rule.
- P19.1: E CPU-only 506 GA3 reserved for phase 10, disjoint including C and D. All three frames replay; 45 focused tests green.
- S5.1 ACK: merge c9f2eda0f4e with ledger union; GA3 diagnostic only on exposed A/B/C, no fit, stop by 17:30 PST.
- E registration 2301a8476b9. Merged c9f2eda0f4e: exact union of 126 ledger lines and 13 frozen entries verified.
- Merge smoke 712/712 (29 suites, 117 s). P20 fixed 883 exposed A/B/C GA3 IDs and 3,716 comparisons, no E.
- CPU replay PASS: 3,746 packets and stock/ext/F0/zero prices. 11 min-K and 198 model abstentions. 47 focused tests pass.
- P20.1/R25 ACK: 6126bfe0f44 first untimed pass superseded. 188/883 first refusals reproduced by logical workspace cap.
- No budget, price or surviving packet changes. 292 illegal targets removed by source predicate. 48 focused tests pass.
- af93c27d95e: P20.2 all 883 exposed GA3 bodies re-gated; 13,816 passed, zero slots, no locks held. Freeze 668b9dde…
- P21/R26 ACK. Freeze 380f41c9e88 before 3,411 exposed GA3 pairs. 93.67 s, 13.24% idle. Finished 14:25:31, locks free.
- 52 focused tests and Ruff pass, slots independently reduced. P21 curves published in both orientations. No fitting.
- S6 ACK: P22 measured GA2 magnitude, C GA3 negative and separate exposed diagnostic. Both peer projections reproduced.
- Six graph records replay, 55 focused tests and Ruff pass. S6.1 ACK: P23 scoped to two already exposed C bodies only.
- S6.2 ACK: at eight parts F0 overstates cost in both regimes. No correction to P21–22 needed.
- P23.1 S6.1 complete by 14:45: stochastic PC maps to both bodies, incomplete region coverage. No prices or timings.
- ATT missing decoder before dispatch; stopped, no environment changes. Locks free. Ledger current. 57 tests and Ruff pass.
- Final CPU replay: all DP, queue, C, D, replication, GA3 curve and six measured graph records reproduced.
- Verified 31 perfwave9_mi300x ledger entries (27 with matching digests), 11 ptq freezes and 1,982 disjoint A–E identities.
- CPU ptgate smoke at 7ccc92c2d24: exit=0, 125 s, 29 suites, 0 failed, 724 passed. Full branch diff check clean.
- All deliverables pushed through 7ccc92c2d24. Fetched base c9f2eda0f4e is an ancestor. No rewrite requested.
- orchestration/finalize-history.sh codex-perfwave9: pt/codex-perfwave9 tip=7ccc92c2d24 contains_old_base=no host_hits_in_history=0

Next
- No remaining phase 9 work. Keep E unpriced and untimed for phase 10. Separate real GA3 events before changing prices.

Blockers
- None.

Last-updated: 2026-12-17T14:50:19-08:00

Summary:
1,476 measured incumbents. GSU magnitude beats zero; sign does not beat always slower. No automatic enablement.
C primary failed. Separate D GA2 F2−F0 −.11942 [−.19160,−.02926]; 186 losses, 0 new typed macros, WGM 0/77 rescues.
Queue 771/778 measured (279/286 new). E 506 GA3 reserved: 128/128/128/122 at g1/2/4/8. No E prices or timings.
Six measured records; PC mapping partial, ATT decoder unavailable. Locks free. 724 tests pass; history clean.
