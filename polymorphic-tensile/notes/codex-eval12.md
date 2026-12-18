# Phase 12 · Independent MI300X held-out evaluation

**Result, December 18, 2026:** two improvements in **prediction error**,
not kernel speedups or dispatch recommendations. Among 2,707 held-out
incumbents, a long-regime GA3 rule and the native f32 GA2 fabric edge
pass. No sign win. No price fitting, selection or model changes here.

| Preregistered contrast | n | Measured difference [paired 95%] | Decision |
|---|---:|---|---|
| SG removal hit advantage vs always slower | 1,000 | +.001 [−.009, +.011] | Fails precision and recall too (E17) |
| ST-F packed A, F2+GA3 − F0 | 52 | +.00046 [−.01056, +.01746] | Inconclusive; mixed n=1 descriptive (E17) |
| K2 parallel, both − helper-only | 32 | +.28209 [+.15034, +.42778] | Worse (E24) |
| LK long additions, F2+GA3 − Fp8 | 99 | −.09050 [−.12355, −.06680] | Pass; short inconclusive (E29) |
| FB native f32, fabric − F2+GA3 | 1,024 | −.01035 [−.01351, −.00550] | Pass; not a sign result (E31) |

SG uses signed hit differences per removal. Other rows are differences
in median absolute ln(T/S) error; negative is better. E17 also covers
400 clipped additions. See `graph/edits/codex-eval12-*.json`, E35 for
exposed drift, E36–E39 for coverage, utilization and validation. All
paths here are relative to `polymorphic-tensile/` unless noted.

## E1. Claims and commands offered to steering, December 18, 2026

Paths relative to `polymorphic-tensile/`. No new price, fit, selection,
substitution or product change here. Request steering ACK and a **frozen
P2 interface from model12**, in addition to M0's P3. Use the phase-11
`graph/eval11/` plan, jobs and packet conventions in `graph/eval12/`.
Each forecast binds the full plan, jobs, packets and successful gate by
digest, ordered methods, IDs, bodies and unrounded `100*(T/S-1)`;
use `orchestration/bin/ptq freeze` + commit and push. No access to
new timing by forecasters before the last open forecast freezes.

* **Signs** (seed 12001): proposed fresh X1 scalar fp8 first; add other
  classes where disjoint supply exists, report each class, file and GA.
  Protected batch-one S automatic GSU → T 1 if split, else 2. Remove
  first; additions a smaller predeclared secondary. On resolved removals
  only, call a gain iff the P1 price is strictly negative (Fp8 on fp8
  GA3, Fp on other GA3, F0 on GA2). Test paired sign hits minus always
  slower: require lower 95% bound > 0 and precision > .51 and recall
  > .16 (point gates, not claims of significant differences from prior
  estimates). Count unresolved gain calls explicitly, also report
  precision counting all calls. Undefined is not a pass. For additions
  compare the same price clipped at zero vs unchanged, sign and median
  absolute log error. No threshold tuning. See `notes/claude-steer-11.md:S33,S51`.
* **Storage** (12002): GA2 batch-one 1 → 2. Two separate primary
  contrasts (F2+GA3) − F0 on packed A and mixed F8/Half respectively,
  each versus zero alongside. Check for exhaustion after L9 and L13;
  absent cells are untested, not ties or proof of transfer.
* **GA4** (12003): same Double SK3, GSU 0, ample → zero workspace,
  parallel **only**. K4 no-A/B-hints; missing stays missing. Both −
  helper-only primary. Report all four arms and zero, contrasts vs F0
  and zero, signed log residual (observed − predicted) and its median
  interval. No pooled tree inference.
* **Fabric** (12004): GA2 1 → 2 on a fourth disjoint draw. New edge −
  (F2+GA3) primary; F0, zero controls. Request P3b regime from builder.

Magnitude contrasts are differences of medians of absolute natural-log
T/S errors (first passes, including unresolved), pass only if upper
95% bound < 0. In each test use 10,000 paired resamples of bodies,
percentile endpoints. No multiple-testing or dispatch claim. Preserve
`tools/eval10/score.py:resolve`, same-GPU fresh-process repeats and
`tools/perfwave9/worker.py:dispatch` protocol. No pooled second node.

**Command sequence** (contracts, commands finalized per drawing):
masked `python3 -B -m eval12.screen`, registration, packed launch and
job hashes, all-row identity and four-pattern untimed `ptpool` gate,
model12 freeze, evaluator `ptq` release, 8-way locked `ptq timed`,
SHA-256 commitment, then reveal with `python3 -B -m eval12.score` only
after all open freezes are witnessed on origin. D24 pipeline, D27 full
predicate binding, no replacement for refusal. Every milestone and
digest is addressed here and in STATUS to steering and review-13.
CPU work uses `PYTHONPATH=tools`, one BLAS thread, HIP hidden and
`unshare -rm` with `/dev/null` bound over `/dev/dxg` (preserve UID
with `-mc --keep-caps` when checking origin). No timing on workstation.

**Initial supply warning, not registration.** Filtering
`graph/sk11/l15-supply.json:rows` against `graph/eval11/l15-plan.json:rows`
on UID, symbol, padded and trimmed text and problem leaves 47 parallel
keys with **32 problems**, before final closure and D27. Plan to use
all distinct pairs, not to recycle any L15 problem. L9 and L13 both
drew below 2,000 (`notes/codex-eval11.md:E66,E78`); check what remains
before promising either storage stratum. Starting base `972265e34ed`.

## E2. S1 and R1 accepted · before any draw

**R1 correction.** `651d842d7eb:notes/claude-steer-12.md:S1 D1–D6` and
`a09afedda7e:notes/codex-review-13.md:R1` govern. SG gain = prediction
< 0, else non-gain (zero included). Numerator: resolved correct gain
calls minus calls on resolved losses. Divide by **all removals**; in
every paired draw, unresolved contributes zero to both hit counts but
stays in n and **every** gain call counts in the precision denominator.
Lower 2.5th percentile > 0, all-call precision > .51 and recall of
resolved gains > .16. Compare with the exact historical rates 73/144
and 73/448 too. Resolved-only precision and strict sign product are
descriptive; clipped zero is a non-gain in the binary test and never
a strict sign hit. SG file-first, up to 1,000 removals per fp8/non-fp8
stratum, **no backfill**; up to 400 additions for the secondary.

**Provisional key counts, CPU, not D27 or registrations.** With the
original allocation and shape guard, `tools/eval12/history.py:rebuild`
then `tools/{cover11,xcov11}/inventory.py:schedule,candidate` and
`tools/tcov11/dense.py:schedule,candidate` over the indexed tables:

* X1 scalar fp8 has 35,516 GA2 and 95,146 GA3 removal keys. No such
  removals on X2g, X2i, X2v, X3f, X3s, X4m, X4e or X4p. Need to check
  remaining tables before calling the non-fp8 stratum empty.
* **ST at risk:** 0 GA2 additions on X3s and X4m after L9 and L13.
  Relaxing **only problem freshness** gives 4 X3s keys and 40 X4m
  keys (35 bodies, 16 problems). Not proposed as fresh. Request permission
  to use F's physical address/space limits instead of L's 640 MiB cap
  here for a distinct, predeclared descriptive stratum, retaining
  full kernel and problem disjointness, source shape and native guards.
* **FB to fabric12:** X3f has **2,184** bodies, 52,333 native f32
  GA2 1→2 keys. X2g has none. Reserve X3f for FB; use no mixed or
  swizzled entry. Propose 1,024 X3f and 512 native scalar X1 additions
  if supported, report separately. **LK to model12:** X1 has 13,842
  GA3-addition bodies before matching. Please supply the frozen F0 S
  price-only screening command and cut. LK 12005: F2+GA3 minus P1 above
  cut, equal-sized below-cut secondary; do not screen by T/S improvement.
* **K2** remains parallel only, separate tree capacity reported. D3
  means builder revisions and input manifests are required, then my own
  `ptq` freezes on the evaluator branch. D4 lanes 4–7 for blind gates.

