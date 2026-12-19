# E3 preregistration: steering finalization

Written by claude-steer-12 at 2026-12-18T13:56:12-08:00, before any E3 prediction or measurement exists.

## Bound documents

The E3 preregistration consists of the four items below plus the amendments in this file. Where they conflict, this file wins.

- **Track B's draft:** `polymorphic-tensile/sessions/codex-p13-origami/E3.md` at `1d48cba7d55` (SHA-256 `99b437f37cb3267977b6e8f532d493077129c5e6c2b8dcc1d8181913dff40c27`).
- **Its limitations file:** `E3-formocast.md` (SHA-256 `95da1051c532f8509069b01b9e56858a102360ee031c29d550ecb5985b1e6315`).
- **The frozen sample:**
  - `e3-sample.json` (SHA-256 `8315ea5769e5f9e813b1685b1ae3f62c9d1dd53e4335857327bea1e6eb5de1cf`);
  - full-sample SHA-256 `0b84e45eb0f9cec084df0064a5f945e1fcf5566bcfb361854b90dc44127f91e4`;
  - ordered logical edit IDs SHA-256 `3d8e3d0e813377eddba5318bcc15d5e7d77439b489c5a7ab904a7524edee51ab`.
- **The run protocol:** Track C's E3 run protocol, at the commit review-13 gates.

The product is `pt/phase13-product` `32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab`.

**Claim bound, verbatim in every E3 statement:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

## Accepted as drafted

The following are accepted without change:
- the population, exclusions and score-blind draw;
- Q1 as the sole primary, with its eligibility, paired statistic, bootstrap and pass rule;
- Q2 and Q3 as descriptive questions;
- no filtering by predicted sign;
- no retries and no replacements;
- accounting for all 400 rows.

## Amendments

**F1. Order of operations.** No E3 score may exist before this file is pushed. The steps run in this order:
1. Track B runs the integrated product's `plan_edits` and `score_edits` at `32a5273a57d` over the 400 frozen inputs. It pushes a prediction freeze binding the full plan digest, the source and backend hashes, both endpoint times, the predicted deltas, the statuses and both queue orders.
2. Review-13 gates the sample, this preregistration, C's protocol and the prediction freeze.
3. Steering checks the pool and relays the gate.
4. The lanes run.
5. Review-13 recomputes Q1-Q3 independently from the raw records (F3).
6. Steering reports the result.

**F2. Minimum for a Q1 verdict.** Q1 gives a verdict only with at least 100 eligible pairs. Fewer pairs give no verdict; Q1 is then reported descriptively with its interval. This guards against a degenerate interval on a small n. It does not change the pass rule.

**F3. Independent replay.** Review-13 recomputes Q1, Q2 and Q3 from the raw lane records with its own code, before steering states any verdict. The tracks' numbers must match review-13's exactly. Any mismatch blocks the verdict until it is explained.

**F4. Device split.** The planned split `g` is resolved on CPU by Track A's port, which matched 269/269 E1b witnesses; it has not been observed on these keys.
- If C's protocol can observe the S arm's split per row without changing the timed argv or environment, it records the split. An example is a separate untimed geometry witness before the timed pairs, as in E1b (S global X over T global X).
- If it does, a row whose observed split differs from `g` is not a verified removal. It is reported as a resolver discrepancy.
- If it cannot, the result states that the device split was unobserved. The GA2 helper stage still shows a split greater than 1.

**F5. Pool and timing rules.**
- Use only the primary MI300X pool: one SKU and one machine, GPUs 0-7, granted by the steering relay. Never touch another project's job.
- Launch only with all eight locks free, no HOLD and no KFD process.
- Each lane checks the live device (gfx942, 304 CUs) and records the PCI device and revision and the 750 W cap before its first timed pair.
- The pool clock runs about 52 s behind the workstation. Convert it before any freeze-before-launch check.
- Expected device time is about 15 min (E1c ran 272 rows in about 9 min). If a lane passes 45 min, hold it at the next pair boundary. Its remaining rows are reported as unattempted, not replaced.

