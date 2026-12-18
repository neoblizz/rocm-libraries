# @NAME@ (relaunch for E2): gate and replay the product's device apply test

Your phase-13 review closed at `a5b026e1197` (DONE; R246-R248: M3 passed at `04ea93860a3`). This relaunch
reopens the session for **E2 only**. Set Phase to `E2` in STATUS. The rules of
`orchestration/specs/codex-review-13-p13.md` still apply: CPU only, no pool or Slurm use, no new worktrees,
disk limits, R-item format and relays. Numbering continues from R249.

Track C (codex-p13-cli) is relaunched for E2 under `orchestration/specs/codex-p13-cli-e2.md` on
`origin/pt/claude-steer-12`. Read it first. E2 tests on a device that an overlay row delivered by the product
makes the patched library launch the incumbent with the verified GSU, and that nothing changes without the
opt-in. Your R228 device caveat is the question.

## Tasks

1. **Prereg gate, before any GPU use.** Audit C's tracked preregistration:
   - every patched file equals its version at `e08c461685e` before the patch, and the patch is exactly
     C's owned library diff at `04ea93860a3`;
   - the build options equal the E1c build's apart from the directory; the binaries, kernel library files
     and overlay build stamp are pinned;
   - recompute the row selection independently from E1c's private journals (read-only, on the workstation:
     `~/pt-data/claude-steer-12/e1c/run`, roster `~/pt-data/claude-steer-12/e1c/bench.json`);
   - the product path runs without hand edits, and any restriction of the planner's input is documented and
     digest-pinned;
   - checks (a)-(d), the pass rule, no retries or replacements, device metadata, confidentiality.

   Post GATE OK or GATE NOT OK with R-items. Steering relays the verdict to C; C starts device steps only then.
2. **Merge gate** for any product code change C proposes, as before (default-off safety first).
3. **Replay.** When C publishes, replay every check read-only from C's evidence copy on the workstation
   (`~/pt-data/codex-p13-cli/e2/evidence`) and the tracked record. Report agreement or disagreement with C's
   verdict per row.
4. **Done** by 18:15: every E2 item has a verdict, and `orchestration/finalize-history.sh @NAME@` passes and
   is recorded in STATUS.
