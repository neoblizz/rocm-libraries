# param-graph session status

## Phase
DONE

## Done criteria (all met)
- param-graph.md, graph/param-graph.json, tools/logic_param_stats.py committed and pushed.
- Stats run for gfx1200, gfx1201, gfx1250, gfx1151, aquavanjaram (gfx942), gfx950.
- 206/207 tunable parameters carry a definition location (99.5%, criterion was >= 80%).

## Done
- tools/logic_param_stats.py: parses both shipped logic-YAML formats (the current one stores
  only deviations from DefaultSolution, LibraryIO.py:1318; refilled per LibraryIO.py:550).
  Validated key-for-key against PyYAML on one file of each format. Run over the 6 spec archs:
  2380 files, 614,099 solutions.
- tools/param_graph_build.py + graph/param-graph.json: 456 nodes (207 tunable, 249 derived),
  4023 edges (618 constraint, 869 derivation, 2116 codegen, 420 empirical). 206/207 tunables
  have a definition site (99.5%), well past the 80% done-criterion.
- tools/param_graph_query.py: show / touches / blast / shipped / pairs / subsystem / stats.
- notes/param-graph.md (866 lines) and notes/param-stats-summary.md.
- Studied shared/origami in depth; "Origami as the analytical base" section corrected after
  finding tensile_params_t carries 41 more fields than config_t alone.
- Read upstream PR 17802 and the vmijovic/streamk-rdna-findings campaign archive.

## Next (handed to a later session, not blocking)
- Condition the empirical NMI per (data type, transpose): pooled NMI confounds real
  interaction with per-data-type family structure (notes/param-graph.md §2.4, §9.1).
- Check whether StaggerU was ever in the RDNA tuning fork list
  (tensilelite/Utilities/tensile_generator/) to settle the "never swept" inference (§9.2).
- Confirm with TENSILE_DB property-evaluation printing that shipped gfx1200/gfx1201
  solutions take the sizeMapping.staggerU branch, not the Origami one (§9.3).
- Give derived nodes a symbolic form so the graph is executable, not only navigable (§9.5).

## Blockers
None. No ORCHESTRATOR.md present at any checkpoint this session.

## Last-updated
2026-12-15

Summary:
- Graph v1 delivered: 456 nodes / 4023 edges, all edges carrying path:line or statistical evidence.
- Case study 1: gfx1200/gfx1201 sit at the StaggerU=32 default for >99% of solutions (never swept);
  gfx950 is 89% zero and gfx1250 99.7% zero. A determinism path (uniformSummationOrder) already exists.
- Case study 2: WorkQueueStealing is implemented but 0 in every shipped solution; only gfx950 ships
  the Hybrid work assignment it needs, so gfx942 needs that move first.
- Origami models ~60 fields but not LdsPad*/LdsBlockSizePerPad* (highest entropy on gfx942/gfx950) or StaggerU.
- No GPU work this session (research only).
