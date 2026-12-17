# STATUS: graph-mag-2 (graph-core phase 3: kernel-disjoint magnitude and the four named mechanisms)

Phase: WRITEUP

## Done
- D1. `ebf1d9b8718` predeclares the kernel-disjoint split E: 305 rows, 145 problems. Membership
  fails closed (`39c99f66afa`, R5). The protocol and amendments A1-A4 are in
  notes/graph-mag-2.md section 1.
- Every mechanism was frozen before it was measured. Results (notes sections 3-6):
  - **M1, USO-clamp cost / MALL tier** (`43c45396436`). Both arms beat zero; the tier form shows
    no magnitude gain over flat.
  - **M2, GRID_FILL** (freeze `ad8d825786c` at 16:54:39; score `2438c7a8eb6`):
    - C1 true on rows; per problem it is not a general win (R25).
    - C2 true: on grid-8 problems a split runs 55-69% faster, as predicted.
    - C3 false: the WGP basis loses to the CU basis on the one separating problem.
  - **M3, Stream-K S/P on MI300X** (worker; `048df86e664`, `d6954fb6253`, `741559b4631`):
    - 30 pass/pass cells; form A chosen.
    - Gate prices P, C and S; W and G abstain.
  - **M4, cap pins** (freeze `c74d64f235c` at 17:22:52; measured 17:23-17:26; scored in
    `78550a77c99` and `1e7eb3bac05`):
    - C1 (cap direction) is FALSE. F/C was -8.7% and -11.3%, beyond the floor; p3 predicted
      +0.19 and +0.16.
    - C2 ties zero.
    - C3 and C4 are true, but the floors are 3.8-9.7 pp.
    - C5 is true: the capped column mode keeps bitwise-equal columns.
    - The cap restores parity with StaggerU on within noise. The graph has no reuse term for the
      K-start spread.
- p3 forms and constants were chosen on identification rows only (`9f2e85cbc98`). The p3 and
  p3_gated E freeze is `8bf40fa2e9a`.
- **E score (`5fa30ac79d8`): the success criterion is NOT met.**
  - p3_gated anchored, per problem: 0.0214 vs zero 0.0223, CI [-0.0045, +0.0011]. Rank 0.416.
  - On the priced subset (102 rows / 68 problems): 0.0304 vs 0.0428, CI [-0.0206, +0.0084].
  - Stream-K carries the gain. Camping-priced su_removal ties or loses to zero.
  - 44 of the 102 priced rows are priced at exactly 0.
  - GRID_FILL and the split terms move no E price (R27).
- D0:
  - `ba8faffef01` repins tools/graph_mag_design.py.
  - `ed23745b09a` adds structured predict flags.
  - `3a01f1bedde` and `3bf087d08f2` (D0 worker) add param-graph schema 2 (edge ids and
    confidence on 4023 edges), the P3 record schema key with its verifier, the viewer support,
    `rebuild.sh` and schema docs.
  - Still running: the D0 worker is committing the rebuilt graph-v2.json (GRID_FILL), a
    graph-additions ledger that checks historical receipts against their own topology (R30),
    the R32 QUEUE/KRing structured flags, and a nonzero-fill witness.
- Reviewer codex-review-4, read at 17:30 (R12-R35):
  - R13: closed in `2335ee84dbc`.
  - R25: closed in `b2da5746e1c`; the reviewer confirms 0/16 (R33).
  - R27: the conditional-LOPO label and the E attribution fix are in notes 3.3.
  - R28/R29: reported as the reviewer gives them.
  - R33/R34: M4 readers made strict in `1e7eb3bac05` (38/38 faults refused).
  - R30/R32: delegated to the D0 worker.
  - R12: camp `parse` grammar still to harden (tool is labeled exploratory).
- Steering: no ORCHESTRATOR.md at any check (latest 17:33).

## Next
- Notes sections 2 (D0), 5 (M3), 7 (E score with every cut and the reviewer's R28/R29
  reliability slice) and 8 (cross-compare with pt/codex-mech; both freezes are done).
- R12 parse hardening. Integrate the D0 worker's commits and verify them. Run finalize-history,
  then set Phase DONE.

## Blockers
- None.

## Last-updated
2026-12-16T17:33:51-08:00

Summary:
- WRITEUP. All four mechanisms are frozen, measured and scored. E is scored. The success criterion is NOT met.
- E: p3_gated 0.0214 vs zero 0.0223 per problem, CI [-0.0045, +0.0011]. The priced-subset gain is Stream-K.
- M4: the cap restores parity, and its columns are bitwise equal. The graph gets the cap's direction wrong (no reuse term).
- M2: fill gain right on grid-8 problems (55-69%); WGP basis false; split cost wrong on full grids.
- Next: notes 2/5/7/8, the D0 viewer rebuild (worker), R12, finalize-history.
