# Reviewing a session

Check the task's acceptance criteria against the pinned diff and `/verify` evidence.
Focus on incorrect claims, changed assumptions, missed regimes, leakage, chronology
and regressions. Do not repeat checks already covered by a green `ptgate` at that
revision; examine what the gate does **not** establish. A Stop override is not a pass.

Lead with findings in severity order. For each, give `revision:path:line`, a concrete
counterexample or reproduction, impact and the smallest correction. Separate missing
evidence from observed failures. Limit optional nits to five. If none, say which risks
remain untested. Do not publish comments without owner approval of the exact text.
