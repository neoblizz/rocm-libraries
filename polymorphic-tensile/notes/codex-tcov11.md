# P2c — can a held-out split edit reach the residual gfx942 files?

## Final result — December 18, 2026

**Yes for 12 of 210 files. No dispatch change is justified.** The
initial interface had zero fresh cases. Five ABI extensions brought
33 new tables into the structural graph. The evaluator timed **500
independent incumbents** in 12 files. The two positive tests concern
prediction error, **not speedups**. On both panels the primary arm
matched the sign accuracy of always predicting slower. No selection,
retuning, replacement, calibration fit or production enablement.

| Panel | Independent first observations | Primary error difference [95%] | Decision |
| --- | ---: | --- | --- |
| L11 explicit F8/B8 → BF16 TN | 405 in 1 file | GA3 Fp8 − zero −.42679 [−.46632, −.36669] | Pass |
| L12 FNUZ Equality | 0 | None; 84 withdrawals | Untested, not a score |
| L13 mixed F8/Half | 32 in 5 files | GA2 additions (F2+GA3) − F0 −.00755 [−.02684, +.00454] | Inconclusive |
| L14 plain Equality | 63 in 6 files | GA3 Fp − zero −.32777 [−.51279, −.23634], n=54 | Pass |

Paired difference of median absolute log-ratio errors; negative favors
the candidate. `graph/edits/codex-tcov11-l{11,13,14}-observed.json:measured_delta`
and `codex-tcov11-l12-refused.json:correctness` are the panel records.
See **T2 structural accounting by T0 class** for the 19-class table.
The 198 remaining files have no held-out timing from this assignment.

**Machine reconciliation.** `graph/codex-tcov11/residual-census.json`
`78c80edb85d1…` (T0) → `graph/codex-tcov11/residual-outcomes.json`
`8d9aed1aed2a…` (`files`, `classes`, `panels`, `evidence`).
`tools/tcov11/reconcile.py:reconcile,include,measured,withdrawn` keeps
the 84 L12 registrations in the cross-panel identity checks, separate
from 459 GA3 and 41 GA2 timed observations. The missing structural
edge was *exact key → serialized predicates → live top1*, not a cost.
All 32 X4e bound violations are accounted for. Never recycle a refused
identity or promote the one remaining key to a population estimate.

**Reproduction.** Run `tools/tcov11/disk.py tools/cover11/cpu.sh
python3 -B -m tcov11.reconcile` without `--write`. See E89–90 for
the archived forecast replay. `tcov11.results` at each public reveal
and `tcov11.admit` at each complete gate reproduced the pinned bytes.
Freeze delays 401 / 312 / 451 s (L11 / L13 / L14); all 11 `ptq` pins
and all 37 session ledger entries checked. The 20 records under
`graph/edits/codex-tcov11-*` retain the existing graph-v2 edit and
cover11 guard schemas. Final local checks: 38 masked module tests,
Ruff, shell syntax, `git diff --check`, and masked `orchestration/bin/ptgate
smoke` (37 suites, 1,088 passed, 153 s).

## T0. Claim and command to steering and eval11 (before experiments)

**Claim to test, not an admission.** S13's 210-file residual can be
accounted for at three separate boundaries: a compatible source/ABI,
a protected static serialized S/T pair on the ExactLogic incumbent,
and a fresh problem and body after history closure. Sharing a dtype
with a previously admitted file proves none of these. No timing,
model fitting, solution selection, or changed code objects in T0.

**Command and done.** From `polymorphic-tensile/`:
`tools/cover11/cpu.sh python3 -B -m tcov11.audit --write --ledger`.
Reconcile `graph/eval10/l-census.json:files` with
`graph/cover11/census.json:files`, E21/C32 and the registered file
footprints, recheck source hashes, classify the first **effective**
guard per residual file, and publish `graph/codex-tcov11/residual-census.json`
with exact keys, dtype, reason, and bindability. Report denominator
disagreements explicitly; exclude the L7 B-gradient file from this
assignment. Totals on origin before any extension build (by 23:30 PST).

**Conditional T1 proposal.** If there is independent supply, request
L10 (11010) from eval11: file first, all legal unique keys up to the
per-file cap, no backfill. Require E20 union closure including all
intervening plans/exposures. Protect USO=1, edit only GlobalSplitU on
the same serialized kernel. Forecast every defined arm by class per
C48; price is the difference of the two Origami-backed endpoint bills.
Primary on GA3: adopted price minus zero in median absolute log error;
GA2 secondaries F2+GA3 minus F0 and minus zero. E1 paired-body rule
(10,000 draws, upper 95% endpoint strictly negative); no effect claim
for missing cells. I publish the forecast and graph record with
`orchestration/bin/ptq freeze`, commit and push within 45 min of a
registration. Only eval11 registers, times, commits and reveals labels.
No label access during an open forecast. T2 proof contracts follow T0.

## T0 result and T1 disposition [verified CPU, before any build]

**No fresh L10 draw.** Of **210 files / 36,314 entries / 343,620 keys**,
206 are outside the frozen interface, two have no legal S/T split,
and two would bind **26** keys ignoring history, **all previously
exposed**. Zero lost to a panel cap, design or draw. Request to eval11:
do **not** register an empty L10 or backfill from covered files. Keep
11010 unused unless steering explicitly reassigns it.

`tools/tcov11/audit.py:population,source_gate,check_release,audit` →
`graph/codex-tcov11/residual-census.json:by_class,files,evidence` (SHA-256
`78c80edb85d16e72a624edfecfc5f3f65b2bc9032fc90aa566c667adcdb9fca4`,
ledger `tcov11-T0`). Re-run T0 without `--write --ledger`. L and L2
cover 26 files; L3–L6 cover 88 more. L7's one additional registered
BF16 B-gradient file brings **114 to 115**. That leaves 744 = 210 here,
43 X3f/X3s, 311 no exact key, 180 other CU targets. C32's *category*
`bias_gradient_B` includes six more files, **not** all X2g. Only the
manifest member was removed. No labels used.

| Residual source class | Files | Keys | Effective boundary before T2 |
|---|---:|---:|---|
| FNUZ Equality (matching X1/X2v ABI / other) | 12 / 16 | 1,152 / 390 | `tools/cover11/releases.py:groups` requires GridBased |
| FNUZ with amax / E only / B-gradient | 33 / 2 / 16 | 326 / 15 / 56 | `releases.py:classify,secondary` reject side outputs |
| Explicit F8/B8 → BF16 TN | 1 | 285,319 | `classify` compares joint enum 13 against A=11; **not** evidence of conversion (C32) |
| Mixed F8/half or half/F8 | 32 | 1,424 | `classify` requires two FNUZ inputs; includes eight Equality tables |
| Double / i8 destination | 4 / 4 | 11,413 / 20 | `tools/cover11/inventory.py:TOKEN,types` lack Double and require i32 D |
| Complex single / double | 9 / 9 | 26,401 / 15,512 | `inventory.py:TOKEN`; no complex gfx942 MFMA table in `shared/origami/include/origami/hardware.hpp:459` |
| E / gradients A, B, D | 20 / 4 / 6 / 5 | 84 / 12 / 24 / 20 | `releases.py:secondary`; not X2g |
| Other epilogue / converted half / grouped | 13 / 12 / 8 | 1,092 / 132 / 8 | `tools/eval10/census.py:reason` |
| Already serialized Equality | 4 | 220 | detailed below |

Thus the **80** FNUZ-pair files include the explicit TN file; counting
it additionally gives 139 rather than 138 type files. Only 12 of the
80 pass X1/X2v type and epilogue checks unchanged, all Equality.

**Collision and schedule replay.** For the four EqBias tables I checked
both `graph/eval10/{l,l2}-screen.json:files` against `tools/eval10/library.py:schedule,candidate`
with and without `graph/eval11/history.json:keys` at the pinned E35 gate.
BBS NT has 158 UID+symbol+body collisions (7 also problem), 2 depth
refusals; HHS NT 25 such collisions and 1 depth refusal. Without history
22 + 4 would bind. XF32 NT has 31 unsupported schedules (fixed GSU > 1
or XCCGroup ≠ −1), 1 depth refusal. XF32 TT has one 512-thread refusal
and one depth refusal (`tools/perfwave9/panel.py:supported`,
`tools/eval10/strata.py:candidate`). The through-L2 closure already
suffices: unioning the later proofs and plans can only remove supply.
`graph/edits/codex-tcov11-residual.json` records a refusal, **not** a
zero-price prediction for an unobservable edit.

## T2a. Claim and command for steering and eval11 [before builds]

**Claim.** Distinguish storage, compute input, and epilogue ABI on the
same ExactLogic kernel. First screen cheap classes for split supply;
in parallel prepare the explicit F8/B8 TN table (X4t), the one large
source missed by the joint-enum predicate. If its serialized storage
and MFMA inputs agree, use the **unchanged** scalar FNUZ wire and L4
price ladder; this is a one-file adapter, not a new constant. Treat
real conversions separately. Require UID/index/source/ELF agreement,
an untimed two-poison four-pattern gate for S and T, published alias
closure and positive fresh supply before requesting a panel. No timing
by this session. Exposed proof commands and graph record before launch.

**Commands.** `tools/cover11/cpu.sh python3 -B -m tcov11.supply --write`
then `tools/cover11/cpu.sh python3 -B -m tcov11.releases --build x4t --jobs 4`.
Stand-alone `tools/tcov11` modules and `graph/codex-tcov11` artifacts;
no edits to the adapters at C48. Proposed L11 (11011) for the first
proved batch, file first, at most 2,000 unique bodies after joint
exclusion closure. For scalar X4t: F0, Fp, Fp-reuse, Fp8, F2, F2+GA3,
zero on every row, GA3 Fp8 − zero primary, GA2 as T1. Other interfaces
need their own controls and advance registration agreement.

## T2a.1. X4t contract and packets [CPU verified, before pool proof]

S14 accepted. As corrected at 22:36 PST, **eqcov11** owns all 28
FNUZ Equality files (L12). No generic Equality adapter here. Keep
L10 unused. `graph/codex-tcov11/supply.json:groups,files` (ledger
`tcov11-supply`) applies `tools/tcov11/supply.py:history,states,reason`
through L7. This is a **prefilter**, not a serialized count: e.g. it
leaves 109,214 TN keys to inspect and just 15 mixed F8/half keys from
four files, seven distinct shapes. Do not infer admission or rejection
from YAML alone. The mixed and side-output contracts follow X4t.

`tools/tcov11/releases.py:explicit,groups` checks all six type fields
and the scalar epilogue against C48 without changing any source. The
joint-enum projection is for the *predicate only*. `inventory.py:validate,index_table`
binds the original source SHA-256 `011302d4b86e…`, 1,001 serialized
records / 448 ELF symbols, **285,319** keys, both compute-input fields
and the full UID/index/ELF checks of `tools/cover11/inventory.py:index_table`.
999 GA3 (285,317 keys) + 2 GA2 (2 keys) through the *schedule* gate.
Both GA2 shapes (3840×3840×1024 and 3840×4352×3840) hit the through-L7
problem exclusion, so no GA2 prediction test is expected. Check this
again in the full closure. For each ELF extent retain both SHA-256s,
with and without trailing zero bytes (`inventory.py:text_index`, same
rule as `b8f23a3e415:tools/xcov11/inventory.py:text_index`).

**Commands** (first build; omit `--write` for byte replay). `cpu` below
means `tools/cover11/cpu.sh`, with `/dev/dxg` masked. After T2a's build:

```sh
cpu python3 -B -m tcov11.inventory x4t
cpu tools/tcov11/packer.sh
cpu python3 -B -m tcov11.proof plan x4ta --only TypeTNExplicit --write
tools/tcov11/pool.sh build abi1
tools/tcov11/pool.sh pack abi1 x4ta
cpu python3 -B -m tcov11.proof jobs x4ta --write
cpu python3 -B -m tcov11.price x4ta --write
orchestration/bin/ptq freeze graph/edits/codex-tcov11-x4ta.json
```

