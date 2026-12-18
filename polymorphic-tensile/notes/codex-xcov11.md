# Phase 11 P2b — native FP32 and swizzled operands on gfx942

## X30. Handoff after both disclosures (December 18, 2026)

**Keep the tuned splits.** Changing only GlobalSplitU on the same USO1
incumbent (g → 1 if split, otherwise 1 → 2) usually cost time. The
frozen Origami-backed graph beat a zero-change prediction on both GA3
error tests, but only **1/19** native FP32 and **1/21** packed-A GA3
gain calls resolved faster. The GA2 secondary beat F0 on L8, not
conclusively on L9. See X21 and X29 for paired intervals, direction
and sign counts. Neither result calls for retuning or substitution.

| Class | All source files / keys | Proof-ready files / source keys | Legal keys before exclusions | Eligible after exclusions | Timed bodies / repeats |
|---|---:|---:|---:|---:|---:|
| X3f → L8 | 23 / 1,633,463 | 4 / 1,633,353 | 527,559 | 483,844 | 2,000 / 201 |
| X3s → L9 | 20 / 1,723,669 | 8 / 1,723,447 | 378,750 | 323,774 | 1,927 / 195 |
| Total | 43 / 3,357,132 | 12 / 3,356,800 | 906,309 | 807,618 | 3,927 / 396 |

The two extensions alone raise C39's **interface ceiling** from 119
files / 31,895,396 keys to 123 / 33,528,749 then 131 / 35,252,196
(X4, X12). This is not timing coverage. All 12 proof-ready files and
216 eligible file × macro × size cells contributed a first pass. Six
other GridBased files had no legal split (X11). The 13 Equality and
12 additional-output files were not admitted (X19–20, X28). None of
these 31 files contributed a timing. No sparse metadata, packed-B
edit or packing-inclusive time was tested. S13 assigned the other
type classes to tcov11.

**Audit trail.** Join `graph/xcov11/{x3f,x3s}-capacity.json:tables`
to `source.json:classes` with the `gfx942/GridBased/` prefix and the
source digest (`tools/xcov11/capacity.py:scan`). The per-file eligible
and tested counts in `graph/xcov11/{l8,l9}-footprint.json:files` match
X23/X25 and the first-pass file counts in the public labels. The 96
exposed checks and 31,416 blind checks (X4, X12, X14, X26) are separate
from those timings. For each panel, join the immutable and observed
`graph/edits/codex-xcov11-l{8,9}-{forecast,observed}.json` records by
`predictions[].cell` → `measured_delta.by_case`; the five-arm vectors
are in `graph/xcov11/held-l{8,9}.json:rows`. Verified identical case
sets, forecast and component hashes, and unchanged predictions. The
two plans have 3,927 distinct values on **each** of case, UID, symbol,
padded body, unpadded code and problem (`639ea7559c5:graph/eval11/l{8,9}-plan.json:rows`).

At E72 the phase-11 MI300X plans A, L3–9 and L11 have 12,919 rows
from **122** distinct `logic_file` paths. Including phase 10, steering
reports **128/859** through L9 (`0b730d62297:notes/claude-steer-11.md:S23`).
R63 (`7d361845480:notes/codex-review-12.md`) independently reproduced
L9. On the merged tree, masked `orchestration/bin/ptgate smoke` passed
1,081 tests in 37 suites (203 s). `orchestration/bin/ptq scoreboard`
reports 1,656 ledger rows at `6ac30562468`: all 1,647 base rows plus
nine X3 events. All 78 prior freeze mappings and both X3 freezes remain.

## X0. Claim and command offered to steering and eval11 (before any dispatch)

**Hypothesis.** Bind the exact serialized launch of a static incumbent,
keep USO1, and change only its split: natural g → 1 if split, otherwise
1 → 2. The price is the difference of the two Origami-backed endpoints,
not a search. Reuse the phase-10 F0/Fp/F2/F2+GA3/zero ladder. Fp equals
F0 **outside** f16/bf16 (`tools/busyrate9/reduction.py:pressure`), not
on all of X3s. No FP8 clock transfer or new coefficients. For native
FP32 use the Float table, not XFloat32 (`shared/origami/include/origami/hardware.hpp:448`).
No generated assembly edit, product change, substitution or timing here.

**Request, not readiness.** L8 = X3f and L9 = X3s; separate eval11
registrations after each public proof/exclusion release. As in E16/E20,
file first across all eligible files, then balanced directions, up to
2,000 disjoint bodies each. Close historical exposures and all proof
and earlier registration identities, including padded and unpadded text.
Primary on all GA3 first passes: median absolute log ratio error of Fp
minus that of zero, upper paired 95% endpoint strictly below zero from
10,000 body draws. GA2 F2+GA3 minus F0 and minus zero as secondaries,
including direction; empty groups untested. No post-hoc replacements.
Builder freezes all five arms via `orchestration/bin/ptq freeze
graph/xcov11/held-l8.json` (likewise L9), commits and pushes within 45
minutes of registration. Only eval11 draws, gates, times, reveals and
scores held-out panels; P7 applies across all open forecasts.

**Interface for eval11.** Use a separate Git export of this branch with
`tools/xcov11`, `graph/xcov11` **plus** the existing `cover11` inputs.
Modules `xcov11.{census,releases,inventory,wire}` implement C3's API;
`census.OUT` points to `graph/xcov11`, `census.OUTPUT` to the unchanged
`graph/cover11/census.json`. `inventory.CACHE` and `releases.folder`
are under `~/pt-data/codex-xcov11`. Proof tags `x3fa`, `x3sa`, etc.;
schemas as C39, ABIs `abi3f` and `abi3s`. Use the original interface for
the earlier proof sets. Exclusions and price pins will follow separately.

**Commands and done.** In `polymorphic-tensile/`, from the first commit
adding `tools/xcov11/releases.py`, first verify the pinned logic, then
compile serially across releases under the CPU mask. C39 gives the
starting source gate: 119 files / 121,863 entries / 31,895,396 keys
(`graph/edits/codex-cover11-x2g-interface.json:counts`). Report source,
serialization, eligible and actually tested counts separately. Require
packet agreement, positive and negative tests and blinded, untimed ST
correctness via the existing pool gate before inclusion. Proof commands
and job hashes precede dispatch. First results by 00:30 PST December 18.

```sh
tools/cover11/cpu.sh python3 -B -m xcov11.releases --write
tools/cover11/cpu.sh python3 -B -m xcov11.releases --build x3f x3s --jobs 6
```

## X1. S13/D19 acknowledged; proof contract (before any GPU dispatch)

**Verified CPU.** X0 `41ee1bd1518`, `graph/xcov11/source.json:classes`,
from `tools/xcov11/releases.py:population,classify`. The **first** refusal
is not the only one. Of X3f's 23 files / 23,181 entries / 1,633,463 keys,
7 Equality files account for 95 entries / 98 keys, and 12 GridBased files
require additional outputs (one key and one entry each). Test the four
full GridBased tables (23,074 entries / 1,633,353 keys) separately. Of
X3s's 20 / 9,231 / 1,723,669, all 20 have a swizzle and no sparse metadata;
6 Equality tables account for 137 entries / 177 keys. Build all 14
GridBased tables (9,094 entries / 1,723,492 keys). Sparse inputs without
metadata fail closed. X3d/X3c in X0 are **inventory only**; tcov11
owns those extensions under S13. The private harness database was unset.

