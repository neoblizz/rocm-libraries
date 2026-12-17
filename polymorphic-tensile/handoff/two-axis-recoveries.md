# Two-axis USO: prepacked A or a deterministic split

**No product patch.** Panel and strip are private codegen prototypes,
not dense-layout replacements. Split uses existing launch controls.
No automatic enable or substitute solution. All evidence below is from
`db6dd744142`, paths under `polymorphic-tensile/`, gfx1201, ROCm 7.2.

## Remove K rotation → change A placement

`graph-core-uso1-panelpitch` inserts a 256-byte gap between full M tiles;
`graph-core-uso1-strip` also lays out A by DepthU strips within each tile.
The phases move without changing K order. Both need immutable prepacked
weights, a matching private code object and format tag, and
`256 × (M/Tm − 1)` extra bytes per copy, plus any dense fallback.
Panel adds five prologue instructions per wave; strip adds two scalar
assignments relative to panel. No B pack. Ordinary `lda` cannot express
either format. See `notes/codex-remap.md:159–183`,
`notes/codex-remap-r2.md:199–244,400–413,469–492`.

Same-address replay, time vs shipped StaggerU-on, median % [95% block
sign interval]. `data/codex_remap_strip_gfx1201.csv:2–2825` and companion
`data/codex_remap_strip_gfx1201_gates.json`; reducer below.

| Case | Panel/on | Strip/on | A/A |
|---|---:|---:|---:|
| q128 | −10.533 [−12.137,−8.712] | −9.753 [−11.170,−7.906] | +0.170 [−0.376,+1.024] |
| down128 | −1.555 [−2.407,−1.025] | −10.671 [−11.007,−9.961] | −0.018 [−0.164,+0.173] |
| gate128 | +0.583 [+0.509,+0.637] | +0.303 [+0.265,+0.384] | 0.000 [−0.053,+0.033] |
| gate512 | −0.263 [−0.425,−0.099] | −0.784 [−0.890,−0.600] | +0.016 [−0.122,+0.234] |

q128 fails the ±1% null guard; gate128 retains a small loss. Not 30 or
80 independent sessions. Both axes passed; each layout matched dense
USO on 81,788,928 FP16 words. **Charging the GPU strip pack per call**
cost +60.59 to +185.30% vs on, not a measurement of panel packing.
`notes/codex-remap-r2.md:184–197,526–578,644–662`.

## Remove K rotation → split K with a fixed reduction

`graph-core-uso1-split`: USO1 + g partials, FP32 scratch `4gMN` bytes,
`8gMN` logical partial bytes (not measured DRAM), one existing PostGSU
pass, no packing. `bench/gfx1201/results/uso_col_optb_bytes_gfx1201.csv:2–25`:
both axes pass and regenerated vs runtime D matches at g=4/8/16 on two
down pins. Even g=4 cost +14.81/+10.97% vs on (strict, A/A scale 2.25 pp),
despite −16.18/−32.79% vs dense USO (`notes/uso-column-mode.md:513–584`,
`bench/gfx1201/results/uso_col_optb_ab_summary_gfx1201.csv:2–8`).

Later STRUCT forced g=2 at 8 or 40 groups: 10/10 faster **vs clamp**
(−52.20 to −1.73%, one inside its larger null); full g=2/8 mixed
(−23.59 to +204.78%). All 32 split arms passed both replicated-axis byte
tests. No claim across arms or vs on. No portable K or fill threshold.
See `graph/edits/codex-struct-recovery.json:edits`, `notes/codex-struct.md:390–412,451–485`.
The external fill check also helps underfilled grids only, not overall;
its projection came after timing began (`notes/codex-mech.md:799–843`).
Use this evidence to prioritize short checks only (`notes/codex-review-4.md:R68`).

MI300X BF16 USO1 transfer vs GSU1 (observed, not causal): underfilled long K mostly faster (long4 g=4: −19.31%, 20/25 resolved faster; bridge2 g=2: −22.30%, 22/25); near2 (near-full, g=2, K < 6144) +60.98%, 25/25 slower. No established ext+cost gain vs zero on transfer UIDs (H1 −.045 [−.139, +.082]); magnitude unpriced. Post hoc: relative to the split endpoint, the unsplit underfilled base is overpriced by about 30-40%; which arm carries the absolute error is not identified; the per-CU bandwidth idea is a hypothesis (`graph/patterns/graph-core-uso1-split.json:qualification,limits`, `notes/codex-splitcost.md:C17`).

Offline, from `polymorphic-tensile/` after fetching origin:

```sh
python3 -B tools/codex_remap/paired_stats.py --strip replay data
python3 -B tools/codex_remap/paired_check.py --strip
python3 -B tools/codex_struct/recovery.py
python3 -B tools/codex_mech_fill_score.py --check
```
