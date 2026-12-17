Phase: BENCH
Done: T17–18, reviewer R43 #26,28,34 acknowledged. R40 closed #34. Merged bc5d056d9cf, 128 CPU tests, B12/B21 and R43 L replay pass. B24 independently verified.
Next: Check scheduled-B24-T15/exit and B22 with original job. Follow B25 then B16; verify with replay-R43 scripts --raw-primary, --measure-primary, split_tables6 P. Stop for steering if transport fails.
Blockers: Second allocation pending at 09:47:57 UTC with zero files; no timed deadline.
Last-updated: 2026-12-17T01:50:09-08:00

Summary:
B12 descriptive only, B21 masks accepted; no primary alias hit.
T17/17a: B24 accepted. Only reallocation used; do NOT resubmit.
B25–26: publish raw.json with both jobs and durations before measure.json.
P: 9 waiting, 11 accepted, 5 refused of 25. No scoring yet.