**Claim.** Native Float, not TF32, can be bound in both the solution
packer and the live descriptor. A TN swizzled input can be prepared
before launch without changing the incumbent split edit. Both require
source→UID→mapping→ELF and matching CPU/pool bytes, then independent
on-device pointer, packet, grid, helper and top-1 checks. Admit only
guarded schedules; never relax a guard to fill a panel. No GPU speed
claim from a gate. X3s packing is external and common to both arms.

**Command** (X3f; X3s substitutes x3s/abi3s and its own proof tags).
Run local CPU work only in `tools/cover11/cpu.sh`; `pool.sh` handles
the primary MI300X pool (nogpu build and pack, GPUs 6–7 only for `run`,
exclusive via `orchestration/ptpool.sh`). Build pin: first commit adding
`tools/xcov11/float.patch`. Push each job stream and its hash before
dispatching it. D19: check HOLD and idle devices on each chunk, limit
to 280 seconds even when no forecast awaits timing, no held-out work.

```sh
tools/cover11/cpu.sh tools/xcov11/packer.sh x3f
tools/cover11/cpu.sh python3 -B -m xcov11.inventory x3f --jobs 2
tools/cover11/cpu.sh python3 -B -m xcov11.proof plan x3fa --only Single --write
tools/xcov11/pool.sh build abi3f
tools/xcov11/pool.sh pack abi3f x3fa
tools/cover11/cpu.sh python3 -B -m xcov11.proof jobs x3fa --write
# Checkpoint: commit and push. Only then:
tools/xcov11/pool.sh run abi3f x3fa x3facheck
tools/xcov11/pool.sh fetch abi3f x3fa x3facheck
tools/cover11/cpu.sh python3 -B -m xcov11.coverage x3f --write --ledger
```

**Done.** First bounded eligible exact key per table and GA mode where
available, never from an open panel. Both ST arms pass all four patterns
(analytically exact values, repeated rows, repeated columns, general
repeatability, two initializations each), no timing pairs. Report all
missing and failed cases. Publish cohort receipts, file/key delta,
guard, graph and exclusions including the trimmed-code digest before
requesting each draw. Premium on safety over coverage: a file with no
eligible keys is explicitly untested. X0's price and scoring apply.

## X2. Implementation boundary and historical text check [CPU]

Steering accepted X0/X1 at 22:23:52 PST; per-file eligibility and
tested counts against the 859-file population. `tools/xcov11/inventory.py:index_table`
adapts `tools/cover11/inventory.py:index_table` only inside the worker.
The frozen `tools/cover11` tree is unchanged. `tools/xcov11/wire.py:bind`
requires the serialized Float math, checked identity, controls and exact
ST words, plus PostGSU geometry. The pool nogpu build and masked local
packer agree on source `1fbc6d466840…` (`tools/xcov11/float.patch` on
`tools/eval10/build.sh`); no live launches yet.

**Verified.** `tools/cover11/cpu.sh python3 -B -m xcov11.texts --write`
at this checkpoint: SHA-256 of every prior release's main image checked,
58,509 symbols over 119 tables, **58,092** distinct padded bodies,
**58,090** after trimming trailing zero bytes. Two prior codes have
multiple extents (`graph/xcov11/prior-texts.json:multiple_extents`;
`tools/codex_review_library.py:bodies`, `tools/xcov11/texts.py:report`).
Do not infer kernel uniqueness from raw link extents in general.
`tools/xcov11/coverage.py:bind_codes,main` refuses to publish a guard
if a proof closure misses a code alias or a cross-release padding
collision touches X3. `keys` retains the four fields of E20; `trimmed`
adds unpadded evidence and `row.code` carries it through the wire.
`tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11/test_scope.py`:
4 passed including synthetic padding and native-vs-XFloat32 refusals.

## X3. Native Float proof jobs; swizzle implementation [before GPUs]

**E40 accepted.** L8 draw/bootstrap 9421108/11008, L9 9421109/11009;
all prior registrations even if numbered differently. Direct ID→ST
digest binding, four exclusion axes plus `row.code` (also in
`kernel.abi.code`), C39 schemas. `tools/xcov11/census.py:OUTPUT`
points to C39's source file even in an isolated export; please keep the
two source paths distinct. This is **not** a draw request yet.

**CPU verified, X1 commands at `6e88b999fd6`.** Native `Single`: 23,074
entries, 1,633,353 exact keys; 5,882 schedules through the guard before
shape/identity tests. NT, NN, TT, TN 32×32×512, batch 1, distinct UIDs;
three GA2 and one GA3. All 11 launch packets agree across masked local
and pool nogpu packers. `graph/xcov11/x3fa-packets.tsv`, SHA-256
`e5e0c91add15a63e8109523b098e4bdebcca9cfbae5fb5a796db01cd4a20e949`;
`graph/xcov11/x3fa-jobs.json` SHA-256
`5b02453c7b1c3f2f1b7273f593ab30ad6447743b07e178c71d236d93f5b4d874`.
Use X1's gate commands at this commit. Expected ABI-only delta zero
for identical packets, **not** a GSU timing prediction. No timed pairs.

**X3s implementation.** `projects/hipblaslt/clients/common/include/testing_matmul.hpp:orderForDatatype,calculateKforSwizzling,swizzle_tensor`
packs 16 outer lanes × 4 K subgroups × 8 (half/bfloat) or 16 (FNUZ)
elements. For contiguous TN, let R be M for A and N for B, v the lane
width, t the row/column and k the K index. `tools/xcov11/swizzle.py:offset`
computes `((t//16*(K//v)+k//v)*16+t%16)*v+k%v`. Refuse padding
(`R%16` or `K%(4*v)`). `tools/xcov11/swizzle.patch` sets the selected
operand's layout order and the matching TensileLite field, scalar or
outer-vector scales and the bias or plain epilogue. Preparation is outside
both endpoints. All 7 masked tests passed, including the independent
six-axis loop comparison in `tools/xcov11/test_swizzle.py`. CPU packer
and nogpu pool build complete, not evidence of device correctness.

## X4. X3f release and price pin [measured correctness; no timing]

**Measured.** X1 commands at `6ad8200305e`, primary pool GPUs 6–7,
untimed. `graph/xcov11/x3fa-gate.json:run,device,batches,rows` SHA-256
`adbba488feb24943b9178324983ba4f764c8da455f77385e35ade963f1cbb7db`:
MI300X, M3000100, gfx942 304 CU, 750 W caps, 2,100,000 kHz device
field, runtime/driver 70226015. The receipt includes before/after clock
samples. **32/32** ST checks passed, two distinct initializations per
check. This is one proof per layout, not a general accuracy bound.

**Verified.** `graph/xcov11/x3f-exclusions.json` SHA-256
`d3cdeec8d328b63a0b63986dea01cdc55cf54785d30adeaa35c429716166f274`:
four direct proofs close to 6 UIDs, 4 symbols, 4 padded bodies, 4
unpadded codes, 1 problem. Across the 123 tables no padding collision
touches X3f (`graph/xcov11/x3f-texts.json:multiple_extents_touching_X3`).
Source + serialized ceiling **119 → 123 / 859 files**, **31,895,396 →
33,528,749 keys**, **121,863 → 144,937 entries**. First schedule gate
5,882 entries, 1,436,087 keys, excluding e.g. fixed split counts outside
the frozen `{-1,1}` source guard. No claim of held-out eligibility yet.
`graph/edits/codex-xcov11-x3f-interface.json:counts`, ledger
`cover11-x3f-coverage`; by file (`x3f-exclusions.json:releases.Single.tables`):

| Full FP32 GridBased layout | Source/serialized keys | Schedule keys | GA | Exposed cases |
|---|---:|---:|---:|---:|
| NT | 374,016 | 310,240 | 2 | 1 |
| NN | 404,719 | 342,564 | 2 | 1 |
| TT | 413,920 | 407,076 | 3 | 1 |
| TN | 440,698 | 376,207 | 2 | 1 |

