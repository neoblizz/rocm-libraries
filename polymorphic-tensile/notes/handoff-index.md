# hipBLASLt / TensileLite handoff · 2026-12-17

**Use these results to choose short checks on the same incumbent, not to enable a library.**
No retuning or kernel substitution. Negative latency deltas mean faster. A = shipped
StaggerU-on, C = plain column mode, F = two-start cap. No claim of general parity.
[R68](codex-review-4.md#r68--verdict-and-replay-guide) gives the prediction limits.

**December 17, MI300X update.** [Check the incumbent's natural driver](../handoff/preserved-axis.md)
before changing modes for a duplicate-axis requirement. [E1g on MI300X](../handoff/uso2-start-count.md)
preserved columns on 16/16 TT and NT inputs, not rows. Its differences
from OFF and USO1 each cleared the sign floor on only one input; no
magnitudes resolved. These results do not change the product ranges.

## Product-only branches on the fork

[Phase 9 branch table and phase 8 evidence](codex-handoff9.md): the three
`-r9` tips add only the shared grouped reference test fix. Old → new:
E1g `5ecc792883c` → `156bbf1b7e8`, cap `9640a3857e1` → `d981f1121de`,
transpose `f64e8be3839` → `7a02125b068`. Swizzle `ee0657f88a4` is unchanged.
The original refs remain available. Phase 8 tested the protected-axis rule,
not these patches.

Start at **`9adc6cf7502`**. Each range contains implementation then tests. The three
host branches share **`61f681ea6d0`**: [column mode](../handoff/column-mode.md)
through `0aabd58851b`, preference reset through `3d1da8200b1`, then a
[test-only correction](codex-handoff9.md#grouped-cache-reference--original-failure).
The old grouped test's 8/8 discrimination is invalid. Take that prefix once. Review the
rest relative to the parent shown below. Research notes and harnesses stay off these branches.

| Fix and native pattern | Branch · parent → tip | Evidence and decision |
|---|---|---|
| [Column-only USO](../graph/patterns/graph-core-uso1-col-rewire.json) | Shared host prefix | gfx1201: column hashes pass 24/24 pinned and 16/16 heuristic cases. Rows can differ. Heuristic +0.75% vs A, null SD 4.60 pp. |
| [Preference reset](../graph/patterns/graph-core-uso-preference-reset.json) | Shared host prefix | Restore mode and key. 12/12 discriminating single cases; grouped state only. Correctness, not speed. |
| [Keep shipped starts (E1g)](../handoff/uso2-start-count.md) · [pattern](../graph/patterns/graph-core-uso2-keep-start-count.json) | `pt/handoff-uso2-start-count-r9` · `61f681ea6d0` → `156bbf1b7e8` | [30/30 launches](../data/codex_handoff_columns_gfx1201.csv) match replicated columns bytewise. Only 2/7 changed E1/A intervals inside tolerance. Rebuild C++ callers. |
| [Band cap](../handoff/col-band-cap.md) · [pattern](../graph/patterns/graph-core-col-band-cap.json) | `pt/handoff-col-band-cap-r9` · `61f681ea6d0` → `d981f1121de` | **Alternative to E1g.** 10555: paired host F/C +1.97% (unresolved), −8.68%, −11.31%. Forced packet byte checks separate. Guard omits GSUC, GSUWGMRR, C and first strides. Other pins lost up to 27.13%. |
| [Shorter column phases](../handoff/col-transpose.md) · [pattern](../graph/patterns/graph-core-col-transpose-issue-lag.json) | `pt/handoff-col-transpose-r9` · `156bbf1b7e8` → `7a02125b068` | **Do not enable.** 10132 columns pass, −5.06% vs E1g but +0.562% [0.308,0.786] vs A fails ±0.479 pp. Inherits E1g ABI change. |
| [Swizzled K offsets](../handoff/feature-enable-p3-cell38-dtv-swizzle.md) · [pattern](../graph/patterns/graph-core-cell38-dtv-swizzle.json) | `pt/handoff-cell38-dtv-swizzle` · `9adc6cf7502` → `ee0657f88a4` | **Standalone correctness fix.** gfx942 cell 38 strict validation restored. [Separate bit checks](../data/codex_handoff9_cell38_gfx942.csv): 16/16 per axis and 96/96 within-arm relaunches. B/MI32 CPU only. No Stream-K win on this pin. |

## No additional product series

| Recovery | Evidence and missing contract |
|---|---|
| [Prepacked A](../handoff/two-axis-recoveries.md): [panel](../graph/patterns/graph-core-uso1-panelpitch.json), [strip](../graph/patterns/graph-core-uso1-strip.json) | Both match dense USO bytes. Private formats need matching code objects; packing strip per call costs +61–185% vs A. |
| [Deterministic split](../handoff/two-axis-recoveries.md) · [pattern](../graph/patterns/graph-core-uso1-split.json) | Existing controls. Both axes pass. Ten underfilled g2 gains vs clamp, not A. Full grids mixed; scratch and reduction pass required. |
| [Stream-K](../graph/patterns/graph-core-streamk-enable.json) and [stealing](../graph/patterns/graph-core-streamk-ws.json) · [handoff](../handoff/feature-enable-p3-work-stealing.md) | Logic edits on gfx942/950. Six static guard picks; zero stealing wins in 23 production pairs. Synthetic wins do not transfer. No USO claim. |

[Build, negative controls and replay](handoff-verification.md) · [Viewer](graph-viz.md) ·
[Schema](../graph/schema-v2.md#recovery-patterns-polymorphic-tensilegraph-v2-pattern1).
Historical results use `db6dd744142`; the handoffs cite rows. The [new check](../graph/edits/codex-handoff-qualification.json)
is correctness only. Origami is for same-incumbent performance estimates, never selection;
no new backend results are claimed here ([decision](decisions.md)).