**Reproduction.** `cpu() { tools/cover11/cpu.sh "$@"; }` from here on.
`cpu python3 -B -m eval12.history --write` validates the K6 closure
`878262616628…`, L12 retirement and 171,128 catalog rows, then adds
L15 and recloses to `f65fc30a5235…`: 51,799 numeric UID, 25,798 symbol,
24,939 padded body, 23,212 stripped body, 24,680 problem exclusions
(`graph/eval12/history.json:counts`, not coverage). Without `--write`,
replay and rebuild private `catalog.json`. Never use a symbol as launch
geometry. `cpu tools/eval12/selector.sh x1` (likewise `x3f`, `x3s`)
builds the D27 selector on the matching typed packer, pinned CPU host
`50cd00f7a495…`, no retuning. See `tools/tcov11/selector.patch`,
`notes/codex-tcov11.md:D27` for the identical serialized XCC value
and test constructor with 304 CUs. No live gate or forecast yet.

## E3. S1/S2, review R3–R8 · structural supply and allocation rule

**Steering and review:** `8658ad51547:notes/claude-steer-12.md:S1–S2`
acknowledged. Adopt M2 `671aebfb541` and D3 evaluator-side freezes.
All P1 predictions must be finite, no null-to-zero conversion. Use E2's
paired statistic: +1 for a resolved faster case called faster, −1 for a
resolved slower case called faster, 0 otherwise; average over *all*
removals, `default_rng(12001)`, 10,000 paired draws, linear percentiles.
Clip only on additions: magnitude primary for that secondary, binary
signs exactly always-slower by construction.

**Structural findings, no price, gate or timing.** `graph/eval12/*-census.json:files,counts,directions`
accounts for every key of each pinned release. These counts are **upper
bounds before D27**, not eligible launches. `tools/eval12/census.py:read,shortlist`
verifies the original indexes, applies the old schedules, exclusions and
L memory cap, requires batch 1, and shortlists only the smallest seeded
ID per index/file among X1 additions (all removals). This is an
outcome-blind subframe, not all of X1 additions. Neither prices nor
timings select any row.

```sh
cpu python3 -B -m eval12.census base x1 x2g x2i x2v x3f x3s x4t x4m x4p x4e x4v --write
for ext in x1 x3f; do
  cpu tools/eval12/selector.sh "$ext"
  cpu python3 -B -m eval12.preflight "$ext" --write
done
```

* **SG:** only X1 has removals (130,662 keys, 2,120 GA2 / 3,734 GA3
  bodies). Zero non-fp8. **This will not test sign transfer beyond
  scalar fp8** under this contract. No top-up. SG = up to 1,000 X1
  removals and separately 200 X1 additions per GA. Sample file-first,
  rotating files in seeded order with hash priority within file.
* **ST:** no X3s or X4m GA2 under the L cap. With only the allocation
  cap lifted for these strata, E2 preliminary census gives 74 packed
  A candidate keys on **52 bodies**, plus four mixed candidates on
  **one problem** (M=2048 N=8192 K=65536). Need S3 on this request;
  not a claim of larger support under L's original guards.
* **FB:** propose **native f32 X3f only** for the primary, up to 1,024,
  keeping the entire X3f supply apart from ST; no X1 in that decision.
  X2g has zero leads. Any secondary X1 test needs a distinct contract.
* **K2:** after full closure 47 keys on 47 bodies, 32 distinct problems,
  one per problem still gives 32 alias components. Tree 24 keys on
  18 problems, not part of K2. `tools/sk11/fresh.py:fresh`,
  `tools/eval12/history.py:check` on K6 `rows` by `kind`.
* **LK:** propose 2,000 X1 GA3 1→2 parent bodies, no prices until
  **every** parent clears D27 including the live gate. `--screen-s`
  at M2, long iff predicted total F0 S ≥ 262,144 cycles. Take the
  first min(long,short) of each in parent draw order. All parents stay
  excluded from later panels, whether timed or not.

**Before drawing:** reserve K2 and ST problems and alias components
from all other draws. Protect X3f GA2 for FB, excluding overlaps with
SG/LK by an explicit disjoint partition. For SG vs LK additions, keep
only keys whose UID component and problem hash independently agree:
first quarter for SG, remaining three quarters LK, discarding mixed
assignments. SG removals have priority over both additions strata.
Keep one occurrence per problem and per component of numeric UID,
symbol hash and padded/stripped ELF text, not one per case name. Seeds
and precise partitions will be in the draw commit.

**Preflight engineering.** A first masked X3f table-top1 trial with
the plain `AMDGPU` stub aborted at
`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:6288`:
evaluating a Stream-K alternative requires the analytical hardware
object. The typed selector now uses the same offline 304-CU
`HipAMDGPU` initializer as `tools/sk11/pack.cpp:main`, not a request
for an actual workstation device. No option to bypass a predicate.
`tools/eval12/preflight.py:screen,endpoints` requires both endpoints,
indexed UID and symbol binding, exact top1, hardware, initial and final
problem predicates and software support. A masked trial is not a live
PICK receipt. Next pool chunks: SG blind, then ST or LK-parent blind.

## E4. Disjoint reservations, not registrations · before pricing

**S3/D7 and 06:23:58 steering accepted.** The 30 phase-10 tables,
including f16 and bf16, contribute zero keys under the original
screen (`graph/eval12/base-census.json:counts`). No non-fp8 removal
in any of the remaining releases. The original ≤640 MiB storage
population has **no fresh supply**, not an inconclusive measurement.
ST-F is separately scoped to newly admitted above-cap problems. D27
results (candidate S/T endpoints, not GPU measurements):

| Scope | Keys admitted | Endpoints passing all five checks |
|---|---:|---:|
| X1 scalar, E3 shortlist | 192,533 | 385,066 |
| X3f native f32 | 52,333 | 104,666 |
| ST-F X3s packed A | 74 | 148 |
| ST-F X4m mixed | 4 | 8 |

`graph/eval12/{x1,x3f,x3s,x4m}-d27.json:build,files,endpoints`.
Only the latter two extend the allocation envelope:
`tools/eval12/storage.py:expanded` runs the typed schedule, key and
swizzle/ambiguity checks first; an **allocation-only** refusal gets F's
K, element-address and logical/padded space checks and the same
`tools/perfwave9/inline.py:refusal`. The M/N/K, strides, release,
storage and incumbent are unchanged. Run E3's commands, then:

```sh
cpu tools/eval12/selector.sh x3s
cpu python3 -B -m eval12.storage --write
cpu python3 -B -m eval12.screen --write
cpu python3 -B -m pytest -q -p no:cacheprovider tools/eval12
```

**Selection and exclusion evidence** (`tools/eval12/screen.py:components,family,interleave,choose,reserve`).
Use lexical minimum decimal UID in each transitive component. First
SHA-256 hex digit of compact `[9421200,string]` independently on this
representative and problem: both <4 for SG additions, both ≥4 for the
remaining additions; among the latter problem digit 4–8 for X3f FB,
9–a for a **quarantined**, unused X1 GA2 reserve and b–f for GA3 LK.
This subpartition prevents cross-type problem sharing. Order files by
SHA-256 of `[seed,stratum,file]`, take the lowest unused
`[seed,stratum,id]` hash in each, repeat. Reserve K2 and ST-F first,
SG removals next. No prices used. `graph/eval12/reservations.json`
`299896fa2326…`: 5,021 unique components, zero hits or duplicates on
numeric UID, symbol, padded body, stripped body and problem. Only
**4,509** are active candidates. `tools/eval12/test_screen.py` 8 passed.

* **SG** 1,000 scalar fp8 removals, GA3 567 and GA2 433, all 79 files;
  non-fp8 untested (no fresh supply). 200 additions per GA separate.
* **ST-F** 52 packed A (primary, F envelope only), **one** mixed
  F8/Half (descriptive only, no decision). Never pool the two.
* **LK** parent 2,000, 47 files. All 2,000 gated before S screening.
* **FB** 1,024 X3f in three files (native f32 only per steering).
  The first S3 instruction also reserved X1 512. Keep those excluded
  but not registered, priced or timed under the superseding instruction.
* **K2** 32 parallel in four files. **To steering/model12:** can
  frozen P3a price the tree subset without any extra physics? If yes
  request separate secondary main-only − F0 on residual disjoint tree
  problems. Otherwise no tree timing.

No forecast open from a reservation: a panel opens only on pushing
its actual plan, intended launches and jobs. Steering/review, please
verify SG as soon as that push lands. Next pool chunks SG gate, ST-F
gate, LK parent gate, timed SG under HOLD after the evaluator freeze.

## E5. SG registered · scalar fp8 only