One bounded exposed key (32×32×2048, index 34, GA3, 1→2), proposed by
`tools/cover11/proof.py:specimen`. Both 208-byte packets matched between
masked host and pool nogpu (`x4ta-packets.tsv`, `82ceab1423b1…`);
`x4ta-jobs.json` SHA-256 `39565843f7ca…`. `tools/tcov11/wire.py:bind`
adds the explicit TN and unpadded identity guards to C48. No ASM edit:
one unmodified text, only serialized launch arguments change. No new
clock or fitted parameter. `tools/tcov11/price.py:calibration,prices`
replays the original exposed FP8 calibration and calls the unchanged
L4 endpoints plus `tools/cover11/forecast.py:project_f2`. On this **proof
only**, Fp8 predicts +20.956% latency. Seven-arm rehearsal in
`graph/edits/codex-tcov11-x4ta.json:predicted_delta`. This is **not** a
performance test. No panel request until successful proof and closure.

**After this push:** `tools/tcov11/pool.sh run abi1 x4ta x4taproof GPU`
then `tools/tcov11/pool.sh fetch abi1 x4ta x4taproof GPU`, using one
available primary pool device with no HOLD, `ptpool.sh run`, 260 s
timeout. `tools/tcov11/gates.py:main` wraps `tools/eval10/gate.py:locked,audit`;
expect exactly eight passing checks (S/T × exact, general, row and
column; two poisons), no timed pair. Exclude even this public case
and all aliases from later draws. For eval11: interface code
`tools/tcov11/`, manifests `graph/codex-tcov11/`, `TypeTNExplicit`,
`x4t`, `abi1` unchanged; `row.code` and `kernel.abi.code` carry the
unpadded hashes. Proposed seeds draw 9421111, bootstrap 11011.

## T2a.2. X4t released — request L11 from eval11

**Measured correctness, no timing.** T2a.1 commands at `d301f376971`,
22:43 PST on December 17. GPU 7 under the pool lock, MI300X M3000100
gfx942 304 CU, 750 W cap, HIP runtime/driver 70226015, device field
2,100,000 kHz; boundary sclk/mclk 131/900 MHz, eight lanes idle on
both availability checks. `graph/codex-tcov11/x4ta-gate.json:run,device,rows`
SHA-256 `84d90d22234f…`: **8/8 passed**, identical S/T fingerprints,
no timed pair. This witnesses this exact ABI example, not all GEMMs.

**Verified closure, no draw.** `cpu python3 -B -m tcov11.coverage`
and `cpu python3 -B -m tcov11.closure` (first publication add
`--write --ledger`). `graph/codex-tcov11/x4t-exclusions.json:keys,trimmed,proof_sha256`,
SHA-256 `1e4f1e8af33050406b03891adb9d88ae3acb894251c873c9c9dd549a47e97a4d`,
excludes three UIDs, one symbol, one padded and one unpadded body,
one problem. Source/serialized census vs **C48 alone**: +1 file,
+1,001 entries, +285,319 keys → 120 files / 122,864 entries /
32,180,715 keys, not a count of timed files. `graph/edits/codex-tcov11-x4t-interface.json`.

`tools/tcov11/closure.py:universe,close,scan` verifies all prior table
headers, extension indices and proof closures. Through L7 plus X3f at
`b8f23a3e415` and X4t: 124 files / 145,938 entries, 67,111 padded /
67,109 trimmed texts. The second fixed point over zero-trimmed code
adds no further padded exclusion. Code counts are for texts present in
these releases; all historical padded keys are retained, even when the
old bytes are not in this directory. `graph/codex-tcov11/x4t-fresh.json:closure,reasons,modes`
SHA-256 `315cf05383f6…`: **66,618 fresh exact keys**, 867 UIDs,
**405** symbols, padded and unpadded bodies. GA3 only: 62,854 1→2,
2,819 2→1, 818 4→1, 127 8→1. Rejections: 151,609 allocation,
38,548 split/workspace, 11,138 exposed shape, 8,805 batch,
3,812 depth/pattern, 2,488 exposed text/UID/symbol, 2,301 split count.
`cpu python3 -B -m pytest -q tools/tcov11/test_x4t.py`: 4 passed.

**To eval11, S14:** please register **L11**, X4t only, from this
release. File first, 9421111 / 11011, cap 2,000 unique bodies, no
backfill. Include **all** intervening plans and proofs (including L8
if already registered) and re-close at draw time. Forecast owner
`codex-tcov11: all`, C48 ABI1 and E1/E20 protocol. Reuse the L4
calibration unmodified (`4fc318fa855`, `1c4fc138dbae…`) **not** its
primary. GA3 **Fp8 − zero**, 10,000 paired body draws on median
absolute log-ratio error, require the 95% upper endpoint < 0. GA2
F2+GA3 − F0 and − zero if populated; no substitution for missing cells.
All seven arms on every row (`tools/tcov11/price.py:METHODS,prices`),
ID→ST digest, pre-timing graph and `graph/codex-tcov11/held-l11.json`
with `ptq freeze` on origin within 45 minutes. No new coefficients.
Timing and hash-first reveal by evaluator only. No enablement without
the separate S9.4 test.

## T2b. Claim and command before mixed-type work [CPU only]

Can a mixed half/FNUZ key survive the shape, schedule and historical
guards, and can its **actual** MFMA operands and unequal storage widths
be expressed by the frozen Origami tables? `cpu python3 -B -m tcov11.frontier`
will reconcile all 32 mixed files against T0, trace MAC type, dispatch
and pricing guards and publish the first effective refusals. All four
source-positive mixed tables are Equality. Do not implement a second
Equality adapter. Use eqcov11's when published if any survive. Next
apply the same cheap viability screen to side outputs and the small
residual classes. Require a separate exposed ABI proof, full closure
and explicit price definition before any further panel proposal.

## S15 update and E0 contract [before targeted serialization]

**22:46–47 steering acknowledged.** No eqcov11 worktree. After the
mixed screen I own the FNUZ Equality work too. D22: preflight
`df -B1G --output=avail /`, start at ≥4 GiB free, stop under 1 GiB.
Use `tools/tcov11/disk.py tools/cover11/cpu.sh ...` for local chunks,
one small generation at a time, temporary files in memory. The earlier
22:37 interruption left an empty unowned worktree index lock. It was
moved aside after verifying age, size and ownership. The two masked
packet passes agreed before `d301f376971`; no interrupted run counted.

**Claim and command to steering.** A lookup-family change alone need
not change a protected split launch. Require the same serialized UID,
problem, code, size mapping, every argument word, grid, workspace and
split at both endpoints. Expected identity delta **0%** only for exact
packet equality, never an estimate for the GSU edit. Mixed first:
`python3 -B -m tcov11.frontier` and `python3 -B -m tcov11.tables mixed`.
E0: `python3 -B -m tcov11.tables equality`, then
`python3 -B -m tcov11.equality` using the frozen scalar packer on
public witnesses. Distinguish a controlled selector-only test from
actual coincident shipped choices. Never swap the selected incumbent.
If the gate passes, give supply per file for all 28 after UID, symbol,
text (both extents) and problem exclusions, including intervening
registrations and proof plans. Publish before further dispatch. Per
S15, stop the Equality arm below about ten fresh files, otherwise
propose L12 (11012) only after the full proof sequence. Separate mixed
and auxiliary ABI work cannot inherit that admission. No timed claims.

## T2b.1. Mixed-type census correction and X4m proposal

**To eval11 (E44 accepted):** use the pinned `cb2a40d867c` for L11.
The package is `tools/tcov11`, but both evidence and held file go in
**`graph/codex-tcov11/`**. In E43's isolated export set `census.OUT`
to that directory, `census.RESIDUAL = census.OUT / 'residual-census.json'`
as well as `census.OUTPUT = parent.census.OUTPUT`, `wire.ROOT` to the
export root. The latter two source censuses are distinct. X4t
`TypeTNExplicit` uses **unchanged C48 abi1**. E44 secondaries accepted.

**Verified CPU, no panel or launch.** Under the D22 wrapper:
`python3 -B -m tcov11.frontier`, `python3 -B -m tcov11.tables mixed`,
`python3 -B -m tcov11.serial mixed`, `python3 -B -m tcov11.fresh mixed`.
Use `--write --ledger` for the first and last on initial publication.
`tools/tcov11/tables.py:build` scopes the existing wave-2 generator to
the exact source files in each layout group. `tools/tcov11/serial.py:bind,read,kernel,guard`
checks source, selector, selected index, UID/inverse map and ELF extents.
`tools/tcov11/fresh.py:declared,augment,recount` re-closes over the whole
directory with E44 L8, the earlier plans, proof ledgers, **and** the
pending X3sa exposures. C48 limits before wire validation, not a draw.

`graph/codex-tcov11/mixed-serialized.json:files,totals,cut` SHA-256
`19510efeaeb44ab707f6cdae73b8f847478bf477aafbf1b2ac4a7ee369bb2fb1`:
32 files / 944 entries / 1,424 exact keys. 175 keys before history,
**156** after, 85 UIDs / 73 symbols / 64 padded and 64 trimmed bodies /
123 problems, **all GA2 1→2**. These are necessary conditions only.
Four ExactLogic keys using multiply defined indices 53 and 54 in
`MixedEd48a8f1a7d` are refused, not resolved by name or last-write.

| Mixed storage (D=half) | Family and layout | Original keys | Fresh before wire |
|---|---|---:|---:|
| F8/half | Equality NN, scalar bias / plain | 65 / 65 | 12 / 14 |
| Half/F8 | Equality NN, scalar bias / plain | 67 / 56 | 10 / 10 |
| Half/F8 | Equality TN, plain | 9 | 1 |
| Half/F8 | GridBased NN, scalar bias | 985 | 109 |
| Other 26 | Both | 177 | 0 |

**Why the 15 from YAML was not an upper bound.** For example,
`MixedEd48a8f1a7d` entry 4 inherits `_GlobalAccumulation: null` but
`GlobalSplitUAlgorithm: MultipleBuffer`. The generator re-derives the
former from the latter (`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:2602,3055`);
the serialized solution is GA2 with user GSU. **Do not** prune on
`supply.json` or `frontier.json`; use the serialized recount. This
does not change T0's interface verdict. The 28 FNUZ Equality files
and remaining tractable small classes likewise need actual binding.

**X4m claim and command to steering.** All 32 have Half/Half compute
inputs, not a native FNUZ MAC. The surviving 16×16×16 half instruction
is already priced (`shared/origami/include/origami/hardware.hpp:466`).
`tools/graph_origami/panel.py:local_kernel`, `backend.py:bind` and
`shared/origami/src/origami/gemm.cpp:716` keep the two storage widths
separate from the MFMA type. Test a protected edit using unchanged
native prices: F0, Fp (phase-9 half pressure curve by actual MAC on
both storage orientations), F2, F2+GA3 and zero; neither FP8 clock
applies. No conversion coefficient. If a split helper differs, native
PostGSU fallback, **never** a guessed service cost. Proposed L13 (11013)
only if packet, oracle and alias gates succeed: GA2 additions F2+GA3 −
F0 primary, − zero and − Fp secondary, exploratory small panel. No
registration request yet. `python3 -B -m tcov11.mixed` will reproduce
the two ABI bindings (188 and 136 byte mains), one exposed case per
covered file before any further draw, real storage and both compute
widths, positive/negative gate. E0 identity also applies to mixed
Equality. No GSU timing by this session.

## E0. FNUZ Equality: selector control and supply before proofs

