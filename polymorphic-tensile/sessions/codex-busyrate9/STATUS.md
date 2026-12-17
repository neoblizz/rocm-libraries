Phase: DONE
Done: S1–1.3, S2–2.1, S3–3.1, S4/D5, S5–5.2, S6 and review-10 R7/R12/R16/R19/R23/R26/R27 ACK. MI300X counters, probes, graph edits, B/C/D forecasts and raw replays, ledger and portable patches published. Local handoff tip 8ab4e9170f8. See notes/codex-busyrate9.md and handoff/origami-mechanisms.md.
27 focused tests passed; ptgate smoke: 29 suites, 0 failed; 694 tests passed in 105s. Current base c9f2eda0f4e merged; ledger union retained. finalize-history.sh codex-busyrate9:
pt/codex-busyrate9 tip=37a35413c1e contains_old_base=no host_hits_in_history=0
Next: No more phase-9 work. Independently calibrate split-count-dependent GA3 election and coherency before a phase-10 freeze. No automatic enablement.
Blockers: None.
Last-updated: 2026-12-17T14:38:35-08:00

Summary:
B: rate narrowly improves median absolute log error .19452 → .18372 (193); split8 bias −23.93 → −21.44 pp, mostly unexplained.
C FAILED: F2−F0 −.02665 [−.07078,+.00617]; GA3 worsens. Do not pool C with D.
D confirms GA2 magnitude ONLY on represented geometries: F2−F0 −.11942 [−.19160,−.02926]; all 186 edits lost.
GA3: synthetic cost exceeds entire GEMM on 337/668. P20 POST HOC only (3,411 pairs; 528 g4→8 curves, rho .663). No transfer. E untouched.
