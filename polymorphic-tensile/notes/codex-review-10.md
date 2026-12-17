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
