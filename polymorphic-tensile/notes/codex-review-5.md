# Can a graph predict a recovery without seeing the answer?

Review of `pt/graph-reuse` and `pt/codex-handoff`. Numbers continue
`notes/codex-review-4.md:R68–69`. Paths relative to `polymorphic-tensile/`
unless they start with `projects/`; `T/` = `projects/hipblaslt/tensilelite/`.
**V** repository fact, **R** independent CPU check of committed data,
**D** inference, **P** predeclared check, **H** hypothesis. A negative
result is acceptable. This is a review, not a product patch or a merge gate.

## Review contract [P] — 2026-12-16

Base `db6dd744142`, including `orchestration/specs/{graph-reuse,codex-handoff,codex-review-5}.md`
and `notes/decisions.md`. Initial graph publication `584fc066983` is status
only. No handoff audit branch yet. The prior verdict is **guarded check on
the same incumbent only**, not automatic enablement. No reviewer timing,
GPU work, parameter search, substitution or refit.

* Trace the graph edit, regimes, ID list including rejected attempts, priors,
  fit, forecasts and scorer by Git ancestry and exact blobs. Verify identity
  and source pins on the shared branch. Existing outcomes remain retrospective
  even with a new freeze; distinguish seeing a result from fitting on it.
  Check disjointness against E by both declared kernel keys, physical
  problem and where available library-specific UID/index. Keep unknowns
  separate. Check that M4 is a test, not a source of constants.
* Check positive controls and corrupt copies in scratch storage. Missing or
  mismatched identity, path, invalid validation, partial repetitions,
  duplicate, malformed and nonfinite records must not be admitted. Require
  bitwise evidence on the promised axis at that launch. Keep direct pairs
  separate from ratios over different passes, different libraries, A/A
  variation, and derived estimates. Apply `projects/hipblaslt/harness/PROFILING.md`
  to the evidence, not to this CPU-only review.
* Replay the registered rank, signs, coverage, gates, magnitude errors and
  confidence intervals (CIs). Independent control: ratio = edited/reference
  latency, positive delta = slower. Compare median absolute natural-log
  error against predicting ratio one; take the median within physical
  problem first, then across problems. For model minus zero, resample whole
  paired problems with replacement, sorted keys, NumPy default_rng(5105),
  10,000 draws, linear 2.5/97.5 percentiles. Also inspect family, anchor,
  abstention and activated-only slices, ties and concentration on individual
  kernels. A constant has undefined Spearman correlation. No control can
  replace a failed primary. Success needs the stated M4 signs **and** the
  registered error interval below zero; accuracy is not performance parity.
* For recovery, distinguish a structural proposal from matching a table.
  Check a held-out pattern, its adapters, aliases, labels, evidence and
  derived answer fields are not inputs. Count matching **action and
  parameters**, requirements met, rank, ties, price and misses. Check
  native and catalogue inventories, controls and viewer against both tips.
* For patches, compare each commit with the exact product prerequisite,
  test behavior and guard boundaries, not just final paths. Check source
  equivalence to evaluated code, build/test instructions, costs, noise,
  non-goals and confidentiality including messages. Local checks cannot
  establish shared CI or undisclosed activity. Use the component testing
  expectations (`projects/hipblaslt/TESTING.md:1187`, `T/TESTING.md:535`).

## R70 — handoff: clean bases, not just clean last commits [IMPORTANT, open]

**V/R.** The four initial series all add `handoff/*.md` on research
parents (also see `db6dd744142:handoff/{col-band-cap,col-transpose,uso2-start-count,feature-enable-p3-cell38-dtv-swizzle}.md`
opening sections). Product-only patches from `git diff <parent> <tip> -- projects/hipblaslt`
checked via `git read-tree <target>` and `git apply --cached --check` with
a temporary index. Historical tip names here are observations **before**
the requested branch cleanup, not data pins.

| pt/handoff- suffix | initial tip / parent | applies to product `9adc6cf7502` | applies on USO2 + reset `6cc68261afc` |
|---|---|---|---|
| cell38-dtv-swizzle | 387f4c285c2 / 2ee83fea517 | yes | yes |
| uso2-start-count | 423a131c1c6 / 2ee83fea517 | no | yes |
| col-band-cap | 6a55be3ebd7 / 565a7044fb6 | no | yes |
| col-transpose | d0e4e4e1ab5 / 5c170e12a33 | **text only** | yes |