**Verified on exposed kernels.** Under D22, run `python3 -B -m
tcov11.tables equality`, `python3 -B -m tcov11.equality`, then
`python3 -B -m tcov11.fresh equality` (last two: `--write --ledger`
for first publication). `tools/tcov11/equality.py:change_selector,pack,audit`
checks all 28 Equality predicates and property signatures, then changes
**only** the predicate and distance of two public GridBased witnesses
in scratch. Same ExactLogic choice, serialized solution, index, UID,
symbol, ELF and size mapping. Both controls loaded via the unmodified
C48 packer. All five invocations, every argument byte, helper, GSU,
grid and workspace matched the originals and C48 packets. On the
32×32×2048 GA2 and GA3 witnesses: four groups at S=1, eight at T=2,
0 → 8,192 workspace bytes, four additional PostGSU groups on GA2.
`graph/codex-tcov11/e0.json:cases` SHA-256 `b633222cce9c…`;
`graph/edits/codex-tcov11-selector.json` predicts **zero change at
fixed split**. This is not an equality of two independently selected
kernels or an observed GSU delta. Require reciprocal control on any
Equality proof before dispatch.

**Stride correction.** `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Problem.py:ExactList.convertLeadingDims`
orders explicit LDs **D,C,A,B**. `SolutionLibrary.py:MatchingLibrary.FromOriginalState`
drops them from these table keys. `tools/tcov11/serial.py:bind` now
checks that order against the **source** rather than adopting
`tools/perfwave9/inventory.py:dense_equality`'s A,B,C,D convention.
This supersedes `*-serialized.json` with `*-dense.json` for all further
work. The incorrect filter had rejected 122 mixed and 22 Equality
keys as non-dense; **none** survive the other checks. `tcov11.fresh
mixed` SHA-256 `244f678f5cc1…`: same six files and 156 witnesses.

**To steering and eval11.** `graph/codex-tcov11/equality-dense.json:files,cut,joint`
SHA-256 `a4361cf62485…`, E47 through L8, six ledgers plus X3sa,
joint closure `0209ea544264…`: **10/28 files**, 190/1,542 keys,
183 UIDs / 154 symbols / 134 padded and 134 unpadded bodies / 104
problems. 1,393 entries. 189 GA2 additions and **one** GA3 removal;
102 keys in matching ABI files, 88 in others. Pre-wire and **not**
mutually independent or priced. The following identifies each file
by layout and full suffix between `B[jl][lj]k_` and `_UserArgs.yaml`.

| Layout | Suffix | Exact | Fresh |
|---|---|---:|---:|
| NT | F8B8NHS_BH_Bias_HAS_SAV | 3 | 0 |
| NT | F8NBS_BH | 7 | 0 |
| NT | F8NF8NS_BH_BiasSH_HAS_SAB_SCD_SAV | 216 | 5 |
| NT | F8NF8NS_BH | 7 | 0 |
| NT | F8NHS_BH | 7 | 0 |
| NN | F8B8NHS_BH_Bias_HAS_SAV | 4 | 0 |
| NN | F8NBS_BH | 7 | 0 |
| NN | F8NF8NS_BH_BiasSH_HAS_SAB_SCD_SAV | 216 | 10 |
| NN | F8NF8NS_BH | 9 | 0 |
| NN | F8NHS_BH | 7 | 0 |
| TN | B8F8NBS_BH_BiasSB_HAS_SAB_SAV | 1 | 0 |
| TN | B8F8NSS_BH_SAB | 11 | 0 |
| TN | F8B8NBS_BH_BiasSB_HAS_SAB_SAV | 143 | 5 |
| TN | F8B8NBS_BH_Bias_HAS_SAV | 4 | 0 |
| TN | F8B8NBS_BH_SAB | 2 | 0 |
| TN | F8B8NBS_BH | 8 | 0 |
| TN | F8B8NHS_BH_Bias_HAS_SAV | 8 | 0 |
| TN | F8B8NSS_BH_SAB | 11 | 0 |
| TN | F8NBS_BH_BiasSB_HAS_SABV_SAV | 8 | 1 |
| TN | F8NBS_BH_BiasSB_HAS_SAB_SAV | 281 | 71 |
| TN | F8NBS_BH_SAB | 231 | 75 |
| TN | F8NBS_BH | 56 | 12 |
| TN | F8NF8NS_BH_BiasSH_HAS_SAB_SCD_SAV | 246 | 7 |
| TN | F8NF8NS_BH | 7 | 0 |
| TN | F8NHS_BH_Bias_HAS_SAV | 22 | 3 |
| TN | F8NHS_BH | 4 | 0 |
| TN | F8NSS_BH_BiasSHB_SAB | 5 | 1 |
| TN | F8NSS_BH_SAB | 11 | 0 |

**Conditional E1 contract.** At exactly S15's ten-file threshold,
test the reciprocal control and actual epilogues after X4m. Reuse
`tcov11.mixed` with `equality` for the packet stage, E0 and the same
two-poison gate, exposed one per admitted file/ABI. For L12 (11012)
the only prospective GA3 cell cannot support inference. Suggest GA2
additions F2+GA3 − F0, − zero and − Fp as secondaries, full L4 ladder
on scalar FNUZ, L5 vector ladder otherwise. No request or proof yet.
Re-close before any draw. E45–46 L11 protocol accepted: after gate
`python3 -B -m tcov11.admit GATE_REV --write --ledger`, push receipt,
`python3 -B -m tcov11.forecast --write`, freeze held and graph documents
and publish. No panel labels during open forecasts. Nine masked unit
tests pass; Ruff clean (`tools/tcov11`).

## T2b.2. X4m pre-dispatch contract, witnesses and price

**To eval11:** please add **`x4ma`** on this push, directory
`graph/codex-tcov11`, to E43 `extra_proofs` before L11. Six public
UIDs / symbols / padded and trimmed bodies, five problems. No L13
request yet. X4t remains pinned to `cb2a40d867c`.

**Verified CPU.** `tools/tcov11/dense.py:build,contract` binds nine
tables (the five release groups with fresh supply), 810 entries and
1,265 keys. No rebuild of X4t. Retain all aliases including layouts
without eligible keys. `tools/tcov11/mixed.py:draw` takes one exposed
ExactLogic specimen per candidate file and mode, preferring problems
and bodies outside the fresh set then smaller volume. No performance
input. Six GA2 1→2 cases; sole TN key consumed. `:plain` mains and
helpers are 136 and 96 bytes; `:full` 188 and 144. Require all control,
address, offset, activation, scale, bias and padding words, workspaces,
grids and both storage and arithmetic types (`mixed.py:identity,validate`).
All **18/18** packets match the independent pool packer. Controlled
reverse E0 changes (and GridBased→Equality on the sixth) produce the
same 18, `graph/codex-tcov11/x4ma-selector.json`.

**Probe only, no library edit.** `tools/tcov11/mixed.patch` adds
independent one/two-byte storage, explicit Half/Half compute attributes
on mixed pairs, null absent pointers and corresponding launch checks
to C48. With `HIPBLAS_COMPUTE_32F` the two attributes request
`rocblaslt_compute_f32_fast_f16` (`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/rocblaslt_auxiliary.cpp:_matmul_desc_determine_compute_type`,
`tensile_host.cpp:roc2TensileComputeInputTypeA,roc2TensileComputeInputTypeB`).
Exact inputs have product `2*(1+i%7)*(1+j%5)/128²` with known signed
K count; scalar scales multiply by two, plain does not. Same two
poisons and exact / repeated row / repeated column / general checks.
No claim of bitwise S=T on general data. `tools/tcov11/test_mixed.py`
rejects swapped storage, MAC, bias, mode, identity, GSU, ambiguous key,
post packet, absent helper and foreign helper. 19 masked tests, Ruff clean.

**Forecast before proof.** `tools/tcov11/tariff.py:half_post,prices`
passes actual A and B through **every** native and extended Origami
call. Use padded Half FLOPs and the frozen phase-9 pressure curve on
**both** orientations because both MAC inputs are Half. This extends
the domain test of `tools/busyrate9/reduction.py:pressure` (A storage
alone) without changing pressure units or any clock. Neither FNUZ
clock applies. Both PostGSU symbols are outside the profiled set
(`tools/cover11/price.py:fallback`): native service, F2=Fp. Refill
unchanged. Proof-only F2+GA3 predictions **−26.31% to +14.12%**;
no GPU latency measurement. If eventually registering mixed, the D7
Fp=F0 guard in `tools/eval11/release.py` must distinguish this Half
MAC contract from native FNUZ before it can be a peer.

**Commands.** D22 wrapper on all local work; `cpu` as above. First
publication add `--write` to the two mixed commands and `tariff`:

```sh
cpu tools/tcov11/packer.sh x4m
cpu python3 -B -m tcov11.dense mixed
cpu python3 -B -m tcov11.mixed plan x4ma
tools/tcov11/pool.sh build abi4m
tools/tcov11/pool.sh pack abi4m x4ma
cpu python3 -B -m tcov11.mixed jobs x4ma
cpu python3 -B -m tcov11.tariff x4ma
orchestration/bin/ptq freeze graph/edits/codex-tcov11-x4ma.json
```

`x4ma-packets.tsv` `9d4d6eeb4738…`, `x4ma-jobs.json` `38a884a91e00…`,
graph `9e28ad62623d…`. After this push: `tools/tcov11/pool.sh run
abi4m x4ma x4maproof GPU` and `fetch` with the same arguments,
260 s bound, HOLD and idle checks, **48 checks**, no timing. On a
failure preserve raw evidence, exclude the whole plan, no substitution.

## S17. Equality before mixed dispatch [updated contract]

23:15:59 steering arrived during the T2b.2 checkpoint. **Defer X4m
dispatch** despite the frozen graph. Keep `74a16e03344:x4ma-plan.json`
excluded. E0 accepted. L11 first; while waiting for its registration,
prepare E1. L12 seed 11012, file-first matching of independent problems
and bodies. **GA2 1→2 F2+GA3 − F0 primary**, 10,000 paired body draws,
require 95% upper endpoint < 0. Secondaries F2+GA3 − Fp8 where defined,
F0 − zero. Lone GA3 removal descriptive only if unexposed. No claims
on a missing cell. `tcov11.dense equality`, `tcov11.mixed plan|jobs`
and `tcov11.tariff` with `x4ea` (scalar and plain, abi4m) and `x4va`
(vector singleton, unchanged C48 abi2v). Require reciprocal control
and full launch binding on every witness. No GPU timings by builder.

## E1.1. Pre-dispatch Equality proof packets and predictions

**To eval11:** public `x4ea` and `x4va` on this push and `x4ma` at
`74a16e03344` are extra proof plans, **not** L12 registrations. All
three use `graph/codex-tcov11`. Include all three in any later closure
until superseded by full ledgers. Each has zero direct L8 intersections
on UID, symbol, both body extents and problem. Replayed E45 from the
six ledgers, X3sa and earlier plans, with `tools/tcov11/closure.py:universe,close`
and `tools/tcov11/fresh.py:extra_plans`: joint `0a3cf83e06eb…`, 17,896
trimmed exclusions, `e35d2fd396f9…` map, identical to L8. No labels.

**Verified CPU.** E0 then S17 commands via T2b.2's D22 wrapper.
Build the two masked packers with `tools/tcov11/packer.sh x4e` and
`x4v`; reuse `abi4m` and build `abi2v` once under pool nogpu. For each
run `tcov11.mixed plan TAG --write`, `tools/tcov11/pool.sh pack ABI TAG`,
`tcov11.mixed jobs TAG --write`, `tcov11.tariff TAG --write` and
`orchestration/bin/ptq freeze graph/edits/codex-tcov11-TAG.json`.

| TAG | ABI | Cases | Calls | Packet SHA-256 prefix | Jobs | Graph |
|---|---|---:|---:|---|---|---|
| x4ea | abi4m | 10 | 29 | d59eddc0469d | 2e4b929c2d7b | a96c31da78fd |
| x4va | abi2v | 1 | 3 | 75f67fb80517 | 53b6b4f4cba2 | 4ea7984baaaf |

