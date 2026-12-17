Phase: BENCH

Done
- Read phase 9 contract, pool practices and prior review. No steering file at setup.
- P0 test contract recorded; found both wave-2 releases, D3 host and stock/native bindings. Pool reachable.
- P1: 778 exact keys, unique and disjoint UID/symbol/text/problem, 76 BF16 TN, 152 FP32 inputs. No steering file.
- Acknowledged steering S1 (12:21), including pool split, historical recovery trigger, clock offset and new-macro cuts. Local queue workers completed.
- P2: 6,288 CPU packets, stock and native forecasts replayed; D2 tranches fixed. SK builds 771 triples; verify separately.
- S1.1 acknowledged before any timings: GA × g, tiles >=304, auto vote, publish per-pair raw residuals. Staged batch and queue builders.
- P3: untimed checks 778/778, 5668/5668 arms passed on 0–3. S1.2/R4 acknowledged: peer release binding, no below-floor proposals or pooling.
- A started after 079c535fa8f on 0–6. S1.3: B forecast c50bc78913c independently verified at 12:31:52 PST (193/193).
- P4 A and B measured: 5046 distinct pairs, no refusals. Ledger, raw slots, per-pair r and scores available. 0–6 released.
- Steering 12:34 smoke ACK: merging graphfix9 3da32409cae, including serialized libsample guards. DP used the earlier immutable ptq/ptpool pins.

Next
- SK control/body and live binding, price, separate freeze, gate/timing on all eight when released. Validate tooling and smoke.

Blockers
- None. Rerunning smoke after publication fix.

Last-updated: 2026-12-17T12:35:58-08:00

Summary:
DP BOTH READY: graph/perfwave9/dp-{A,B}-pairs.jsonl (r, ext cycles, workspace, g); dp-both-score.json, dp-both-strata.tsv.
778 (new 286) GSU 761/774 (280/284), rho .787 (.836), error .197 vs .618 (.204 vs .628). Sign ties auto overall.
SU0 3/111 (new 0/12), USO2 3/101 (0/11); zero not beaten; WGM rescues 0/553 (0/203).
S1.3 ACK; first results 12:34. 0–6 released. Now SK CPU identity and pricing before separate gates/freeze.
