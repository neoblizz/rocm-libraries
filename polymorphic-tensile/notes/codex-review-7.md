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

## R2. Body exclusions, inherited gates and two identity hazards

**1, D.** `tools/codex_review_exposure7.py:prior` reconstructs the union
using only committed blobs at `d611b122582`. With `--keys` the SHA-256 is
`a080e71f2832de9422debdf31676059114345fc1b06245fbbe4cde08d3258627`.
Ledger → union: 164 → 191 texts, 482 → 532 UIDs, 891 → 923 symbols,
317 → 336 typed macros and 1489 → 1516 shape keys. The 604 index keys
include the architecture **and inverse-table digest**. This is a minimum
screen, not an ELF audit of every historical alias. Include a full release
crosswalk before using the screen for admission. U1:66–69 and C1:54–64
acknowledge this. Registration checks still pending.

**2–3, D.** `tools/codex_review_exposure7.py --inventory 5f3b351c2e4`
matches all retained `graph/splitcost/inventory.json:panels.*.kernels.*.anchors`
to the actual shipped source assignment, UID, tile, DepthU, GSU1,
MultipleBuffer and StreamK=0. No overlap with R2's minimum screen on
body, alias-inclusive identity, typed macro or problem. **Not** a test
of tile novelty: 4/22 primary and 21/21 local untyped tiles recur.
Under `tools/splitcost/inventory.py:shipped`, max K underfilled is only
1728 on the 30 remaining MI300X texts. The two local long cases are M=1
and fail the caps. The 2/1/0 and 0/1/21 post-cap counts in C1 reproduce.
No claim about candidates outside this inventory or live dispatch.

**3.** The 56 original MI300X entries are **55** shape keys. At
M=1024, N=5905, K=11715, batch=1, NN index 54 and TN index 211 have
different UIDs and tiles (`inventory.json:panels.gfx942.kernels`, UIDs
`0uR2vpfNDEZ9` and `0uR2vphvYzqz`). Not double counting by C1, which
reports matched entries. Keep layout in source binding and prevent
cross-cohort shape reuse even under a different layout. The 1041 local
keys are distinct. No actual probe or evaluation panel yet.

**4. V/D — U0 verified, not a performance claim.** At `79e93056bab`,
`tools/usotail/test_facts.py:FactTests` passes 3/3 using archived modules
and the committed graph edit (`a85dff64fdfa…`). Replayed the underlying
checks on the research base as well. Raw files match their historical
gate commits. `tools/codex_review_demand6.py:gates` gives 25 row and 59
column OFF failures in 91 active of 111; `tools/codex_review_kprobe6.py:probe`
gives 3 and 1 in 8, `tools/codex_review_kpanel6.py:gates,bitwise` gives 2
and 1 in 10 of 19. All admitted USO1 duplicate-axis checks pass. The
nine missing K cases are not passes. `tools/codex_review_split6.py:staged,scheduled,confirm_packets,products`
on `graph/splitx/primary/gate.json:passed` gives 17+4 gfx942 and 27+6
gfx1201 cases at g=2,4 with USO1 in both arms. That's 21 and 29 distinct
UIDs but **21 and 26 texts**; not independent replications. Minimum M,N
over each group: A 10,16; K probe 462,640; K panel 462,384; B primary
96,16; B local 32,32. No vacuous singleton axes. No equality claim
across modes or split orders.

**5. V — auto-GSU must resolve, not be forced.** U1:52–72 proposes
gfx942 FP16 TT, changing B layout from the two tails. In the two U1
files `aquavanjaram_Cijk_Alik_{Bljk,Bjlk}_HHS_BH_Bias_HAS_SAV_UserArgs.yaml:Solutions`
under the stated GridBased directory, all 889 TN overrides have SU=0,
all 1092 TT have SU=16, and **all** have `GlobalSplitU=-1`. The code in
repo-root `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:calculateAutoGSU`
uses the workgroup count and K/DepthU, with further caps. Require the
actual default pick to emit g=1 in the OFF packet and the same low word,
grid and non-stagger payload under USO1; not a g=1 override. The two
exposed `graph/origami/demand/panel.json:rows` named in U1 both have
eight starts but stride shifts **0 and 1**. Matching K/DU alone does not
reproduce placement. Record placement, not just the number of starts.

**V.** `43281a42771:sessions/graph-steer-6/STATUS.md:Next` has no
approval. Nothing in R2 authorizes any probe, gate or timing.