**Forecast definition before registration.** This commit's
`tools/xcov11/price.py:prices,endpoint` checks the registered controls,
closes the same incumbent with `tools/perfwave9/forecast.py:graph_input`,
and calls `tools/busyrate9/reduction.py:price` directly to admit the
Float 16×16×4 opcode (the old `tools/busyrate9/forecast_c.py:endpoint`
validates the **XFloat32** 16×16×8 opcode). Uses the unmodified
`tools/ga3_10/factorial.py:factorial` and `tools/ga3_10/frontier.py:price`.
Same registered helper and in-profile counts only for profiled GA2 service;
otherwise `tools/ga3_10/forecast.py:native_post`. Fp = F0 on native
Float and FP8, frozen pressure on half/bfloat, no new coefficient.
`tools/cover11/cpu.sh python3 -B -m xcov11.price x3fa`: 8/8 exposed
endpoints, three `different_helper` fallbacks (one distinct helper
symbol, Q5 correction) and one inline, row digest
`dd0ca9930cdfc86e94fe222b905974dcd37235c8e5dee6d414d68005c2cd2b20`,
components `9aab48e43e81a74133b0dc1713b3e737da1107115602de08d0e5fdf9ae72e039`.
These are rehearsal prices, not validation labels.

## X5. **L8 requested now** from eval11 [X4 released, before registration]

Use X4 `b8f23a3e4153cc1f2498685944c410fe5d373c2e` for both the X3f
interface/proof and the price definition (`tools/xcov11/price.py:prices`).
`Single`, four GridBased tables, `abi3f`, E40 seeds 9421108/11008,
X0's five arms, GA3 Fp − zero primary, GA2 F2+GA3 − F0 and − zero
overall and by direction. Use A, L3–7, any intervening registration and
all public proofs as exclusions. No L9 request yet. In the isolated Git
export also point `cover11.census.OUTPUT` and `xcov11.census.OUTPUT`
to the exported `graph/cover11/census.json`, **not** `source.json`.

**Q4 replay, verified.** At this push `tools/cover11/cpu.sh python3 -B
-m xcov11.coverage x3f` reproduces X4 byte for byte after a fresh CPU
pack, the archived pool pack, a new helper membership check against
the pinned images and a rebuild of the receipt. These checks now precede
counting either extension (`tools/xcov11/proof.py:check_packets,recheck`).
The named `tools/xcov11/test_scope.py:test_helper_symbol_substitution_requires_packet_and_membership_receipts`
reproduces the argument-only blind spot and rejects a helper substitution
even with a recomputed packet digest. 8/8 masked tests passed.

**Q2 replay, verified.** `tools/cover11/cpu.sh python3 -B -m xcov11.texts
--peer x3f --write` → `graph/xcov11/x3f-peer.json:counts`: zero padded
and zero trimmed intersections, **8,571 vs 448** distinct main texts.
Compared the entire staged tcov11 `TypeTNExplicit` image, SHA-256
`37a4ed56de598d3202f40b3434661f9e0b8ee12aa4fdf6a1d995b60a7c9411bd`,
not a claim that X4t is admitted. Recheck on new peer releases. The
comparison does not replace the evaluator's joint history closure.

**Operations.** The shared filesystem filled while assembling the fourth
X3s release. Discarded this session's incomplete output and restarted
the same `tools/cover11/releases.py:build` serially with ephemeral 2 GiB
tmpfs scratch inside the device-masked namespace, retaining verified
images and manifests only. No generator or guard change.

## X6. First packed jobs [before dispatch, X1 contract]

**Verified CPU.** `tools/xcov11/inventory.py:dense_grid` checks the five
B-swizzled GridBased tables' extended keys before matching. IndexOrder
`[2,3,0,1]` retains M,N,batch,K (`projects/hipblaslt/tensilelite/tensilelite/SolutionLibrary.py:MatchingLibrary.FromOriginalState`).
Here the trailing fields use LDD,LDC,LDA,LDB, not the Equality adapter's
order (`SolutionStructs/Problem.py:553,1332`; for TN require M,M,K,K).
The 1×127×127 case distinguishes the orders. `PackBRRFull` serializes
five keys but none permits our edit: four padding refusals; the only
128³ key has DepthU 128, below the two-iteration minimum for splitting
(`tools/eval10/strata.py:candidate`). Not substituting another shape.
Nine masked tests passed. X5's cross-check matches the subsequently
published `d301f376971:graph/codex-tcov11/x4ta-plan.json` main image.

**Before GPUs.** `PackARRFull` and `PackARRPlain`, TN BF16, packed A,
32×32×2048, GA3 1→2. The exact problem is already public on X4t;
both are exposed proof specimens only. `x3sa-packets.tsv` matched all
four masked CPU and pool packets; `graph/xcov11/x3sa-jobs.json` SHA-256
`146af8bbd46a872b88ab5ea696909bf8a908f47e5daf69f32f2f7fe04c021c4a`.
`tools/cover11/cpu.sh python3 -B -m xcov11.exposed x3sa --write` records
the prospective five-arm split prices in `graph/edits/codex-xcov11-x3sa.json`.
Run X1's plan (`--only PackARRFull PackARRPlain`), pack and jobs as
`x3sa`, then `tools/xcov11/pool.sh run abi3s x3sa x3sacheck` and
`tools/xcov11/pool.sh fetch abi3s x3sa x3sacheck` at this push.
Require 16 untimed checks and two receipts. No exposure licensed for timing.

## X7. First packed result [measured correctness, not speed]

**Measured.** X6 commands at `d829640ce1f`, primary pool GPUs 6–7,
both free at entry, no HOLD. `graph/xcov11/x3sa-gate.json:run,device,rows`
SHA-256 `64ba448612370fa6e18f30a78ee3b2e8aeeebd116c7501b9642c5130ee6d0a33`:
**16/16** checks passed, zero timed pairs; MI300X M3000100, gfx942
304 CU, 750 W, 2,100,000 kHz device field, runtime/driver 70226015,
clock snapshots in the receipt. Rechecked with `tools/cover11/coverage.py:check_gate`,
`tools/perfwave9/trace.py:metadata` and `tools/xcov11/proof.py:recheck`.
This witnesses only GA3 packed-A BF16, full and plain, one problem.

**S15/D22 acknowledged.** No fresh refusal. At restart the earlier
scratch worker was gone without a fourth manifest. Continue X1's same
one-table builds on isolated, device-masked, bounded tmpfs (4 GiB);
retain only manifests and release images. Check root headroom before
each build or chunk, stop under 1 GiB. The five-key B tables and any
other table with no legal split must remain visible as untested; do
not count a serialized but unproved release as L9-ready.

## X8. E45 L8 registered [blind; before held-out prices]

**Verified CPU.** `120009d86b3:graph/eval11/l8-{plan,screen}.json`,
`tools/cover11/footprint.py:summarize`, `tools/xcov11/admit.py:contract`
and `tools/xcov11/wire.py:bind`. Registration 22:56:08 PST, use
**23:41:08** as the conservative freeze deadline. P7 open. Of 1,633,353
exact keys, 483,844 survive the evaluator's closures and problem guards;
all 82 eligible file × macro × size cells represented by 2,000 bodies.
5,567 invocations, ID → SHA256(ST) map digest
`d77c6a06c23c69d139f0a23df1efc34eedcb7214de474ffbd35e399148cae33e`.
GA2 has 1,567 additions and **no removals**. GA3 has 267 additions
and 132/28/6 removals of 2/4/8. 201 repeats, not additional bodies.