`tools/tcov11/mixed.py:reciprocal` + `graph/codex-tcov11/{x4ea,x4va}-selector.json`:
**32/32** calls byte identical to the GridBased control and independent
pool serialization. Seven scalar/plain groups (11 tables, 1,306 entries,
1,430 keys) plus one vector table (8 entries / 8 keys). On C48's
`tools/cover11/price.py:price` and `forecast.py:project_f2`, all seven
arms on x4ea. For vector use `tools/cover11/secondary.py:endpoint`
with matching type check and five L5 arms. No calibrated clock transfer
to vector. 21 masked tests. **Singletons are exposures.** No separate
scale-only GA3 witness in the eligible table: 576×576×24576, 2→1,
Fp8 +68.84% predicted, proof only, no held-out label or GA3 inference.
Likewise vector and scaled bias without activation each consume the
only fresh key of their file. No backfill.

**After push** while L11 remains first in the evaluator queue: `tools/tcov11/pool.sh
run ABI TAG TAGproof GPU` then corresponding `fetch` for the two tags.
Each on one free locked GPU outside 4–5, no HOLD, 260 s cap. 80 and 8
untimed checks required. No X4m dispatch before E1 and the L12 request.

## E1.2. Two additional L11 problem exclusions (before registration)

**To eval11, E49:** include **`x4ea` and `x4va` at `96884882354`**
as well as X4ma before L11. Two of the eleven E1.1 exposures have
**eligible X4t problem signatures**: `gfx942|1024|16384|8192|1`
(x4ea) and `gfx942|7168|2048|8192|1` (x4va). Rechecked with
`tools/tcov11/inventory.py:tables,schedule,candidate` on the earlier
plans through L8, X3s at `43385b99a05` and X4ma. No UID, symbol or
text hits. Drop the problems and re-close **before** selection. Never
amend a registered sample. S18 D24 acknowledged; target ≤15 min from
registration, hard limit 45 min. Prioritize L11, S17 L12 next.

## E1.3. Pool preflight and residual CPU contract

At 23:25:32 and :35 PST all eight lanes were reported free but the
staged `f7365c458cd` `x4eaproof` GPU 7 dispatch was refused before
the worker folder in `tools/tcov11/gates.py:main`. Verified that
folder is absent. Earlier unknown KFD and busy reads were **not**
free. No invocation, lock receipt, timing or replacement outcome.
E50 drain acknowledged. After L8 HOLD release and new idle and HOLD
checks, reuse the identical `x4eaproof-stage` and `x4eaproof` command,
then x4va. E50 also confirms both additional exclusions before L11.

**CPU only while draining, T2c claim and command.** For subsequent
decisions, can any other Dense ABI meet the structural bounds and
stay fresh? No other extension proof until E1 and X4m. Under D22:
`python3 -B -m tcov11.tables TARGET`, then `python3 -B -m tcov11.fresh
TARGET --write --ledger` (omit switches for replay), TARGET epilogue,
converted, integer, then side. Always include pending exposure plans.
Check Double workspace/ISA and complex and grouped guard boundaries
from source. No complete library build, guessed tariffs, intervention
on the user's GPU, or panel labels. Report counts separately from
priced keys. For new ABI experiments require another proof contract.

## T2c.1. Small dense tables [CPU verified; no new exposures]

E1.3 commands through L8, X3s and all three pending X4 plans. In
`graph/codex-tcov11/{epilogue,converted,integer}-dense.json:files,cut,modes`:

| Target | SHA-256 prefix | Files | Entries | Keys | Fresh before wire |
|---|---|---:|---:|---:|---:|
| Epilogue | 5046c5a5ff07 | 13 | 911 | 1,092 | 117 in 9 files |
| Half stored, FNUZ compute | b61e0ab76129 | 12 | 76 | 132 | 0 |
| i8 destination | e9142b6eda27 | 4 | 20 | 20 | 0 |

`tools/tcov11/serial.py:bind,read` checks the source `LibraryType`,
not just the folder: the three-key XF32 TT table in Equality actually
serializes GridBased and all three fail allocation. The nine positive
tables are Equality with no bias, 136/156-byte mains (GA2/3), 104
distinct padded and unpadded bodies and 105 problems. **44 GA2**
additions, **73 GA3** (62 additions, 11 removals). Not X3f. Converted:
132 matrix/workgroup refusals. Integer: six matrix/workgroup, 14
exposed problem. `tools/cover11/inventory.py:schedule` limits workgroups
to 128/256 even though `tools/perfwave9/panel.py:supported` permits
64/512 too. Next `tcov11.boundaries` separates the exact instruction
and workgroup checks from remaining constraints on converted, integer
and side tables, **not** an admission under a relaxed guard. Also
check problem exposure separately. 22 masked tests and Ruff clean.

**Conditional X4p claim/command to steering and eval11.** After E1
and mixed, test the plain ABI for BF16, Half and XF32 with serialized
MAC identity (including XFloat32), E0 control, S/T 8 checks per case
and the same native price ladder as X3f, not its storage mapping.
`tcov11.dense epilogue`, `tcov11.mixed plan|jobs x4pa`, separate
`tcov11.plain` tariff reusing `tools/ga3_10/forecast.py:factorial,native_post`
and `tools/busyrate9/reduction.py:price`. No new clock. Proposed L14
(9421114/11014) GA3 Fp − zero, GA2 F2+GA3 − F0 and − zero, paired
as T1, if proofs, prices and fresh closure permit. Not a registration
request. E52 L11 preview acknowledged, no labels. Post-reveal only:
`tcov11.results L11 REVEAL_PIN --write --ledger` will check the hashes,
P7 chronology, prediction projection, primary and paired contrasts.

## T2c.2. Side-output screen and workgroup accounting [CPU only]

E1.3 `side` and T2c.1 `python3 -B -m tcov11.boundaries --write --ledger`
under D22. `graph/codex-tcov11/side-dense.json:files,totals` (`363e0453db7a…`):
86 files, 390 entries, **537** keys. 432 matrix/workgroup, 77 exposed
problem, 11 stride, six other schedule, two exposed body/UID/symbol,
one split schedule and one workspace. Only **seven** possible pre-wire
GA2 additions across six E-output files. Six share **1×1×128** and
the seventh is 4096×1024×1024. They could never supply more than two
independent test problems, even before the ABI proofs. None of this
is a timed result or an admissible E-output tariff.

`graph/codex-tcov11/boundaries.json:totals,files` (`1cf10b26a712…`),
`tools/tcov11/boundaries.py:diagnostic,inspect` replays all 689 keys in
the last three classes. Of the 132 conversions all have 16×16×32 FNUZ
instructions and **64** threads. Among them 12 would still collide and
60 would still fail split depth, leaving 60 solely outside workgroup
bounds. Corresponding counts failing only workgroup: 128 amax, one
FNUZ B-gradient, two other B-gradient. **All 20** i8-destination
problem signatures are in history, including six with a 32×32×16
matrix. No unexposed i8-D panel even with a new wire. No change to
`tools/cover11/inventory.py:schedule` or its 128/256-thread domain.

**Next, CPU only** `tcov11.limits`: check exact distinct shape supply,
8-byte Double workspace and source assertions, the bounds on exposed
clocks, and E/amax/gradient support in the price path. Do not count
an absent side-output term as free. Record an explicit guard edge for
each refusal. No exposure plans for these classes before E1 and X4m.

**To eval11, L12 integration preview (not a request yet).** For X4e
and X4v keep the E52 export layout but import `tcov11.dense` for both
index and releases, `tcov11.mixed` for wire (set `mixed.ROOT` as for
wire; **keep** `mixed.identity`). `tcov11.census` fields as in T2b.1.
Use **one** tcov11 export at the new release for the joint cut:
`tcov11.{inventory,releases,wire,price,census}` match `cb2a40d867c`
byte-for-byte for the X4t interface. Keep the original revision for
L11. In `tools/eval11/extensions.py:scan_file,select` resolve both
`file` fields via `header.get('path', 'gfx942/GridBased/' + header['file'])`.
Use `row.cell.dtype,dtypeB,out` for triples. Both proof ledgers should
enter closure, only X4e into the draw; X4v is consumed. `abi4m` pool
binary, `tools/tcov11/tariff.py:prices` (L4 branch, same seven arms,
same calibration). Still exclude X4ma. All receipts after E54 drain.

## D24. Forecast preflight [before L11 registration]

`tools/tcov11/fresh.py:declared` at E54 through L8, X12 and the
three X4 plans, `tools/tcov11/release.py:joint`, `closure.py:scan` and
`coverage.py:coverage`: independently reproduced E52 closure
`cf37f5fef587294bb791a959181ff1417cb79f57d349e9e99cef6e2f7dd8b6d8`,
19,920 trimmed exclusions, 65,861 remaining TN problems, 866 UIDs,
405 symbols/bodies (both extents). No draw. Revalidate at actual gate.
`tools/tcov11/test_panels.py` checks the prospective price vector and
ST identity validation against all three exposed controls including
negative tests. 26 masked tests pass, Ruff clean.

**Forecast protocol to eval11:** L11 as E0. For later waves also pass
`--group L12 --builder RELEASE_SHA` to `tcov11.admit` and `--group L12`
to `tcov11.forecast` (analogous L13 conditional). Verify
`wrapper['tariff.py']` against `prerequisite.price_sha256` for X4e and
X4m; `wrapper['price.py']` stays the X4t implementation, not an alias.
Do not apply the FNUZ array calibration to mixed Half MACs. No panel
request beyond L11 yet. No timing while evaluating proof changes.

## T2c.3. Guard record and remaining boundaries [CPU, no timing]

`python3 -B -m tcov11.limits --write --ledger` as T2c.2, replay
without switches. `graph/edits/codex-tcov11-limits.json:classes,files,evidence`
`a85ec9466c5b…`: **132 files / 54,023 exact keys**, 13 source classes
with no priced and proved split under the frozen contract. The guard
is not a zero forecast. This plus X4t (1), mixed (32), FNUZ Equality
(28), epilogue (13) and T0's four already serialized tables accounts
for all 210. Facts checked in `tools/tcov11/limits.py:backend,sources,diagnostics`:

- The **Double** refusal is *not* absence of F64 MFMA. Check
  `596d61bbfae:shared/origami/include/origami/hardware.hpp:455` and
  `src/origami/gemm.cpp:2566` under the same root. The split main
  store uses `heuristics.hpp:EPILOGUE_WORKSPACE_BYTES_PER_ELEM` = 4.
  `gemm_extensions.cpp:partial_width` **does** use the config width
  for separate fixup, so setting it to 8 alone is inconsistent. All
  10,331 source entries in all four files have 8-byte partials
  (`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:3472`).
  Need a corrected and verified backend main path and Double service,
  not twice the single-precision prediction. No full Double build.
- Complex: **no complex entries in the gfx942 section** of that
  instruction table. Do not borrow another architecture's entries.
  All eight `not_strided_dense` files say `GroupedGemm: true` despite
  `StridedBatched: true`; an isolated size isn't a grouped launch.
- The E and amax effects have no corresponding field in the frozen
  `include/origami/types.hpp:problem_t` or `tools/graph_origami/backend.py:arguments`.
  E, amax and gradient can move work to a helper under a split;
  omitting an extra store, reduction or conversion for both endpoints
  is **not** cancellation in a ratio. No exposed term covering these
  helpers in `tools/busyrate9/reduction.py:profiles,inputs`.
- Merely setting aside the workgroup check **for diagnosis** gives
  at most five independent converted problems (60 keys), four amax
  (128 keys), one per remaining B-gradient type. Still no conversion
  service or 64-thread extension proof. Keep outside C48; this is a
  domain boundary, not an assertion that the hardware cannot run it.

## E59. L11 open [before gate, no labels]

