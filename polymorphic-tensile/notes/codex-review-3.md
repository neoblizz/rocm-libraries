# Magnitude review: can a held-out price support a decision?

Paths below are relative to `polymorphic-tensile/`. [V] denotes a source or
history check, [R] an independent CPU reduction, [D] an inference and [H]
a hypothesis. No new measurements. Deltas are latency relative to the named
control, positive = slower. The protocol and the admission edge were committed
in `2fa7a4c713e`; this is not a new product or dispatch change.

## Round 1 — December 16, 2026

[V] The first available tip `811511a6c4b` differs from its base only at
`sessions/graph-mag/STATUS.md` (setup). No independent session ref on the
first fetch. No ground to assert freeze, timing or disjointness yet.

[V] `orchestration/finalize-history.sh codex-review-3` returned
`pt/codex-review-3 tip=2fa7a4c713e contains_old_base=no host_hits_in_history=5`.
All five lines are in base commit `6b6fb711d5e`, not a session change.
The per-file counts for `orchestration/specs/{graph-mag,codex-graph-2,codex-review-3}.md`
are 2, 2, 1 (lines 7/25, 8/17, 13). Reproduction without printing names:
use the checker's expression on additions in `git log -p --format= d41ad64c59a..6b6fb711d5e`,
then `6b6fb711d5e..2fa7a4c713e`. The counts are 5 and 0. They indicate
instructions in the base, **not** evidence that compute was used. Removing
text at a later tip would not clean that history.
