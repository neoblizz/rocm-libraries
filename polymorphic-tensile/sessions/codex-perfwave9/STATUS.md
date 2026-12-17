Phase: BENCH

Done
- Read phase 9 contract, pool practices and prior review. No steering file at setup.
- P0 test contract recorded; found both wave-2 releases, D3 host and stock/native bindings. Pool reachable.
- P1: 778 exact keys, unique and disjoint UID/symbol/text/problem, 76 BF16 TN, 152 FP32 inputs. No steering file.
- Acknowledged steering S1 (12:21), including pool split, historical recovery trigger, clock offset and new-macro cuts. Local queue workers completed.
- P2: 6,288 CPU packets, stock and native forecasts replayed; D2 tranches fixed. SK builds 771 triples; verify separately.
- S1.1 acknowledged before any timings: GA × g, tiles >=304, auto vote, publish per-pair raw residuals. Staged batch and queue builders.
- P3: untimed checks 778/778, 5668/5668 arms passed on 0–3. S1.2/R4 acknowledged: peer release binding, no below-floor proposals or pooling.

Next
- Launch A now (0–6, 7 when released), score and ledger. SK separately. B only after peer publication or 16:00 PST.

Blockers
- Base smoke fails publication drift (graphfix9 assigned); no outcome-dependent changes.

Last-updated: 2026-12-17T12:30:54-08:00

Summary:
S1/D2 acknowledged: A=585 (218 new macros); B=193 (68 new), graph/perfwave9/tranches.json.
B iff int(sha256('pw9-B:'+base62_UID_with_0u)[:8],16)%4 == 0. B untimed until peer freeze or 16:00.
All untimed gates pass. DP ptq freeze 707c7449…; A=3777 physical pairs, B=1269.
Launching timed A now on 0–6. S1.2/R4 ACK; B held and guarded against calibration release.
