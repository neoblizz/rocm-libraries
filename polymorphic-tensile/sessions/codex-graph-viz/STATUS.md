Phase: DONE

## Done
- Confirmed the worktree at 83c929fb84d, read the session spec and coordination statuses (review R51; graph-mag 939aa02960f). No steering file yet.
- Scope: CPU-only offline visualization, not a new kernel, model, calibration or performance claim. Keep historical evidence, handoff gates and predictions distinct.
- Predeclared the projection invariant in graph/edits/codex-graph-viz-projection.json. Read graph/schema-v2.md, graph/codex/schema.md and the reviewer R50 projection protocol. No steering file at this checkpoint.
- First CPU payload: 1,026 ledger replays plus an unmeasured refusal example, 893 LOCO and 92 P3 links. Three P3 plan/launch mismatches are marked unmatched. Acknowledge reviewer R55: keep direct Q vs historical A anchors separate and abstain on the 20 partial KRing paths.
- Read graph-mag's unmerged formula changes, kept the merged evaluator. No steering file present.
- Generator and viewer ready for review: python3 -B polymorphic-tensile/tools/graph_viz/generate.py -o ~/pt-data/codex-graph-viz/graph.html. No generated HTML in git. Initial offline Chromium smoke rendered 530/4,231 merged and 33/60 independent node/edge elements, no page errors or other requests. R59: evidence is same-problem only; not assumed to match a proposal.
- Reviewer's offline scanner first matched a Codex prose phrase (file:lines), not an external resource. Only that phrase is normalized to “paths and line numbers”; new build passes static audit (flags {}). Input hash remains the original. No steering file present.
- Eight standard-library tests passed twice. Every raw prediction, 2,092 menus and 3,975 projected pattern rows replayed against Python. CPU browser checks exercise both SVG maps, all 41 pattern views, interactions, refusals, mobile width and zero secondary requests. tools/graph_core.py check passed. No steering file present.
- History preflight: pt/codex-graph-viz tip=22603511ba5 contains_old_base=no host_hits_in_history=0
- R62/63 acknowledged and fixed: tools/graph_viz/evidence.sha256 pins all 30 historical and calibration inputs independently to 83c929fb84d. V1 and V2 remain live with the overlay digest check (graph-mag has same-version metadata updates). Full 32-input digest on this build matches a0c34bf1a4879a3a… . In-memory R63 preflight with the reviewer's faults rejected 30/30, both positives passed. No steering file.
- R66 closed R62/63 independently. Added paginated pattern links, recovery preview, mixed-dtype filters and inspector jumps. No stale control observations in the unmeasured refusal. Usage and evidence limits in notes/graph-viz.md. No steering file.
- Ten CPU tests passed, including tools/graph_viz/test_graph_viz.py:SnapshotTests.test_live_term_cut_reprices_without_rewriting_history. Cutting REDUCTION_TRAFFIC → TIME in a temporary overlay changes live Python prices but not history. Existing tools/graph_core.py:Graph.__init__ emits ResourceWarnings (not changed).
- Offline Chromium passed both map ID checks, all 41 pattern views and every page of their declared links, navigation, empty filters, control identities, abstentions and mobile width. No other requests, no page errors. Reviewer static scanner: flags {}. Ruff, Black and node --check passed.
- All deliverables pushed through 7249b83694d. Final build against current origin/polymorphic-tensile (83c929fb84d): 18,393,137 bytes, SHA-256 6503a31823508cce3af40038b4564f899cd35d28781df54cf0deaac50024e734. No canonical graph or kernel changes. R68 independently confirmed that cutting QUEUE_ATOMIC → TIME changes live prices, not historical values (tools/codex_review_viz3.py --cut on 0ddf003481a). No steering file at final check.
- orchestration/finalize-history.sh codex-graph-viz: pt/codex-graph-viz tip=7249b83694d contains_old_base=no host_hits_in_history=0

## Next
- None for this session. Rebuild after future graph updates; review any changed evidence before refreshing pins.

## Blockers
- None.
- Schema request for graph-mag: graph/param-graph.json:edges has no stable IDs or explicit confidence. Please add IDs and, where justified, confidence in a future version. Meanwhile use viewer-local IDs and mark missing confidence, not an inferred rating.
- Schema request: add an explicit version to graph/edits/graph-core-p3-frozen.json (currently pinned via graph/eval/p3_heldout.json:trusted_snapshot). Expose a structured partial/unpriced flag and mechanism edge IDs from tools/graph_core.py:predict instead of only path text for KRing.

## Last-updated
2026-12-16T14:34:48-08:00

Summary:
DONE: offline viewer at ~/pt-data/codex-graph-viz/graph.html; see notes/graph-viz.md.
530 nodes / 4,231 edges plus independent 33 / 60. All 41 pattern views tested.
1,027 Python replays, 2,092 menus. 10 tests passed; no secondary browser requests.
Pushed on current base. History clean; no steering or blockers. No kernel benchmarks.
