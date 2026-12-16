Phase: BUILD

## Done
- Confirmed the worktree at 83c929fb84d, read the session spec and coordination statuses (review R51; graph-mag 939aa02960f). No steering file yet.
- Scope: CPU-only offline visualization, not a new kernel, model, calibration or performance claim. Keep historical evidence, handoff gates and predictions distinct.
- Predeclared the projection invariant in graph/edits/codex-graph-viz-projection.json. Read graph/schema-v2.md, graph/codex/schema.md and the reviewer R50 projection protocol. No steering file at this checkpoint.
- First CPU payload: 1,026 ledger replays plus an unmeasured refusal example, 893 LOCO and 92 P3 links. Three P3 plan/launch mismatches are marked unmatched. Acknowledge reviewer R55: keep direct Q vs historical A anchors separate and abstain on the 20 partial KRing paths.
- Read graph-mag's unmerged formula changes, kept the merged evaluator. No steering file present.
- Generator and viewer ready for review: python3 -B polymorphic-tensile/tools/graph_viz/generate.py -o ~/pt-data/codex-graph-viz/graph.html. No generated HTML in git. Initial offline Chromium smoke rendered 530/4,231 merged and 33/60 independent node/edge elements, no page errors or other requests. R59: evidence is same-problem only; not assumed to match a proposal.
- Reviewer's offline scanner first matched a Codex prose phrase (file:lines), not an external resource. Only that phrase is normalized to “paths and line numbers”; new build passes static audit (flags {}). Input hash remains the original. No steering file present.

## Next
- Commit replay, refusal, URL and DOM tests. Exercise patterns and filters, review any corrections, write notes and finalize.

## Blockers
- None.
- Schema request for graph-mag: graph/param-graph.json:edges has no stable IDs or explicit confidence. Please add IDs and, where justified, confidence in a future version. Meanwhile use viewer-local IDs and mark missing confidence, not an inferred rating.
- Schema request: add an explicit version to graph/edits/graph-core-p3-frozen.json (currently pinned via graph/eval/p3_heldout.json:trusted_snapshot). Expose a structured partial/unpriced flag and mechanism edge IDs from tools/graph_core.py:predict instead of only path text for KRing.

## Last-updated
2026-12-16T14:14:32-08:00

Summary:
Offline HTML generator and interface now available in tools/graph_viz/.
Full maps rendered all 530/4,231 and 33/60 elements in Chromium.
1,026 rows + one refusal. Static offline check passed; HTML stays local.
Next: automated verification, notes and finalization.
