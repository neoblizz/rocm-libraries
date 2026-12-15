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
- tools/param_graph_query.py: show / touches / blast / reads / impact / formula / shipped /
  pairs / subsystem / stats. `impact <param>=<value>` answers the project's actual question -- which
  SHIPPED SOLUTIONS a change affects, per arch -- from data already in the committed graph.
- tools/param_graph_formulas.py: composes each derived field's assignment sites (guards
  evaluated, augmented operators applied as mutations, sites replayed in source order) and
  checks the result against 26,235 shipped solutions. Single-assignment locals are inlined
  so each rule is self-contained. 71 fields resolve; 38 are reproduced exactly, 13 of them
  needing multi-site composition (e.g. LoopIters = LoopUnroll then //= MatrixInstK or
  //= NumDotElements*NumWaveSplitK by instruction path, on 20,579 solutions). The 33 partial
  ones are reported with counter-examples.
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
- Formula checking: the first version evaluated each site's expression without evaluating its
  guard, so it scored sites that never fire and reported them as disagreements. The published
  "57 of 180 verified" was inflated by this. Fixed by composing sites with guards evaluated;
  the honest figure is 38 of 71 resolved fields, with the rest reported as unresolved.
- Guard evaluability: the purity whitelist omitted ast.In, which silently made every
  `'X' in state` guard unevaluable and dropped MacroTile0 and NumThreads out of the verified
  set. Fixed.
- Reproducibility: param-graph.json was NOT byte-reproducible -- the builder iterated Python
  sets, whose string-hash order varies per process, so identical code produced differently
  ordered artifacts (edge and node content were identical; only order moved). Fixed by
  sorting everything that reaches the artifact; verified byte-identical across
  PYTHONHASHSEED values. The other four generators were checked and were already
  deterministic. The documented code-only fallback (no ~/pt-data) was also exercised for the
  first time and works: 3603 edges, empirical layer dropped.
- Stale usage lines: logic_param_cond.py did not list the `policy` subcommand and
  param_graph_build.py did not list --cond-nmi, both added after the headers were written.
  Fixed.

## Spec-conformance gaps closed (task 1 asks for these PER PARAMETER)
- codegen files AND FUNCTIONS: nodes carried files only. Now codegen_functions
  ("path:line function") plus a `reads <param>` query. 410 params have >=1 reading function
  (median 4, max 405); StaggerU resolves to exactly 4 functions vs "2 files" before.
- derived-from / derives and rejection rules (where + why): both were only recoverable by
  joining the edge list. Now on the node: derived_from (264 nodes), derives (188),
  rejection_rules as {at, reason} (164). `show <param>` is now the whole task-1 entry.

## Central claim stress-tested against all 17 shipped archs (notes 5.3c)
- The spec's six archs are a minimum; the tree ships 11 more. Re-ran the default-share test
  over all of them, which could have falsified "RDNA never swept StaggerU". It did not:
  StaggerU is at the generator default in 70-100% of solutions on EVERY one of the twelve
  RDNA libraries (gfx1171 exactly 100.0%), while DepthU is off-default in 100% everywhere.
- It did correct the framing. 5.3a grouped StaggerU with WorkGroupMapping as one "RDNA
  exception"; they have different histories. StaggerU sweeping is CDNA-lineage from gfx908
  on (arcturus 39.7%, aldebaran 13.7%), never adopted by RDNA. WorkGroupMapping sweeping is
  recent - old CDNA leaves it at default like RDNA does (98-99%), only gfx942/gfx950/gfx1250
  moved it. Lineage for one, vintage for the other; not ISA family.
- Consequence for gfx1260: gfx1250 is the only RDNA-family library that swept both, so it is
  the precedent; gfx1200/gfx1201 would inherit four generations of sweeping neither.

## Headline predictions the graph now makes (notes 5.3b, 6.2a)
- Forcing StaggerU=0 changes 85,866 gfx1200 solutions (99.9%) and 13,486 gfx1201 (99.3%),
  vs 132 on gfx1250 (0.3%) and 9,770 on gfx950 (11.4%). On RDNA4 those sit at the
  never-swept default, so that is an upper bound on the EDIT, not on the risk.
- Enabling WorkQueueStealing: the raw count (100% of 75,227 recording solutions) misleads;
  the addressable set is StreamK+Hybrid/Dynamic, which is 72,716 on gfx950 and ZERO on
  gfx942. The query prints the node caveat so this cannot be misread.

## Next (handed on; none blocking)
- Confirm with TENSILE_DB that shipped gfx1200/gfx1201 take the sizeMapping.staggerU branch
  (needs a built device library, so out of scope for a research session) -- notes 9.3.
- Measure uniformSummationOrder on gfx1201: no generator change needed -- notes 9.4.
- Toggle WorkQueueStealing on the gfx950 Hybrid set (85% of that library already meets the
  precondition); CPU asm A/B first per harness/ab.md -- notes 6.2.
- (closed, not parked) Derived-field long tail: measured why the remaining 193 never resolve.
  46% of attempts fail because the field is never serialized into a logic YAML at all (106 of
  264 fields); the rest mostly need DataType objects the YAML flattens to ints, or arch
  capability tables (isaInfoMap/asmCaps) that are not solution fields. The ceiling is the
  shipped data, not the extraction -- notes 2.6, 9.6.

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
- Force-pushed with --force-with-lease as specified; the rewrite landed as
  origin/pt/param-graph = 1cf941b6328, with later ordinary commits on top.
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
- Phase DONE. All spec deliverables and done-criteria met; history rewrite done and
  re-verified (e29dc90 ancestor, token scan 0, old base unreachable).
- This checkpoint stress-tested the central case-study-1 claim against all 17 shipped archs
  rather than the spec's 6. It survived and strengthened: StaggerU is at default in 70-100%
  of solutions on every one of the 12 RDNA libraries (gfx1171 exactly 100.0%).
- It also corrected my framing: StaggerU and WorkGroupMapping have different tuning
  histories (lineage vs vintage), so 5.3a's "exception group" was wrong.
- For gfx1260 the precedent is gfx1250, the only RDNA-family library that swept both.
- Remaining work needs a GPU or a built device library - no benchmarking in this session.
