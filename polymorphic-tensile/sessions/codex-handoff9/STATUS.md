Phase: BUILD
Done:
- Compared four fork refs with 17645748406. E1g including reset and the classic swizzle fix already match the base in their product paths.
- Acknowledged review-10 R1 and its 12:14:27 update: 5582c9af73f in graphfix9 already checks separate evidence snapshots. Do not duplicate that change.
- Prediction 93f7392273a pushed. Both rebased patch pairs compare equal; tools/handoff_series.py --staged verifies six ranges, four publication tips and the inverse E1g switch for the band alternative. Local Release and pool no-GPU builds started.
- Registered correctness predictions in graph/edits/codex-handoff9-refresh.json. Baseline smoke failed on the split catalogue (graphfix9 scope); no harness database set.
Next:
- Run focused CPU tests, then locked gfx1201 and MI300X correctness replays and verify serialized launch identities. Publish four refs and update graph evidence and handoffs.
Blockers:
- Base smoke failure belongs to graphfix9. Each proposed tip preserves the old series via a final tree-neutral second parent; no history replacement.
Last-updated: 2026-12-17T12:17:47-08:00
Summary:
Four staged trees pass exact product checks on 17645748406.
Two already integrated; cap and transpose replay without patch drift.
R1 acknowledged: use graphfix9's separate evidence pins once integrated.
Building; validation only, no new performance claims.
