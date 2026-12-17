# Four product handoffs · December 17, 2026

**Keep the four published ranges.** The product review base is `9adc6cf7502`,
not the research tip. Steering S1/D3 superseded the proposed rebase. At
`17645748406` the integrated hipBLASLt tree is already the E1g host (including
preference reset) plus the independent swizzle generator. There is no missing
fix-specific change to append. A rebase would import research files and empty
two reviews. No product ref was rewritten or moved.

| Branch | Old tip | Verified tip | Build and tests | Bitwise replay |
|---|---|---|---|---|
| [pt/handoff-uso2-start-count](../handoff/uso2-start-count.md) | `5ecc792883c` | `5ecc792883c` | Both hosts, local client and MI300X probe built | gfx1201 pending; gfx942 running |
| [pt/handoff-col-band-cap](../handoff/col-band-cap.md) | `9640a3857e1` | `9640a3857e1` | Host built; 31/31 CPU | gfx1201 pending |
| [pt/handoff-col-transpose](../handoff/col-transpose.md) | `f64e8be3839` | `f64e8be3839` | Range verified; build queued | gfx1201 pending |
| [pt/handoff-cell38-dtv-swizzle](../handoff/feature-enable-p3-cell38-dtv-swizzle.md) | `ee0657f88a4` | `ee0657f88a4` | Scoped gfx942 built; 53/53, 5 parent failures; assembly passed | gfx942 pending |

**Verified structure.** From `polymorphic-tensile/`, `python3 -B tools/handoff_series.py
--against 17645748406` checks all six implementation/test pairs, paths, parent
links, mode and blob deltas, remote-tracking tips and integrated coverage
(`check`, `check_product_paths`). Take [mode 2 and reset](../handoff/column-mode.md)
through `3d1da8200b1` once. Cap and E1g are alternatives on that prefix;
transpose stacks on E1g alone. The swizzle pair is standalone. On its actual
tip `tools/codex_review_swizzle_scope.py:swizzled,classify` found 49 swizzled
files, no plain classic GSU=0 among them: 25,030 plain positive/auto and
498 custom or subtile MX solutions.

**Registered check, not a new forecast panel.** [Prediction `93f7392273a`](../graph/edits/codex-handoff9-refresh.json)
compares the same edit before and after refresh on the *same* incumbent. With
identical analytical inputs, Origami(after) − Origami(before) is zero where
defined. That is not a prediction of parity with OFF. These exposed checks
test correctness, not time, and contribute no held-out cases or price labels.

## What phase 8 qualifies

**Structural rule.** On these static launches, first resolve auto GSU and
apply the device clamp per split. Count distinct K starts along the mapping
driver, bounded by the driver tile count (zero stagger means one start).
One start protects both duplicate axes. With more than one, M driving protects
columns; N driving protects rows. The driver is *at risk*, not guaranteed to
differ. This assumes other inputs are uniform along the checked axis. USO1
removes the rotation; column-only mode removes its dependence on N, not M.
See `tools/steer8/regime.py:70–100`, `tools/detaxis/packet.py:launch` and
[the preserved-axis handoff](../handoff/preserved-axis.md).

**Measured previously; recounted here.** `tools/steer8/wave2_validate.py:validate`
on `orchestration/libsample/wave{2,3}/sample.json` and corresponding
`orchestration/ledger/libsample_mi300x_wave{2,3}.jsonl` gives:

| MI300X | Matched incumbents | OFF protected checks passed | USO1 checks passed | Unit axes skipped per mode |
|---|---:|---:|---:|---:|
| Wave 2 | 1,442/1,445 | 1,983/1,983 | 2,828/2,828 | 56 |
| Wave 3 | 560/560 | 556/556 | 1,116/1,116 | 4 |

Zero protected breaks on **2,002** distinct matched UIDs across these two
kernel-disjoint waves; unit axes are not empirical passes. Three mismatches
excluded. This is UID disjointness, not proof of unique compiled bodies
against every exposure. Wave 2 overlapped 25 UIDs of the early split8 frame;
excluding them leaves 1,417/1,417 without a protected break. See
[steering S1.1, S2, S4 and verdict](claude-steer-8.md),
`notes/codex-review-9.md:224–263` and `notes/codex-split8.md:186–197`.

On gfx1201 **1,297/1,300** were valid, **1,833/1,833** protected axes held,
and all **391/391 active f32-destination drivers broke** (MI300X: 310/313).
That last number counts **differences**, not patches passing. Local S1 was
prospective; 286/286 had not started by the later steering commit. Among
16-bit destinations 163 at-risk axes held. See `notes/codex-gfx1201-axis.md:19–43,90–115`.

These OFF/USO1 results do not qualify any particular mode-2 guard, swizzle
arithmetic or speedup. Even the separate [split8 S6](codex-split8.md)
USO1 split experiment got the direction right on 43/43 completed bodies
(43/57 planned) but the magnitude within one mirror floor on 0/43. No
transfer of those prices to these branches.

## Exact-tip CPU checks

**Swizzle.** `bench/remote/fe2_build.sh` built the four-solution gfx942
GridBased library from `tools/feature_enable_p2.py:cmd_mklogic` on frozen
cell 38. Both test files in the [swizzle note](../handoff/feature-enable-p3-cell38-dtv-swizzle.md)
passed (53). Replacing just `Components/{GSU,StreamK}.py` with `9adc6cf7502`
failed exactly the four MI16/32 A/B steps and the classic partial start.
All four pre-fix A/A assemblies matched after local-label normalization
(`tools/codex_review_sk4.py:normalize`). Against the tip, unchanged
incumbent; on *each* static, queue and stealing edit only two immediates
changed: A start 256 → 4,096 elements and step 512 → 8,192 bytes.
`tools/codex_review_cell38.py:check,check_k_coverage` confirmed 255/256 →
0/256 wrong A origins on the static split and full K coverage at all four
depths. This is address coverage, not a numeric GPU result.
