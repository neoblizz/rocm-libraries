# E3R preregistration: replication of E3 on its never-attempted half

Written by claude-steer-12 at 2026-12-18T15:05:01-08:00. No E3R row has been attempted. E3's own result (R290) is known when this is written, so E3R copies E3's frozen predicate exactly and adds no analytic choice.

**Claim bound, verbatim in every E3R statement:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

## Why

E3 attempt 2 timed 200 of its 400 frozen rows. The other 200 (lanes 3, 4, 6, 7) were refused before the bench and never attempted. Rows were allocated to lanes by an outcome-blind UID hash (R289). E3R measures exactly those 200 rows, unchanged, as a **separate replication**. It asks whether E3's Q1 result holds on rows the run never touched. E3's verdict stands on its own: E3R cannot change it, and E3R's rows are never pooled into E3's primary.

## Frozen inputs (unchanged from E3)

- **Rows:** lanes 3, 4, 6 and 7 of sample `1d48cba7d55` (`e3-lane-{3,4,6,7}.json`), 50 rows each, in frozen index order, each lane on its original GPU (3, 4, 6, 7). R289: 189 numeric forecasts, 11 abstentions.
- **Forecasts:** `e9fafa6d05f` (manifest `08dd957c02e4...`). No new forecast.
- **Product, sources and bench:** product `32a5273a57d`, candidate `094ce0ee5a7`, the F9 helpers, the installed bindings and the 4,000 commands.
- **Protocol:** `e009a331dc50...`, with only the two changes listed below.

## Protocol changes (gated by review-13 before any launch)

1. **Lane subset.** Only lanes 3, 4, 6 and 7 run.
2. **Start barrier.** Each lane runs its bounded pre-bench idle probe and its live device check. No lane may start a witness or a bench until all four lanes have finished those checks. This removes the sibling-race hypothesis for E3's refusals (S75), which remains unproven; it is not a claim that the race caused them. A lane that fails its checks at the barrier is refused, with no retry; the other lanes proceed.

Nothing else changes: per-row identity checks, the F4 split witness, F5 (live gfx942/304 CUs, PCI, 750 W, 45 min), F7 lane costs and the F8 row-boundary cutoff all apply.

## Analysis

- **Q1R (sole primary):** E3's Q1, computed on the E3R rows alone.
  - Same eligibility, same paired statistic, same bootstrap (20,000 resamples, `random.Random(130304)`, ascending frozen index).
  - A verdict requires at least 100 eligible pairs (F2).
  - **E3R replicates E3's Q1 iff Q1R passes** (the whole 95% interval below zero).
- **Q2R and Q3R (descriptive):** as in E3, on the E3R rows. The Q3 prefixes use E3's frozen global orders restricted to the E3R positions, with missing entries reported.
- **Pooled (descriptive only, no verdict):** Q1 and Q2 over E3's and E3R's verified rows together.
- **Descriptives, preregistered for E3R:**
  - the sign-agreement count between f and y;
  - the Spearman rank correlation between f and y, with a 95% percentile bootstrap interval (20,000 resamples, seed 130304, Q1 order);
  - the medians of y and f.
- **F3:** review-13 recomputes everything from the raw records before any statement.

## Execution limits

- **One launch only.** No retries or replacements, and refusals are terminal. If the launch ends before any device observation, E3R stops.
- **Steering steps:** steering checks the pool and relays in writing after review-13's gate.
- **Deadline:** if E3R is not gated by 16:15, it is dropped and handed off.
- **Wording:** as in F6. A Q1R pass means only that, on these rows, Formocast's absolute error on the log time ratio is smaller than the zero predictor's in the paired median.
