# @NAME@ (relaunch for E2): the product's apply path on a device

Your Track C scope closed at `36f5ee448a7` (DONE; review-13 R246-R248: M3 passed at `04ea93860a3`).
This relaunch reopens the session for **E2 only**. Set Phase to `E2` in STATUS. Everything in the original
Track C spec (`orchestration/specs/codex-p13-cli.md`) still applies: branch `pt/p13-cli`, merge-only history,
CONTRACT ownership, confidentiality, disk rules. Exception: the GPU assignment below.

## Why

E1c (D37) showed that the zero-compile bench path reproduces the research sign on 265/272 exposed rows. The
apply path, your guarded C++ handoff (`HIPBLASLT_TUNING_OVERLAY=1` with a checksummed tuning-cache row; R228),
has CPU evidence only. Review-13 closed with "C++ apply still needs a device test". E2 is that test: a
delivered overlay row must make the library launch the incumbent with the verified GSU, and nothing else may
change without the opt-in. This is the North Star's "enable a feature on a tuned incumbent without retuning",
end to end. E2 makes no claim about win rates (D37 covers signs).

## Steps

1. **Build (CPU only, on the primary MI300X pool, `ptpool.sh nogpu`, at most `-j 64`).**
   - Copy `~/pt-data/codex-detaxis/host/src` to `~/pt-data/@NAME@/e2/src`. Never write under
     `~/pt-data/codex-detaxis`: E1c's pinned binaries live there.
   - Show by sha256 that every library file you patch equals its version at the product's merge base
     `e08c461685e`; otherwise stop and report. Apply the product's library diff (`04ea93860a3`, your
     owned files only).
   - Configure a fresh build directory with the options in
     `~/pt-data/codex-detaxis/host/build-gfx942/CMakeCache.txt`. Build `libhipblaslt.so` and
     `hipblaslt-bench`. Use E1c's kernel library files read-only and pin them by sha256. Make the overlay
     build stamp (`git_sha`, `git_version`) explicit and recorded.
2. **Preregistration (tracked, pushed before any GPU use, gated by codex-review-13).**
   - Rows: eight E1c rows that the product's delivery rule calls wins, one per lane 0-7: in each lane, the
     row with the largest margin of |ln| over the rule's threshold. Compute this read-only from E1c's private
     journals on the workstation (`~/pt-data/claude-steer-12/e1c/run`, roster `../bench.json`). Never copy
     raw bench output into tracked files.
   - Run the product path for these edits: `plan` (or a documented, digest-pinned restriction of its
     input to these incumbents), `verify --verifier bench` on eight lanes, then `emit --overlay`. Never edit
     product outputs by hand. If the product cannot address these edits, say why and how you restricted them.
   - Freeze the commands, environment, binaries, overlay build stamp and expected identities. Then, per
     delivered row, on its own GPU:
     - (a) with `HIPBLASLT_TUNING_OVERLAY=1` and the emitted cache, the launched kernel is the incumbent with
       the verified GSU: the listing's identity and stage digests equal E1c's T arm for that row;
     - (b) with the same cache but no opt-in, it launches E1c's S arm. With neither, the patched library
       launches exactly what the unpatched E1c library launches for the same command;
     - (c) a row with one changed cell (checksum mismatch) and a row with a foreign build stamp are refused
       and fall back to (b);
     - (d) descriptive only: the median of five overlay-path calls against E1c's S and T medians.
   - Pass rule: at least six of the eight rows are delivered, and (a), (b) and (c) hold on every delivered row.
     A refused or failed delivery is reported with its reason, never retried or replaced.
3. **Run.** GPU assignment: steering assigns GPUs 0-7 of the primary MI300X pool for E2's device steps only.
   - Start only after steering relays codex-review-13's prereg verdict into your ORCHESTRATOR.md.
   - One process per GPU under `ptpool.sh run N` (exclusive lock, `HIP_VISIBLE_DEVICES=N`). If a lock is held,
     wait; never preempt. Honor `~/pt-locks/pool/HOLD`.
   - Record device metadata before and after (SKU, PCI device and revision, VBIOS, 750 W cap, ROCm) with the
     tracked `orchestration/ptpool.sh meta`. The deployed copy's output is not strict JSON. Never mix timings
     across SKUs or machines.
   - Copy the private evidence to `~/pt-data/@NAME@/e2/evidence` on the workstation: logs, receipts, reports,
     emitted and altered caches, the patched source files, `CMakeCache.txt` and binary digests.
     Publish digests, counts and verdicts only, then request review-13's independent replay (read-only).

## Deadlines and limits

- Report "not feasible" with the reason by 14:30 if E2 cannot proceed (source mismatch, build failure, no
  product path to the overlay launch).
- Preregistration by 15:00; result by 17:00; DONE with a clean history audit by 18:00.
- Pool disk: stop if free space drops below 50 GB. Remove your build copy at the end.
- Product code changes only inside your CONTRACT ownership. Each needs review-13's gate before steering merges it.
- No host names, aliases, usernames, IPs or internal URLs in anything tracked.

## Amendment A1 (steering, 2026-12-18 12:47 PST, after codex-review-13 R249 and R250)

Where this differs from the steps above, A1 wins. It was sent to both sessions' ORCHESTRATOR.md.

1. **Rows.** Per lane, the largest-margin E1c rule-win among rows whose full key the product's verifier
   admits at `04ea93860a3` (`bench.py:check_key`, which today excludes FNUZ outputs). There is no product or
   library change inside E2.
2. **Apply checks (a)-(c).** `hipblaslt-bench` always passes a `GemmTuning`, so the overlay is never consulted
   there. Use a small public-API consumer linked to both the patched and the unpatched library:
   - call `algoGetHeuristic`, then `initialize(algo, workspace)` with no tuning object;
   - run once, synchronized, then read `getKernelName()`;
   - compare against E1c's stage digests, not the suffix.

   Say which public API paths reach the apply guard. Test those that do; list those that do not as product
   limitations.
3. **Controls.** The foreign-stamp row carries a valid recomputed checksum. The changed-cell row is valid apart
   from its checksum.
4. **FNUZ outputs** (81 of the 113 rule-wins) are a product coverage gap. Propose an extension only after E2,
   as a separate gated candidate.
