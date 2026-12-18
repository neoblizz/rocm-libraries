# Opt-in gfx1201 serial-L2 estimate — research only

**Keep stock behavior.** This is a test of a latency model, not a product kernel change.
It did not demonstrate lower held-out error than a zero edit cost for strict USO or a
WGM traversal change. Do not select kernels, deploy recoveries or extrapolate to
gfx1260 with this estimate.

## Patch series

The three consecutive **product-only** commits on `pt/codex-gfx1201-10` are `43941be1dd5`
(native and Python), `ea1fd6737e6` (tests) and `c0bd93fe403` (docs). To extract them:

```sh
git format-patch -o /tmp/origami-serial-l2 b148bf1764b..c0bd93fe403
```

Local-only `pt/handoff-origami-serial-l2` contains the same three patches as `87340b5dec4`,
`35420c285a6` and `7bf266b35c7`. Applied in order to `117f0c31d76` in a clean temporary
index, each reproduced the two product subtrees exactly, with no other changes. Verify with
`git diff --exit-code c0bd93fe403 7bf266b35c7 -- shared/origami bindings/python/rocm-origami`.
Use that integrated base, **not** the older mechanisms-only
handoff at `8ab4e9170f8`: it lacks the demand extension and patch 1 does not apply unchanged.
No upstream or separate handoff push.

`O/` = `shared/origami/`, `B/` = `bindings/python/rocm-origami/`.
`O/include/origami/gemm_extensions.hpp:estimate_with_serial_l2` exposes the new entry point;
`B/csrc/bindings.cpp:549` and `B/src/origami/__init__.py:39,144` export it to Python.
`O/src/origami/gemm_extensions.cpp:estimate_impl,estimate_with_serial_l2` requires gfx1201,
reuse and camping, one static part, no Stream-K, dynamic or sliding assignment and no
Tensile GSU other than 1. Pass the **resolved** traversal, grid and rotations of the same
incumbent twice. Subtract cycles after minus before. The point of comparison is the delta,
not an absolute prediction or rank across solutions.

`O/src/origami/gemm.cpp:memory_latency_impl` uses `L2 + max(MALL, DRAM)` instead of the
max of all three only when requested. `O/src/origami/gemm_traffic.hpp:memory_model_t`
defaults the private switch to false. Same traffic trace, constants and subsequent overlap.
No extra GPU instructions, tensor storage, workspace, packing or dispatch. The host still
pays for `trace_panels` and its cache state; the composition adds no trace pass. No runtime
speedup or ABI qualification claimed.

**Measured host cost.** Built `shared/origami` at `117f0c31d76` and `c0bd93fe403` in
separate Release trees (x86-64, ROCm 7.2 AMD clang, `GPU_TARGETS=gfx1201`, shared and
OLC on, NN, fetching and tests off). On `liborigami.so.1.0`, `size -A -d`: `.text`
570,424 → 570,680 B; `.rodata` 20,048 → 20,112 B. `stat -L`: 856,360 → 857,248 B.
`nm -D --defined-only`: 235 → 236 strong text symbols, new function only, none removed.

## Validation

- `O/tests/test_gemm_extensions.cpp:260` (14 cases, 140 assertions in the executable)
  and `B/tests/test_gemm_extensions.py:test_serial_l2_is_local_and_opt_in` (3 tests in
  the file) passed. Includes unchanged miss traffic and resident-case identity, invalid
  target, assignment and option checks. `tools/gfx1201_10/predict.py:endpoint` checks
  both mechanism traces against each other and both stock results against stock.
- `graph/gfx1201-10/scores.json:primary,active.strict/on,primary_gates`:
  median absolute log error .014692 vs .015069 zero, paired 95% difference
  [−.002091, +.001807], 12/22 signs, 0/55 resolved predicted gains. Zero protected-axis
  failures in 1,696 primary checks. The full repeat changed resolution from 22 to 23;
  14 cleared the floor twice (`graph/gfx1201-10/confirm/scores.json:active.strict/on`).
- `graph/gfx1201-10/wgm/scores.json:primary,multi,equal_fill_pairs`, fresh WGM 8 → 1:
  .024048 vs .023605 zero, paired 95% difference [−.001322, +.003757], 5/12 signs,
  1/69 resolved predicted gains, 0/9 above the size threshold. The checked launches
  produced identical output in all 1,412 timed fill pairs. The bitwise tests concern
  the **measured edits**; the estimator itself neither emits nor executes GEMM. See
  [experiment, limitations and replay](../notes/codex-gfx1201-10.md).
- A third test on disjoint single-start bodies used an **offline** setup-issue estimator,
  not a change to these patches. Its gap against zero was −.002573 [−.006118, +.000645]
  (`graph/gfx1201-10/single/scores.json:primary`). Do not add a traversal discount.
