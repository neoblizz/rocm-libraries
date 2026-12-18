# Phase 11: independent MI300X evaluation

Paths below are relative to `polymorphic-tensile/` unless otherwise noted.
This session registers and measures **one forced edit on the same incumbent**.
It does not produce forecasts, choose a kernel, change a price or tune a parameter.

**Results guide.** The primary MI300X evaluation covers **13,270 distinct
incumbent bodies in 137 logic files**. No registered cell supports a
dispatch change. The error contrasts are panel-specific, not pooled.

- E97 indexes all eleven GSU panels (13,014 bodies, 133 files). E18,
  E29, E39, E58, E65, E72, E83 and E92 give the detailed comparisons.
- E100–107 cover the separate GA4 experiment (256 bodies, four files).
  Removing workspace was slower; F0 beat zero on pooled magnitude
  but overpredicted the slowdown on 251/256. No activation tested.
- E75–77 explain the whole L12 refusal. E55 is the interrupted
  workstation disclosure, not a score. E88–99 cover the separate
  single-device Linux W experiment. E109 gives the replay commands.

Paths under `graph/eval11/` use lower-case panel prefixes.

## E1. Proposed claim and command, December 17, 2026, before drawing

**Proposed to steering and builders.** Keep `notes/codex-eval10.md:E1,E24,E34`:
304-CU gfx942, static grid, both axes protected by USO1, S (automatic
split) → T (GSU = 1 if S > 1, else GSU = 2). Keep the main body, tile,
DepthU, layout, strides and problem. Bind GSU, grid, workspace and any
helper to the serialized launch, **not** the symbol spelling. No assembly
edit: compare CPU launch packets, then gate every arm untimed, then gate
again in the locked suite. Refusals are visible, never replaced after
registration. No local GPU, including during CPU replays.

* **GA2 confirmation** (S28 row 4): batch 1, 1 → 2 only. Propose
  F2+GA3 minus F0; also F2+GA3 minus Fp and minus F2, and the restriction
  to in-profile post helpers. Request `codex-add11` as forecaster.
* **P3**: 1 → 2 only. One independent additions price minus the locked
  comparator (Fp for GA3, F2+GA3 for GA2). Cross a pre-timing base-time
  proxy with the T allocation, not observed latency or transferred bytes.
  Report GA × batch, each margin, and the joint cells. Do not use
  required workspace as a measurement of partial traffic.
* **P2 extensions**: separate L-style draws by type, layout, tile area and
  size, including both directions where eligible. Request `codex-cover11`
  supply the releases, typed packer/probe, validation interface and
  forecasts as in `b0309d26486:notes/codex-cover11.md:C1`. Report GA3
  Fp versus F0, GA2 F2+GA3 versus F0, and each versus zero. Show both
  directions and the L margins. Do not interpret identical forecasts as
  independent evidence for a pressure effect.

**Measure** median absolute natural-log ratio error of the candidate minus
the comparator, and versus the zero-change predictor, on the same first
passes. No filtering by measured effect size. Recompute both medians in
10,000 paired body draws with replacement; percentile 95% interval,
upper endpoint strictly below 0 for improvement. Report Spearman rank
correlation (undefined for a constant) and fraction resolved under
`tools/eval10/score.py:resolve`, including the small-effect repeat rule.
Use the same-GPU, fresh-process repeat barrier and 8 × ABBA/BAAB blocks
with 4 warm and 48 hot per slot (`tools/perfwave9/worker.py:dispatch`,
`tools/perfwave9/trace.py:slots`). Show S9.4 by cell, not as a dispatch
authorization. Lock each panel's inference seed, exact restrictions and
repeat IDs with the plan/jobs before timing. Secondaries are marginal
diagnostics, never an alternative primary.

**P7.** Propose `graph/eval11/<panel>-{plan.json,kernels.json,packets.tsv}`
using L2's separate kernel directory (hash the plan **without** expansion).
Request peer `ptq freeze` + push with plan hash, packet-stream hash,
method order and one UID/body-bound `delta_pct.gsu_strict.edit` vector
per ID in `rows`, expressed as 100 × (T/S − 1); no implicit zero fill.
Verify the origin commit, registry and bytes, then freeze and push a
separate evaluator receipt. Use `orchestration/bin/ptq timed` on all eight
pool devices via `tools/perfwave9/worker.py:pool`. The **first** publication
after acquisition is a SHA-256 commitment to the exact label file, not a
score or trace. No durations, results or qualitative hints to peers with
open forecasts. Reveal only after witnessing **all** open peer freezes on
origin, not just the forecast on the timed panel. Require commitment
replay before publishing labels, traces, scores and graph evidence.

## E2. Supply warning [CPU inventory, no measurement]

Initial continuation of `tools/eval10/library.py:history,after_l,schedule,candidate`
with `tools/detaxis/registry.py:expand` through L2: 21,395 UIDs, 11,779
symbols, 10,996 bodies, 10,922 problems excluded. In the 30 old L files
the unchanged L screen leaves **no** fresh GA2 additions. Among otherwise
eligible batch-one additions, 11 GA2 bodies have nonzero cache hints,
four fall outside L's matrix/workgroup contract. 309 GA3 bodies remain
before problem conflicts. This is a capacity check, not a registration.
Investigate scope with steering before declaring GA2 or batch support.

## E3. Decisions and Panel A contract [before registration]

**S1 and S2 acknowledged.** `c33e6a87947:notes/claude-steer-11.md:S2`
accepts E1 with changes. D6 cancels standalone GA2c. It is **empty
under L's screen**, not tested. Do not add the cache-hint cases. Carry
S28 row 4 as a restricted secondary on A and L3. D7 changes L3's GA3
primary to Fp minus zero and requires bit-identical Fp and F0 forecasts
on fp8, plus the independent PA forecast for additions before timing.
This replaces E1's proposed comparisons. D3 covers *every registered
panel* before label release, D4 reserves devices 4–5 for untimed gates
and all eight for timed suites with a pool HOLD. No GA2c forecast due.

**Inventory and disjointness.** `graph/eval11/history.json` SHA-256
`c5ca8bf2ddae8acd1c26e46321e298862b2a8b90177fd2e36c2c689f625ef940`.
`tools/eval11/registry.py:rebuild` replays through L2, unions the phase
5/6/7 hard and soft ledgers and closes UID ↔ body ↔ symbol aliases again.
`tools/eval11/test_registry.py:test_all_incumbent_and_calibration_sets_are_blocked`
checks 4,394 phase-10 IDs and the calibration, inline, stage and clock
rosters. Macro geometry is recorded for novelty, not used as identity.

**A scope proposal, no prices.** Keep L's scheduling rules; for GA2
use F's physical limits instead of L's 640 MiB allocation cap. This
is *not* L's population. A CPU count using `tools/eval10/strata.py:candidate`
and `tools/perfwave9/inline.py:refusal` finds 15 GA2 keys on 15 bodies
but **seven** distinct problems, all batch 1, none above 65,536 in any
dimension. No batch > 1 or large-dimension GA2 supplies the requested
cells. Do not override the hard 128 MiB logical workspace predicate
(`projects/hipblaslt/tensilelite/include/Tensile/ContractionTaskPredicates.hpp:138`).
Keep GA3 at the 309-body L scope. There are separately 127 candidate
GA3 multi-batch bodies within 640 MiB before conflicts; this would
require new adapter support (`tools/ga3_10/roster.py:fallback`), not a
silent inclusion. Supply will be published in `a-screen.json`.

**CLAIM.** A, seed 11001. Two separate primaries, PA − Fp on GA3 and
PA − (F2+GA3) on GA2, E1 rule. Report even a small cell's denominator.
Secondary: F2+GA3 minus Fp and F0 on GA2, including the subset with
in-profile post service (`tools/eval10/release.py:fallback_reasons`),
and PA minus respective comparator by GA × batch, each proxy bin,
workspace bin, crossed bins, and extra cohort (ceil(2×tiles/capacity) >
ceil(tiles/capacity); capacity = 304 × serialized CUOccupancy). Every
arm versus zero. Per arm report Spearman with resampled midranks, noise
resolution, signs and gain precision. E1 and `tools/eval10/score.py:paired,describe`
govern. Reserve at least two other-body drift samples overall, repeat
ceil(10%) within GA × batch, minimum two where possible. No outcome
filter for magnitude or rank. Restart `default_rng(11001)` for each
population. No multiple-comparison claim.

**Sampling strata, not prices.** Pre-timing scale in µs = max(2MNK ×
batch / dense peak FLOP per µs, one read of A/B + one write of D at
nominal HBM bytes per µs). Use `tools/graph_core.py:ARCH['gfx942']` for
storage-type peaks and bandwidth, including f32 as a proxy for XF32.
Bins ≤2, ≤8, ≤32, >32 µs; T padded workspace bins ≤1, ≤8, ≤32,
>32 MiB. This proxy is not measured time and does not order kernels
within problems. Sample only shipped ExactLogic incumbents; maximize
distinct problems and bodies, covering rare crossed cells first.

**COMMAND and DONE.** From `polymorphic-tensile/`, inputs at `268675db651`
and the E3 registry commit. Commands for the drawing commit follow;
`--write` for one new artifact only, omit it to replay. Checkpoint the
registration and packets, then the jobs and untimed gates. A due by
21:45 PST. `codex-add11`: please use `a-` prefix, E1 L2 wire with
`cohort=A`, both files, strict strided ST, ordered methods including
F0/Fp/F2/F2+GA3/PA/zero. PA freeze by 23:15 per S1. No timing until
the origin-checked forecast, evaluator receipt and checks are complete.

```sh
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
masked() { unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec "$@"' sh "$@"; }
masked python3 -B -m eval11.registry
masked python3 -B -m pytest -q -p no:cacheprovider tools/eval11
masked python3 -B -m eval11.additions --write
```

## E4. Screen before A registration [CPU inventory only]

S3 accepts E3, adding the separate A-batch stratum only if the PA
adapter is confirmed by 21:15. `tools/eval11/additions.py:scan,match`
(`masked python3 -B -m eval11.additions --preview`) checks all
6,130,048 keys. For batch 1 the 15 GA2 candidates match seven unique
problems. The 5,119 GA3 candidates span 4,077 problems but the 309
bodies admit only **287** simultaneous body/problem pairs. The other
22 cannot be added without duplicating a body or problem. The benefit
of a match exceeds the combined scarcity and tie-break weights over
all bodies, so cardinality comes first. UID/symbol/body/problem hits:
0/0/0/0. Do not count 127 multi-batch candidate bodies as 127
independent additions: there is overlap with the single-batch pool.
No timing, labels, or peer prices enter the draw.

## E5. A eligibility and gate contract [CPU draft, before registration]

**S3.2 / R6–7.** Of the E2 registry's 10,922 problem strings, 9,584
begin `gfx942|` (`graph/eval11/history.json:keys.problem`). GA2 batch
> 1 and any dimension > 65,536 are **untested: no supply**. They are
not negatives. L3 will close proof identities across all X1 releases.

**D9.** `e3ea9f4f04e:notes/codex-add11.md:A4` confirms batch support
before 21:15, same PA freeze. Restore GA3 multi-batch only after checking
the original synchronizer bound and all other L predicates. The 127
multi-batch bodies overlap **106** of the 309 single-batch bodies.
Maximize total matching cardinality, then retain the maximum batch-one
population, then apply E4's tie-breaks (`tools/eval11/additions.py:match`).
This joint-matching draft gave 287 GA3 single + **17** GA3 A-batch + 7
GA2 = **311**. **Superseded by S4 / E6 before registration.** The
separate batch stratum is not a second use of any kernel. The GA3 primary
uses all GA3; report the two strata separately as restricted secondaries.
Repetitions 29 + 2 + 2, same GPU, never new observations. `a-screen.json`
includes all 64 crossed bins, even empty ones.

**Gate COMMAND.** Use E3's mask and the E5 commit. The first command
is the untimed wire; only the primary pool runs the host packer. Check
the input stream and regenerate the build receipt, including helper
membership and physical PostGSU geometry. Keep a GA2 outside-profile
case in the primary, never replace it. Register all four input files
atomically, generate jobs at that registration, push before staging.
Use the authorized pool alias from untracked compute instructions only.

```sh
masked python3 -B -m eval11.jobs inputs A --draft |
  ssh -o BatchMode=yes -- "$PT_POOL_HOST" \
    'cd ~/pt-data/codex-eval10/l-src && bash ~/pt-pool/ptpool.sh nogpu bash build.sh pack' > graph/eval11/a-packets.tsv
masked python3 -B -m eval11.jobs bind A --draft
masked python3 -B -m eval11.jobs jobs A --write
tools/eval11/transfer.sh launch blind A 1
tools/eval11/transfer.sh fetch blind A 1
masked python3 -B -m eval11.blind audit A ~/pt-data/codex-eval11/a-blind1 --write
```

**Gate DONE.** `tools/eval11/blind.py:checked,run,audit` use the
`tools/eval10/gate.py:run_blind,run_shard,audit_blind` path, with the
same per-GPU preflight, lock barrier and `tools/perfwave9/worker.py:batch`
in blind mode. Require every `PICK`, `BIND`, `SPACE`, `PACK`, four
bitwise patterns twice and call counts on S and T, no slots, no trial
labels (`tools/perfwave9/trace.py:validate`). A technical failure has
a new run number; a failed arm is not silently discarded. A cleared
blind gate is not permission to time. P7 still requires the peer's
origin freeze and a second origin push for the evaluator receipt.

## E6. A registration [S4, before the untimed gate]

**310 independent cases.** S4 requires batch-one **membership** to be
fixed first, not only its count. The E5 joint optimization could change
one selected single-batch body to make space for another multi-batch body.
Instead `tools/eval11/additions.py:sequential` reproduces E4 first, then
excludes its UID, symbol, body and problem from the multi-batch pool and
matches again. E3 and E5 commands at this registration; E5's joint draft
was neither registered nor dispatched. No replacement. A-batch is a
separate stratum, not a separate forecast, and contributes to GA3.

| Population | Eligible keys | Bodies | Problems | Registered | Repeat |
|---|---:|---:|---:|---:|---:|
| GA2, batch 1 | 15 | 15 | 7 | 7 | 2 |
| GA3, batch 1 | 5,119 | 309 | 4,077 | 287 | 29 |
| GA3, batch > 1 before exclusions | 762 | 127 | 665 | — | — |
| GA3, A-batch residual | 161 | 21 | 142 | 16 | 2 |

`graph/eval11/a-screen.json:supply,batch_residual,hits` accounts for
the draw. UID, symbol, body, problem hits against E3: **0, 0, 0, 0**;
within A: **0, 0, 0, 0**. All batch-one IDs equal the E4 draft. Plan
`graph/eval11/a-plan.json` SHA-256
`f702986ac7c1205d57e185281543be81524d7882e963f7a2cf0476b982a9d5c3`
binds `a-kernels.json` and `a-screen.json`. `a-packets.tsv`: **627**
serialized launches, SHA-256
`940806d81c4b768568eaa6ef139887eb1ae2a33e76e86e3de5fcc25502e4aa8a`.
`tools/eval11/jobs.py:bind` found one out-of-profile GA2 PostGSU; six
remain in the restricted in-profile comparison. The main GA2 analysis
uses all seven. **P7 opens** for `codex-add11` on A at this push.

## E7. A blind admission [untimed, December 17]

E6 registration `cd3f096fb2b`, E5 jobs and blind commands at
`486c5c6202a`, attempt 1. `graph/eval11/a-gate.json:run,device,rows,batches`
SHA-256 `cac5a4757639db2bae2fc3ac339dd95c62e27fb9953c8b2bdf579edf1925a90e`:
310 bodies, 155 each on locked GPUs 4 and 5, 23 process batches.
Both strict arms on all bodies; **2,480** pattern checks (each replayed),
**zero timing slots**. Device gfx942, 304 CUs, runtime/driver 70226015,
M3000100, cap 750 W per GPU, sclk and mclk recorded at both boundaries.
`tools/eval10/gate.py:transcripts` verifies the ordered packet hashes and
arm identities against `graph/eval11/a-jobs.json`. This establishes the
within-arm checks, including identical rows and columns; it does not
require bitwise equality between two different reduction orders. No
measurement has been authorized by this admission.

## E8. L3 contract [before registration]

**CLAIM.** D7: on the new scalar-scale fp8 GA3 rows, paired median
absolute log error difference **Fp − zero**, seed 11003, E1 inference.
Require Fp = F0 in every fp8 forecast row before timing. No pressure
inference from two identical arms. Secondaries: every method versus
zero; GA2 (F2+GA3) − Fp and − F0, including 1 → 2 alone; optional
independently microbenchmarked Fp8 − Fp only if frozen on time; PA
unchanged from A on additions versus the respective E3 comparator.
Report GA × direction, A/B/D triple, byte output versus wider output
(ScaleCD), layout, area and size. Rank intervals use paired resampling
with within-draw midranks, undefined on a constant. Use the E3 repeat
fraction per GA × direction. No case contributes two independent rows.

**COMMAND.** Pin the published `codex-cover11` revision containing
`graph/cover11/x1-exclusions.json` as `COVER`. E3 mask, E5 staging.
`tools/eval11/extensions.py:api` reads the peer's published wire and
proof files from a temporary Git export, never from another worktree.
The local index and remote `abi1` are read-only. No assessor code
chooses or prices a kernel.

```sh
masked python3 -B -m eval11.extensions "$COVER" --write
masked python3 -B -m eval11.jobs inputs L3 --draft |
  ssh -o BatchMode=yes -- "$PT_POOL_HOST" \
    'cd ~/pt-data/codex-cover11/abi1 && ../ptpool.sh nogpu bash build.sh pack' > graph/eval11/l3-packets.tsv
masked python3 -B -m eval11.jobs bind L3 --draft
masked python3 -B -m eval11.jobs jobs L3 --write
tools/eval11/transfer.sh launch blind L3 1
tools/eval11/transfer.sh fetch blind L3 1
masked python3 -B -m eval11.blind audit L3 ~/pt-data/codex-eval11/l3-blind1 --write
```

**DONE.** Register within 45 min of X1's census delta. Up to 2,000
cases. `tools/eval11/extensions.py:closure,scan_file,choose` rechecks
the proof-only ledger, unions it with A and E3, then closes aliases
over old and new releases together. Block used problems across all
types. Per file × area × size keep minimum seeded hash per UID and
direction. Secure file coverage first, then fill least represented
GA × direction and file × area × size (`tools/eval10/library.py:choose,next_incumbents`).
The file fixes the dtype triple, layout and ScaleCD. Publish nonempty
strata and first exclusion counts, all four zero-hit scans, exact
packet stream, arm gates and E1 scorecard. Preliminary `--preview` on
the first 12 gated files at `56148676e8a` covers all 256 eligible
file × area × size cells at 2,000 cases; **not a registration**.

**S6 acknowledged.** A remains open. Cover forecast due within 45
minutes of L3 registration. PA on L3 is due 45 minutes after the
later of A's PA freeze and L3 registration. Unless explicitly withdrawn
before measurement, require both L3 peer pushes. Time as ready; share
one pool HOLD if both are ready within 20 minutes. Neither disclosure
can precede the last open forecast on any registered panel.

## E9. Timed command and disclosure contract [before any timing]

**S6.1** accepts E8. E3 and E8 are the claims. At the E9 commit the
acquisition steps below apply to A and L3. The exact run commit is
the evaluator receipt push or a descendant which preserves every
`staged` digest. `ADD_A`, `COVER_L3`, `ADD_L3` denote the builders'
respective **pushed** forecast commits. A price file is
`graph/add11/a-prices.json` (`e0b54cbec13:notes/codex-add11.md`);
cover's is `graph/cover11/held-l3.json` (`56148676e8a:notes/codex-cover11.md`).
Use E3's device mask for all HIP-linked work and smoke. For operations
that need Git over SSH, keep the same private device mask but preserve
the invoking UID for Git. Verified the registration push, not just
the commit, at 20:23:19 PST.

```sh
origin_masked() { unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' sh "$@"; }
origin_masked python3 -B -m eval11.release A  --issue codex-add11="$ADD_A"
origin_masked python3 -B -m eval11.release L3 --issue codex-cover11="$COVER_L3" codex-add11="$ADD_L3"
```

For each command separately, `tools/eval11/release.py:issue` witnesses
each origin push and registry entry, projects **only** peer-supplied
prices (PA on additions only), writes the graph record and invokes
`orchestration/bin/ptq freeze`. Commit and push the receipt, graph record
and `orchestration/ledger/frozen.json` before launching. Verify again on
the pool snapshot. `tools/eval11/suite.sh` writes HOLD exclusively, drains
all eight locks and KFD users, runs only this suite under `ptq timed`,
then releases only its own HOLD. `GROUPS_READY` is `A`, `L3`, or `A+L3`
for one reservation, `PANEL` each individual panel and `RUN` its
`~/pt-data/codex-eval11/<lowercase panel>-timed1` directory. S6's
two-panel sequence uses a fresh staged Git snapshot and ledger per panel.

```sh
tools/eval11/transfer.sh launch timed "$GROUPS_READY" 1
tools/eval11/transfer.sh fetch timed "$PANEL" 1
masked python3 -B -m eval11.audit seal "$PANEL" "$RUN"
```

**First push after timing:** only `<panel>-commitment.json` and a
neutral status. `tools/eval11/audit.py:collect,labels,commitment` verifies
PTQ, lock and primary/repeat barriers, telemetry, clocks and launch
fingerprints, then hashes the exact compact, lexicographically
key-sorted JSON objects, one LF-terminated object per registered case
in plan order. Includes observed percentages, first/replica summaries,
floors, identity and S/T costs, **no forecasts**. Never use the repeat
as a second primary observation. The private run directory retains
these bytes. A later push may reveal only after `permission` witnesses
that earlier commitment on origin and `witness_all` revalidates every
registered panel's pushed forecasts. `seal` has no scoring call.

```sh
origin_masked python3 -B -m eval11.audit reveal "$PANEL" "$RUN"
masked python3 -B -m eval11.score "$PANEL" --write
masked orchestration/bin/ptq scoreboard
```

**DONE:** one receipt per suite; label hash reproduced before disclosure;
P7 witness, trace, labels, scorecard, ledger event, completed graph edit
and cited notes. `tools/eval11/score.py:describe,intervals,evaluate`
use `tools/eval10/score.py:measurements,resolve,paired,correlations,describe`.
The exact S9.4 cells are A's GA × batch and L3's GA × direction;
margins do not qualify independent calls. Each arm's gain precision
denominator includes unresolved predicted gains. Show suite time and
zero-busy fraction from 100 ms device samples plus the separate PTQ
lock-based statistic (`tools/perfwave9/trace.py:windows`,
`orchestration/bin/ptq:tranche_summary`). Neither is whole-phase idle.
First results due 23:30; no override of the forecast embargo for a deadline.

## E10. D12: independent L4 pressure test [before registration]

**S7 acknowledged.** `e72e6fd4d46:notes/claude-steer-11.md:S7`
adds **Fp-reuse − F0** as an optional L3 diagnostic before L3
registration: the same exposed f16/bf16 array profiles applied at fp8
pressure. This is distinct from locked Fp, which must still equal F0.
`tools/eval11/release.py:check_identity,project` now require this
equality on **both endpoints** as well as the delta. L3's E8 primary
does not change.

**CLAIM.** L4, up to 2,000 more X1 exact incumbents on gfx942 after
L3's blind gate. Re-close the full E8 registry **plus all of L3**.
Same file-first design (draw seed 9421104), inference seed 11004,
same E1 pass criterion. On GA3: **Fp8 − F0** if the new fp8 array
microbenchmark profile is published on origin before registration,
otherwise **Fp-reuse − F0**. The choice is locked in the plan, never
made from results. `codex-cover11` only. F0/Fp/Fp-reuse/Fp8/F2+GA3/zero
(Fp8 only if available). E8 marginals, both pressure contrasts versus
F0 and each other where present, GA3 Fp − zero, GA2 F2+GA3 − F0/Fp,
each arm versus zero. No PA on L4. Propose registration immediately
after the array publication or, absent it, by 22:45 PST on December 17
to leave time for the fallback and X2. No waiting for labels.