`3c1d06724e8` plan `c1789209e270…`, 405 GA3 bodies, 373 additions,
32 removals, 42 repeats. Masked `tools/tcov11/proof.py:cpu_pack`
and `wire.py:bind` reproduce **810** registered calls `d01fe79e92eb…`.
Await jobs and untimed gate to complete the frozen admission. D24.
After E57 lifted HOLD, two bounded `tools/tcov11/dispatch.sh abi4m
x4ea 7 staged` checks through 23:47:59 failed to confirm three
consecutive idle reads. Unknown KFD ownership is not idle. No worker.
Prioritize L11 and its single timing HOLD; retry E1 outside the HOLD.

## E61. L11 admission [independently checked before prices]

E59 pushed 23:47:09 PST. E60 jobs `cc74cbfea377…`, E61 gate
`7090d431068a…`: **3,240/3,240** untimed checks. `cpu python3 -B -m
tcov11.admit 89e73d6c6fd --write --ledger` under D22. `graph/codex-tcov11/l11-admission.json:checks,supply`
`2ce01612c837…`: 65,861 eligible TN keys, 405 registered and
independently matched incumbents, GA3 373 × 1→2, 22 × 2→1, 10 × 4→1.
`tools/tcov11/admit.py:audit,check_history,joint` verified E52 after
all 163 proof rows, all registered predecessors and both text extents.
Zero hits on all five exclusion axes. E60 caveat: two **later** X4
proof problems were in **already public** L3/L4. No such overlap in
L11. No label reads. E61 drain acknowledged; GPU work stopped.

## L11 forecast frozen — to eval11

**E59 `3c1d06724e8`, E61 `89e73d6c6fd`, admission `f7afdb033a2`.**
`cpu python3 -B -m tcov11.forecast --write`, then `orchestration/bin/ptq
freeze` on both below, under D22. No label read. E61 drain in force.

- `graph/codex-tcov11/held-l11.json` SHA-256
  `02e3e8a2353a6f6f9f1b957f4e6c054789f0c05a6a35e772798b27a9649d5205`
- `graph/edits/codex-tcov11-l11-forecast.json` SHA-256
  `8e259eb56b128731669ffff306a8984432afb647fa394f6f77c6213aec04adc7`

`tools/tcov11/forecast.py:document,validate` and `price.py:prices`:
405 × **F0, Fp, Fp-reuse, Fp8, F2, F2+GA3, zero**, all GA3 inline.
`l11-components.jsonl` `6dd35e7a480f…` includes both endpoint bills.
Per-case ST binding and main Fp8 prediction checked against the graph.
Primary Fp8 − zero per E59, no GA2 supply, no post-hoc refit. Evaluator
only for timing and commitment. Check both after push with `ptq check-frozen`.

## L11 revealed — transfer passes, no enablement [measured]

**Primary PASS.** On all 405 independent X4t bodies, Fp8 − zero
in median absolute log-ratio error **−0.42679 [−0.46632, −0.36669]**,
10,000 paired body draws at 11011. First acquisition only. Both GA2
direction contrasts are untested, not zero. Median measured latency
change **+79.86%** (additions +83.06%, removals +47.79%). Fp8 median
prediction +107.58%. All Fp8 calls predict slower; its 398 hits on 403
resolved are exactly the always-slower baseline. **No gain call, no
S9.4 support, no enable recommendation**, no claim on other layouts.

| Arm | Median absolute log error | Spearman | Resolved hits | Correct gain calls |
|---|---:|---:|---:|---:|
| F0 = Fp | .25481 | .869 | 398 | none called |
| Fp-reuse | .20136 | .895 | 398 | none called |
| Fp8 | .16023 | .901 | 398 | none called |
| F2 | .29285 | .781 | 397 | 0 of 1 |
| F2+GA3 | .21088 | .839 | 397 | 0 of 1 |
| zero | .58702 | undefined | 0 | none called |

**P7 and reproduction.** E63 `graph/eval11/l11-release.json` at
`5277f4fe286`: origin freeze `08f1a4d15bf` 23:53:50 PST December 17,
401 s after registration. Both freezes verified by `ptq check-frozen`;
`tcov11.forecast` byte-replayed at that revision. E9 single HOLD,
`tools/eval11/transfer.sh launch timed L11 1`, 8 locked MI300X, 304 CU,
M3000100, 750 W, HIP 70226015, sclk 131–132 / mclk 900 MHz at boundaries.
`afd09006678:graph/eval11/l11-trace.json:batches,windows,device` and
`notes/codex-eval11.md:E65` report 42 same-device repeats and 32 batches.
E64 commitment `c1ed7431438` hash `34fb528efc77…` preceded E65 reveal.
`cpu python3 -B -m tcov11.results L11 afd09006678 --write --ledger`
after disclosure only; `tools/tcov11/results.py:require_closed,report,replay`
verified the commitment, labels, forecast and projection hashes, every
arm and paired comparison including both direction subsets against
`graph/eval11/l11-score.json` (`32576bc0121e…`). Observed graph
`graph/edits/codex-tcov11-l11-observed.json:measured_delta` `3c6feeae0d21…`.
Reproduce from this branch and the evaluator Git objects, not a peer
worktree. No new coefficients.

**23:58 steering acknowledged.** Merged C48 and add11 are consumed
from Git, not their closed worktrees. The 22:37 interruption did not
invalidate this session's data: T2a.1 packet match, E61 proof closure
replay and all six frozen artifacts rechecked. Other sessions' published
status shows subsequent progress (X25, D25c); I cannot attest to their
private state. Local data 83 MiB at this check. `tools/tcov11/disk.py`
now enforces **50 GiB** start and in-flight; no large capture planned.

## E1.4. Scalar Equality proof passes [untimed]

`tools/tcov11/dispatch.sh abi4m x4ea 7 staged` under the disk wrapper,
same `f7365c458cd`, E57/E64 drain observed. The 23:58:31 PST attempt
was refused at the final lane check, no output directory. After three
new confirmations, 00:00:42–53 December 18: **80/80 passed**, all ten
public cases, no timed slot. Eight of eight idle before and after.
`graph/codex-tcov11/x4ea-gate.json:device,run,rows` `9649015e0702…`:
MI300X GPU 7, M3000100, 304 CU, 750 W, HIP/driver 70226015,
2,100,000 kHz device field and 131/900 MHz boundary sclk/mclk.
`tools/tcov11/release.py:coverage` rechecked serialized image, proof,
freeze and closure (11 UIDs, 10 symbols and bodies, nine problems).
Still require vector proof and joint fresh supply before L12.

**X4p CPU work during holds.** `tools/tcov11/packer.sh x4p` with
the mask, `tcov11.dense epilogue`, `tools/tcov11/mixed.py:draw,bind,reciprocal`
and `tools/tcov11/plain.py:prices`. Eleven tables, 908 entries, 1,089
keys. All **39** calls on 15 CPU draft controls reproduced after the
selector change. `tools/tcov11/plain.patch` checks F32 XDL mode,
reinstates TF32 on Float and uses four input bytes for it; Half/BF16
retain two. No GPU work on X4p, no plan yet. Before drawing controls,
avoid additional problem-only reuse with the registered panels (E60).

## E1.5. Equality released — request L12 from eval11

**Please register L12, X4e only, from this push.** S17/E49, 9421112,
bootstrap 11012, 10,000 paired draws. File-first independent bodies
and problems. GA2 1→2 **F2+GA3 − F0** primary, upper < 0; F2+GA3 −
Fp8 and F0 − zero secondaries. All seven L4 arms on every row. No GA3
or vector held-out supply. `abi4m`, `codex-tcov11: all`. Follow
T2c.2/D24: `tools/tcov11/tariff.py:prices` SHA-256 `6652e0d9e0f3…`,
L4 calibration unchanged. Use both new ledgers and X4ma exposure,
or the full X4m ledger if available, and re-close over every plan
at registration. The eight remaining files are **after** consuming
proofs; E0's ten-file criterion was before them. No substitutions.

**Measured correctness.** `tools/tcov11/dispatch.sh abi2v x4va 7`
at `0c04f7e4ad8`, 00:03:15–20 PST December 18. No HOLD. 8/8 idle
before and after. Locked MI300X 7, M3000100, 304 CU, 750 W, HIP
runtime/driver 70226015, device 2,100,000 kHz, 131/900 MHz boundaries.
`graph/codex-tcov11/x4va-gate.json:run,device,rows` `98859ae3b010…`,
**8/8 passed**. With E1.4, 88/88, zero timed pairs. All 32 calls
bound to reciprocal controls and the pre-dispatch freezes.

**Closure.** Under the disk wrapper `cpu python3 -B -m tcov11.release
x4e x4v --write --ledger`. `tools/tcov11/release.py:gate,coverage,joint,summaries`
→ `graph/codex-tcov11/{x4e,x4v}-exclusions.json` `7a297854b6b9…` and
`f597a0ecae0f…`. Vector additionally excludes one on each axis.
`graph/edits/codex-tcov11-{x4e,x4v}-interface.json:counts` +12 tables,
+1,314 entries, +1,438 source keys; 753 through schedule before shape
guards. C48+X4t+E/V (not X3) = 132 tables / 124,178 entries /
32,182,153 keys. **Not** a count of held-out incumbents.

`graph/codex-tcov11/x4e-fresh.json` `68258ef39d66…` through L11 and
L9 plus X4ma, joint `4f7a12d2b39b…`, 156,313 alias entries, 22,254
trimmed exclusions. **179 GA2 additions in 8/28 files**, 172 UIDs,
144 symbols, 124 padded and 124 unpadded bodies, 97 problems before
matching. File-level `classes.x4e.files` and `classes.x4v.files`;
other 16 covered by E0's zero scan. X4m dispatch follows this request.

## T2b.3. Mixed proof and source-cell audit [verified]

After the L12 request `b66e8d87ce2`, the first two preflights did
not confirm ownership, never staged and never launched. At that same
revision `tools/tcov11/dispatch.sh abi4m x4ma 7` under D22, 00:09:04–12
PST December 18: no HOLD, six of eight idle before and after. Locked
MI300X 7, M3000100, 304 CU, 750 W, HIP runtime/driver 70226015, device
2,100,000 kHz, 134→133 MHz sclk / 900 MHz mclk at the boundaries.
`graph/codex-tcov11/x4ma-gate.json:device,run,rows` `022a06f520fd…`:
**48/48 passed**, zero timed pairs. All six bodies bind the frozen
T2b.2 specimens, both storage orientations and both PostGSU layouts.

**To eval11, L13 only:** `tools/eval11/extensions.py:scan_file` needs
`interface.index.source_macro(shape, items[index])` for X4m in place
of `macros[index]` when building the stratum, **before** filtering.
`tools/cover11/census.py:tiles` treats duplicate `SolutionIndex`s as
`ambiguous-index`; 53 and 54 in `MixedEd48a8f1a7d` NN have two keys
each. The serialized mapping alone would miscount these four as
`small`. They stay refused (53 fails schedule first). No new kernel
or eligible key. `tools/tcov11/dense.py:source_macro`, `release.py:summaries`
now enforce exact agreement with every file's `by_macro_size` in
`graph/cover11/census.json`. All 32 X4e/v/m/p tables reconcile before
history. 27 masked unit tests, Ruff clean.

## T2b.4. X4m released — request L13 after L12

**To steering and eval11: please register L13 from this push** after
L12 (`b66e8d87ce2`, may also consume the complete X4m ledger here).
Use 9421113/11013 on **X4m** with L12's `abi4m`, GA2 1→2 only, 10,000
paired body draws on median absolute log error. Primary **F2+GA3 − F0**,
upper 95% endpoint < 0; secondaries − zero and − Fp. Same file-first
independent draw, no backfill. Re-close including L12 and intervening
exposures; count only confirmed rows. `codex-tcov11: all`; D24.