**D.** Textual application is insufficient. Transpose calls
`T/src/ContractionSolution.cpp:useShortColumnStagger` →
`uniformSummationOrderColumnsOnly()`. `9adc6cf7502:T/include/Tensile/ContractionProblem.hpp:189`
rejects 2 and lacks that method; `6cc68261afc` there accepts it and
defines the method at line 209. Its intended *control* includes E1g,
not just a header change (`handoff/col-transpose.md:3`). Keep cell38
independent. Declare the clean USO2 and reset dependencies and the
alternative cap vs start-count order. Keep notes off product branches,
verify each series including prerequisites, name runnable tests, and
update consumers of any replaced tips without relying on unreachable
hashes. This is a baseline correction, not a claim about work in progress.

## R71 — graph: leave out the answer, not one filename [IMPORTANT, open]

**V.** `db6dd744142:graph/schema-v2.md:309,382` distinguishes native
patterns and catalogue records. Of 15 files under `graph/patterns/`,
ten use `polymorphic-tensile/graph-v2-pattern/1`. The native
`graph-core-{col-band-cap,uso2-keep-start-count,streamk-ws}.json` have
counterparts `col-band-cap.json`, `uso2-keep-start-count.json`,
`feature-enable-p3-ws-enable.json`. The start-count catalogue ID is
not its filename. `notes/graph-core.md:9` also documents two different
rules producing the **same word** on overlapping inputs. Transpose and
cell38 start as catalogue-only. `graph/schema-v2.md:360` distinguishes
removing StaggerU from adding USO1.

**P.** Freeze the inventory and truth keys separately from candidate
generation. Hold out all representations of an answer or demonstrate
the proposer cannot read any of them. Include a no-pattern/poison
control, count every record including unpriced correctness cases and
forbidden baselines as explicit dispositions, and reconcile any adapters
added concurrently. Distinguish recovery of a known edit primitive from
discovery of a new rule. No double credit for equivalent settings or
partial hits on a node name. Preserve the trigger, the cost and the axis.

## R72 — handoff: distinguish tested default words from the cap predicate [IMPORTANT, open]

**V/D.** `de3ada37302:sessions/codex-handoff/STATUS.md:Next` has the
right dependency plan for R70. One scope trap before declaring coverage.
Start at the positive case in the original cap's
`T/tests/ContractionSolutionCoverage_test.cpp:1618,1670`, on which the
packed value is `0x02020001`. Change only
`problem.setParams().setGSUC(true)` or `setGSUWGMRR(true)` (public host
parameter setters `T/include/Tensile/ContractionProblem.hpp:64,74`).
`T/src/ContractionSolution.cpp:useTwoTileColumnBand` (original cap lines
1612–1657) does not inspect either bit. It still selects two. Version 3
packs these flags at bits 15 and 14 (`calculateInternalArgs:2112,2134`),
giving `0x02028001` or `0x02024001` by substitution. Also, the predicate
checks the second strides of A/B/D, not first strides or C. Contrast
transpose's `useShortColumnStagger`. This is a host-level counterexample
to *default-only filtering*, **not** evidence of an exposed frontend
path, a bitwise failure or a latency difference at GSU 1.

**Correction.** Do not infer that everything outside the measured packet
falls back. Either tighten and test the guard or explicitly accept this
limit in the handoff and graph. Record what is not checked. No change to
the three measured cases, no recommendation to broaden eligibility.

## R73 — handoff and reviewer: preserve evidence through branch replacement [IMPORTANT, open]

**R.** `tools/codex_review_series5.py --original` checks the original
R70 object IDs and all four handoff note hashes. Each note has a
byte-identical, reachable copy at `db6dd744142:handoff/`. Initial net
product changes vs the fork (including prerequisites): swizzle 27 paths,
cap 24, E1g 24, transpose 29. Zero differences vs the expected blobs,
including inherited changes. No marker hits in 5/3/9/4 new blobs or
messages and paths respectively (`tools/codex_review_pub4.py:history`).
The ordinary strict command correctly rejects the original product
histories for non-product files. `--original` is a historical diagnostic
only. The strict command does **not** need the old tips.

**V/D.** Replacing the refs will invalidate some former checks by design:
`tools/codex_review_struct_limits4.py:91,102` requires the original
cap/E1g ancestors at the current product refs. `tools/codex_review_pub4.py:166`
uses those origins too. Keep those tools, not a fake passing ancestry
check. For reproduction use the shared note copies, verify the *new*
product ancestry independently, and cite the replacement tips in the
live index and **generator** (`tools/graph_core_patterns.py:189,227,261,296`),
not only generated JSON. Keep any original hashes explicitly historical.
The strict series replay checks the root, every parent and changed path,
the USO2 + reset tree, the E1g dependency, published file modes and blob
IDs. A changed source or test needs separate examination; text equality
is a transfer condition, not proof of a matching runtime library.