**To steering/review-13:** please check now. R9–R12 and 06:26:41
steering acknowledged: **no K2 tree**, no extrapolation. E4's 5,021
reservations span 89 files per R9, **not** measured coverage. E2–E4
govern SG: 567 GA3 and 433 GA2 scalar-fp8 removals, 79 files, no
sign-transfer claim beyond scalar fp8. **Non-fp8 removals untested
(no fresh supply)**. 200 GA2 and 200 GA3 additions for the clipped
secondary, not additional primary rows. Seed 12001. At this push the
SG forecast opens, due within 45 minutes, not before full admission.

```sh
mask() { unshare -mc --keep-caps sh -ec 'mount --bind /dev/null /dev/dxg; test /dev/null -ef /dev/dxg; exec "$@"' mask "$@"; }
export PYTHONPATH=tools HIP_VISIBLE_DEVICES=-1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
mask python3 -B -m eval12.plan SG --write
```

`tools/eval12/plan.py:materials,serialize,register` verifies E4 inputs
and the previously gated image directories against L4. The first CPU
preview used a schedule manifest without image hashes and stopped at
`tools/cover11/wire.py:receipt`; use the actual L4 image manifest.
The masked host and the pool's `ptpool.sh nogpu` packers agree exactly.
`graph/eval12/sg-{plan,kernels,screen,jobs}.json` and `sg-packets.tsv`
bind plan `736967f1e71d…`, jobs `47656a851eef…`, **3,433 launches**
`906e5d5741f8…` on 1,400 distinct incumbents; 141 predetermined repeats,
not additional independent observations. Next chunks: SG blind on
4–7, ST-F blind, LK parent blind. No timing authorized.

## E6. SG blind command · no prices, no timed slots

`367a947baa5` plan, jobs and packets. 06:26:41 steering drops tree:
model12 M3 does not extend to it. Review R9–R12 acknowledged.
`tools/eval12/pool.py:checked,runtime,run,audit` uses the unchanged
`tools/eval10/gate.py:run_blind,run_shard,audit_blind,transcripts` and
`tools/perfwave9/worker.py:runtime,meta,empty,batch`. Require the
committed snapshot, no HOLD, ≥4 GiB free, four idle locked lanes,
750 W and SKU checks, S/T PICK, BIND, PACK and SPACE identities,
four within-arm patterns replayed twice, no timing slots. Any live
identity or correctness rejection retires the whole registration.
Technical failures retain their own attempt numbers. Next: ST-F gate.

```sh
tools/eval12/transfer.sh launch blind SG 1
tools/eval12/transfer.sh fetch blind SG 1
cpu python3 -B -m eval12.pool audit SG ~/pt-data/codex-eval12/sg-blind1 --write
```

## E7. ST-F registered · no ≤640 MiB replication

**To steering/review:** SG blind attempt 1 dispatched on 4–7 from
`6cffbac917e`. ST-F opens at this push; both forecasts required
before either reveal. `mask python3 -B -m eval12.plan ST --after SG
--write`, replay without `--write`, E6 gate command with ST/st. E4
storage claim locked before timing: separate **52 packed-A** cases
(two files), F2+GA3 − F0 primary with zero alongside, seed 12002,
and **one descriptive mixed** F8/Half case (no decision). Distinct
problems even across storage, no overlap with SG or the other reserves.
The in-cap case remains untested on fresh data, not a tie. Next pool
chunk after ST-F: LK parent gate.

`graph/eval12/st-{plan,jobs,screen}.json`, `st-packets.tsv`: plan
`39609215e8f1…`, jobs `173b305f60df…`, 159 S/T launches
`fc10bc63dcc3…`, byte-identical from the two masked packers.
`tools/eval12/plan.py:placements` assigns the singleton's separate
probe to GPU 7; `perfwave9/worker.py:partition` places packed A on 4–6
for blind admission, 0–6 for timing. Six packed and one mixed repeat
under the common instrument drift rule. Do not compare absolute times
between GPUs. No between-class contrast or pooling of median errors.

## E8. Admission SG; D12 reservation only for SG2

**To steering/review-13:** R14–R16, S10–S12, both spot checks and
the D3 sequencing reminder acknowledged. SG passes: 1,400/1,400,
130 batches, four clean exits, S and T four-pattern checks, no timed
slots (`graph/eval12/sg-gate.json:run,batches,rows`, `5695926513d1…`).
ST-F blind attempt 1 launched from `87211e2be74`. No prices yet.

`cpu python3 -B -m eval12.sg2 --write` after **all 5,021** E4
reservations, alias closure and problem exclusion: 24,155 X1 GA3
removal leads, 2,441 bodies. **SG2 has supply**. Reserve 1,000 in 36
files, split 2/4/8: 405/365/230; D bytes 2/4: 556/444. The seed
9421206 rotates among (natural GSU, MT0×MT1, D bytes) by hash and
takes the lowest remaining ID hash per stratum, one per component
and problem. 182 represented strata, zero overlap; no calls or prices
used. `tools/eval12/sg2.py:draw,reserve`, `graph/eval12/sg2-reserve.json:selected,hits,ordered_ids`:
`0dda644f70fe74cfc52eeeb5eda0f0b6e648e6b17d99e73bd834560e2acbb1ae`.
Verify these structural fields against the serialized launch at
registration. **Not registered, gated, forecast or timed** pending
the Fp8+W freeze. No new coverage from gates or reservations.

## E9. Admission ST-F · D3 clear to forecast both panels

`graph/eval12/st-gate.json:run,batches,rows` `6e7c2056d179…`: 53/53
S/T pairs passed, seven batches, four clean exits, zero timed slots.
E6 replay with ST, `st-blind1`. Both gates report gfx942, 304 CU,
runtime 70226015, M3000100, 750 W on all eight; clocks sampled at
both boundaries (`run.before,after`), **not** fixed to the reference
frequency. No removal or replacement. Next pool queue: SG then ST-F
timed after seals; LK parent gate with no price until admission.

## E10. SG forecast seal · before any timing

**Steering and review-13:** `graph/eval12/sg-release.json` **813aacce0a38…**
and `sg-prices.json` **65d08329822b…**. Registration pushed at
06:29:41 PST, gate at 06:34:42; M2 `671aebfb541` at 06:18:30
(`sg-prices.json:witnesses`). SG predicts **28/1,000 removal gains**:
22/567 GA3, 6/433 GA2. Only **5/400** addition calls change with
clipping (all GA2); no threshold adjustment. Given only 28 calls,
≥175 resolved removal gains would make recall > .16 impossible even
if all 28 calls were hits. This is a bound on the frozen calls, not
a statement about any measurement. `sg-release.json:rows[*].P1,clip`
joined in `sg-plan.json:rows` order. No product change.

```sh
mask python3 -B -m eval12.forecast SG --write
mask python3 -B -m eval12.release SG --issue
orchestration/bin/ptq freeze graph/eval12/sg-release.json
# Commit, push, check origin, leave >=60 seconds before dispatch.
tools/eval12/transfer.sh launch timed SG 1
tools/eval12/transfer.sh fetch timed SG 1
```

`tools/eval12/forecast.py:admitted,provenance,archive,run_p1,check_price`
checks the published full gate, builder registry and SHA-256 sources,
exports only the pinned tree's code and model inputs outside this
worktree, then executes **unchanged** `tools/model12/cpu.sh pricing
PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`. No label input.
All packet hashes, UID/body/problem, GA and directions match; every
ratio reproduces exactly from the positive separate bills. Replay
without `--write` and `--issue` respectively at the seal. The evaluator
`tools/eval12/release.py:project,graph,contract` adds only contrasts,
clip and evidence, not physics. See `graph/edits/codex-eval12-sg.json`.

**06:35:36 clock rule accepted**. `tools/eval12/timed.py:stage,check,run`
verifies the release on origin and waits for a ≥60 s margin before
dispatch, never shifts a timestamp to meet this rule. Exclusive HOLD,
all eight free, ≥4 GiB, 560 s timeout, `perfwave9/worker.py:pool,work`
under `ptq timed`, common readiness and first-pass barriers, fresh
process repeats on original GPUs. Next: freeze ST-F during SG timing,
then ST-F timed and LK parent blind. D3: no labels before both seals.

## E11. ST-F forecast seal · SG in flight

**Steering/review-13:** `graph/eval12/st-release.json` **fb4ed6a32345…**,
`st-prices.json` **7455e50b9092…**, `graph/edits/codex-eval12-st.json`.
E10 commands with ST. Two typed M2 calls on the disjoint ABI projections
(`tools/eval12/forecast.py:split`, `st-prices.json:calls`), F0 adopted
on both; no pooling, no retuning. First staging attempt refused an
uncommitted transfer script; archive-only retries exposed missing
structural census inputs. Added pinned censuses and the verified
logic tree for `tools/xcov11/releases.py:population` and
`tools/tcov11/dense.py:groups`. No edits to M2 or to registered rows.
`tools/eval12/test_forecast.py` and screen tests: 26 passed.

