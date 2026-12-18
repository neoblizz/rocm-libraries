# 2026-12-18 — E3 prediction freeze (F1.1)

**Claim: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.**
This is a CPU forecast, not an accuracy, speedup, dispatch or delivery result.
There are no device observations in these records. Neither preregistration
document was changed after scoring.

## Order and scope

- `1d48cba7d55` froze the score-blind sample and draft. The finalized
  `polymorphic-tensile/orchestration/specs/e3-prereg-final.md` at
  `87f6e2af45a` was followed by F7 at `82d6a777a24`. Both were verified on
  the steering branch before scoring. Review-13 gated the sample and
  preregistration at R271/R272, not the device run. F2 requires at least
  100 eligible **verified** pairs for a primary verdict. F7 counts one
  elapsed interval per lane, including any pre-bench refusal.
- The first forecast invocation started at 14:00:11 PST and completed at
  14:00:56 PST. `e3_predict.py:pinned_inputs,run` required the clean product
  `32a5273a57dfda4d5f5e42f76e9a8b9afa03a5ab`, the frozen sample digest and
  every restricted logic hash. The integrated
  `projects/hipblaslt/utilities/optgraph/__main__.py:plan_edits,score_edits`
  ran on all 400 original automatic incumbents. No flags specialize S. The
  sole edit for evaluation is the same-UID GSU removal `g → 1`.
- Full sample SHA-256 `0b84e45eb0f9cec084df0064a5f945e1fcf5566bcfb361854b90dc44127f91e4`.
  The binding of those inputs to predictions is
  **`forecasts/manifest.json` SHA-256 `08dd957c02e4c838f0d9d2a73d00ceda284ca606069f89274c7bbb89462684bc`**.
  It includes the source trees, scorer and model stamps, hardware, backend
  descriptors, both global orders as zero-based sample indices and all lane
  hashes. `plans_sha256` and `scores_sha256` hash the ordered arrays of **full**
  plans and scores, including non-GSU candidates, with `optgraph/contracts.py:encode`.
  Each lane record includes the raw input, full plan and full scores digests,
  UID, logical edit ID, split, both backends' statuses, endpoint times, delta
  percentages and detail. Interleave by `index` for `rows_sha256`.

## Coverage, not performance

`forecasts/manifest.json:statuses` and `forecasts/lane-*.json:rows[].scores`:
**384** unvalidated numeric Formocast forecasts and **16** abstentions. Of
the 83 FNUZ-output keys, 79 have numbers. Thirteen abstentions are rejected
simulator launches and three are XCC-group divisibility refusals
(`shared/origami/edit_delta/edit_delta.cpp:simulation`). Stock analytical
abstains on all 400. No errors, retries, substitutions, zero-filled estimates
or exclusions from the two orders. `predicted_ln` is `ln(edit_us/base_us)`
for a numeric pair and null otherwise. A refusal to forecast is not a
refusal to verify.

`e3_predict.py:orders` calls `optgraph/ranking.py:rank` for the structural
order and stable-sorts that order by predicted percent ascending, with
abstentions last. Independent checks using `(g, M*N, edit_id)` and then
`(predicted_delta_pct or +infinity if absent, structural_rank)` reproduced
both permutations and checked every logical ID and endpoint ratio. The
40- and 80-request prefixes intersect in 24 and 53 indices, respectively.
Those intersections say nothing about wins. No sign gate is applied.

## Reproduce on masked CPU

Use Python 3.12 with the project's rocisa, PyYAML and nanobind dependencies,
the tracked sample and scripts from this branch, and a separate clean Git
snapshot of the **exact product commit**. The object database must also
contain the sample and steering revisions. `source_root` below is this
branch's checkout, `snapshot` the clean product checkout, and `scratch` a
new out-of-tree directory. Run the `inputs` step from `source_root` with
the stock logic files available. Only the ignored `build/e3` inputs are
placed in the product checkout. The relative input path matters to plan
hashes. Do not reserialize the logic or reuse a saved score based on ID alone.

```bash
export HIP_VISIBLE_DEVICES=-1 ROCR_VISIBLE_DEVICES=-1 CUDA_VISIBLE_DEVICES=-1
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
export PYTHONHASHSEED=13
session=polymorphic-tensile/sessions/codex-p13-origami
cd "$source_root"
export PYTHONPATH="$snapshot/projects/hipblaslt/tensilelite:$snapshot/projects/hipblaslt/utilities:${PYTHONPATH:-}"
python3 -B "$session/e3_sample.py" inputs "$session/e3-sample.json" "$snapshot/$session/build/e3"
cd "$snapshot"
cmake -S shared/origami -B "$scratch/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_CXX_COMPILER=/opt/rocm/bin/amdclang++ -DCMAKE_PREFIX_PATH=/opt/rocm \
  -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON -DORIGAMI_ENABLE_NN=OFF -DORIGAMI_BUILD_TESTING=OFF
cmake --build "$scratch/build" -j 4
python3 -B "$source_root/$session/e3_predict.py" "$scratch/build/origami-score" "$scratch/forecast"
diff -qr "$source_root/$session/forecasts" "$scratch/forecast"
```

No lane may run from this note. The protocol, identity, prediction and
device-readiness gates remain separate under F1, F4 and F5.