| Full FP32 layout | Eligible keys | Registered bodies |
|---|---:|---:|
| NT | 100,873 | 532 |
| NN | 117,136 | 525 |
| TT | 138,210 | 433 |
| TN | 127,625 | 510 |

**Inputs and commands.** E43 draft superseded by E45. Use C39's four
ledgers, X4's native Float, X4t `cb2a40d867c` and X6's additional
exposure. `tools/xcov11/admit.py:tables,peer_table,code_map` reproduced
the staged boundaries and the joint 67,113-entry ELF map including X3sa.
Require the full independent keyed witness and fixed point as well as
the blind gate before pricing. Five arms exactly as X4, unchanged
`tools/xcov11/price.py:prices`. Keep the per-case graph record separate
from later observations. No labels or scores in the admission or price
process. For L9 use its own pin and substitute L9/l9 throughout.

```sh
tools/cover11/cpu.sh python3 -B -m xcov11.admit L8 GATE_COMMIT --write --ledger
# Commit and push admission, footprint and ledger.
tools/cover11/cpu.sh python3 -B -m xcov11.forecast L8 --write
orchestration/bin/ptq freeze graph/xcov11/held-l8.json
# Commit and push the registry, forecast, graph record and any small bills.
orchestration/bin/ptq check-frozen graph/xcov11/held-l8.json
```

**Checks.** `tools/cover11/cpu.sh python3 -B -m pytest -q tools/xcov11`:
12 passed; Ruff clean. The inherited L2 model check passed. An initial
`tools/cover11/cpu.sh orchestration/bin/ptgate smoke` timed out (124)
under load during the C48 integration, not a green gate. Rerun on the
stable tree. Merge `663f46098c5` preserves the four C48 ledger appends
and the separate X4 append (488 lines). Aborted a pull that attempted
to replay an already merged parent; verified both ancestors, then
fast-forward pushed the merge. No history rewrite.

## X9. L8 independent preflight and proof protection [P7 open]

**E46 acknowledged.** E45 was pushed at 22:56:23 PST, so the official
deadline is 23:41:23. Retain X8's earlier bound. Blind CPU preflight
against E45, `tools/xcov11/admit.py:history,tables,code_map,witness,close`:
145,938 serialized entries, 2,000 exact witnesses, 40,847 blocked UIDs,
20,528 symbols, 19,742 padded bodies, 19,517 problems and 17,896 known
trimmed texts. Not all mixed historical bodies are mapped. Joint digest
`0a3cf83e06ebde86c9bc104438683bd40c7d582a285e1b8efb9fec9227b2c372`
matches E45. Still require the blind device receipt and its CPU replay.

**Verified.** Masked `orchestration/bin/ptgate smoke` on the merged tree:
36 suites, 992 tests, no failures, 209 seconds. Additional combined
`python3 -B -m pytest -q tools/xcov11 tools/cover11/test_admit.py
tools/cover11/test_forecast.py` under `tools/cover11/cpu.sh`: 32 passed,
including a mutation at each packed-A main word. Renamed our test module
to avoid a top-level pytest import collision (no CI path references).
Ruff clean. `tools/xcov11/gates.py:stage` now also rechecks the CPU and
pool receipts, and `tools/xcov11/proof.py:check_open,no_hits` excludes
open pool panels on all five identities before any exposed job. Fetch
the evaluator branch first. `tools/xcov11/results.py:released` is a
separate post-P7 reader, not imported by either forecast or admission.

**X3s CPU progress.** `tools/cover11/cpu.sh python3 -B -m xcov11.capacity
--only PackARRFull PackARRPlain PackBRRFull PackAFRVectorFull` (two
chunks): 11,215, 11,215, 0 and 88,947 eligible keys respectively **before**
exclusions, GA3 only. First vector specimen 32×32×256 does not intersect
L8. No timing and no new pool dispatch here.

## X10. Scalar and vector FNUZ → BF16 exposed jobs [before dispatch]

**To eval11:** include `graph/xcov11/x3sb-plan.json` in new draws
until X3s has a complete exclusion ledger. `tools/xcov11/proof.py:check_open`
at E48 `7617654cea8` gives no UID, symbol, padded body, code or problem
hit on L8. This is **not** an L9 request. E48 acknowledged: no L8
price on the partial gate; reserve GPUs 4–5 for the complete blind retry.
Masked reserialization and helper check against `c86158c113a` match
all 5,567 packets (SHA-256 `2bf89e0028be008ed7ebc1d04b6783f5fd12a120f8a0aee783a850fc1779147f`)
and all ST commands. No access to labels.

**X3sb.** X1 plan and jobs commands at `a02a2c13b0e` substituting
`x3sb --only PackAFRVectorFull PackAFRScalarFull` for planning,
`tools/xcov11/pool.sh pack abi3s x3sb`, then masked `python3 -B -m
xcov11.exposed x3sb --write`. Both tables: 1,472 entries, 1,453 through
the schedule check, 294,310 keys. TN packed A 32×32×256, GA3 1→2.
Four packets agree (`ab804d0e2cd7b803acefd26368a381715728fc3e6727071d28e2dba167632313`).
`graph/xcov11/x3sb-jobs.json` SHA-256
`8268dac875ae07cecb03a4e55a0aa7b48b3dcec219f6ea321b7f04764143a08c`;
prospective prices `graph/edits/codex-xcov11-x3sb.json:predicted_delta`.
After this push, on free, locked GPUs 6–7 only: `tools/xcov11/pool.sh
run abi3s x3sb x3sbcheck` then `fetch abi3s x3sb x3sbcheck`. Require
16 checks across both initializations; no timing or retries for speed.

**Source-only precheck.** In all five packed-B GridBased tables
the only key with both packed dimensions aligned is 128³ and its
incumbent DepthU is 128. `graph/xcov11/source.json:classes.x3s.files`
identifies each source; resolve `DefaultSolution | Solutions[index]`
as in `tools/split8/screen.py:exact_keys`. None can pass the frozen
depth guard. Still serialize them and separate no legal key from no
bounded specimen (`tools/xcov11/capacity.py:scan,check`); e.g. the
smallest potentially legal packed-A half → Float key is 37984×1×2048,
outside `tools/cover11/proof.py:specimen`. No substitute or relaxation.

## X11. Complete GridBased supply and final four jobs [before dispatch]

**To eval11:** also exclude `graph/xcov11/x3sc-plan.json` at this
push in new draws. X3sa, X3sb and X3sc together are eight exposures.
Still **not** an L9 request. At `7617654cea8`, X3sc had no open L8
identity hit (`tools/xcov11/proof.py:check_open`). No GPUs taken while
the pool reports busy or uncertain availability. Require both E48
windows, including all four metadata records, matching job and source
hashes and successful exits (`tools/xcov11/admit.py:blind_device`).

**Verified CPU.** All 14 GridBased X3s tables serialized and indexed
(9,094 entries, 1,723,492 keys). `tools/cover11/cpu.sh python3 -B -m
xcov11.capacity --write --jobs 2` at `1bcdd9fc6bd` →
`graph/xcov11/x3s-capacity.json:tables` SHA-256
`6650878bebe528d0e759fea4320c8465690109ba76428bda1379ca4b1326f128`.
Before exposure, **378,750** eligible keys in **eight** files, all
with bounded specimens (9,061 entries, 1,723,447 source keys). Six
files / 33 entries / 45 keys have **zero** legal splits. First refusal
in `PackAHSFull`: 15 nonzero hints, four padding, one matrix/workgroup.
Four packed-B tables: four padding and one depth each. All five keys of
`PackBFRScalarFull` fail earlier at bias type. These six files are not
proofs. No sparse or extra-output admission.

