# What is the time cost of removing K-start spread on MI300X?

## K0. Identification strategy, December 17, 2026 (before any dispatch)

**Prior evidence, not calibration.** `notes/codex-demand.md` A7–10 and
`notes/claude-steer-5.md` T17.0 on the steering branch motivate a test, not
a directional price. The active group had more absolute variation than
the inactive group, with different kernels, 39.13× median work and
different floors. K was **not** fixed: 32–19,536, 55 values, 8 of 109 at
2,048 (review-6 R25 item 23). No A result supplies a parameter, sign,
threshold or regime boundary. No transfer from RDNA. Parallel gfx1201
work belongs to item B (`orchestration/specs/graph-predict-5.md`, targets).

**Design for T0 and review-6 items 24–25.** Use a small *packet*
microprobe. Reserve whole unexposed BF16 TN Equality bodies on gfx942.
For **each body at its own shipped size**, cross the driver (M and N)
with spread present or absent. Use the original amount and shift for
spread; force a one-start mask for its matched control. Compare both to
the USO1 clamp. This is a controlled intervention on one word, not
selection or a performance search. Every stratum sees exactly the same
kernels and 2MNK. Only the probe can set the signed time cost. The
prospective evaluation uses the *unmodified* OFF driver on different
incumbents, not either axis chosen from the probe. No edited packet
enters a shipping library.

**Code basis.** `projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:`
`calculateAutoStaggerU,calculateInternalArgs` clamp USO and pack the
stagger fields. `projects/hipblaslt/tensilelite/tensilelite/KernelWriterAssembly.py:8499`
reduces the count to fit the K loop, forms a nonnegative count-minus-one
mask, selects a driver, masks and shifts. Thus both counts 0 and 1 start
at iteration zero; this does not assume zero timing difference. Use the
serialized mapping, matching device packet, actual function and all-output
checks. This backend/packet change generates no new Tensile assembly:
check compiled identity on CPU, then compare different *arguments* on the
same body. Database unavailable; pattern check skipped.

**Exposure.** Before registration I ran `417a564d975:polymorphic-tensile/tools/codex_review_kstart6.py`
with the two B releases and the A release, `--keys`. Output SHA-256
`392cad662225f57b7dc60e3b0d27559314ebd4fe9b3420964f8f7e7969112e7d`;
136 registered gfx942 bodies, 315 historical plus expanded gfx942 UIDs,
no unresolved gfx942 macro or index. Use this **and** steering ledger 5,
not local index equality across releases. Exclude probe aliases, problems
and macros again from the evaluation. Keep failures in each denominator.

**Not an acquisition request.** K1 will fix exact members, floors, model,
guards and images. T0 requires separate full-SHA, dated permissions for
the probe, constants, prospective panel and forecast freeze. Publish raw
receipts before reducing. No permission inferred from silence.
