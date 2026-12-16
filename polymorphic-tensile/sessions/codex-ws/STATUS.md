Phase: DONE
Done: Pushed design 2f0a94c798c, predictions 75bfec10ad8, runtime 16c1399e2f6, measurements 47269a48e33, hardening 2a5a04a440e and comparison 1afc00908e4. Applied 04:03 and 04:20 steering (queue bounds, validation and provenance); independent review e32325a6cb0 closed all corrections. Current base 0327e72904d. Output of orchestration/finalize-history.sh codex-ws:
pt/codex-ws tip=1afc00908e4 contains_old_base=no host_hits_in_history=0
Next: None. Keep the incumbents under the stealing gate. Reproduction and peer comparison in notes/codex-ws.md.
Blockers: None.
Last-updated: 2026-12-16T04:34:18-08:00

Summary:
DONE: both designs choose SK4 on incumbents. No change to shipped dispatch.
MI300X: 16 strict passes, 144 timed slots. Cell 3 probe stole once per launch (q5 then q7).
No incremental win: cell 12 S/Q +3.85% slower, other three unresolved. Keep incumbents.
All 161 local, 67 reviewer and six panel corruptions rejected. GPU released.