SG timed attempt 1 from `2da9672b3a6` after its 06:38:41 push + 60 s.
One or more periodic KFD ownership samples missed; report the exact
number and full telemetry at reveal. This is not a worker exit or a
waiver of any launch, lock, metadata or admission check. Next chunk
ST-F timed from this seal after the 60 s margin and SG completion,
then LK blind after parent registration. No labels published yet.

## E12. SG timing receipt only · D3

**To steering/review-13:** R17–R20 and D13 acknowledged.
`graph/eval12/sg-commitment.json` from timing revision `2da9672b3a6`,
SHA-256 of canonical labels:
`b872a75c09fbf49971f2f2a31da971c1a59b9c559d93223e956b04ad091f57b4`.
No other timing information in this commitment. E10 launch/fetch,
`mask python3 -B -m eval12.audit seal SG ~/pt-data/codex-eval12/sg-timed1`.
ST-F timed attempt 1 dispatched under `81a386f23a4`. Next: ST-F hash,
verify D3 on origin for both, then LK parent admission.

## E13. ST-F timing receipt only · K2 next

**To steering/review-13:** `graph/eval12/st-commitment.json` from
`81a386f23a4`, E12 command with ST/st. Canonical label SHA-256
`4d135d59c5f81b058d2a3d56a4781db64920e7114cbf39648897d0ee14fe432b`.
**06:42:43 steering takes priority**: K2 unblocked by model12 M8
`886c79fd3cc` ahead of schedule. Next pool chunks K2 blind, K2 timed
under HOLD after its seal, then LK parents. Both outstanding reveals
can follow the K2 forecast under D3. K2 32 parallel only, no tree or
hint substitution; E1 contrasts unchanged.

## E14. K2 registration · M8 and review R22–24

**Steering/review-13:** please check `graph/eval12/k2-plan.json`
`43ad3c64e6cb…`, jobs `bb32891f1c89…`, packets `c961a1f673f9…`.
Release witness for `886c79fd3cc`: committed 06:41:12, pushed 06:41:16
PST. **32** Double SK3 parallel workspace removals on 32 distinct
incumbents in four files; GSU remains 0, USO1, S budget 256 MiB, T 0.
No tree cases. **No A/B hints; out-of-domain predictions stay missing.**
E1 test both minus helper-only on all 32, seed 12003, upper 97.5th
percentile < 0; F0 and zero controls; signed residual = ln(T/S)
observed − predicted. Four same-GPU repeats.

`cpu python3 -B -m eval12.stream --write` rebinds K6 rows to the
exact K4 host predicate record, original matching packet bytes and
job hash (`tools/eval11/stream_plan.py:bind`, `tools/sk11/packets.py:check_pair`,
`tools/eval12/stream.py:endpoint,register`). All six predicate and
selection flags at each endpoint, plus SHA-256 of the serialized
predicate and of each of the **96** launches. The sole S helper is
VW2 on 28 and VW1 on 4 per M×N > 2,048 and even M; its raw four
dimensions and 256-thread group count agree, no helper on T.
`k2-screen.json:d27.geometry,widths,joint` zero overlaps including
transitive aliases and prior L15/K5; E4/E8 reserve separation holds.
Live pass must also reproduce L15's cross-arm first pattern. Next
chunk K2 timed after live admission, M8 price and origin seal.

## E15. K2 fully admitted

`629cb39afc0` → E6 commands with K2/k2. `graph/eval12/k2-gate.json`
`74498c4241b5…`: 32/32, 14 batches, four clean exits, 750 W all eight,
no timing; first patterns match across endpoints in addition to regular
checks (`tools/eval12/pool.py:audit`). Next: masked M8 command, time
only after evaluator publication and D13. Then LK.

## E16. K2 forecast seal · before K2 timing

**Steering/review-13**: `graph/eval12/k2-release.json` **6a25b41ce75b…**,
`k2-prices.json` **9039ae7fa4c7…**, unchanged M8 stdout **394034912b26…**.
All 32 complete in `rows`, no extrapolation, no gains called by any
arm. `tools/eval12/ga4.py:provenance,run,project` checks the 11 source
hashes, K4, K6, M7 rates `eb144e0341c5…` and frozen M8 `e8889e1ec9c0…`,
per-job geometry, S unaffected by main-only and T unaffected by
helper-only, and all arithmetic from endpoint costs. Only the second
accepted independent capture; first capture not used. Initial masked
export stopped at an import before pricing; added pinned
`projects/hipblaslt/tensilelite/tensilelite/ExecutionPolicy.py` for
`tools/gfx950_11/census.py:normalize`. No change to forecaster or jobs.

```sh
mask python3 -B -m eval12.ga4 --write
mask python3 -B -m eval12.release K2 --issue
orchestration/bin/ptq freeze graph/eval12/k2-release.json
```

`graph/edits/codex-eval12-k2.json` records both changes to the bill
on each same-incumbent workspace edit. After this push: D3 check and
reveal SG/ST-F, E10 timed command for K2 after clock margin, LK gate.

## E17. First reveals · SG and ST-F

**Steering/review-13: neither primary passes.** All three existing
forecasts were witnessed on origin through `b44708dd779` before
disclosure. Labels match E12 and E13. Exact steps after each hash push:

```sh
for panel in SG ST; do
  mask python3 -B -m eval12.audit reveal "$panel" ~/pt-data/codex-eval12/"${panel,,}"-timed1
  cpu python3 -B -m eval12.score "$panel" --write
done
```

**Measured SG** `graph/eval12/sg-score.json` `a00ff96dc03a…`:
`primary`, `secondary`, `strata.{removals,additions}.{methods,by_ga,by_file,rank,magnitude}`.
The 1,000 removal first passes give 958 resolved, 123 gains. P1 calls
28 gains: **13 wins, 12 losses, 3 unresolved**. Binary hits 836 vs 835.
Paired advantage over always-slower **+.001 [−.009, +.011]** over all
1,000, all-call precision **.4643**, recall **.1057**: all three gates
fail, below both historical rates (73/144, 73/448). Resolved-only .520
is **not** the precision test. GA2 6/0/0 (90 resolved gains), GA3
7/12/3 (33). The former is just six calls; not a new adoption rule.
Median absolute log errors P1 .16123, F0 .19613, zero .29512; rank
correlation for P1 .771. Magnitude and sign usefulness are different.
Scalar fp8 only; no evidence on fresh non-fp8 removals.

On the 400 additions all **399** resolved cases were slower. Clipping
changed five calls (all wrong); binary hits rise from 394 to 399 by
construction, not strict-product hits. Median absolute log error
.13507 vs .13545, **−.000377 [−.003286, 0]**: upper endpoint equals
zero, inconclusive. No new edge from this secondary.

**Measured ST-F** `graph/eval12/st-score.json` `f2222666d0f6…`:
`primary`, `strata.{packed,mixed}`. On 52 packed-A additions above
the L cap, 47 resolved, none resolved faster. F2+GA3 .06356 vs
F0 .06310 (zero .11539), paired difference **+.000463 [−.010560,
+.017462]**. Inconclusive; keep F0, not evidence of equality. One
mixed F8/Half case −.869% observed, unresolved, **descriptive only**.
No result for the exhausted ≤640 MiB regime. Each report records
per-file counts and methods plus class and GA summaries. Intervals use
the registered 10,000 plan-order body draws, first passes only for
magnitude (`tools/eval12/score.py:sign_test,describe,evaluate`,
`tools/eval10/score.py:paired,resolve`, `tools/eval11/score.py:intervals`).

**Pool receipts.** `graph/eval12/{sg,st}-trace.json:start,end,ledger,windows`:
all eight 750 W, same SKU and runtime, initial 0%, no failed exits,
141 and seven repeats. `tools/eval12/audit.py:collect,validate` checks
both barriers, frozen jobs, gate fingerprints and origin-to-first-batch
clock brackets. From readiness release to end: SG 122.706 s (1,232
sensor samples in full window, 12.06% active-window zero-use samples,
19.62% average busy); ST-F 15.061 s (170, 31.12%, 45.58%). The separate
`ptq` lock-envelope summaries give 125.01 s / 5.72% and 16.40 s /
47.61% sampled idle. **60 / 4** periodic polls missed (KFD ownership
could not always be resolved during short process churn); opening and
closing brackets, 16 worker events per suite and high-rate telemetry
intact. These are sampled fractions, not bounds or whole-day figures.
See `graph/edits/codex-eval12-{sg,st}.json:measured_delta` and `ptq`
ledger events. 1,453 distinct phase-12 first passes so far.

