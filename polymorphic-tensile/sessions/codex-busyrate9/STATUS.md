Phase: BUILD
Done: S1–1.3 and smoke ACK. Merged 3da32409cae; ptgate smoke 655 passed in 146 s. B scored from 21 raw batches at 00776d4e9d5 against c50bc78913c, no repricing. Counter and held results R6–R7.
Next: Fast-forward local product handoff only, portable series, costs and clean build checks. Finalize history and publish.
Blockers: None. Scheduling exception: A began early; replay used GPUs 4–7 between A and B, not only 7. No overlap, all locks released; no more pool work.
Last-updated: 2026-12-17T12:40:17-08:00

Summary:
B strict n=193: |log| .63778 stock/zero, .19452 ext, .18372 rate. Gap −.01080 [−.03262,−.00108].
191/192 resolved signs; rho .8145; only 5/193 within one floor. Narrow pass, no selection or enablement.
All 43 held GA2 splits still optimistic in aligned direction. Split8 −23.93 → −21.44 pp: some, not most.
S1 exception: GPUs 4–7 between early A and B, no overlap. Next: local handoff and clean tests.
