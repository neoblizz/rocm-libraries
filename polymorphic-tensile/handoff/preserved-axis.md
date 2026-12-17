# Can the incumbent keep its own K rotation?

**Only for a duplicate-axis requirement.** If the caller explicitly
requires strict USO or a particular accumulation order, keep that
contract. Otherwise check the selected solution's **normal OFF** call
first. OFF means no USO override, not necessarily no stagger. No new API,
kernel, packing, workspace or extra production dispatch is needed. The
qualification checks below are additional work; no time saving is claimed.

## When to test OFF

Use the serialized solution's StaggerU, shift, StaggerUMapping and
prefetch depth. Confirm them in the resolved launch, including GSU1.
Compute the device-clamped stagger count from K and DepthU. The number
of distinct starts is the smaller of the driver tile count and that
clamped count (at least one). Never infer the driver from transposition,
or change it by flipping a bit.

| Natural OFF starts | Duplicate outputs predicted to match bitwise |
|---|---|
| One | Rows and columns |
| Multiple, mapping 1 (N tile) | Rows only; columns may differ |
| Multiple, mapping 0 (M tile) | Columns only; rows may differ |

If the requested axis is not covered, keep strict USO1 for both axes.
For columns alone there is also the separate [mode-2 candidate](uso2-start-count.md).
Neither choice promises identical results *across* modes.

**Scope.** MI300X (gfx942) only. D2 FP16/BF16 TT, NT and TN exact keys,
static dense single GEMM, batch = local split = resolved GSU = 1,
natural strides, no bias or zero bias. Both tile counts > 1; M, N, K
≤ 16384, MN ≤ 2²⁴, (M+N)K ≤ 2²⁷, K/1024 exactly representable.
Require the full `tools/detaxis/registry.py:candidate` checks. NN is
excluded: the single active pair showed no difference under either driver.

## Evidence and checks

On 30 bodies in scope, the natural OFF prediction held on **23/23**
active N drivers, **2/2** active M drivers and **5/5** single starts.
USO1 held both axes in all 30. The other axis differed on 18/23 N and
1/2 M. Both natural active M cases were TN BF16; most M evidence comes
from within-body mapping flips, **probes only**. Including those 25
probes, no protected mismatch in 120 correlated checks. Not a guarantee
for unseen inputs. [D7](../notes/codex-detaxis.md#d7-prospective-verdict-the-non-driver-axis-held)
reports the full panel. See `618a3e10325:graph/edits/codex-detaxis-axis.json:arms`
and `a1e5b0495dd:graph/detaxis/axis-raw.json:attempts` (exclude NN).

Before relying on a new case, check the exact key against the release
table and inverse UID map (`tools/detaxis/registry.py:inventory,pool`).
The CPU guard checks consistency, not membership in the release. Bind
the UID, index, text and launch bytes again on device.
Replicate rows of op(A) or columns of op(B) with all other contributions
uniform along that axis. Compare **all** output bits to the first duplicate,
with finite, nonzero, exact-product and two-poison replay controls. Reject
missing results or any protected mismatch. Recheck the strict arm too.
See `tools/detaxis/frame.cpp:main`, `tools/detaxis/axis.py:predict` and
`tools/detaxis/recovery.py:protected`. CPU replay:
`PYTHONPATH=tools:tools/demand python3 -BO -m unittest detaxis.test_recovery`.
[Graph rule](../graph/patterns/graph-core-uso1-preserved-axis.json).
