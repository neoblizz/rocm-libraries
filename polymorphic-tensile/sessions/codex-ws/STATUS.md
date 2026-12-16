Phase: WRITEUP
Done: Design 2f0a94c798c, predictions 75bfec10ad8, runtime 16c1399e2f6, results 47269a48e33. Applied 04:03 steering on split and queue bounds; 04:20 steering and review rounds 7–8 on allclose, rates, malformed fields and environment binding. Rebuilt CPU gate; replay unchanged.
Next: Compare the two committed designs, then finalize history and publish final status.
Blockers: Awaiting a peer design commit; peer ref still at 0327e72904d, no remote tip. No outstanding measurements.
Last-updated: 2026-12-16T04:26:19-08:00

Summary:
MI300X: all 160 records pass. Cell 3 probe stole once per launch (q5 then q7).
No S/Q win: 12 slower by 3.85%, other three unresolved. Keep incumbents.
Rejected 161 local, 67 review and 6 panel corruptions; original CSVs unchanged.
WRITEUP: GPU released. Only comparison and finalization pending.
