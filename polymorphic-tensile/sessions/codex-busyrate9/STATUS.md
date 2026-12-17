Phase: BENCH
Done: S1–1.3, smoke, S2–2.1 and review-10 ACK. Local-only handoff ff 8ab4e9170f8. 251/251 CTest, Python 1/1. Independent mixed + stream probes registered R9.
Next: Run on GPU 7; isolate exposed GA2 mains and PostGSU helpers with 5 µs precision checks. C only after separate freeze (target 16:30).
Blockers: None. No C timing authorized yet.
Last-updated: 2026-12-17T12:53:13-08:00

Summary:
S2.1 and review-10 ACK. B .19452 → .18372 [gap −.03262,−.00108]. All 43 aligned GA2 optimistic.
Handoff local-only tip 8ab4e9170f8: three patches, tested, no push to handoff.
R9 mixed-power and partial probes frozen d15b8916dcba…; 5 µs precision target for exposed GA2 attribution.
Perfwave9: hold C pending our new freeze, target 16:30. Using GPU 7 only.
