# Can a graph price an edit on a different kernel?

Paths relative to `polymorphic-tensile/` unless prefixed with `projects/`.
[V] = repository evidence, [R] = independent CPU reduction, [D] = inference,
[H] = hypothesis. This review does not change a kernel or collect timings.

## R0 — prior contract, December 16, 2026

Base `9b1cc2fa33a`. Scope: `orchestration/specs/{codex-review-4,graph-mag-2,codex-mech}.md`.
Prior: `notes/codex-review-3.md:Verdict and replay guide` supports prioritizing
guarded checks, not automatic enablement. Keep the old tools. Test the following
on successive immutable snapshots; report inconclusive rather than passing
if evidence is missing. Do not expose either design to the other before both freeze.

1. **Publication.** Follow ancestry, not just dates. Require a fixed graph path,
   regime, cohort, coefficients or ID rule and forecasts before outcomes; compare
   frozen blobs with later inputs. Separate ID, prediction and scoring commits.
   Previously observed labels are a back-test even if a score lands later.
   Inspect amendments, exclusions and cross-reading claims. Git cannot certify
   private access or launch time. Verify source paths and digests at reachable
   revisions, using `d41ad64c59a` or later on the shared base for legacy data.
   Scan project history, including commit messages, for disallowed host markers
   without emitting them. Check declared resource use; no inference of absence
   from missing logs.
2. **Independence.** Rebuild the partition from structural fields before using
   outcomes. Intersect evaluation with *every* ID set, and the two new ID sets
   with each other. Check physical problem, architecture and family, resolved
   UID and index in the correct library, macro geometry and split variants.
   Report uncertain identities, possible aliases and whole-problem spillover
   separately. Require a fixed incumbent, no measured winner selection, no
   search or experimental-catalog substitution. Record every attempted arm,
   exclusion, abstention and fallback, not just successes.
3. **Mechanisms.** Recompute sign, units and control from the graph for skinny
   clamp, split fill, Stream-K S/P and cap. Check fixed-cost/partial-tile limits,
   fixup counts, grid and work conservation, clamp recovery vs split cost and
   incremental vs end-to-end effects. Compare models only on matched arms.
   No new fitting. Check synthetic boundary cases and temporary edge cuts;
   declare any extra quantitative control before execution.
4. **Admission.** Bind each before/after and validation to the same problem,
   UID/index or documented equivalent, path, launch, direction and repeats.
   Recompute paired noise and exclusions from available trials. Inspect nulls,
   order, drift and profiling coverage against `projects/hipblaslt/harness/PROFILING.md`.
   Time alone never proves USO: require exact-axis, exact-launch bit checks.
   Exercise positive controls and single faults on scratch copies: missing,
   duplicated, nonfinite, negative/invalid, stale, wrong path, wrong key,
   failed validation, partial repeats and changed references must not score.
5. **Score.** Reproduce each declared estimand, masks, tie handling, rank and
   bootstrap. Independent check: latency ratio `edited/reference`, positive =
   slower. Use `abs(log(predicted ratio) - log(observed ratio))` vs the same
   loss for ratio one. Compare the two medians, not the median of differences.
   First take each problem's median loss per arm, then the median over problems;
   report row results alongside. Pair resamples by problem with replacement,
   preserving duplicates and all edits. For an independent 95% percentile
   interval use NumPy default_rng(4104), 10,000 draws, linear quantiles, sorted
   keys. Negative model-minus-zero favors the model. Flag few independent units,
   mixed coverage and shared kernels. No win by problem unless upper bound <0;
   also check the graph-mag-2 rank target 0.549 on the declared split.
6. **Graph export.** Check stable unique IDs, confidence, schema versions,
   mechanism reach, partial vs unpriced vs zero, offline viewer and Python
   receipt agreement. A metadata-only rewrite predicts zero price change.
   Check reader behavior, graph records and backward compatibility, not just
   snapshot sizes. Recheck final tips, history and all reported corrections.

The graph edit `graph/edits/codex-review-4-admission.json` is a review rule on
evidence, not a kernel feature. No case-study code or handoff branch is in scope.