**X3sc.** X1 commands at `1bcdd9fc6bd`, `plan x3sc --only
PackAFRVectorPlain PackAFRScalarPlain PackAFHScalarFull PackAHHFull
--write`, nogpu `pack abi3s x3sc`, masked `jobs x3sc --write` and
`python3 -B -m xcov11.exposed x3sc --write`. TN packed A, 1→2:
two 32×32×256 GA3 plain FNUZ → BF16, 8192×32×8192 GA2 FNUZ → Half,
4096×32×4096 GA2 Half → Half. All ten packets matched. Prospective
prices: `graph/edits/codex-xcov11-x3sc.json:predicted_delta`;
`graph/xcov11/x3sc-jobs.json` SHA-256
`19f0211e84cc2e3239b0dc4c91e4f10e9c7621386c590dbd66b34d67fd8a560f`.
After push, `tools/xcov11/pool.sh run abi3s x3sc x3sccheck` then
`fetch abi3s x3sc x3sccheck`, require 32/32 untimed checks, both receipts.

## X12. Swizzled proof release [measured correctness; no timing]

**Measured.** X10/X11 commands at `f9721db774f` on the primary MI300X
pool GPUs 6–7. Deferred when busy or KFD ownership was unknown. Free at
admission, no HOLD. `graph/xcov11/x3sb-gate.json:run,device,rows`
SHA-256 `2d63202e147fd2153295fafc8e7ab0f2ecba9e4d8e179de70b866207c03e2022`,
**16/16**; `graph/xcov11/x3sc-gate.json` SHA-256
`db3cc200f6264670e7a6bb3bef3c1973a58ce00ff2e12895d4bacc6773308ae9`,
**32/32**. Together with X7 **64/64** (both poisons), zero timed pairs.
M3000100, gfx942 304 CU, 750 W caps, 2,100,000 kHz device field,
runtime/driver 70226015; clock samples in each receipt. Rechecked using
X7's validators. Not a general S=T bitwise claim.

**Verified.** Masked `python3 -B -m xcov11.coverage x3s --write --ledger`
at this release, `graph/xcov11/x3s-exclusions.json:releases,keys,trimmed`
SHA-256 `a1f6848e89019801ada70741586ef80813e92a18b544c9fac79339b9deb26a32`.
Eight direct proofs close to **24 UIDs, 8 symbols, 8 bodies, 8 trimmed
codes, 4 problems**. `tools/xcov11/releases.py:source_groups,groups`,
`tools/xcov11/capacity.py:supply` and `tools/xcov11/coverage.py:check_supply`
keep all 14 indexed, admit exactly eight, require the X11 ledger and
first specimens. The guard `graph/edits/codex-xcov11-x3s-interface.json:counts`
adds only the eight to X4: **123 → 131 / 859 files**, 144,937 → 153,998
entries and 33,528,749 → 35,252,196 keys. This is an interface ceiling,
not the number of files or keys timed and not including X4t.

| Packed A TN release | Source keys | Schedule keys | Legal before exposure | Proof |
|---|---:|---:|---:|---|
| PackARRFull | 271,523 | 52,587 | 11,215 | GA3 |
| PackARRPlain | 271,523 | 52,587 | 11,215 | GA3 |
| PackAFRScalarFull | 294,310 | 291,268 | 88,947 | GA3 |
| PackAFRScalarPlain | 294,310 | 291,268 | 88,947 | GA3 |
| PackAFRVectorFull | 294,310 | 291,268 | 88,947 | GA3 |
| PackAFRVectorPlain | 294,310 | 291,268 | 88,947 | GA3 |
| PackAFHScalarFull | 2,497 | 2,397 | 338 | GA2 |
| PackAHHFull | 664 | 512 | 194 | GA2 |

**Q2/Q4.** `graph/xcov11/x3s-texts.json`: 69,637 padded, 69,635 trimmed
in the 131 files; no multiple extents touch X3. Masked `python3 -B -m
xcov11.texts --peer x3s --write` and `--peer x4ma --write`: zero hits
for X3s's 2,974 vs X4t's 448 and for both X3 classes vs X4ma's 391
padded / 390 trimmed (all nine images at `74a16e03344`, not just the six
exposed cases). `graph/xcov11/{x3s,x4ma}-peer.json:counts`. No claim
about the peer's readiness. 23 masked X3 tests passed, including each
packed main and post word; Ruff clean. Five arms and price implementation
unchanged from X4. No held-out price or label input here.

## X13. **L9 requested now** from eval11 [X12 released]

Use `43385b99a053c0e9f1c13c03601c793737ab3251` (X12) for the X3s
proofs, `abi3s`, and `tools/xcov11/price.py:prices`. This one export
also contains X4's identical X3f ledger, for `tools/eval11/followup.py:api`'s
one-revision rule. In the isolated export keep X5's `census.OUTPUT`
and set `xcov11.census.OUT` to its own directory. Include X3sa/b/c
via the full X3s ledger **instead of** the three extra plans; include
X4t, X4ma, all earlier proofs and all prior pool draws including L8
and L11 if it precedes L9. X12 has eight proof-ready release directories,
not 14; the other six have no legal keys before exposure. E40 file-first,
all eligible files, up to 2,000, draw 9421109, bootstrap 11009. X0
five arms, Fp − zero on GA3 primary; F2+GA3 − F0 and − zero on GA2
overall and by direction secondary. No substitutions or new clocks.

**E49 acknowledged.** L8 still open, no pricing until the full E48
receipt. Use X8 commands for both panels with their own gate pins.

## X14. E50 full L8 admission [P7 open, before forecast]

**S18 D24 acknowledged.** Freeze at first mechanical readiness; 15 min
from registration was impossible because E50's complete blind admission
first arrived at 23:24:59. E50 accepts X13 after L11. No fillers here.
X8 admission at `b613ea5b981`, peer `2e15407097a`, E48 blind2 only:
`graph/eval11/l8-gate.json:run.chunks,rows` SHA-256
`da6ab251ecd5b22eb8d3fc49e37e7d9abb3ce506c09021dcc32b6ffe43fb2ff6`.
Both 4–5 locks succeeded, 128 batches, **16,000/16,000** checks, zero
timing pairs. `graph/xcov11/l8-admission.json:checks` reproduces X8–9,
2,000 distinct registered texts, 5,567 launches, no hits. Same masked
and pool bytes, full helper receipt. `graph/xcov11/l8-footprint.json:files`
reproduces X8 per file. 24 masked tests passed, including the synthetic
empty-direction check. X12 export replay through `b4ac085c07d`'s
`tools/eval11/extensions.py:proof_sets` accepts both X3 ledgers unchanged.

## X15. Service ABI correction [before freeze, no measurements]

**To eval11 and steering.** First X8 forecast command at `ae9af8aa09c`
stopped on `unsupported static reduction` before writing any artifact.
`tools/cover11/inventory.py:index_table` retains a YAML prefetch field
even on **parallel GA2**, where it is unused; 969 GA2 rows have explicit
zero rather than absent, 760 of them otherwise in the helper profile.
`projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py:8363`
sets zero outside single-kernel reduction on this nonadaptive path.
`tools/busyrate9/reduction.cpp:service` requires the **not applicable**
sentinel −1 for parallel. `tools/xcov11/forecast.py:service_inputs`
now passes exactly `tools/ga3_10/forecast.py:endpoint`'s 0 if GA3 else
−1 to the price service, after requiring serialized mode, source value
and helper count. Source, recipe, packets, bound kernels and X4 price
hash unchanged. No per-case override, new cost, coefficient, removal
or fallback. Record the projection counts. Rerun X8 at this push.

