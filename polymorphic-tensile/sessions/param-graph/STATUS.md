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
  Validated key-for-key against PyYAML on one file of each format. 2380 files, 614,099 solutions.
- tools/logic_param_cond.py: class-conditional analysis (joint / nmi / default-share / policy).
- tools/param_graph_build.py + graph/param-graph.json: 456 nodes (207 tunable, 249 derived),
  4023 edges (618 constraint, 869 derivation, 2116 codegen, 420 empirical). Every empirical
  edge now also carries class-conditional NMI and a verdict.
- tools/param_graph_query.py: show / touches / blast / shipped / pairs / subsystem / formula / stats.
- tools/param_graph_formulas.py: re-evaluates the graph's extracted derivation formulas
  against 26,235 shipped solutions. 209 nodes carry a re-evaluable arithmetic form; of the
  180 exercised, 57 reproduce the shipped value exactly (35 structural identities,
  e.g. MacroTile0 = SubGroup0*ThreadTile0 on 26,186 solutions). The 123 partial ones are
  reported with counter-examples.
- notes/param-graph.md plus generated notes/param-stats-summary.md, notes/param-cond-nmi.md,
  notes/param-streamk-policy.md, notes/param-formulas.md.
- Studied shared/origami in depth. Read upstream PR 17802 and the
  vmijovic/streamk-rdna-findings campaign archive.

## Corrections made during the session (recorded because each changed a conclusion)
- Origami: config_t alone understates it; tensile_params_t carries 41 more fields. Section 7.1
  rewritten against the full ~60-field surface.
- Stream-K: counting only the canonical (TileProcessingStrategy, WorkAssignment) keys says
  gfx950 is 10% Hybrid; resolving the legacy StreamK integer too (ExecutionPolicy.py:172-176)
  says 85%. Section 6.2 rewritten; graph nodes carry a note so the raw key counts cannot be
  misread.
- Empirical edges: 139 of 935 per-arch items were data-type family structure, not interaction.
  Section 5.4's StaggerU/LocalReadVectorWidth and gfx1151 StaggerU/GlobalSplitU entries were
  withdrawn; StaggerU/WorkGroupMapping was confirmed more strongly.
- Formula extraction: augmented assignments were first recorded as if they were definitions
  (LoopIters //= MatrixInstK shown as LoopIters = MatrixInstK). Fixed; such sites now render
  with their operator and are marked "mutation".

## Next (handed on; none blocking)
- Confirm with TENSILE_DB that shipped gfx1200/gfx1201 take the sizeMapping.staggerU branch
  (needs a built device library, so out of scope for a research session) -- notes 9.3.
- Measure uniformSummationOrder on gfx1201: no generator change needed -- notes 9.4.
- Toggle WorkQueueStealing on the gfx950 Hybrid set (85% of that library already meets the
  precondition); CPU asm A/B first per harness/ab.md -- notes 6.2.
- Compose the guarded assignment sites of a field into one conditional rule, so the 123
  partially-agreeing formulas become complete; needs control-flow ordering -- notes 9.6.

## Orchestrator steering
ORCHESTRATOR.md appeared after the previous checkpoint and was acknowledged and followed.
It directed a one-time history rewrite onto the scrubbed base (explicitly overriding the
usual never-force-push rule, for this branch only).

history rewrite: done.
- Verified before acting: tree(84e6eca) == tree(f17e2c4) and tree(dad589e) == tree(e29dc90),
  i.e. the scrubbed copies are byte-identical in content; e29dc90 is an ancestor of f17e2c4.
- Safety ref kept at refs/pt-backup/pre-rewrite-pt-param-graph = c50e16838dc.
- git rebase --onto f17e2c42f2b 84e6eca2aa1 replayed my 2 post-snapshot commits cleanly;
  git diff backup..HEAD is empty, so no content changed.
- Force-pushed with --force-with-lease as specified; origin/pt/param-graph = 1cf941b6328.
- Step-4 verification: confidential-token count 0; e29dc90 is an ancestor of HEAD; local HEAD
  == origin/pt/param-graph; the old base dad589e is no longer an ancestor of my branch.
- Per step 5, no `git pull --rebase origin pt/param-graph` will be run against old history.

Confidentiality sweep of tracked polymorphic-tensile files: no host names, ssh aliases or IPs.
One observation, not acted on because the files are orchestrator-owned: the GitHub login
appears in a `gh auth token -u <login>` example in orchestration/specs/_common.md:68 and the
session PROMPT.md:68. It is the same login as the fork URL, so it leaks nothing further, but
flagging it rather than editing someone else's spec files.

## Blockers
None.

## Last-updated
2026-12-15

Summary:
- Graph v1 delivered and since strengthened: 456 nodes / 4023 edges, every edge carrying
  path:line or statistical evidence, empirical edges now class-conditioned.
- Case study 1 settled: gfx1200/gfx1201 never swept StaggerU (92.6% of gfx1201 is the exact
  default triple 32/256/8) while sweeping DepthU, LdsPad*, GRVW, WorkGroup hard. A determinism
  path (uniformSummationOrder) already exists, so the A/B needs no generator change.
- Case study 2 sharpened: gfx950 already ships StreamK/Hybrid for 85% of solutions with
  WorkQueueStealing off everywhere, so gfx950 -- not gfx942, which ships no dynamic assignment
  at all -- is where work stealing can be evaluated by flipping one flag.
- No GPU work this session (research only); no performance claim is ours.
