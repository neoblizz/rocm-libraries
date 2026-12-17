# Handoff: opt-in, single-launch Origami estimates

**Recommendation: keep stock.** The extensions are useful for inspecting
work and traffic, but show **no general improvement over predicting zero**.
Do not use them to enable a feature, change a kernel, select a substitute,
or rank recovery options for deployment. No retuning or shipped kernel-logic edits.

## Series and contract

Local-only `pt/handoff-origami-mechanisms` on `9adc6cf75025dfc31a29d9a20cd549ba87c15ea9`:
`3b8e2abde5a` native API, `5735a7c73d2` Python, `7eb3f5c3459` tests,
`9c3a479c0f0` docs, `d4a29fdb585` parallel-region guard with regression.
Only the session branch is authorized for push. The same product trees
are available at **8501dd8690b** on `pt/codex-origami-ext`. All five
patches reapplied cleanly to the base, reproducing the exact tree.

```sh
git format-patch -o /tmp/origami-patches 9adc6cf7502..pt/handoff-origami-mechanisms
git diff --exit-code 8501dd8690b pt/handoff-origami-mechanisms -- shared/origami bindings/python/rocm-origami
```

`O/` = `shared/origami/`, `B/` = `bindings/python/rocm-origami/`.
`O/include/origami/gemm_extensions.hpp:mechanisms_t` and
`B/csrc/bindings.cpp:estimate_with_mechanisms` expose four switches for
one incumbent: `reuse`, `camping`, `fixup`, `stealing`. With `options{}`
the API returns the stock scalar directly, including maximum-double refusal
(`O/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`). Compare
the two **resolved** launches in cycles. Supply device capacity, mapping,
post-clamp stagger count, actual grid/reduction and queue mode. Never infer
XCC from a name. For parallel Stream-K omit `sk_tiles` or pass all output
tiles, **not** the packed split factor. See `O/README.md:Offline estimates`
and `projects/hipblaslt/tensilelite/src/StreamK.cpp:computeParallelReductionSplit`.

**Costs.** No device-code, tensor packing, workspace allocation or kernel
launch is added. Remap packing cost is **not** priced. This is a host
trace: roughly one visit per tile × K iteration (twice when warm), bounded
row-period loops, LRU entries per live cache panel, resident worker storage,
and queue count × drain rounds (`O/src/origami/gemm_extensions.cpp:trace_panels,operand_t::access,queue_rounds`).
Static cuts and swizzle addresses are approximate; no K-coherent XCC reorder,
mixed partial/whole queues, demand-dependent issue timing or CDNA5 extension.
On x86-64, ROCm 7.2 AMD clang 22, Release shared library with OLC on,
`size -A -d liborigami.so` base → tip: `.text` 547240 → 567304 B,
`.rodata` 19088 → 19664 B. File size +25968 B. `nm -D --defined-only`:
one new strong function, four weak template exports, none removed. No
selection-path runtime speed or ABI compatibility claim.

## Evidence and limits

Paths here are relative to `polymorphic-tensile/`. Forecast model
**371a329f7b6** predates the invalid-input guard; no affected frozen
launch. Prices use `graph/origami/constants-ext.json:devices,address_phase,queue`.
Detailed methods and caveats: `notes/codex-origami-ext.md`.

* **Held-out:** `graph/edits/codex-origami-ext-effects.json:353` (203 paired
  edits): problem median absolute log error stock .03481, combined .02528,
  zero .02260. Combined minus zero 95% CI [−.01161, +.01558]; 48/88 resolved
  signs and 5/70 magnitudes. Same file `:2309`: split gains hold by problem
  but not by kernel (nine-UID difference CI [−.585, +.007]). `:1494`:
  incremental stealing resolves once in three, magnitude missed.
* **Traversal:** `:1657,1983` in that record: F misses both resolved
  magnitudes; M4 gets both resolved signs wrong even with memory exposed
  (`4b14d9fe2a0:polymorphic-tensile/notes/graph-origami.md:§11`). Phase
  excesses come from one strided acquisition and are applied regardless
  of demand. Pitch and size were confounded, the level is a size proxy,
  and start concentration alone is insufficient. Demand dependence remains
  a hypothesis. S4: no baseline signal. Exploratory S6: six private signals
  without math, not coefficient replication; at 256 MiB two gaps **grow**
  with dominant math. No exposure coefficient at either size. See
  `graph/edits/codex-origami-ext-exposure.json:15` and
  `graph/edits/codex-origami-ext-replication.json:16`.
* **Counters:** `graph/edits/codex-origami-ext-counters.json:24,206`:
  MI355X exact work/atomic counts 11/11, L2 within 10 pp 10/11, fabric
  and busy within 20% **0/11** each. MI300X primary refused (5/9 XCC
  mismatches); `graph/edits/codex-origami-ext-layout.json:15` is only a
  post-acquisition diagnostic. No validated post-MALL HBM, LLC hits or true
  occupancy. Exact work does not establish service time or a steal benefit.
* **Correctness:** `O/tests/test_gemm_extensions.cpp` (`[mechanisms]`)
  checks exact stock equality, rejection, bytes, cuts and queues; 10 cases,
  76 assertions. Clean tip, `O/README.md:Build and test`, ROCm 7.2, NN off:
  249/249 CTest with OLC on; OLC off 223 native cases on the matching
  session tree. Installed binding `B/tests/test_gemm_extensions.py:test_opt_in_estimate`
  passed. `tools/origami_ext/differential.py` matches 48/48 cold CPU traces.
  No device numerical change here. The 20 client checks in
  `graph/origami/counter-gfx{942,950}.json:slots` are strict norm/allclose,
  **not** bitwise row/column USO evidence.
