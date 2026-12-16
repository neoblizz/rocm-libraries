Phase: WRITEUP
Done: Design 2f0a94c798c, predictions 75bfec10ad8, runtime 16c1399e2f6, results 47269a48e33. Applied 04:03 and 04:20 steering (queue bounds, validation and provenance); reviewer closed all corrections at 2a5a04a440e. Compared peer design 0e181bdc57c.
Next: Verify history on the pushed comparison commit, then finalize.
Blockers: None.
Last-updated: 2026-12-16T04:33:50-08:00

Summary:
MI300X: all 160 records pass. Cell 3 probe stole once per launch (q5 then q7).
No S/Q win: 12 slower by 3.85%, other three unresolved. Keep incumbents.
Rejected 161 local, 67 review and 6 panel corruptions; original CSVs unchanged.
Both designs choose SK4. Direct S/Q and device-ticket evidence distinguish stealing.
