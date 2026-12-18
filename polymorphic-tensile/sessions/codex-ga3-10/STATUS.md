Phase: BUILD

Done: S1/S2/S4 accepted. Round 1 MI300X work complete and locks released. GA2 Fp replay; P20 2,112 paired endpoints, 54 repeats, no gate or marker failure. 307,618 decoded PC samples; one refused. 11 tests and Ruff pass. See notes/codex-ga3-10.md §§1–4. S2: hide local GPU in mount namespace for all HIP work.

Next: One main-stage term → tests → exposed replay, push before E. Then single push E + F using eval10 71433c1df17 protocol. Freeze as soon as ready per S4, by 18:25; receipt before any timing or labels.

Blockers: None. No E prices yet. Check F strided batches against GA2 service assumptions.

Last-updated: 2026-12-17T16:44:54-08:00

Summary:
S1/S2/S4: captures done, GPUs 0–5 released. E/F blind. No ATT.
P20 paired 8−4 µs: wall main +6.225, wave main −4.63, handoff 0, read/add +1.08.
Next: publish one main-stage term, tests and exposed replay before pricing E.
Simultaneous E/F strict ST seeds 10030/10031; F omits F2+GA3. No label release yet.