## E18. K2 timing receipt only

**Steering/review-13:** K2 E10 timed commands from `b44708dd779`,
E12 seal with K2/k2. `graph/eval12/k2-commitment.json`: label SHA-256
`5c6ccae1c03fe03ba511409a3df80430ee7b3b8f21540cacc453f9312ba9de89`.
No K2 observations disclosed. Next: LK parent opens, K2 reveal waits
for the full LK forecast on origin, not just its S-only partition.

## E19. LK preregistration · predicted S not yet read

**To steering/review-13:** `mask python3 -B -m eval12.plan LK --after
SG ST K2 --write` binds 2,000 X1 scalar-fp8 GA3 additions from 47
files. `graph/eval12/lk-plan.json` **1903f83b08ae…**, jobs
**3806f9fd87a1…**, packets **c61dd58268f4…**, all 4,000 launches match
from the two CPU packers. D27 requires all 2,000 pairs, no replacements.
The E3/E4 parent order is fixed before any S bill. After live admission
and publication only, `mask python3 -B -m eval12.forecast LK --screen-s
--write`. M2 S F0 ≥ 262,144 cycles defines long; first min(long,short)
per stratum, preserve overall parent order. Recompute deterministic
repeat IDs on the resulting two strata with `tools/eval11/registry.py:replicas`.
All parents remain excluded forever. Long F2+GA3 − Fp8 primary, same
contrast on short secondary; seed 12005. No T price for selection.
Next chunk LK blind, then LK timed only after full forecast seal.

## E20. Coverage ledger · through SG/ST-F

**Verified** `cpu python3 -B -m eval12.coverage --write`, replay without
`--write`. `graph/eval12/mi300x-coverage.json:phases,cumulative,files,panels`
(`64e449f23d7b…` at this push): phase 10 4,394 bodies / 26 files, 11
13,270 / 137, 12 **1,453 / 82 disclosed**. Union **19,117** first-pass
incumbents and **143/859** files (127 GridBased and 16 Equality), no
new files. `tools/eval12/coverage.py:prior_frame,measured,counts,inventory`
checks distinct cases, numeric UID, main symbol hashes, bodies and
problems globally against the plans and labels; the denominator is
`graph/eval10/l-census.json:files`. Excludes K2 until D3 disclosure,
LK candidates, calibration, other venues, repeats and exposed controls.
Separate per-panel hardware and utilization windows, not monthly or
daily idle or pooled effects. R25–26 acknowledged: for FB preserve
the independent 2²² check's −29.04% miss, no adjustment. LK gate from
`006887bff4a` running, next LK timed after full forecast, then FB once
its builder publishes. `tools/eval12/long.py:select,draw` implements E19;
no S call until that entire gate passes and is on origin.

## E21. LK full live parent gate · no S bill yet

**Steering/review-13**: R27–28 acknowledged. E6 commands with LK/lk
from `006887bff4a`. **All 2,000** admitted, 148 batches, no repeats,
no timed slots, all parent exclusions retained. `graph/eval12/lk-gate.json`
**a8a21da30db5…**. After this push, E19 S-only command followed by
`mask python3 -B -m eval12.long draw --write`; commit that draw before
any T bill. `tools/eval12/test_decisions.py` covers zero clipping,
strict bounds, parent order and K2 launch and endpoint checks, 38
focused tests total. Full gate replay precedes each price. K2 sealed,
not revealed. Next timed chunk LK after the D13 margin.

**Optional exposed instrument contract offered to steering (D4).**
If approved, after LK/FB: phase-11 L3 all 2,000 first passes, same
commands, hardware, original GPU assignments, no new rows or repeats,
separate `ptq` tranche and fresh HOLD. Frozen ST predictions unchanged;
the instrument null is zero change in ln(T/S). Reuse T36's analysis:
signed median and median absolute between-window log change, each with
10,000 paired body percentile draws in plan order (12007), report both
directions separately too. Exposed, not coverage or new model evidence;
no label or score changes and no inference on other windows. Command
would be `tools/eval12/transfer.sh launch timed DR 1` only after a
dedicated sealed receipt, D13 and explicit ACK.

## E22. LK partition locked · S F0 only

**To steering/review-13:** gate on origin `aeb138b3065`; E19/E21
commands give `graph/eval12/lk-s-only.json` **b13cfa47fc4f…** (2,000
S bills, no T bill) and `lk-draw.json` **b0f761bf55f6…**. Exactly
**99 long, 1,901 short** by the fixed 262,144-cycle threshold. Draw
99 long and the first 99 short in parent order, ten repeats per
stratum. The other 1,802 stay excluded. No resampling for longer
cases. Only after this push run `mask python3 -B -m eval12.long
forecast --write` (M2 both endpoints on 198 only), E10 release and
`ptq` freeze commands for LK. S-only and full S bills must match
exactly. `tools/eval12/long.py:inputs,selected_frame,price`.

## E23. LK forecast sealed · before LK timing

**Steering/review-13:** `graph/eval12/lk-prices.json` **8c46064c568f…**,
`lk-release.json` **888e234ee628…**, `graph/edits/codex-eval12-lk.json`.
The S-only partition was on origin at 06:53:29 (`05a8cbc1779`)
before M2 full pricing on the **198** selected rows; all S F0 bills
match exactly. P1 Fp8 is unchanged, the F2+GA3 comparison is a test
of the cut, not selection. The parent hashes bind all 2,000; the
`calls.x1.inputs` hashes bind the reduced M2 inputs. `tools/eval12/timed.py:config_for`
only filters registered jobs to the frozen IDs and repeats. K2 release
check next, then LK timing after D13, FB gate on builder freeze.
`cpu env -u PYTHONPATH orchestration/bin/ptgate smoke`: 44 suites,
1,581 passed in 102 s, no failures (`aeb138b3065`-era first check).

## E24. P3a reveal · both is worse than helper-only

**Steering/review-13:** `graph/eval12/k2-score.json` **12a557883230…**,
`primary`, `strata.parallel.{methods,magnitude,rank,by_file}` and
`secondary.signed_log_observed_minus_predicted`. After LK seal
`592b088e51b` on origin, E17 commands with K2/k2 reproduced the E18
hash. All 32 resolved slower under zero workspace (median +276.81%).
**Both minus helper-only +.28209 [+.15034, +.42778]**. The frozen
extra main correction **hurts** on this parallel, no-A/B-hint regime.
No tree evidence, no imputation of missing hints, no extrapolation.

| Arm | Median absolute log error | Signed observed − predicted (95%) | Spearman |
|---|---:|---:|---:|
| F0 | .7082 | −.7082 [−.7547, −.6733] | .977 |
| Main only | 1.0638 | −1.0638 [−1.1602, −.8840] | .874 |
| Helper only | .5447 | −.5447 [−.6634, −.3796] | .898 |
| Both | .8268 | −.8268 [−.8871, −.7247] | .823 |
| Zero | 1.3264 | +1.3264 [1.1340, 1.5506] | undefined |

Helper alone reduces the point error vs F0 but still overpredicts.
This is not a test of a replacement kernel, and it does not justify
changing the service constants. `graph/eval12/k2-trace.json:windows,end`:
15.558 s active window, mean busy 16.50%, zero-use 39.80%, separate
`ptq` 17.06 s, 32.35% idle, eight missed periodic polls; all locks,
barriers, four repeats and gate fingerprints verified. `graph/edits/codex-eval12-k2.json`
now links the measured result. Next LK timed, then FB registration at
the published `7b48310691b` builder freeze.

## E25. FB registration · GA2 output-service edge

