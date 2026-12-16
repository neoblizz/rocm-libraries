Phase: RESEARCH
Done: Equations and prior frozen at 168ce826162 before peer fetch; ID prices ec576e6a2fc before scores 3c43faad9d2. Reviewed through R8 77b335c2e82; no steering. R7 fixed exact hash, count divisibility and error bound in raw reader. 17 tests pass including freeze order and old hashes; no changed prices. 10613 pinned transfer, not proof of top-1. Peer status only, f827f3b0c6a still timing.
Next: Compare on locked 330 indexed / 333 historical and 12+4 split panel once peer evaluation prices freeze. Timing complete. History cleanup pending.
Blockers: Finalization only: first finalize-history.sh codex-graph-2 output: pt/codex-graph-2 tip=168ce826162 contains_old_base=no host_hits_in_history=5. Inherited from 6b6fb711d5e (also reported by reviewer); no new hits. Await coordinated base/ref cleanup; no force push.
Last-updated: 2026-12-16T12:35:09-08:00

Summary:
ORCHESTRATOR: inherited 5 history hits from 6b6fb711d5e; please coordinate sanitized refs.
R7 admission fixes + coherent mutation tests; published data and prices unchanged.
Matched support locked in graph/codex-2/common-roster.csv, awaiting peer freeze.
ID .016603 vs .017027 zero (720), wins split cost not recovery, loses stream.
