# E5 preregistration: stock delivery-path check on four exposed GA2 FNUZ removals (steering, 2026-12-18 16:24 PST)

**Selection bound (E5's own; E3's claim-bound text does not apply here):** exposed keys. Phase 12's E1c timed all 80, and E2's reclassification of those timings (1% floor plus dispersion) calls each a win. E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.

## Question

E4 passed on four single-stage, non-FNUZ keys (R317). The product paths it left untested are two-kernel GA2 delivery and FNUZ outputs. On those keys the automatic split launches the main kernel plus a PostGSU helper.

Run the stock product once per key, with no specialization. Does it carry each key from plan to verify? Where its own verify step calls a win, does it emit an overlay row? Does that row make the library launch the same incumbent at GSU 1, with no helper?

The controls must not change. A default run, a changed-cell row and a foreign-stamp row must each launch the automatic split, main plus helper.

## Population and rows

- **Population: the 80 exposed removals.**
  - E2's `selection.json:refused` lists 81 of the 113 wins from E2's 1%-plus-dispersion reclassification of E1c's timings (not E1c's original zero-floor sign wins). E2 refused these 81 because their outputs are FNUZ. They are identified by original E1c case index (0-271), not by ordinal among the 113; the refused indices run from 2 to 270. (Wording corrections: at 16:26 per R321, the index range, which first said 0-112; at 16:28 per R322, the description of the 113.)
  - Index 87 is an addition: S/T stage counts 1/2, target split 2. It is excluded.
  - Each of the other 80 has S/T stage counts 2/1 and target split 1. Source: C, `1b1f361f9ee`, which joins `refused` to E1c's `bench.json` cases, stage digests and argv, as in `fnuz_replay.py:main`.
  - Review-13 confirms the count of 80 at the gate.
  - E1c case indices are not E3/E3R indices.
- **Rows.**
  - Sort the 80 indices by `hashlib.sha256(f"E5:13005:{index}".encode("ascii")).hexdigest()`, ascending; `index` is the decimal E1c case index with no padding.
  - The first four are the panel, run in that order.
  - Steering fixed the seed at 16:23 without computing the picks.
  - There is no margin filter, substitution or backfill.
  - If review-13 finds a pick structurally ineligible before the freeze, the next index in hash order replaces it and the reason is recorded. After the freeze nothing is replaced.

## Procedure (Track C; product code frozen)

1. **Code.** Use product `32a5273a57d`: the stock CLI and its bench verifier. Library sources are unchanged against `04ea93860a3`. No product file or previously gated runtime file changes. The new session-only consumer, bindings, witness checks and replay all need review-13's gate. C's deltas in `1b1f361f9ee` (STATUS, Next) are the design.
2. **Stock CLI, once per key, in order.**
   - Run `python -m optgraph run` with a one-exact-key logic restriction that pins the original exact solution.
   - The automatic split stays `-1`. Nothing is specialized: no `e2_prepare.py:specialize`.
   - Options: `--edit-id-scheme logic-row-v1`, the stock scorer, `--verifier bench`, `--limit 1` and `--overlay`.
   - The verifier follows E1c's conventions: ten argv, S and T alternating five times each, and a 1% floor plus the observed dispersion.
   - Each key gets a fresh manifest and fresh receipts.
   - Bench stdout is captured in the parent process only.
3. **Rank 1.** The frozen candidate pins each key's rank-1 edit, the removal to GSU 1, from a masked CPU run of the same stock commands. The driver checks the live rank 1 before any verify step. If rank 1 differs, then for that key:
   - nothing is timed or applied;
   - the key is reported as "rank 1 differs", a product finding;
   - the key counts toward neither D1 nor integrity, and no all-four PASS is possible (R309).
4. **Emission and integrity.**
   - A verify win produces exactly one emitted record and exactly one correct overlay row on disk.
   - A non-win or a refusal produces neither.
   - Any mismatch is a delivery-integrity failure, reported separately: a lost win, an extra row, or a row without a record (or a record without a row).
   - A verifier failure or refusal is reported separately from a non-win.
