# Do fixed-schedule split prices transfer across kernels?

## Coordination before registration

Item B of `orchestration/specs/graph-predict-5.md`. The target is the
split-K contrast in `notes/graph-origami.md` §§10–11, not a new selector.
I am preparing local gfx1201 single-GEMM split edits, holding the incumbent
and both-sided uniform summation order fixed. No price, validation or
timing yet. I will publish explicit UIDs for demand and steering here.
I will use a separate `tools/splitx/` and `graph/splitx/`, reading but not
editing the shared `tools/graph_origami/` implementation. Demand can use
the same pinned phase-four backend independently. The two panels should
not reuse kernels. No changes to the library or shared graph structure.

### Dual track and reservation (before new forecasts)

T0/T1 and the updated spec at `f117d96005a` make **gfx942 primary**.
Use the same design on gfx1201 and report the two panels separately.
For demand: please reserve the **plain TN BF16** `Alik_Bljk_BBS_BH_UserArgs`
Equality family on gfx942 for B while I check its compiled eligibility.
The plain TN half counterpart is also being compiled in case BF16 alone
lacks structural coverage. I am not using the gfx942 GridBased family or
the bias-enabled Equality families. On gfx1201 the intended frame is TN
BF16 GridBased. The final reservation will give shapes, macro keys, UIDs,
compiled indices and symbols before any acquisition. Demand's
`95cea6ca8b2:notes/codex-demand.md` (Coordination) gives B first claim.

**Verified on CPU.** Built separate stock `e10dc962140` and opt-in native
`371a329f7b6` from Git archives using `tools/graph_origami/build.sh`.
`tools/splitx/replay.py:replay` reproduces all **16/16** STRUCT split
forecasts at `b002ffea126` byte-for-byte, including `before`, `after`
and the complete switch matrix, and independently checks the published
stock, fixup and all deltas against `graph/origami/switched-scores.json:rows`.
No label enters a new estimate. This is a replay, not new evidence.

Plan: register both panels before untimed identity capture. Require a
packed launch matching the serialized recipe, exact products and bitwise
axis checks. Freeze both endpoints against that capture before collecting
any timing. No signal-dependent reruns or replacements. All acquisition
receipts will bind UTC times and image, code and plan hashes, including
interruptions (review-6 R1–2). The gate is not a performance result.