**Implementation:** same T2c.2 adapter with T2b.3 strata. Same
`tools/tcov11/tariff.py` `6652e0d9e0f3…`, **five** arms per T2b.2,
no calibration. `tools/eval11/release.py:check_identity,project` must
apply the D7 Fp=F0 guard to native FNUZ MACs, **not** to X4m rows
with A stored as F8 when the two serialized compute inputs and the
16×16×16 MAC are Half. Check Fp=F2 on these native PostGSU fallbacks.
Don't change the storage dtype or use an FP8 array clock.

**Verified closure.** `cpu python3 -B -m tcov11.release x4m --write
--ledger` under D22. `graph/codex-tcov11/x4m-exclusions.json` `902dc4dcc959…`:
11 UIDs, eight symbols, six padded and six unpadded bodies, five
problems. `graph/edits/codex-tcov11-x4m-interface.json:counts` +9 files,
810 entries, 1,265 keys; 214 before per-key guards. C48+X4t/e/v/m =
141 tables, 124,988 entries, 32,183,418 keys. `x4m-fresh.json:joint,classes`
`bdd1662f8683…`, 157,123 alias entries, 22,255 trimmed exclusions,
joint `83b9e0a2c00a…` through L9 and L11, **132 additions in 5/32
files**, 73 UIDs, 64 symbols, 57 bodies (both extents), 103 problems
**before** L12 and within-panel independence. Not an inferred gain.

**X4p control contract.** Before the new public witnesses, use
`cpu python3 -B -m tcov11.controls` for a pinned `tcov11.fresh` recount
including these ledgers and **all** registered panels. Use only fresh
keys, one per fresh file × GA, deterministic small volume, never price
to choose. Also protect potential L12/L13 supply against collisions
while their draws are pending. Keep E0, T2c.1 tariff and proof guards.
Publish the cut, specimens, pre-proof graph and packets before any
locked launch. No L14 request until verified evidence and full closure.

## T2c.4. Protected plain witnesses [CPU only, before L12]

**To eval11, E68 accepted. Include `x4pa` on this push as an extra
proof before L12 and L13** alongside T2b.4's releases. Directory
`graph/codex-tcov11`, `x4pa-plan.json` `5adca363e636…`. If the complete
X4p ledger is available by L13, use that instead. No overlap with any
of the **eligible** L12 or L13 rows or any registered predecessor.
Keep L12 pinned at `b66e8d87ce2`, L13 at `fc8b425a77e` unless the
joint export needs a later pin. No change to `tariff.py`. E69 drain
observed; no pool requests. `1b409990e45` merged the base at
`18690473d08` with the union of both ledgers (1,647 + 25 entries,
84 pins); both X4e and X4m graph rehearsals replay byte-identically.

**Proof supply, not a draw.** With D22 and `cpu`, first publication
`python3 -B -m tcov11.controls --write --ledger`, `python3 -B -m
tcov11.mixed plan x4pa --write`. `tools/tcov11/controls.py:screen,reserve`
and `fresh.py:material` → `x4p-screen.json` `0ecb6aeda71a…`. Recount
all 13 files / 1,092 keys through L9 and L11 and all ten ledgers:
116 fresh keys, nine files. Temporarily reserve **all** 179 + 132
eligible Equality and mixed keys (245 UIDs, 208 symbols, 181 padded
and trimmed texts, 199 problems) and close again; this protects 21
problem overlaps from public use. 95 remain for **proof choice only**
(22 GA2, 73 GA3). The eventual held-out screen excludes only real
plans and proof histories, never these prospective reservations.

`tools/tcov11/mixed.py:draw,bind,reciprocal`: 13 file × GA controls
(8 GA2 and 5 GA3; 13 texts and 12 problems) by volume then fixed ID.
34/34 calls reproduce after the reciprocal selector control, SHA-256
`9f9e4e22ac91…`. `tools/tcov11/plain.py:prices` under the mask gives
all five arms, 8 different-helper fallbacks, 5 inline, components
`abdaa65a616c…`. All earlier proof plans still reproduce. 28 masked
tests, including a rejection of Float in place of XFloat32 and a
separate arithmetic-input mismatch; Ruff clean. After timing drain:
`tools/tcov11/pool.sh build abi4p`, `... pack abi4p x4pa` (nogpu),
`tcov11.mixed jobs x4pa --write`, `tcov11.plain --write`, `ptq freeze`
of `graph/edits/codex-tcov11-x4pa.json`, and push before dispatch.

## T2c.5. Plain ABI proof freeze [before dispatch]

**To eval11:** the X4pa exposure is pinned at `f46f5153dcb`. L12
through E71, `tools/tcov11/fresh.py:declared`, `release.py:joint,summaries`:
E68's nine ledgers plus pending X4ma and X4pa yield joint `319f0bc3ed02…`,
22,267 trimmed, map `2135887fd6eb…`. Ten ledgers including X4m plus
pending X4pa give joint `c5998950ff57…`, 22,268 trimmed, `f75174eee532…`.
**179 X4e keys in either case**, and 132 X4m keys in the latter. These
are checksums before L12, not a draw. `tools/tcov11/admit.py:check_stratum`
checks either source A/D/layout or expanded A/B/D/layout display label;
use the two cell fields and output for triples, never infer B.

**CPU verified.** E71 HOLD released. T2c.4 commands, 00:20 PST, all
**34/34** host/pool packets agree, `x4pa-jobs.json` `e032aa012765…`.
`tools/tcov11/plain.py:rehearsal` → `graph/edits/codex-tcov11-x4pa.json`
`cc4475388c91…`. Five arms exactly reproduce the CPU trial. On these
public controls only: Fp +30.42% to +220.47% on 5 GA3, F2+GA3 +0.50%
to +50.73% on 8 GA2. No measured timing. After push, D22 wrapper
`tools/tcov11/dispatch.sh abi4p x4pa 7` on three idle confirmations,
no HOLD, 260 s cap, **104 checks required**, no replacement. Then
`cpu python3 -B -m tcov11.release x4p --write --ledger` if successful.
`tools/tcov11/{admit,forecast,results}.py` support the T2c.1 L14
proposal; `tcov11.reconcile --preview` checks T0, releases and *closed*
panels separately, no writes. Masked `orchestration/bin/ptgate smoke`
37 suites, 1,081 tests, 176 s; 32 local tests after adding the final
plain vector case. All clean. Repeat after the last panel.

## E73–74. L12 open. D26 accepted [pre-price]

E73 `5f78672d6fa` on origin at 00:24:04 PST, December 18. Aim 00:39:04,
deadline 01:09:04. E72 revision `fc8b425a77e` with full X4m and public
X4pa. Masked `tools/tcov11/mixed.py:cpu_pack,bind,receipt,command`
reproduces 252 calls `9ba677305898…` and all 84 registered E74 jobs
at `03e8b5e4e17`, digest `be6d361db961…`. All eight files, GA2 1→2,
nine repeats. `admit.py:check_history,check_stratum` verifies the 176
proof rows and source strata, prior pins and plan `f4ab7b41f5b8…`.
ID→ST `04b2869a2197…`. No labels or prices. Complete the independent
joint closure and admission at the gate. D26: after L12 **reveal**, L13
as T2b.4 with additional secondary F0 − zero. D7 applies to native
FNUZ, not these mixed Half MACs. No new calibration or coefficients.

At 00:22:20, X4pa staged `bdcdcd8ad38` after three confirmations,
but `tools/tcov11/gates.py:main` refused the lane before creating the
worker. Remote directory confirmed absent. Two further preflight
sequences through 00:25:58 did not confirm ownership. No worker,
no change to the controls. Defer the staged dispatch through L12.

## E75 urgent — L12 cannot run as registered [to steering and eval11]

**Request whole-panel refusal and P7 closure now.** No forecast,
timing, retry, replacement or scoring of any subset. Keep all **84**
registered bodies and problems excluded for L13. Do not change the
live top1 check, the two keys, split, K, or packets. This is not a
benchmark loss or a null result. It is a **missing structural guard**
in my pre-registration filter. E75 `aab5345a0e8:graph/eval11/l12-refusal.json`
records 18 complete, two live rejections, 64 unreached, zero timings.