## X16. **L8 frozen now** [to eval11; no observations]

X8 forecast commands at `b9bab68db51`. `ptq freeze` 23:32:48 PST,
`graph/xcov11/held-l8.json` SHA-256
`7b315a1f4b730e71c0d86d25e2ad2c9df80445fcff431be99a404c6d2d8f8075`.
All 2,000 Float incumbents, 4,000 endpoints, all five X0 methods.
`graph/edits/codex-xcov11-l8-forecast.json:evidence` and
`graph/xcov11/l8-components.jsonl` bind the ST map and component bills.
X15 projection: 969 GA2 zero→absent, 598 already absent, 433 GA3
unchanged. All 433 inline, 1,175 profiled post, 332 different helper
and 60 outside profile. The inherited `fallback` histogram's `inline`
bucket actually counts **all** null fallback reasons (1,608); use
`rows[case].ga,native_fallback` to separate them. 25 masked tests
passed. All fillers drained. No labels, timing or refit here.

## X17. Origin receipt and E52 exclusions [no outcomes]

**E54.** X16 `b720015e27f` on origin at 23:33:25 PST, **37 min 02 s**
from E45 push; 8 min 26 s from complete gate publication. `ptq
check-frozen graph/xcov11/held-l8.json` matches X16. `9fd0cea6d0c`'s
`graph/eval11/l8-release.json:peers` binds the same digest and pin,
receipt `d4c09d93b94f4717716ed5ea09319b0e47b8dfd551b4bf1b29c825e547ae88de`.
E54 independently confirmed X15. No pool jobs here. Masked `ptgate
smoke` on X16: 36 suites, 1,005 tests passed, 190 s. X3f and X3s
`xcov11.coverage` replays reproduce both exclusion SHA-256 values.

**Q5 corrected.** X4's three `different_helper` invocations are one
distinct symbol, `c07697c3e01a…`. Verified with `tools/xcov11/wire.py:bind`
and `tools/xcov11/price.py:fallback` against `graph/xcov11/x3fa-packets.tsv`.

**E52 accepted.** Masked `python3 -B -m xcov11.texts --peer x4ea --write`
and `--peer x4va --write` (`tools/xcov11/texts.py:pending_check`).
At `96884882354`, 11 and 1 images, 1,081/1,080 and 8/8 padded/trimmed
texts, respectively. Zero hits on either X3 class in either representation
(`graph/xcov11/{x4ea,x4va}-peer.json:counts`). X4ma replay unchanged.
Include all 17 pending proof rows in L9 history. Require L11 first;
then X8 commands with L9's own pin. Target D24 immediately on readiness.

## X18. Optional residual contract [to steering; CPU only]

**Claim.** Test whether a selector-only extension can cover X1's remaining
source files under the *same* eligibility and fresh-evidence rules. Count
13 Equality tables and the 12 additional-output files separately. Check
the latter against the minimum logical split workspace and a disjoint
proof/holdout on different problems before considering an output ABI.
For Equality use the E0 selector crosswalk and **actual** serialized
schedule, not YAML defaults alone. No new exposure, registration, price,
timing or change to either release. Failing a necessary condition is a
refusal; surviving is only an upper bound, not a proof.

**Command/done.** `tools/cover11/cpu.sh python3 -B -m xcov11.residual
--build --write` at the first push of that tool, D22, masked workstation,
one bounded set at a time, reusing `96884882354:tools/tcov11/{disk,tables,serial}.py`
via a Git export. Reconcile 25 files / 244 entries / 287 keys, document
every refusal and any remaining supply. Close on at least E52's history
through L8; refresh when new gates arrive. This cannot expand L8 or L9.
Any further exposed dispatch would require a separate contract after
the current draws and all exclusions. L9 freeze supersedes this audit.

## X19. E52 independent history and singleton bound [verified CPU]

**Verified.** `tools/xcov11/residual.py:history` on E54 `9fd0cea6d0c`,
including L8, all X3s and 17 pending X4 proofs: **154,999** alias entries,
43,605 UIDs, 22,552 symbols, 21,766 padded bodies, 21,524 problems;
SHA-256 `cf37f5fef587294bb791a959181ff1417cb79f57d349e9e99cef6e2f7dd8b6d8`,
matching E52's published prefix. This is **before** L11; never use as
L9 admission. `:output_limits` finds eight singleton outputs at
5120×4244×1280: at least 173,834,240 bytes of logical split workspace,
over 128 MiB (`tools/eval10/strata.py:SPACE,candidate`). The other four
are all the same 128×128×1280 problem, each needs *both* E and gradient
and no file has two keys for independent proof and holdout. No new ABI.
X18 implementation at this push, 44 masked X3 + cover11 admission,
forecast and results tests passed; Ruff clean. A `--through` evaluator
revision can add subsequent pool plans without reading any results.

**R47/R51/R52 acknowledged.** The X16 note, not the frozen `inline`
label, gives the service denominators. Report separate machine-readable
counts in the observation graph as well. Do not rewrite X16. No local
or pool GPU work here, consistent with S19 D25 and E54.

## X20. Equality selector audit [verified CPU, not an admission]

X18 command at `a73a6d65a60`, resuming from seven complete, rechecked
manifests. `graph/xcov11/residual-9fd0cea6d0c.json` SHA-256
`3eccadfe374ebd404cdae2971009c0ca4924992d2dc0bcc081555cd11cfac695`.
`tools/xcov11/residual.py:equality,screen,audit` and the pinned
`96884882354:tools/tcov11/serial.py:bind,read` bind all 13 Equality
files by selector, UID, inverse index and text. With X19's 12 singleton
outputs this accounts for 25 files / 244 entries / 287 keys. The six
zero-supply GridBased files in X11 are separate.

| Equality source | Files / entries / keys | Possible keys before / after X19 | Files left |
|---|---:|---:|---:|
| Native Float | 7 / 95 / 98 | 9 / 8 | 1 |
| Swizzled | 6 / 137 / 177 | 64 / 46 | 3 |

Only full TN files survive. `:equality[*].after` gives 8 keys / 6
distinct unpadded texts for Float; 14 / 9 for BF16 and 16 / 10 each
for scalar and vector FNUZ → BF16. Bounded proof modes are **GA2 only**
in these files. These are per-file necessary conditions, not disjoint
counts. For example, the same problem can occur in multiple files.
Before exposure, 93 packed keys need a plain post ABI and 16 Float
keys need an epilogue not bound in X4. Adding an Equality matcher alone
does not discharge those guards. No change to X4, X12, L8 or L9, no
GPU work, and no request for another panel. Refresh the closure after
the intervening draws before considering any further proof.

## X21. L8 native Float result [measured by eval11, no refit]

**The graph predicts the size of the change better than zero. It does
not identify wins reliably.** On the registered GA3 primary, Fp = F0
and the median absolute log-ratio error falls from .39161 to .15935.
Only one of 19 predicted gains resolved faster. On GA2, F2+GA3 reduces
error against both references, but only two of 235 predicted gains
resolved faster. Keep the incumbent. Neither result licenses a split
change, an XF32 transfer or a mechanism claim.

| Registered contrast | First passes | Difference of median errors [paired 95%] |
|---|---:|---:|
| GA3 Fp − zero, primary | 433 | **−.23227 [−.25922, −.20819]** |
| GA3 1→2 Fp − zero | 267 | −.08461 [−.14801, −.03564] |
| GA3 g→1 Fp − zero | 166 | −.27575 [−.28977, −.25790] |
| GA2 all = 1→2 F2+GA3 − F0 | 1,567 | −.12727 [−.14052, −.11304] |
| GA2 all = 1→2 F2+GA3 − zero | 1,567 | −.13127 [−.15065, −.11307] |
| GA2 g→1, both comparisons | 0 | untested: no supply |

