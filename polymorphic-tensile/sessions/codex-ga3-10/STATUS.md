Phase: BUILD

Done: S1/S2/S4/S5 accepted. Round 1 MI300X work complete and locks released. GA2 Fp replay; P20 2,112 paired endpoints, 54 repeats, no gate or marker failure. 307,618 decoded PC samples; one refused. 11 tests and Ruff pass. §5 fixes one refill weight before P20 replay. S2: hide local GPU in mount namespace for HIP work.

Next: Implement M → tests → exposed replay, push before pricing. Then single push E + F via 71433c1df17. Freeze as soon as ready per S4, by 18:25; receipt before any timing or labels.

Blockers: None. No E/F prices. Outside R17 support F retains native reduction at each clock, no exclusions. See §5.

Last-updated: 2026-12-17T16:53:46-08:00

Summary:
S5: M = 3.716 µs per extra resident refill; election growth absent. E/F unpriced.
eval10: E stock/ext/F0/Fp/F1/F2/F2+GA3/zero; F stock/ext/F0/Fp/F1/F2/F2+M/zero.
F2+M secondary only. F primary F2−F0; native post on 50 unsupported R17 cases.
Next: push tests and exposed replay, then E/F freeze together (10030/10031).
