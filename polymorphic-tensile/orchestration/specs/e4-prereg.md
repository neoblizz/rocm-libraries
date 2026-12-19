# E4 preregistration: stock delivery-path check on four exposed timing wins (steering, 2026-12-18 15:44 PST)

**Claim bound for the prior selection (verbatim):** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

E3 and E3R have now measured these four keys, so they are exposed. They were chosen because they won. E4 checks the delivery path. It is not a fresh test of prediction, efficacy or speedup (R303, R304).

## Question

Run the stock product once per key, with no specialization. Does it carry each key from plan to verify? Where its own verify step calls a win, does it emit an overlay row that makes the library launch the incumbent at GSU 1?

The controls must not change: a default run, a changed-cell row and a foreign-stamp row must each launch the incumbent's automatic split.

E2 tested apply only on exposed rows, with a specialized planner input. E4 is the first stock run from plan to apply on a device. It is new evidence about the delivery path, not about win rates.

## Rows (fixed now, run in this order)

The rows are the four timing-rule wins in the F3-replayed records (R290, R300). There are no others.

| Order | Index | Key (M x N x K), types | Natural split (E3 witness) | E3/E3R ln(T/S) |
|---|---|---|---|---|
| 1 | 21 (E3) | 576 x 32 x 2304, BF16 TN, bias off; Formocast abstained | 3 | -0.101 |
| 2 | 184 (E3) | 160 x 3 x 512, F32 TT, bias on | 2 | -0.087 |
| 3 | 234 (E3) | 512 x 512 x 512, BF16 NT, bias off | 2 | -0.314 |
| 4 | 292 (E3R) | 2 x 13824 x 32768, BF16 in and F32 out, NN, bias on | 2 | -0.012 |

- E3's `bench.json` loads indices 334, 15943, 76 and 6144 for these keys.
- Both the S and the T arm of every key are single-stage: no GA2 helper and no FNUZ output.
- Index 21 stays in the panel despite Formocast's abstention (R303).

## Procedure (Track C; product code frozen)