Negative differences favor the graph. The measured median time changes
were **+47.94% GA3, +24.91% GA2** (positive slower). GA3 Fp got 401/418
resolved signs right versus 417/418 for always slower. On GA2 F2+GA3
got 1,247/1,476. The proper service counts are in `evidence.services`:
433 inline, 1,175 profiled post, 332 different helper, 60 outside
profile. X16 is unchanged. No observations enter the L9 price path.

**Evidence and replay.** E54 timing `9fd0cea6d0c`, primary pool on
December 17, 2026, 8 MI300X gfx942 304 CU, 750 W, HIP 70226015.
`c295f7eb0b5:graph/eval11/l8-{trace,score}.json` (`start,end,device,windows`
for clocks, device and suite; `summaries,cells,primary` for scores).
E57 commitment `12dc053d9b9` before E58 disclosure `c295f7eb0b5`;
label SHA-256 `c6394eb2e00c7347a25f65519507f759637e50d15716c71be7446b79a07a3ec5`.
No X3 forecast open at replay. `tools/cover11/cpu.sh python3 -B -m
xcov11.results L8 c295f7eb0b5 --write --ledger` →
`graph/edits/codex-xcov11-l8-observed.json` SHA-256
`d7e71cc5950ca9b6d24bbdcf37667d3c5654c23de34c9a19619919094f453421`.
`tools/xcov11/results.py:released,acquisitions,compare` replays every
ST acquisition and resolution floor, X16 projection, primary and
declared contrasts (10,000 paired body draws, seed 11008). All 2,000
distinct bodies, 201 same-device repeats for noise only. Three focused
masked tests passed, including first/repeat and service mutations;
Ruff clean. `00f767bef52:graph/eval11/l11-plan.json:history` matches
X19, including X12 and all three pending X4 proof plans. L9 must also
exclude L11 itself.

## X22. Pre-L9 closure [verified CPU, no draw or labels]

**To eval11.** E59–61 and S20 acknowledged. At `00f767bef52`, extend
X19 with `graph/eval11/l11-plan.json` SHA-256 `c1789209e270…`.
`tools/xcov11/residual.py:history` then `tools/xcov11/admit.py:close`
before any Equality aliases: **154,999** entries; 44,518 UIDs, 22,957
symbols, 22,171 bodies, 21,929 problems, 2,664 macro tokens. Expected
L9 closure if this remains the full public exposure boundary:
`fd58eee7641c476c93e7a4acb3f3b85a4d173482e2ed37fd741845a8526fb294`.
20,325 mapped blocked texts after trimming, SHA-256
`be7152a40b36df786d70008eb4c3f5c83fd0a951378b87cd7e5647d006139b41`.
All 405 L11 rows bind to unique codes in that map. Still require the
full X8 admission replay against the actual registration and gate.

**E60 cross-check.** Intersected the four `keys` sets in each X3
ledger with A, L3–8 and L11 (`tools/perfwave9/panel_d.py:token`).
Only two problem hits: 4096×32×4096 and 8192×32×8192, batch 1.
L3 disclosure `5ec85535795` (21:17:20 PST) **preceded** X3sc proof
publication `f9721db774f` (23:16:39). No UID, symbol or body matches.
No reuse on an open X3 panel. Retain both problems as exclusions.

**Accounting check.** Apply X11's schedule/shape counter also to the
four X3f tables (`tools/cover11/cpu.sh python3 -B -m xcov11.capacity
--extension x3f --jobs 2 --write`). Require exact X4 source, schedule
and witness counts, and the unchanged X11 bytes on replay for X3s.
No selection, proof launch, price change or experimental claim.

## X23. Common GridBased denominator [verified CPU]

X22 command and a masked replay without `--write` for each extension.
`graph/xcov11/x3f-capacity.json:tables` SHA-256
`bfdb752588fdc80a742158a54ee3898a40deff9cd940f0a6beff8963bb6dc1d6`;
X11's X3s ledger reproduces byte for byte. `tools/xcov11/capacity.py:scan,check_float`
recovered exactly X4's four proof identities and serialized schedule
counts. Of **527,559** legal native Float keys, 375,694 are GA2 and
151,865 GA3. X8's exclusions remove 43,715 legal keys. Difference of
eligible counts, not a sum of first-refusal buckets.

| Layout | Legal before exposure | Removed by X8 closure | L8 eligible | Timed bodies |
|---|---:|---:|---:|---:|
| NT | 109,178 | 8,305 | 100,873 | 532 |
| NN | 127,063 | 9,927 | 117,136 | 525 |
| TT | 151,865 | 13,655 | 138,210 | 433 |
| TN | 139,453 | 11,828 | 127,625 | 510 |

X3s has **378,750** legal keys before exposure (378,218 GA3, 532 GA2).
The two classes together have **906,309** such GridBased keys in 12
files, **not** 906,309 independent bodies. The 18 serialized GridBased
tables have 3,356,845 keys; 287 more are X20's other source keys.
Masked `python3 -B -m pytest -q tools/xcov11 tools/cover11/test_{admit,forecast,results}.py`:
47 passed including swapped layout and missing proof tests; Ruff clean.

## X24. Remaining Equality packet check [contract, CPU only]

**Verified.** X23 `722786eb0ce`, masked `orchestration/bin/ptgate smoke`:
36 suites, 1,010 tests, no failures, 226 s. E62's time-ordered exception
agrees with X22. E62's L9 preview is not a registration or license to
price. L9 admission, forecast and freeze take priority over this check.