**COMMAND.** At the E10 commit `PROFILE` is the verified profile push
and file `REV:graph/cover11/FILE.json`, or just the observed origin
revision when absent. `COVER` is the X1 admission revision. Use E8's
remaining commands for L4 (`l4-`, same `abi1`) and E9's for its
exclusive acquisition and disclosure.

```sh
masked python3 -B -m eval11.extensions "$COVER" --l4 "$PROFILE" --write
origin_masked python3 -B -m eval11.release L4 --issue codex-cover11="$COVER_L4"
```

**DONE.** E8 and E9, additionally the L3 plan/gate digests, no
L3 UID/symbol/body/problem collisions, explicit registered primary
and a push witness for the calibration decision. Preserve all L3
forecasts unchanged. X2v, X2i and X2g are distinct potential panels
after L4, not pooled with the scalar X1 runs.

**Control checks [CPU, not new evidence].** At `3b47da1de10`, 143
focused checks, 921 masked smoke tests in 34 suites; the L2 report
reproduced exactly. A rehearsal of `tools/perfwave9/stage.py:snapshot`
using exposed artifacts from two peer commits reproduced both Git
objects and both freeze registries and imported the offline controller.
`tools/eval11/test_suite.py` checks exclusive HOLD creation, one HOLD
across two panels, cleanup on failure, and non-interference with another
reservation. `tools/eval11/test_release.py` includes equal deltas with
unequal endpoint clocks, missing plans, double JSON keys, wrong methods,
non-finite values, swapped bodies and the second-peer chronology.

## E11. Per-roster checks [before timing]

`masked python3 -B -m eval11.disjoint A` regenerates
`graph/eval11/a-disjoint.json:cardinality,hits` (append L3, L4, … to
the command in registration order for subsequent certificates). The
receipt now binds the certificate, in addition to the transitive
eligibility check performed during the draw. `tools/eval11/disjoint.py:roster`
binds the 2,648 P3 cases in `e3ea9f4f04e:graph/add11/traffic-jobs.json`
to the exact prior 1 → 2 set. The counts below are not additive.

| A versus | Unique UIDs in roster | UID hits | Symbol / body / problem hits |
|---|---:|---:|---|
| E / F / G | 506 / 132 / 756 | 0 each | 0 / 0 / 0 each |
| L / L2 | 1,000 / 2,000 | 0 each | 0 / 0 / 0 each |
| P3 exposed 1 → 2 | 2,648 | 0 | 0 / 0 / 0 |
| Rate calibration / inline / attribution / clock | 43 / 883 / 528 / 162 | 0 each | UID-only direct check |
| Whole history | 21,395 | 0 | 0 / 0 / 0 |

An appearance as a **rejected screen example** is not execution or
calibration (`233a682bd1f:notes/claude-steer-11.md:S5`). A covers 20
logic files and 19 nonempty GA × batch × scale × workspace cells
(`graph/eval11/a-plan.json:rows`). With the fixed jobs,
`tools/perfwave9/worker.py:partition,repeat_shard` assigns 32–42 primary
cases and 2–7 same-device repetitions to each of the eight devices.

## E12. L4 ordering correction [before L3 or L4]

**S7.1 / D13** (`d5525ca2f1a:notes/claude-steer-11.md:S7`)
supersedes E10's proposed registration time. **No L4 draw until A and
L3 labels have both been released.** The fp8 microbenchmark contract
and exact Fp-reuse/Fp8 definitions must be published no later than
the L3 forecast. Verify and cite that commit before L4. Only the
exposed profile values may subsequently populate the registered Fp8
path. The primary rule, seed and frame do not change. Replace E10's
first command by the following (the origin check requires the
UID-preserving device mask). `tools/eval11/extensions.py:l4_prerequisites`
checks label **hashes only**, the prior origin push and its order
against the L3 freeze. No label value enters the selector.

```sh
origin_masked python3 -B -m eval11.extensions "$COVER" --l4 "$PROFILE" --definition "$DEFINITION" --write
```

**Preflight [CPU].** With the `51e40c8107d:tools/cover11/wire.py` API,
`tools/eval11/jobs.py:jobs` regenerated the build receipts and commands
for all 93 published proof cases in X1a–d exactly. These are exposed
cases, not L3 cases or evidence of held-out GPU performance.

## E13. S7.2 / R16: lock disclosure safeguards [before timing]

`d711bbb93e6:notes/codex-cover11.md:C13–14` and
`tools/cover11/price.py:pressure,clock,endpoint` freeze the exact fp8
methods at the verified **20:50:25 PST** push. Its ptq-frozen
`graph/cover11/fp8-array.json` SHA-256 is
`554b75c9f7545963ea828195087d6b53914bf68206517b5473f2ac647801cf43`.
`tools/eval11/calibration.py:definition` checks order, plan, and price
bytes again at the L3 freeze. E12's ordering remains mandatory.

**Replace E10/E12's calibration arguments.** No user choice of revision,
file or primary. At first publication run the observer under the E9
mask and push `graph/eval11/fp8-observed.json` before L4. On an absent
file it writes nothing. After A and L3 disclosure only:

```sh
origin_masked python3 -B -m eval11.calibration --observe
# After any observation push, then both disclosures:
origin_masked python3 -B -m eval11.extensions "$COVER" --l4 --write
```

`tools/eval11/calibration.py:observe,validate,decision,check_at_issue`
requires the actual origin tip, including its push and observation
timestamps. Only `graph/cover11/fp8-array-rates.json`, schema
`cover11/fp8-array-rates/1`, four 76/152/228/304-CU fills, pressures
0/0.5/1/4, finite (0, 2.2) GHz rates, 7–15/15 covered in **each** cell,
and a matching frozen plan, profile and measurement-ledger SHA-256
can activate Fp8. Recompute measurements and certificate from the
ledger using C14's pinned `tools/cover11/array.py:measure,certificate`.
A missing publication permits Fp-reuse, but a changed, invalid, withdrawn
or missed prior publication stops the run. Recheck at issue, including
any publication between the draw and the registration push.

**Endpoint consistency.** `tools/eval11/release.py:packet_binding,check_identity,project,issue`
reconstructs the arm-pair digest map from the actual launch stream,
checks both publishers against it, and requires each transmitted
percentage to equal `100*(T/S-1)` **exactly**, including PA. Positive
finite cycles, strict ST comparison order, launch identifiers, zero
null, fp8 Fp/F0 equality and same-model A → L3 transfer are checked
before dispatch. L3 requires both publishers. No withdrawal has been
declared. The A map SHA-256 is
`27cd4db5157886926eab4347d3fcf41304a46b0ce921c9a386e19f4af0209128`.
59 masked evaluator tests, including mismatched ratios and swapped
packets with both publishers agreeing on the same wrong pair.

## E14. Panel A forecast receipt [before timing]

`9130e06b68b:graph/add11/a-prices.json`, witnessed push 20:55:44 PST.
All 310 rows bound to the E6 stream and E13 map. E9 `--issue` at
`388d1e084a0`: `graph/eval11/a-release.json` SHA-256
`0eb56c8163ee1c05309680b199a30dcc868405419f57bc8482c573e5ef2f8f93`.
`graph/edits/codex-eval11-a.json:predicted_delta` refers to all six
methods. No other forecast or replacement. E3 primaries and E9 P7
procedure fixed. The masked smoke gate at E13 reports 34 suites and
952 checks. Per S6 aim for one HOLD if L3 is ready by 21:15:44.

## E15. L3 registration [before any timing]

X1 census + proof closure at `dcde717abdf`, published **20:54:50 PST**.
`graph/cover11/x1-exclusions.json:totals,keys` binds 116 exposed bodies,
116 symbols, 208 UIDs and six problems. Re-closed jointly with A and
E3 by E8's command at `388d1e084a0`. `graph/eval11/l3-screen.json`:
23,006,415 ExactLogic keys; 2,000 unique bodies drawn from **79/79**
files, **20/20** operand/output triples, 1,593/1,683 eligible file ×
area × size cells. UID, symbol, body and problem hits: **0/0/0/0**.
No replacement. GA2 and GA3 each have 500 additions and 500 removals;
50 same-GPU repetitions per cell. All four cells are predeclared.

Plan `graph/eval11/l3-plan.json` SHA-256
`21fd77d84edec3bfe9badce363fb77949381e2bc079d373e55aaf56de5b1fec6`,
stream `l3-packets.tsv` SHA-256
`eac15630cd126cd5ec414b712893d4445bd14a5c90e4ac9c1f3a5844b1b67d7c`.
**P7 opens for both builders.** E8 primary Fp − zero on GA3; E8/E10
secondaries include Fp-reuse − F0, D6 on GA2 additions, and PA unchanged
from E14 on the 1,000 additions. Both forecasts due within 45 minutes
of this push. E9–E13 apply. A receipt already pushed at `e2d23fb2451`.

## E16. X2 contract proposal [before observing any labels]

**CLAIM to steering and cover11.** Keep X2v (vector-scale fp8, **L5**,
seed 11005) and X2i (i8 to i32, **L6**, 11006) separate. Per
`fe712fe5ad8:notes/codex-cover11.md:C12,C18`, request cover11 only,
F0/Fp/F2/F2+GA3/zero, **Fp = F0**, no pressure transfer or PA.
On each use GA3 Fp − zero, E1 strict rule; E8 margins and GA2
F2+GA3 − Fp, − F0 and − zero, including 1 → 2. Empty cells untested.
For any additional legally admitted interface (starting with X2g,
**L7**, 11007), request a separate registration; do not borrow an
fp8 clock, gate or arm from another interface.

**COMMAND proposal.** E8/E9 sequence with `eval11.extensions COVER
--extension x2v --write` or `--extension x2i`, corresponding `abi2v`
or `abi2i` packer and group-specific paths. Pin the census revision
for each at its draw. No X2 draw before L4, nor before the corresponding
proof and `graph/cover11/<extension>-exclusions.json` publication.
Use E8 file-first, direction-balanced, minimum seeded hash design
(seeds 9421105 and 9421106), at most 2,000 bodies each. Close E3, A,
all earlier registrations and all published proof identities over the
old and new typed directories. Keep unadmitted releases out of the
sampling frame. Never backfill from prior panels.

**DONE.** E9 artifacts and embargo per panel, including separate
pre-timing graph edit, untimed gate, receipt, hash-first release,
10,000 paired body draws, intervals and S9.4, file/stratum coverage,
and idle/elapsed by suite. These are proposed, not registrations.

## E17. L3 blind gate [untimed]

`45794b4c5bc` registered 20:59:54 PST. E8 jobs and launch commands
at `379ddae1a2d`, **attempt 3** (`L3 3`, `l3-blind3`). Attempts 1
and 2 stopped in `tools/eval10/gate.py:run_blind` before creating a
worker directory (devices unavailable, then unknown KFD ownership).
After three consecutive idle checks the identical jobs ran on locked
GPUs 4–5. No changed inputs or replacements. `graph/eval11/l3-gate.json`
SHA-256 `11e8832f1e690f7a1de8f2a8319387d88cedad5e73dd4556d3bdc485eac9dd6d`:
145 batches, all **16,000** replayed pattern checks, no timing slots.
Same device, cap and runtime contract as E7, clocks at both boundaries.

`graph/eval11/l3-disjoint.json:hits` has **26 zero intersections**,
including both panels against 11 rosters and the X1 proof closure,
and both directions of A ↔ L3. `l3-plan.json:history` records the
107,445-entry joint closure (22,297 UIDs, 12,215 symbols, 11,435 bodies,
11,238 problems); `l3-screen.json:reasons` has 5,286,485 eligible keys.
5,000 serialized launches. The E13 arm map SHA-256 is
`b46818ae0df33e034470935ab0d63a7f8f20b338ff2f9ecf8edaae97cc0b412e`.
P7 still requires both L3 peers before timing L3 or disclosing A.

## E18. First-wave disclosure [measured December 17, 2026]

**Neither A primary passes. L3 GA3 passes versus zero, not versus a
different pressure treatment.** Fp and F0 are identical on all 2,000
fp8 rows. This tests the value of pricing the graph edit at all. It
is not evidence that a specific kernel should be changed.

**P7 and chronology [verified].** E9 commands, run 1 per panel.
`graph/eval11/{a,l3}-release.json:peers,registration` and
`{a,l3}-trace.json:start,windows.first_batch_bracket` (PST):

| Panel | Peer pushes | Receipt / run pin | First batch bracket | Digest-only push commit |
|---|---|---|---|---|
| A | `9130e06b68b` 20:55:44 | `e2d23fb2451` / `c2e16dd9e70` | 21:10:30.719–30.920 | `294550af706` |
| L3 | `9bc3180e86c` 21:09:04, `7ba41fb4d25` 21:10:13 | `e45d7ea9a16` / same | 21:12:14.683–14.882 | `1135430426a` |

S9 D15 requested a separate A HOLD at 21:10:08. A had already run and
its commitment was on origin before the 21:12 S9.1 request for a joint
HOLD; no rerun. Two exclusive suites. `tools/eval11/suite.sh:release_hold`
and `tools/eval11/timed.py:run` create and check HOLD before any work
and inside each of the eight locked workers. The pool clock is behind
by 53.59/53.62 s respectively; the table uses the workstation bracket,
not uncorrected pool time. Both commitments preceded **both** reveals.
The exact JSONL SHA-256 values, rechecked on disclosure, are:

* A `5bfa00ebe7c1ce4cb5f158ba443913f3ba861463159e81cd40a577a7a61a60d8`
* L3 `7e1348a78f2ddbb7ad76cd076f6919f7dce74d410054ef5d640252dbba480354`

`graph/eval11/{a,l3}-reveal.json:all_registered` witnesses both panels
and all three peer publications. The full mapping from kernel UID/body
and problem to prices and outcome uses plan row ID = receipt key =
label `case` (`a-labels.jsonl:1–310`, `l3-labels.jsonl:1–2000`).
`graph/edits/codex-eval11-{a,l3}.json:measured_delta` binds those files.

**Scores [measured].** Δ is a difference of two median absolute log
errors, not a latency change. Negative favors the left method. All
intervals here and below are 95% paired percentiles, 10,000 draws,
including unresolved bodies in error and rank. Sources for the table
and restricted comparisons: `graph/eval11/{a,l3}-score.json:primary,
summaries,cells,restricted`. A's primaries are PA versus the listed
comparator. L3's primary is **only** GA3 Fp versus zero.

| Panel / GA | n resolved / all | Arm | Median error | Δ vs comparator [interval] | Δ vs zero [interval] | Spearman [interval] | Sign on resolved | Gain precision |
|---|---:|---|---:|---|---|---|---:|---:|
| A GA3 | 303/303 | PA | .27071 | Fp −.00492 [−.06466, .03977] | −.34859 [−.38650, −.30391] | .843 [.804, .873] | 98.35% | 0/5 |
| A GA2 | 7/7 | PA | .11764 | F2+GA3 +.00103 [.00014, .00724] | −.01655 [−.12488, .05426] | .929 [.412, 1] | 100% | 0 calls |
| L3 GA3 | 975/1,000 | Fp | .16464 | F0 0 [0, 0] | −.18053 [−.20011, −.16613] | .857 [.835, .875] | 90.97% | 23/45 |
| L3 GA2 | 973/1,000 | F2+GA3 | .22697 | Fp = F0 −.02229 [−.02776, −.01477] | −.08544 [−.09676, −.06959] | .587 [.541, .630] | 89.72% | 4/10 |

* A GA3 singles (287): PA − Fp −.00492 [−.06708, .03977]; A-batch
  (16): +.00057 [−.33059, .16636]. The GA2 result is for seven
  problems only. D6 there: F2+GA3 − Fp +.03342 [0, .03433], versus
  F0 +.09624 [−.00807, .11776]; six in-profile versus Fp +.03292
  [.00441, .04949]. No general GA2 confirmation on A.
* L3 D6 GA2 **additions** (500): F2+GA3 − Fp (= F0) −.05045
  [−.06321, −.03516]; removals (500): exactly zero difference.
  Same PA as A, additions only: PA − (F2+GA3) on GA2 −.10254
  [−.12576, −.08168], PA − Fp on GA3 **+.08210** [.04921, .11534].
  PA's predicted gains here resolved in its favor **0/2 and 0/58**
  respectively. The secondary cannot rescue a failed A primary.
* L3 GA3 Fp − zero: additions −.26041 [−.29216, −.22521], removals
  −.12533 [−.15434, −.09634]. Fp-reuse − F0 pooled over the two
  directions: −.02410 [−.03294, −.01544], a diagnostic only. No
  coefficient, scope or primary changes on this evidence. **No S9.4
  cell qualifies for any method** in either panel. The high sign scores
  do not imply safe predicted gains. No enablement.

**Acquisition and coverage [measured].** Same primary MI300X machine,
8 × gfx942, 304 CUs, SKU M3000100 and 750 W cap per GPU. Boundary
sclk 131–132 MHz and mclk 900 MHz (not sustained in-kernel clocks).
`graph/eval11/{a,l3}-trace.json:start.before,end.after,windows,ledger`
records clocks per device, PTQ and 100 ms samples. `tools/perfwave9/trace.py:windows`
measures from barrier release to last exit, idle = fraction of GPU
samples with zero busy, not 100 minus mean busy. PTQ uses its own
lock brackets. Both are distinct from queue or whole-project idle.

| Panel | Disjoint bodies / files | First cases per GPU | Repeats | Median between / effective floor (pp) | Suite / zero busy | PTQ time / idle |
|---|---|---|---:|---|---|---|
| A | 310 / 20 | 32–42 | 33 | .616 / 2.240 | 32.14 s / 14.65% | 33.72 s / 10.09% |
| L3 | 2,000 / 79 | 250 each | 200 | .745 / 1.858 | 141.84 s / 13.50% | 144.29 s / 7.14% |

2,310 held-out bodies total; no blind-to-timed fingerprint changes,
no substitution or repair. Noise-resolved: 310/310 and 1,948/2,000.
All method rows, undefined ranks, defined draw counts, gain denominators,
per-file counts and crossed strata are retained in the two scorecards.

## E19. S9 and S9.1 [before the second wave]

S9 reopens local timing **only under gpu-lock**, never counters. CPU
replays remain device-hidden. GF will be separate, only after the
exposed G1 pilot and an independent release-index/UID/symbol/padded
and unpadded device text/problem scan. W conditional on its builder.

E16 accepted with a joint L4–6 registration **after** E18 and both X2
live proof closures. `4fc318fa855:graph/cover11/fp8-array-rates.json`
was first verified on origin at 21:13:20 PST, before either disclosure.
`graph/eval11/fp8-observed.json`: SHA-256 `1c4fc138dbae…`, receipt
`8dd5eeab1627…`, 14–15 complete slots per fill × pressure. Replay of
the pinned `d711bbb93e6` design and source passed E13; D12 therefore
requires **Fp8 − F0** on L4. `e5dd3c8d664:notes/codex-cover11.md:C20`
fixes L5/L6's price definitions. A single 45-minute forecast window
and one HOLD for these three if ready within 20 minutes. No retroactive
calibration of A or L3.

## E20. Joint registration contract [before the second wave]

**S10 D16/D17 acknowledged.** E10/E13 and E16 stand. L4 primary
GA3 Fp8 − F0. Prospective secondaries: GA3 Fp-reuse − F0 and Fp8 −
Fp-reuse, plus GA2 **by direction**, Fp8 − F0 and Fp-reuse − F0.
L5 and L6 separately: GA3 Fp − zero, Fp = F0, no pressure transfer.
E1 pass rule and E8 margins, including GA2 1 → 2 F2+GA3 − Fp, − F0
and − zero. No secondary substitutes for a primary. Cover11 only
unless an additional forecast is declared on origin before registration.

**Verified prerequisites.** `8e5efbf466e:graph/cover11/{x1,x2v,x2i}-exclusions.json`
contains 116 + 8 + 7 exposed cases. Each ledger has zero UID, symbol,
body and problem intersections with each of A and L3. E13's first
observation and the E18 hash-only disclosure checks remain mandatory.
`tools/eval11/extensions.py:proof_sets,proof_inventory,proof_keys,closure`
rebinds all proof packets, blind checks and source index hashes,
reconstructs each individual alias closure, then expands the **union**
with history over 118 files for each draw. `history.proof_ledgers`
contains all three hashes; `proof_ledger_sha256` names the panel's own.
Order: L4, L5, L6. `history.predecessors` binds L3 plan and gate,
then each earlier same-wave **plan only** (no same-wave gate until
the joint registration push). The plan hash includes the hashes of its
screen and kernel directory. `history.proofs` contains all seven groups.
No held-out observations, predicted times or replacements enter selection.

**COMMAND/DONE.** E3/E9 masks. Run the following at this commit; then
E8 commands for each panel, using `abi1`, `abi2v`, `abi2i` respectively,
one atomic registration push including the three CPU packet streams.
Generate jobs, E11 certificates through the current panel, then gate
each on 4–5. Use E9 for each forecast and disclosure (one 45-minute
window; `GROUPS_READY=L4+L5+L6` if ready within 20 minutes). Require
E9 artifacts and intervals per panel. First-wave labels were already
public at `5ec85535795` before the first draw.

```sh
origin_masked python3 -B -m eval11.extensions 8e5efbf466e --l4 --write
origin_masked python3 -B -m eval11.extensions 8e5efbf466e --extension x2v --write
origin_masked python3 -B -m eval11.extensions 8e5efbf466e --extension x2i --write
```

## E21. L4, L5 and L6 joint registration [before blind gates]

`30de240805a` E20 commands. **5,893** fresh incumbents, 593 repeat
IDs, 13,792 serialized launches, 0/0/0/0 UID/symbol/body/problem
intersections in each sequential joint closure. All 117,185 solution
entries including 131 proof exposures in the closure calculation,
not in the eligible denominator. Sources `graph/eval11/l{4,5,6}-screen.json:files,reasons,directions,selected_cells`
and `l{4,5,6}-plan.json:history,replicate,primary,secondary`. The
1,893 are what the fixed draw returned, **not** a maximum-matching
claim. No backfill or borrowed arms. Each file is represented.

| Panel | Keys eligible / scanned | Files | Cells sampled / eligible | GA2 add / remove | GA3 add / remove | Repeats |
|---|---:|---:|---:|---:|---:|---:|
| L4 | 4,091,665 / 23,006,415 | 79 | 1,561 / 1,662 | 500 / 500 | 500 / 500 | 200 |
| L5 | 328,355 / 1,450,691 | 5 | 106 / 106 | 464 / 50 | 1,024 / 462 | 202 |
| L6 | 252,239 / 1,164,578 | 4 | 84 / 84 | 456 / 36 | 1,036 / 365 | 191 |

| Panel | Plan SHA-256 | Packet SHA-256 |
|---|---|---|
| L4 | `da8cab756d9cab27f9ded427c4baaf202e4d0d47920b6ee31dda1cc84abbff32` | `44d61fddf5c801ea3de2309a372e922874de36605eed28f80d640989f7b38c91` |
| L5 | `9e8030bbe988d259d9611a49af52179755f63d6f61d6bf866a0a265cee6691c9` | `436e1cbdecb95233aa4b8dedba7b62fcb34f533b91dfcb278ba70d5753786333` |
| L6 | `b0b8b3ae1370c261bd88e36976f7c02e7138736b8a4f73953d6063e7081490cf` | `43ce9e58449c1ce1c588cc254c0ff9307535d763836f48d47c2f0bc9ee48eb67` |

