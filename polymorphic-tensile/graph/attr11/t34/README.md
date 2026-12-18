# T34: separate L15 tree receipts

Same [T27](../t27/README.md) graph edit, **tree only**, 88 exposed
Double SK3 workspace removals. The prediction table is still
`../t27/l15t-predicted.jsonl` at `6f68f2f94d0`. Neither main has a
separate conversion. The 264 new counter jobs are not latency labels.
The independent T34 budget and runner were sealed at `5da92c0d2e7`;
do not charge these intervals to the closed parallel window or add
their means to its means.

* `atlas.json:counters` uses T27's definitions. `primary_negative` is
  null: this is a secondary. `gaps` is a within-body log T/S identity;
  `T_work` and `T_clock` refer to T alone. `paired_split` requires at
  least four blocks valid on both endpoints and for the whole profile.
  `traffic.ranks` uses simultaneous requests on the R pairs; `bytes`
  and `intensity` require measurements from both passes. Case-level
  effects and exclusions: `l15t-components.jsonl`, joined by `case`.
* `runs.jsonl` and `accounting.json` preserve pool UTC times, prior
  sums, control sets and ledger identity. `clock.tsv` is three triples
  of local-before, pool, local-after epoch seconds, acquired by bracketing
  a remote `date +%s.%N`. `receipt.tsv` is the committed stage pin and
  pool inspection time, then each path, SHA-256 and pool inode change
  second (`stat -c %Z`) for the pre-launch snapshot. After comparing
  every file to its Git blob, the proof uses even the **end** of that
  second. No adjustment is applied to any measured interval or reading.
* `notes/codex-attr11.md:T34` gives the table, the clock check and its
  limits. `graph/edits/codex-attr11-t34-observed.json` binds the data.

Public replay from `polymorphic-tensile/` with the source history, no
pool or private captures:

```sh
orchestration/bin/ptq check-frozen graph/edits/codex-attr11-t27-forecast.json
orchestration/bin/ptq check-frozen graph/attr11/t34/budget.json
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t34
tools/attr11/cpu.sh python3 -B -m attr11.score34
```

The private uncached replay additionally runs `attr11.budget34`,
`attr11.read34` and `attr11.accounting --t34 --raw` via the same CPU
wrapper. It needs the T27 tree jobs, pinned peers and T34 raw receipts;
do not start the acquisition queue.