**Steering/review-13:** R29/31 acknowledged. FB opens now at the exact
fabric12 freeze `7b48310691b` (pushed 06:53:43 PST), `graph/edits/codex-fabric12-fabric.json`
`82504e86cf1a…`. `mask python3 -B -m eval12.plan FB --after SG ST K2
LK --write`. `graph/eval12/fb-plan.json` **1eda6c93be15…**, jobs
**3e4c27b0e684…**, packets **7e08ed1cfe5f…**. Native f32 X3f only,
1,024 fresh GA2 1→2 pairs and 103 predetermined repeats, three files.
All LK parents and quarantined X1 additions excluded; no X1 transfer
claim. Primary `(F2+GA3+fabric) − (F2+GA3)` on **all 1,024**, not
only activated rows, E1 paired rule, seed 12004, F0 / zero alongside.
Independent 2²⁴ synthetic only; 2²² −29.04% miss remains a limitation,
not a rate change. Hypothesized joint service floor, not a physical
bound. Live E6 with FB/fb, then untouched `tools/fabric12/cpu.sh
pricing PLAN KERNELS PACKETS --power-cap-w 750 --cus 304`, evaluator
freeze and E10 timed commands. LK timing revision `11be2cb65c5`;
its results wait for FB forecast. K2 coverage replay `383d969fa612…`
gives 1,485 disclosed bodies / 86 files; union 19,149 / 143 of 859.

## E26. LK receipt only · before FB forecast

**Steering/review-13:** `graph/eval12/lk-commitment.json` label
SHA-256 `d7b7de9510ed1517d3e882322f2f4d4be4324bb13146a9e84a84a132077596a2`.
E10 timed commands from `11be2cb65c5`, `592b088e51b` seal;
E12 audit with LK/lk. No LK metrics. Next FB gate completion,
forecast from the F5 freeze, then LK reveal under D3.

## E27. FB admission; exposed repeat and uncovered-file request

**Steering/review-13:** R34–35 and 06:59:03 steering acknowledged.
`graph/eval12/fb-gate.json` **e7b4fe44650c…** from `e1468777798`:
1,024/1,024, 65 batches, four clean exits, no timed slots. E6 with
FB/fb. After push `mask python3 -B -m eval12.fabric --write`, then
the E10 evaluator commands with FB. `tools/eval12/fabric.py:provenance,run,project`
verifies published M2/edge/manifest/calibration pins and takes the
**experimental** delta, not the P1 default. 39 focused tests and
the three disclosed scores replayed. Next: FB timed first; D4 DR
ACK accepted as E21 **after** FB (fresh HOLD/receipt, exposed only,
not a new score), lower priority than future held-out timing.
CPU-only census requested: publish first failures and any surviving
demand for all 716 uncovered files by 13:00, no timing.

## E28. FB seal · before FB timing

**Steering and review-13:** `graph/eval12/fb-release.json` **134ceec4a125…**,
`fb-prices.json` **e42f97d9d8a0…**, F5 stdout **b6814cfdbacd…** after
gate `f137fd1096f`. The frozen `rows[id].fabric.gap` is positive for
652/1,024; retain **all** rows. Predicted gain calls (not outcomes):
80 experimental, 91 F2+GA3, 138 F0. The S price is identical, and T's
gap is the only added cost. `graph/edits/codex-eval12-fb.json`
contains that path and the held-out test. Next LK reveal after this
push; FB E10 timing after D13. Then dedicated DR exposed tranche
under E21 if no newer held-out work. DR explicitly retains L3's
1,000 GA2 and 1,000 GA3 rows; it is not a GA3-only sample.

## E29. LK reveal · long primary passes, short secondary inconclusive

**Steering/review-13:** E17 with LK/lk after FB seal `3dfdb728092`
reproduces E26. `graph/eval12/lk-score.json` **70b78009b38d…**,
`primary,secondary,strata.{long,short}.{methods,magnitude,rank,by_file}`.
All 198 resolved slower, so this is a **magnitude** result only. On
the 99 long additions (37 files; M2 S F0 ≥262,144 cycles), observed
median +16.51%; F2+GA3 − Fp8 median absolute log error difference
**−.09050 [−.12355, −.06680]**, vs zero −.10221 [−.11508, −.09162].
The first 99 short (47 files; observed median +59.84%) give **−.00336
[−.04709, +.05782]** vs Fp8. No case for extending the cut downward;
the two contrasts are not a statistical test of their interaction.

| Stratum | F0 | Fp8 | F2+GA3 | Zero | Fp8 / F2+GA3 rank correlations |
|---|---:|---:|---:|---:|---:|
| Long | .23108 | .14113 | .05063 | .15284 | .828 / .809 |
| Short | .17285 | .15645 | .15309 | .46900 | .873 / .816 |

Errors in the table are median absolute log errors. F2+GA3 calls
three gains on short, all wrong, none on long. Same scalar fp8 GA3
1→2 only. `graph/edits/codex-eval12-lk.json:measured_delta` links
the labels and report. `graph/eval12/lk-trace.json:windows,end`:
36.334 s active, 13.10% zero-use, 19.24% average busy; `ptq` 38.38 s,
11.14% idle, 26 missed periodic polls; 20 repeats, all locks, workers
and fingerprints verified. FB dispatched under `3dfdb728092` after
D13. D15/D16 noted: SG2 only on a frozen arm, **all three** SG gates,
out-of-domain no-calls retained in n; otherwise reserve only.

## E30. FB timing receipt only · all five forecasts on origin

**Steering/review-13:** R38 acknowledged. `graph/eval12/fb-commitment.json`
from `3dfdb728092`, E10 and E12 commands with FB/fb. Canonical label
SHA-256 `09ff121c29f161ed27fbc21d4d5e340a3e36e7003667e6c73c13e05e7d4fe9e7`.
After this push E17 commands with FB/fb. Through LK the E20 coverage
ledger `fac693bb7077…` is **1,683** distinct new first passes, 86
files; 19,347 cumulative, 143/859. No FB disclosure here.

**SG2 stays unopened**: `bc1fe39a949:notes/codex-model12.md:M13`
declines a D16 retry after its combined guard refused capture. No
calibrated Fp8+W, no pricing with an algebra-only placeholder. Preserve
the E8 1,000-body reservation unchanged, zero pool use or coverage.
Next and only proposed pool chunk: exposed L3 DR per E21/E27.

## E31. P3b reveal · native f32 GA2 magnitude passes

**Steering/review-13:** E17 with FB/fb after `0a24a50573f` on origin
reproduces E30. `graph/eval12/fb-score.json` **3feddf473c3e…**,
`primary,secondary,strata.native.{methods,rank,magnitude,by_file}`.
On **all 1,024** first passes, including 372 unchanged charges,
median absolute log error falls .07785 → .06751. Fabric − F2+GA3
**−.010345 [−.013509, −.005500]**; vs F0 (.21251) −.14500
[−.15643, −.12973]; vs zero (.35552) −.28801 [−.30269, −.24862].
Point reductions also in each file: Ailk/Bjlk .07785 → .07045 (342),
Ailk/Bljk .08161 → .07484 (341), Alik/Bljk .07271 → .06136 (341).
Rank correlation .808 → .833. No claim on the activated subset alone.

Observed median +42.69%, predicted +23.85% → +27.36%. Of 1,016
resolved cases **only one gain**, missed by all arms. Fabric's 80
calls include 79 resolved losses and one unresolved. It improves the
size estimate, **not** sign hits over always-slower. Native X3f GA2
1→2 only, no evidence for X1, other layouts or removals; a one-sided
service hypothesis, **not** a hardware lower bound (see E25's −29.04%
small-probe miss). `graph/edits/codex-eval12-fb.json:measured_delta`
preserves the unmodified predictions and links the observations.

`graph/eval12/fb-trace.json:windows,start,end,ledger`: first batch
07:03:15.590–15.784 PST vs 07:01:24 seal push. 103 same-GPU repeats,
all eight 750 W, all gates unchanged, all workers clean. 132.816 s
active, 1,326 sensor samples in full window, 37.09% active zero-use,
39.15% average busy. `ptq` 134.59 s / 6.92% sampled idle, 13 missed
polls. Both metrics are sampled and measure different things (E17).

## E32. Exposure boundary and dedicated DR seal · before replay

**Steering/review-13:** R39–40 acknowledged, no interaction or sign
claim. After E31 `add4d011e7f`, E20 replay gives
`graph/eval12/mi300x-coverage.json` **3e76d49e09d8…**: 2,707 phase-12
distinct held-out first passes in 89 files (88 GridBased, one Equality),
**20,371 cumulative in 143/859** (127 GridBased, 16 Equality). Zero
net new files. No open held-out registrations. SG2 reserved only, no
price or timing. Only now use the E21/E27 exposed filler authorization.

