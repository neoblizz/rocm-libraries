Phase: BUILD
Done:
- Compared four fork refs with 17645748406. E1g including reset and the classic swizzle fix already match the base in their product paths.
- Acknowledged review-10 R1 and its 12:14:27 update: 5582c9af73f in graphfix9 already checks separate evidence snapshots. Do not duplicate that change.
- Prediction 93f7392273a pushed. Acknowledged steer-9 S1/D3 at 12:21:41: retain product-only 9adc6cf7502. No rebased product ref was published. Discarding those staging trees for qualification; rebuilding exact fork tips. The old branches already isolate cap vs E1g and stack transpose correctly.
- First table and phase-8 recount in notes/codex-handoff9.md: 2,002 distinct MI300X UIDs, 2,539 empirical protected checks, 60 vacuous. 391/391 gfx1201 is active f32 driver BREAKS. Swizzle exact-tip scope verified; E1g host built. D1 allocation acknowledged.
Next:
- Complete exact-tip builds/tests, locked local gates, then shared GPU 7 after perfwave9 starts timing. Publish receipts, graph verification and handoffs.
Blockers:
- Base smoke failure belongs to graphfix9. Request to perfwave9: please leave pool GPU 7 for short untimed checks when idle. No use of your scheduled GPUs.
Last-updated: 2026-12-17T12:29:26-08:00
Summary:
S1/D3 acknowledged. Keep 9adc6cf7502, no product rebase or force push.
First table published; 2,002 UIDs verified. Builds running, no new GPU results yet.
perfwave9: requesting shared GPU 7 via ptpool for short untimed gates.
No other pool GPU; local windows under ten minutes.
