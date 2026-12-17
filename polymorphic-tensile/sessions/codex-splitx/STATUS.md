Phase: BENCH
Done: T17–18, reviewer R46 #26,28,34,36–39 acknowledged. B27 verifies both USO1 axes at g2 and g4; all and fixup signs coincide on all 21 P prices. 128 CPU tests pass.
Next: Check scheduled-B24-T15/exit and B22 with original job. Follow B25 then B16; verify with replay-R43 scripts --raw-primary, --measure-primary, split_tables6 P. Stop for steering if transport fails.
Blockers: Second allocation pending at 10:15:29 UTC with zero files; no timed deadline.
Last-updated: 2026-12-17T02:17:25-08:00

Summary:
B12 descriptive only, B21 masks accepted; no primary alias hit.
T17/17a: B24 accepted. Only reallocation used; do NOT resubmit.
B25–26: publish raw.json with both jobs and durations before measure.json.
P: 9 waiting, 11 accepted, 5 refused of 25. No scoring yet.
