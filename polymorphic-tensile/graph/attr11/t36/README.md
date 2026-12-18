# T36: two-window repeatability on exposed L15

**What changed?** Only the timing window. The ST edit is still removal
of the 256 MiB workspace budget on the same Double SK3 incumbent. No
new price, score, threshold or label. `notes/codex-attr11.md:T36` at
`bee5247380a` is the contract. `80217ff51bd` seals the body list,
statistics, schedule, budget, original input digests and references to
the [T27](../t27/README.md) graph predictions. See the forecast and
observed records at `graph/edits/codex-attr11-t36-{forecast,observed}.json`.

* `drift.json:first_pass` gives the primary all-body result, then the
  parallel and tree secondaries. `absolute` is the median of absolute
  changes, not the absolute signed median. `changes.jsonl` is sorted by
  case; positive `change` means the fresh T/S ratio is larger. Each
  difference is fresh minus E107 **natural log of the within-block
  contrast**, not a ratio of marginal latency medians. See
  `tools/attr11/plan36.py:changes,summarize` and `tools/perfwave9/score.py:measure`.
* `trace.json` is the new window, with gate fingerprints, event/host
  times, GPU and batch IDs, and PTQ and telemetry receipts. The original
  is `e60b0636fd5:graph/eval11/l15-trace.json`. All 256 firsts enter the
  primary, including the three originally unresolved. The same 26
  fresh-process repeats run after the first-pass barrier and do not enter
  a median. `tools/attr11/plan36.py:census,launches` checks the original
  jobs, per-case command, packets, gates, and old first/repeat labels.
* `drift.json:fresh_window` records pool UTC and the pre-dispatch clock
  bracket. The workstation verified the pushed tip before the bracket.
  `min_publication_lead_s` uses the lower bound on workstation minus
  pool time at the first batch. The budget uses start through end,
  including lock acquisition. The interval estimates resample **bodies,
  not windows**, and are conditional on this machine and these times.

Public replay from `polymorphic-tensile/` with the original Git pins,
no hardware, private captures or acquisition:

```sh
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t36-forecast.json
tools/attr11/cpu.sh python3 -B -m attr11.plan36
tools/attr11/cpu.sh python3 -B -m attr11.drift36
```

The separate raw check, `tools/attr11/cpu.sh python3 -B -m attr11.read36`,
requires the controller receipts, E107 jobs and pinned peer scripts. It
parses every slot and launch, verifies the first/repeat barrier, compares
the canonical ledger event multiset and reproduces `trace.json`. Never
dispatch the queue for replay.
