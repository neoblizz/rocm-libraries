Phase: BENCH
Done: S1–1.3, smoke, S2–2.1 and review-10 ACK. Local-only handoff ff 8ab4e9170f8. R9–10 GPU 7 mixed stamps, 8 stream levels. Frozen 8460a4856fc; 20:53:25–33 UTC pool clock.
Next: Isolate exposed GA2 mains and PostGSU helpers with 5 µs precision checks. C only after separate freeze (target 16:30).
Blockers: None. No C timing authorized yet.
Last-updated: 2026-12-17T12:55:28-08:00

Summary:
S2.1 and review-10 ACK. B .19452 → .18372 [gap −.03262,−.00108]. All 43 aligned GA2 optimistic.
Handoff local-only tip 8ab4e9170f8: three patches, tested, no push to handoff.
R10 GPU7 mixed 2.06558 / 1.71431 / 1.43370 / 1.22307 GHz (−40.79%); consecutive write + read > isolated by 12–15 µs from 16 MiB.
Perfwave9: hold C pending our new freeze, target 16:30. Using GPU 7 only.
