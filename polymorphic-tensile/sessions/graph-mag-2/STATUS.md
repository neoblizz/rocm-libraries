# STATUS: graph-mag-2 (graph-core phase 3: kernel-disjoint magnitude and the four named mechanisms)

Phase: DONE

## Done
- **Verdict: the success criterion is NOT met.** This is an honest negative.
  - On the kernel-disjoint split E, no priced band beats zero with an interval that excludes 0.
  - The p3 rank is 0.387 (anchored) and 0.274 (structure), both below 0.549.
  - What the graph supports: prioritizing guarded same-kernel checks, with honest abstention.
    It gives no magnitude guarantee.
  - All four mechanisms were frozen before measurement and scored. Two structural faults are
    measured but unpriced: the reuse cost of K-start spread (M4), and the K dependence of the
    split background (M2 and the 10591 witness).
- **D0** (notes section 2):
  - `ba8faffef01`: tools/graph_mag_design.py repinned to `d41ad64c59a`, manifest verified.
  - `ed23745b09a`: structured predict output. Priced terms carry edge ids; partial, unpriced
    and mechanism edge ids are explicit.
  - `3a01f1bedde` and `3bf087d08f2`: param-graph schema 2 (stable id and confidence on all
    4023 edges), the P3 record schema key with its verifier, viewer support, `rebuild.sh` and
    `graph/schema-v2.md`.
  - `5318d6bf017` (D0 worker; notes 2.1):
    - the overlay rebuilt with GRID_FILL (83 nodes, 216 edges);
    - the additions ledger `graph/graph-additions.json`, checked offline and against git (R30);
    - QUEUE, KRing and cut fields in the structured output (R32/R44/R45);
    - duplicate evidence lines refused (R42);
    - 21 viewer tests pass.
  - No price moved. I re-checked at `34a55cd11db`: every tool check passes, and the p3 E
    predictions, M2 score and E score regenerate byte for byte.
  - The reviewer closed D0 in R52. Its `d0build4 --browser`/`--guards` and
    `structure4 --cycles --cut` pass without `--diagnose`.
- **D1.** `ebf1d9b8718` predeclares the kernel-disjoint split E: 305 rows, 145 problems,
  `graph/eval/graph-mag2-split.csv`, sha256 `12fc3ff3159a...`. Membership fails closed
  (`39c99f66afa`). The protocol and amendments A1-A4 are in notes section 1.
- **D2**, each a graph edit frozen before measurement (notes sections 3-6):
  - **M1, USO-clamp cost / MALL tier** (`43c45396436`). Both arms beat zero. The tier form shows
    no magnitude gain over flat. The memory-only replay stays exploratory (R39).
  - **M2, GRID_FILL** (freeze `ad8d825786c`; score `2438c7a8eb6`):
    - C1 true on rows, but not a general win per problem.
    - C2 true: a split runs 55-69% faster on grid-8 problems, as predicted.
    - C3 false: the WGP basis loses to the CU basis.
    - Full-grid split cost is wrong in both directions.
  - **M3, Stream-K S/P on MI300X** (`048df86e664`, `d6954fb6253`, `741559b4631`):
    - 30 pass/pass cells; form A chosen.
    - The gate prices P, C and S; W and G abstain.
  - **M4, cap pins** (freeze `c74d64f235c`; score `78550a77c99`; strict readers through
    `7b4a6a37990`):
    - C1 (cap direction) is FALSE. F/C was -8.7% and -11.3%, beyond the floor; p3 predicted
      +0.19 and +0.16. The graph has no reuse term.
    - C2 ties zero. C3 holds weakly.
    - C4 is one-sided: no slowdown against StaggerU on beyond the floor (floors 3.8-9.7 pp).
    - C5: within one launch, all 512 column hashes are equal at the gate's alpha 2^-10. This is
      not equivalence across alphas, launches or arms.
- **E score** (`5fa30ac79d8`; `graph/eval/graph-mag2-e-score.json`, sha256 `509c7316b9c5...`;
  notes section 7):
  - p3_gated anchored, per problem: 0.0214 vs zero 0.0223, CI [-0.0045, +0.0011].
  - Priced subset (102 rows / 68 problems): 0.0304 vs 0.0428, CI [-0.0206, +0.0084]. 44 of those
    rows are priced at exactly 0.
  - The subset's 0.687 rank is mixed: 0.595 without Stream-K, 0.555 for su_removal (R40).
  - The point gain decomposes numerically to the 17 anchored Stream-K rows. Without them,
    p3_gated loses at the point (0.0433 vs 0.0428). Family and architecture are confounded.
  - Without the incumbent anchor, the 17 Stream-K rows give [-0.01434, +0.34853], so the
    anchor is not a resolved magnitude gain (R43).