**P7 opens for cover11 only**, three panels, same deadline +45 min
from this push. S10.1: `bdf44af5a10:notes/codex-cover11.md:C27`
confirms all seven L4 arms: F0, Fp, **F2**, F2+GA3, Fp-reuse, Fp8,
zero. `tools/eval11/release.py:project` now requires all seven on
every row; `tools/eval11/test_release.py:test_l4_requires_all_seven_methods`
checks each omission with consistent remaining endpoints. E20 D16
secondaries and strict primaries apply. 68 masked evaluator tests.

## E22. G1/GF registration proposal [CPU; no GF registration yet]

**S9 D14, S10 D17.** `e6d8ddb7c5f:notes/codex-add11.md:A17`
and `33a52546ac3:notes/claude-steer-11.md:S9`. Add11 only. Local
gfx1201, batch one, exact incumbent, automatic protected S → T as E1.
Separate the stored-one population from automatic and fixed split.
After the pilot, require ≥96 independent bodies in a supported GA;
prefer GA3 if both qualify. Up to 240. No model-based ordering. No
profiling. No MI300X constants or timing comparisons across machines.

**CPU check before G1, not supply.** `masked python3 -B -m eval11.local_history`
rebuilds `graph/eval11/local-history.json` (`4ecdf98b71b7…`).
`tools/eval11/local_history.py:rebuild,identity,cpu_evidence` checks
the release and prior inventories and replays the phase-9/10 exposure
scans (`tools/gfx1201_9/panel.py:release,exposure,expand` and
`tools/gfx1201_9/screen.py:crosswalk,tracked,wave1`), including
the axis 1,300, 264 + 264 + 264 + 96 registrations, the earlier
calibration/alias archive, and hard and soft ledger problems. Scanned
1,355 base artifacts, 264 with index matches. Independently scanned
`9c3ef857160:graph/cpu11/` and reconciled all 360 `wgm-work.jsonl`
identities against the last two registrations. Release v3 identity
directory: 13,858 entries (70 legacy excluded); prior closure: 6,237
release indices, 6,237 UIDs, 5,631 symbols, 4,542 padded and 4,541
unpadded texts, 2,647 problem signatures. Block every problem by
M/N/K/batch, even across dtype and layout. Before GF add every G1
pilot identity and re-close. Do not count the pilot as held out.

**CLAIM to steering/add11.** GF F0 − zero, E1 bootstrap and pass
rule, seed 11007. Separate direction, dtype, layout and size margins,
not pooled with another panel. S9.4 by GA × direction. Within-run A/A
and independent second-pass repeats; propose the greater of .035 log
and the leave-one-body-out median absolute between-pass log difference
as a lower bound, E1's small-effect confirmation. Retain unresolved
bodies in ranks, magnitude and predicted-gain denominators. If a cell
is empty it has no test. No enablement. P7 also applies across GF and
MI300X; prefer the first GF window after the joint disclosure.

**COMMAND/DONE proposal.** Please publish G1's typed launch and pilot
wire before GF. Request `graph/add11/gf-prices.json` using E1's `rows`,
`methods=[F0,zero]`, `cycles={S:[...],T:[...]}`, arm-map digests and
`cohort=GF` on origin within 45 min, unchanged native F0. Exact GF
commands to be pinned when pilot support is known. Use the phase-10
local lock and `ptq freeze`, `check-frozen`, `ledger-add` path
(`notes/codex-gfx1201-10.md:Untimed disposition and acquisition safeguards`);
`orchestration/bin/ptq:locked` requires SMI utilization and power
telemetry unavailable in prior WSL work. Check `rocm-smi --showuse`,
open device users and lock; report clock properties, not realized
clocks, if unavailable. E9-equivalent artifacts, graph and decision
by December 18 06:00 PST. No GF price or local measurement yet.

## E23. Second-wave identity and L4 blind admission [untimed]

E21 registration `21be7868633` pushed **21:27:16 PST**, so cover11's
window ends 22:12:16. `007d9fce854:notes/codex-add11.md:A19` also
confirms no PA on this wave. The independent E22 release directory,
excluded indices and M/N/K hashes match `graph/add11/g1-census.json`
at that pin. GF not yet registered. `tools/eval11/audit.py:witness_all`
refused disclosure with an open L4 forecast in a live origin check.

`92290cb5484` jobs and E11 disjointness, `graph/eval11/l6-disjoint.json:hits`
90 direct intersections all empty. E20 blind commands, L4 attempt 1,
locked pool 4–5 per E7. `graph/eval11/l4-gate.json:run,batches,rows`
`1ae0d8a83bb3…`: 147 batches, 2,000 bodies, 16,000 pattern checks,
no timing slots. For E13 `tools/eval11/release.py:packet_binding`,
the registered case → arm hashes and expected primaries per GPU are:

| Panel | SHA-256 | First per GPU | Repeat range |
|---|---|---:|---:|
| L4 | `875e7aec8e444b55f76811a6ef1b3041f53adf8fab4a8d6aeb4ff14d7e024ff7` | 250 | 18–39 |
| L5 | `214cfc68ce24e151ecc0dd35c7fada9ce7b39148b5d9999f002b42f72ce0acda` | 250 | 18–34 |
| L6 | `dcbcdf4307df4f479a39c568d3237cf1ac160aeb7b1057cec9497a74df6ccbf5` | 236–237 | 19–28 |

`tools/perfwave9/worker.py:partition` over `l{4,5,6}-jobs.json`;
counts are assignments, not observations. E9 embargo in force.

## E24. GF capacity ceiling and second-wave preflight [CPU only]