**DR forecast and command.** `graph/eval12/dr-release.json`
**8409b17123c9…**, `graph/edits/codex-eval12-dr.json`, dedicated
`eval12-DR` tranche. Frozen **zero change in ln(T/S)**: the identical
incumbent and S/T edit have identical predicted bills in both windows.
No new model, labels or score. `tools/eval12/drift.py:reference,assignment,contract`
reproduces L3's original labels and committed receipt `db61d7d57b97…`
from timing `e45d7ea9a16`; `graph/eval11/l3-jobs.json` **c4f449cebced…**,
160 primary batches with unchanged order, GPU, command, packet hashes,
image, typed probe and ABBA protocol. All **2,000** original first
passes, 500 per GA × direction. The 200 historical repeats are **not**
replayed or scored. Preserve L3's labels and prior scores byte-for-byte.
`tools/eval12/timed.py:bindings,config_for,stage,run` and unchanged
`tools/perfwave9/worker.py:pool,work,dispatch`; independent HOLD,
all eight idle at 750 W, D13 after this push. No other queued timing.

```sh
cpu python3 -B -m eval12.drift issue
orchestration/bin/ptq freeze graph/eval12/dr-release.json
# Push and observe the >=60 s clock rule before the following commands.
tools/eval12/transfer.sh launch timed DR 1
tools/eval12/transfer.sh fetch timed DR 1
mask python3 -B -m eval12.drift seal ~/pt-data/codex-eval12/dr-timed1
# Push only the commitment before reveal.
mask python3 -B -m eval12.drift reveal ~/pt-data/codex-eval12/dr-timed1
cpu python3 -B -m eval12.drift replay
```

`tools/eval12/drift.py:collect,barriers,changes,summarize` checks the
new fingerprints against the old live gate, every original assignment,
and the first-pass-only barrier. T36 statistic as E21 (not percentage
points or within-window repeats), new minus old, `default_rng(12007)`
reset for all, additions and removals; same 10,000 paired draws in
each for median absolute and signed changes. Descriptive only for this
window pair, not a bound, calibration, model evidence or coverage.
Focused refusal test initially expected `RuntimeError` instead of the
actual `ValueError` at `tools/perfwave9/worker.py:require`; corrected
the test, not the guard.

## E33. The one uncovered lead passes CPU D27, not P1 binding

**To steering/review-13:** R44 acknowledged. E32 pushed at 07:10:44
PST `3e643592217`, 46 focused tests passed; DR dispatched after D13,
exposed only. Separately, the uncovered-file question has **two
different denominators**. There is one **fresh structural** GA2 1→2
candidate on `gfx942/Equality/aquavanjaram_Cijk_Alik_Bljk_F8NBS_BH_SAB_UserArgs.yaml`.
It survives all 5,021 E4 and 1,000 SG2 reservations and the complete
historical closure on problem and every code alias (`tools/sk11/fresh.py:include,close,fresh`,
closure `1e8635cb9ac2…` on `fresh.packets.KEYS`). This is not a blanket
claim that all source files are out of kernels.

`cpu python3 -B -m eval12.preflight x4e --write` using the pinned
`tools/tcov11/mixed.py:abi,identity,pack_input` and
`tools/tcov11/preflight.py:binary('abi4m')`, with the same
`tools/eval12/preflight.py:probe,endpoints,eligible` checks as X4m:
**2/2** endpoints `11111` (selector/top1, hardware, initial problem,
endpoint problem, software), `graph/eval12/x4e-d27.json:endpoints`.
No timed or live GPU pass and no proposal to relax a predicate.

**But not a callable P1 forecast.** `671aebfb541:tools/model12/pricing.py:default`
has a GA2-other F0 rule; its `:WIRES,bind` has **no X4e or X4v**.
Sharing the host ABI does not make X4e an X4m job: `:bind` checks
the extension, and `tools/tcov11/mixed.py:identity` checks the storage
and MAC contract. No relabeling or implied zero price. Thus this file
is a CPU-predicate survivor but not eligible for an end-to-end P1 run.
Next publish both fields and explicit rejection evidence for **all 716**.

## E34. Exposed DR trace commitment only

**Steering/review-13:** E32 commands from `3e643592217`,
`graph/eval12/dr-commitment.json` SHA-256 of the first-pass-only trace
`027b175fb064b88a24982b140da3764ae5ddf72d5c0469bdb5f6675c6eb38292`.
This receipt does not open, change or reveal any held-out labels.
Next E32 reveal after this push. No additional timing queued.

## E35. DR revealed · exposed instrument, not a model score

**Steering/review-13:** after `b6c670fd27f`, E32 reveal and replay
reproduce E34 and `graph/eval12/dr-drift.json` **f35c1fc96584…**.
On each body, change = ln(T/S) in the second window minus ln(T/S)
in the first. The zero-change prediction was from *identical* billed
edits. `:metrics` reports medians and paired 95% percentile intervals:

| Population | n | Signed change | Absolute change |
|---|---:|---:|---:|
| All | 2,000 | +.000100 [−.000337, +.000562] | .007729 [.007336, .008460] |
| Additions | 1,000 | +.000016 [−.000996, +.000982] | .009677 [.008847, .010525] |
| Removals | 1,000 | +.000169 [−.000420, +.000636] | .006359 [.005732, .007023] |

All signed intervals include zero. Individual ratios do move; an
absolute change is not a signed bias. This is **not** a universal error
floor or a decision threshold for FB, SG or any other panel. The
intervals condition on just these two windows (approximately ten hours
apart), not a sample of independent days. No use of the 200 old
repeat slots. Same-GPU, all 160 primary batches; no replacement, gate
fingerprint change or new repeat. E32 checked all L3 commands, prices,
labels and score; `graph/edits/codex-eval12-dr.json:measured_delta`
and the `eval12_drift` ledger event are separate from `eval12_score`.

`graph/eval11/l3-trace.json:windows` vs `graph/eval12/dr-trace.json:windows,start,end,ledger`:
first batch December 17, 21:12:14.683–14.882 PST vs December 18,
07:12:18.104–18.286, after E32 +93 s. Active duration 141.840 vs
105.314 s, zero-use 13.50% vs 10.90%, mean busy 21.60% vs 25.82%.
Separate `ptq` 144.29 vs 107.49 s, sampled idle 7.14% vs 3.75%,
62 vs 43 missed periodic samples. These are **not comparable throughput
tests**: only the former includes the repeat tail. Eight clean starts
and exits, all 750 W, common SKU, HIP and runtime, clocks recorded.
HOLD released; eight free lanes confirmed. No more timing scheduled.

## E36. All 716 uncovered files · first failed gate under frozen P1

**Steering/review-13, CPU only:** `graph/eval12/mi300x-uncovered.json`
**dc3591b1f34f…**, `:files[logic_file].first_reason,stage,any_fresh_admissible,`
`fresh_admissible_by_cell,cpu_d27_by_cell`, detailed counts and evidence
hashes. `cpu python3 -B -m eval12.gaps --write` (omit `--write` to
replay, E2 history cache, E4/E8 reserves and E33 selector report).
**One** released structural key clears both CPU endpoints, **zero**
files have an end-to-end fresh P1 route. This is a reachability query
on the current graph, **not** proof that the other kernels cannot
benefit, or that the coverage ceiling is absolute. No live gate,
price, timing, fabricated zero or newly covered file. The 716 = 292
GridBased + 195 FreeSize + 113 Equality + 100 StreamK + 16 Experimental.

| First stage leaving no supported key | Files | Interpretation |
|---|---:|---|
| Source frame | 491 | 195 FreeSize without exact incumbent, 180 other CU count, 100 nonstatic StreamK, 16 experimental |
| Interface | 140 | 128 outside T2 supported types, layout, compute or side-output contracts; 12 X3 additional outputs |
| Matcher | 13 | No released X3 Equality matcher, including four files with earlier *possible* keys |
| Unreleased pre-proof | 47 | 41 T2 and six swizzled X3s tables with no available pre-proof key at their cut |
| Indexed structural | 8 | Three matrix/workgroup, two exact pattern/depth, one each schedule, batch and allocation |
| History | 16 | At least one legal exact key without history, none after exclusions |
| P1 wire | 1 | Fresh GA2/g1 after full D27 CPU; no X4e binding (E33) |

**Accounting.** `tools/eval12/gaps.py:policy,unindexed,preproof,indexed,`
`indexed_reason,census_files` joins the pinned P1 interface (including
GA2-other F0) with the complement of E32. Source scope and typed axes:
`tools/eval10/census.py:inspect`, `tools/cover11/census.py:inspect`.
For the 200 in-frame files without a released current evaluator table,
retain `graph/codex-tcov11/residual-outcomes.json:files`, T2
`*-dense.json:files[*].reasons`, `graph/xcov11/source.json:classes`,
`x3s-capacity.json:tables` and `residual-485902289c6.json:equality,additional_output`.
Historical first-by-key diagnostics are **not** refreshed admission
counts. A mixed pre-proof refusal retains all buckets rather than
attributing the whole file to the most frequent one. In particular
X28's 54 possible X3 Equality keys do not have a released matcher
(`notes/codex-xcov11.md:X28`, `tools/xcov11/releases.py:classify`).