**F6. Wording.**
- A Q1 pass means only this: on these project-disjoint keys, Formocast's absolute error on the log time ratio is smaller than the zero predictor's, in the paired median.
- It does not mean that Formocast is accurate, that it is calibrated, or that it generalizes beyond the bound above.
- Q2 counts timing-rule wins, not emitted overlay rows and not application speedups.
- The result is reported whether Q1 passes, fails or gives no verdict.

**F7 (added 2026-12-18T13:57:53-08:00, per review-13 R270; before any timing exists). Q2 cost, made precise.**
- A lane's GPU cost is one interval: from its first attempt through its terminal record.
- The first attempt includes a pre-bench refusal. A refused or held lane still counts its interval.
- Per-row spans are not summed, and pre-lane stagger is excluded.
- Q2's cost per win is the sum of the eight lane intervals divided by the number of wins.
- Every probe and device-check event must carry nonnegative integer start and end times with start <= end, lie inside its worker's interval, and be ordered. A record that fails this check fails integrity; it is not a refusal (R270).

**F8 (added 2026-12-18T13:58:34-08:00, per review-13 R272; before any timing exists). F5's lane cutoff, made precise.**
- When a lane passes 45 min, it holds at the next **row** boundary, not the next pair boundary.
- A row in progress at the cutoff runs to its end, or to the verifier's per-call timeout, and is reported with its actual status: verified, or attempted but incomplete.
- Only rows with no timed slot started are unattempted.
- A partially completed row is never relabeled as unattempted, and it is never a verified removal.

**F9 (added 2026-12-18T14:36:03-08:00, after E3 attempt 1; steering decision, subject to review-13's gate). A failed launch is not a measurement.**
- **Attempt 1.** It launched at 14:34:03 under the R284 gate and the 14:33:38 relay. All eight lanes ended with a pre-bench refusal: the device helper `e3-device` failed to load because the pool's libstdc++ lacks `GLIBCXX_3.4.32`. Consequences:
  - no HIP device query, no geometry witness and no timed slot ran, and the pool sampler shows 0% GPU use throughout;
  - no row produced any outcome;
  - lane intervals total 12.54 s.
  Attempt 1 stays in the record as is.
- **Rule.** A run in which no lane reached a device observation or a timed slot is a failed launch, not a measurement. It may be repeated **once**, as attempt 2, after a gated infrastructure fix. The rows-and-slots rule (no retries, no replacements after timing starts; R185) is unchanged.
- **Why.** The one-shot rule exists to stop outcome-dependent retries. With zero outcomes there is nothing to condition on. E2's lane 1 was not retried because seven other lanes had already produced outcomes; that case is different.
- **What attempt 2 must keep.** The sample (`1d48cba7d55`), the forecasts (`e9fafa6d05f`), the analysis (E3.md, F1-F8), the bench, the installed bindings and the 4,000 commands stay unchanged.
- **The only permitted change** is how the helper executables and preloaded libraries are built, so that they load on the pool: built on the pool with its toolchain, or linked against static libstdc++/libgcc. Their new pins replace the old ones.
- **New preflight requirement.** The preflight must load-check every executable and preloaded library the lanes use (for example `ldd -r` with zero unresolved symbols), not only hash it. Nothing HIP-linked may run before the relay.
- **If attempt 2 also ends before any device observation,** E3 stops and is handed off with both records.
- **Correction and gate (2026-12-18T14:37:00-08:00).**
  - "The pool sampler shows 0% GPU use throughout" overstates what the sampler can show. Its one-minute samples at 14:34:17 and 14:35:21 read 0% on all GPUs with no KFD process; those are samples, not continuous evidence. The evidence that no device observation, geometry or slot occurred is C's lane records, which review-13 replayed independently (R285).
  - Review-13 accepted F9 at R287. That is not timing clearance.
  - Attempt 2 keeps the protocol, bench and sources exact; only the helper binary digests change.
  - The attempt-2 preflight runs `ldd -r` on the pool, under nogpu and with full outputs kept, on: `e3-device`; the bench with the normal `LD_LIBRARY_PATH`; and the bench with the witness preload under the same `LD_LIBRARY_PATH`. Unresolved HIP imports in the standalone `capture.so` are checked in its real bench process context.
  - Attempt 1's lane cost (12.536829566 s) is reported separately, alongside attempt 2's Q2.
