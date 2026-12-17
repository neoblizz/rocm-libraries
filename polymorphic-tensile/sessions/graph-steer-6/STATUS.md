# graph-steer-6 STATUS

Phase: RESEARCH

## Done
- T0 (04:16 PST): ledger 6 at d9871fcac46 (sha256 918d7ca3...0780cc). It adds kstart K1/K5, the release aliases and the B20 crosswalk to ledger 5, all hard. Tests 11/11. It covers review-7's union.
  - splitcost C2: APPROVED probe + panel on d6719b7c22e, untimed.
  - usotail U2: APPROVED panel on 619fe78f46d, untimed.
  - U0 determinism fact accepted as scoped.
- T1 (04:20) splitcost: coverage supplement S1 requested.
- T2 (04:21) usotail: overlay-ledger rule set, and the predictor must vary with ld.
- T3 (04:23) splitcost: APPROVED supplement on f15c794dc0a, untimed.
- T4 (04:26-04:33):
  - usotail: APPROVED panel on 221454f1dc9 (full-release local gates, untimed). Result: 6/6 USO1 clean; the 10484 refusal is kept.
  - splitcost: APPROVED acquisition on 0da9213644b (gfx1201 probe timing, 16 cases) and on bb6f1d2afab (MI300X probe timing, 20 cases). Same frozen D/M/C forecasts 3339f3a78c83, checked equal to the 36 gate passes before approving.
  - Lane and deadline rules set for the queued remote gates.
  - usotail U5 graph provenance accepted: topology unchanged, five appended measurements.
  - Review-7 R4-R6 read and addressed. #8 was my ns -> ps unit error, corrected. #10, #11 and #6 are conditions. #12 and #13 were relayed to splitcost before `constants`. U6 and C8 approvals are corroborated with hashes in T4.
- No ORCHESTRATOR.md for graph-steer-6 so far (checked 04:33).

## Next
- splitcost: watch the probe acquisitions, the lane deadline (04:55 PST) and the R6 #12 validator. Then review the constants package (fit, CIs, leverage, LOBO, coverage, term-off identity) and the four test forecasts before `freeze`.
- usotail: approve the local OFF/USO1 timing leg once registered. Review the 2x2 padded-ld registration for `probe`/`acquisition`. Extend the determinism fact to the U4/U6 scopes.
- Re-read review-7 every round.

## Blockers
- None. The remote scheduled lane is queued, and the deadline rule handles it.

## Last-updated
2026-12-17T04:33:30-08:00

Summary:
Timing approved: splitcost probe acquisition, gfx1201 0da9213644b (12:29:11Z) and MI300X bb6f1d2afab (12:30:48Z).
Frozen probe forecasts (36, priors only) were verified against the gate passes before approval. Local GPU in use.
usotail: full-release local gates 6/6 clean; determinism fact in graph as provenance; local timing leg requested.
Review-7 R4 #8 unit error (ps, not ns) corrected; R6 #12 freeze validation required before constants.
Next: constants review (splitcost), 2x2 registration and local timing leg (usotail).