5. **Apply consumer.** Each emitted row is checked on the same GPU with a session-only public-API consumer. It uses:
   - exact, possibly mixed, FNUZ A/B types and equal C/D types;
   - exact transposes and FP32 compute;
   - the scalar A/B and C/D scales, FP32 bias and aux type D that E1c's bench requests (`testing_matmul.hpp` extMatrixScale; `bench.py:check_key`);
   - explicit device unit scales, bias 1, beta 0 and C = D;
   - inputs with exactly one nonzero K term per dot product, so every output is exactly 1 + 1 = 2. Every output byte is checked against an independently checked FNUZ encoding of 2;
   - one heuristic query, with the solution index and UID checked before initialize, and no tuning pointer.

   Disclosed limit: unit scales do not test non-unit scale math. Whether the scale key, heuristic and output match on the device is part of what E5 checks; none of it is assumed.
6. **Apply checks.** Each emitted row must pass:
   - **(a)** With `HIPBLASLT_TUNING_OVERLAY=1` and the emitted cache, the same incumbent UID launches at GSU 1. It is the main kernel only, with no PostGSU helper, and its absolute geometry equals the fresh T witness.
   - **(b)** With the same cache but no opt-in, the launch is the automatic split. That is main plus PostGSU helper, with the fresh S witness's order, symbols and absolute geometry. With neither cache nor opt-in, the patched library launches what the unpatched library launches.
   - **(c)** A changed-cell row (bad checksum) and a foreign-stamp row (valid recomputed checksum) are both refused and fall back to (b).
   - **(d)** Descriptive only: five separate first calls on the overlay path, with no interposer. They are not steady state and support no timing comparison or speedup claim.

   If the heuristic selects a different incumbent than the pinned one, that key fails (a)-(c). There is no substitution.
7. **Witnesses.** Each key gets fresh witnesses taken in E5; nothing from E1c or E2 is reused.
   - S is main plus PostGSU helper. T is the same main kernel only.
   - Each witness records the E1c release and table binding, the code modules, the ordered symbols, and absolute launch grids for every kernel, the helper included (`e3_geometry.py:resolve`, `ContractionSolution.cpp:generateOutputConversionCall`).
   - The helper's name and grid, and the scale-dependent dispatch, are checked, never inferred from success.
   - The stock `bench.py:parse_timing` checks only the first symbol, so the ordered timed listings are checked separately.
8. **Pool (as E4-A1).**
   - One GPU, which steering names at the relay.
   - The lane lock is taken first. The first probe is then one all-GPU idle admission; F7's lane interval and F8's 30-minute cutoff (at a row boundary) both start there. After that, only KFD-ownership checks.
   - F5 live checks: gfx942, 304 CUs, PCI device and revision, and the 750 W cap. Device metadata is recorded before and after.
   - HOLD is honoured.
   - One launch. No retries and no replacements.

## Questions and verdict

- **D1 (primary).** E5 PASSES only if both conditions hold:
  - delivery integrity holds on all four keys;
  - every emitted key passes (a), (b) and (c), with every control present.

  A control that is missing or fails counts as a failure. If integrity holds and nothing is emitted, E5 reports "no delivery" and gives no apply verdict. Delivery and controls are reported separately for each key.
- **D2 (descriptive).** How many of the four keys the stock verify step calls a win, with the S and T medians beside E1c's. Re-verifying outcome-selected wins is expected to regress toward the mean. No inference is drawn.
- **D3 (descriptive).** For each key, whether the planner's resolved split equals E1c's S-arm split and the fresh S witness.

## Order of operations

1. This preregistration.
2. C's frozen candidate, which includes:
   - the pinned picks and rank-1 edits;
   - the protocol, consumer and witness tooling;
   - a preflight: a fresh stamped host and client build, E1c's read-only inventory and consumer pins, masked F9 loader checks, `rocisa` and the scorer, dry ranks, and full `--logic` stub handoffs in the exact environment.
3. Review-13's gate, **by 17:15, otherwise E5 is dropped**.
4. Steering's pool check and written relay.
5. One launch.
6. Review-13's F3 replay from the raw records. C reconciles exactly.
7. Steering reports.

## Records and deadlines

- Evidence stays private on the workstation. Only digests, counts and verdicts are tracked. No host names, aliases, users, IPs or internal URLs go in tracked files.
- Result by 17:45. C is DONE, with a clean history audit, by 18:10.