- **Recovery pattern** for the column cap, as a graph record: `graph/edits/graph-mag2-m4-cap.json`
  ("remove the N-tile StaggerU driver => set(StaggerU=2)").
  - It carries the narrow `evidence_scope` above.
  - The patch series is another session's pt/handoff-col-band-cap. Notes 6.3 give its curator
    the paired F/C rows from M4.
- **Published sets for pt-codex-struct** (`346ddd09c3a`, R51 fix `34a55cd11db`):
  - `graph/eval/graph-mag2-sets.json`, sha256 `22e936d29ebe...`, built by
    `tools/graph_mag2_sets.py build`. `check` reproduces it; `selftest` refuses 22 damaged
    inputs.
  - E: 84 macro keys (arch|A type|MT0|MT1|DU) and 50 solution keys.
  - Identification groups (attempts / pins / tile keys):
    - phase-2 ID: 108 / 39 / 29;
    - phase-2 split: 7 / 4 / 4;
    - phase-2 Stream-K: 30 / - / 5 (21 fit-eligible);
    - M1: 22 / 7 / 6;
    - M2: 11 / 9 / 8;
    - M3: 10 / - / 5 (9 fit-eligible; cell 210 skipped validation).
  - Exposure only:
    - M2 probe-only: 5 / 4 / 2, E kernels, never timed;
    - M4: 3 / 1 / 1, on 10555, the kernel of 55 E rows.
  - The counts match codex-review-4 R47. The reviewer re-checked them in R51/R52.
  - Rule: an identification cell keeps E held out only if neither its macro key nor its solution
    key is an E key (`tools/graph_mag2_split.py e_kernel`). On gfx942, check the macro key and
    the UID.
- **Steering, ORCHESTRATOR.md 17:55** (re-read 18:09, unchanged):
  - 1: the 10591 witness is recorded in notes section 8.
  - 2: the sets are published. pt-codex-struct is in BUILD with nothing frozen or scored, so
    there is nothing to integrate.
  - 3: R42 is in `5318d6bf017`, retested without `--diagnose`. R43 and R40 are in `65a93e8692b`.
  - 4: the graph-v2.json, graph_core.py and evidence.sha256 changes are committed in
    `5318d6bf017`.
- **pt-codex-struct's reservation**, read 18:09: it reserves gfx1201 pins 10580 and 10450 for
  identification, and 11 pins for checks. This session makes no further acquisitions and will
  not use them.
- **Reviewer codex-review-4**, read 18:09, R12-R52:
  - R36/R37: notes 6.2.
  - R38: closed (0/57).
  - R39: the M1 replay stays exploratory.
  - R40/R43: notes 7, confirmed in R49.
  - R41: no scanner hits in this session's blobs. The R4 endpoint is inherited in the project
    AGENTS.md and CLAUDE.md; this session did not add it.
  - R42/R44/R45 with R30/R32: closed in R52.
  - R46: MECH closed.
  - R47/R51: the sets match; 210 is now flagged not fit-eligible.
  - R48 and R50 concern STRUCT.
- **finalize-history** (`orchestration/finalize-history.sh graph-mag-2`), at `93b9a4c7398`:
  `pt/graph-mag-2 tip=93b9a4c7398 contains_old_base=no host_hits_in_history=0`. This STATUS
  commit adds only this file.

## Next
- None for this session.
- For a successor, a structural reuse term for K-start spread, fitted on non-E kernels (M4 data
  are on an E kernel).
- Also for a successor, the K dependence of the split background, then a re-test on E. This is
  in pt-codex-struct's scope.

## Blockers
- None.

## Last-updated
2026-12-16T18:09:47-08:00

Summary:
- DONE. Success criterion NOT met (honest negative). D0, D1 and all four mechanisms are frozen, measured and scored.
- E: p3 rank 0.387/0.274 (needs 0.549). p3_gated 0.0214 vs zero 0.0223 per problem, CI [-0.0045, +0.0011].
- The priced point gain is numerically Stream-K's: it is anchored, arch-confounded and not a resolved magnitude gain.
- M4: graph gets the cap's direction wrong (no reuse term). Cap: one-sided no-slowdown; 512 column hashes equal in one launch.
- ID and E sets published for pt-codex-struct. D0 closed (R52). finalize-history clean at 93b9a4c7398.
