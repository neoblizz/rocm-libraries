# STATUS: graph-mag-2 (graph-core phase 3: kernel-disjoint magnitude and the four named mechanisms)

Phase: WRITEUP

## Done
- D1. `ebf1d9b8718` predeclares the kernel-disjoint split E: 305 rows, 145 problems. Membership
  fails closed (`39c99f66afa`, R5). The protocol and amendments A1-A4 are in
  notes/graph-mag-2.md section 1.
- Every mechanism was frozen before it was measured. Results (notes sections 3-6):
  - **M1, USO-clamp cost / MALL tier** (`43c45396436`). Both arms beat zero; the tier form shows
    no magnitude gain over flat. The memory-only replay `805781784a8` stays exploratory (R39).
  - **M2, GRID_FILL** (freeze `ad8d825786c` at 16:54:39; score `2438c7a8eb6`):
    - C1 true on rows; per problem it is not a general win (R25).
    - C2 true: on grid-8 problems a split runs 55-69% faster, as predicted.
    - C3 false: the WGP basis loses to the CU basis on the one separating problem.
  - **M3, Stream-K S/P on MI300X** (worker; `048df86e664`, `d6954fb6253`, `741559b4631`):
    - 30 pass/pass cells; form A chosen.
    - Gate prices P, C and S; W and G abstain.
  - **M4, cap pins** (freeze `c74d64f235c` at 17:22:52; measured 17:23-17:26; scored in
    `78550a77c99`; strict readers `1e7eb3bac05`, `c77129fd70b`, `7b4a6a37990`):
    - C1 (cap direction) is FALSE. F/C was -8.7% and -11.3%, beyond the floor; p3 predicted
      +0.19 and +0.16. The graph has no reuse term for the K-start spread.
    - C2 ties zero.
    - C3 holds weakly. The floors are 3.8-9.7 pp.
    - C4 is one-sided: no slowdown against StaggerU on beyond the floor. This is not an
      equivalence result.
    - C5: within one launch, all 512 column hashes are equal at the gate's alpha 2^-10 with
      replicated columns. This is not equivalence at every alpha, across launches, or between
      arms (R36/R40). The edit record carries this as `evidence_scope`.
- p3 forms and constants were chosen on identification rows only (`9f2e85cbc98`). The p3 and
  p3_gated E freeze is `8bf40fa2e9a`.
- **E score (`5fa30ac79d8`): the success criterion is NOT met.**
  - p3 Spearman on E is 0.387 (anchored) and 0.274 (structure), both below 0.549.
  - p3_gated anchored, per problem: 0.0214 vs zero 0.0223, CI [-0.0045, +0.0011].
  - On the priced subset (102 rows / 68 problems): 0.0304 vs 0.0428, CI [-0.0206, +0.0084].
  - The 0.687 rank of the priced subset is a mixed figure: 0.595 without Stream-K, 0.555 for
    su_removal alone (R40).
  - The priced point gain decomposes numerically to the 17 Stream-K rows. With their forecasts
    set to zero, p3_gated loses at the point (0.0433 vs 0.0428). This is not a causal claim:
    family and architecture are confounded.
  - The Stream-K rank reverses without the incumbent anchor. On its 17 rows, structure minus
    anchored is 0.02473 vs 0.02218, interval [-0.01434, +0.34853], resampled over 10 problems.
    So the anchor is not a resolved magnitude gain (R43).
  - 44 of the 102 priced rows are priced at exactly 0. GRID_FILL and the split terms move no E
    price (R27).
- Notes: sections 2 (D0), 5 (M3), 6 (M4), 7 (E score with the R40 family table and the R43
  anchor) and 8 (cross-compare with pt/codex-mech). These are in `8895e395e70` and
  `65a93e8692b`.
