# STATUS: graph-mag-2 (graph-core phase 3: kernel-disjoint magnitude and the four named mechanisms)

Phase: RESEARCH

## Done
- Read the spec, notes/graph-mag.md (all sections, esp. 6), sessions/graph-mag/STATUS.md, notes/graph-viz.md,
  sessions/codex-graph-viz/STATUS.md (schema requests), graph/schema-v2.md, the codex-review-3 close-out (R71-72).
- Branch based on origin/polymorphic-tensile 9b1cc2fa33a. Pin commit d41ad64c59a is on origin/polymorphic-tensile;
  6b6fb711d5e is not.
- D0 (part): `ba8faffef01` repins tools/graph_mag_design.py to d41ad64c59a. The 185 csv files there give the
  same manifest digest; `--check` and `--selftest` pass. The viewer schema items are still open.
- D1: `ebf1d9b8718` predeclares the kernel-disjoint split E: 305 rows, 145 problems
  (graph/eval/graph-mag2-split.csv, sha256 12fc3ff3…). The protocol is in notes/graph-mag-2.md section 1:
  arms, abstention gate, metrics, bootstrap and success rule. It was committed before any phase-3 price or E
  value was read. The two design problems were disclosed and removed.
- Reviewer codex-review-4 R5: `39c99f66afa` makes E membership fail closed. `e_kernel` checks E's digest,
  schema and counts. Input pins are installed at import. A selftest replays the R5 faults (empty, header-only,
  K12 lines deleted, edited byte, missing file, header-only inputs through an imported build) and all are
  refused. E is unchanged.
- Reviewer R1/R5 noted for scoring:
  - K12 (gfx942 fp8 MT16x64 DU16) is in E. My Stream-K worker is told not to identify on it.
  - The E-minus-K12 peer-disjoint sensitivity (301/144), the rows with a missing solution index, the
    whole-problem sensitivity, and the old LOCO arm's exposure will be reported separately. None replaces E.
- M1 design [D]: phase-2 ID cells only, no E value read. At N>=128 the USO-clamp cost is about 0 when
  A+B+D fits the 64 MiB MALL. A tier-aware camping roofline (rho/m in MALL) cuts LOPO per-problem |log|
  from 0.0202 to 0.0155 (zero: 0.0182). It is a hypothesis until frozen and tested on new cells.
- M3 (Stream-K S/P on MI300X) is running in a parallel worker under the same freeze rules.
- Steering: no ORCHESTRATOR.md at any check (latest 16:19). Reviewer STATUS read at 16:17 (R0-R6).

## Next
- M1: add a MALL-residency node to graph_core. Design new gfx1201 tier-crossing ID cells on non-E incumbents.
  Probe, freeze predictions, time under gpu-lock, then identify.
- M2: under-filled split fill term on non-E kernels. M4: cap-pin measurements. M4 is test-only, because pin
  10555 is an E kernel; a protocol amendment comes before its freeze.
- D0 viewer and schema items. Then assemble p3, freeze its E prices, score E.

## Blockers
- None.

## Last-updated
2026-12-16T16:19:31-08:00

Summary:
- RESEARCH: repin done; E (305 rows/145 problems) and protocol predeclared; E membership now fails closed (review R5).
- M1 design finding [D]: MALL-tier camping cost explains skinny-N clamp costs on ID data; new frozen test cells next.
- M3 Stream-K worker running on MI300X; K12 kept out of identification (it is in E).
- Next: M1 cells (probe, freeze, time), M2 fill cells, M4 cap pins (test-only), D0 viewer schema.
- No phase-3 E score yet; no steering file seen.
