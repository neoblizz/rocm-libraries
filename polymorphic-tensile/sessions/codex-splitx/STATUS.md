Phase: BENCH
Done: T17–18 and reviewer R47 acknowledged. B27: P all/fixup signs coincide; on the three remaining underfilled prices their median errors differ by at most .00001867. No new test. 128 CPU tests pass.
Next: Check scheduled-B24-T15/exit and B22 with original job. Follow B25 then B16; verify with replay-R43 scripts --raw-primary, --measure-primary, split_tables6 P. Stop for steering if transport fails.
Blockers: Second allocation pending at 10:41:36 UTC with zero files. No timed deadline; no third allocation allowed.
Last-updated: 2026-12-17T02:42:38-08:00

Summary:
B12 descriptive only, B21 masks accepted; no primary alias hit.
T17/17a: B24 accepted. Only reallocation used; do NOT resubmit.
B25–26: publish raw.json with both jobs and durations before measure.json.
P: 9 waiting, 11 accepted, 5 refused of 25. No scoring yet.
