# E3: upstream state audit, not a fit certificate

**Scope at product `32a5273a57d`: incumbents never measured by this project;
overlap with Formocast's upstream fit data is unknown.** The simulator is an
unvalidated fixed predictor. We cannot reconstruct a kernel roster for the
experiments that informed it. No project timing, P1 prediction, new coefficient
or outcome-based calibration is passed to this backend.

Paths below are relative to `shared/origami/`. `F` is
`src/simulator/tensilelite/formocast.cpp`, `S` is
`src/simulator/tensilelite/formocast_simulator.cpp`, and `H` is
`include/origami/simulator/tensilelite/formocast_simulator.hpp`.

## Verified code and provenance

- `edit_delta/edit_delta.cpp:38-58` requires a supported device and reduction,
  sets simulation mode and refuses the simulator's rejection sentinel.
  `src/origami/gemm.cpp:3456-3458,3541-3611` creates a fresh `Formocast`, sets
  the problem, size mapping and architecture, and reads predicted microseconds.
  No learned selection model, tie-breaking search, lookup by solution UID,
  nearest tuned key, or backend trained by this project is called here.
  `edit_delta/bindings.cpp:103,164-165,184-186` uses the incumbent occupancy
  or reports a fallback to one. The incumbent itself is tuned; this is not a
  claim that its tile and schedule were never tuned by the library authors.
- `S:67-102` has three architecture blobs; only `S:87-91` is selected here.
  `H:200-237` describes the layout. On the tested little-endian ABI, the
  232-byte array has **228 explicit bytes**, then four zero-initialized bytes;
  the architecture tag is assigned separately. SHA-256 including the zeros,
  before that assignment: `79514ab1cd8b02c26ac8348f8e8cce59250a4641aed6a9735f3c5b1c385f2ab9`.
  Decode the initializer at `S:89` with `struct.unpack('<22d13I', bytes(values))`
  on just the 228 literal bytes. The field groups below follow declaration
  order. These are simulator inputs, not measured clocks for this experiment.

| Location | Fields | Decoded gfx942 values |
| --- | --- | --- |
| H:202-206 | L1/L2/L3 capacity, L1/L2 lines | 32768, 4194304, 268435456; 128, 128 |
| H:207-210 | L1/L2 read and write bus widths per CU | 64, 128; 64, 64 |
| H:211-216 | max HBM, memory frequency, HBM/L3, math/boost | 3, 1300, 2307.6923076923076, 4615.384615384615, 1100, 2200 |
| H:217-224 | initialCost/Hit, flops/clk, CU, wave, L2 read/write arbitration efficiencies, XCD | 2.7, 2, 2048, 304, 64, 0.9, 0.58, 8 |
| H:225-230 | local-read B128/B64/B32 base latency, conflict multipliers | 10, 5, 2; 6, 3, 3 |
| H:231-236 | local-write B128/B64/B32 base latency, conflict multipliers | 10, 10, 10; 4, 2, 1 |

The table is **not** the only tuning-like state. The following are shared
literal rules, thresholds and approximations found in the simulation path.
They are not all necessarily fitted. Source alone does not distinguish a
hardware constant from an empirical fit, and not every stored field is used
on every call.

| Source | Other tuning-sensitive state or model choice |
| --- | --- |
| S:20-64,686-714 | Initial cost plus 1.7 per extra tile, prefetch issue terms (220, 4, 1024/64), overlap break at memory/math 1.5, large-operand threshold 67108864 bytes, tail prefetch multiplier 2. |
| F:54-86,240-366,377-407; S:162-196,318-410 | Request and coalescing formulas; L1 alignment and bank rules (including 512/256 divisibility and half hits), vector, direct-to-VGPR and bypass adjustments; L3 capacity/reuse branches. |
| F:413-470,511-675; S:775-803 | L2 refinement is code: simulate bounded WG order (at most 10 times CUs), GSU/WGM/XCC remapping, per-XCD sets and group resets. Capacity-driven eviction at F:648-657 is commented out. No persistent per-kernel hit-rate data found. |
| S:108-158,242-315; F:680-836 | Per-XCD bandwidth and arbitration limits, line sizes and store-edge fractions by vector width, 1.5 store multiplier for width 2. |
| F:90-196; S:198-240,651-665 | MB/MBSK and local reduction branches; occupancy factor 0.7, 1024-element reduction geometry, atomic term 0.1 per split, 2×1024/1900 divided by split minus one, store multiplier 4. MBSK explicitly notes missing synchronization overhead at F:162. |
| S:414-431,566-646,718-730 | Occupancy/store and loop corrections (4, 0.1), dimension/tile/DepthU/loop rejection rules and sentinel, recomputed tile and loop counts. Math clocks come from the size mapping, not a fitted response for that key. |
| F:840-972; S:823-949 | Other simulator helpers include FIFO/issue and bank-latency rules and shape-specific tie breaks. The scoring adapter does not call a tie-breaker to change the incumbent. |

**Evidence for uncertainty.** Upstream commit messages, not additional E3
observations: `1c10e07a1b34` (Motivation) explicitly compares profiler and
simulated L2 hits over different sizes and solutions. `682722c5151f` (#4907)
mentions 257 BBS TN kernels. `54eb303c3aed` (#6058, Technical Details / Test
Plan) describes prefetch, GSU, occupancy, store and cache refinements and
13k BBS test sizes with TN/NN/NT counts 569/740/635. Test sets are not
necessarily training sets. None supplies a complete fit roster. Code blobs
and revisions are in `e3-exclusions.json:sources` (`e3_history.py:model_sources`).

**Reasoning, not proof.** A single architecture blob of 232 bytes can hold
at most 58 float32 or 29 float64 values; with its actual named fields it is
not a table of individual answers for hundreds of kernels. I found no separate
fitted curve file or per-kernel response table in this call path. Shared
coefficients and hand-developed rules could still have been influenced by
the very same kernels. This is why E3 cannot establish upstream-fit separation.