1. **Code.** Use product `32a5273a57d` and verifier `094ce0ee5a7`. Library sources are unchanged against `04ea93860a3`. Product code does not change. The new session-only driver, consumer, checks and replay all need review-13's gate.
2. **Stock CLI, once per key, in order.**
   - Run `python -m optgraph run` with E3's one-exact-key logic restriction. The automatic split stays `-1`; nothing is specialized.
   - Options: `--edit-id-scheme logic-row-v1`, the stock scorer, `--verifier bench`, `--limit 1` and `--overlay`.
   - The verifier follows E1c's conventions: ten argv, S and T alternating five times each, and a 1% floor plus the observed dispersion.
   - Each key gets a fresh manifest and fresh receipts. No saved scores or edits are reused.
   - Bench stdout is captured in the parent process only (as in C's `e2_capture.py`). The bench itself is not changed.
   - If the stock ranking puts any edit ahead of the GSU removal to 1, that is reported as such. Nothing is substituted.
3. **Emission.** The CLI emits an overlay row only when its own verify step calls a win.
   - A non-win emits no row, so its key gets no apply checks.
   - A verifier failure or refusal is reported separately from a non-win.
4. **Apply checks, per emitted row, on the same GPU.** They use a session-only public-API consumer built for these keys (R303):
   - exact element widths and transposes;
   - no scales;
   - matching bias and aux identity;
   - no tuning pointer;
   - a checked, deterministic output.

   Each emitted row must pass:
   - **(a)** With `HIPBLASLT_TUNING_OVERLAY=1` and the emitted cache, the launch is the incumbent (same solution UID) at GSU 1. Its absolute dispatch geometry equals the fresh T witness.
   - **(b)** With the same cache but no opt-in, the launch is the incumbent's automatic split: its geometry equals the fresh S witness. With neither cache nor opt-in, the patched library launches what the unpatched library launches.
   - **(c)** A changed-cell row (bad checksum) and a foreign-stamp row (valid recomputed checksum) are both refused and fall back to (b).
   - **(d)** Descriptive only: the median of five overlay-path calls, beside the verify step's S and T medians.

   If the heuristic selects a different incumbent than the loaded index, that key fails (a)-(c). There is no substitution.
5. **Pool.**
   - One GPU, which steering names at the relay. One physical lock; keys run serially.
   - One all-GPU idle admission before launch. After that, only KFD-ownership checks.
   - F5 live checks: gfx942, 304 CUs, PCI device and revision, and the 750 W cap. Device metadata is recorded before and after.
   - HOLD is honoured.
   - A 30-minute cutoff from the first probe applies at a row boundary (F8). The lane cost runs from the first probe to the terminal record (F7).
   - One launch. No retries and no replacements.

## Questions and verdict

- **D1 (primary):** every emitted row passes (a), (b) and (c).
  - A PASS or FAIL verdict needs at least one emitted row. With none, E4 reports "no delivery" and gives no apply verdict.
  - Delivery and controls are reported separately for each key.
- **D2 (descriptive):** how many of the four keys the stock verify step calls a win, with the S and T medians beside E3's or E3R's.
  - Re-verifying outcome-selected wins is expected to regress toward the mean. No inference is drawn.
- **D3 (descriptive):** for each key, whether the planner's resolved split equals E3's witnessed split (3, 2, 2 and 2).

## Order of operations

1. This preregistration.
2. C's frozen candidate: protocol, consumer, preflight, and a masked dependency proof that includes `rocisa` and `origami-score`.
3. Review-13's gate, **by 16:50, otherwise E4 is dropped**.
4. Steering's pool check and written relay.
5. One launch.
6. Review-13's F3 replay from the raw records. C reconciles exactly.
7. Steering reports.

## Records and deadlines

- Evidence stays private on the workstation. Only digests, counts and verdicts are tracked. No host names, aliases, users, IPs or internal URLs go in tracked files.
- Result by 17:30. C is DONE, with a clean history audit, by 18:00.

## Amendment A1 (steering, 2026-12-18 15:47 PST, per review-13 R307-R308; before any candidate or timing)

Where A1 differs from the text above, A1 wins. No other rule changes.

1. **Delivery integrity.** For each key:
   - A verify win produces exactly one correct overlay row on disk and exactly one emitted record.
   - A non-win or a refusal produces neither.
   - Any mismatch is a delivery-integrity failure. Mismatches include a lost win, an extra row, and a row without a record or a record without a row. Each is reported separately and rules out an overall PASS.
2. **Verdict.** E4 PASSES only if two conditions both hold:
   - delivery integrity holds on all four keys;
   - every emitted key passes (a), (b) and (c), with every control present.

   A control that is missing or fails on an emitted key counts as a failure; none may be omitted. If integrity holds and nothing is emitted, E4 reports "no delivery" and gives no apply verdict.
3. **Fresh witnesses.** Each key gets its own fresh S witness and fresh T witness, taken in E4. Witnesses from E3 or E3R are never reused or substituted. Each witness records both absolute grids, the solution UID and the code module. Checks (a) and (b) compare against these witnesses and require the same UID and module.
4. **Rank 1.** The frozen candidate pins each key's rank-1 edit from a masked CPU run of the same stock commands. The driver checks the live rank 1 before any verify step. If rank 1 is not the frozen GSU removal to 1, then for that key:
   - no edit is timed or applied;
   - the key is reported as "rank 1 differs", a product finding;
   - it counts toward neither D1 nor integrity.
5. **First probe (F7, F8).** The lane lock is taken first. The first probe is then the all-GPU idle admission. F7's lane interval and F8's 30-minute cutoff both start when that probe starts.
6. **(d)** is five descriptive overlay-path calls with no interposer. It is not a timing comparison across paths and supports no speedup claim.
7. **Verifier.** The stock CLI and its bench verifier come from product `32a5273a57d`. C's `094ce0ee5a7` supplies only session witness and protocol tooling. It never replaces the stock verify step.