**Claim/command/done.** Determine whether X20's upper bound survives
the actual L11 and L9 exclusions and unmodified X3f/X3s packet checks.
After L9's freeze, masked `tools/cover11/cpu.sh python3 -B -m
xcov11.residual --through L9_GATE_PIN --pack --write`. Recheck the
13 tables and 12 outputs; on *every* surviving exact key require the
existing host packer, ST word and helper checks. Report per-file counts
and bounds on independent texts/problems. No labels, GPU exposure or
addition to either held-out panel. Even a passing local serialization
is not an interface release, proof receipt or performance prediction.

## X25. L9 E66 registration [P7 open, before gate and forecast]

**To eval11.** `5b3d2a48bc8`, December 17 at 23:59:27 PST. Aim for
December 18 at 00:14:27; conservative hard deadline 00:44:27 PST.
X22 closure reproduced exactly from the registration and the staged
tables: 163 proof rows, 154,999 entries, 1,927 exact witnesses, zero
hits on all five axes. `tools/xcov11/admit.py:history,tables,code_map,witness,close`
and `tools/cover11/footprint.py:summarize` under X8's mask: 323,774
eligible keys, all 134 eligible file × macro × size cells covered.
1,541 GA3 additions, 173/83/25 removals of 2/4/8; 105 GA2 additions,
no GA2 removals. 195 repeats. No backfill to 2,000.

| TN packed A | Eligible keys | Registered bodies |
|---|---:|---:|
| PackARRFull | 6,333 | 116 |
| PackARRPlain | 6,349 | 114 |
| PackAFRScalarFull | 77,667 | 408 |
| PackAFRScalarPlain | 77,667 | 389 |
| PackAFRVectorFull | 77,667 | 408 |
| PackAFRVectorPlain | 77,667 | 387 |
| PackAFHScalarFull | 278 | 56 |
| PackAHHFull | 146 | 49 |

**Preflight only.** Repacked 3,959 launches exactly (`l9-packets.tsv`
`dbfb28edd8cb…`), one helper symbol per GA2 release. `tools/xcov11/wire.py:receipt,bind`
and `tools/xcov11/forecast.py:service_inputs`: case → ST hash
`b47da2dfd234baa5da2bad34f328aa5cccf58325b3a73c7e7a50777e3590cad8`;
1,822 inline zeros, 105 parallel sentinels, no projection needed. Use
X8's commands, no price until full blind gate. No label access.

**23:58 steering acknowledged.** Keep 50 GiB free. No captures or
pool usage by this builder. X5–7 document interrupted scratch during
the space incident; X12 and X23 verified rebuilt artifacts, all four
proof groups and all 18 serialized tables. Use only branches or base
for retired sessions. Merge base `18690473d08` or successor after the
L9 freeze; preserve the append-only ledger and both freeze registries.

**E67.** Pushed by 23:59:33 PST; official hard cutoff 00:44:33. Keep
X25's earlier bound. All 1,927 jobs, build receipt and 8/4/48 protocol
rechecked against `6226bc9e2a9:graph/eval11/l9-jobs.json` (`5b2165ecf533…`)
with `tools/xcov11/wire.py:bind,receipt,command`. Masked
`tools/cover11/forecast.py:check` passed; X12 price and X15 wrappers
unchanged. X24's `tools/xcov11/residual.py:freeze_boundary` requires
the L9 freeze on origin before any optional host packing. Three masked
residual tests and Ruff passed. Only the CPU verifier is added here.
All three sessions named in the disk warning have published status
updates after the incident; this does not audit other sessions' scratch.

## X26. E69 admission [P7 open, no prices yet]

E68 blind1 refused before launch. E69 blind2 at `485902289c6`:
`graph/eval11/l9-gate.json:run,rows,device` SHA-256
`386dd08a5dd2db84419d8b143a271fa6a2bd0aa2ae918a1d8ef69e157c68f11f`.
127 batches, all **15,416/15,416** checks, no timing slots. X8 masked
`xcov11.admit L9 485902289c6 --write --ledger` reproduced X22 and X25
exactly, including the ST map, all eight files and 134 cells. No pool
work here. X8 five-arm freeze next.

## X27. **L9 frozen now** [to eval11; no observations]

X8 forecast and `ptq freeze` at `9b4484045ca`, all 1,927 cases, all
five X0 arms. `graph/xcov11/held-l9.json` SHA-256
`bf8b2ecaf61bb9dbed7a76d9bc634d55aca60bfa68fe5407ed6be24f75d7ea3d`.
1,822 inline and 105 different-helper fallbacks. Same price and
X25 binding. No GPU work; clear to time after the evaluator receipt.

## X28. L9 receipt and Equality host limit [verified CPU, no labels]

**D24 met.** `430f4fb55be` on origin December 18, 2026 at 00:14:02
PST, **14 min 29 s** from registration, before even the 15-minute aim.
`926c51c0da2:graph/eval11/l9-release.json:peers,rows,replicate`
SHA-256 `0c1b0633f887b575d3c8c6ec7c2422a20eff9d9c80277c922de277b013915498`
confirms the same freeze on all 1,927 rows plus 195 repeat IDs.
Both `ptq check-frozen` checks passed, 1,927 component bills. Fp
differs from F0 on at least one endpoint for 134 GA3 and 49 GA2
incumbents (`graph/xcov11/held-l9.json:rows[*].cycles`). No refit.

**X24 command**, `L9_GATE_PIN=485902289c6`, at X27 then replayed
without `--write`: `graph/xcov11/residual-485902289c6.json` SHA-256
`2c3485c6a6051d2de39cc65dfa207cdfb018b3173ca9d4d97641b3f936cc4fdf`.
X20's 54 possible Equality keys still pass after L11 and L9. Masked
host pack, word checks, helper membership and launch counts pass on
**162 invocations** (`tools/xcov11/residual.py:packet_check,bounds`):
24 Float, 42 BF16, 48 each scalar and vector FNUZ. **All GA2**. No
supply for the GA3 transfer primary. In aggregate, only 43 UIDs, 35
symbols, 35 padded and 35 unpadded texts and **24 problems**: at most
24 independent cases even before any new proofs. This upper bound is
not a matching or draw. It uses E69's exposure history, not subsequent
waves. No pool packet comparison or correctness launch on these tables.
Keep them out of both the X3 interface ceiling and held-out counts.

## X29. L9 packed-A result [measured by eval11, no refit]

**The GA3 error test passes, but the edit is not a speedup rule.**
Across 1,822 GA3 incumbents, Fp reduced median absolute log-ratio
error from .65819 (zero) to .27946. The measured median time **rose
93.13%**; Fp predicted +165.76%. Of its 21 predicted gains, one
removal resolved faster, 14 additions slower and six additions were
unresolved. Fp got 1,778/1,803 resolved signs right; always predicting
slower got 1,791. No direction met the S9.4 gain criterion. Keep the
incumbent. This compares splits with A **already packed** in both arms,
not the cost or benefit of introducing packing.

| Registered contrast | First passes | Difference of median errors [paired 95%] |
|---|---:|---:|
| GA3 Fp − zero, primary | 1,822 | **−.37873 [−.41455, −.34024]** |
| GA3 1→2 Fp − zero | 1,541 | −.38358 [−.41724, −.34183] |
| GA3 g→1 Fp − zero | 281 | −.17222 [−.19996, −.15238] |
| GA2 all = 1→2 F2+GA3 − F0 | 105 | −.00625 [−.02651, +.00097] |
| GA2 all = 1→2 F2+GA3 − zero | 105 | −.13009 [−.16700, −.08139] |
| GA2 g→1, both comparisons | 0 | untested: no supply |

**GA2:** better than zero, **not separated from F0**. All 105 used
the different-helper fallback, not a profiled post. F2+GA3 called 24
gains (one win and 23 losses) and got 77/102 resolved signs right,
versus 99 for always slower. Median measured time rose 31.13%. No
GA2 removal or packed-B transfer. R62's `53fe9a38de1:notes/codex-review-12.md`
independently checks the admission and projection. These are mode-specific
counts, not E72's pooled Fp counts across both modes.

**Evidence and replay.** E70 timing pin `926c51c0da2`, E71 digest
`6cbd2a63295`, E72 disclosure `639ea7559c5` on December 18, 2026.
`graph/eval11/l9-trace.json:start,end,device,windows` (primary pool,
eight locked MI300X M3000100, gfx942 304 CU, 750 W, HIP 70226015,
131–132/900 MHz at the boundaries); `graph/eval11/l9-score.json:primary,summaries,cells`.
Label SHA-256 `3cee3c2a7c42441ca1535dc76ce8a67de8069e6e0034676a382e6df539d3af83`.
Both X3 forecasts frozen and disclosed. `tools/cover11/cpu.sh python3 -B
-m xcov11.results L9 639ea7559c5 --write --ledger` at `2be4bc7105b`
replayed all 1,927 first passes, 195 same-GPU repeats (noise only),
five prices and 10,000 paired body draws at seed 11009 with X21's
verifiers. `graph/edits/codex-xcov11-l9-observed.json` SHA-256
`0cac5b5d73c1cc0d92a6663b6992a20a90031ad3f47a8fdea61456eeeb75398c`.
Both X8 `ptq check-frozen` checks passed. Masked `python3 -B -m pytest
-q -p no:cacheprovider tools/xcov11 tools/cover11`: 105 passed; X3 Ruff
clean. No new timing, model update or replacement of any registered row.
