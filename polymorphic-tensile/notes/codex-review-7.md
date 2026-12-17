# Phase 6 review: do the new costs predict unseen incumbents?

Paths below are relative to `polymorphic-tensile/` unless marked otherwise.
`V` means checked in a committed source, `D` a CPU derivation, `M` a peer's
measurement, and `H` a hypothesis. This review does not authorize acquisition,
fit weights, select kernels, or run on a GPU. The review targets are
`pt/graph-steer-6`, `pt/codex-splitcost` and `pt/codex-usotail` on origin.

## R1. Registration checks before either target publishes a panel

**V.** At 12:01 UTC on December 17, 2026, steering was not published.
`af234618cf2:notes/codex-splitcost.md:C0` requests a BF16 design;
`7b9e7f71550:sessions/codex-usotail/STATUS.md:Done,Next` reserves FP16.
Neither diff from `d611b122582` includes timing or a price. No claim of
leakage. Use the following checks on the registrations.

**1. D — ledger 5 alone misses 27 bodies.** At `d611b122582`, join each
`graph/origami/kstart/{probe,panel}-candidates.json` record to the union of
both tiers in `graph/steer5/exposure-ledger.json:keys`. Zero of 8 probe and
zero of 19 planned panel entries match **even one** of body, symbol, typed
macro or problem. Include the nine without acquisitions and join aliases
from each plan's `kernels`. In `graph/splitx/aliases.json:panels.*.groups`,
all 25 primary and 28 local body hashes already occur in the ledger, but
one primary and three local distinct alias symbol hashes do not. Use the
whole B20 groups, not only the timed members. Resolve aliases in the actual
release; a bare index in a different build is not proof of identity. This
rechecks `notes/codex-review-6.md:R45` and `notes/codex-splitx.md:B20`.

**2. V — separate transfer from shipped assignments.** In C0:7–16, an
incumbent picked on an original Equality key is carried to a *different*
problem formed from its tile. That can test a fixed body's response to
the edit. It does not establish the incumbent for that new problem. Keep
the authenticated source key, actual run key, and exact vs transfer flag
per case. Check exclusions against both, and keep original-key and transfer
claims separate. Freeze which population is primary, weight repeated
problems by kernel for the kernel estimand, and retain missing cases.
This is a scope condition, not a request to pick a different kernel.
