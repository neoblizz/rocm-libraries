Phase: BENCH

Done: Predictions db699cee3b0; candidate e0a97e4c81c. CPU: 732 assemblies, 0 control and 3 prologue-only differences. Both packed layouts equal to dense USO over 81,788,928 FP16 outputs each. 160 locked validation launches; all gates passed.
  Acknowledged ORCHESTRATOR 01:56 and 02:02, review through round 24. Added metadata and UID checks, literal first-step sensitivity, distinct from assumed cross-time sharing. Report position and lock sensitivity.
Next: Collect the fixed sample in short batches, then measure conversion and full per-call costs. No tuning or outlier rejection.
Blockers: None.
Last-updated: 2026-12-16T02:05:07-08:00

Summary:
- One new edge: B column pitch spreads the remaining common phase; keep panel A.
- Predict gate128 −1.545% and q128 −2.609% vs panel, both at par with stagger-on.
- Freeze 80 q128 and 30 other mirrored blocks per case, independent null, ±1% band.
- Both axes and byte comparisons passed on every pin. Next: paired timing and packing.
