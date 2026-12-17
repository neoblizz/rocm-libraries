Phase: DONE
Done: All four tooling tasks pushed. Verified both publication snapshots, resolved auto splits and checked worker refusals. Time-weighted per-GPU idle and tranche wall time verified on synthetic data. Notes and graph record at f824c699347.
Next: Integrate the merge-ready tip. Use unlocked CPU smoke per S1.1; no lock embedded in ptgate.
Blockers: None. No live telemetry or performance measurements claimed.
Last-updated: 2026-12-17T12:34:08-08:00

Steering acknowledged: base 17645748406 from the first commit; fetch/merge confirmed current and the extra decisions.md line was dropped. R1–3: separate historical pins, isolated imports, resolved trigger endpoints and Stream-K accumulation. S1/S1.1: weighted time windows; lock released after the successful run and no subsequent locked smoke.
finalize-history.sh: pt/codex-tool-graphfix9 tip=f824c699347 contains_old_base=no host_hits_in_history=0

Summary:
MERGE-READY tip: 3da32409cae32ff47cdf070d99f7a481f94bc782 (pushed, tasks 1–4).
ptgate smoke: exit 0, 124 s, 2 lines, 27 suites, 650 tests passed. Viewer pins 34/34.
Exposed wave-1 replay: 1,046 of 1,458 admitted; zero protected failures. No new GPU timing.
History clean; read notes/codex-tool-graphfix9.md for prerequisites and scope.
