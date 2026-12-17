# Explore the optimization graph offline

From `polymorphic-tensile/`, with Python 3.10+:

```sh
out="$HOME/pt-data/codex-graph-viz/graph.html"
python3 -B tools/graph_viz/generate.py -o "$out"
```

Open `graph.html` directly in a browser with JavaScript enabled. Keep the file local: it includes
the graph, ledger and provenance. The generator uses the standard library and repository code;
the document embeds the data, styles and script, with connections disabled. No server or install
is needed to view it (`tools/graph_viz/generate.py:main,render`, `tools/graph_viz/viewer.html:5`).

## Read the views

- **Explore.** Press `/` to find a node, edge or measurement ID (MID). Select a node to center
  its neighbors. Hover or focus an edge for its component sign, formula, confidence and source;
  select it for the full record. Toggle edge families in the legend, drag to pan or zoom the full
  map. Codex δ is a separate retrospective graph. Crosswalk links mean related concepts, not
  identical equations or controls (`tools/graph_viz/viewer.js:searchEvents,makeGraph`,
  `tools/graph_viz/diagram.js:drawGraph,edgeTip`, `graph/codex/schema.md:Concrete overlay crosswalk`).
- **Apply edit.** Start with `remove_node(StaggerU)`, or choose Add node → USO column mode or
  work stealing. Each replay fixes an action and control, not a search for another kernel.
  Regime filters narrow recorded cases and measured pairs, not the graph topology. Occupancy
  here means grid workgroups per CU; tokens mean N (`tools/graph_core.py:regime`,
  `tools/graph_viz/viewer.js:regime,editControls`). Bold closure edges actually fired. Other
  highlighted structural edges indicate possible reach, not a timing trace. The inspector links
  to closure, accuracy and recovery (`tools/graph_viz/viewer.js:currentImpact`,
  `tools/graph_viz/details.js:editPanel`).
- **Recovery patterns.** Follow a trigger to its replacement or additional edit. Inspect declared
  links, costs, guards and individual measured pairs. Filters do not recompute stored medians.
  Graph-core ranks by predicted time with workspace and prepacked weights offered. A shape match
  is not proof of dispatch; same-problem evidence can use a different action or pin. A proposal
  is a check to run, not a verified win (`tools/graph_viz/details.js:patternPanel,recoveryMenu`,
  `tools/graph_core.py:compensate,pattern_lookup`).
  **Qualification** shows a separate, fixed panel with its source commit, row pins and
  limits. Expand **Measurements and controls** for the numbers. These panels never
  change with filters or supply lookup prices. Legacy catalogue entries link to their
  native patterns. Transpose (parity miss), swizzle and preference reset are unpriced
  (`tools/graph_viz/details.js:measuredGroups`, `graph/schema-v2.md:Recovery patterns`).

## What the numbers mean

**Predictions, not new measurements.** Python applies the base edit and calls graph-core with
the full-fit constants. JavaScript only selects and formats results. Negative latency change is
faster; positive predicted saving is faster than the trigger. An unpriced edge is not a zero-cost
edge. An edit can still have a whole-path price. Refusals and partial KRing sums display **Abstain**;
the extra Stream-K removal example has no measurement (`tools/graph_viz/replay.py:export_cases,offers`,
`tools/graph_core.py:predict,time_terms`, `graph/schema-v2.md:Recovery patterns`).

**Historical evidence.** Accuracy uses separate leave-one-case-family-out retrodictions or P3
transfer records, not the current full-fit prediction. Queue-to-stealing replays use measured Q;
historical S/Q composition uses incumbent A. A different launched grid gets no matched score.
Open the ledger and forecast details to see the controls and source rows
(`tools/graph_viz/replay.py:evidence,p3_scores`, `tools/graph_viz/details.js:heldOut`,
`tools/graph_core_eval.py:186`).

## Verify or refresh

```sh
python3 -B tools/graph_viz/test_graph_viz.py -v
python3 -B tools/graph_viz/check_browser.py "$out"
```

The second command requires local Playwright and Chromium (`--chromium PATH` if needed).
CPU checks cover replay equality, evidence binding, every rendered ID, navigation and offline
behavior; these do not establish kernel performance (`tools/graph_viz/test_graph_viz.py:SnapshotTests,RefusalTests`,
`tools/graph_viz/check_browser.py:check_map,check_patterns,check_controls,main`).

`--graph-dir` takes a complete graph snapshot. V1 and v2 are live inputs; v1 edges get local
`v1:kind:src->dst` IDs and missing ratings stay unrated. Unknown versions fail closed. Review
changes to historical evidence, constants and patterns before updating `tools/graph_viz/evidence.sha256`;
do not blindly regenerate pins. The `?` guide lists the input and evaluator hashes
(`tools/graph_viz/generate.py:Inputs,read_base,read_codex,build_payload`).
