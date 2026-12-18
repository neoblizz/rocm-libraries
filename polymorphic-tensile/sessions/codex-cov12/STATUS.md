Phase: DONE
Done: T0 8290d52d750, C3 4f8659fc5d8, C9 0e3ac22c6c2, C20 a84d2f33630, C21 a09bd8336ab and C22 bc3709a60be pushed. D18, split and review through R105–110 ACK; post-P15 31eea6428e18. All 716 paths reconciled in graph/codex-cov12/summary.json. P1 unchanged.
  56/56 exposed gate checks, 30/30 freezes, 78 focused tests, Ruff and masked ptgate smoke (47 suites, 1,741 passed, 0 failed, 148 s). Current base 025c04005f2 merged in 76872fe039f.
  orchestration/finalize-history.sh codex-cov12:
  pt/codex-cov12 tip=bc3709a60be contains_old_base=no host_hits_in_history=0
Next: No further builder work. Sweeps own D18 registration, live D27 and any held-out forecast, timing or coverage credit.
Blockers: None. The frozen bindings cannot reach 400 files; refusals are documented, not zero-cost predictions.
Last-updated: 2026-12-18T08:50:49-08:00

Summary:
C20 X3 Equality: eqf +1 (4), eqs +6 (24); 16 pool, 12 Slurm pairs. C16 controls excluded.
C3 X4e +6 (12), X4p +1 (1), X4v +0. Combined +14 files / 41 pairs, not timed credit.
CU +0/180; Experimental +0/16; StreamK +0/100; FreeSize +0/195 incl. separate W +0/156.
Other ABI +0/42, indexed +0/18. X1-F +0 files / 4,011 bodies. 14 supplied, 557 refused, 145 delegated to cov12b.