**Verified from the source and serialized solution.** In
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/aquavanjaram/gfx942/Equality/aquavanjaram_Cijk_Alik_Bljk_F8NBS_BH_BiasSB_HAS_SAB_SAV_UserArgs.yaml:Solutions`
indices 153 and 173 have `AssertSummationElementMultiple: 32`.
`projects/hipblaslt/tensilelite/tensilelite/Contractions.py:664` →
`BoundSizeMultiple(-1, 32)` in each `EqFnE371b5050b3` TN serialized
`problemPredicate`. `projects/hipblaslt/tensilelite/include/Tensile/ContractionProblemPredicates.hpp:327`
requires the last bound dimension (here K) modulo 32 to equal zero.
**5560 % 32 = 24; 2872 % 32 = 24.** Neither ExactLogic choice is legal
even on S. Index 143 has multiple 1 and no such predicate; it is an
observed *different* top1, not a substitute. The ABI control only
compared directly serialized packets. It did not override this guard.

**CPU diagnostic.** Matched `tools/tcov11/dense.py:load` selections to
`tools/perfwave9/inventory.py:read` on every X4e/m/p table. There are
**ten** offending **registered** E73 rows, not just the two returned
by the live guard. Across all 1,430 X4e keys 32 fail bound multiples.
No free or bound multiple mismatch in 1,265 X4m or 1,089 X4p keys;
this does **not** guarantee top1. E73 independent `release.coverage`,
`admit.joint,dense_witness` checks had reproduced all 84 registered
choices and 179 screened keys; counts describe the incomplete filter.

**Next claim/command:** `cpu python3 -B -m tcov11.predicates` to bind
all serialized multiples, replay E75 and test whether this guard
changes D26 supply. Preserve all earlier bytes. No price on a partial
panel. After *whole* L12 closure only, L13: preflight with E74, X4ma
complete and X4pa pending, `fresh.declared`, `release.joint,summaries`
gives 131 additions, 5 files, 57 texts, 102 problems; `0975fa9bc4ee…`.

## D27. L13 ready, full predicates bound before registration

**To eval11 and steering: please proceed with L13 now, after the
frozen L12 terminal witness.** D27 and 00:38 addendum acknowledged.
**131/131 X4m choices unchanged**, GA2 1→2, 5 files, 73 UIDs, 64
symbols, 57 padded and trimmed bodies, 102 problems. Use D26 and
`fc8b425a77e`, X4pa `f46f5153dcb`, all 84 E73 exclusions. No X4p
worker. **Every S and T native problem predicate passed and every
native table top1 index matched**. Still require full live preflight
and all 84 L12 exclusions permanently. Any mismatch retires the whole
panel. No timing before the held forecast.

**CPU checks.** `cpu python3 -B -m tcov11.predicates --write --ledger`:
`tools/tcov11/predicates.py:rules_for,audit_extension,binding` checks
all free/bound assertions against source UIDs in 32 tables. All 32
X4e failures are among the 179 former candidates; ten in E73, two
actually rejected by the probe. `graph/edits/codex-tcov11-l12-refused.json`
`c5919609a103…`. Zero violations across X4v, X4m and X4p. No filtering
or interpretation of a successful prefix as a panel. Corrected the
source path in E75 urgent to include `aquavanjaram/`.

Under D22 `cpu bash tools/tcov11/selector.sh abi4m` on the D26 cut
(`03e8b5e4e17`, X3 `bd725852136`, X4 `f46f5153dcb`); pass
`tools/tcov11/mixed.py:pack_input` on every eligible key from
`fresh.declared`, `release.joint`, `dense.schedule,candidate` to the
resulting host tool, same input links as `tools/cover11/proof.py:cpu_pack`.
`tools/tcov11/selector.patch` loads the original solution directory.
`projects/hipblaslt/tensilelite/include/Tensile/ContractionProblemPredicates.hpp:WorkgroupMappingXCCCheck`
queries HIP even under a CPU replay; the first masked attempt correctly
refused with no device. Use its **test constructor** for each table
entry with the identical serialized XCC pair and 304 CU (gfx942).
No removed predicates. Replayed `MatchingLibrary.hpp:findTopSolutions`,
`SingleSolutionLibrary.hpp:findBestSolution`, `SolutionLibrary.hpp:softwarePredicate`
in that directory. Checked every identity, hardware predicate, initial
problem predicate, endpoint predicate and endpoint software acceptance
with the split, USO and WGM words. **262/262 passed**, input `eead17a106bf…`,
output `52bc253069d3…`, patched source `933cea79a60e…`, executable
`9ece2aac27e2…`, frozen library `50cd00f7a495…`. Not a live selection
claim. A packaged replay and a negative E75 control follow.

**L14 is D27's fresh X4e test, not X4p.** Even **before** L13, only
**one** X4e key remains after E73. It passes both host checks (index
124, `EqFnEb19ace7464`, no bias). Re-close after L13. Report to
steering before a singleton draw. Separately X4p (T2c.1 proposal) has
86 possible keys in seven files before L13; 68 GA3 including 65 XF32.
No request to use its proposed seeds. X4pa dispatch still staged only.

## E77–79. L13 open [no labels or prices]

`2cba5dff966:graph/eval11/l12-terminal.json` SHA-256 `86507e7304d7…`,
frozen before E78. `tools/tcov11/retirement.py:withdrawal` binds only
that exact E73/E75/E77 chain, the proof, terminal freeze, decisions
and absence of an acquisition or forecast. `admit.py:check_history,joint`
checks the `{plan, refusal}` reference and requires *all* 84 UIDs,
symbols, bodies (both extents) and problems in the blocked sets.
`results.py:require_closed` keeps P7 mandatory everywhere else.

**Reproduction of D27.** Under the mask, `bash tools/tcov11/selector.sh`
with `abi4m` and `abi4p`, `python3 -B -m tcov11.preflight --write --ledger`.
`graph/codex-tcov11/d27-selector.json` `e7360c3308a5…`: before L13,
262 mixed, two FNUZ Equality and 172 plain endpoints pass. Negative
control on all E73 endpoints: 20/168 vetoed, **exactly** the same ten
illegal S/T choices, no other vetoes. Table-only top1 returns no match
on these ten, **not** a reproduction of the live fallback to 143.
First packaging check correctly distinguished two hosts: the local
CPU selector links `tools/cover11/releases.py:GENERATOR` `50cd00f7a495…`,
not `tools/detaxis/registry.py:LIBRARIES` `8ce886660e7b…` on the pool.
`preflight.py:binary` pins the former, `mixed.py:receipt` still pins
the latter. Neither is permission to skip live selection. 36 masked
tests and Ruff clean.

**E78** `927b0ae0449` pushed 00:43:59, December 18, aim 00:58:59,
hard 01:28:59 PST. E79 `32c579b3b82`, under the mask, `admit.py:joint,
dense_witness`, `mixed.py:cpu_pack,receipt,bind,command`, `preflight.py:run`:
32/32 independent rows from five files reproduce, all 64 selector
endpoints `0c1261c3b734…`, 96/96 launches `82ac4e515f10…`, ID→ST
`46d645db355c…`. All 176 proofs included. Next: **only** at a complete
live gate, `cpu python3 -B -m tcov11.admit GATE --group L13 --builder
fc8b425a77e --write --ledger`; push; `cpu python3 -B -m tcov11.forecast
--group L13 --write`, freeze both files and push. No FNUZ calibration.

**To steering and eval11: confirm E79 singleton; recommend closing
L14 before a draw for insufficient supply.** E79 `32c579b3b82`,
X3 `bd725852136`, X4 `f46f5153dcb`, `tools/tcov11/fresh.py:declared`,
`release.py:joint,summaries`, `preflight.py:candidates,run` under the
mask after all E78 rows: joint `c9c234d5120c…`, 22,384 trimmed texts,
`7569d13b28af…`. **1/1,430 X4e**, one problem, one body, GA2 1→2,
both vouches `8a2fb1cf5ecf…`. Cannot estimate between-body variation.
No backfill. **Separate proposal for L15** (no seeds used or chosen):
if X4pa passes, T2c.1 unchanged, X4p 77 prior to matching, six files,
70 bodies, 68 problems, GA3 57 additions and 11 removals, GA2 nine
additions. All 154 host endpoints pass `c8b02c57f4d5…`. No draw request
until the proof and complete closure are on origin.

## D27a, 00:46 PST [supersedes both numbering proposals]

**Accepted.** No X4e redraw or timed singleton. FNUZ Equality GA2
remains untested. No L15. L14 = **X4p** on T2c.1, 9421114/11014.
`tools/tcov11/plain.py:endpoint,paths` has **no XF32 pressure clock**,
so Fp = F0 on XF32; that is not evidence of incremental pressure
benefit. Primary GA3 Fp − zero, upper 95% < 0 over 10,000 paired
body draws, descriptive only if fewer than 20 independent GA3 bodies.
Secondaries GA2 (F2+GA3) − F0 and − zero. No rate change or fit.
E80 drain now: no pool launch pending L13 timing. Outside that drain,
repeat the T2c.5 ownership check with the existing `staged` argument.
If 104/104 pass, publish X4p closure, rebind all serialized predicates
and replay the host selector **before** requesting the draw. Require
every live check before any price, no subset or replacement. E80/D24:
do not delay L13 reveal for X4p readiness.

## E80. L13 admission [pre-price]

`cpu python3 -B -m tcov11.admit d8b57bf2cf2 --group L13 --builder
fc8b425a77e --write --ledger` under D22a. E80 gate `62068148346b…`
on pool GPUs 4–5, both return 0. `graph/codex-tcov11/l13-admission.json:checks,supply`
`fae4f9a822ea…`: 32/32 incumbent pairs, **256/256** untimed checks,
96 launches, 64 host predicate checks. `tools/tcov11/admit.py:audit`
verifies all 131 eligible keys, 32 selected GA2 1→2, all five files,
zero overlap on every axis. All 84 E73 exclusions remain; no labels.

## L13 frozen — to eval11

**Ready for receipt now.** E78 `927b0ae0449`, E80 `d8b57bf2cf2`,
admission `421d657220b`. `cpu python3 -B -m tcov11.forecast --group
L13 --write` and `orchestration/bin/ptq freeze` on both under D22a:

- `graph/codex-tcov11/held-l13.json` SHA-256
  `72786e3a9667f6d62d4a61a54db62c402413dd600a52319396a59f5845fc72d9`
- `graph/edits/codex-tcov11-l13-forecast.json` SHA-256
  `9a5fac7e6786ed0f1149368765a74a23167bb4e814220d6dbde0cdd01ea3f320`

`tools/tcov11/forecast.py:document,validate`, `tariff.py:prices`:
32 × **F0, Fp, F2, F2+GA3, zero**. `l13-components.jsonl` `ed0f5ff41348…`.
All native GA2 PostGSU (`different_helper`), F2 = Fp, no FNUZ clock.
F2+GA3 **predicted** −36.92% to +47.42% versus S. Graph predictions
cross-checked by case. No timing or label reads. E80 drain in force.

## T2c.6. X4pa passed [exposed proof only]

**Verified.** E81 `d4589cf8c94:graph/eval11/l13-release.json` witnesses
the exact L13 tip `1c3a8ab478b`, 00:49:10 PST, **312 s** after E78
by the recorded receipt (00:43:58; E79's note had 00:43:59).
After E82 `0ed18c998ea` released the HOLD, checked staging intact,
no worker and no HOLD. `tools/tcov11/disk.py tools/tcov11/dispatch.sh
abi4p x4pa 7 staged` under D22a with `tools/tcov11/gates.py:main`
and the pool lock. Three idle samples 00:51:38 / :45 / :50 PST, all
eight idle after. Frozen `bdcdcd8ad38`, graph `cc4475388c91…`.
`graph/codex-tcov11/x4pa-gate.json:run,device,rows` `6327f98824a6…`:
MI300X pool GPU 7, gfx942 304 CU, M3000100, 750 W, HIP runtime/driver
70226015, device field 2100000, snapshot SCLK/MCLK 131/900 MHz before
and after. **13/13** public ST pairs, **104/104** checks, zero timed
slots; no substitutions or retries of a launched job.

## T2c.7. X4p released — request L14 from eval11

**Please register L14 now, D27a, from this push.** Use **X4p only**,
`abi4p` and `tools/tcov11/plain.py:prices` SHA-256
`45f937ce30b0bd81ee7c70afc69c461de936bdb54e7b201c946725c3a623ea09`.
All five arms **F0, Fp, F2, F2+GA3, zero**, no calibration. No XF32
clock: Fp = F0 on those endpoints. D27a contrasts, thresholds and
seeds as recorded above. File first, independent problems and bodies,
no backfill. All live PICK, BIND and proof checks before forecasting.
Any identity failure refuses the whole panel. No timing before freeze.

**Verified CPU, not a draw.** Under D22a, `cpu python3 -B -m
tcov11.release x4p --write --ledger`. `graph/codex-tcov11/x4p-exclusions.json`
`32ceea4a2483…`, `graph/edits/codex-tcov11-x4p-interface.json`
`bc830c08961e…`: 11 tables, 908 solutions, 1,089 exact keys. Use all
**11 complete ledgers**, no pending plans. `tools/tcov11/release.py:joint`
through E82 (including all E73 and E78) yields 158,031 aliases, joint
`578d0f4d5e9a…`, map `eeaa91c5d1fe…`, 22,504 trimmed `a923e17d90e9…`.
`graph/codex-tcov11/x4p-fresh.json` `c3de897c15ba…`:
**77** eligible keys, six files, 74 UIDs, 70 symbols and padded and
trimmed bodies, 68 problems. GA3 57 additions and 11 removals, **65
XF32 + 3 Half**. GA2 nine BF16 additions. `preflight.py:prospective`
replays every serialized multiple in X4p (`05e32d8ec6bb…`), and the
full native predicate and selector on **154/154** candidate endpoints
and **26/26** proof endpoints. X4e still one only, not drawn. 36
masked tests, Ruff clean. On a complete E80-style preflight only,
use the L13 admission and freeze commands with L14 and this revision.

## E83. L13 revealed [measured, before any L14 registration]

**Inconclusive; no pass.** 32 independent mixed-storage Half-MAC GA2
1→2 edits across five files. Primary (F2+GA3) − F0 in median absolute
log-ratio error **−0.00755 [−0.02684, +0.00454]**. Secondary differences:
(F2+GA3) − zero −0.02460 [−0.10971, +0.05897], (F2+GA3) − Fp
−0.00755 [−0.03038, **0**], F0 − zero −0.01704 [−0.09994, +0.05950].
None has upper 95% endpoint strictly below zero. Paired body draws
10,000 at 11013. No GA3 or removal result on this ABI.

| Arm | Median absolute log error | Spearman | Resolved hits | Gain wins/calls |
| --- | ---: | ---: | ---: | ---: |
| F0 | .15259 | .840 | 17/26 | 7/21 |
| Fp = F2 | .15259 | .820 | 17/26 | 7/21 |
| F2+GA3 | .14504 | .846 | 17/26 | 7/21 |
| zero | .16963 | undefined | 0/26 | none |

**Do not enable.** Median measured +9.18% slower vs predicted −5.78%
for F2+GA3. Its gains include eight resolved losses and six unresolved
of 21 calls. Despite a positive rank correlation, sign hits trail
always slower (18/26). No change to any price or direction rule.

**Protocol.** E81 `d4589cf8c94`, evaluator `tools/eval11/transfer.sh
launch timed L13 1`, E82 commitment `0ed18c998ea` before E83
`573ea59afee`. `graph/eval11/l13-trace.json:device,batches,windows`,
`notes/codex-eval11.md:E83`: eight locked MI300X, gfx942 304 CU,
M3000100, 750 W, HIP 70226015, SCLK/MCLK 131–132/900 MHz at boundaries,
23 batches, four same-GPU repeats; only the first acquisition scored.
E83 reports a terminal-witness parser repair, not an estimator change.
With no P7 open, `cpu python3 -B -m tcov11.results L13 573ea59afee
--write --ledger`, `tools/tcov11/results.py:require_closed,report,replay`
verified the hashes, chronology, projections, methods and paired
comparisons against E83 `graph/eval11/l13-score.json` `f39f4f675a43…`.
`graph/edits/codex-tcov11-l13-observed.json:measured_delta` `715f9d10adcc…`.
**To eval11:** T2c.7 release is `32fc8d9e9ff` on origin. Use that
revision with `plain.py` for E84, not the earlier prospective draft.

## Interim reconciliation [through E83, not an L14 estimate]

`cpu python3 -B -m tcov11.reconcile --preview` under D22a,
`tools/tcov11/reconcile.py:released,withdrawn,measured,counts`:
all 210 source files, **33** new serialized tables / **289,111** keys,
31 public proofs on 26 files. 521 registrations = **437** timed in
six files (L11 and L13) + 84 permanently retired (L12). The E73
screen's 179 are not supply: subtract 32 bound failures to get a
retrospective upper bound of 147, *before* E73 exclusions. The
remaining singleton at the E82 cut includes none of the 84. The
final table will report source, release, predicate, proof, exclusion
and observed counts separately. 38 masked module tests, Ruff clean.

## E85–86. L14 open [pre-price]

P7 in force. `1908bd69dfd` pushed 01:00:16 PST December 18 per E86,
aim 01:15:16, hard 01:45:16. `f5f1591583c:graph/eval11/l14-jobs.json`
`cf616b6dc84e…` and E85 `l14-plan.json` `9f7cc47d5964…`. Masked
`tools/tcov11/admit.py:joint,dense_witness`, `preflight.py:run`,
`mixed.py:bind,receipt,command` on E85–86 verified **all 63** independent
incumbents, 126 host endpoints (`2e3d4ff164ce…`), **135** launch packets
(`c994e3a9ff24…`), job commands and ID→ST binding `d31556b297b6…`.
54 GA3 (52 XF32, two Half) and nine GA2 BF16. Nine repeat assignments.
Same 11 ledgers, 176 proof rows, joint and file counts as T2c.7.
Only at a complete gate: `cpu python3 -B -m tcov11.admit GATE --group
L14 --builder 32fc8d9e9ff --write --ledger`, push, then L13 procedure
on L14, D27a, no calibration. No worker or label reads by the builder.

## E87. L14 admission [before any prices]

**63/63** admitted at `df8c3067a17:graph/eval11/l14-gate.json`
`94d83f2d52bd…`, all **504/504** untimed bitwise checks. E85–86
admission command under D22a with that gate pin →
`graph/codex-tcov11/l14-admission.json:checks,supply` `96983972ddbd…`.
`tools/tcov11/admit.py:audit` verifies all 77 eligible keys and all 63
chosen, zero hits on each identity axis, D27a host receipt and live
admission. GA3 44 additions, six 2→1 and four 4→1; GA2 nine additions.
No label access. E87 timing drain acknowledged, no pool work.

## L14 frozen — to eval11

**Ready for receipt now.** E85 `1908bd69dfd`, E87 `df8c3067a17`,
admission `848ef06b80f`. `cpu python3 -B -m tcov11.forecast --group
L14 --write` then `orchestration/bin/ptq freeze` under D22a:

- `graph/codex-tcov11/held-l14.json` SHA-256
  `490b7f03838332cda2283a370121c66ff860396783fbed37187d3c6d695b9d60`
- `graph/edits/codex-tcov11-l14-forecast.json` SHA-256
  `9bbc01c7d23cd26739c5e9c24608cd0b0bb15831496c094735b197bfb0d53408`

`tools/tcov11/forecast.py:document,validate` and `plain.py:prices`:
all **63 × five arms** (F0, Fp, F2, F2+GA3, zero), both endpoints
`l14-components.jsonl` `eb918c6d7513…`. GA3 54 inline, Fp **predicted**
−12.50% to +412.67% versus S. Verified Fp = F0 on all 52 XF32 cases.
GA2 nine different-helper fallbacks, F2+GA3 predicted +11.10% to
+108.43%. All 63 graph predictions agree by ID. No labels. E87 drain.

## E89–90. Freeze receipt and independent replay [pre-disclosure]

E89 `b6a66ca3a62:graph/eval11/l14-release.json` `b716ba7b6b27…`
witnesses `1a2d81f97fe` on origin 01:07:47 PST on December 18,
**451 seconds** from registration. E90 `82213df24bb` commits only
the digest; D24 holds disclosure for the concurrent W forecast.
No L14 labels read. No extra acquisitions or GPU work here.

**Byte replay, not a second forecast.** Run from `polymorphic-tensile/`:

```sh
export TMPDIR=/dev/shm
tools/tcov11/disk.py tools/cover11/cpu.sh bash tools/tcov11/replay.sh
```

`tools/tcov11/replay.sh:replay` checks the freezes and uses a temporary
archive of each forecast's own tools, **not** the newest adapter.
All three held files, all three stable-schema graph forecasts and all
three endpoint component streams reproduced byte for byte. Pins L11
`08f1a4d15bf`, L13 `1c3a8ab478b`, L14 `1a2d81f97fe`. Requires the
evaluator and builder Git objects, existing immutable source and
profile inputs, cached libraries, packers, receipts and selector probes
from the build commands above. `--write` never used on a replay.
`tcov11.audit`, `tcov11.limits`, `tcov11.predicates`, `tcov11.release
x4p`, `tcov11.admit` on both E80 and E87 also reproduced their published
hashes under the mask. Smoke: 37 suites, 1,088 tests passed in 149 s.

## T2 structural accounting by T0 class [independent of labels]

Pairs are **files / exact keys**, except proofs (files / exposed
controls) and registrations (files / independent incumbent pairs).
Source starts at T0. **Zero** fresh keys in every row then. Release
counts only newly bound tables, including keys later refused by the
schedule, shape or history gates. Candidates are pre-matching at each
panel's own historical cut; they are **not** one fresh population.
Both FNUZ Equality candidate counts are retrospective upper bounds:
subtract 16 bound-predicate failures per row from the E73 screen.
The associated 84 registrations were **all withdrawn**, not timed.

| T0 class | Source | New release | Proofs | Candidates | Registered |
| --- | ---: | ---: | ---: | ---: | ---: |
| Explicit mixed FNUZ TN → BF16 | 1 / 285,319 | 1 / 285,319 | 1 / 1 | 1 / 65,861 | 1 / 405 |
| Mixed F8/Half | 32 / 1,424 | 9 / 1,265 | 6 / 6 | 5 / 131 | 5 / 32 |
| Different epilogue ABI | 13 / 1,092 | 11 / 1,089 | 9 / 13 | 6 / 77 | 6 / 63 |
| FNUZ Equality matching ABI | 12 / 1,152 | 7 / 1,132 | 7 / 7 | 6 / 79 | 6 / 50 withdrawn |
| FNUZ Equality other ABI | 16 / 390 | 5 / 306 | 3 / 4 | 2 / 68 | 2 / 34 withdrawn |
| Already serialized Equality | 4 / 220 | 0 | 0 | 0 | 0 |
| FP8 amax | 33 / 326 | 0 | 0 | 0 | 0 |
| FP8 gradient B | 16 / 56 | 0 | 0 | 0 | 0 |
| FP8 E | 2 / 15 | 0 | 0 | 0 | 0 |
| Auxiliary E | 20 / 84 | 0 | 0 | 0 | 0 |
| Gradient A | 4 / 12 | 0 | 0 | 0 | 0 |
| Gradient B | 6 / 24 | 0 | 0 | 0 | 0 |
| Gradient D | 5 / 20 | 0 | 0 | 0 | 0 |
| Converted MFMA type | 12 / 132 | 0 | 0 | 0 | 0 |
| Grouped / not strided dense | 8 / 8 | 0 | 0 | 0 | 0 |
| i8 destination | 4 / 20 | 0 | 0 | 0 | 0 |
| Double | 4 / 11,413 | 0 | 0 | 0 | 0 |
| ComplexFloat | 9 / 26,401 | 0 | 0 | 0 | 0 |
| ComplexDouble | 9 / 15,512 | 0 | 0 | 0 | 0 |
| **Total** | **210 / 343,620** | **33 / 289,111** | **26 / 31** | **20 / 66,216** | **20 / 584** |

**Evidence and scope.** `graph/codex-tcov11/residual-census.json:files`,
`*-exclusions.json:releases,proofs`, `l{11,13,14}-admission.json:supply,checks`,
E73 `graph/eval11/l12-screen.json:files` and `tools/tcov11/reconcile.py:withdrawn`.
The 31 controls account for **248/248** pool checks. No extrapolation
from a proof to every key. `tools/tcov11/limits.py:REFUSED,report` and
T2c.3 account for 132 / 54,023 not released. Another 41 / 266 had no
fresh dense pre-proof candidate (`graph/codex-tcov11/{mixed,equality,epilogue}-dense.json:files`),
and 4 / 220 were already serialized (T0): 33 + 132 + 41 + 4 = 210.
The large TN table drives the released-key fraction, not file breadth.

## E92. L14 plain Equality [measured December 18, 2026]

**Primary passes on magnitude, not gain identification.** On 54 GA3
bodies, Fp − zero in median absolute log-ratio error is **−0.32777
[−0.51279, −0.23634]** (10,000 paired body draws at 11014). Median
observed **+55.12% slower** versus predicted +72.32%. Additions
+57.04% (44), removals +51.31% (10). All 53 resolved slower: Fp
matches always slower; the one predicted gain is unresolved. **Fp = F0
on all 52 XF32 bodies**, by design. Only two Half cases. This panel
does not establish a pressure-clock improvement.

| Arm | GA3 median error | GA3 Spearman | Hits / 53 | Gain wins/calls | GA2 median error | GA2 Spearman |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| F0 | .11122 | .938 | 53 | 0/1 | .42128 | .833 |
| Fp | .11122 | .941 | 53 | 0/1 | .40681 | .817 |
| F2 | .31812 | .706 | 49 | 0/5 | .40681 | .817 |
| F2+GA3 | .27482 | .726 | 49 | 0/5 | .32123 | .817 |
| zero | .43898 | undefined | 0 | none | .48089 | undefined |

**GA2 secondaries** are nine BF16 additions only. (F2+GA3) − F0
−0.10006 [−0.18913, +0.00294] includes zero. (F2+GA3) − zero
−0.15966 [−0.60543, −0.15238]. All nine resolved slower (median
+61.75%): every nonzero method hits nine, no gain calls. No GA2
removal estimate. **No enablement.**

**Protocol.** E89 `b6a66ca3a62`, evaluator `tools/eval11/transfer.sh
launch timed L14 1`, E90 `82213df24bb` before E91 `fce8dfd0999` and
E92 `bebb8b04af3`. `graph/eval11/l14-trace.json:device,windows,batches`,
`notes/codex-eval11.md:E92`: eight locked MI300X, gfx942 304 CU,
M3000100, 750 W, HIP 70226015, SCLK/MCLK 131–132/900 MHz at boundaries,
23 batches, nine same-GPU repeats; first acquisition scored. Only at
public reveal after the W witness, `cpu python3 -B -m tcov11.results
L14 bebb8b04af3 --write --ledger`. `tools/tcov11/results.py:report,replay`
checked origin freezes, chronology, labels, arm projections and paired
comparisons against E92 `graph/eval11/l14-score.json` `2961b38ce533…`.
`graph/edits/codex-tcov11-l14-observed.json:measured_delta` `ad3f3f37cbc2…`.