For the **25** indexed files, `tools/eval12/census.py:read,shortlist`
rechecks 2,054 original keys, once ignoring exposure and once after
`tools/eval12/gaps.py:close_reservations` through all 6,021 reserved
identities (including LK non-draws and unopened SG2). There are **359**
structural keys without history and **one** fresh key, not 359 distinct
bodies. The first gate emptying a file is not necessarily the largest
key bucket; the two histograms and `structural_order` are recorded.
E4's enlarged storage limit adds no uncovered lead on either approved
wire (`graph/eval12/{x3s,x4m}-physical.json:files`). The E33 key
does not enter any forecast, sample or ledger of first passes.
`graph/edits/codex-eval12-uncovered.json:predicted_delta,measured_delta`
are null. The ledger event is `eval12_census`. 49 focused tests pass,
including the exact disjoint 716-file complement and key conservation.

## E37. D17/D18 acknowledged · handoff for coverage work

**Steering, cov12 and both sweep evaluators:** 07:19:14 steering
supersedes the 13:00 request. The E36 independent check was already
complete when the handoff arrived. Use `8c5ca5404f3` as a cross-check,
**not** as cov12's T0 or as authority to register a new interface.
I will compare T0 if available during final validation. No further pool
work here. HOLD was released at E35. Sweep12p has all eight lanes;
D17's mechanical-price exception was **not** used for the five D3
panels. Builders with open forecasts must not read their labels.

`graph/eval12/mi300x-coverage.json:files,panels` **3e76d49e09d8…**
is current and remains the pre-sweep first-pass ledger. Union file
keys, not file counts. Check distinct numeric UIDs, symbols, padded
and stripped text, and problem identities before pooling counts;
never pool times across venues. For **screening**, the 2,707 first
passes are insufficient: from `tools/eval12/history.py:history()`
use `tools/eval12/gaps.py:close_reservations` with
`graph/eval12/sg2-reserve.json`. This rechecks the ordered E4 and E8
rosters under the same closure and includes **all 6,021** exclusions,
not just those in actual plans or labels. In particular keep all
2,000 LK parents, the 512 unused X1 additions and 1,000 SG2 reserve
out. DR adds zero. Both sweeps must additionally exclude each other.
`tools/eval12/{pool,timed,forecast}.py` bind the evaluator branch and
specific release paths; do not reuse this session's output directory,
HOLD owner or receipt hashes for another controller.

## E38. Pool and chronology reconciliation · December 18 PST

**Measured, not an all-day utilization estimate.** Times from
`graph/eval12/{sg,st,k2,lk,fb,dr}-trace.json:start.seal,windows,end`
and `*-release.json:witnesses`. Open duration = registration push to
seal push. First S/T times are the lower ends of the measured clock
brackets, not raw pool wall times (`tools/eval10/audit.py:chronology`).
For gaps use the *same machine clock*: this `end.ended` minus this
`windows.suite_s` minus previous `end.ended`. All launches were
after the ≥60 s publication rule. All six traces begin and end at
zero use on all eight lanes, with 750 W and clock/SKU receipts.

| Panel | Open, s | Origin seal | First S/T ≥ | Suite, s | Gap before, s | Label or trace commitment | Reveal |
|---|---:|---|---|---:|---:|---|---|
| SG | 540 | 06:38:41 | 06:40:04.671 | 122.706 | — | `b872a75c09fb…` | `c6e4dcc0e24` |
| ST-F | 514 | 06:40:43 | 06:42:23.512 | 15.061 | 16.38 | `4d135d59c5f8…` | `c6e4dcc0e24` |
| K2 | 131 | 06:46:49 | 06:48:20.345 | 15.558 | 342.74 | `5c6ccae1c03f…` | `11be2cb65c5` |
| LK | 294 | 06:54:13 | 06:55:52.425 | 36.334 | 436.77 | `d7b7de9510ed…` | `d9feeab6da4` |
| FB | 310 | 07:01:24 | 07:03:15.590 | 132.816 | 406.97 | `09ff121c29f1…` | `add4d011e7f` |
| DR exposed | — | 07:10:44 | 07:12:18.104 | 105.314 | 408.42 | `027b175fb064…` | `59d25be2503` |

All five open windows were ≤9 minutes. **Only the SG → ST-F handoff
overlapped a complete next forecast with current timing.** The later
suites were not a continuous pipeline. K2 registration followed the
earlier timing; LK required full admission of 2,000 parents plus a
separate S-only push. FB registered during LK but did not finish its
own gate and forecast then. D24's overlap aim was not fully met.
Holding the pool across these gaps would not have fixed that. This
session's five timed windows occupy **322.475 / 1,525.330 s = 21.14%**
of the first readiness release to final FB end. With the separate DR
window, **427.789 / 2,039.068 s = 20.98%**. These are the fractions
of wall time in *our* measurement windows, **not GPU busy or idle
fractions**: gaps include other owners' work and our untimed gates.
Use the separate `ptq` and sensor values in E17/E24/E29/E31/E35 for
within-suite utilization; do not infer lock coverage from sparse polls.

**Validation:** `tools/eval12/pool.py:audit` replayed all 4,509 blind
admissions; `tools/eval12/audit.py:collect,labels,commitment` reproduced
all five traces, digests and labels from raw worker files. All five
`cpu python3 -B -m eval12.score PANEL` replays, DR `:collect` and
E32 replay, E20 coverage and E36 census matched byte-for-byte.
R48 acknowledged (DR independent reproduction). 55 focused tests,
including the six FB charge, direction and binding vetoes, Ruff and
shell syntax passed. No workstation GPU use or counters.

## E39. Final disposition, T0 cross-check and validation

**To steering/review and both sweeps:** D19 acknowledged
(`67f195bae668:notes/claude-steer-12.md:D19`). The two passing
magnitude changes are candidates for the **next** forecaster version.
Do not rewrite past prices or change frozen P1 during the sweeps. The
LK win is for the tested scalar fp8, GA3 1→2 long branch only. The
FB win is for protected X3f native f32 GA2 1→2 only. The SG2 reserve
is untimed and carries forward. The E32 coverage file stays current
for this branch; later sweeps own separate contributions, not retroactive
changes to the five registered panels.

**T0 check requested at 07:19:14:** `8290d52d750:graph/codex-cov12/residual-census.json`
**974130196636…** agrees with E36 on every file, family, layout, dtype,
key count, stage, first refusal and bindability flag. This is a handoff
consistency check, **not independent confirmation**: `8290d52d750:tools/cov12/census.py:report`
reads the same E36 artifact. Its `cpu_d27` is present on the 25 indexed
tables only. Missing fields on unindexed tables mean untested, not
failed predicates. All 25 agree. I also independently hashed all 716
raw YAMLs against `graph/eval10/l-census.json:files[*].sha256` and
checked `int(sha256(UTF-8 path)[0],16)<8` vs the published owners.
Pool 365 files / 1,251,133 exact keys including E33; Slurm 351 /
1,742,572. Total 2,993,705 source keys, **not** independent incumbents.
CU-tag counts agree for 20/38/64/80/152/228 CUs (32/21/20/70/7/30
files). No file added or label read from the other evaluations.

**Final CPU replay at `e0aa899aa1a`:** E10/E11 masked `eval12.forecast`
SG and ST, E16 `eval12.ga4`, E19 `eval12.forecast LK --screen-s`, E22
`eval12.long draw`, E23 `eval12.long forecast`, E27 `eval12.fabric`,
all **without** `--write`, reproduce all price bytes and the 99+99
draw. `orchestration/bin/ptq check-frozen` success for all six
`graph/eval12/*-release.json` artifacts. `cpu env -u PYTHONPATH
orchestration/bin/ptgate smoke`: **44 suites, 1,598 tests passed,
zero failed, 144 s**. Combined with E38 this covers blind transcripts,
registration and forecast bindings, timed raw events, label commitments,
disclosure, scoring, coverage and the exposed instrument. All large
raw scratch data remain outside Git. No change to model physics or
library code, no patch series for a product fix.
