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
