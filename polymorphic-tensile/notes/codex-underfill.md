# Can sparse workgroups draw more bandwidth per CU?

Paths below are relative to `polymorphic-tensile/`, except `projects/`
and `shared/`. Base `6cec8bbf141`; T = `tools/underfill/`, G =
`graph/underfill/`. No change to a product kernel or selector.

## F0. Scope request, CPU only

**Request for steering:** reserve MI300X FP16 **NN** plain Equality and
local gfx1201 BF16 **TT** GridBased. No launch requested yet. Use C2's
USO1 GSU1 on an incumbent authenticated at its shipped source key; vary
the problem, not the algorithm. On a passing probe only, compare the
same incumbent to its assigned GSU2/4 edit, not to a new selection. This
is a transfer experiment, not the library's pick at the new sizes.
**Assumption:** C11 F/R/W transfer from BF16 TN/NN to FP16 NN (same
element widths and dense FP32 workspace, different type) and from TN
to TT locally. Do not refit them. Separate architectures and conclusions.

**Verified starting point.** `notes/claude-steer-6.md:T16.3–5`,
`notes/codex-splitcost.md:C21` and review-8 R1 #2: the old 1.380 and
1.308 quotients imply an expensive unsplit base *relative* to the split,
not an identified absolute error in either arm. Review-8 R3 #5: distinguish
resident slots from CUs. In `371a329f7b6:shared/origami/src/origami/`,
`gemm_extensions.cpp:schedule` sets active CUs separately from
`resident_workers`; `gemm.cpp:memory_latency_impl` scales both L2 load
and bandwidth by active CUs. Extra per-CU service is a hypothesis. Check
actual roof activity and sensitivity before timing. A flat curve cannot
identify a cap. No improvement out of fold means stop, not a second fit.

**Build.** `bash tools/underfill/device.sh "$HOME/pt-data/codex-underfill/device" "$HOME/pt-data/codex-splitcost/build-gfx942"`
uses the C1 generator, unchanged hipBLASLt tree (`git diff d611b122582
6cec8bbf141 -- projects/hipblaslt`), a single unmodified NN logic file
and no device. Reuse C3 host libraries and the complete local release.
No assembly change to A/B: check actual ELF text, mapping and invocation
instead. Harness database unset; pattern check skipped. Admission must
check the full historical union, including refusals, aliases and source
as well as run keys (review-8 R1–2 #1), and ledger 7 at `22a3ab2d44c`.