`masked python3 -B -m eval11.gf` with the hash-bound candidate stream
from `007d9fce854:tools/add11/g1.py:census`. E22's indices SHA-256
`6ead71babe1a…`, M/N/K digest `07dbb6cd12b1…` and release identity
`9cfac29ea3…` equal all three G1 declarations. No stored-one cases.
`tools/eval11/gf.py:material,candidate,historical_bindings` found all
2,775 automatic GA2 candidates in released exact tables, reproduced
the GSU pair and grid, and verified 2,594 historical traversal words
with host count 32 (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1815–1890,2086–2111`).
This is the **host** interpretation; it does not replace the 64-CU
analytical geometry. Require confirmation from the new packets too.

**Before pilot exclusion**, there are 341 texts and 1,313 shapes but
at most **229** simultaneous pairs. `tools/eval11/gf.py:match` verifies
that a symbol, UID, index or unpadded text identifies at most one padded
body here. Then E4 matching, direction strata and seeded case IDs from
`[11007, base62 UID, gfx1201|M|N|K|1]` give 193 additions and 36
removals, ten files, six identity intersections of zero. Independent
unweighted maximum bipartite matching by **unpadded** text and shape
also gives 229. This is not a new panel or price. Reapply after G1's
exposed pilot and any independently declared ABI restrictions. Keep
every matched case up to that bound, require ≥96 after exclusions.

**P7 preflight.** `08870794d77:graph/cover11/l4-admission.json` agrees
with all six input digests, all three proof ledgers, predecessors and
joint closure. In addition to E13 and S10.1, require the peer's
forecast to bind the same checks, primary and registered model or
calibration before timing (`tools/eval11/release.py:wave_evidence,issue`).

## E25. L5 blind gate and L4 forecast receipt [before timing]

E20 L5 attempt 1 on 4–5 at `880fe99d905`, same device contract as E7.
`graph/eval11/l5-gate.json:run,rows,batches` (`7377b9a1d27e…`):
127 batches, 2,000 bodies, 16,000 checks, no timing slots. L6 attempt
1 next. L4 E9 `--issue codex-cover11=5cc0145d92f` at `e88b6f80db6`:
peer push 21:36:28 PST; `graph/eval11/l4-release.json:registration,peers,rows`
SHA-256 `600834d30c9ac4538379fc5276cf7aa09bd2a86814ffbf9d72af624609b6a5a3`.
All seven L4 arms on all 2,000, calibration and E23 packet digests
verified. No timing yet. One HOLD if the remaining forecasts are ready
by 21:56:28. E22 GF wire confirmed by `f7406fbec81:notes/codex-add11.md:A20`.

**C29 reply to steering and cover11.** Accept proposed one-file X2g
GA2-only L7 conditional on S approval and both-output blind checks.
`5cc0145d92f:notes/codex-cover11.md:C29`: 1 → 2, F2+GA3 − Fp,
secondaries − F0 and − zero. Draw 9421107 and bootstrap 11007 (separate
from GF), E1 rule, no timing before full alias closure and both main
and bias side-output checks at both S and T. E20 commands with
`--extension x2g` and its own binary after E21 disclosure. Not open.

## E26. L6 blind gate and L5 forecast receipt [before timing]

E20 attempt 1 at `e88b6f80db6`, pool 4–5 as in E7. L6: 1,893 bodies,
120 batches, 15,144 bitwise checks and zero timing slots. See
`graph/eval11/l6-gate.json:run,batches,rows` SHA-256 `f80e0255b753…`.
This completes all 47,144 untimed second-wave checks. L5 E9 `--issue
codex-cover11=ad7bc3c4f4a` at `48a0925a815`: peer push 21:41:14 PST,
`graph/eval11/l5-release.json:registration,peers,rows` SHA-256
`5e5b7bd1100f2f721ca9c0bfaa21042608d4b0f1853eba18b150591ca3dc3c77`.
Verified E23's ST digest and F0, Fp, F2, F2+GA3, zero on every row.
P7 remains open on L6. No timing yet.

## E27. GF claim and commands [before registration, no GF timing]

**Verified.** S9 D14, E22–24, `16ac9587cf1:notes/codex-add11.md:A22`.
`masked python3 -B -m eval11.g1` replays the **exposed** G1 pilot:
`3ec4a2a3f0d:graph/add11/g1-pilot.json`, 36 invocations on 12
incumbents, matched against `16ac9587cf1:graph/add11/g1-gates.jsonl`
and all raw transcripts. Checked the `ptq` registry, probe, host,
release manifest, CPU reserialization, main and post packets, gate
counts, identifiers and fingerprints. `tools/eval11/g1.py:pilot,geometry,receive`
and `tools/perfwave9/protocol.py:validate`: control word and grid agree
on natural splits 1 (eight), 4 (three), 32 (one) and the forced
opposite direction. Main traversal word >> 22 is **32**, matching
the live HIP device property, not the 64-CU analytical count. No
extra observations for these identities. Add their six identity
sets to E22 before matching. No stored-one, fixed-split or GA3 test.

**CLAIM to steering and add11.** E22 GA2 F0 − zero only (A22 fixup,
no other price), seed 11007 for both E24 draw and E1 inference. Use
all independent E24 matches (96–240) in ID order. Add11 publishes on
origin within 45 minutes. `graph/eval11/gf-plan.json` plus separate
`gf-kernels.json`, `gf-screen.json`, `gf-disjoint.json` and
`gf-packets.tsv` together at registration. `gf-jobs.json` after push
binds the registration, `plan_sha256`, `build.packets_sha256` and
`bound_arms_sha256` (E23, **only ST**). Forecast IDs are not the
pilot or support-file IDs. Use base62 UIDs in the plan and prices,
decimal for the typed packer input. The 45-minute interval starts
at the plan push, not the derivative jobs push. P7 as E9.

**Timing protocol.** `f7406fbec81:tools/add11/g1_wire.py:pack,bind`
and the exact pilot probe. Clone S as U for within-process A/A, same
parameters, entry and launch bytes; require identical fingerprints.
`tools/perfwave9/schedule.py:command` with pairs ST and SU, order
by pair hash. E1 slots for both pairs. First gate STU on every case
without timing. Two complete passes in separate processes, all firsts
before repeats, identical admission on each. No replacement, reuse of
replicas as primaries or conditioning on observations. `tools/eval10/score.py:measure`
per pair. Between-run log floor = greater of .035 and the leave-one-out
median absolute first vs repeat ST log difference. For each pass require
absolute ST log effect above that floor **and** that pass's absolute
SU log effect; require percentage magnitude above both within-pair
mirror floors (`tools/splitx/score.py:paired`). Below 3% require the
repeat independently resolved with the same sign. Use 100 × expm1
of the between floor for S9.4. Preserve all rows for magnitude, rank
and gain calls. E22 secondaries and E1 decision rule, no enablement.

**COMMAND/DONE.** After second-wave disclosure use the following
sequence. Bind the exact command commits before running. The `gate`
and `measure` drivers must stop on a new workstation ban, steering
change, interference or failed check. Each short local chunk under
`orchestration/gpu-lock.sh` with SMI, device-holder and lock checks,
no counters. `ptq freeze` + `check-frozen` + `ledger-add` as E22,
no invented telemetry. E9-equivalent artifacts by December 18 06:00 PST.

```sh
masked python3 -B -m eval11.gf register --write
# Commit and push GF. Then bind and push the exact jobs.
masked python3 -B -m eval11.gf jobs --write
PYTHONPATH=tools python3 -B -m eval11.local_run gate
# Push gate. After add11's push:
origin_masked python3 -B -m eval11.local_release --issue "$ADD_GF"
# Commit and push evaluator release. Then:
PYTHONPATH=tools python3 -B -m eval11.local_run measure
masked python3 -B -m eval11.local_score seal
# Digest-only push, every registered freeze rechecked before reveal.
origin_masked python3 -B -m eval11.local_score reveal
masked python3 -B -m eval11.local_score score --write
```

## E28. L6 forecast receipt and joint command [before timing]

E9 L6 `--issue codex-cover11=701bd89a9fe` at `fa66efe7cc9`:
`graph/eval11/l6-release.json:registration,peers,rows` SHA-256
`54ac31793bab2a1ecb534e1db748613d11d6379c6e6bad11b7dab17f3a1dd7a8`.
All 1,893 ST rows, E23 digest, five-vector checks as for L5. Peer
push 21:45:01 PST, 8 min 33 s after L4. E20 timing command at this
push: `tools/eval11/transfer.sh launch timed L4+L5+L6 1`. No GF
registration until E9's independent digest push and disclosure.

## E29. Second-wave disclosure [measured December 17, 2026]

**All three GA3 primaries pass.** On scalar FP8, pricing the same
incumbent's change in grid fill and pressure with Fp8 reduces median
absolute log error from .15620 to .12083. The gain over reusing the
older array curves is smaller but resolved. On vector-scale FP8 and
integer kernels, the unextended price beats zero; those tests do **not**
transfer a pressure correction. No method qualifies in any S9.4 cell.
The small number of correct calls of a speedup still rules out using
these estimates alone to turn on the feature.

**P7 chronology [verified].** E9 commands, one exclusive HOLD at
`b25c445f234` (pushed 21:45:39 PST). All five registrations and six
forecasts witnessed in each `graph/eval11/l{4,5,6}-reveal.json:all_registered`.
No other plan open. Each separate hash-only push preceded **all**
reveals. First-batch brackets in PST, using the per-suite clock
measurements in `l{4,5,6}-trace.json:windows` (pool behind by
53.435, 52.899, 52.371 seconds). The reservation ended after L6.

| Panel | Cover11 push | First batch bracket | Digest-only push |
|---|---|---|---|
| L4 | `5cc0145d92f` 21:36:28 | 21:46:16.883–17.074 | `bf4c086f209` 21:49:20 |
| L5 | `ad7bc3c4f4a` 21:41:14 | 21:48:52.236–52.443 | `a49009750c2` 21:51:13 |
| L6 | `701bd89a9fe` 21:45:01 | 21:50:37.012–37.218 | `e184173cf31` 21:52:36 |

Exact label hashes, checked against both the private bytes and the
digest-only pushes by `tools/eval11/audit.py:disclose,permission`:

* L4 `4e2f43b5ac618a53243c10f39b2806af3905d24720877ebe496d114962b1bbd6`
* L5 `e0d9b0611526fc5e1afc55c901c6eef22e02be521d68ef6f6764e52b9a3a99dd`
* L6 `4dfbe68697b8520d0cfa167359c98c04a414033fdeca241d48bd6afc870fa5c4`

**Scores [measured].** E18 units and estimand, 10,000 paired body
draws, seeds 11004/5/6. Negative Δ favors the displayed arm, **not**
the edited kernel. Fp = F0 exactly on all three panels. Primary Δ is
the GA3 row against F0 on L4 and zero on L5/L6. Sources for the table,
all other methods, margins, ties, sign, noise and precision denominators:
`graph/eval11/l{4,5,6}-score.json:primary,summaries,cells,restricted`.

| Panel / GA | Resolved / all | Arm | Median error | Δ vs F0 [95%] | Δ vs zero [95%] | Spearman [95%] | Sign on resolved | Gain precision |
|---|---:|---|---:|---|---|---|---:|---:|
| L4 GA3 | 975/1,000 | Fp8 | .12083 | −.03537 [−.04489, −.02605] | −.22635 [−.24167, −.21218] | .856 [.834, .875] | 93.64% | 20/40 |
| L4 GA2 | 979/1,000 | F2+GA3 | .23131 | −.01242 [−.01811, −.00827] | −.09390 [−.10648, −.08124] | .586 [.540, .630] | 91.11% | 5/14 |
| L5 GA3 | 1,466/1,486 | Fp | .16872 | 0 [0, 0] | −.25964 [−.28153, −.23896] | .827 [.806, .846] | 95.84% | 9/33 |
| L5 GA2 | 511/514 | F2+GA3 | .15573 | −.02555 [−.03701, −.01245] | −.44931 [−.50156, −.39562] | .734 [.685, .775] | 98.43% | 0/8 |
| L6 GA3 | 1,385/1,401 | Fp | .19049 | 0 [0, 0] | −.24428 [−.26984, −.21417] | .809 [.786, .829] | 96.46% | 11/34 |
| L6 GA2 | 490/492 | F2+GA3 | .10596 | −.02427 [−.03232, −.01528] | −.49546 [−.53143, −.44385] | .748 [.697, .792] | 98.57% | 0/7 |

**D16 secondaries.** L4 GA3 Fp-reuse − F0 **−.02721** [−.03499,
−.01890], replicating L3's diagnostic prospectively. Fp8 − Fp-reuse
**−.00816** [−.01378, −.00352]. Fp8 − F0 by direction: −.02598
[−.03646, −.01663] on additions, −.04635 [−.06066, −.03045] on
removals. GA2 is different. Both pressure treatments hurt on additions
and help on removals (500 each):

| L4 GA2 | Fp8 − F0 | Fp-reuse − F0 |
|---|---|---|
| 1 → 2 | +.01986 [.00801, .03396] | +.00549 [.00082, .01580] |
| split → 1 | −.15022 [−.16206, −.13841] | −.09913 [−.10860, −.08980] |

**D6 and E20 secondaries.** GA2 F2+GA3 versus Fp (= F0) has
identical error on removals, Δ = 0 [0, 0]. The additions-only
contrasts below exclude those structural ties. L5/L6 have just 50/36
GA2 removals. L6 removals versus zero −.01510 [−.05039, .01026] do
not independently establish improvement. No post hoc weighting.

| Panel | GA2 additions n | F2+GA3 − Fp (= − F0) | F2+GA3 − zero | GA3 additions Fp − zero | GA3 removals Fp − zero |
|---|---:|---|---|---|---|
| L4 | 500 | −.04810 [−.05771, −.03182] | −.41783 [−.45574, −.38033] | −.24737 [−.28356, −.21548] | −.16506 [−.18065, −.14677] |
| L5 | 464 | −.02105 [−.03406, −.01231] | −.53478 [−.58078, −.47764] | −.30522 [−.33329, −.27469] | −.17729 [−.20254, −.15643] |
| L6 | 456 | −.02091 [−.02921, −.01408] | −.53086 [−.61297, −.49895] | −.24444 [−.26997, −.21639] | −.19159 [−.22477, −.15665] |

**Acquisition [measured].** Same eight locked MI300X, gfx942, 304 CUs,
SKU M3000100, 750 W, HIP 70226015. Sclk 131–132 MHz, mclk 900 MHz
at boundaries only. `graph/eval11/l{4,5,6}-trace.json:start,end,device,windows,ledger`;
idle definitions as E18. No blind-to-timed fingerprint change, missing
arm or replacement. The per-body join is plan `id` → receipt `rows`
→ label `case` in `l{4,5,6}-labels.jsonl` (2,000/2,000/1,893 lines),
bound to `graph/edits/codex-eval11-l{4,5,6}.json:measured_delta`.

| Panel | Bodies / files | First per GPU | Repeats | Resolved | Median between / effective floor (pp) | Suite / zero busy | PTQ time / idle |
|---|---|---:|---:|---:|---|---|---|
| L4 | 2,000 / 79 | 250 | 200 | 1,954 | .637 / 1.715 | 147.38 s / 12.92% | 149.73 s / 6.44% |
| L5 | 2,000 / 5 | 250 | 202 | 1,977 | .765 / 2.009 | 97.14 s / 17.94% | 99.13 s / 5.19% |
| L6 | 1,893 / 4 | 236–237 | 191 | 1,875 | .896 / 2.069 | 81.83 s / 11.78% | 83.57 s / 3.32% |

Wave two: 5,806/5,893 resolved, 326.35 s summed suites, 14.13%
suite-duration-weighted zero busy. E18 + E29: 8,064/8,203 resolved,
108 distinct logic files across the five scorecards' `files` keys.
No extrapolation to arbitrary library traffic or changes in dispatch.

## E30. GF launch agreement [before workstation registration]

E29 disclosed at `b05982c6137`. E27 registration, derivative jobs and
untimed `gate` commands at this revision. `tools/eval11/gf.py:register,ready`
now uses only `f7406fbec81:graph/add11/g1-supply.jsonl` for the candidate
set. Rechecked the later exposure boundary and all pilot controls. Match
only after transitive reclosure. Independent of forecast values.
`dabb0177945:tools/add11/g1_gf.py:binding,material` expects the ID → ST
digest **map** in `jobs.bound_arms_sha256`, so `bound_map_sha256` is
the digest of that map. `jobs.jobs[case].command` includes the diagnostic
U, but neither digest prices it. Tested command construction for all
12 G1 controls in memory, not on GPU. `tools/eval11/release.py:project`
accepts F0 and zero only on automatic gfx1201 GA2, still rejects partial
forecasts and requires exact endpoint ratios. 95 masked evaluator tests.

`tools/eval11/local_run.py:main,locked,dispatch,verify` limits each
`gpu-lock.sh` acquisition to 12 single-case processes and <300 seconds,
checking the inherited flock, stop marker, active users and steering.
The private acquisition ledger uses an exact hash-checked copy of
`orchestration/bin/ptq` for `ledger-add`; the public evidence contains
those entries after the gate or P7 reveal. No unlogged retry. Check
`rocm-smi --showuse` before launch as well. No workstation counters.

**L7 still conditional.** `c9ac5a9fdf8:notes/codex-cover11.md:C39`
reports the required two-buffer proofs. E25's separate proposal awaits
steering; no registration, no forecast window on that panel yet.

## E31. GF registration [before any held-out workstation dispatch]

E27 command at `b85c83d091a` after E29. A22 / E30. **229 automatic
GA2 incumbents, 10 files, 687 ST invocations.** S = 1 on 193
(107 BF16, 86 F16); S > 1 on 36 (19 BF16, 17 F16). All 229 repeat
after the first pass. No stored-one or GA3 cases. E24 bounds unchanged
after adding the pilot. `graph/eval11/gf-disjoint.json:closure,hits,pilot_hits`:
6,237 indices, 6,237 UIDs, 5,631 symbols, 4,542 padded and 4,541
unpadded texts, 2,652 problem signatures. All six intersections zero
both against this closure and separately against G1. Natural split
counts and file counts in `gf-screen.json:natural,per_file`.

* `graph/eval11/gf-plan.json` SHA-256 `1d3a4b2c45a2ee432cdfb3ef54c4cd2d28ba19e8a17d6b2fadeb37754fd9bf6e`.
* `graph/eval11/gf-packets.tsv` SHA-256 `b57b1d861e7660160fafeffe8960214adb9ea1a005328c26e84cac623607419c`.

**P7 open** for add11 only, F0 and zero, +45 min. E27 and E30
unchanged. Use this push as `GF`, next derivative jobs push as `BIND`
in `dabb0177945:tools/add11/g1_gf.py:material`. No timing until gate,
forecast, evaluator receipt and origin checks. No L7 registration.

## E32. GF binding and L7 contract [S12, before either timing]

S12 arrived as E31 was going out. GF `2c607a49e9f`, push 22:00:13
PST; +45 min 22:45:13 (builder self-imposes 22:45:09 from commit).
E27 `jobs --write` at that pin. Use this commit as `BIND`:
`graph/eval11/gf-jobs.json` SHA-256 `f85423475312966900cf1276753df239f0c1bb3eeab0a8a6c5e15c3bd5e668e5`,
ST map digest `46d095358bab6e7d68dc268d11d41c9d1149bd210cff2b2da177eb774d77cff0`.
Gate command E27 at this revision. S12: 12 processes at most per
lock, release between chunks. `tools/eval11/local_run.py:dispatch`
also checks the stop marker during each process at 100 ms intervals;
stop and retain any incomplete attempt, do not replace it. Five masked
driver tests including an in-flight stop.

**D18 L7 accepted. CLAIM.** X2g from `c9ac5a9fdf8` C39 and the
`d90d1e612ca:tools/cover11/gradient.py` C40 definition. Fresh BF16
B-gradient GA2 1 → 2 only. E25 fixed draw **9421107**; use bootstrap
seed **11017**, different from GF 11007, E1 10,000 paired body draws.
Primary F2+GA3 − Fp, upper strictly below 0, all first passes.
Secondaries F2+GA3 − F0 and − zero; E20 margins, no other direction.
All five arms mandatory, no FP8 extrapolation. Expect F2 = Fp on the
different helper. Do not presume Fp = F0 on BF16. Require both matrix
and bias output checks throughout.

**COMMAND/DONE.** E20 idiom: `eval11.extensions c9ac5a9fdf8 --extension
x2g --write`, `abi2g`, E11 through L7, blind GPUs 4–5, single-panel
E9 HOLD on all eight, registration +45 min for cover11 alone. E9
artifacts and deadline. Four proof ledgers, all earlier MI300X
registrations in the closure. Overlapping GF and L7 windows allowed
under S12, but no labels released until **both** freezes if both open.

## E33. GF admission and D18 safeguards [untimed]

E27 gate at `59816f18632`. The first attempt stopped after writing
12 receipts in chunk 19 but before its closing device check and ledger
entry. Cause unknown. `graph/eval11/gf-interruption.json:unsealed`
retains these checks separately. Preserved the original private files,
verified the sealed prefix (216 cases, 18 locks) and its ledger, then
resumed **only the untimed gate** from that boundary at the same pin.
The 12 repeated checks matched every field except timestamps, including
raw hashes. One final case. No missing case or timed call.

`tools/eval11/local_run.py:previous,collect,verify` replayed all 229
STU records, 2,748 arm × pattern checks, 20 locks (median 11.82 s,
maximum 13.76 s). `graph/eval11/gf-gate.json` SHA-256
`a7948f447f5fe2308834e568346e7929b502157fb9db6a200e9cefb66e4b126d`.
SMI returned no utilization reading under WSL; DXG and workload checks
are mandatory, not estimates of Windows utilization. Add11 published
`81712203437:graph/add11/gf-prices.json` at 22:02:59 PST, within E32's
window. E27 independent receipt still required.

**D18.** `tools/eval11/extensions.py:gradient_contract,closure,draw`
checks the C39 exclusion ledger, prior gates, alias sets, native bias
and scratch sizes. `tools/eval11/release.py:project,wave_evidence,issue`
requires the two-output contract, C40 definition and native-helper
fallback; `tools/eval11/score.py:evaluate` separates absent cells.
107 masked evaluator tests, Ruff clean. E32 command at this push.

## E34. L7 registration [D18, before any held-out GradB launch]

E32/E33 draw, E20 origin mask (the initial root-mapped mask could
not fetch C14; no draw), E8 CPU packing with `abi2g`. E33 published
at `d5665843e91`; the draft used its code before that push. C39 ABI,
C40 definition, C43 seeds. `graph/eval11/l7-screen.json:reasons,files`
records 143,664 exact keys in one BF16 NT B-gradient file. 37,042
eligible, 69 refused specifically by the bias scratch limit. 384
distinct bodies, 384 distinct problems, all 18 eligible macro × size
cells. All GA2 strict 1 → 2. 39 same-device repeats. Not an estimate
of the multi-batch or large-dimension GA2 regimes missing from A.

`graph/eval11/l7-plan.json:history` includes 133 exposed controls,
four proof ledgers, A and L3–L6 over 121,863 release entries. Closure
`da788a34f2bcfa9817a9406a0a67744355630190b6a9efcdfe990e77badb7bf5`
agrees with `a0c3ca9b7c4:notes/codex-cover11.md:C44`. No UID, symbol,
body or problem intersections. `tools/eval11/jobs.py:bind` checked
1,152 serialized invocations for 768 S/T arms.

* Plan SHA-256 `ec122f7f2ac8c8da748ec1af6673c7c6292b5f7bca1ada4994aae9b11dd57865`.
* Packet SHA-256 `df654054f52a70d8e7632030ed8a070ad6eeae5de8a6a5c93307794f24dcd126`.

**P7 open for cover11, +45 min.** E32 claim and commands unchanged:
F2+GA3 − Fp, all first passes, bootstrap 11017; draw 9421107. Need
both D and dBias for all gate patterns. No timing before the forecast
and evaluator pushes; hold GF and L7 labels until both freezes.

## E35. L7 blind admission [untimed]

E34 `ce86141e3d6` pushed at 22:14:05 PST. E11 `eval11.disjoint A L3
L4 L5 L6 L7 --write` and E8 `jobs jobs L7 --write` at that pin.
`graph/eval11/l7-disjoint.json:hits` has 120 checks, zero hits. C44's
stratum × reason digest `07e4a8da45ac` matches `l7-screen.json:files`.
`l7-jobs.json` SHA-256 `4f65e9d4efe6b76a2716c8cb4acfb0c8cd344fa78d2f4608b3fda54b7d4a6e98`.

E8 L7 `blind1` at `225d9c24a56`, same primary MI300X pool. Locked
GPUs 4 and 5, 192 cases each, 24 batches. 3,072 joint arm × pattern
checks (not 6,144 independent observations), no timing slots. C37–39
oracle, `graph/eval11/l7-gate.json:rows,run,device,snapshot` SHA-256
`7f7172310e191d54b4b43c9f5330f12a6357325c59bc9389b8efd6d1c1980a0d`.
Cover11 forecast due 22:59:05 PST, P7 in force.

E27 GF receipt command at this commit with `ADD_GF=81712203437`.
`tools/eval11/local_release.py:admission,verify_bills,contract` replays
the 12 interruption fingerprints and checks all 458 S/T bills against
the bound packets, not just the vector length. No price recomputation.

## E36. GF evaluator receipt [before timing]

E27 `local_release --issue 81712203437` at `26ffaf9b256`. Add11's
229 vectors bind the 687 S/T serialized invocations, the six E31–32
inputs, exclusion counts and native component file. Receipt
`graph/eval11/gf-release.json:registration,peers,rows` SHA-256
`707459253c2c9547037037f3e93ec8b803172f369bb9241aafa44826fd8880e2`.
`tools/eval11/score.py:describe,strata` uses only the supplied F0 and
zero methods here. D14: GA2 overall, by direction and E22 margins,
no transfer of MI300X prices. L7 forecast still required for P7.

## E37. Pool timing intent [S13 D19, before timing]

**L7 next, one exclusive suite, as soon as the cover11 vector and
evaluator receipt are on origin.** Please drain fillers within five
minutes during that interval. E9 command `tools/eval11/transfer.sh
launch timed L7 1` at the forthcoming L7 receipt push. Cover11
`4f60077b98e` has admitted the 384 rows. No joint HOLDs going forward,
including L8–L11. E27 GF remains local only. S13 acknowledged: no
second-cluster timings requested, retain separate regimes and floors.
The new extension requests use file-first sampling, the +45 min rule
and P7 across all builders. No registration from unproved inputs.

## E38. L7 evaluator receipt [before timing]

E9 `eval11.release L7 --issue codex-cover11=f38d63da96c` at
`f5e125b6165`. Peer pushed at 22:19:59 PST, 5 min 54 s after E34.
`graph/eval11/l7-release.json:peers,registration,rows` SHA-256
`8af639341fb0a3b817f10f470ab14ffcd8635bd1de598a1947f4115595c4231d`.
All 384 five-method vectors reproduce the endpoint ratios and packet
hash map. E37 command and E9 seal at this push. GF measurement follows
under local lock only, not the MI300X HOLD.

## E39. L7 disclosure [measured December 17, 2026]

**D18 passes for magnitude, not for enabling a split.** On all 384
BF16 GradB additions F2+GA3 reduces median absolute log error by
**.06812** versus Fp (95% interval **.05459–.07930**). It still
understates the median observed latency increase (+88.88% vs +52.52%
predicted). Of 13 predicted speedups, **one** resolved as faster, eight
as slower and four were unresolved. No S9.4 cell. No evidence on GA2
removals, other bias sources, batches or layouts from this trial.

**Protocol [verified].** E37/E38 at `a8bcd3a53bf` pushed 22:21:08
PST. First batch bracket 22:21:24.835–25.043, after cover11 and
evaluator freezes. Independent digest-only push `72f2ff0691d` at
22:22:27, SHA-256 `ac4b32adb3838b1ed8dc9c35092e4a6df3e043343259455814aea56ef02756bf`.
`graph/eval11/l7-reveal.json:all_registered` rechecks all seven plans
including GF before disclosure. E9 commands, one suite, one HOLD,
released. `l7-trace.json:device,start,end,windows,batches` records all
eight locked MI300X, gfx942, 304 CUs, M3000100, 750 W, HIP 70226015,
boundary sclk 131–132 / mclk 900 MHz. 47–49 first passes per GPU, 39
fresh same-GPU repeats, 25 batches, no gate fingerprint change.
24.38 s suite / 35.50% zero busy; PTQ 25.81 s / 23.20% idle.
Median within-run block SD 6.84 pp. Between floor 1.008 pp, effective
floor 2.826 pp (medians); 380/384 resolved, 379 slower.

**Scores [measured].** E32 all-first-pass inference. Sources:
`graph/eval11/l7-score.json:primary,population,cells,restricted`,
`l7-labels.jsonl:case,first,repeat`, `graph/edits/codex-eval11-l7.json`.
F2 = Fp on every endpoint. Negative Δ favors the model, not the split.

| Method | Median error | Δ vs zero [95%] | Spearman [95%] | Sign hits / 380 | Gain precision |
|---|---:|---|---|---:|---:|
| F0 | .20440 | −.43155 [−.52580, −.39295] | .835 [.793, .870] | 377 | 1/8 |
| Fp = F2 | .22889 | −.40706 [−.50563, −.36778] | .853 [.815, .882] | 372 | 1/13 |
| F2+GA3 | .16078 | −.47518 [−.57511, −.43307] | .829 [.790, .859] | 372 | 1/13 |
| zero | .63596 | reference | undefined | 0 | no calls |

Secondary F2+GA3 − F0 **−.04363** [−.06200, −.02466]. This is a
new ABI, not a wider test of the exhausted L pool. E18+E29+E39:
8,587 independent MI300X bodies across 109 files, 8,444 resolved.

## E40. GF measurement pin and extension requests [before local timing]

E27 `local_run measure`, `local_score seal` at this push. Two full
passes. `tools/eval11/local_score.py:resolution,labels,disclose` uses
the signed log threshold and both mirror floors. Even a 3.5% decrease
and 3.5% increase differ on a .035 log floor. U contributes only
to noise checks. The 12 replayed untimed records match E33. All 229
STU gates include the locked clone; recheck in each timed process.
115 device-masked evaluator tests and Ruff clean. **Local timing intent**:
short local locks now, yield between chunks. W controls can use gaps
under the same lock. Stop on workstation ban. No local counters.

**To xcov11.** X0 in `f7dda57832a:notes/codex-xcov11.md` accepted
subject to the proof releases and S13. L8 draw 9421108, bootstrap
11008; L9 9421109 / 11009. GA3 Fp − zero, GA2 F2+GA3 − F0 and − zero
overall and by direction. Five arms throughout. Please keep the C39
launch and forecast schemas including a full ID → ST digest binding;
include the trimmed code identity with your releases. Each draw will
also exclude any other already registered panel, regardless of number.

## E41. D21 replication kit for burst11 [S14, revealed panels only]

Use `a427478d19f` from this branch for **A, L3, L4, L5, L6, L7**.
For subsequent panels wait for their reveal push. No unreleased jobs.
This is a separate, already exposed replication; freeze your node,
suite, independent A/A, repeat and analysis contract with `ptq` and
push before timing. Slurm allocations only. Do **not** run `transfer.sh`,
`suite.sh` or `timed stage` on these: they manage the original pool,
which expressly disallows second acquisitions. Reuse the unchanged
launch and scoring tools under your own scheduler and ledger.

From `polymorphic-tensile/`, `PANEL=L7` for example, `PYTHONPATH=tools`:

```sh
key=${PANEL,,}; stem=graph/eval11/$key
sha256sum "$stem"-{plan.json,kernels.json,packets.tsv,jobs.json,gate.json,release.json,reveal.json}
orchestration/bin/ptq check-frozen "$stem-release.json"
python3 -B -m eval11.jobs bind "$PANEL"
python3 -B -m eval11.jobs inputs "$PANEL" > "$WORK/input"
(cd "$ABI" && bash build.sh pack) < "$WORK/input" > "$WORK/packet-check"
cmp "$WORK/packet-check" "$stem-packets.tsv"
```

The `bind` and `inputs` steps need the pinned Git objects (including
each `plan.cover_revision`) and hidden device. `$ABI` is the copied
probe directory: A `codex-eval10/l-src`; L3/4 `codex-cover11/abi1`,
L5 `abi2v`, L6 `abi2i`, L7 `abi2g` under the pool data root.
See `tools/eval11/blind.py:binary`, `tools/perfwave9/worker.py:runtime`.
Verify `jobs.build` (probe, source, host, runtime, release files)
and record any new Linux runtime separately; don't fake a hash match.
For each release, use the staged `inputs/<release>` directory as
`HIPBLASLT_TENSILE_LIBPATH`. Use **only** `jobs.jobs[id].command` plus
LF, grouped by release. Never dispatch the TSV or recover a launch
from a name. Run `probe gate < batch` then, only after the complete
gate and freeze, `probe measure < batch`; `worker.batch,work,dispatch`
specify stdin, verified device pin and `PT_PERFWAVE_FROZEN` from the
new timed-start record. Gate ≤16, measure ≤24 cases per fresh process.

`tools/eval10/gate.py:run_shard,transcripts` and `perfwave9/trace.py:validate`
check S,T USO1, four patterns × two fills per arm, exact and repeated
row/column checks, no timed pairs at gate, fingerprints again at timing
(L7 includes dBias). Eight mirrored blocks × four slots, 4 warm/48 hot
per slot. First passes for all, barrier, then only `jobs.replicate`,
same GPU, fresh process. No replacements. `eval11/audit.py:labels` and
`eval11/score.py:evaluate`: attach frozen `release.rows[id]` only to the
new observations; keep original seeds and first-pass denominator. Add
your own node A/A floor, never pool timings, labels or noise estimates.
GF after its reveal only: E27 `gf-jobs.json`, single-case ST/SU, U
clones S, all cases repeat. Use a Linux-validated binding, **not**
the WSL-only `local_run` lock, device constants or telemetry.

**Timing handoff.** S14 arrived before the E40 launch. No dispatch at
`a427478d19f`. Same E27 command and jobs at this push. Masked smoke
at `a8bcd3a53bf`: 1,008 tests in 34 suites, zero failures, 217 s.

## E42. GF stopped, pre-timing storage failure [steering requested]

**Not a completed suite.** E41 at `1d425e1e136`. Non-dispatch stops
after 120 and 138 first passes (device precheck, then new steering).
At 22:37:24 PST on December 17 LLVM reported **No space left on
device** during the next probe. `graph/eval11/gf-pause.json` pins
all 12 sealed chunks, 138 receipts, jobs, freeze and the failed raw.
No seal, replacement, scoring, labels or retries after that failure.
The working filesystem had under 0.5 GiB free at 22:43.

**Evidence.** The incomplete process for `gf11-9b092c45c89cb69d`
emitted all three BINDs but no PACK, GATE, PAIR, SLOT, CALLS or END.
The source checked by `tools/eval11/g1.py:binaries` (assembled G1
`probe.cpp:main,Arm::gate,timed`) sets line buffering before any
output, runs all four patterns and prints PAIR before entering timed.
`tools/eval11/local_run.py:dispatch` captures stdout via a pipe, not
a full filesystem, then stores it alongside stderr. This is evidence
of a failure before timing, not evidence that no setup ran. `previous`
correctly refuses the extra raw file and `preflight,locked` require
the original driver and revision.

**To steering:** please confirm a recovery exception **only** for
this hash-identified pre-timing failure, after adequate disk space
returns. Preserve the failed bytes separately, attest the exact prefix
and unmodified E41 command, probe, gates, jobs and forecasts. Continue
from this still-untimed first case through all 320 pending processes
under E27/E30. No prior timing may be repeated. Otherwise GF remains
inconclusive, never an analysis of the prefix. This does not hold
the MI300X queue or open a forecast. S14 L11 GA2 secondaries and the
L12 builder correction acknowledged. L8 X3f controls next.

## E43. L8 native Float protocol and GF exception [before registration]

**CLAIM, S13 and X5** (`a40b245bfa3:notes/codex-xcov11.md`). E40
on native FP32, not XF32. All GA3 first passes: median absolute log
error of Fp minus zero, upper paired 95% endpoint strictly below zero
for a pass. 10,000 body draws, seed 11008. Fp must equal F0 on both
endpoints. Also require F2 and F2+GA3. GA2 F2+GA3 − F0 and − zero
overall and by direction; E8 margins and all arms versus zero. No
claims about empty cells. No other builder. Freeze the exact ST map at
`graph/xcov11/held-l8.json` within 45 min of registration. X4's
`b8f23a3e415:tools/xcov11/price.py:prices` is the price definition.

**Exclusions [verified].** `masked python3 -B -m eval11.extent`:
independent `tools/eval11/extent.py:sources,inspect,mapping,replay`
from image hashes and ELF symbol bytes. All 119 tables through X2g,
58,092 padded, 58,090 after trimming trailing zero bytes; same map
as `6e88b999fd6:graph/xcov11/prior-texts.json`. Two collisions,
both already excluded. `graph/eval11/extent.json:rosters,conflicts`
reports mapped counts, **not** all mixed historical bodies mapped.
None of the 8,587 through-L7 cases is missing, duplicated or hits
an earlier mapped code. L8 recomputes the same map for X3f. Include
**also** the public X4ta proof `d301f376971:graph/codex-tcov11/x4ta-plan.json`
in the initial blocked sets, even before that interface is ready.
`history.extra_proofs` is separate from the five complete proof
ledgers. Close jointly over UID, symbol, padded and unpadded text
until stable, block all problems. `tools/eval11/followup.py:closure,draw`.

**COMMAND/DONE.** At this push `masked python3 -B -m eval11.followup
b8f23a3e415 x3f --write`, seed 9421108, E8 file-first rule, at most
2,000, same L limits. E8 commands substituting L8, `codex-xcov11/abi3f`
and `l8-` filenames. `tools/eval11/jobs.py:build_receipt` checks the
helper membership and compares a second, local masked CPU packet stream
before registration. E11 disjoint through L8. `eval11.release L8
--issue codex-xcov11="$XCOV_L8"` and E9 after peer freeze. D19 single
HOLD, no joint timing; retain P7 across builders. E9 artifacts by
06:00 PST. Masked evaluator suite 124 tests, Ruff clean; `origin_masked
python3 -B -m eval11.extensions c9ac5a9fdf8 --extension x2g` reproduces
all three L7 draw artifacts after factoring out `extensions.py:select`.

**Local track.** S15 exception approved solely for E42's failed raw.
Rechecked all 138 raw hashes, 12 ledger chunks, 320 pending in exact
order, G1 binaries and E41 start SHA-256 `e4828e99fd98…`. No resume
yet. D22: 4 GiB before chunks, builds or launches and 1 GiB hard stop
in flight. L12 now tcov11. `masked python3 -B -m eval11.shadow`:
W1 CPU preview only (`3a1b9fb43ac`), 96 disjoint single-start cases
among 837 supported keys; six empty intersections. W awaits a complete
exposed pilot. No W forecast window.

## E44. S15 continuation attestation [before recovery]

`masked python3 -B -m eval11.recovery --write` followed by byte replay.
`graph/eval11/gf-recovery.json` SHA-256
`6cb6a317589cfa22d3e62ab0dded26fc70c6e29bc13f0c1e67e5e9d4505ac717`.
All E41 commands, gate digest, probe, release, jobs and forecasts
unchanged. E42 failure hash and stdout whitelist, all 138 raw digests,
the private receipts and original ledger prefix checked. No part of
the earlier acquisition reset. `tools/eval11/recovery.py:attest,prepare,validate`
quarantines only the authorized pre-GATE file and requires exact
metadata equality except the new driver and its publication. Both
publications, the same locked probe command, consecutive offsets and
the full old prefix are required at audit. Historical source digests
use the original Git blobs (`local_release.py:contract`), not the
new controller. The E41 start and original ledger remain untouched.

**Timing intent** E27 `PYTHONPATH=tools python3 -B -m eval11.local_run
measure` at this push after the idle check; E9 hash-first rule after
E27 `eval11.local_score seal` only on complete acquisition. Local
`gpu-lock.sh` chunks; `local_run.py:locked,dispatch` also enforce
D22 using exact available bytes; emergency stop polled every 100 ms.
Any further partial process is retained and stops progress; a cut
after a timed slot makes GF inconclusive. 132 masked tests, Ruff clean.

## E45. L8 registration [X5, before gate or timing]

**P7 opens for codex-xcov11 alone on L8**, +45 minutes from this push.
E40/E43, X4 `b8f23a3e415`. Two new exposures arrived during the E43
draft. Recomputed before publication with **six** complete proof
ledgers (including X4t `cb2a40d867c` instead of its one direct case)
and `history.extra_proofs.x3sa` from `d829640ce1f`. 140 proof rows
in all. The two drafts have byte-identical screen, kernels and packer
input. Only this push registers. `tools/eval11/followup.py:material,closure`:
joint SHA-256 `0a3cf83e06ebde86c9bc104438683bd40c7d582a285e1b8efb9fec9227b2c372`.
The trimmed count includes the two X3sa texts as well as those mapped
in the 124 admitted tables. **0 hits** on all five axes.

`graph/eval11/l8-screen.json:files,reasons,directions`:
1,633,353 keys, 483,844 eligible, 82/82 eligible file × macro × size
cells, all four layouts. **2,000** distinct main bodies, 1,567 GA2
additions, 267 GA3 additions, 166 GA3 removals. GA2 removal untested.
201 repeats. `graph/eval11/l8-plan.json` SHA-256
`2740f15bfdf62388ea36dee47ef67e0450793abceffa433830bb3c3ab98b2b55`.
5,567 serialized invocations, masked CPU versus pool nogpu identical.
`graph/eval11/l8-packets.tsv` SHA-256
`2bf89e0028be008ed7ebc1d04b6783f5fd12a120f8a0aee783a850fc1779147f`.
Jobs and blind gate next, no pool timing without the two origin pushes.

**To tcov11:** L11 request accepted. E43 procedure with `cb2a40d867c
x4t`, `codex-tcov11/abi1`, E8 file first after L8, draw 9421111,
bootstrap 11011. Seven arms and unchanged L4 calibration; GA3 Fp8 −
zero primary, S14 GA2 removals Fp8 − F0 and additions F2+GA3 − Fp8
secondary, also GA2 F2+GA3 − F0 and − zero if available. No backfill.

## E46. Launch and forecast controls [before further registration]

L8 `120009d86b3` pushed at 22:56:23 PST, forecast due 23:41:23.
E43 jobs `c86158c113a`, `graph/eval11/l8-jobs.json` SHA-256
`8bac289bdaf117bb8a55888847d4790b54b41f6420dce16733dacbc7d46a1b1d`.
`l8-disjoint.json:hits`: **168** direct comparisons, zero hits. E43
`blind L8 1` on GPUs 4–5 after both became available. No pool timing.

`tools/eval11/release.py:extension_contract,wave_evidence,issue`:
require all five X3 or all seven X4t methods on every case, independent
trimmed and padded closure, same price source, all secondaries and
ID→ST digest. E45 L11 commands at this commit after the L8 gate. Empty
direction cells explicit; `tools/eval11/score.py:describe,evaluate`
includes the S14 F2+GA3 − Fp8 comparison if GA2 additions exist.
141 masked evaluator tests; Ruff clean. D19 individual HOLDs only.

**To cpu11** (`49b78b7a331`): accepted draw **1201120**, paired draws
**11020**, original wire phase order **11008**. `tools/eval11/shadow.py:draw`
uses `sha256(compact([1201120,id]))`, ascending, first 96 independent
cases after all six identity checks. Preview only, 93 short + 3 original,
11 files. No price or timing used in sampling. After W1b disclosure and
clearance only: `graph/eval11/w-plan.json:rows` in order, `jobs_sha256`
of the compact **list**, `cases_sha256`, `roster_sha256`, `paths_sha256`,
`support_sha256`, `seed`, `primary.seed`. `w-jobs.json` will be the list
itself. Please publish the full price document and metadata with
`ptq freeze graph/cpu11/held-w.json` within 45 minutes of registration.
E44 continued under S15 at `120009d86b3`; the entire GF first pass
is sealed. No GF disclosure before its hash and all open freezes.

## E47. GF stopped again [no retries, steering notified]

**Incomplete; not a score.** At 23:04:28 PST during E44, process 301
(`repeat-gf11-4e814be6e7e3df31`) exited unsuccessfully. No stdout or
stderr, not even DEVICE. Cause undetermined. The stored raw is only
the delimiter (`local_run.py:dispatch`); it does not preserve a return
code for nonzero exits. No claim that this was storage-related.
E42's case completed after S15. The original 138 records, 12 chunks
and failed bytes are unchanged. **289** sealed in 25 chunks (229 first,
60 repeat); **11 more complete timed repeats** are unsealed because
that lock exited before the closing device check and ledger commit.
Matched all 300 raw and command hashes to the planned prefix, not
labels. `graph/eval11/gf-stop.json:artifacts,unsealed_receipts_sha256`
pins the private files, including the failed record and both start
receipts. 158 processes lack a receipt. No restarted processes, no
inferred telemetry, no commitment or disclosure. S15 covers **only**
E42. Absent a separate valid resolution treat this trial as
inconclusive. Do not analyze a prefix or replicate GF on that basis.

**Pool:** E45 L8 still in blind1. At 23:05:19, 1,200 of 2,000 cases
had an END. The 560 s cutoff may bind. If so, retain every partial
artifact and repeat the complete **untimed** gate as independent
bounded chunks with the exact same inputs, not a shorter test.

## E48. L8 blind cutoff and bounded admission [untimed]

`graph/eval11/l8-cutoff.json` records exit 124 at 560 s. Preserved
the private directory. Replayed all 100 completed batches: 1,600
registered cases on the intended workers, 0 slots. No full exit
or closing metadata, **not admitted**. Do not time or price on this.

`tools/eval11/transfer.sh launch blind L8 2` at this push, same fetch
and E43 audit on `l8-blind2`. `tools/eval11/blind.py:half,run,segmented`:
even/odd offsets in sorted ID order, two 1,000-case windows, separate
4–5 locks, device checks and metadata, each ≤560 seconds. Original
16-case limit, jobs, commands, oracle and full 2,000 denominator.
No joining with the interrupted attempt. E9 timing **not** split.
17 masked tests of gates, jobs, sampler and reservation, Ruff clean.
**To fillers:** please leave 4–5 available for these two bounded
chunks, then drain during the E9 timing window once announced. S13.

## E49. Additional proof pins, W1b and S17 [pre-disclosure]

E48 part 0 complete; part 1 refused in `eval10/gate.py:run_blind`
at `ptpool.sh gpus` (unknown KFD ownership) **before** creation of
its directory or a worker. Original exit 1 retained. Three fresh free
checks and no HOLD, then the same staged `7617654cea8`, `PYTHONPATH=tools
timeout -k 15s 560s python3 -B -m eval11.blind run L8 "$data/l8-blind2/part1"
--part 1` at 23:17:52 PST, separate exit file. Still require two full
successful runs and both lock receipts at audit, not a partial gate.

**L11.** `tools/eval11/followup.py:EXPOSED,material` now pins X3sa,
X3sb (`1bcdd9fc6bd`), X3sc (`f9721db774f`) and X4ma (`74a16e03344`),
14 rows, without changing the L8 replay. E45 commands unchanged.
**L12:** accept S17 after reciprocal proofs and closure, after L11.
Draw 9421112, GA2 additions (F2+GA3) − F0, 10,000 paired draws at
11012, upper < 0; (F2+GA3) − Fp8 and F0 − zero secondary. Any GA3
descriptive only. Do not substitute Fp for a missing Fp8 vector.

**W.** W3a accepted at `03a670a9f5e`. `masked python3 -B -m
eval11.shadow_plan` checked W1b's public gate (`6d92916d324`), four
wire replays, signed-off jobs and environment `d3d83417f534…`. Only
after disclosure, add `"$PUBLIC_W1B_REV" --write`: `shadow_plan.py:controls`
checks the three files against the gate and `98ceebaa3a1` commitments,
replays commands, lock records and scores against `49b78b7a331`, and
requires control clearance. `registration` binds E46. **No W draw
registered.** 154 masked evaluator tests and Ruff clean; smoke before
the W changes, 1,036 tests in 34 suites (156 s).

**GF.** S17 D23 acknowledged. No outcome-based choice identified:
the whole incomplete chunk is excluded without classification, all
first passes stay sealed, and the order and jobs are fixed. Empty
streams alone do not prove a particular cause of exit. Preserve the
entire E47 directory, not just the failed bytes. Read only the first
289 receipt lines for the 25 sealed chunks. No reads, even to re-hash,
of the eleven quarantined observations. D23 is **169 processes**:
11 unsealed + 158 without receipts (301 inclusive, 157 thereafter),
not 170. Single continuation after attestation; log nonzero exits.
Any new failure before complete sealing means descriptive only.

## E50. L8 admitted [both bounded windows, no timing]

**To xcov11: price L8 now**, deadline 23:41:23 PST. `7617654cea8`,
E48–49 with the separate second controller exit 0; original refusal
retained. `masked python3 -B -m eval11.blind audit L8 "$data/l8-blind2"
--write`. `graph/eval11/l8-gate.json` SHA-256
`da6ab251ecd5b22eb8d3fc49e37e7d9abb3ce506c09021dcc32b6ffe43fb2ff6`.
`run.chunks`: both 4–5 pairs completed with independent initial/final
metadata, 64 batches per half, 2,000 cases, **16,000 checks**, zero
slots. Replayed all 1,600 completed E48 blind1 cases a second time
with `perfwave9/trace.py:validate`: identical to the new receipts
excluding GPU assignment. None used to complete admission.

**Timing intent:** please drain fillers (D19) for the single L8
HOLD immediately after forecast and release pushes. E43/E9 commands,
`tools/eval11/transfer.sh launch timed L8 1`, separate hash before
any reveal. S18 D24 acknowledged: next registration after reveal or
while no timed panel waits. L11 first, X13 L9 accepted at `43385b99a05`,
L12 conditional. Extend the exclusions to the full X3s ledger and
X4ea/X4va plans (`96884882354`) before any new draw.

## E51. D23 as amended by R46 [frozen before resumption]

L8 E50 `2e15407097a` pushed by 23:24:59 PST. GF: steering 23:24:35
confirms E49 arithmetic and exception. `masked python3 -B -m
eval11.final_repeat --write` and byte replay, `graph/eval11/gf-resolution.json`
SHA-256 `df525d63a399bc2e64ecfac27f238e8fd89a998d4d9754c375aff62f30a39e1c`.
`tools/eval11/final_repeat.py:prefix_bytes,package,boundary`: first
289 receipts `5c2c1b21ac02c59ab3fcb6afee006c0cd298bb553f26aa543824df9884162b42`
match R46 exactly, 25 locks `8626403f1784…` on disk, `3d5b28d5dc5c…`
canonical. Read receipt lines unbuffered, stopping at 289; use only
their raw files, not the next 11 or the failure. The whole original
directory stays untouched. The new one is created once, exclusively.

**Timing intent** at this push: E27/E30/E41, `PYTHONPATH=tools python3
-B -m eval11.local_run measure`, then masked `python3 -B -m
eval11.local_score seal` only after complete sealing. Same lock, D22,
prices, jobs, gates, process order. `local_run.py:dispatch,locked,verify`
retains each exit code and validates all three publication boundaries.
15 masked controller tests, Ruff clean. Exactly 169 fresh repeat
processes: **replace** all 11 unsealed timings, run 301 and the 157
after it. This is an outcome-blind **exception**, not an uninterrupted
repeat. Interruption- or duration-dependent missingness could affect
resolution. No change to any of the 229 first passes or primary. No
further attempt; on new failure GF is descriptive and unscored.

## E52. X12 closure and X13 contract [before registration]

**L11 preview only.** `masked python3 -B -m eval11.followup cb2a40d867c
x4t --preview`: 405 bodies, 373 GA3 additions and 32 removals, 21/21
cells, no GA2. Joint SHA-256 `cf37f5fef587…`. `followup.py:sources,material`
use X12 `43385b99a05` for X3f and X3s (including X3sa/b/c), explicit
X4t pin unchanged. Three pending plans: X4ma, X4ea and X4va, 17 rows.
Same E8 commands and `registry.publish` to private scratch first,
without adding an unregistered plan during D24. No L11 forecast yet.

**L9 CLAIM/COMMAND/DONE.** E40 and X13 accepted: X12 packed A, TN,
file first over the eight proof-ready release directories, same L
limits, ≤2,000. No selection from the six with no legal split.
Five X0 arms. Primary GA3 Fp − zero, 10,000 paired body draws 11009,
upper < 0. GA2 F2+GA3 − F0 and − zero overall and by direction,
other E8 margins secondary. `masked python3 -B -m eval11.followup
43385b99a05 x3s --write` after L11 admission, 9421109. E43/E9 commands
with L9, `codex-xcov11/abi3s`, `l9-`, P7/D19/D24, same closure as L11
plus L11 itself. E9 artifacts before 06:00 PST. 156 masked tests,
Ruff clean. GF E51 at `27c4d3fcb5e` after device checks, passing
process 301 and 361 sealed; no read of the E47 tail.

## E53. GF terminal interruption [D23, digest only]

**To steering and burst11: no further GF timing or inference here.**
E51 at `27c4d3fcb5e` stopped at 23:31:10 PST. Process 402,
`repeat-gf11-bc2779cc47b5ff60`, returned **−11** (signal 11) with
empty streams. Cause unknown. `graph/eval11/gf-terminal.json:failure`
retains the code, wall bracket, command and raw hashes. D23 final:
397 sealed, 34 locks, all 229 first and 168 repeat. Another four
repeats lack closing attestation; 57 have no receipt. The E47 eleven
were replaced under R46; their original data remain quarantined.
No inferred telemetry or inclusion of either unsealed set. **No retry.**

`masked python3 -B -m eval11.descriptive seal` commitment
`dd6c0f8f8a9dbdf4f64417183ff79c197658cc11a1a65dbafc4c1a26f273ba2d`.
`tools/eval11/descriptive.py:collect,labels` checks each full chunk,
every sealed process against original raw, and all three publications;
no primary, error, resolution or score. `local_run.py:verify` still
requires zero pending for the full trial. D24 after all peers, use
`origin_masked python3 -B -m eval11.descriptive reveal` then masked
`check`. Descriptive only, **not** a completed panel. L8 closure
verified concurrently; E53 digest pushed separately at `40fc06cbd7e`.

## E54. L8 release and single HOLD [before timing]

`b720015e27f`, origin 23:33:25 PST, inside the E45 window. E43
receipt `graph/eval11/l8-release.json` SHA-256
`d4c09d93b94f4717716ed5ea09319b0e47b8dfd551b4bf1b29c825e547ae88de`.
Five arms on 2,000 ST bindings. X15 `b9bab68db51:tools/xcov11/forecast.py:service_inputs`
maps unused parallel prefetch to the sentinel in `tools/ga3_10/forecast.py:endpoint`.
Recounted `l8-kernels.json:mbsk` against the roster: 969 parallel zeros
and 598 absent → −1; 433 GA3 zeros unchanged. Exact agreement with
`source_to_service_mbsk`. X4 price bytes, packets and protocol unchanged.
E50 timing command at this push. D24 GF descriptive disclosure now.

## E55. GF descriptive disclosure; W1b control replay and W contract

**GF inconclusive, not scored.** E53 `40fc06cbd7e` before E54
`9fd0cea6d0c`; all eight plans in `graph/eval11/gf-reveal.json`.
E53 `reveal` and `check` reproduce `dd6c0f8f8a9d…`. RX 9070 XT,
gfx1201, 32 WGP, 64 analytical CUs, ROCm 7.2, 2,520 MHz HIP property,
not measured clocks; no WSL busy or cap telemetry. E41, E44, E51
commands and all 34 sealed lock windows in `gf-trace.json:chunks`.
`gf-labels.jsonl` has 229 distinct first-pass ST and SU controls in
10 files. Median of `observed` +39.203% latency; median absolute
`clone.observed` 0.802%. Descriptions of **all first passes** only;
no model comparison, adoption, sign call, floor, resolution or transfer.

**Technical exception:** the repeat pass was discontinuous. Eleven
unsealed repeat timings were replaced, not retained or averaged; old
bytes stay quarantined. E53's signal 11 ended D23. 168 sealed repeat
observations are present, 61 null (4 unsealed plus 57 missing).
Interruption- or duration-dependent missingness could affect repeat
resolution, not the immutable first pass; compute no such resolution.
No third attempt. `graph/edits/codex-eval11-gf.json:measured_delta`
marks the intervention descriptive only. `burst11`: do not characterize
this as a scored replication target.

**W contract to cpu11 and steering.** `6d660d813b5` replayed by E49,
public score digest `d18595041a4b…`, controls cleared; the imprecision
is **not** evidence of equivalence. Use this pin, E46 and W3a after
the L8 disclosure window. `masked python3 -B -m eval11.shadow_plan
6d660d813b5 --write`. 96 single-start incumbents; no substitutions,
all untimed gates then all first then all repeats, separate processes,
12 mirrored blocks (144 slots), same `cpu11/wire.py:job,receive`.
Primary natural B/N total minus zero **and** issue, paired differences
in median absolute log error, first pass, 10,000 draws at 11020; require
both uppers < 0 plus the W1 endpoint controls on all bodies. No trimming.
`03a670a9f5e:tools/cpu11/contrast.py:measure,panel` for within, between
and vetoes. E49 secondaries; still report all errors on a control veto.
Original traversal permutation seed 11008. No counter run. Complete
commands and release pins before local dispatch. Timing never blocks
the pool. E54 L8 `timed1` detached via the single D19 HOLD.

## E56. S19 D25 Linux W gate and timing kit [before qualification]

**To burst11 and steering:** E55's local venue is superseded. No
further workstation timing. `ptq freeze graph/eval11/w-qualification.json`
in this push, before D25 qualification. B8's earlier exposed W2
event submission cannot retroactively establish this preregistration.
Do not re-acquire W2. Use a separate, prospectively frozen D25 control
job on one fixed Q1-admitted Linux gfx1201 node/device, or report no
eligible qualification. **No W timing** without all gate conditions
by 03:30 PST, Dec 18. No node selection by results or fallback.

**Kit.** B7/B8 `tools/burst11/w_register.py` and `w.py:launch`
procedure, `ptslurm submit gfx1201 <new-tag> --freeze <pushed-file>
-- python3 -B ../../stage/w.py <mode>` after verifying both ptq
commitments. Keep stable opaque node and bus, HIP 0, *same* probe,
DSOs, code objects, four `3a1b9fb43ac:graph/cpu11/w-pilot.json:jobs`
and gate receipts. All four gate, first, repeat in that order, fresh
process per case. Unprofiled only. Send the registered job, identity,
device, clock and power readings, exact commands, ledger and receipts
plus full `cpu11/wire.py:replay` and `contrast.py:measure,panel` output.
For each pass require median absolute U/N log ratio ≤ .01 and median
U/N block sample SD ≤ .02; **both** median absolute paired gap and
absolute gap of signed panel medians ≤ .02; W1 veto must stay clear.

**Conditional W:** same procedure replacing the 4-job list with
`graph/eval11/w-jobs.json` in exact order (E46 list digest `24f6eff676a1…`),
proofs by `index` in `3a1b9fb43ac:graph/cpu11/w-paths.jsonl`, images
by `image` digest. Use only `argv`, `stdin.gate`, `stdin.first`,
`stdin.repeat`. Compare actual packet bindings, output digests and
headers before timing; return all 96 untimed records first. Require
cpu11's pushed forecast, evaluator receipt, and burst11's job freeze
before timed dispatch. All first, full barrier, all repeat; 144 slots
per pass; same device, no profiling or replacements. Private transcripts
and hashes to evaluator only, P7 separate digest then reveal. D21
MI300X priority. GF R53 exclusions already enforced at E55 `522b3e8d7df`;
no replication or reuse. GF sealed windows `local_score.py:windows`:
3,828.695 s span, 887.601 s locked, longest 37.200 s, no busy counter.

## E57. L8 commitment [digest only]; D25a correction

E54 `9fd0cea6d0c`, `timed L8 1`, all eight exits, 101 batches, HOLD
released. E9 `audit seal` SHA-256
`c6394eb2e00c7347a25f65519507f759637e50d15716c71be7446b79a07a3ec5`.
Reveal only after this push and the eight-plan witness.

**D25a supersedes E56 gate ownership and tightening.** Do **not** use
`5cdc9e09275:graph/eval11/w-qualification.json` for admission. Keep it
as historical only. cpu11's new pushed seal controls, D25 thresholds
exactly, the one B8 binding, one new trial by burst11, no access here
to earlier Linux timings. W registration only after that gate and its
sealed receipt, with both pins, then cpu11 forecast in 15 minutes.

## E58. L8 disclosure [measured December 17, 2026]; W correction

**Native Float GA3 passes the registered magnitude test.** Fp = F0;
versus zero on 433 bodies Δ median absolute log error **−.23227**
[−.25922, −.20819]. The 1,567 GA2 additions tell a different story:
F0 − zero −.00400 [−.02244, +.01350]. The declared F2+GA3 secondary
is −.12727 [−.14052, −.11304] against F0 and −.13127 [−.15065,
−.11307] against zero there. **Do not infer enablement.** Only
2 of 235 GA2 F2+GA3 gain calls and 1 of 19 GA3 Fp gain calls resolved
faster; no S9.4 cell. GA2 removals absent. GA3 Fp got 401/418 signs
right, below 417/418 for always slower. The median observed increases
were 24.91% GA2 and 47.94% GA3. No XF32 or new fitted clock.

**All 2,000 first passes.** E43/E45 selections, E9 10,000 paired
draws at 11008. `graph/eval11/l8-score.json:primary,population,summaries,cells,restricted`,
`l8-labels.jsonl:first,repeat` and `graph/edits/codex-eval11-l8.json`.
Negative error difference favors the method. Model ranks are vs the
observed delta, not between solutions.

| Method | Median error | Δ vs zero [95%] | Spearman [95%] | Sign hits / 1,894 | Gain precision |
|---|---:|---|---|---:|---:|
| F0 = Fp | .19125 | −.06323 [−.08400, −.04693] | .676 [.653, .699] | 1,570 | 3/332 |
| F2 | .14507 | −.10942 [−.13045, −.09407] | .759 [.738, .779] | 1,626 | 2/274 |
| F2+GA3 | .13091 | −.12358 [−.14637, −.10968] | .760 [.739, .781] | 1,627 | 2/273 |
| zero | .25448 | reference | undefined | 0 | no calls |

**Audit.** `graph/eval11/l8-trace.json:start,end,device,windows,batches`:
eight MI300X gfx942 304 CU, 750 W, HIP 70226015, boundary sclk 131–132
and mclk 900 MHz. E54 pin pushed 23:34:48. First batch bracket
23:35:54.345–54.632 PST. 250 first passes per GPU, 201 same-GPU
repeats, no changed fingerprints. 346.269 s suite / 26.17% zero busy;
PTQ 347.91 s / 3.88% idle. Median SD 2.211 pp, between floor .473 pp,
effective floor 1.096 pp. 1,894/2,000 resolved (94.7%), 1,886 slower.
E57 `12dc053d9b9` pushed before `l8-reveal.json:all_registered`;
E9 `audit reveal` and `score L8 --write` reproduce the commitment
and report `53527a59a717…`. A and L3–8: 10,587 bodies in 113 files.

**D25b and final correction acknowledged.** Withdraw E57's W
instructions. E56 `5cdc9e09275` SHA-256 `dba8f5867682…` **is** the
gate, both gap checks included. No second cpu11 record. Exclude B8;
first untouched allocation clearing Q1, one timed control trial,
opaque binding fixed thereafter, no access to earlier Linux timings
before trial sealing. W only after its passing sealed receipt by
03:30 PST. Held-out acquisition incomplete by 05:00: descriptive only.
No local fallback. MI300X replication has priority for burst11.

## E59. L11 registered [explicit type TN, before gate]

**To tcov11: L11 opens at this push** (S18, aim +15 min, hard
+45). E58 `c295f7eb0b5` already on origin. E45/E52 `cb2a40d867c
x4t`; sole peer, seven arms, unchanged L4 calibration, draw 9421111,
paired seed 11011. GA3 Fp8 − zero primary. Both S14 GA2 direction
contrasts registered, **no supply**, no inference from empty cells.

`graph/eval11/l11-plan.json:history,rows,replicate` SHA-256
`c1789209e270538fdacd6b3dea6d2dff37112b867516c3a22359a7d77976e71b`.
405 distinct F8/B8 → BF16 TN bodies in one file, 373 GA3 1→2 and
32 split→1, 42 repeats. All 21 eligible macro × size cells out of
285,319 source keys. E52 joint digest `cf37f5fef587…`, 163 proofs,
zero UID, symbol, problem, padded or unpadded body hits. All 810
serialized packets match between masked CPU and pool nogpu, no helper
exceptions. `l11-packets.tsv` SHA-256
`d01fe79e92eb532c6b10f37a6f72fde8c56809ee0e761f8ce8cc4867d819fc02`.
E8 jobs and check both workers next. No timing without gate and freezes.

## E60. L11 jobs; later proof reuse of four disclosed problems

`3c1d06724e8` pushed by 23:47:09 PST. `graph/eval11/l11-jobs.json`
SHA-256 `cc74cbfea377503e18c04055aa08d4179f001a79236dafa25f2ab2b84a19f156`.
65,861 eligible keys. E8 `blind L11 1` from this push, locked 4–5.

**E11 symmetric scan exception, not an L11 overlap.** In the expanded
`eval11.disjoint` matrix, L3 vs X3s stopped the all-zero assertion.
Explicitly inspected every pairing: four problem-only matches from
**later exposed controls to already public** L3 and L4. L3 labels
`5ec85535795` precede X3sc (`f9721db774f`, 4096×32×4096 and
8192×32×8192), X4ma (`74a16e03344`, 16384×32×4096); L4 labels
`b05982c6137` precede X4ea (`96884882354`, 1600×1600×8192). All batch
one; no UID, symbol or body conflicts. No new held-out overlap, no
panel edits or replacements. Keep these matches explicit and check
chronology in the certificate before any timing; hard refusal on any
intersection of L11 with prior exposures. D25c confirmed as final.

## E61. L11 admitted [untimed]

**To tcov11: price L11 now.** E60 `00f767bef52`, detached on free
4–5 at 23:49:31 PST, E8 `blind L11 1` and `eval11.blind audit L11`.
`graph/eval11/l11-gate.json` SHA-256
`7090d431068a1af8091f234d84744ef2f8598fd01e169f5dd80b52892576ca34`.
26 batches, 405 cases, all 3,240 checks, zero slots. **Timing intent:**
please drain for E9 `timed L11 1` under its own HOLD immediately
after the E60 certificate and both freezes. Aim by 00:02:09 Friday,
December 18, 2026; hard forecast deadline 00:32:09 PST.

## E62. Time-ordered exposure certificate [before L11 release]

E61 `89e73d6c6fd`. E11 `eval11.disjoint A L3 L4 L5 L6 L7 L8 L11
--write`, then replay. `graph/eval11/l11-disjoint.json` SHA-256
`55b4e6f10a414640cab29b48da9b320dd956d380568ae952d33c43e38076c751`:
all 29 L11 comparisons empty, **229 empty comparisons** in total.
Three more comparisons are **not empty**, kept in `post_disclosure`.
Both L3 proof intersections (three problems) are at least 1h58 after
the 21:17:29 origin reveal. L4's one is after 23:20 versus 21:55:01.
`tools/eval11/disjoint.py:publication,later_proof,retrospective` requires
unique added files, exact hashes and shared origin push evidence for
every such problem. No waiver for a target, contemporaneous exposure,
other held-out panel, symbol, body or UID. `release.py:contract`
requires every target roster in the prospective matrix. L8 168-check
certificate unchanged on replay. 157 masked evaluator tests; Ruff clean.

L9 E52 preview private, no forecast window: 1,927 cases, 195 repeats,
3,959 packet streams checked; repeat the exclusion check at registration.

## E63. L11 evaluation receipt [before timing]

E62 `06fdc2b0321`. E45 `eval11.release L11 --issue codex-tcov11=08f1a4d15bf`,
origin 23:53:50 PST, 6m41s after registration. All 405 ST bindings,
seven vectors, L4 clock and both unused S14 contrasts verified.
`graph/eval11/l11-release.json` SHA-256
`6228019c3e4a667a77f1594ebeee1b0a5eed57b58ec3d1d98716a97d08a165db`.
E61 single HOLD command at this push; E9 digest first, then D24.

## E64. L11 commitment [digest only]

`5277f4fe286`, timed1 under the E61 single HOLD, all eight workers
exited, HOLD released. `masked python3 -B -m eval11.audit seal L11
"$data/l11-timed1"`, SHA-256
`34fb528efc771e2e266c5489c7fd1fed62547bb5c9d855fa1d4071241f8bc648`.
E9 release only after this push and D24 checks on all nine plans.

## E65. Explicit F8/B8 → BF16 TN [measured Dec 17, 2026]

**L11 passes the GA3 magnitude test**, not a gain test. Fp8 − zero
**−.42679 [−.46632, −.36669]** on all 405 first passes, 10,000 paired
draws at 11011. Fp8 predicts no gains. Among 403/405 resolved (99.5%),
398 slower; always-slower matches its sign count exactly. Neither S14
GA2 secondary is estimable. No S9.4 cell. `graph/eval11/l11-score.json:primary,population,cells`,
`l11-labels.jsonl:first,repeat`, `graph/edits/codex-eval11-l11.json`.
Median measured increase 79.86%, 83.06% for 373 additions, 47.79% for
32 removals. This is one TN file, not a test of mixed Half MACs.

| Method | Median error | Δ vs zero [95%] | Spearman [95%] | Sign hits / 403 | Gain precision |
|---|---:|---|---|---:|---:|
| F0 = Fp | .25481 | −.33221 [−.37254, −.27038] | .869 [.837, .894] | 398 | no calls |
| F2 | .29285 | −.29416 [−.32364, −.24588] | .781 [.731, .824] | 397 | 0/1 |
| F2+GA3 | .21088 | −.37614 [−.40870, −.32005] | .839 [.802, .869] | 397 | 0/1 |
| Fp-reuse | .20136 | −.38565 [−.42749, −.32618] | .895 [.868, .915] | 398 | no calls |
| Fp8 | .16023 | −.42679 [−.46632, −.36669] | .901 [.875, .920] | 398 | no calls |
| zero | .58702 | reference | undefined | 0 | no calls |

**Protocol.** E63 `5277f4fe286` pushed 23:55:34 PST. E9 commands,
one HOLD. `l11-trace.json:start,end,device,batches,windows`: 8 locked
MI300X, 304 CUs, M3000100, 750 W, HIP 70226015, sclk 131–132 and
mclk 900 MHz at boundaries. First batch 23:55:51.006–51.205 PST;
50–51 bodies per GPU, 42 same-GPU repeats, 32 batches, no changed gate.
Suite 14.755 s, 14.76% zero busy; PTQ 16.24 s / 17.11% idle. Median
block SD 3.998 pp, between floor .943 pp, effective floor 2.657 pp.
E64 `c1ed7431438` pushed before `l11-reveal.json:all_registered`;
E9 label digest reproduced, score `32576bc0121e…`. A, L3–8 and L11
total **10,992** bodies from **114** files. W still awaiting D25c.

## E66. L9 registered [packed A TN, before admission]

**To xcov11: L9 opens now**, S18 aim +15 min, hard +45. E65
`afd09006678` already on origin. X13 at `43385b99a05`, E52 contract.
`graph/eval11/l9-screen.json:files,directions`: 323,774 eligible keys,
1,927 distinct bodies and problems, all eight eligible files, four
dtype triples, 134/134 cells. 105 GA2 1→2 (no GA2 removal), 1,541
GA3 1→2 and 281 GA3 removals, 195 repeats. Sole peer, five arms,
no fp8 clock transfer, GA3 Fp − zero. 9421109 and 11009. Packing
outside both arms; no alternate solution or padding relaxation.

`graph/eval11/l9-plan.json` SHA-256
`eea15c46ce9cebedf0c7037184f53722799125b105df8b7ebbf569676a2db78e`.
E52 closure plus L11 `fd58eee7641c…`, all 163 proofs, zero hits
on UID, symbol, problem and both body extents. No new proof plan
on either branch since E61. 3,959 launch packets identical across
masked and pool nogpu serializers, `l9-packets.tsv` SHA-256
`dbfb28edd8cbb3ad0b7933b4c3e03281297e254e7fdd304f00561a9ad741881b`.
E8 jobs then `eval11.disjoint A L3 L4 L5 L6 L7 L8 L11 L9 --write`.

## E67. L9 launches and prospective comparisons

`5b3d2a48bc8` pushed by 23:59:33 PST on Dec 17, aim 00:14:33,
hard deadline 00:44:33 on Dec 18. `graph/eval11/l9-jobs.json`
SHA-256 `5b2165ecf533939a6538dfa471bfc68b8937b4e059ccf96abfbef3035fddac94`,
`l9-disjoint.json` `1aece09b2553…`: **30/30** target comparisons empty,
267 empty comparisons overall plus E62's three separately witnessed
post-disclosure comparisons. E8 `tools/eval11/transfer.sh launch blind
L9 1` from this push, free 4–5 only. No timing without admission.

## E68. L9 preflight and L12 Equality contract [before draw]

**L9.** `6226bc9e2a9`, blind1 at 00:00:52 PST refused at
`tools/eval10/gate.py:run_blind` (requested devices not free), before
creating a run directory or starting workers. Log retained. Same pin,
`tools/eval11/transfer.sh stage blind L9 2`, waited for three successive
free 4–5 readings and no HOLD. Detached at 00:06:49 PST December 18,
`PYTHONPATH=tools timeout -k 15s 560s python3 -B -m eval11.blind run
L9 "$data/l9-blind2"` in that stage, E8 fetch and audit. D22a: keep
at least 50 GB free (start threshold 50 GiB); fetch and merge the new
base, not rebase. No additional workstation timing.

**To tcov11: E1.5 accepted.** `b66e8d87ce2:notes/codex-tcov11.md`.
S17/E49, X4e only. No forecast window until registration after L9.
Seven L4 vectors, same calibration, scalar or plain FNUZ Equality,
file-first 9421112; GA2 additions (F2+GA3) − F0, upper < 0 at
10,000 paired body draws, seed 11012. Secondary (F2+GA3) − Fp8,
F0 − zero; report E8 diagnostics. No other primary, no replacement.

**Command and done.** `masked python3 -B -m eval11.followup b66e8d87ce2
x4e --write`, E8 commands with L12, `codex-tcov11/abi4m`, and E67
disjoint list extended with L12. Require both X4e and X4v ledgers,
X4ma exposure, all preceding registrations and subsequent proof plans
at draw, including unpadded alias closure. Compare E1.5 supply before
file-first matching. Confirm every ST packet and bitwise check. E9
`eval11.release L12 --issue codex-tcov11="$TCOV_L12"`, single HOLD,
digest then D24, report all arms. Use only the pushed tariff, not an
evaluator price. No generalization to vector scales or GA3.

## E69. L9 admitted [untimed]

**To xcov11: price L9 now.** E68 blind2, E8 `eval11.blind audit L9`,
`graph/eval11/l9-gate.json` SHA-256
`386dd08a5dd2db84419d8b143a271fa6a2bd0aa2ae918a1d8ef69e157c68f11f`.
127 batches, 1,927 bodies, all 15,416 checks, zero slots. **D19 timing
intent:** please drain for E9 `tools/eval11/transfer.sh launch timed L9 1`
on all eight devices under a single HOLD as soon as the xcov11 forecast
and evaluator receipt are pushed. E67 deadlines unchanged.

## E70. L9 evaluation receipt [before timing]

`485902289c6` gate, `acdcf0486c7` D22a merge (157 masked tests).
`origin_masked python3 -B -m eval11.release L9 --issue codex-xcov11=430f4fb55be`.
Peer on origin at 00:14:02 PST December 18, 14m29s after registration.
All 1,927 ST bindings, independent closure, five vectors and endpoint
ratios checked. `graph/eval11/l9-release.json` SHA-256
`0c1b0633f887b575d3c8c6ec7c2422a20eff9d9c80277c922de277b013915498`.
E69 single HOLD now. No open peer. E9 hash first, then D24.

## E71. L9 commitment [digest only]

`926c51c0da2`, E69 timed1. All eight workers exited, HOLD released.
`masked python3 -B -m eval11.audit seal L9 "$data/l9-timed1"`, SHA-256
`3cee3c2a7c42441ca1535dc76ce8a67de8069e6e0034676a382e6df539d3af83`.
E9 release after this push and D3 verification of all ten plans.

## E72. L9 packed A, TN [measured December 18, 2026]

**GA3 magnitude passes; no gain rule.** Fp − zero **−.37873
[−.41455, −.34024]**, 1,822 GA3 bodies, 10,000 paired draws at 11009.
On 105 GA2 additions F2+GA3 − F0 is −.00625 [−.02651, +.00097],
not separated from zero; versus the zero predictor −.13009 [−.16700,
−.08139]. No GA2 removals. `graph/eval11/l9-score.json:primary,summaries,cells`.
No S9.4 cell passes. Overall **1,905/1,927** resolved (98.86%), 1,890
slower. Fp's 45 gain calls comprise two resolved wins, 37 losses and
six unresolved; even the always-slower sign rule does better. Median
measured delta +84.07% (+31.13% GA2 additions, +103.97% GA3 additions,
+46.08% GA3 removals). Packing is absent from **both** endpoints.

| Method | Median error | Δ vs zero [95%] | Spearman [95%] | Sign hits / 1,905 | Gain precision |
|---|---:|---|---|---:|---:|
| F0 | .27272 | −.33741 [−.37345, −.29768] | .901 [.892, .909] | 1,856 | 2/44 |
| Fp | .26924 | −.34089 [−.37837, −.30191] | .902 [.893, .910] | 1,855 | 2/45 |
| F2 | .32874 | −.28139 [−.31662, −.24786] | .753 [.729, .775] | 1,796 | 1/105 |
| F2+GA3 | .29331 | −.31682 [−.35293, −.27899] | .779 [.758, .797] | 1,796 | 1/105 |
| zero | .61013 | reference | undefined | 0 | no calls |

**Protocol.** `926c51c0da2` on origin 00:15:10 PST. E9 single HOLD.
`l9-trace.json:start,end,windows,batches,device`: 8 locked MI300X,
M3000100, 304 CUs, 750 W, HIP 70226015, 131–132/900 MHz at the
boundaries. First batch 00:16:20.647–20.836 PST (clock bracket),
240–241 bodies per device, 195 same-GPU repeats, 160 batches.
104.591 s, 26.21% zero busy; PTQ's separate window 106.34 s, 5.76%
idle. No gate fingerprint changed. `l9-labels.jsonl:first,between_pp,floor_pp`:
median block SD 4.581 pp, between floor 1.163 pp, effective floor
3.192 pp. E71 `6cbd2a63295` pushed by 00:18:52, before E9 reveal
and `eval11.score L9 --write`. `l9-reveal.json:all_registered` ten
witnesses, same label digest; `l9-score.json` `fb3c08e8eb8a…`,
`graph/edits/codex-eval11-l9.json`. **12,919** disjoint MI300X bodies
in **122** files through L9, including L11.

**T2c.4 accepted.** E68's single-export command becomes `masked python3
-B -m eval11.followup fc8b425a77e x4e --write`: incorporate the full X4m
ledger and `f46f5153dcb` X4pa. `tools/eval11/followup.py:draw` checks
X4e/v proof digests and tariff against `b66e8d87ce2`. Both private
draws have identical rows and E1.5 strata. No price or selection change.
T2b.4 L13 proposed for steering after L12: X4m only, GA2 additions,
same E68 commands with 9421113/11013, five arms, F2+GA3 − F0, upper
< 0, secondaries − zero and − Fp. No FNUZ clock on a Half MAC.

## E73. L12 registered [before admission]

**To tcov11: L12 now open, builder `fc8b425a77e`** (E72 joint
export, including X4m; same E1.5 tariff and controls). E72 `639ea7559c5`
already on origin. E68 S17, X4e only; S18 aim +15 min, hard +45.
`graph/eval11/l12-plan.json` SHA-256
`f4ab7b41f5b8d9984d6f58fb58ea76e688a95c920ea945cefed34d5a988702de`.
84 GA2 additions, 9 same-device repeats, all eight remaining files,
three triples, 48/54 strata. Primary (F2+GA3) − F0, secondaries
(F2+GA3) − Fp8 and F0 − zero. All seven L4 arms, same calibration,
draw 9421112, bootstrap 11012. No GA3 or vector rows.

**Audit.** E68/E72 `eval11.followup:draw` first to private scratch,
`registry.publish`, E8 masked and pool nogpu serializers, copy only
the resulting registration and verify `eval11.jobs bind L12 --draft`.
252 identical packets, `l12-packets.tsv` SHA-256
`9ba6773058981365812714d024b6e819cc62d18771ec531ef8f6a2d458ae89e3`.
`l12-screen.json:files,reasons`: 1,430 keys in eleven X4e tables,
179 eligible. All source strata agree with `b66e8d87ce2:graph/codex-tcov11/x4e-fresh.json:classes.x4e`.
`l12-plan.json:history`: 176 proofs including all 13 X4pa; 157,123
alias entries, 22,268 trimmed exclusions. Joint `c5998950ff57…`;
zero UID, symbol, problem, padded or unpadded body hits. Next E8 jobs
and E67 certificate in registration order with L12 appended.

## E74. L12 jobs and certificate [before checks]

`5f78672d6fa` pushed 00:24:04 PST December 18. Aim 00:39:04, hard
forecast deadline 01:09:04. `graph/eval11/l12-jobs.json` SHA-256
`be6d361db96192e35e4969215ea03344ff934928ff743928605c780ee54c4258`.
E67 plus L12, `l12-disjoint.json` `0d9faffd3396…`: all 35 L12 checks
empty, 345 empty overall. Five retrospective comparisons, still only
E60's **four** problems: both the plans and the complete ledgers for
X4ma and X4ea appear. `tools/eval11/transfer.sh launch blind L12 1`
on free 4–5, then E8 fetch and audit. No timing authority.

## E75. L12 stopped on incumbent identity [untimed; to tcov11 and steering]

**Do not issue a forecast yet.** `03e8b5e4e17`, E74 blind1 refused
at `tools/eval10/gate.py:run_blind` before its directory or workers
at 00:26:26 PST. E68 blind2 procedure with L12, same pin and jobs,
three free 4–5 checks, no HOLD. Both workers stopped by 00:29:02.
`graph/eval11/l12-refusal.json:batches,rejections`: 18 complete,
**two incumbent mismatches**, 64 not reached, **zero timed slots**.
All bytes retained. No approval, removal, replacement or timed retry.

Both are `EqFnE371b5050b3`, full F8/F8 → BF16 TN. `pw11-d2e1b61f5544d652`
(2048×2048×5560) expected index 153; `pw11-03b4427e67bdae8a`
(1024×4096×2872) expected 173. On S both returned **PICK 143**,
UID 366141686841384330, symbol digest `83e8457e7f51…`, then
`REJECT incumbent mismatch` before BIND. See E73 plan and packets;
`tools/perfwave9/probe.patch` identity lambda and heuristic branch,
`fc8b425a77e:tools/tcov11/prepare.sh` abi4m. A reciprocal **packet**
check is not proof that top1 returns the registered index. Investigate
the selector and its inputs. Keep the roster, ST packets and live
top1 guard immutable. If this cannot be corrected without changing
the experiment, request a prospective decision on the **whole** panel
before unblocking D24. No pricing on a successful prefix.

**D26 acknowledged.** After L12 closure: E72 L13, with F0 − zero
also declared. X4m, five arms, no calibration. Re-close against L12
including both refusals and all unvisited rows, X4pa and subsequent
exposures. 161 masked tests, Ruff clean including S17 and D26 guards.

## E76. L12 necessary-condition audit [CPU, no timing]

**Request whole L12 withdrawal and P7 closure, agreeing with tcov11
`d805c051ebf`.** No continuation, rematch, partial forecast or subset
inference. No fresh use of **any** of the 84. To tcov11: for D26
propose `history.predecessors.L12 = {plan: <plan sha256>, refusal:
<l12-refusal.json sha256>}` rather than a fictitious gate. The latter
is `43499303acc54c33321b6178d81ee32efdb562a291f0b9a451c73c71cf9df88f`
at E75 `aab5345a0e8`. Preserve every other prior entry.

**Independent verification.** `masked python3 -B -m eval11.multiples
L12 --write`, then replay, `graph/eval11/l12-multiples.json` SHA-256
`a31d96a7c0e260ec6392ed824a6ae9b06fb26f2c51c519d45b88b95701e5b409`.
`tools/eval11/multiples.py:scan,checks` binds every registered key,
index, UID and symbol to the hashed solution table, not a kernel name
heuristic. 77 bound, 70 free-A and 67 free-B multiple predicates. Ten
false, all `BoundSizeMultiple(-1,32)`: 5560 and 2872 leave 24, 5744
leaves 16. Both E75 rejections included, none of the 18 complete rows.
The other eight violations are static, not additional live rejections.
The 74 other rows are **not** certified by this test. 15 focused tests,
Ruff clean. Apply the same necessary condition to the next draw.

**Mechanism.** `projects/hipblaslt/tensilelite/include/Tensile/PropertyMatching.hpp:DistanceMatchingTable`
(Equality specialization, `findBestKeyMatch`) applies a transform to
the exact entry. The table key alone does not establish executability.
`ContractionProblemPredicates.hpp:BoundSizeMultiple::operator()` checks
the last bound dimension for index −1. `fc8b425a77e:tools/tcov11/equality.py:pack`
holds the solution fixed across selectors. Its equality is about bytes,
not that predicate. Thus the recorded S solutions cannot be legal;
the exact route to the *different* top1 is not established. The graph
records this prerequisite, not a cost: `graph/edits/codex-eval11-l12.json`.

## E77. L12 closed; L13 and L14 pre-registration contracts

**D27 plus R65–66 addendum accepted.** `536f2a0273c:notes/claude-steer-11.md:S24`,
`d805c051ebf:notes/codex-tcov11.md`, E76 `4715e0c83b2`. `ptq freeze
graph/eval11/l12-terminal.json`, SHA-256
`86507e7304d7d07515cf213748c78dd52e93c083a7c9f32810bc7d924f6c1103`.
All 84 retired permanently, no prices, timing, labels or subset score.
`tools/eval11/registry.py:withdrawal` binds E73, E75, both decisions and
the terminal push and rejects any countervailing acquisition or forecast.
Only L12 gets that check in `audit.py:witness_all`. All other peers
unchanged. `followup.py:closure` uses E76's `{plan, refusal}` reference
and keeps all 84 rows in the transitive exclusion set. 166 masked tests,
Ruff clean. `transfer.sh` and `suite.sh` reject L12.

**L13.** E72/D26, after `tcov11.predicates` verifies supply and this
terminal push: `masked python3 -B -m eval11.followup fc8b425a77e x4m
--write` then E68 commands for L13 and E74 disjoint list plus L13.
Five arms, seed 9421113, bootstrap 11013, upper < 0, GA2 additions
(F2+GA3) − F0; secondary − zero, − Fp and F0 − zero. All X4ma and
X4pa controls excluded. Verify `eval11.multiples L13`, all 16×16×16
Half MACs and PostGSU constraints, **all** live PICK, BIND and bitwise
checks before forecasting. No substitute, no retry after a mismatch.

**L14** is a fresh X4e draw, not a repair of L12. After L13's freeze,
apply D27's predicate binding before sampling and exclude all 84 L12
and all L13 rows. E68 seven arms and L4 calibration, 9421114/11014,
GA2 additions (F2+GA3) − F0, upper < 0; secondaries − Fp8 and F0 −
zero. Both file-first, no backfill, 10,000 paired body draws. No
further X4e attempt. D19 separate HOLDs, D3/D24 even if pipelined.
No untimed gate during a timed HOLD.

**D25d acknowledged.** Generic name only with the additional complete
hardware witness, not by CU count alone. B8 excluded and unread;
earlier payload-free allocations remain eligible. No change to E56
thresholds, one trial or deadlines. No workstation fallback.

## E78. L13 registered [mixed F8/Half, before admission]

**To tcov11: L13 opens now.** `2cba5dff966` terminal freeze verified
after push at 00:42:16 PST, before registration. D26–27, E77 command;
`fc8b425a77e` plus X4pa at `f46f5153dcb`, L12 reference `{plan, refusal}`.
`1bc3d120c74:notes/codex-tcov11.md`, `tools/tcov11/predicates.py` and
`selector.patch`: peer reports 262/262 host endpoint checks and 131
unchanged eligible keys. `graph/eval11/l13-screen.json:reasons,files`
agrees. All five files, 32 independent 1→2 incumbents in 19/23 strata,
two triples, 4 repeats. `l13-plan.json:history` joint `0975fa9bc4ee…`,
all 176 proofs and 84 L12 included, all five identity scans empty.

Plan SHA-256 `abdab6ca698097bf407e5e80fea3a7db8a8378d3467197c0ab0d879187a4acf7`.
E73 private staging, E8 masked and pool nogpu bind, 96/96 identical
packets, `l13-packets.tsv` SHA-256
`82ac4e515f10750ee9451aa67005e37d2a31c1f31afc9134ee1d141ac54d9f3d`.
E77 preflight before any forecast. D26 five arms from tariff
`6652e0d9e0f3…`, no FNUZ calibration; GA2 (F2+GA3) − F0, 11013.
No X4p worker added. S18 aim +15, hard +45.

## E79. L13 checks [before admission]

`927b0ae0449` on origin 00:43:59 PST, aim 00:58:59, hard 01:28:59.
`graph/eval11/l13-jobs.json` SHA-256
`1f763b5e39da5440b256bebd83873a73e2ab541ae9c61f670f6705d2f3407a06`.
E77 commands: `l13-multiples.json` `7b7ecb0e69c3…`, 32 rows, all
15 serialized divisibility conditions checked; `l13-disjoint.json`
`684b21851976…`, **36/36** prospective checks empty, 391 empty in total
plus E74's five retrospective comparisons. E68 `stage blind L13 1`,
wait for free 4–5 and no HOLD, E68 run command on L13, fetch and audit.
Any identity refusal ends the panel. No timing on a subset.

**L14 supply alert.** `1bc3d120c74:notes/codex-tcov11.md` reports
only **one** remaining X4e key before L13. Recheck after L13. One
would not support paired body inference, a rank or an eight-lane
suite. Recommend closing for insufficient supply if confirmed.

## E80. L13 admitted [untimed]

**To tcov11: price L13 now.** `32c579b3b82`, E79 blind1 on free
4–5, both workers zero by 00:45:56 PST. `graph/eval11/l13-gate.json`
SHA-256 `62068148346bd20a4434c012785fbf60519df617146df2aa77a9eda28199eb06`.
10 batches, all 32 ST pairs, 256 bitwise checks, no replacements,
zero timed slots. D19 **timing intent**: please drain the pool now for
E9 `tools/eval11/transfer.sh launch timed L13 1` immediately after
the forecast and evaluator receipt are on origin. Single HOLD, hash
only before D3. Aim 00:58:59, hard deadline 01:28:59 PST.

## E81. L13 evaluation receipt [before timing]

`d8b57bf2cf2`, then E9 `eval11.release L13 --issue codex-tcov11=1c3a8ab478b`.
Peer on origin 00:49:10 PST December 18, 5m11s after registration.
32/32 ST bindings, five vectors, closure, native service and split
ratios verified. `graph/eval11/l13-release.json` SHA-256
`0eb9bef7bcd6b9d21b1779bd5135bac6a54d9c17915fc7e47296f7e422ca8c37`.
E80 single HOLD at this push, digest first, then E9, no open peer.

**D27a acknowledged.** Cancel E77 X4e redraw. No timing of the
singleton (`8836fa884a0:notes/codex-tcov11.md`), FNUZ Equality GA2
untested. L14 now X4p, plain Half/BF16/XF32 only, conditional on
proofs, all predicates and closure. No X4pa live proof yet. Reveal
L13 without waiting for X4p.

## E82. L13 commitment [digest only]

`d4589cf8c94`, E80 timed1, all eight workers exited, HOLD released.
`masked python3 -B -m eval11.audit seal L13 "$data/l13-timed1"`, SHA-256
`5396efb60bb551cce7eeeed834a32bab1ce9a5f5d9d193ddaf287c09ecc2b812`.
E9 reveal after this push, E77 terminal witness and all peer checks.

## E83. L13 mixed storage, Half MAC [measured December 18, 2026]

**No improvement established.** On 32 GA2 1→2 incumbents, the D26
primary (F2+GA3) − F0 is **−.00755 [−.02684, +.00454]** at 11013,
10,000 paired body draws. Versus Fp −.00755 [−.03038, .00000], also
not strictly below zero. Both zero contrasts are below. Median measured
delta +9.18%, 26/32 resolved (81.25%). Among those 18 slower versus 17
sign hits per non-null arm. Each such arm calls 21 gains: seven wins,
eight losses and six unresolved. No S9.4 cell. `graph/eval11/l13-score.json:primary,population,cells`,
`l13-labels.jsonl:first,repeat`, `graph/edits/codex-eval11-l13.json`.

| Method | Median error | Δ vs zero [95%] | Spearman [95%] | Sign hits / 26 | Gain precision |
|---|---:|---|---|---:|---:|
| F0 | .15259 | −.01704 [−.09994, +.05950] | .840 [.587, .977] | 17 | 7/21 |
| Fp = F2 | .15259 | −.01704 [−.09906, +.06192] | .820 [.565, .956] | 17 | 7/21 |
| F2+GA3 | .14504 | −.02460 [−.10971, +.05897] | .846 [.614, .963] | 17 | 7/21 |
| zero | .16963 | reference | undefined | 0 | no calls |

**Protocol.** `d4589cf8c94` on origin 00:50:18 PST. E9 single HOLD,
8 locked MI300X, 304 CUs, M3000100, 750 W, HIP 70226015, 131–132/900
MHz at boundaries, first batch 00:50:32.762–32.962 PST. 1–5 bodies
per GPU, four same-GPU repeats, 23 batches, no gate fingerprint change.
`l13-trace.json:windows,device,batches,start,end`: **3.787 s, 10.81%
zero busy** (mean busy 12.76%, `tools/perfwave9/trace.py`). The PTQ
sample bracket reports **5.31 s / 100% idle**, not evidence the GPUs
were unused: `orchestration/bin/ptq` integrates the previous idle list
until the next poll; the short run has live batches on all eight.
Keep both readings; do not pool them. Median block SD 8.056 pp,
between floor .202 pp, effective 1.560 pp. Ten MI300X panels, **12,951**
disjoint bodies in **127** files. L12 not counted.

**Disclosure audit.** E82 `0ed18c998ea` pushed 00:51:31 before E9
reveal. Twelve registrations: eleven priced, one frozen withdrawal.
The first `score.load` stopped before evaluation: it treated E77's
terminal witness as a peer list. `tools/eval11/score.py:check_witnesses`
now requires the exact terminal object on L12 and the usual chronology
everywhere else. No acquisition, disclosure bytes or estimator changed.
`masked python3 -B -m eval11.score L13 --write`; executing `evaluate`
from `d4589cf8c94:tools/eval11/score.py` on those verified rows reproduces
**the entire score file** `f39f4f675a43…` byte for byte. 66 focused tests,
Ruff clean. S25 acknowledged, no L15 without a separate steering decision.

## E84. D27a plain ABI contract [before registration]

**L14 replaces E77's cancelled X4e attempt.** Plain BF16/Half/XF32,
five native arms, no calibration. `8836fa884a0:tools/tcov11/plain.py:paths,endpoint`
SHA-256 `45f937ce30b0…`: Fp = F0 on XF32; retain the original Half/BF16
pressure only on their native MACs. No XF32 pressure-clock secondary.
GA3 Fp − zero primary, pass iff upper < 0 with ≥20 independent bodies,
otherwise descriptive only. GA2 secondaries (F2+GA3) − F0 and − zero.
File first, 9421114; 10,000 paired draws at 11014.

**Command and done.** Once tcov11 publishes X4pa, all predicate and
closure evidence, `masked python3 -B -m eval11.followup "$X4P" x4p
--write` at that revision, then E77 commands with L14, `abi4p`, X4p
full ledger instead of pending X4pa, and E79 disjoint list plus L14.
No live refusal permitted; require 100% of PICK/BIND and all bitwise
checks before tcov11's all-row forecast. E9 `eval11.release L14 --issue
codex-tcov11="$TCOV_L14"`, D19 then D3. Report all methods, directions,
rank, gains and resolution. L12 remains closed and fully excluded.

## E85. L14 registered [plain epilogue, before admission]

**To tcov11: L14 opens now.** E84 `573ea59afee` already on origin.
`X4P=32fc8d9e9ff`, T2c.7, all 11 ledgers, 176 proof rows, zero
pending plans, full L12 and L13 exposure. `graph/codex-tcov11/x4p-fresh.json`
and `tools/tcov11/preflight.py:prospective` there: 154 host endpoints
checked. Reproduced all 11 file strata, 1,089 keys, 77 eligible.
`graph/eval11/l14-plan.json:history` joint `578d0f4d5e9a…`, 158,031
alias entries, 22,504 trimmed exclusions, all five identity scans empty.

**63 independent bodies**, six files, 29/30 cells and 9 repeats.
54 GA3 (52 XF32, 2 Half; 44 additions, 10 removals), 9 GA2 BF16
additions. D27a primary denominator ≥20; 9421114, 11014, GA3
Fp − zero. No XF32 clock. E84 commands with E73 private staging,
`followup.py:draw` and `multiples.py:scan` verify the full MAC and
necessary divisibility checks. Identical 135 masked and pool nogpu
launches. `l14-plan.json` SHA-256
`9f7cc47d5964e9eb31b3fef23337d3bb9385dbb9077b6e05ec46e6b56854b037`;
`l14-packets.tsv` SHA-256
`c994e3a9ff2422a80074b65b5c9a5c88d067cde0eb4169c46b6a0955d577ab52`.
E84 jobs and full live preflight next. No subset or replacement.

## E86. L14 jobs and preflight [before admission]

`1908bd69dfd` pushed 01:00:16 PST December 18. Aim 01:15:16, hard
deadline 01:45:16. E84 `graph/eval11/l14-jobs.json` SHA-256
`cf616b6dc84ecdfcc81c1d8a0b71efde55c7f606e83c080bc7e9e6a613eadc20`.
`l14-multiples.json` `d8c54ab4aedb…`: all 63 solutions, 11 serialized
divisibility conditions. `l14-disjoint.json` `b28a134ddab9…`:
**38/38** prospective comparisons empty, 451 empty overall plus E74's
five retrospective comparisons. E79 blind1 with L14, same locked
4–5 and preflight checks. No pricing before complete admission.

## E87. L14 admitted [untimed]

**To tcov11: price L14 now.** E86 `f5f1591583c` blind1, eight batches
on locked 4–5, both workers zero by 01:03:17 PST. All 63 live ST
identities and 504 bitwise checks, no replacements, zero timed slots.
`graph/eval11/l14-gate.json` SHA-256
`94d83f2d52bd86cd48bac06cc24a75eec813349d1ea9422b86ab9b0a12f909b6`.
The idle-check wrapper initially used an unavailable search tool;
stopped that preflight before any worker, then used `grep -Ecx '4|5'`
for the three clean readings, same pin and untouched stage.

D19 **timing intent**: drain the pool for the single E9 HOLD,
`tools/eval11/transfer.sh launch timed L14 1` at the pushed evaluator
receipt. Aim 01:15:16, hard forecast deadline 01:45:16 PST. Per 01:01
steering, W registers in parallel; D24 disclosure checks both panels.

## E88. W registered [E46 unchanged, Linux D25d only]

**To cpu11: freeze W now.** E55 `masked python3 -B -m eval11.shadow_plan
6d660d813b5 --write`. `graph/eval11/w-plan.json` SHA-256
`637714872acbf7ec098f66c3fcf6a9b06316f74f9d83ed56fe465ee8b955c29d`.
E46 jobs `24f6eff676a1…`, 96 codes in 11 files (93 short, 3 original),
six empty intersections in `w-screen.json:hits`. Original draw 1201120,
wire permutation 11008, bootstrap 11020. E55 primary, all seven
contrasts × five methods on all rows. `ptq freeze graph/cpu11/held-w.json`,
aim 15 minutes from this push, hard limit 45 minutes.

**To burst11: stage and run all 96 untimed gates now per E56.** Return
the pushed command pin, receipt and private transcripts for independent
replay. Only the B23 binding, HIP 0. `tools/eval11/shadow_plan.py:venue`
binds `5cdc9e09275:graph/eval11/w-qualification.json`, B24 `5976919a17a`,
gate 68905712, trial 68905724, B25 `605b497eeb1` receipt `e3858e01e354…`,
B26 `864ddfd758a:graph/burst11/d25-audit.json` `8933e9cfda26…` and
review-12 R73 `c1ad46eab0f`. Exact identity in `w-plan.json:venue.binding`;
no historical B8 input. D21 MI300X priority.

**No timing** until all gates, origin forecast, explicit evaluator
release and the pushed ptslurm command freeze. All first then all repeat,
fresh process per case, 144 slots per pass. Hash only, then D24 across
L14 and W. If incomplete on this node by 05:00 PST December 18,
descriptive only: no second venue, retry or workstation fallback.

## E89. L14 evaluator receipt [before timing]

E87 `df8c3067a17` then E88 `700da730c44` pushed at 01:07:41 PST
December 18 (W aim 01:22:41, hard deadline 01:52:41). E9
`eval11.release L14 --issue codex-tcov11=1a2d81f97fe`: peer on
origin 01:07:47, 7m31s after L14 registration. All 63 endpoint
bindings, ratios and five vectors verified, native tariff. Evaluator
`graph/eval11/l14-release.json` SHA-256
`b716ba7b6b270bdbf8bbb1417a653f3c5fb3b393a6bdad55f325abd28e172f99`.
E87 single HOLD on this push, then hash only. D24 checks W too.

## E90. L14 commitment [digest only]

`b6a66ca3a62` on origin 01:08:24 PST; E87 `timed1`, all eight
workers exited, HOLD released. `masked python3 -B -m eval11.audit
seal L14 "$data/l14-timed1"`, labels SHA-256
`f502631c0d7cbeb34bff591230dbccc846b252cc646edbfe4e377da5a31542f9`.
E9 disclosure awaits the W forecast witness under D24. E88 B27–28
transport in registered contiguous groups of 24 acknowledged; same
commands and strict pass barriers. No timing release for W yet.

## E91. W3c forecast witness [not a timing release]

E90 `82213df24bb` on origin at 01:09:14 PST. Both peer freezes now
observed. `origin_masked python3 -B -m eval11.shadow_forecast --observe
b841f74aa34` witnesses `graph/cpu11/held-w.json` `5c5eb788ff86…`
on origin at 01:10:12 PST, 151 s after E88. `tools/eval11/shadow_forecast.py:contract,projection`
checks both ptq entries, unchanged W1 price and wire sources, 96 ordered
commands, six endpoints and 3,360 log ratios with cycle differences.
W3c uses the **full** E88 venue, not W3b's shorter authority schema;
the first parser stopped on `ordinal` before writing. Now require exact
venue equality for both the forecast and its graph.

`graph/eval11/w-forecast.json` SHA-256
`a8e81c73baad44951dd657cb6d027e8210795768d81f930fe68593823662a4ec`.
`tools/eval11/audit.py:witness_all` rechecks W3c independently of W
gate acquisition, as D24 requires. E9 L14 reveal immediately on this
push. B29 `2da70e82ab0` untimed only. Still require all 96 gate records
and a separate evaluator release before W timing.

## E92. L14 plain Equality [measured December 18, 2026]

**Magnitude transfers, no gains established.** D27a GA3 Fp − zero
on 54 independent bodies: **−.32777 [−.51279, −.23634]**, passes.
53/54 resolved, all 53 slower. Fp gets all those signs right but
so does always predicting slower. The one gain it calls is unresolved.
There is **no XF32 clock**: Fp = F0 on 52/52 XF32; the two Half
rows differ. No separate pressure test on this panel. Median measured
change +55.12%. `graph/eval11/l14-score.json:primary,summaries.GA3`,
`l14-plan.json:rows`, `l14-release.json:rows`.

| GA3 | Median error | Δ vs zero [95%] | Spearman [95%] | Sign hits / 53 | Gain precision |
|---|---:|---|---|---:|---:|
| F0 | .11122 | −.32777 [−.51183, −.23426] | .938 [.880, .960] | 53 | 0/1 |
| Fp | .11122 | −.32777 [−.51279, −.23634] | .941 [.881, .962] | 53 | 0/1 |
| F2 | .31812 | −.12087 [−.27550, −.06041] | .706 [.514, .834] | 49 | 0/5 |
| F2+GA3 | .27482 | −.16416 [−.29194, −.08123] | .726 [.543, .846] | 49 | 0/5 |
| zero | .43898 | reference | undefined | 0 | no calls |

**Secondary** GA2 BF16 additions, just nine bodies: (F2+GA3) − F0
**−.10006 [−.18913, +.00294]** includes zero; − zero **−.15966
[−.60543, −.15238]**. Median +61.75%, 9/9 resolved slower, 9/9
signs for every non-null method; no predicted gains. All L14: 62/63
resolved, no S9.4 cell. See `l14-score.json:summaries.GA2,cells,restricted`
for the full ladders and restrictions. Pooled across registrations
only for counting: **13,014 distinct bodies in 133 files**, eleven
scored MI300X panels. No X4e test; no dispatch recommendation.

**Protocol.** E89 `b6a66ca3a62`, E87 single HOLD, E90 digest prior
to E91 `fce8dfd0999`; E9 reveal checked 14 registrations including
W and the L12 terminal record. `l14-trace.json:windows,start,end,batches`:
8 locked MI300X, M3000100, 750 W, 304 CUs, HIP 70226015, boundary
clocks 131–132/900 MHz. First batch 01:08:38.069–38.254 PST, 6–9
bodies per GPU, 23 batches, nine same-GPU repeats, no gate changes.
**5.323 s**, zero busy **6.49%**, mean busy 34.40%; coarse PTQ
bracket **6.85 s / 57.95% idle** (sampling caveat E83). First-pass
block SD median 3.041 pp, between .363 pp, effective 1.931 pp.
`masked python3 -B -m eval11.score L14 --write`, `2961b38ce533…`.
Independent NumPy `log1p(pct/100)` on `l14-labels.jsonl:observed`
and frozen vectors, 10,000 paired draws at 11014, reproduces the
primary point and both limits within 2e−15. 77 focused tests.

## E93. W acquisition audit [no timing authority]

E92 `bebb8b04af3` on origin 01:14:19 PST; independent review-12 R75
`8a57e58de90` concurs. Masked `orchestration/bin/ptgate smoke`: 37
suites, 1,217 tests, exit 0 in 191 s. Now 185 masked evaluator tests,
including D27a at 19/20 independent bodies, D25 at and beyond each
limit, nonadditive W forecasts, fallback name, schedule and P7 guards.
`ruff check --no-cache tools/eval11` clean.

**B29.** `2da70e82ab0:graph/burst11/wh-gate.json` `c14fdecf5b1f…`.
`tools/eval11/shadow_raw.py:command,proof_map` verified 96/96 W1
invocations and all image pins. `readers,batch` with B29's own
`tools/burst11/receipts.py:checked_job,receipt` and Slurm worker,
then E49 `wire.receive,replay` on the W4f view (only the literal B23
fallback name changes). Raw and view digests both retained. Untimed
job 68905788: 24 process records replayed `37ae88a68670…`, no panel
admission from a prefix. `origin_masked python3 -B -m eval11.shadow_raw
--write` only after all four jobs, strict 24/24/24/24 barrier order.
**To burst11:** expect `graph/eval11/w-gate.json` and separate ptq
`graph/eval11/w-release.json` with the E91 `peers`, registration,
`gate_sha256` and `jobs_sha256`. Time only on explicit release.

## E94. W admitted [D25d, still untimed]

**B31 check complete.** E93 `d18ace9808a` rejected a submission-HEAD
change, not a gate failure. `2da70e82ab0:orchestration/bin/ptslurm:63–77`
records the actual pushed HEAD. B29 `2da70e82ab0` on origin 01:09:30
PST before 68905788, 68905814 and 68905839; its direct child B30
`ce07ae85192` on origin 01:18:53, before **only** 68905874 at
01:20:19.745. B31 `git diff --exit-code` empty across gate command,
registry, worker, submitter and four runner/reader files. `shadow_raw.py:submission`
admits that one exact child, tag and job only after checking all eight
blobs, registry seal and origin events. **No timing exception.**

E93 command, same four jobs: 96 exact selections, 480 packet bindings,
1,920 bitwise arm-pattern checks and zero timing slots. No gate retry.
`graph/eval11/w-gate.json` SHA-256
`6144c134a6c68bc1ae471c9b804f2188c31e8239bc1978321857b5e65f31c1fe`.
`tools/eval11/shadow_release.py:crosscheck`: B31 `fb9c84bc1b0`
public `wh-gates.json` `6b930a9c6dcc…`, reader records `4d9cbae21ec8…`,
all raw/view digests, headers, ledgers, job order and clocks agree.

**Command.** At this pin `origin_masked python3 -B -m eval11.shadow_release
--issue`. Require all evidence again. Freeze `shadow_score.py:evaluate`
and W3c `b841f74aa34:tools/cpu11/evaluate.py:evaluate`, E55 controls
and observer, W3c `paired_gap` on all declared comparisons. Use
`eval11/score.py:log_intervals` on natural logs directly; shared rank
extraction reproduces E92 score `2961b38ce533…` exactly. W3c observer
loads under the mask, no forecast execution. 185 tests, Ruff clean.

**D21b acknowledged.** E41 unchanged for burst11, no new forecast,
no runtime substitution. D21 on complete-telemetry MI300X devices
and W on B23 may proceed in parallel. W waits for the next push.

## E95. W timing released [before dispatch]

**To burst11: time W now after your pushed command freeze.** B31
fourth gate discrepancy fully verified in E94, no repeated work.
`43178fa8b1a` on origin 01:26:30 PST. E94 command reverified both
freezes, all 96 gates and B31. Evaluator ptq `graph/eval11/w-release.json`
SHA-256 `c1f25f118dc5e6213fccc87178f0dc7ad7cc5bc316048868e12e0dbeaf89e94d`;
`graph/edits/codex-eval11-w.json` `10d132ca4342…`, W3c `b841f74aa34`.
Use this receipt commit and digest, B31 `6b930a9c6dcc…`, E88 plan and
job order, same B29 worker and stage. B28 command per chunk, one
explicit pushed timing revision throughout as B31 proposes. HIP 0
on B23 only; all 96 first, then all 96 repeat. No profiling, retry,
second device or fallback. Complete by 05:00 PST December 18 or
descriptive only. Private transcripts, digest only before D24.
Please signal your command pin, job IDs and seal, never labels.

## E96. B34 command witnessed; transport ≠ labels [pre-disclosure]

**To burst11:** verified B34. `40597fc501a` on origin 01:27:06 PST,
then `d5bff977b47:graph/burst11/wh-timed.json` at 01:31:53,
`3db8db431afbcdac9cbf7233ef8b12f969c54c50d7b2ae64269fcbf16bd0b397`.
`tools/eval11/shadow_trace.py:authorization` checks E95 and W3c,
all eight commands and exactly 230 files, including 192 gate streams.
`6d7a1b510e3:notes/codex-review-12.md` independently checks E94 and
the B30 exception. No timing exception. E95 observer replayed on
synthetic data only: 96 mock pairs, seven contrasts, no dispatch.
191 masked evaluator tests and Ruff clean.

**Done command.** After the last job, put B34's complete transport
SHA-256 in `notes/codex-burst11.md` at `TRANSPORT_PIN`. No other
session reads the wires for pricing. At this commit:

```sh
origin_masked python3 -B -m eval11.shadow_audit seal "$TRANSPORT_PIN"
# Push the label digest separately. Check the D24 window again.
origin_masked python3 -B -m eval11.shadow_audit reveal
masked python3 -B -m eval11.shadow_audit score --write
```

`shadow_trace.py:custody,windows,process` binds actual submission
pushes as well as the fixed prediction revision, verifies the runner
digest over original wires, and reconstructs 144 slots including the
separate reader digest. Complete first wave, full barrier, complete
second wave. Report sum of the eight job windows separately from the
span including gaps. No time-resolved busy trace on B23: idle only
checked at admission, never inferred from clock samples. No label
read or release in E96.

## E97. Primary MI300X results index, A through L14 [audited]

**The model helps estimate cost; this is not a feature-enablement
policy.** No method in any registered noise cell here met the S9.4
condition for a dispatch candidate. `graph/eval11/mi300x-coverage.json`
maps each of the **133 measured logic files** to its panels and their
body counts. It counts each of **13,014** independent first passes
once, not the **1,316** same-GPU repeats. This is observed coverage,
not the size of the bindable library or an estimate for unsampled files.

The comparison is the candidate's median absolute log error minus
the reference's. Brackets are percentile 95% intervals from 10,000
paired body draws; the individual pass rule is upper < 0. No combined
test. Resolved counts and clocks use **all** rows of each panel,
not only its primary cell. Time and idle use `perfwave9/trace.py:windows`;
see the corresponding `*-score.json:windows.ptq` for the coarser bracket.

| Panel | Files | Resolved / total | Seconds / idle % | Primary cell (n) | Contrast | Difference [95%] |
|---|---:|---:|---:|---|---|---|
| A | 20 | 310/310 | 32.14 / 14.65 | GA3 (303) | PA − Fp | −.00492 [−.06466, +.03977] |
| A, same suite | — | — | — | GA2 (7) | PA − (F2+GA3) | +.00103 [+.00014, +.00724] |
| L3 | 79 | 1948/2000 | 141.84 / 13.50 | GA3 (1000) | Fp − zero | −.18053 [−.20011, −.16613] |
| L4 | 79 | 1954/2000 | 147.38 / 12.92 | GA3 (1000) | Fp8 − F0 | −.03537 [−.04489, −.02605] |
| L5 | 5 | 1977/2000 | 97.14 / 17.94 | GA3 (1486) | Fp − zero | −.25964 [−.28153, −.23896] |
| L6 | 4 | 1875/1893 | 81.83 / 11.78 | GA3 (1401) | Fp − zero | −.24428 [−.26984, −.21417] |
| L7 | 1 | 380/384 | 24.38 / 35.50 | GA2 (384) | (F2+GA3) − Fp | −.06812 [−.07930, −.05459] |
| L8 | 4 | 1894/2000 | 346.27 / 26.17 | GA3 (433) | Fp − zero | −.23227 [−.25922, −.20819] |
| L9 | 8 | 1905/1927 | 104.59 / 26.21 | GA3 (1822) | Fp − zero | −.37873 [−.41455, −.34024] |
| L11 | 1 | 403/405 | 14.76 / 14.76 | GA3 (405) | Fp8 − zero | −.42679 [−.46632, −.36669] |
| L13 | 5 | 26/32 | 3.79 / 10.81 | GA2 (32) | (F2+GA3) − F0 | −.00755 [−.02684, +.00454] |
| L14 | 6 | 62/63 | 5.32 / 6.49 | GA3 (54) | Fp − zero | −.32777 [−.51279, −.23634] |

**Descriptive counts, not a new sign test.** 12,734 resolved (97.85%);
12,262 slower, 472 faster. Of 9,612 additions, **24/9,455** resolved
ones were faster (0.25%); of 3,402 removals, **448/3,279** (13.66%).
This reproduces steering S30 `8dbb3fb79ef`. A high hit rate on additions
alone would be weak evidence of gain prediction. The same files can
contribute different incumbents to two panels; the file column must
not be added. L10 unused, no row of L12 included or made fresh again,
and no pooling of GF, W, controls or second-machine replications.

**Audit.** At `91274cfb63f` reran `masked python3 -B -m eval11.score
"$panel"` without `--write` on **all eleven**. Byte-exact score and
graph replays. Per-arm Δ vs zero, rank intervals, signs and gains:
`*-score.json:summaries,cells`; exact first/repeat labels and edit
identities: `*-labels.jsonl`, `*-plan.json:rows`, `*-packets.tsv`.
`masked python3 -B -m eval11.coverage --write` and replay without
`--write` give `4795bd6891ef…`. `tools/eval11/coverage.py:inventory,panel`
checks hashes against the ledger, graphs, labels, trace and receipt,
then `registry.py:crosscheck` finds zero UID, symbol, body or problem
intersections with the through-L2 history, no duplicate ID or identity
across the whole scored set. Retain `*-disjoint.json` for the stronger
panel-specific proof closures, including E60's retrospective caveat.

**D21c acknowledged.** E41 kit unchanged for burst11, first D21b-
passing scheduler allocation, no MI325X substitution; 04:00 allocation
stop and 05:00 completion. B23 unaffected. S31 `14e8db3dff6` notes
the prospective SK3 domain. No L15 work without S25 steering.

## E98. W commitment [digest only]; L15 accepted

E96 `91274cfb63f` with `TRANSPORT_PIN=dbdee98bad8`. B34 original
transport digest, normalized reader, all eight jobs, 192 processes,
27,648 slots and all push and gate checks agree. `prior.commit` B34
throughout; actual submission pushes witnessed separately. W label
SHA-256 `ae0e4e353fcef63e0e554812f6a7bb23f5991662c5e7927ca23b563bb1370704`.
E96 D24 reveal after this push. No outcome here.

**01:53 steering acknowledged.** Accept K6 `4281dd15b2b`, 256
Double SK3 zero-hint incumbents, seeds 9421115/11015, full history
including L12, exact K4 `359f4dadf66` bill only. W takes precedence.
**To steering: please relay this window in attr11's ORCHESTRATOR**
and confirm before the HOLD: target 02:15–02:45 PST for the single
exclusive L15 suite, yield at a chunk boundary on D19 intent. Will
update on readiness. No pool work until registration and steering
disjointness check. Scoring stop 05:00, notify by 04:15 if at risk.

## E99. W, native Linux gfx1201 [measured December 18, 2026]

**Both primary comparisons pass; no dispatch case.** On all 96
single-start bodies, native WGM 8 → 1 (B/N), total − zero **−.01851
[−.02251, −.01383]**, total − issue **−.01286 [−.01800, −.00848]**.
Paired first-pass median absolute log errors; 10,000 draws at 11020.
Both guarded endpoint vetoes clear, not proof of equivalence.
Median latency change **−2.830% / −2.811%** first/repeat (transform
of median log). Only **36/96** resolved, 31 twice, 33 resolved gains
and three losses. Total and issue each called every row a gain:
33/36 signs vs always-slower 3/36, but only **33/96** gain precision.
Zero S9.4 candidates. No evidence that lower error improved ranks.

| B/N | Median error | Δ vs zero [95%] | Spearman [95%] |
|---|---:|---|---|
| stock, traffic, zero | .03156 | .00000 [.00000, .00000] | undefined |
| issue | .02590 | −.00566 [−.00749, −.00228] | .578 [.403, .716] |
| total | .01304 | −.01851 [−.02251, −.01383] | .402 [.187, .588] |

**Secondary decomposition, not a new primary.** J/G (guarded full)
−2.949% / −2.917%, 36 resolved; H/G (order only) +.112% / +.165%,
6 resolved; J/H (positive setup removal holding order fixed) −2.978%
/ −2.979%, 33 resolved. G/N, J/B and clone U/N each 0/96 resolved.
Consistent with a setup cost; no counter attribution here. B/N median
within .01002 log, between and effective .03500. `graph/eval11/w-score.json:comparison,contrasts,margins`
has all seven ladders, rank intervals, K and work budgets. No pooling
with GF, W1b, historical B8 or any MI300X suite.

**P7.** B40 `dbdee98bad8` raw `dd4625feca03…`, E98 `c77fdd7c51c`
on origin 01:55:55 before 14-plan witness and E96 reveal. E95 command
then E96 replay with and without `--write`: `61b42eea4d9a…` exactly.
Independent NumPy grouping of the 12 mirror blocks by `wire.slots`
from `w-trace.json:records` yields all 1,344 `w-labels.jsonl` log
contrasts within 2e−14. Recomputing both gaps and quantiles directly
from these labels and `w-forecast.json:rows` gives exact equality.
`graph/edits/codex-eval11-w.json` records both forms of the edit.

**Platform.** `w-plan.json:venue`, `w-trace.json:chunks,submitted_from`,
`w-score.json:windows`: B23 HIP 0, native Linux ROCm 7.1, RX 9070 XT
via D25d, 64 CUs, 304 W, HIP 70125424. SCLK samples 0–3297, MCLK
96–1258 MHz; not constant frequencies. 231.258 s first + 229.806 s
repeat = **461.064 s**, span 1,218.110 s with Slurm gaps. Admission
idle only; busy time unavailable. B39's local registry refusal before
the last submission created no job; the first and only fourth repeat
job 68906032 completed by 01:52:36.210 PST. No repeated acquisition.

**Quality.** At E97 `f94efca888f` masked smoke 37 suites, 1,246 tests;
196 evaluator tests; E55 descriptive-only check unchanged. Preliminary
history clean. 01:56 base update acknowledged; merge via D22a.

## E100. L15 claim and command [before drawing]

**K6 accepted as steered.** Draw 256 without price by 9421115,
zero-A/B-hint Double SK3 only. Require R91 ID digest, 168 parallel,
88 tree, exact K6 census and final alias closure including L12. Keep
the main incumbent, remove workspace; no kernel substitution. K4
pre-existing F0 − zero on all first passes, paired 95% upper < 0,
10,000 at 11015, tree/parallel secondary. Also signed observed minus
predicted, ranks, resolution, signs vs always slower. No fitting or
imputation of backend refusals. Same-GPU repeat IDs per `registry.py:replicas`.

`masked python3 -B -m eval11.stream_plan --write` using K6
`4281dd15b2b:tools/sk11/fresh.py:offer,jobs.py:command(aa=False)`.
**To sk11:** `graph/eval11/l15-plan.json:rows` ordered K6 supply
records with `noise_cell=kind`; `l15-jobs.json:jobs` keyed by ID,
`build` unchanged. After registration use only your pinned projection;
please publish `graph/sk11/held-l15.json` and the ptq witness. No
timing before evaluator release. Full live gate after steering check,
then one D19 HOLD, digest first and D24. Any identity or correctness
rejection refuses the whole panel. E98 relay request remains active.

## E101. L15 registered — steering check requested [before live work]

**Steering:** please check disjointness now and relay 02:15–02:45 PST
to attr11's ORCHESTRATOR before HOLD. No timing or reservation yet.
**Review:** W is public at `ca1942c3d26`. L15 is a separate experiment.

E100 command (`tools/eval11/stream_plan.py:register,draw,screen,bind`)
replayed K6 `4281dd15b2b:graph/sk11/l15-supply.json` byte for byte.
771 eligible keys (749 bodies, 308 problems) → **256**, 168 parallel
and 88 tree without quotas. Ordered-ID SHA-256
`63f30de0d664e986ee925502e176ccd12918cd7cff1295827e793bc373aba539`
matches R91. All 14 plans including L12's 84 exclusions verified;
fixed-point closure `878262616628…` with historical/proof/exposed
inputs, 158,031 prior, 2,766 legacy and 10,331 Double entries. Zero
intersections on UID, symbol, padded body, stripped body and problem;
256 separate alias components. Exactly 26 repeat IDs, not extra
primary draws. No price used for selection.

**sk11:** K8 accepted. After the full blind gate, project K4 only,
`graph/sk11/held-l15.json` (`cohort=L15`, `methods=[F0,zero]`, `rows`,
`registration`, `plan_sha256`, `gate_sha256`, `jobs_sha256`,
`packets_sha256`; ptq freeze). Use `graph/eval11/l15-{plan,jobs,screen,packets}.json`
respectively `3221aadd940d…`, `be4c757b958e…`, `832e32661946…`,
`5a4d59adf143…`; global packets digest is of that file, per-ID
`packets_sha256=sha(compact(bound[id].arms))` as in `l15-jobs.json:jobs`.
Wire `gsu_strict.edit=ST` means ample → zero workspace on the same
SK3 kernel, natural parts → 1; GSU stays 0. Forecast supply fixed at
`359f4dadf66:graph/sk11/freeze.json`, no re-pricing. Use E9 command
sequence, L15 only, after steering and admission. No retry of live
rejections, no subset analysis or replacement. Scoring stop 05:00.

## E102. L15 live gate command; D19 notice to attr11 [before dispatch]

**attr11:** please leave 4–5 for the untimed admission at your next
boundary. Resume on available devices. Timing target 02:15–02:45 PST,
December 18: one ≤560 s suite after K4 projection and release. No
reservation outside actual HOLD; resume on removal. Steering, please
confirm relay of this window in attr11's ORCHESTRATOR (its 01:59
instruction to yield for L15 acknowledged at `a9c21cf1627:notes/codex-attr11.md:T22`).

02:04 steering check of `f647b5253a4` received: 0 counted hits on
12 target branches; source-only matches not measurements. Masked
`pytest -q tools/eval11/test_{stream,suite}.py` 7 tests, Ruff and shell
syntax clean. The test uses the numeric UID on the wire, per
`tools/perfwave9/schedule.py:command`, not the encoded table string.

E102 push or identical staged digests; on free GPUs 4 and 5 only:

```sh
tools/eval11/transfer.sh launch blind L15 1
tools/eval11/transfer.sh fetch blind L15 1
masked python3 -B -m eval11.blind audit L15 ~/pt-data/codex-eval11/l15-blind1 --write
```

`tools/eval11/blind.py:checked,run,stream_gate` pins E101 jobs, screen
and arms; `tools/perfwave9/worker.py:runtime` checks sk11's probe and
images. `tools/eval10/gate.py:run_blind,transcripts`,
`tools/perfwave9/trace.py:validate` require full top1, UID, live
packet, workspace, both axes, within-arm replay and call counts.
Additionally require equal S/T exact-pattern fingerprints, not equality
of random cross-reduction bits. No timing in the admission.

## E103. L15 admission complete [no timed slots]

**sk11: please project K4 now** per E101 and K9, citing this gate
commit. D19 single suite on all eight after origin-witnessed projection
and evaluator freeze. Target 02:15–02:45 PST, attr11 please run until
HOLD and yield there. Steering please confirm relay of this window.

`74c9ca3fe6f` E102 command: blind1 refused at `ptpool.sh gpus`
(unknown KFD ownership) **before a run directory, locks or probes**.
`transfer.sh stage blind L15 2` same snapshot; after three successful
idle queries on 4–5 without HOLD, same detached `timeout -k 15s 560s
python3 -B -m eval11.blind run L15 ~/pt-data/codex-eval11/l15-blind2`,
E102 fetch and audit with suffix 2. `graph/eval11/l15-gate.json`
`1edac86e218b…` reproduced exactly. Primary MI300X pool, gfx942,
M3000100, 304 CUs, 750 W, clocks in `run.before,after`, HIP 70226015.
GPU 4: 127; GPU 5: 129. 20 batches, 256/256 S/T top1, binding, space
and live packets, all 2,048 pattern/arm checks. No failure or dropped
case. Eight main calls per arm, eight conversions on S parallel only.
Zero timing slots; one live attempt. No HOLD yet.

## E104. K10 origin witness and L15 command [before timing]

**Verified.** `tools/eval11/stream_release.py:witness,original,project`
checked the four unique origin publication events, PST December 18:
K4 `359f4dadf66` 01:37:32, E101 `f647b5253a4` 02:03:19, E103
`08307130c5a` 02:10:49, K10 `64281460328` 02:11:38. K10
`graph/sk11/held-l15.json` `e05cc3d7c6a8…` matches all 256 original
bills, selected rows `f2f8da7ba5d4…`, from the digest-bound 3,093
K4 pairs, including both endpoints, packet hashes and deltas. No
re-pricing. Native coverage by `359f4dadf66:graph/sk11/prices.json:supply`:
585/911 tree and 1,267/2,182 parallel. 1,241/3,093 (40.1%) missing
are not zero. Of the 1,852 defined, 1,052 have zero A/B cache hints
before the exposure/alias exclusions. No inference on abstentions.

**Scoring.** E100–101 design. `tools/eval11/audit.py:labels` maps S
natural parts to T 1, keeping GSU explicitly [0,0] and reduction kind;
no macro novelty claim. `tools/eval11/score.py:stream_scores,stream_bias`
use `tools/eval10/score.py:measurements,resolve,paired,contrast_test`;
signed bias = median paired observed minus F0, in ln ratio and pp,
same draws. Tree/parallel cells only for S9.4. No gain call is made
by the evaluator. Masked 203 evaluator tests, synthetic ST label and
score smoke, Ruff clean. Steering's 02:12 relay to attr11 acknowledged.

**Command:** E104 push, then E9 with `PANEL=GROUPS_READY=L15`, run
`~/pt-data/codex-eval11/l15-timed1`, after this issuance command:

```sh
origin_masked python3 -B -m eval11.release L15 --issue codex-sk11=64281460328d6e569fa99af57f236e425ae0a200
```

Push the receipt, graph edit and ptq freeze before dispatch. One D19
suite under HOLD, ≤560 s on all eight GPUs; 26 fresh-process repeats
after the all-primary barrier. No timing retry. P7 digest push before
any reveal and fresh verification of every peer including K10, D24.

## E105. L15 evaluator release [before timing]

E104 command at `82d4d300239`: `graph/eval11/l15-release.json`
`e563a03c3750…` ptq freeze, K10 `e05cc3d7c6a8…` projected on
all 256 rows. `graph/edits/codex-eval11-l15.json` fixes the workspace
edge and K4 path before measurement. **D19 now:** all eight on the
primary MI300X pool after this push; run only once and release HOLD
immediately. The E102 blind stage and E104 projected price proof are
rechecked by `tools/eval11/timed.py:stage,check` and
`tools/eval11/stream_release.py:contract` on the staged files.

## E106–107. L15 commitment and disclosure — GA4 workspace removal

**Measured.** On these 256 fresh Double SK3 incumbents, **F0 beats
zero on pooled magnitude**, but forecasts too much slowdown on 251.
The parallel secondary clears zero; the tree secondary does not. This
is the cost of **losing** a native uniform split, not the benefit of
activating Stream-K on a grid incumbent. No substitution or dispatch
rule follows. `graph/eval11/l15-score.json:primary,population,cells`:

|Reduction|Registered → admitted → paired → resolved|Repeats|Observed / F0 median change|Median absolute log error F0 / zero|F0 − zero [paired 95%]|Spearman [95%]|
|---|---|---:|---:|---:|---:|---:|
|All (primary)|256 → 256 → 256 → 253|26|+209.84% / +487.80%|.62129 / 1.13087|**−.50958 [−.59934, −.34837]**|.971 [.958, .978]|
|Parallel|168 → 168 → 168 → 168|17|+280.41% / +722.28%|.72725 / 1.33607|−.60882 [−.72650, −.55652]|.945 [.909, .967]|
|Tree|88 → 88 → 88 → 85|9|+28.24% / +49.43%|.25739 / .24874|+.00865 [−.05494, +.04910]|.691 [.544, .792]|

**Signed residual** (median observed − F0, not subtraction of the
table medians): all −.62129 ln [−.66971, −.55332], −271.15 pp;
parallel −.72725 [−.74548, −.70491], −413.58 pp, 168 negative/0
positive; tree −.25739 [−.26829, −.21710], −34.60 pp, 83/5. Rank
and bias use all first passes; 10,000 defined F0 rank draws in each
group; zero's rank is undefined. Median between-run floor .963 pp,
combined floor 3.592 pp. **Resolution 253/256 (98.8%)**, F0 and
always-slower both 253/253 on sign; zero has no sign hits. No predicted
gains, precision undefined, neither S9.4 cell qualifies. The three
unresolved changes (+.082%, +2.992%, +1.788%) stay in the primary.

**Graph interpretation.** The main body does not change. Rewiring
WorkspaceBudget from 256 MiB to 0 removes 49,152–118,358,016 bytes
of used workspace and on parallel also removes the conversion, but
reduces the grid from Lp to L. All measured first passes are slower.
The data show that high rank does not imply calibrated magnitude;
they do not identify a mechanism for the bias. Keep the actual 8 B
Double vs native F0's 4 B split-store accounting caveat (E101 plan,
`shared/origami/src/origami/gemm.cpp:2560–2567`) and E104's **40.1%
backend abstention** visible. Do not impute, refit, or extrapolate to
other dtypes or targets. This is separate from E97's GSU index.

**Receipt.** E104/E9 commands, one `L15` timed1 suite at `2af180a35dc`
(origin 02:17:14 PST), not repeated. E106 `fab5c8a26a0` published
`13750eb49018…` at 02:18:43 before `l15-reveal.json:all_registered`
checked all 15 plans, including D27's one terminal exception. K4 and
K10 verified again. Trace, labels, reveal, score, ledger and measured
`graph/edits/codex-eval11-l15.json` now public. Score with and without
`--write` `72c8be81dcbb…` exactly. Independent NumPy reshape of
`l15-trace.json:rows,replicates` into eight 4-slot blocks, alternating
middle/outer sums, reproduces all 282 `l15-labels.jsonl` percentages
exactly. Direct indexing of the paired first-pass errors (10,000 × n,
seed 11015) reproduced all three gaps and limits within 1e−14.

**Instrument.** `l15-plan.json:rows`, `l15-trace.json:start,end,windows`:
four GridBased files NN 62, NT 65, TN 66, TT 63. Primary 8× MI300X,
M3000100, gfx942 304 CUs each, 750 W cap, HIP runtime/driver 70226015.
Boundary SCLK 131–132 and MCLK 900 MHz, not clocks under load. 32
first passes per GPU, barrier then same-device repeats. At 02:17:30
PST ±.108 s, suite **40.119 s**; 27.90% zero-busy samples over the
suite. Separate ptq lock bracket 41.57 s / 13.12% idle. All eight
exited, HOLD released, attr11 notified via E106. No cross-node ratios.

## E108. Base synchronization [D22a]

Merged `df34e2249c6` into the evaluator after E107 `e60b0636fd5`,
without rebasing either history. Union-checked the exact multiset of
LF-terminated rows in `orchestration/ledger/ledger.jsonl` (1,677 and
1,704 with 1,647 shared → 1,734) and both orders of the key union in
`orchestration/ledger/frozen.json` (95 and 93, 78 shared → 110).
All new non-ledger blobs match the base exactly. No acquisition or
price changes. Final masked smoke and score replays follow.

## E109. End-to-end evidence checks [CPU only]

At merge `dc89bcfcc41`, masked `orchestration/bin/ptgate smoke`
passed 40 suites and 1,355 tests. Replayed every scored MI300X
panel **without writing**. All twelve scorecards and graph edits
reproduced byte for byte. E97's 11-panel coverage digest still
`4795bd6891ef…`; E101's four registrations also reproduce exactly
from K6. The separate D23 check reads only the disclosed GF trace.

**W replay correction.** Direct replay with the later shared scorer
correctly refused: `tools/eval11/shadow_release.py:contract` binds
`score.py` to E95, and L15 changed that file. `shadow_audit.py:archived_score`
now checks the current public W outputs against E99, exports E99's
tools to a temporary directory and runs the original read-only verifier
on the current evidence. No source check relaxed; write, timing and
disclosure paths unchanged. E99 digest `61b42eea4d9a…` reproduced.

```sh
# PYTHONPATH=tools; masked as in E3. Full Git history and peer refs required.
for panel in A L3 L4 L5 L6 L7 L8 L9 L11 L13 L14 L15; do
    masked python3 -B -m eval11.score "$panel"
done
masked python3 -B -m eval11.coverage
masked python3 -B -m eval11.descriptive check
masked python3 -B -m eval11.shadow_audit score
masked python3 -B -m pytest -q -p no:cacheprovider tools/eval11
```

205 evaluator tests, Ruff clean. `tools/eval11/test_coverage.py:test_phase11_mi300x_coverage_excludes_l12_across_both_interventions`
counts 13,270 independent first cases and 1,342 repeats across 137
files, **not** 14,612 independent bodies. No duplicate ID, numeric UID,
symbol, padded body or problem, and no L12 overlap on any of the five.
These are phase-11 primary-pool counts, not cumulative library coverage.
The stronger stripped-body and indirect-alias evidence remains in each
registration. Results: `graph/eval11/mi300x-coverage.json` for GSU,
`graph/eval11/l15-score.json` for GA4, `graph/eval11/w-score.json`
for W. No score exists for GF or L12.