- **Published sets for pt/codex-struct (ORCHESTRATOR 17:55), `346ddd09c3a`:**
  - `graph/eval/graph-mag2-sets.json` (sha256 `595751cb5aa8...`), built by
    `tools/graph_mag2_sets.py build`. `check` reproduces it and `selftest` refuses 16 damaged
    inputs.
  - E: `graph/eval/graph-mag2-split.csv` (sha256 `12fc3ff3159a...`): 305 rows, 145 problems,
    84 macro keys (arch|A type|MT0|MT1|DU) and 50 solution keys.
  - Identification groups (attempts / pins / tile keys):
    - phase-2 ID: 108 / 39 / 29;
    - phase-2 split: 7 / 4 / 4;
    - phase-2 Stream-K (gfx942): 30 / - / 5;
    - M1: 22 / 7 / 6;
    - M2: 11 / 9 / 8;
    - M3 (gfx942): 10 / - / 5.
  - Exposure only, not identification:
    - M2 probe-only: 5 / 4 / 2. These are E kernels and were never timed.
    - M4: 3 / 1 / 1, on 10555, which is the kernel of 55 E rows.
  - These counts match codex-review-4 R47.
  - Rule: a new identification cell keeps E held out only if neither its macro key nor its
    solution key is an E key. `tools/graph_mag2_split.py e_kernel` answers this fail-closed. On
    gfx942, check the macro key and the UID, not the index.
- D0:
  - `ba8faffef01` repins tools/graph_mag_design.py.
  - `ed23745b09a` adds structured predict flags.
  - `3a01f1bedde` and `3bf087d08f2` (D0 worker) add param-graph schema 2 (edge ids and
    confidence on 4023 edges), the P3 record schema key with its verifier, the viewer support,
    `rebuild.sh` and schema docs.
- Steering, ORCHESTRATOR.md (17:55), read 17:56:
  - 1, the pt/codex-mech 10591 witness: recorded in notes section 8 (`8895e395e70`).
  - 2, publish the ID and E sets: done (above). pt-codex-struct has published no frozen and
    scored edit yet, so there is nothing to integrate.
  - 3, R42, R43 and R40: R43 and R40 are done in `65a93e8692b`. R42 is with the D0 worker.
  - 4, the uncommitted graph-v2.json, graph_core.py and evidence.sha256: these are the D0
    worker's. It commits them or I drop them before DONE.
- Reviewer codex-review-4, read 17:57 (R36-R47):
  - R36/R37: figures in notes 6.2 (`c77129fd70b`).
  - R38: closed in `7b4a6a37990`. The reviewer confirms 0/57.
  - R39: the M1 replay stays exploratory.
  - R40 and R43: notes section 7.
  - R41: no scanner hits in this session's blobs. The R4 endpoint is inherited in the project
    AGENTS.md and CLAUDE.md; this session did not add it.
  - R42, R44 and R45 (with R30/R32): the D0 worker. Prices stay unchanged.
  - R46: MECH closed.
  - R47: the published sets match.

## Next
- Integrate and verify the D0 worker's commits:
  - rebuilt graph-v2.json and the graph-additions ledger (R30);
  - the QUEUE provenance and KRing flags (R32/R44);
  - cut ids separated from live ids (R45);
  - duplicate evidence lines refused (R42).
  Then fill notes 2.1.
- Run finalize-history at the final tip, then set Phase DONE with the negative verdict.

## Blockers
- None.

## Last-updated
2026-12-16T17:59:13-08:00

Summary:
- WRITEUP. All four mechanisms are frozen, measured and scored. E is scored. The success criterion is NOT met.
- E: p3 rank 0.387/0.274 (needs 0.549). p3_gated 0.0214 vs zero 0.0223 per problem, CI [-0.0045, +0.0011].
- The priced point gain is numerically Stream-K's; it is anchored, and arch-confounded.
- M4: the graph gets the cap's direction wrong (no reuse term). Cap: one-sided no-slowdown; 512 column hashes equal in one launch.
- ID and E sets are published for pt-codex-struct (graph/eval/graph-mag2-sets.json). Next: D0 worker, finalize-history.
