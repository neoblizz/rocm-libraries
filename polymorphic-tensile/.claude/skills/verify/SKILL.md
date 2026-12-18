---
name: verify
description: Verify a session's evidence before delivery or review. Check prediction publication, sealed labels, registered primary replay and masked smoke. Never acquire new timings.
argument-hint: "[session] [panel] [revision]"
---

Work from `polymorphic-tensile/`. Treat arguments as identifiers, not shell code.
Default to `$PT_SESSION` and `HEAD`; pin the full revision with `git rev-parse`.
Read its brief, steering, status and notes. List each claim, artifact and command.
Use only public releases; **do not seek hidden labels, time, refreeze, repair evidence or push**.

1. **Freeze before timing.** Trace the registered plan, release, jobs, packets, peers and
   prediction hashes back to the launch receipt's commit. Inspect `git log -- <paths>` and
   `git show <receipt>:polymorphic-tensile/orchestration/ledger/frozen.json`. Hash the
   corresponding committed bytes with `git show <receipt>:<repo-path> | sha256sum` under
   `set -o pipefail`. For current files also run `orchestration/bin/ptq check-frozen <file>`.
   Require a published revision verified before the first clock-corrected sample, not
   merely an author date or a matching digest today. Check launch identity, disjointness,
   SKU, cap, clocks, locks and same-machine pairing against the plan.
2. **Label commitment.** Verify the seal pins that release and forecasts, predates public
   disclosure and has no labels at the seal revision. Verify its ancestry with
   `git merge-base --is-ancestor <seal> <reveal>`. Hash the exact revealed label bytes
   against the prior commitment; check any salt and all waiting forecasts per protocol.
   An unrevealed panel is pending, not evidence of a win.
3. **Replay the registered primary.** Use the panel's independent reader on the pinned
   release, never the score as input. Example for a public phase-11 panel:
   `unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec python3 -B tools/review11_score.py "$@"' sh <revision> A`.
   For other panels use their recorded CPU command under the same mask. Compare the
   preregistered contrast, cohort, exclusions, counts, seed, interval and pass criterion
   with the report and graph edit. Separate secondaries and missing raw evidence.
4. **Check delivery.** Run the following without an unmasked fallback:

   ```sh
   unshare -rm sh -c 'mount --bind /dev/null /dev/dxg && exec orchestration/bin/ptgate smoke'
   ```

   Check staged and branch changes (`python3 -I .claude/hooks/guard.py scan` when owner
   patterns are installed), status and diff scope. Compare published and local revisions.

Return a table: claim, PASS / FAIL / PENDING / N/A, `revision:path:line`, exact safe
command, result and gaps. For tooling-only changes mark timing checks N/A with reason
and reproduce the advertised behavior instead. Never turn missing evidence into PASS.
