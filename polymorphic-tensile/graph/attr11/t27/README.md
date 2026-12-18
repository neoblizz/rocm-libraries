# T27: unsplitting an exposed Double Stream-K incumbent

`notes/codex-attr11.md:T27–T29` is the contract, receipt table and
interpretation. **No new latency measurements, price or selection.**
`graph/edits/codex-attr11-t27-observed.json` binds this directory to
the K10 projections and E107 labels. Both original reduction strata
have first-pass levels; **only the 168 parallel cases have counters
under this budget**. See [T34](../t34/README.md) for the later, separate
tree acquisition. The original T27 record is unchanged.
Tree `counters: null` is not a zero or a score. `accounting.json:omitted`
explains the optional-stratum decision under the 300 s reserve. The
unchanged forecast `6f68f2f94d0` and stricter runner `e3cd11acb7a`
(`budget.json`) are separately sealed.

## Reading `atlas.json`

* S is a USO1 GA4 uniform split with 256 MiB available; T takes the
  budget to zero, on the same main with GSU 0 throughout. Only S in
  the parallel stratum has a second dispatch. K4's `fixup_cycles` is
  **not** the native post proxy. Compare real vs proxy `post_grid` and
  `proxy_grid` in `l15p-predicted.jsonl`. `prior.levels` divides original
  cycles by 2,100 times each endpoint's first-pass median in µs. No
  rank or error uses that ratio in place of the within-block label.
* `groups.L15P.counters.gaps`: mean signed residual = mean `main_gap`
  + mean `post_gap` + mean `profile_gap` on the same profiles.
  `primary_negative` requires both the `main_gap` and `main_minus_post`
  95% upper bounds below zero. Each draw resamples bodies and keeps all
  terms together. Descriptive, not a held-out test or causal estimate.
* `T_work` breaks down T's log level on **T-valid busy samples only**.
  `T_clock` repeats the whole calculation on the narrower T-only GHz
  support, splitting `normalized_service` into `ghz_log + duty_grid`.
  `paired_split` instead decomposes the **T/S** cost on matched clocks
  and valid profiles. `support` and `all_six` keep distinct counts and
  sorted case hashes for each mask. `T_wave_errors` counts visits, not
  bodies. `tools/attr11/profile27.py:factor,relative,inspect`.
* `traffic.ranks` contrasts the signed original residual with paired
  T−S EA requests per million padded operations, including post vs
  main reads alone. `traffic.bytes` compares **logical partial** change
  with measured **total EA** byte change; `intensity` normalizes each
  by padded operations / 512. `T_requests` sums the two stage-median
  T counts, not the paired differences. Different R/W passes; no HBM
  interpretation. `tools/attr11/score27.py:fabric,rank_test`.
* Join on `case`, never on line number. `l15p-components.jsonl` keeps
  one row for every acquired case, even on a refusal. `l15p-c.jsonl`
  adds the six stage samples `[duration_ns, Q, sum_GRBM, sum_GUI,
  corrected_cycles, flags]` to the T1 format. See `../README.md` for
  request widths, support and clock controls.

## Replay without acquisition

From `polymorphic-tensile/` with the original commit history and E107
reveal available, the public replay uses only committed files:

```sh
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t27-forecast.json
orchestration/bin/ptq check-frozen graph/attr11/t27/budget.json
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t27
tools/attr11/cpu.sh python3 -B -m attr11.score27
tools/attr11/cpu.sh python3 -B -m attr11.record27
```

Private verification additionally needs the masked K4 census, K10
peer scripts, original analytical binding, controller snapshots, build
manifest and raw pass receipts. `--partial` admits the intentional
tree omission **only for raw import**. The subsequent complete audit
requires all three parallel passes, verifies the reason for missing
tree, checks intervals and compares the ledger event multiset.

```sh
tools/attr11/cpu.sh python3 -B -m attr11.plan27
tools/attr11/cpu.sh python3 -B -m attr11.budget27
tools/attr11/cpu.sh python3 -B -m attr11.read27 --partial
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t27 --raw
```
