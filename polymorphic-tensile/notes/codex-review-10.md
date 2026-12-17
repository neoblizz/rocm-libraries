# Phase 9 adversarial review — December 17, 2026

CPU review only. Paths relative to `polymorphic-tensile/`. Dates are PST unless indicated.
An exposed case stays exposed even if refused, unscored, or later given a different shape.

## R1 — MI300X frame passes, not a freeze or timing verdict

`4626e62d637:graph/perfwave9/plan.json` (12:11:46, SHA-256
`40e4e0d3abaad6a0a6e5247bfed13d9a602661bc172eeb8f5939bd4edf51bcd7`):
778 distinct problems, UIDs, symbols and ELF main bodies across 20 type/layout bands.
Reproduce on the workstation from this directory:

```sh
git show 4626e62d637:polymorphic-tensile/graph/perfwave9/plan.json > "$OUT/plan.json"
python3 -B tools/review9_panel.py "$OUT/plan.json"
```

* `tools/review9_panel.py:prior,inspect_table,main`: verified all 78 local file digests
  across five release directories. Independently walked serialized exact-key tables,
  cross-checked solution UIDs, raw size mappings and code-object bytes, and built a
  connected-component search over UID, symbol digest and main-body digest. No sampled
  component intersects hard or soft identities from `graph/steer{5,6,7}/exposure-ledger.json`,
  underfill, detaxis, split8 (all 177), waves 1–3 (including wave-1 source and actual picks,
  and wave-2 mismatched dispatches), or the two pinned smoke transcripts. Shared macro-tile
  families are **not** held out. This is not semantic equivalence of differing ELF bodies
  or authentication of a remote deployment. The ELF parser `tools/codex_review_library.py:unbundle`
  is shared with the producer, not its index cache or exclusion code.
* `tools/review_starts.py:resolve` on serialized mappings agrees for 778/778;
  natural GSU 1–8 counts **415, 103, 58, 53, 59, 32, 29, 29**. 402 multi-start.
  Bare index is not a key (753 distinct). No inference from names, and no claim yet
  that actual launch packets, correctness, noise or held-out predictions pass.
* `17645748406` smoke failed at `tools/test_codex_graph2.py:Graph.test_catalog_recovery`;
  the `8fdc49043e8` catalog digest alone uncovered a second stale pin in
  `tools/test_handoff.py:PatternChecks.test_evidence_pins_and_product_links`. Notified
  tooling and handoff. The follow-up at `5b91e372868` already separates the split source
  `933285fba1d` from publication `02696087267` and checks both; adopted both pin changes
  here without changing the graph or relaxing the other products' evidence checks.

## R2 — automatic splits, smoke and counter controls

* `5b91e372868:tools/graph_core.py:resolved_gsu,regime,correctness,mechanism_state`:
  substituted each plan row's serialized `globalSplitU`, `globalAccumulation`, stagger,
  shift, mapping and prefetch into its cell. 777 requests were auto. No differences on
  778 rows vs explicit natural splits for any of those four calls. **But** the recovery
  path was still wrong: `trigger_effect(CELL, dict(CELL, GSU=1))` on
  `tools/test_graph_auto_gsu.py:CELL` (auto → 32) lost nothing; a target of 32 falsely
  added `SummationSplit`. Sent to tooling. Replayed `847a8f1dec9`: correctly loses
  `GlobalSplitU` and adds nothing respectively. This repairs classification of an edit,
  not a new timing experiment. See `graph/edits/codex-review-10-auto.json`.
* `425853cc349:orchestration/libsample/libsample_worker2.py:check,predict,uniform` now
  requires a clean client result and re-attested identity, reads the serialized size
  mapping and refuses a multi-split launch; not a license to score split runs or to claim
  wave-1 source coverage. Reported two distinct smoke import failures: wrong `panel`
  in `tools/codex_struct/test_struct.py` with global demand precedence, missing `guard`
  in `tools/chanphase/descriptive.py` without the fallback. Put each suite first.
* `python3 -B tools/review9_clock.py fb40be9df71 smoke` checks committed forecast,
  registry, staged sources, locked ledger, capture bytes, waves and device stamps.
  `d17956319a0` 12:13:04 precedes GPU 0 pool start 12:13:17.692 by recorded clocks;
  no assertion of clock synchronization. Confirmed the **failed** raw instrument:
  first 76-group mean count/duration 7.84088 vs observed 2.08206 GHz, last 304-group
  quad-scaled duty 3.62312. These are calibration diagnostics, not held-out GEMM data.
  The revised surplus rule is explicit in `fb40be9df71:notes/codex-busyrate9.md:R1`.

## R3 — gfx1201 frame and smoke follow-up

`python3 -B tools/review9_rdna.py daafdb1f540` independently checked the local release
against `graph/gfx1201-9/panel.jsonl` (SHA-256
`40adad44116aa0816480f7b7cade86b1d549122cb20e91df9eccb12441f53f29`).
264/264 distinct exact-key selections, serialized mapping digests, OFF/USO1 control
words and start counts matched. Closed index/UID/symbol/text/zero-stripped-text aliases
over the nonlegacy tables: zero intersections with prior keys, including 1,300 axis
registrations (1,242 text groups), both exposure tiers, candidates and wave ledgers.
TN/TT/NT/NN = 84/81/55/44. Dense 191, control 24, band8 16, band2 9, packM/N 12 each.
This checks registrations, not live rediscovery, timing or recovery.

`3e8caa901f7:orchestration/bin/ptgate` resolves the import collisions. Next baseline
failure at `tools/graph_origami/test_backend.py:inputs` (graph-v2 differs from
`e10dc9621408`) reported to tooling. No historical evidence pin relaxed here.

## S1 — chronology convention

Use the steering estimate at 12:19: **add 51.5 s to pool timestamps**, not to
workstation commits. Thus the smoke margin to pool start becomes +65.19 s; even raw
order agrees. This estimate is not a bound on clock skew. `tools/review9_watch.sh`
samples actual published fork tips from 12:22:55 onward; first observation is an
upper bound on publication time, not a claim to know the instant of a push. Check
tranche B separately from A, in particular for the clock-price forecast. Do not
credit work first observed after outcomes without independent provenance.
