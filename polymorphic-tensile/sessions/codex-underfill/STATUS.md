Phase: DONE

Done: T0–12, relaunch and review-8 through R21 acknowledged. F3 frozen before T9 acquisition; R21 independently verified forecasts, permits and decodes. F3b fixed exact contacts before timing. F5 (eb0c7ef2f1e) and F7 (03adceb4c42) reproduced and accepted by steering. T12 diagnostic label in 92e6640d14d. F8 (638eb8a5152) publishes T11's 18-pair CPU table. Evidence: notes/codex-underfill.md:F3–8 and graph/edits/codex-underfill-*.json.
- MI300X: 84/84 probe, 36/36 base, 25/36 split rates passed. Incomplete cycle pairs are diagnostic only. Event-time absolute error base minus split +.075 [−.058,.248] unresolved; only bridge2 resolves larger base error. No clock attribution.
- Local: 10 series, 6 bodies, 4 shapes, 60 underfilled levels; 2 postflight refusals retained, no reruns. F3/F3b fit identical, 0 plateau contacts. T10/R21 possible HIP-linked CPU overlaps documented; none established on accepted launches. T11 declined constants. No panel freeze or timing.
- Joint CPU suite 182/182 passed. Movement table matches graph bytes; all evidence links checked. Ruff fatal checks and git diff --check passed; full Ruff flags 10 exact-type checks (E721) in pre-existing strict validators. Canonical base 0bb758a0cce joined in 83dab0584e4 with empty first-parent diff after pull replay. Published pins preserved.
- orchestration/finalize-history.sh codex-underfill: pt/codex-underfill tip=92e6640d14d contains_old_base=no host_hits_in_history=0
Next: None. Preserve frozen records and refusals. No production or selection change.
Blockers: None. Missing leverage and busy support are study conclusions, not pending work.
Last-updated: 2026-12-17T08:34:06-08:00

Summary:
DONE — no new graph price. MI300X F1 L2 cap not identifiable; no H1/H2. No retuning or substitution.
F7 MI300X ext+cost − zero +.1427 [−.0259,.2475]. No gain established; 11 invalid helpers prevent full busy attribution.
F5 local service-or-clock 2.54% above share, loss .032175 → .029605. F8 max shift .005075 < .02, no panel timing.
T12 accepted; 182 tests pass. Current base joined; finalize-history clean, zero host hits.
