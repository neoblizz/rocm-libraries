# T19: exposed split follow-up

This directory extends, but does not change, the original census in
`../atlas.json`. `notes/codex-attr11.md:T19` at `41008baf7f0` defines
the experiment. `graph/edits/codex-attr11-t19-forecast.json` at
`fa274607159` binds all six launch groups, the prior evaluator reveals,
and the capture stack. **No new latency label or price.** `S` is the
incumbent with strict USO. `T` changes GSU on that incumbent: 1→2 or
split→1. `tools/attr11/plan.py:census` binds the serialized packets and
commands; `tools/attr11/suite19.py:PANELS` gives the six groups. Suffix A
means GA2 additions, suffix G means GA3, split by direction in the atlas.

## Reading the result

* Read `*-ranks.json:primary` for each GA2 addition group. On the same
  R-valid cases, `total_F0` is Spearman ρ of the change in simultaneous
  main + post EA read + write requests per million padded FLOPs against
  signed F0 residual. Both differences are T−S, residual is observed
  minus predicted log(T/S). `main_read_F0` uses just main EA reads.
  `total_minus_main` and `F0_minus_F2+GA3` subtract the indicated rank
  coefficients **within** every joint body draw. No width or HBM
  assumption. The interval concerns ordering, not elapsed time.
* `tools/attr11/score19.py:paired,contrasts` re-ranks after resampling
  sorted IDs 10,000 times at seed 11114 per group. Average ties, linear
  percentiles, descriptive 95% intervals. `draws` inside a measure counts
  finite draws. `undefined` counts the rest. `positive` requires a lower
  bound above zero; `false` does not establish absence. `prior` includes
  the historical F2 intermediate as context only. `cells` gives point
  statistics by exact operand A / operand B / output type, with an `all`
  row first. No pooling across panels.
* GA3 `*-steps.jsonl` is **post hoc** context, not another primary.
  Each row holds one R-valid set (`n`, `cases_sha256`) fixed across
  F0 → Fp → F2 → F2+GA3. `rho_total_ea` uses the signed residual;
  `rho_ea_shift` instead uses the change in predicted log T/S relative
  to the preceding price. `changed` counts nonzero shifts. Unlike the
  GA2 `prior` medians over all cases, `median_error` here uses only
  this same R support. See `tools/attr11/score19.py:history,inline_steps`.
  The record checks the sorted R case hashes against the traffic rows
  for each GA2 primary and every GA3 row. For GA3 it also reconstructs
  the full ordered cell/type partition (including `all`) from the frozen
  predictions and the valid IDs from R flags. Matching omissions from
  both tables still fail (`tools/attr11/record19.py:check_pairs,check_steps`).
* The corresponding `*-traffic.jsonl`, `*-clocks.jsonl` and
  `*-mechanisms.jsonl` share the units and support rules of `../README.md`.
  The atlas indexes their matching 1-based rows. Use `case` to join
  `*-predicted.jsonl` to R, W and C reductions, never line number or
  symbol. L8 has no active pressure treatment. L7 and L9 require f16 or
  bf16 A for Fp. L11 has Fp=F0 plus the separate Fp-reuse and Fp8 clocks.
  `tools/attr11/plan.py:endpoint`, `tools/attr11/diagnostics.py:bind`.
* `runs.jsonl` contains lane IDs, UTC bounds, clocks, SKU, power cap,
  controls, telemetry and PTQ hashes. `attempts.jsonl` includes the failed
  release in T20. No cases from it enter a reduction. The same frozen
  order restarted with shorter chunks. `accounting.json` keeps failed
  lane time separate. Pool time is not the workstation clock.

## Replay

From `polymorphic-tensile/`, with the T19 reveal commits and T1 evidence
available locally. The public checks need neither the remote machine
nor private traces. The last two commands replay individual R passes:

```sh
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t19
tools/attr11/cpu.sh python3 -B -m attr11.score19
tools/attr11/cpu.sh python3 -B -m attr11.record19
tools/attr11/cpu.sh python3 -B -m attr11.score19 --group L8A --requests
tools/attr11/cpu.sh python3 -B -m attr11.score19 --group L9G --requests
```

Private raw replay (no acquisition) additionally requires the pinned input
and build manifests, peer scripts and private `runs/` tree:

```sh
tools/attr11/cpu.sh python3 -B -m attr11.plan19
tools/attr11/cpu.sh python3 -B -m attr11.read19
tools/attr11/cpu.sh python3 -B -m attr11.accounting --t19 --raw
```
