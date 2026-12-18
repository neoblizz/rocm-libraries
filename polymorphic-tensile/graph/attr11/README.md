# MI300X split mechanism atlas

**Exposed diagnostics only.** `notes/codex-attr11.md:T1` defines the
population, controls, forecasts and exclusions. `atlas.json` indexes the
tables by panel, GA, direction and exact operand A / operand B / output
type. `lines` are 1-based in **all** three files for a panel. For example,
`panels.L4.cells["GA2/remove"].lines.all` is 2 in `l4-traffic.jsonl`,
`l4-clocks.jsonl` and `l4-mechanisms.jsonl`. Do not add aggregate rows
to their dtype partitions. `tools/attr11/report.py:by_panel` checks that
the partitions sum to each metric's own denominator. Null is undefined,
not zero. All paths below are relative to `polymorphic-tensile/`.

The **separate** exposed follow-ups do not change the original 8,203:
[T19](t19/README.md) tests GA2 additions and GA3 directions on four
more panels; [T27](t27/README.md) decomposes Double SK3 workspace
removal, with the conversion on S in the parallel stratum. The same
forecast's tree stratum has its own [T34](t34/README.md) budget and
record. Do not pool their results with each other or with this census.
[T36](t36/README.md) compares a second unprofiled L15 window against
the first. It measures repeatability, not a new score or label set.

## What is measured

* `graph/edits/codex-attr11-forecast.json` at `c5c4bde745e` binds the
  five `*-predicted.jsonl` tables and first-pass eval11 label hashes.
  Join `case`, not symbols. The launch packet hash covers both endpoints.
  S keeps the incumbent and strict USO; T adds GSU 2 if S has 1, else
  removes the split. `delta_pct = 100(T/S−1)`. Costs in the atlas are
  natural log T/S: positive = slower. Signed residual = observed minus
  predicted; `delta_error` = median absolute residual minus F0's median
  absolute residual. See `tools/attr11/plan.py:census,endpoint` and
  `tools/attr11/diagnostics.py:bind,prices`.
* `*-traffic.jsonl`: `pressure` compares modeled main miss intensity
  to pre-MALL EA main reads; `change` is T minus S. Byte intensities
  are bytes per 512 padded MFMA FLOPs; request counts per million padded
  FLOPs. `requests.ea_total` includes main and any GA2 post, R and W on
  the same dispatch; `change.full_change` combines byte estimates across
  passes. A `rho` on a movement compares it to signed timing residuals;
  a `rho` on an agreement compares model to instrument. L3 is **only**
  a join to add11's request pass (`8e3d962cbb2`). `l3-requests.jsonl`
  gives main read ranks without a width or byte gap. A's pressure-active
  subset is in `scorecard.json:pressure_active_A`; L5/L6 are implied
  inputs, not pressure prices. See `tools/attr11/traffic.py:read,write,summary,request_alignment`.
* `*-clocks.jsonl`: S and T separately, paired, and all-six sensitivity.
  `change` is **frequency** log(T/S), not a cost. `atlas.json:clocks`
  uses paired support; `level_error` pools both endpoints on that support.
  The `split` clock cost below has opposite sign and more restrictive
  support. `tools/attr11/mechanisms.py:clock_pair,clocks`.
* `*-mechanisms.jsonl`: `profile.bill` = busy work + service cost +
  relative post cost; `profile.split` decomposes service into clock and
  duty costs. **Means** add, marginal medians do not. `gap` here is
  profiled minus original log cost. `signs` partitions by the original
  resolved label, never profiler duration. `scorecard.json` counts all
  first-pass calls; predicted gains include unresolved calls in their
  precision denominator. `tools/attr11/mechanisms.py:components,signs`,
  `tools/attr11/scorecard.py:counts,comparison`.
* `atlas.json:sign_counts` sums counts only. `win` partitions the original
  wins into `no_profile`, `discordant` (nonnegative profiled total), and
  four groups with a negative profiled total. `needs_post` means the main
  did not get faster. For a faster main, `work_only`, `service_only` and
  `both_better` refer to which of the **two main terms** decreased; there
  can also be post savings. `confirmed_*` counts R or clock support on
  these four groups combined. `winners` gives the same breakdown by dtype,
  omitting zero-win strata. See `tools/attr11/report.py:confirmed_wins`.
* `l4-native.json{,l}` and `l4-ga2.jsonl` separate the native main and
  relative helper charges on GA2. `observed_less_profile` is the **negative**
  of the profile gap. `l4-bootstrap.json` contains the prespecified paired
  intervals, not confidence bounds for every atlas entry. See
  `tools/attr11/asymmetry.py:attach,summary` and `tools/attr11/traffic.py:intervals`.

## Receipts and replay

`*-r.jsonl`, `*-w.jsonl`, `*-c.jsonl` keep per-case reductions and refusal
flags, including invalid cases. R/W stage counts are medians in forecast
metric order after waves; T4 defines paired `change`. C distinguishes
service, frequency and joint support. `runs.jsonl` records lane IDs,
times, controls, clocks, cap, SKU and ledger hashes. `attempts.jsonl`
has pre-release refusals only. `accounting.json` weights utilization by
lane × sample over successful chunks, **not** the whole node or wall
time between chunks. See `tools/attr11/read.py:check_chunk,failures`,
`tools/attr11/physics.py:traffic_terms,clock_terms` and
`tools/attr11/accounting.py:utilization,ledger`.

CPU replay from committed reductions, no device access, rebuilding,
timing or private raw files. Keep the source history for the eval11 and
add11 pins and the add11 tracking ref; the checks fail closed on missing
or changed inputs. Commands omit `--write` to **compare** existing bytes.

```sh
tools/attr11/cpu.sh python3 -B -m attr11.accounting
tools/attr11/cpu.sh python3 -B -m attr11.scorecard
tools/attr11/cpu.sh python3 -B -m attr11.atlas
tools/attr11/cpu.sh python3 -B -m attr11.report
tools/attr11/cpu.sh python3 -B -m attr11.record
```

`graph/edits/codex-attr11-observed.json` binds the original graph edit,
forecast, first-pass labels, counter reductions, scores and next-test
list. `tools/attr11/record.py:build` references the unchanged forecasts
and first-pass labels by commit, path and SHA-256. The displayed GA2
price shifts are **means on profile support**; the error difference is
between **all-body medians** and is not their sum.

The private receipt audit is separate: `attr11.plan`, `attr11.read`
without `--cached` or `--partial`, `attr11.accounting --raw`, and
`attr11.native` via the same CPU wrapper. It needs the pinned peer
scripts, original private manifests, counter receipts and original
analytical binding. See `notes/codex-attr11.md:T2,T3,T7`. Never run
the acquisition queue for a replay.
