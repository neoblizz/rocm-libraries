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

## F1. Reserve the cohorts before pricing [CPU, no launches]

**Coordination request (review-8 R4):** please exclude G/CANDIDATES-*.json
and the corresponding G/plan.json:panels.*.kernels.*.aliases from D2.
No grant requested until the model, forecast and protocol are registered.
T1/T2 accepted. `PYTHONPATH=tools python3 -B -m underfill.register`
replays F0's actual images, ledger and selection. G/plan.json SHA-256
`9183cf421ba7941ab1e7960c03a615d7584e41a7505e138f882aa97ddd0f4793`.

**Verified.** `T/inventory.py:release,exclusions,exposed` uses
`tools/usotail/registry.py:object_table` to join every key through the
serialized pick and UID inverse to the actual symbol, ABI and ELF text.
Zero StaggerU normalizes mapping to zero (49 NN records; `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:5534–5536`).
C2 compatibility filter: `tools/splitcost/inventory.py:compatible`.
Reject either ledger tier (no reservations), including any alias, local
index and typed macro, and the mapping-qualified historical indices from
review-8 `fc76670b8be:tools/codex_review_exposure8.py --keys`. Ledger 7
is a **superset** of that audit, e.g. 413 vs 288 bodies due to the new
soft tier. The `admit` calls in `T/register.py` screen both anchor and
run tuples; the info hits are untyped tiles only. Recheck complete peer
rosters when published. Not evidence about any unpublished runs.

| G/inventory.json + G/plan.json | logic keys | records / texts | fresh texts | probe / panel UIDs | admit tuples | hard / soft / info |
|---|---:|---:|---:|---:|---:|---:|
| gfx942 NN FP16 | 110 | 87 / 76 | 18 | 6 / 12 | 138 | 0 / 0 / 62 |
| gfx1201 TT BF16 | 7,000 | 369 / 330 | 38 | 6 / 6 | 114 | 0 / 0 / 23 |

**Design.** `T/register.py:PROBES,GRIDS,series,panel,activity`. Fixed
probe indices span multiple shapes with S=C (304 or 64), avoiding any
multiple-step reference artifact. Two long K series per body, starting
at 8192 and 12288; advance the **whole series** by 256 on a problem
collision. Seven levels, last T=S=C. No probe split. Disjoint evaluation
by body, typed macro, alias, index, symbol, UID, source and run key.
One representative per remaining main text (local: per macro), ordered
by hash. `tools/splitcost/register.py:transfer` assigns one edit per
shape in C2's long4, bridge2, near2 regimes. Preserve the whole panel
regardless of price, publish refusals, never replace. `rows[].activity`
lists before, then after: slots using units × occupancy vs active CUs,
and the separate multi-step-within-residency flag (`gemm_extensions.cpp:trace_panels,schedule`).
Report the flagged stratum separately. Even a successful panel does not
establish a general law for all active-CU edits (review-8 R4 #9).
