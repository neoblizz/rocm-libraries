# Does pricing split service help on unseen incumbent kernels?

## C0. Scope request, CPU only

**Steering request.** Reserve BF16 only. Keep the B1 `USO1, GSU1` →
`USO1, GSU g, MultipleBuffer` edit, FP32 accumulation, beta zero, no
epilogue. The old small Equality frame appears exhausted for **long-K
underfill** after the new exclusions. I propose to test transfer to
controlled regimes of unexposed *shipped incumbents*, not pretend those
are new Equality picks. Authenticate a solution on its original shipped
key, hold it fixed and form problem shapes from its own tile, CU occupancy
and DepthU. One assigned split per test shape; no ranking, K search or
substitution. Keep eligible original-key tests separate. Include the
plain BF16 NN family as well as TN on MI300X to increase the body count.
Use BF16 TN on gfx1201. I'll publish the census, exact separation and
whole-body reservations before acquisition; no device approval requested
at this checkpoint.

**Verified starting point.** From `d611b122582`, CPU builds via
`tools/graph_origami/build.sh` with `e10dc962140` (stock) and `371a329f7b6`
(B's ext) pass `tools/splitx/replay.py:replay` (16/16, encoded SHA-256
`97042710d2df8ef1d10830b15780898c993872478e7e4885cdd3f1e49b9003f5`).
The model at `371a329f7b6:shared/origami/src/origami/gemm_extensions.cpp:estimate_with_mechanisms`
already includes `compute_parallel_reduction_latency` from the same
directory's `gemm.cpp`. Adding a second complete conversion cost would
double count. Plan: isolate incremental service with the **real** launch
words, then replace the existing charge or add only the residual. No
constant from evaluation labels. CPU assembly A/B isn't applicable to a
runtime word and extra helper dispatch on the same main text. Check text,
arguments and dispatch path instead. Pattern check skipped: no database.

## C1. Which kernels remain? [CPU, no timing]

**No long-K underfilled source key on MI300X** in this frame, even
before size caps. `graph/splitcost/inventory.json:panels` records the
full unmeasured pool, not a list of selected or exposed kernels. The
counts are for this release and these predicates only.

| device and scoped match | table keys | solution records | static schedule compatible | eligible UIDs / distinct texts | original keys after exclusions | long-K under before caps | under / near / full after caps |
|---|---:|---:|---:|---:|---:|---:|---:|
| gfx942 BF16 Equality NN+TN | 100+230 | 79+175 | 35+105 | 33 / 30 | 56 | 0 | 2 / 1 / 0 |
| gfx1201 BF16 GridBased TN | 9699 | 778 | 743 | 110 / 60 | 1041 | 2 | 0 / 1 / 21 |

`tools/splitcost/inventory.py:compatible,census,shipped` requires
runtime-editable GSU1, GA2, known non-auto WGM, no coalesced or
round-robin split, a single-batch source key and release identity.
T = ceil(M/MT0) ceil(N/MT1); S = (304 CUs or 32 WGPs) × serialized
CUOccupancy. Under = 2T < S, near = S/2 ≤ T < S, full = T ≥ S;
long K ≥ 6144. Count g=4 for under, else g=2. Caps: B1 shape caps
and K ≥ g DU, `4gMN ≤ 128 MiB`, `4gT MT0 MT1 ≤ 256 MiB` (B4). The
two local long keys fail at least one cap. No estimate or performance
measurement enters this inventory.

**R1 #1–2.** `inventory.py:history,guard,historical_text` checks both
tiers of ledger 5, the expanded release audit (`tools/kstart/registry.py:audit`),
the entire K1/K5 and A6 frames and every B20 group. Count unknowns as
exposed, not fresh. Normalize `BBS` macros to `bf16`. Resolve **348**
local historical indices in the release (`tools/codex_review_r2pins.py:metadata`);
for **133** BF16 records block the typed macro, UID, symbol and text,
including CU32 custom ELF functions with explicit sizes. Cross-release
gfx942 indices aren't portable; match numeric UID, symbol, body, macro
and problem, including aliases of each candidate body. Record the two
keys separately for any transfer. Exclusions do not address unpublished
runs or every possible recompilation. No cross-arch pooling.

Reproduction from the repo root. The private build directory initially
also held B1 images; ship only newly built BF16 tables, metadata, helper
and linked libraries named and hashed in `inventory.json:panels`. No
old FP16 table is an input. Use a fresh build directory on replay.

```sh
root=$HOME/pt-data/codex-splitcost
src=projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic
mkdir -p "$root/src"
git archive d611b122582 cmake projects/hipblas-common projects/hipblaslt \
  shared/{ctest,mxdatagenerator,origami,stinkytofu} ":!$src" | tar -xf - -C "$root/src"
git archive d611b122582 "$src"/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_{Alik,Ailk}_Bljk_BBS_BH_UserArgs.yaml | tar -xf - -C "$root/src"
cd polymorphic-tensile
HIP_VISIBLE_DEVICES=-1 ROCISA_BACKEND=rocisa OPENBLAS_NUM_THREADS=1 \
  bash bench/remote/fe2_build.sh "$root" gfx942 aquavanjaram/gfx942/Equality 6
PYTHONPATH=tools python3 -B -m splitcost.inventory
```

The last command checks against the registered images, not a promise
of bit-identical rebuilds. The local build is B1's release. The audit
consumes the hash-pinned private `keys.json` from the K1 CPU crosswalk
and needs those library inputs, not any timing data.
