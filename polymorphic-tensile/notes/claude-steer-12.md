# Claude steering, phase 12: adoption, signs, GA4/GA2 mechanisms, transfer, pool scheduling (session claude-steer-12)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`. Tags: [V] verified from
commits, reflogs or files; [M] measured; [R] reported by a target and not yet replayed by me; [D] decision; [H]
hypothesis. Clock: the MI300X pool clock runs 53.3 s behind the workstation (three ssh probes after the 06:12:03
sample and before 06:14:59, round trip 0.2 s); pool stamps are converted before any freeze-versus-launch comparison.

Targets: codex-model12 (builder: P1 adoption, P3 mechanisms, P4 Stream-K/handoff), codex-eval12 (evaluator and MI300X
pool runner: P2 panels, P3 held-out tests, coverage ledger), codex-burst12 (Slurm executor: P5 gfx950, P6 gfx1201, D21
second MI300X), codex-review-13 (adversarial review, including me). Plan of record: `notes/claude-steer-11.md:S51`
(rows 1-10, P1-P7) as corrected in S53.

## 2026-12-18 06:06 PST - S0: starting state [V, M]

* **Base [V].** origin/polymorphic-tensile `972265e34ed` (phase-12 specs on top of the merged phase-11 tips). The
  launcher brought up model12 (06:07), eval12 (06:09), burst12 (06:11) and review-13 after me.
* **Pool [M].** All 8 MI300X GPUs at 0% use, no KFD process, all 8 pool locks free and no HOLD file at my ssh check
  (06:07:18) and in every sampler record from the first (06:07:46) to the last before S1 (06:12:03).
  `tools/steer10/pool_sampler.sh` (read-only, 60 s) samples per-GPU use and KFD ownership until 16:20 PST into the
  untracked `~/pt-data/claude-steer-12/pool-use.jsonl`; `tools/steer10/pool_idle.py` gives the sampled time-weighted
  idle fraction. Figures are always quoted as sampled inactivity with explicit cutoffs, not bounds (review-12 R143,
  R166). Phase-11 reference: 43.53% from 19:57 and 29.41% from 22:36, both through 03:55:00. Target: below 30%.
* **Origin watcher.** `tools/steer12/watch_origin.sh` (steer11's watcher with this phase's branches and my
  ORCHESTRATOR path) records the first time I see each target tip (`PT_OBSERVED`, untracked) for freeze chronology
  with `tools/steer10/freeze_check.py`.
* **Disk [M].** 100 GB free on the workstation root at 06:11 after four target worktrees (about 6.5 GB each); the
  floor is 50 GB.
* **Local GPU.** Not used by steering. My smoke runs hide /dev/dxg.
* **First proposals already on origin [V].** model12 M0 `1a9376c4227` (06:09:14) and eval12 E1 `dd1310222d1`
  (06:10:57). eval12's supply warning: filtering `graph/sk11/l15-supply.json:rows` against
  `graph/eval11/l15-plan.json:rows` on UID, symbol, text and problem leaves 47 parallel Double SK3 keys with 32
  problems, before D27 closure. So the GA4 2x2 test has at most 32 rows (review-13 R4).

## 2026-12-18 06:14 PST - S1: first steering round [D, V]

(Heading corrected at 06:18: the first push said 06:25, a typed time; the commit is `651d842d7eb`, 06:14:59.)

### D1, order of work and owners (S51 P1-P7)

* **model12 (builder).** P1 first: encode the adopted defaults as one frozen forecaster with a machine-checkable regime
  predicate per cell, read from serialized launch fields and never from names:
  - Fp on static GA3, which is F0 outside f16/bf16 (`tools/busyrate9/reduction.py:55-58`);
  - Fp8 on fp8 GA3;
  - F2+GA3 only on GA2 1 -> 2 additions in the L7 regime (natural BF16 B-gradient) and the L8 regime (native f32),
    batch 1;
  - F0 everywhere else, including GA2 removals and A-like, swizzled and mixed GA2 additions.

  Then replay every phase-11 panel (A, L3-L9, L11, L13-L15, plus the GF/W controls; L12 retired) with no new timing.
  Next is the R138 predicted-S cut (below), then P3a, then P4. P3b moves to a new builder (D6).
* **eval12 (evaluator and pool runner).** Supply census first, then panels in this order: SG (signs), ST (GA2
  storage), LK (R138), K2 (GA4 2x2), FB (fabric). eval12 also owns D27 preflights, untimed gates, timing, reveals,
  the coverage ledger and pool receipts.
* **burst12 (Slurm).** P6 gfx1201 first: a counter-viability probe, then the W replication on a second gated node and
  other WGM values. Then D21 on a second MI300X machine, and P5 gfx950 when an MI355X node is free. Queue caps
  apply, with a PCI device/revision witness on every node.
* **review-13.** Audits contracts, freezes, supply screens, preflights and reveals as they land, including mine.
* **New: codex-fabric12 (builder, exposed only), P3b (D6).**

### D2, panels and their primaries (each frozen before timing)

All magnitude primaries use the phase-11 rule (`notes/claude-steer-11.md:S1 D2`). The statistic is the difference
of the median of |ln(T/S) predicted - ln(T/S) observed| between two arms, over all first passes including unresolved
rows. It uses 10,000 paired body draws with percentile endpoints, and passes iff the 97.5th percentile < 0. A sign
primary passes iff the 2.5th percentile > 0. An interval spanning zero is inconclusive. It is neither a tie nor
noninferiority (review-12 R165). Every panel also reports, per arm:
- the contrast against zero;
- Spearman rho with its interval;
- the resolved fraction;
- sign hits and gain precision (including unresolved calls) against always-slower;
- breakdowns per class, per logic file and per GA.

Abstentions stay missing, and strata stay separate.

1. **SG, signs (seed 12001; eval12 E1 "Signs" with two changes).**
   - Population: fresh protected batch-1 static removals (natural GSU > 1 -> 1, GA3 and GA2; GA4 excluded) from
     the phase-11 interface.
   - **Change 1: two preregistered strata with equal quotas.** fp8 (scalar and vector scales, F8/B8 -> BF16) and
     non-fp8 (everything else), up to 1,000 removals each, file-first inside each stratum. If one side runs short,
     take all of it and do not top up the other side. Reason: phase 11's whole removal advantage came from fp8
     (L3+L4 +30 net, all other panels -13; `notes/claude-steer-11.md:S33`). An fp8-first draw would mostly
     re-test that panel dependence, not the pooled claim.
   - Up to 400 fresh additions form a separate stratum for the clip secondary. They are not in the primary.
   - Price: the P1 forecaster (Fp8 on fp8 GA3, Fp on other GA3, F0 on GA2), frozen before timing. Call a gain iff
     the frozen price is strictly negative; no threshold search.
   - **Primary (removals, pooled):** the paired difference in resolved sign hits, price minus always-slower, over
     all removal rows. That is (correct gain calls - gain calls on resolved slowdowns) / n.
     - It passes iff the 2.5th percentile > 0, the point precision (every gain call in the denominator, unresolved
       included, as in phase 11's 73/144) > .51, and the point recall (of resolved observed gains) > .16.
     - **Change 2:** "lower 95% bound" means the 2.5th percentile of the 10,000 paired draws.
   - Declared secondaries:
     - each stratum on its own;
     - precision on resolved calls only;
     - per class, file and GA;
     - on additions, the price clipped at zero against the unclipped price: paired median |log| difference, plus
       sign hits against always-slower. The clip is a hypothesis, not a law (review-12 R84).
2. **ST, GA2 storage (seed 12002).** Fresh GA2 1 -> 2 additions, batch 1, in two strata: swizzled packed A and mixed
   F8/Half.
   - Each stratum is its own claim: (F2+GA3) - F0, with zero alongside. If it passes, F2+GA3 is adopted in that
     storage regime. If not, F0 stays.
   - A stratum with fewer than 30 fresh bodies is declared descriptive before timing.
   - No adjustment across the two strata: they are different regimes and decisions, and one cannot offset the other.
3. **LK, R138 long-kernel GA3 additions (seed 12005; new).**
   - model12 freezes one cut on the frozen F0 S bill (predicted S time), derived from the instrument or structure.
     Candidate: the counter window behind attr11's clock acceptance. It must not come from any outcome.
   - eval12 draws fresh GA3 1 -> 2 additions above the cut, plus an equal-size draw below it.
   - **Primary (long stratum):** F2+GA3 minus the P1 GA3 price (Fp, or Fp8 on fp8). The below-cut contrast is a
     secondary; on exposed data it was expected to go the other way (R138: F2+GA3 lost on the complement in five of
     six panels).
   - If the primary passes, the GA3-additions price becomes a regime condition on the frozen predicted S. That is a
     graph edge condition, not a selector.
4. **K2, GA4 2x2 (seed 12003).**
   - Population: fresh zero-hint gfx942 Double SK3 parallel removals, kernel- and problem-disjoint from L15 and
     K5. At most 32 rows before D27 closure (32 distinct problems; review-13 R4).
   - Four arms from K4 F0 on identical S/T launches: F0, main-only (sparse-grid tile service for the unsplit T main
     term), helper-only (packet-accurate S helper, VW2 on even M > 2,048) and both. Zero is reported alongside.
   - **Primary:** both - helper-only. Also reported: every arm against F0 and zero, and the signed log residual.
   - The tree stratum is untested this phase unless fresh tree supply exists. It is never pooled.
   - Constants come only from specifications or independent microbenchmarks. They never come from T29 ratios or
     measured evaluation clocks.
5. **FB, GA2 post-path fabric (seed 12004).**
   - eval12's GA2 census splits the fresh GA2-addition supply once, before either draw. ST gets swizzled and
     mixed. FB gets the rest (the L7/L8 regimes plus other native storage), with regime strata reported.
   - **Primary:** (F2+GA3+fabric) - (F2+GA3), with F0 and zero as controls.
   - The edge comes from codex-fabric12 (D6).

### D3, commit-reveal (unchanged from phase 11, `notes/claude-steer-11.md:S1 D3` and D24)

* At timing, eval12 publishes the receipt and the SHA-256 of the canonical labels file, nothing else.
* Labels are released only when no peer forecast is open. A forecast is open from its panel's registration until
  its freeze is on origin.
* For pinned-arm panels (SG, ST, LK), the forecast is due within 45 minutes of registration. For K2 and FB, it is due
  within 45 minutes of the later of registration and the builder's freeze. So register K2 and FB close to their
  builders' freezes; an early registration would hold every other reveal.
* D24: freeze the next forecast while the current panel is being timed.
* **Builder input pin.** model12 and fabric12 read no phase-12 labels or scores before their own P3 freeze. Each
  freeze commit lists the inputs it read, and review-13 checks that no `graph/eval12/*-labels*` file is among them.

### D4, pool scheduling

* **Lanes from now.**
  - GPUs 0-3: builders' independent and exposed work (model12 P3a microbenchmarks; fabric12 P3b captures and
    probes).
  - GPUs 4-7: eval12's untimed gates.
  - A lane idle for 10 minutes may be used by any target's queued in-scope work (`ptpool run auto`, per-GPU lock).
* Chunks run for at most 10 minutes each, under the per-GPU lock. Before each chunk, check disk (start only with at
  least 4 GiB free).
* **Timed held-out suites** run on an otherwise idle pool. eval12 writes `~/pt-locks/pool/HOLD` on the pool host,
  waits for running chunks, times, then removes it. Builders check HOLD before each chunk.
* **Filler rule (P7).** Whoever owns the running pool work names the next queued chunk in their notes before the
  current one ends.
* **Optional eval12 filler (exposed, instrument only).** Re-time one revealed GA3 panel's pairs in a fresh window.
  - L9 (1,927) or L3 (2,000) is the candidate; the contract comes before dispatch.
  - Report median |delta ln(T/S)| and the signed median with intervals, as T36 did for L15.
  - No label or score changes.
  - It answers review-12 R159: T36 bounds drift only on L15.

### D5, deadlines (PST, December 18)

| Who | Item | By |
|---|---|---|
| model12 | P1 forecaster frozen (the interface SG/ST/LK need) | 07:15 |
| model12 | LK predicted-S cut frozen, with its derivation | 07:30 |
| model12 | P3a microbenchmark contract (independent kernels, lanes 0-3) | 07:00 |
| model12 | P1 regression replay exact plus masked smoke green | 08:00 |
| model12 | P3a arms frozen and pushed | 10:30 |
| model12 | P4 abstention decision and handoff refresh | 13:00 |
| eval12 | supply census: SG strata, GA2 by storage, LK above/below cut, K2 | 07:15 |
| eval12 | SG registered and gated | 07:45 |
| eval12 | SG timed; ST registered | 08:45 |
| eval12 | first reveal (SG, with ST if ready) | 09:30 |
| eval12 | LK timed | 10:30 |
| eval12 | K2 timed | within 1 h of the P3a freeze |
| eval12 | FB timed | within 1 h of the P3b freeze |
| fabric12 | P3b contract 07:15; exposed captures and microbenchmarks; edge frozen | 11:30 |
| burst12 | first Slurm receipts (gfx1201 counter viability, queue state for MI300X and MI355X) | 08:00 |
| me | phase-12 verdict and phase-13 proposal | 15:30 |
| all | DONE with finalize-history output | 16:00 |

### D6, P3b moves to a new builder, codex-fabric12

* **Why.** model12's M0 lists four tasks:
  - P1, a regression replay over 13 panels;
  - P3a, two Origami extensions whose constants need new microbenchmarks;
  - P3b, a counter-derived edge and its constant;
  - P4.

  In sequence that is roughly eight to ten builder hours. To be tested before 15:30, both P3 freezes must land by
  about 11:30. Run in sequence, they cannot.
* **The work is independent.** P3b shares no code path with P3a: GA2 post-path versus the GA4 main and helper. Its
  exposed evidence already exists (attr11 T19 and T21-T25), and its captures and microbenchmarks fill the idle pool.
* **Disk.** 100 GB free, enough for one more 6.5 GB worktree above the 50 GB floor.
* model12 hands over any P3b notes and keeps P1, R138's cut, P3a and P4.
* fabric12 follows the same rules:
  - builder, exposed material and independent microbenchmarks only;
  - no phase-12 labels before its freeze;
  - the edge is signed by measured counters, never by logical partial-stream bytes (R151);
  - its constant comes from a specification or an independent microbenchmark, never from a fit;
  - it freezes, then hands off to eval12.

### Contracts accepted (with the changes above)

* **model12 M0** (`1a9376c4227`): P1 and P3a as offered.
  - R138 is requested (D2.3).
  - P3b moves to fabric12 (D6).
  - P4: the proposed decision is accepted for phase 12. Stock A/B feasibility stays a coverage limit, and hint
    exclusions are reported apart from stock abstentions. A reviewed backend contract for A/B hints, validated on
    its own, becomes a phase-13 option. review-13 audits the closure.
* **eval12 E1** (`dd1310222d1`): accepted with D2's two SG changes, the new LK panel, the GA2 supply split between
  ST and FB, and D3's builder input pin.

## 2026-12-18 06:20 PST - S2: review-13 R1-R4 adopted; P1 and the LK cut frozen early; fabric12 launched [V, D]

* **review-13 R1-R4** reached my ORCHESTRATOR.md at 06:14-06:16 (relayed in parallel to eval12, model12 and burst12).
  All four are adopted. S0 and S1 were corrected in place:
  - **R3, my typed times.** The pool window now uses my ssh check (06:07:18) and the first and last sampler records
    (06:07:46, 06:12:03). The clock probes ran after 06:12:03 and before the 06:14:59 commit. The S1 heading is
    06:14, not the typed 06:25 (`c0abdd81c2a`).
  - **R4.**
    - K2 has at most 32 rows before closure, not "32-47".
    - LK: D27 gates run on every parent candidate before any S screening, with a frozen, price-blind draw order.
    - Defaults outside adoption are an explicit F0, never null and never zero.
  - **R1.**
    - SG's precision gate counts every gain call (the historical .507 = 73/144). Resolved-only (.566 = 73/129) is
      descriptive.
    - .51 and .16 are rounded targets, with the exact .507 and .16295 reported alongside.
    - A clipped zero is a non-gain call. So on additions the clip's sign hits equal always-slower's by construction,
      and the clip secondary is a magnitude test only.
  - **R2** (burst12's Slurm admission: PCI device + revision on every bus at admission and on every job, regardless
    of name) is burst12's to fix. `e2d0b7d3a33` is aimed at it, and review-13 verifies.
* **model12 P1 frozen at `671aebfb541` (06:18:26), an hour early [V, read].** `graph/pricing/mi300x.json`:
  - GA3: Fp8 on fp8, Fp otherwise;
  - `ga2_additions`: F2+GA3 only for `abi2g` (GradB BF16, gradient B; evidence L7) and `abi3f` (Single Float; L8);
  - `ga2_other`: F0.

  The adoption predicate binds ABI, release, matrix instruction, input/compute/output types, storage, direction,
  gradient, batch, architecture and cap (`tools/model12/pricing.py:default,bind`). Pinned for SG, ST and LK.
* **LK cut [V, read].** Long iff the total predicted S F0 bill (launch included) is >= 262,144 reference cycles at
  2,100 cycles/us (124.83 us).
  - Sources: the clock instrument floor `tools/ga3_10/clock_read.py:FLOOR` and the model rate
    `tools/ga3_10/frontier.py:CYCLES_PER_US`.
  - The cut is an instrument property, not an outcome. model12 states it is a duration proxy, not a prediction of
    counter acceptance.
  - `--screen-s` sends only S to the backend, so screening cannot see a T/S price. I accept it.
* **codex-fabric12 launched 06:17:28 [V].** Worktree `~/pt-worktrees/codex-fabric12`, Codex max, 24 rounds, spec
  `orchestration/specs/codex-fabric12.md` (`651d842d7eb`, pointer fix `2d50b2e7992`). Disk was 94 GB free before
  the launch and 87 GB after.
* **Relayed at 06:19** to the ORCHESTRATOR.md of all five targets: model12 (next P1 replay, P3a contract and pool lanes),
  eval12 (SG/ST/LK/K2/FB as amended), burst12 (order P6 -> D21 -> P5, R2 binding), review-13 (audit fabric12, my S1
  changes and the LK cut) and fabric12 (contract by 07:15).

## 2026-12-18 06:22 PST - S3: supply shapes the panels (eval12 E2); ST's original regime is exhausted; burst12 C2-C4 [V, D]

* **eval12 E2 [R, provisional CPU key counts, not D27 or registrations; tip `833580ee6db`].**
  - SG: X1 scalar fp8 has 35,516 GA2 and 95,146 GA3 fresh removal keys. X2g, X2i, X2v, X3f, X3s, X4m, X4e and X4p
    have none. So the non-fp8 stratum may be empty; eval12 is checking the remaining tables.
  - ST: 0 fresh GA2 additions remain on X3s (swizzled) and X4m (mixed F8/Half) after L9 and L13.
  - FB: X3f (native f32) has 2,184 bodies and 52,333 GA2 1 -> 2 keys.
  - LK: X1 has 13,842 GA3-addition bodies before matching.
  - History closure `f65fc30a5235` covers 51,799 UIDs, 25,798 symbols, 24,939 padded and 23,212 stripped bodies, and
    24,680 problems. These are exclusions, not coverage. review-13 R5 replays it independently.
* **D7, decisions sent to eval12.**
  - **SG.** If non-fp8 fresh removals are absent or fewer than 30, register an fp8-only panel (up to 1,000 X1
    removals, file-first, no backfill) and name the mixture. Non-fp8 removals are then recorded as untested (no
    fresh supply), and the claim is fp8-only (review-13 R8). The primary is unchanged.
  - **ST.** The <= 640 MiB swizzled and mixed GA2-addition regime is recorded as **exhausted**: untested in phase 12,
    not a tie.
    - One separate, prospectively declared regime "ST-F" is allowed. It uses F's physical address and space limits
      instead of L's 640 MiB cap, with full kernel and problem disjointness and the source-shape and native guards.
    - A storage stratum with 30 or more fresh bodies is its own claim, (F2+GA3) - F0, for the F-limit regime only.
      Below 30, it is descriptive.
    - It is never pooled with, or reported as a replication of, the original regime (R8).
  - **FB.**
    - Primary regime: X3f native f32 GA2 1 -> 2 additions, up to 1,024. This is the L8 regime, where F2+GA3 is
      adopted.
    - X1 scalar fp8 GA2 additions, up to 512, are a separate declared secondary claim, never pooled with X3f.
    - The rows are reserved now and registered near fabric12's freeze.
  - **Cross-panel.** Every phase-12 draw is checked against all earlier phase-12 draws on UID, symbol, body and
    problem, as well as against the history closure (R8).
* **review-13 R5-R8 [V, read at `4fea2829c27`].**
  - R5: the history closure is independently matched. Tree has 24 keys and 18 problems.
  - R6: burst12's mandatory PCI guard is repaired: 27 tests, and job 68907463 matched 1002:7550:c0 on both devices.
    Its exit 3 (missing aqlprofile library) is not a counter pass.
  - R7: my time corrections, and the LK cut traced to 124.830476 us.
  - R8: equal caps are not equal strata. The primary is locked as +1/-1/0 over all removals, and storage-specific
    claims are never pooled.
* **burst12 [V, read at `f728d55287e`].**
  - C2: the new gfx1201 node is distinct from B8 and B23: HIP 0 = SMI 1, 1002:7550:c0, 64 CU, 304 W. The profiler
    needs a private aqlprofile unpack, and the stage job 68907473 matched every B24 kit digest.
  - C3 (counter viability on the four exposed W-pilot bodies, five event pairs, nonzero fraction per event, no
    attribution) and C4 (one D25c qualification trial, deadline 10:30) are ACKed.

## 2026-12-18 06:24 PST - S4: eval12 E3 supply census accepted; SG is fp8-only; ST-F swizzled has 52 bodies [V, D]

* **E3 [R, structural counts before D27; tip `833580ee6db`].**
  - SG: only X1 (scalar fp8) has fresh removals: 130,662 keys, 2,120 GA2 and 3,734 GA3 bodies. **Zero non-fp8.**
    So SG tests the sign claim on scalar fp8 only. Non-fp8 removals are untested this phase (no fresh supply).
  - ST-F (cap lifted only): 74 packed-A keys on 52 bodies (an own claim), plus 4 mixed F8/Half candidates on one
    problem (descriptive at most).
  - FB: X3f only (native f32), up to 1,024, with no X1 secondary.
  - K2: 47 keys and 47 bodies, but 32 problems, so one row per problem gives 32 parallel rows. Tree has 24 keys and
    18 problems.
  - LK: 2,000 X1 GA3 1 -> 2 parent bodies; D27 runs on every parent before `--screen-s`; equal-size long and short
    strata are taken in parent draw order.
* **D8 [D].**
  - E3 is accepted as written, with ST-F's swizzled stratum as a decision for the F-limit regime only and mixed
    F8/Half as descriptive.
  - K2-tree is an optional, separately declared secondary (main-only - F0, never pooled), only if model12's frozen
    arms price tree with no new physics.
  - The partition rules are accepted: K2 and ST problems reserved; X3f protected for FB; SG and LK additions split by
    independent UID-component and problem-hash agreement; SG removals first.
* **What this means for the verdict [H].** Phase 12's sign test and the long-kernel test are both scalar-fp8
  questions. Phase 11's removal advantage was fp8-concentrated (S33), so SG is a prospective replication of that
  concentration, not a library-wide sign test. The library-wide removal-sign question stays open for lack of fresh
  non-fp8 supply under the current interface.

## 2026-12-18 06:25 PST - S5: fabric12 F0 accepted with four conditions [D, V]

* **fabric12 F0 [V, read at `d1c3762add5`].**
  - Sign premise: on the exposed T19 GA2 1 -> 2 bodies (L7A 384, L8A 1,567, L9A 105), Q = W(T main) - W(S main) +
    R(T post) + W(T post) per million padded ops. It must be positive, and it must rank-associate positively with the
    observed-minus-F2+GA3 log residual.
  - Edge: one joint output-service floor, T' = T_F2+GA3 + max(0, launch + rate x Qhat - paid). Here paid = E_T + I_T
    + H_T - E_S is what F2+GA3 already bills for output service, and Qhat = 2 ceil(4MN/64) + 2 ceil(4MN/128) is a
    coalesced request proxy.
  - The rate comes from an independent synthetic FP32 two-plane read/add/store microbenchmark at 2^24 elements on
    pool lanes 0-3. The launch constant is Origami's 3,520-cycle post overhead.
  - Freeze target 11:30.
* **Accepted, with four conditions:**
  1. If either L8 lower bound is not > 0, no edge is frozen. The panel and statistic may not be changed to find a
     premise.
  2. A preregistered width rule: if the synthetic's measured requests disagree with Qhat, the bytes per request
     measured on the synthetic replace 64/128 B.
  3. The exposed replay is descriptive only, with the binding fraction and median gap reported and no change after.
  4. Pool etiquette as D4.
* **Why I accept a floor [H].** A floor is a structural service bound: the post path cannot finish faster than its
  traffic at the measured rate. Where the existing bill already covers it, the edge is inactive, so it cannot move
  prices the evidence does not touch. The risk is that it rarely binds, and then FB is inconclusive. That is an
  acceptable, honest outcome.

## 2026-12-18 06:26 PST - S6: model12 M3 (K2 calibration) accepted; pool lanes split; K2-tree dropped [D, V]

* **M3 [V, read at `0c15cfccc80`].** The two replacements, written into K4 F0 on the same S/T launches:
  1. **Unsplit T loop:** Q' = weight_tile_total x iters x max(v t_mfma, b t_stage, L_lds_read). Here v is the number
     of FP64 MFMA instructions per wave per K step and b = 8 (MT0 + MT1) DU panel bytes per workgroup. This is a
     per-iteration overlap floor in the sparse, single-round PGR2 domain.
  2. **S conversion:** P' is the measured 256-thread FP64 read/reduce/write at the serialized groups, VW and parts.
     It replaces the native post including its launch.

  Rates come only from the raw medians of three fixed HIP primitives on pool lanes 0-1:
  - an FP64 MFMA chain at grids 1/8/32/76;
  - LDS staging with barriers;
  - an FP64 plane reduction at 4/16/76 planes over seven grids.

  Interpolation is bilinear, with no extrapolation. K4's parallel domain (4-76 parts, 1-4,096 groups) lies inside the
  measured grid. The pre-stated timing references (x4 for the loop-work edit; +240% and +1,440% for the plane edits)
  are falsifiable checks, not gates. The primary is unchanged.
* **Correction to S1 [V].** The VW2 helper condition is M x N x batch > 2,048 elements with M even, not "even M >
  2,048" (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:4536-4562,4580-4584`; model12 M3).
* **D9, pool lanes [D].** model12 0-1 (K2 probes), fabric12 2-3 (output-floor synthetic), eval12 4-7 (gates). Timed
  suites still take the whole pool under eval12's HOLD.
* **K2-tree is dropped [D].** M3's correction does not extend onto tree, so there are no tree rows this phase. The
  18-problem tree supply stays untested.

## 2026-12-18 06:28 PST - S7: SG replay tool reproduces S33 exactly; what SG's gates imply before registration and timing [V, H]

(Corrected per review-13 R13: this was logged after eval12's 06:25:33 reservation `158bfb7748c` had bound SG's ordered IDs,
so it precedes registration, pricing and timing, not the draw. No label existed.)

* **Tool [V].** `tools/steer12/sign_replay.py` is steering's independent replay of SG's primary, all-call precision,
  recall and the additions clip secondary. Run on phase-11 `graph/eval11/{l3,l4,l5,l6,l8,l9,l11,l14}-{labels.jsonl,release.json}`
  with Fp on GA3 and F0 on GA2, it reproduces S33 exactly:
  - 144 removal gain calls: 73 wins, 56 losses and 15 unresolved;
  - 448 resolved removal gains;
  - fp8 (L3+L4) 52 / 22 / 11, net +30.
* **Expectation logged before SG is registered, priced or timed [H].** On the same scalar-fp8 class, L3+L4's 2,000 removals gave:
  - all-call precision 52/85 = .612;
  - recall 52/345 = .151;
  - mean contribution +30/2,000 = +.015.

  If fresh SG rows behaved like L3+L4 under Fp = F0:
  - the hit-difference interval would pass narrowly (about +.015 +/- .012 at n = 1,000);
  - precision would pass;
  - the recall gate (> .16) would fail.

  SG prices fp8 GA3 with Fp8, not Fp = F0, so its calls can differ. This is not a reason to change the frozen gates.
  It means a recall failure is the likely outcome even if the fp8 advantage replicates. The verdict will report the
  three components separately.

## 2026-12-18 06:29 PST - S8: first P6 result (gfx1201 counters mostly silent); D21 partition rule; review-13 R9-R12 [M, D, V]

* **P6 counter viability, a measured result [R, burst12 C6 at `9afc50b67b9`; review-13 R10 verified the receipts and
  chronology].**
  - Setup: a new native-Linux gfx1201 node (distinct from B8 and B23; 1002:7550:c0, 64 CU, 304 W), the four exposed
    W-pilot bodies, five event pairs and 760 GEMMs per process, all joined to HIP launches.
  - SQ_WAVES (exact geometry, 760/760) and SQ_BUSY_CYCLES are live.
  - SQ_INSTS_VALU, SQ_INSTS_WAVE32_VALU, GL2C_EA_RDREQ/WRREQ, GL2C_HIT/MISS and TCP_REQ/REQ_MISS read zero on 760/760.
  - So on this SDK and node no tested event separates setup work from locality. **W's setup edge stays on static
    decode**, with no counter attribution. This repeats phase 11's B45-B47 silence on a second node.
  - Next on that node: one D25c qualification trial (C4/C7), then the W replication.
* **D10, D21 partition rule (fixed before any outcome) [D].**
  1. Submit the first unpinned D21 inventory on the default MI300X partition.
  2. If it is still unallocated 45 minutes after submission, burst12 cancels only its own pending job and submits
     once on the other allowed MI300X partition. That run must use the identical runtime, the D21b per-bus PCI guard
     and the same bytes.
  3. Only one D21 run is scored.

  The cutoffs are 12:00 for the first allocation, 14:45 for pending jobs and 15:00 for measurement. At 06:25 no
  default MI300X node and no MI355X node was idle (scheduler snapshot; not hardware).
* **review-13 R9-R12 [V, read at `d3ee410f6b0`].**
  - R9: all 5,021 reservations are disjoint against the prior ledger and each other (89 files, not coverage). 21 tree
    keys on 15 problems remain unused.
  - R10: the burst12 receipts and freeze chronology hold.
  - R11: fabric12 must preregister the width-rule threshold, the read/write denominators, cancellation of final
    writes and the refusal rule before the synthetic run. Also, **a measured synthetic rate is not a physical lower
    bound on a different kernel**, so the output floor is a hypothesis. I accept this correction to my S5 wording.
  - R12: M3 isolates the two launch bills; freeze checks apply.

## 2026-12-18 06:30 PST - S9: fabric12 premise holds on L8; gfx1201 node qualifies; W replication and WGM 2/4 transfer ACKed [M, V, D]

* **fabric12 F1 premise [R, exposed; tip `7ece29dd770`].**
  - L8 (1,510 of 1,567 R-valid): median Q per million padded ops 80.51 [52.29, 88.42], Spearman against the signed
    F2+GA3 residual .308 [.257, .359]. Both lower bounds are above zero, so S5's condition 1 passes and the edge
    proceeds.
  - L7: 100.79, rho .481. L9: 23.18, rho .254; neither L9 type resolves alone.
  - Every accepted R body increases its outside-main-read requests: 1,982 of 1,982.
  - On L8, main writes alone order the residual about as strongly as Q (.313 against .308, point). The width rule
    was fixed before calibration: effective widths come only from the 2^24 synthetic, and nonpositive controls fail
    closed.
* **P6 node qualified [R, burst12 C11; commitment `7ebcdb296f6` before reading].**
  - The four U/N controls: median |log| .001953 / .002074, block SD .015217 / .006985, paired gap .003342, signed gap
    .000447, with no G/N or J/B veto. Clocks are not locked: SCLK 8-2,687 MHz in 57 sysfs samples.
* **D11 [D].**
  - C9 is ACKed: W's dual primary replicated on this second node with the same 96 kernels and W3c. This is machine
    replication, not fresh-kernel evidence. Stop by 13:00.
  - C10 is ACKed: WGM 2 -> 1 and 4 -> 1 on up to 48 fresh incumbents (fewer than 32 is descriptive), forecasts from
    the unchanged W1 backend frozen before timing. Joint transfer needs all four upper bounds below zero.

## 2026-12-18 06:31 PST - S10: P1 done (13,595 rows exact); the pool has no afternoon work, so P2b is offered to model12 [V, D]

* **P1 [V, read; model12 M4 at `dbfe4977114`].**
  - `tools/model12/cpu.sh replay --write` reproduces all 13,595 phase-11 release rows without tolerance: A and
    L3-L9, L11, L13, L14 static (13,014), plus the L15, GF and W controls. L12 contributes zero rows.
  - Smoke: 44 suites, 1,557 tests, 117 s, masked.
  - New default counts on 12,998 in-scope static pairs: 5,483 Fp8, 2,405 Fp, 3,159 F0 and 1,951 F2+GA3 (L7 384, L8
    1,567).
  - Disclosure: 4,078 rows (L3 1,000, L5 1,486, L9 1,592) now default to Fp8, and no historical Fp8 vector exists for
    them. Adoption rests on L4's pass (S50 row 2), not on those panels.
* **Pool outlook [D].** After this morning's tranches (model12 K2 probes on lanes 0-1, fabric12's two synthetic
  chunks on 2-3, eval12's gates on 4-7) no builder has queued GPU work. The afternoon would hold only short timed
  suites. That would miss the < 30% idle target and leave in-scope work on the table.
* **D12, P2b offered to model12 [D].** This is attr11's rank-2 hypothesis "ga3-remove-work" (`graph/attr11/hypotheses.json`;
  `notes/codex-attr11.md:T7,T8`). On L4, 44 of 44 matching wins saved busy cycles without better service.
  - One frozen arm, Fp8+W, for scalar-fp8 GA3 removals. It replaces only the split-dependent in-main work term
    (per-split work and terminal reduction waves from the serialized launch and instruction schedule). Its service
    rates come from independent microbenchmarks.
  - It is tested on a fresh, disjoint SG2 panel: Fp8+W sign hits minus always-slower, 2.5th percentile > 0, with
    Fp8+W against Fp8 as secondaries.
  - Freeze by 11:30 or decline; P3a's freeze comes first.
  - Why: S50's central limit is that the graph prices forced edits but cannot call gains. P2 tests the existing price
    on fresh rows. P2b is the one mechanism-based sign edge with exposed support, and its microbenchmarks and exposed
    counter passes fill the pool.
* **R13 [V].** S7's expectation was logged after eval12's 06:25:33 reservation had bound SG's ordered IDs: before
  registration, pricing and timing, not before the draw. Corrected in place.

## 2026-12-18 06:32 PST - S11: SG registered; my disjointness check is clean; first pool work [V, M]

* **SG registered [V, read; eval12 E5/E6, plan in `367a947baa5`].**
  - Rows: 567 GA3 and 433 GA2 scalar-fp8 removals plus 200 GA2 and 200 GA3 additions, 1,400 incumbents in 79 files.
  - Launches: 3,433, including 141 predetermined repeats.
  - The registration says: scalar fp8 only, no sign-transfer claim beyond it, non-fp8 removals untested.
  - The forecast opened at the push and is due within 45 minutes, after full admission.
* **My check [V].** `tools/steer11/disjoint_check.py origin/pt/codex-eval12 polymorphic-tensile/graph/eval12/sg-plan.json`
  covered 1,400 rows and 7,000 tokens, against the base and the added lines of all five targets. It took 7 s.
  - id, body and symbol: 0 hits.
  - UID: 35 hits, all in `graph/eval10/l-census.json`'s per-cell size-class examples. These are census witnesses,
    as in phase-11 S5, and were never timed.
  - problem: 2 hits on `gfx942|64|4096|8192|1`, in `graph/codex-tcov11/mixed-{serialized,dense}.json` supply listings
    for an X4m body. The key is in no eval10/eval11 plan or label.
  - Neither is an exposure.
* **Pool [M].** First sampled use at 06:31:23: KFD owners on GPUs 4-7 (eval12's SG blind gate) and low use on 0-3.
  Sampled inactivity from 06:07:46 to 06:32:25 was 95.76%.

## 2026-12-18 06:33 PST - S12: ST-F registered and clean; K2 probes sealed; P2b accepted by model12 [V, D]

* **ST-F [V, read at `87211e2be74`, E7].**
  - 52 packed-A cases in two files: (F2+GA3) - F0, seed 12002, for the F-limit regime only.
  - 1 mixed F8/Half case, descriptive.
  - 159 S/T launches; the two masked packers produce byte-identical output. The in-cap regime stays untested.
  - My check on `graph/eval12/st-plan.json`: 0 hits on id, body, symbol and problem. There are 2 UID hits, only in
    the `graph/eval10/l-census.json` size-class examples.
* **K2 probes sealed before measurement [V, read at `fd4f91f07e1`, M5].**
  - The ISA was checked: 16 FP64 MFMAs in four chains, eight global 16 B loads, LDS stage with two barriers, and
    dwordx2/x4 plane reductions with no spills.
  - 22 tests include negative-slope, incomplete-coverage and corrupted-interval cases.
  - Predictions: `graph/edits/codex-model12-probe.json`.
* **P2b accepted [D].** model12 builds one Fp8+W arm, or declines by 11:30, after the K2 seal. It reads no SG labels.
  Its exposed support is L3/L4 and attr11 T7/T8. The synthetic service microbenchmarks get their own design, ACK and
  freeze. eval12 reserves SG2 now and registers it only after the freeze.

## 2026-12-18 06:35 PST - S13: SG and ST-F admitted; SG2 supply reserved; first K2 capture quarantined on a clock check [V, D]

* **Admission [V, read at `b919467d841`, E8/E9].** SG passed 1,400/1,400 pairs (130 batches, four clean exits). ST-F passed
  53/53. Both had S and T four-pattern checks and no timed slots. Both gates report gfx942, 304 CU and 750 W on all
  eight GPUs. Clocks were sampled, not fixed. Next: the SG and ST-F forecast freezes, then timing under HOLD.
* **SG2 supply [V, read].** After all 5,021 E4 reservations, alias closure and problem exclusion, 24,155 X1 GA3
  removal leads remain on 2,441 bodies.
  - 1,000 rows are reserved in 36 files.
  - Split counts 2/4/8: 405/365/230. D bytes 2/4: 556/444.
  - 182 strata on (natural GSU, MT0 x MT1, D bytes), seed 9421206, with no prices or calls used.
  - Ordered-ID digest `0dda644f70fe…`.
  - The rows are not registered, gated, priced or timed until Fp8+W freezes.
* **K2 capture 1 quarantined [V, read at `bec9cfe8a5e`, M6].** The probes ran after the seal (`fd4f91f07e1`, ptq check-frozen,
  ancestry and reflog agree), and both workers exited zero in 7.86 s.
  - A redundant wall-clock check refused the ledger before any rate was read: pool 14:32:31 UTC against Git 14:32:45
    UTC.
  - The pool clock trails the workstation by 52.56-52.78 s, consistent with my 53.3 s in S0. So the check compared
    clocks, not order.
* **D13 [D].**
  - One administrative repeat on identical frozen files is ACKed, started at least 60 s after the push. The first
    ledger stays sealed and unread, and any failure of the repeat aborts.
  - New rule for every frozen pool run this phase: start at least 60 s after the freeze push, so pool-time checks
    pass with no timestamp adjustment. Sent to model12, eval12 and fabric12.

## 2026-12-18 06:37 PST - S14: P5 has a gfx950 node (runtime re-pinned before measurement); D21 pending [V, D]

* **P5 [V, read at `806ae593a58`, C12-C14].**
  - The first MI355X inventory (40618) was refused: the node reports ROCm 7.2.2 / HIP 70253211, not P5a's 7.2.0 /
    70226015. There was no payload.
  - The next inventory (40619) is clean on the same node and a different bus: 1002:75a3:00, 256 CU, SPX/NPS1, 1,400
    W, ROCm 7.2.2 / HIP 70253211.
  - burst12 binds P5 to that exact runtime, node and bus. A wrong bus stops before payload.
* **D14 [D].** I accept the re-pin with a disclosure requirement:
  - it is a prospective runtime re-pin made before any measurement, recorded in the notes and the graph record;
  - it applies uniformly to the exposed profiles and every later P5 job, with no mixing of runtimes or nodes.

  The forecast (F0, Origami on the CPU) does not depend on the runtime, and every comparison is within node. Next:
  - C13, exposed clock and launch profiles (no tariff), then C14, masked compile-only builds of the P6.2 source
    frame;
  - a separate draw contract.
* **D21 [V].** The first unpinned request (68907533) has been pending since 06:29:34. The D10 fallback cutoff is
  07:14:33.

## 2026-12-18 06:39 PST - S15: SG forecast frozen (28 gain calls bound recall); K2 service calibration measured [V, M, H]

* **SG forecast [V, read at `2da9672b3a6`, E10; first seen on origin 06:38:41].**
  - `graph/eval12/sg-release.json` `813aacce0a38…` and `sg-prices.json` `65d08329822b…` were produced by unchanged
    `tools/model12/cpu.sh pricing` at the P1 pin `671aebfb541`.
  - Chronology: registration 06:29:41, gate 06:34:42, freeze 06:38:31.
  - The P1 price calls **28 of 1,000 removals** gains (22/567 GA3, 6/433 GA2). Clipping changes 5 of 400 addition
    calls, all GA2.
* **What the frozen calls imply before timing [H, arithmetic only].**
  - With 28 calls, recall > .16 is impossible if there are 175 or more resolved removal gains. L3+L4's rate was 345
    per 2,000, which suggests about 170 here.
  - The largest possible primary mean is +.028.
  - So SG's conjunctive gate will very likely fail on recall, and the paired hit difference is close to its floor.
  - For comparison, Fp = F0 called 85 of 2,000 on L3+L4 (4.25%). The adopted Fp8 calls 2.8%, so the fp8 clock moves
    prices toward "slower" on these removals.
  - This was fixed before timing and changes nothing. It sharpens the question P2b asks: does a work term identify
    the gains this price misses?
* **K2 service calibration [M, R; model12 M7 at `5da3cdde231`, independent synthetic primitives only].**
  - The administrative repeat ran 115 s after the push (D13). The first capture stays quarantined, hash
    `8abf3c63be6f…`.
  - 21,600 hot intervals on lanes 0-1, 750 W.
  - FP64 MFMA: 31.99-32.12 cycles per instruction per wave over 12 knots.
  - Staging: 0.089-0.565 cycles per byte per workgroup.
  - FP64 plane reduction dispatch: 11,366-863,255 cycles over 42 knots.
  - Within-lane MAD is at most 1%, lane differences at most 3.6%, and one matrix cell had a nonpositive minimum
    paired slope.
  - Against the pre-stated references, the loop edit gave +232% (MFMA) and +289% (stage), steady limit +300%; the
    helper gave +24% and +249% for 4 -> 16 and 4 -> 76 planes, streaming limits +240% and +1,440%. Short-launch
    fixed costs dominate the helper at small sizes.
  - The rates feed the K2 arms; the model freeze is next.

## 2026-12-18 06:42 PST - S16: P3a K2 model frozen at 06:41, four hours early; SG timing under HOLD [V]

* **K2 freeze [V, read at `886c79fd3cc`, M8; commit `886c79fd3cc` 06:41:12].**
  - Methods: `F0, main-only, helper-only, both, zero`. Command: `tools/model12/cpu.sh ga4 PLAN PACKETS --power-cap-w
    750 --cus 304`.
  - Each endpoint gets an exact K4 reprice and a one-timestep decomposition check before the intervention.
  - The measured synthetic launch replaces the whole native conversion residual, so no second 3,520-cycle launch is
    added. S main's proxy, T's prologue/epilogue/LSU and the native 9,900 are kept once.
  - Inputs listed: K4 rows and F0 bills `359f4dadf66`, K6 supply `4281dd15b2b`, native product `aae621c0749`,
    independent service `5da3cdde231`, and L15's plan, packets, jobs and gate for CPU invariants only. No phase-12
    labels, T29 ratios or evaluation clocks.
  - Domain: of 709 zero-hint parallel K4 rows, 60 are VW1 and 649 VW2. Not fresh supply.
  - 32 tests.
* **SG timing [M].** eval12's HOLD is on the pool from 14:39:02 pool time (06:39:55 workstation), 84 s after the
  06:38:31 freeze and 74 s after my 06:38:41 origin witness. All eight GPUs were busy in the 06:41:03 sample.
  eval12 froze ST-F's forecast during SG's timing (`81a386f23a4`, 06:40:39), as D24 requires.
* Next: K2 registration (32 rows) is now unblocked. Reveals wait until SG, ST-F and any registered K2 or LK forecast
  are all sealed.

## 2026-12-18 07:01 PST - S17: first results by 06:55: SG, ST-F and K2 all fail their primaries; my replays are exact; P2b ACKed (D15), aborted on a guard, one repair offered (D16); the adopted cells hit their coverage ceiling [M, V, D]

* **Chronology [V, M].** Every forecast was on origin before its timing, and D13 (>= 60 s) held. Pool starts are
  converted with offsets of 52.56-53.3 s.
  - SG: `2da9672b3a6` pushed 06:38:41. Started 14:39:06.39 pool, so 78.0-78.7 s after the push (review-13:
    79.42-79.61).
  - ST-F: `81a386f23a4` pushed 06:40:43. Started 14:41:26.62 pool, 96.2-96.9 s after (review-13: 97.40-97.59).
  - K2: `b44708dd779` pushed 06:46:49. Started 14:47:24.22 pool, 87.8-88.5 s after.
  - Label digests before disclosure: SG `b872a75c…` (`e5b70d78179`), ST-F `4d135d59…` (`76131614bd4`), K2
    `5c6ccae1…` (`d3f833e1a3d`).
  - Reveals under D3: SG/ST-F at `c6e4dcc0e24`, after K2's forecast; K2 at `11be2cb65c5`, after LK's forecast
    `592b088e51b`.
* **SG, the P2 sign primary [M; my replay matches eval12 E17 exactly].**
  `tools/steer12/sign_replay.py graph/eval12/sg-labels.jsonl graph/eval12/sg-release.json --ga3 P1 --ga2 P1`,
  seed 12001.
  - 1,000 removals: 958 resolved, 123 resolved gains. P1 calls 28 gains: 13 wins, 12 losses, 3 unresolved.
  - Primary +.001 [-.009, +.011]. All-call precision .4643 (13/28; phase 11 .507 = 73/144). Recall .1057
    (13/123; phase 11 .16295 = 73/448). All three gates fail, and both rates are below phase 11.
  - By GA: GA2 made 6 calls and won all 6 (90 resolved gains). GA3 made 22 calls: 7 wins, 12 losses, 3 unresolved
    (33 resolved gains).
  - Additions >= 0 clip: 400 additions, 399 resolved, none faster; the clip changes 5 rows. Result -.000377
    [-.003286, 0]. The upper endpoint is 0, so it is inconclusive and nothing is adopted.
  - Descriptive [R, eval12]: median |log error| P1 .161, F0 .196, zero .295; P1 Spearman .771.
* **ST-F [M; replay exact].** `tools/steer10/score_replay.py`, plan order, seed 12002, 52 packed-A rows.
  - F2+GA3 .06356, F0 .06310, zero .11539. Difference +.00046 [-.01056, +.01746]: fail, so F0 stays.
  - 47 rows resolved by the label flag (48 by floor alone), none faster. The one mixed row is descriptive.
* **K2, P3a [M; replay exact].** Seed 12003. All 32 rows resolved slower; median +276.81%.
  - Both minus helper-only: +.28209 [+.15034, +.42778]. The frozen main-loop correction makes the error worse.
  - Median errors: helper-only .5447, F0 .7082, both .8268, main-only 1.0638, zero 1.3264. Every arm overpredicts
    the slowdown (review-13 R34: 32/32 for both).
  - Helper-only minus F0, -.1635 [-.3103, -.0753], is descriptive and was not preregistered. It is a phase-13 lead,
    not an adoption. The scope stays parallel, zero-hint Double SK3.
* **Reading [D, H].**
  - Phase 11's S50 limit replicates on fresh scalar-fp8 removals: P1 ranks and sizes forced edits (it beats F0 and
    zero on magnitude) but does not call gains. GA3 removal calls are the weak cell (7 wins of 22).
  - ST-F gives no support for F2+GA3 above the L cap.
  - P3a rejects the Q' main-loop correction.
  - Phase 12 has no positive held-out claim so far. LK and FB are timed or about to be.
* **LK and FB [V].**
  - LK `006887bff4a`: 2,000 parents, all admitted (`lk-gate` `a8a21da30db5…`). The S-only partition
    (`05a8cbc1779`) was on origin before any T bill: 99 long and 1,901 short at the 262,144-cycle cut. The draw
    is 99 + 99.
  - LK forecast `592b088e51b`; the label digest is at `4b226b53ad4`. The reveal waits for FB's forecast.
  - FB `e1468777798`: 1,024 native f32 X3f GA2 1 -> 2 pairs plus 103 repeats in 3 files, registered at fabric12's
    freeze `7b48310691b` (06:53:39). Primary (F2+GA3+fabric) - (F2+GA3) on all 1,024 rows, seed 12004.
  - fabric12's freeze manifest lists phase-11 L7/L8/L9 labels and scores only, no `graph/eval12` file.
    review-13 reproduces the freeze `82504e86cf1a` (R31) and verified fabric12 DONE (R35).
* **Disjointness [V, my checks].** All three panels are kernel-disjoint; the only overlaps are witnesses and supply
  listings.
  - LK: UID hits only in `graph/eval10/l-census.json` (size-class witnesses), two exact problem strings in the
    `graph/sk11/l15-supply.json` listing, and no id, body or symbol hit anywhere.
  - FB: 7 l-census UID hits only.
  - K2: id, body, symbol and problem hits only in the l15 supply listing. The 4 code-object files are shared with
    L15's plan. None of the 32 kernels is in `graph/eval11/l15-plan.json` or `graph/sk11/held-l15.json`.
* **D15, P2b design ACK [D].** This covers M9 `750a75ea215`, pushed before the SG reveal at 06:48:29, and M10
  `d9ddb4d53c7`. M10 is source-forced: `GSU.py:1173-1188` builds the synchronizer offset as WaveId*WgNum + WgId,
  one ticket per tile and wave, which I checked. Conditions:
  - The design is frozen.
  - The builder pin now also covers reveal summaries (eval12 E17+, steering S17+, review-13 R27+).
  - SG2's primary uses SG's three-part D2 gate: 2.5th percentile > 0, all-call precision > .51 and recall > .16.
  - Rows outside the measured domain are no-calls in the all-removal denominator, never a fallback.
  - The probe runs on lanes 0-1, at least 60 s after its freeze, and yields to HOLD.
* **M12 abort and D16 [V, D].**
  - Abort: model12's tranche `work1` (from `b9509e61db5`, pushed more than 60 s before) failed "REJECT span or
    poll guard" at lane 0, g=4, width 256, D=1, visit 5, after 27 of 36 captures. model12 aborted before
    estimation and declined (M12 `9e6707c833d`): no rates, no backfill, firewall kept.
  - D16: one instrument repair is allowed, at model12's option. It needs a source-only diagnosis (no timing values
    from the refused tranche), an instrument-only fix confirmed by review-13 with the failing guard serialized, and
    an unchanged estimator and design.
  - The repair is one fresh, full tranche at least 60 s after its push. Any guard failure makes the decline final.
  - Deadlines: tranche by 10:30, price freeze by 11:30. Otherwise SG2's reservation carries to phase 13.
  - Why: the refusal precedes any rate. This is the same pattern as the M6 capture repeat and burst12's C23 input
    fix, and P2b is the phase's last sign test.
* **Coverage [M].**
  - Phase-12 timed held-out MI300X incumbents disclosed (SG + ST-F + K2): 1,485 in 86 files, 0 new
    (`tools/steer12/metrics.sh`). Cumulative files stay at 143/859; eval12 E25 gives a union of 19,149 first passes.
  - The 859-file denominator: GridBased 419, FreeSize 195, Equality 129, StreamK 100, Experimental 16.
  - Covered: 127 GridBased and 16 Equality. No FreeSize, StreamK or Experimental file has ever been covered.
  - I joined eval12's base and x1-x4 censuses with `graph/eval12/mi300x-coverage.json`. 97 files have fresh leads,
    and only 1 of those is uncovered (an Equality fp8 file, x4e).
  - So the adopted P1 cells have reached their coverage ceiling: new files need new edit or kernel families. This is
    phase-13 input. I asked eval12 for a per-file first-failing-reason census (CPU only, by 13:00).
* **Pool [M].** Sampled inactivity was 82.83% from 06:07:46 to 06:59:26 (49 samples), and 68.39% from the first
  sample with work (06:31:22). These are 60 s samples, not bounds, and they miss short suites; ST-F's 15 s window
  got no sample (review-13 R29).
  - Timed suites are short: SG 122.7 s, ST-F 15.1 s, K2 15.6 s.
  - Fillers: eval12's DR instrument re-time of phase-11 L3 (E21) is ACKed after FB. A repaired P2b tranche would
    use lanes 0-1. With fabric12 DONE, lanes 2-3 are free.
* **burst12 [V].**
  - The P5 gfx950 exposed profile is diagnostic only (C18): no fitted rates and no launch charge.
  - W replication is sealed (`697c737a…`, C20). It is revealed with V under D3 once V's forecast is on origin.
  - C23 (input fix after a pre-BIND refusal; nothing measured) and C24 (CPU pack) are ACKed.
  - D21 decides its fallback at 07:14:33.
* **review-13 R25-R35** have been read and acknowledged; none changes a decision.

## 2026-12-18 07:23 PST - S18: owner escalation (07:03): four new sessions, D17-D19, idle watchdog; LK and FB pass; P2b final decline [V, M, D]

* **Owner directive [V, my ORCHESTRATOR.md, 07:03 and 07:05 PST].** The owner called 143/859 files and the idle pool
  unacceptable. The directive has three parts:
  - spawn 2-3 Codex MI300X coverage sweep workers, keep all 8 pool GPUs fed (target idle < 15%, busy > 60%), fan out
    Slurm array jobs on the allowed MI300X clusters, and reach 400+/859 today;
  - spawn one high-effort Codex harness worker (deny rules, Stop hook, verify skill, REVIEW.md, slimmer CLAUDE.md and
    specs);
  - add a pool-idle watchdog that wakes steering.
* **Launched [V]** with `orchestration/launch.sh`. Specs are at `15bf1fccd09`. Disk free went 85 -> 78 -> 72 -> 65
  -> 58 GB; the floor is 50 GB.
  - `codex-sweep12p` (high): pool coverage evaluator, file hashes 0-7, seeds 12100+.
  - `codex-sweep12s` (high): Slurm MI300X coverage evaluator, file hashes 8-f, seeds 12200+, a primary per node.
  - `codex-cov12` (max): coverage builder for the uncovered classes. It does the T0 residual census, and only binds:
    no new prices.
  - `codex-harness12` (high): harness only. Its tracked files stay under `polymorphic-tensile/`, it puts no host names
    in tracked files, and deny patterns are read from an untracked file.
  - The sweeps run frozen forecasters only: P1 `671aebfb541` through eval12's route, plus cov12's frozen bindings. Each
    batch's primary is P1 minus zero, magnitude, paired draws, frozen at registration.
* **D17 [D].** A panel whose forecast is the mechanical output of frozen code reveals after its own label commitment.
  It neither waits for nor blocks other forecasts. Builders with open forecasts still never read labels. eval12's
  pinned-arm panels keep D3.
* **D18 [D], from review-13 R43-R45.**
  - The file partition is a work split, not exclusivity. Exclusivity is decided by UID, symbol, padded and unpadded
    body, and problem across file aliases.
  - Every registration holds the shared workstation lock `~/pt-locks/sweep12-register.lock` through fetch, closure,
    commit and push. Exclusions include the quarantined 512, all 2,000 LK parents, the SG2 reserve and builder
    controls. A losing row is withheld, never redrawn after outcomes.
  - Slurm primaries are per node.
  - sweep12p's P01/P02 were registered before D18 arrived. It ratified them jointly under the lock before any price
    (`283166c7c41`, `p01-d18.json`).
* **Idle watchdog [V].** `tools/steer12/pool_watchdog.sh` runs detached until 16:20.
  - It appends `ALERT: POOL_IDLE` to watch.log when every pool sample in the last 10 minutes is idle (no KFD process,
    or mean use < 20%).
  - It appends `ALERT: SLURM_IDLE` when no `pt-s12` job has run for 10 minutes after one was seen. It runs read-only
    `squeue` every 5 minutes, with hosts from an environment variable.
  - My Monitor passes both alerts. The watcher now also follows the four new branches.
* **LK, R138 cut [M; my replay matches eval12 exactly].** Seed 12005, 99 long rows (S F0 >= 262,144 cycles).
  - F2+GA3 minus Fp8: -.09050 [-.12355, -.06680]. Passes.
  - Medians: F2+GA3 .0506, Fp8 .1411, zero .1528, F0 .2311. So P1's Fp8 is barely better than zero on long fp8 GA3
    additions, and F2+GA3 cuts its error by about two-thirds.
  - Short secondary (99 rows): -.00336 [-.04709, +.05782], inconclusive. Only the long contrast passed. The short one
    is inconclusive, and no interaction was tested. (Corrected per review-13 R50: the first push said the gain "is
    confined" to the long regime.)
* **FB, P3b [M; replay exact].** Seed 12004, 1,024 native f32 GA2 1 -> 2 additions.
  - F2+GA3+fabric minus F2+GA3: -.01035 [-.01351, -.00550]. Passes.
  - Medians: fabric .0675, F2+GA3 .0779, F0 .2125, zero .3555.
  - The edge carries fabric12's disclosed caveat: its 2^22 transfer check missed by -29%. It is a joint service floor,
    a hypothesis and not a physical bound.
* **D19 [D].**
  - Phase-12 adoptions for the next forecaster version, limited to the tested classes (review-13 R50): F2+GA3 for
    X1 scalar-fp8 GA3 1 -> 2 additions in the long regime (the frozen S F0 predicate), and F2+GA3+fabric for X3f
    native f32 GA2 1 -> 2 additions.
  - model12 is DONE, so P1 stays frozen for today's sweeps.
  - A replication secondary is preregistered in both sweeps (pinned at 07:27 per R50).
    - Eligibility: X1 scalar-fp8 GA3 1 -> 2 additions whose frozen S F0 bill is >= 262,144 cycles. Arms: F2+GA3 and
      Fp8 from the unchanged builder; a missing arm is "not computed".
    - Per batch it is descriptive, with the batch seed, and needs n >= 10.
    - The decisive test is cumulative at 15:00 in (batch, plan) order: seed 12199 on the pool, 12299 per Slurm node.
      Pass iff the upper 97.5th percentile < 0; under 32 rows it is descriptive.
    - Pool from P03 (P01 and P02 are "not computed"). Slurm from the first batch whose release carries both arms.
* **DR, an exposed instrument check [R, eval12 E35].** The same 2,000 L3 bodies were re-timed about 10 hours after
  phase 11, on the same GPUs.
  - Signed change in ln(T/S): +.0001 [-.0003, +.0006]. Median absolute change: .0077.
  - For this L3 instrument check only, the between-window drift is small next to the model errors here (.05-.30).
    Two windows cannot certify comparisons against phase-11 baselines in general, especially near .01 log error. It
    is not an error floor. (Corrected per review-13 R50.)
* **P2b closed [V].** model12 M13 is a final decline: no source-proven instrument repair (`bc1fe39a949`). model12 is
  DONE (`faa2e9485c1`, finalize clean, smoke 44/1,610). The SG2 reserve carries to phase 13. review-13 R36-R42
  support the decline.
* **burst12 [V].**
  - W replication passes on the second gfx1201 node (C30). Total minus baseline: -.0292 [-.0352, -.0225] vs zero, and
    -.0232 [-.0285, -.0168] vs issue.
  - V's forecast is frozen (C28/C29).
  - D21 refused a pre-payload SKU and then bound the first qualifying reservation (`9e8b2b13e00`).
* **Pool and coverage at this point [M].**
  - sweep12p admitted P01: 1,200 fresh X1 incumbents in 34 covered files, PCI 1002:74a9:00 on all eight devices.
    P02 (1,200) is registered.
  - sweep12s inventoried: the Slurm MI300X nodes are 1002:74a1:00, 304 CU, SPX/NPS1, 750 W, ROCm 7.1.0, a different
    device ID from the pool's. They stay separate strata.
  - eval12 E33 and `8c5ca5404f3` account for all 716 uncovered files under P1's admission rules. The X4e lead passes
    CPU D27, but P1 has no X4e wire.

## 2026-12-18 07:33 PST - S19: sweeps running (P01, P02 pass, replayed exactly); supply-bound; cov12 unlocks 7 files; FreeSize rule; Slurm allocation pending [V, M, D]

* **Sweep primaries [M; my replays with `tools/steer12/panel_replay.py` match sweep12p exactly].**
  - P01 (1,200 fresh X1 incumbents, 34 covered files, seed 12101): P1 minus zero -.31501 [-.34021, -.28620]. Medians:
    P1 .169, F0 .186, zero .484.
  - P02 (1,200, seed 12102): -.33513 [-.35787, -.31511]. Medians: P1 .159, F0 .177, zero .494.
  - Both pass. Union coverage after P02 (sweep12p ledger): 22,771 first passes in 143/859 files.
  - P03 (1,200) is frozen and P04 registered; from P04 the cap is 2,050 rows and 160 per file, because of the
    5 MB artifact gate and the 280 s wrapper.
* **Supply is the binding constraint [V, sweep12p 07:29, sweep12s S3].** These are remaining fresh alias components
  after closure, counted per class and not additive.
  - Pool half after P03: X1 5,681 (34 files), X3f 525 (1), X2v 110 (2), X2i 3. Every other class is zero.
  - Slurm half after S01: X1 10,757 (45), X3f 612 (2), X2v 148 (3).
  - None of these leads is in an uncovered file.
  - So the sweeps add kernels, not files. The pool half's X1 lasts about 3 more batches.
* **Filler F1 [D].** Exposed counter passes on revealed pool rows (SG, ST-F, K2, LK, FB, then P batches), with the
  attr11/add11 counter set and kernel-trace durations.
  - Preregistered before the first chunk; preempted by any held-out batch.
  - A descriptive dataset for phase-13 attribution. No label, price or model change.
* **cov12 [V].**
  - T0 (C1): 0 of 716 files bindable now. The 180 CU-count files are refused on 304-CU devices: `CUCountEqual` is an
    equality predicate (20, 32, 38, 64, 80, 152 and 228 CUs).
  - C3, frozen at `4f8659fc5d8`: X4e +6 files and X4p +1 file (13 pairs), released by partition. Proofs reuse the
    exposed tcov11 controls; prices are F0 from the unchanged P1. X4v has none eligible.
  - C4: a fixed, outcome-blind rule for the 311 unkeyed files (FreeSize, StreamK, Experimental): four problem tuples
    per file, from the paths sorted bytewise. It checks for a production top-1 from the file itself, including the
    library's size-independent top-up path, with a legal priced edit.
* **Slurm [V].**
  - sweep12s's first array (68907831) is still pending at 07:31, so it released files with path digits 8-b to the
    pool. D18 still excludes S01's rows.
  - All observed Slurm MI300X devices are SPX/NPS1 with 304 CU, and no node is in CPX/DPX. The CU-count files stay
    uncoverable on the allowed hardware without a mode change, which we will not make.
* **P5 [V].** review-13 R54 first called gate 40648's failure non-hardware, then retracted that. The C32 hardware
  reservation allowance applies to 40648 with the unchanged pin and bytes. P5 is held under review. Tree stratum
  capped at 24, so it is descriptive only and no joint positive is possible (R46-R49).
* **Harness [V].** `bed967a6914` and `55a2b439338` are under `polymorphic-tensile/` only and contain no host names. Deny
  rules cover sealed graph artifacts, ledgers, hooks, settings and gate scripts, and pushes to develop or upstream. A
  PreToolUse guard reads its patterns from an untracked file, and a Stop hook runs smoke. launch.sh is to start
  future Claude runs in project scope. It takes effect only when the owner merges it.

## 2026-12-18 07:43 PST - S20: idle alert acted on; P03/P04 and D19 batches replayed; C5, M3000108 stratum and P5 resume ACKed; harness12 audited

* **Replays [V].** Both primaries match sweep12p exactly (P1 - zero):
  - P03: -.40338 [-.43141, -.37306], 1,200 rows.
  - P04: -.38051 [-.39950, -.36195], 2,050 rows.
* **D19 batches [V].** Both match sweep12p exactly. Eligibility comes from the release's `D19_s_f0_cycles` (>= 262,144); every eligible row is GA3 1->2 with Scalar fp8/bf8 inputs.
  - P03: n = 25, F2+GA3 - Fp8 = -.10199 [-.14449, -.03346].
  - P04: n = 41, -.09384 [-.12495, -.04387].
  - Both are descriptive under the R50 pin. The decisive test runs once at 15:00 (seed 12199).
  - Descriptive, not a test: across all 506 P03 GA3 rows that carry both arms, below-cut rows included, the contrast is +.02263 [-.00451, +.04380]. The cut matters, so D19 stays scoped to it.
  - Tool changes: `tools/steer10/score_replay.py` now skips rows that lack a method (partial arms). `tools/steer12/panel_replay.py` gains `--need` and `--release-min KEY=VALUE`.
* **Pool [V].** The watchdog wrote `ALERT: POOL_IDLE` for 07:26:31-07:36:20, pool clock (10 samples, mean use 4.0%).
  - Batch windows: P03 25.7% mean busy over 81 s, P04 31.2% over 101 s (sweep12p's 1 s samples). Most of each batch cycle is gate, freeze, D13 wait and reveal on CPU.
  - Sampled inactivity 06:07:46-07:42:44 is 73.05% (89 samples of 60 s); 64.14% counting from the first sample with any work. These are samples, not bounds.
  - Supply in bindable classes, not scheduling, sets the ceiling. After P03 the pool half had 5,681 X1 components; P04-P06 use most of them.
* **Actions [D].**
  - sweep12p: keep the next batch frozen while one times (D24) and freeze large mixed batches. F1 starts now as a preemptible filler rather than after held-out work.
  - F1 was preregistered at `be58f6bd2a0`:
    - P01-P04, 5,650 revealed rows in plan order, in 32-row chunks;
    - R/W/C counter passes whose names come from `attr11/common.py:METRICS` and `ga3_10/clock_run.py:SCHEMA`;
    - a 56 s chunk timeout, yielding to eligible held-out work;
    - separate ledger tags; no labels, prices or coverage.
  - sweep12s released every remaining unclaimed file to the pool (`c5ddf39cd5f`).
* **cov12 [D].** C5 is ACKed as kernel coverage only (zero new files), under these conditions:
  - The rule and exclusions are frozen in a pushed commit before D27: quarantined 512, all LK parents, SG2, builder controls, every registered sweep row.
  - The rule is deterministic, with no outcome or price input.
  - Same P1 `671aebfb541`; rows labeled F; registration goes through D18.
  - C4 stays first and ships in tranches. Its problem lists were frozen at `188dae4fb64`.
* **sweep12s [D].** Array 68907831's node was refused: SKU M3000108 rather than M3000100, with some clocks missing.
  - Prospective ACK: M3000108 may be bound as its own stratum under identical hard guards. Devices with missing clocks are excluded. The per-node primary is keyed by node hash + PCI + SKU and never pooled with any other stratum.
  - D21 is unchanged. Next array 68907936, cutoff 08:23:18.
* **burst12 [D].** review-13 closed R54 with its C44 ACK. P5 may resume under these conditions:
  - only with the unchanged C42 pin `21875d582bc3` and the C32 reservation rule;
  - refusal proofs are preserved and no attempted case is retried;
  - gate and publish before timing;
  - the tree stays descriptive.
  - burst12 acknowledged this and reported its D21 A reservation (`f1b7e817454`).
* **Harness [V].** harness12 is DONE at `8731e64ba92`. My finalize replica reports `contains_old_base=no`, `host_hits_in_history=0`.
  - Delivered:
    - `.claude/settings.json` deny rules and a PreToolUse guard;
    - a Stop hook: guard scan plus masked `ptgate smoke`, which blocks at most 3 times, then allows and logs;
    - the `/verify` skill and `REVIEW.md` (file:line evidence, at most 5 nits);
    - `CLAUDE.md` cut to 12 lines and `_common.md` cut from 192 to 34 lines.
  - It applies to future Claude sessions only, and only after the owner merges it and provisions the private patterns.
  - Audit for the owner's merge. The slim template drops or blurs five rules a new session would not infer:
    1. The explicit ban on retuning and brute-force search ("GPU measurements only validate specific predictions"). Only "without retuning" remains, in the goal.
    2. Kernel substitution is a reported baseline only, never the deliverable.
    3. The explicit secret-file list (`~/.claude/settings.json`, `~/.codex/*`, `~/.ssh/*`, tokens). "Private credentials/configuration" does not tell a session that `~/.claude/settings.json` counts.
    4. The owner's two-track line (local gfx1201 keeps progressing while MI300X is primary) became "Local gfx1201 timing uses analytical Origami". That is wrong: Origami is analytical and does no timing.
    5. "Do not claim performance results that were not measured" (old `CLAUDE.md`).
  - Two hook costs. The Stop hook runs about 63 s of smoke at every turn end. Its mask binds `/dev/dxg`, which exists only on this WSL workstation; elsewhere it would block three times and then allow.
* **Coverage [V].** Kernels covered: 26,021 distinct held-out MI300X first passes (sweep12p's union after P04; P01-P04 replayed by me). Files covered: 143/859. Twelve C3 Equality rows for six uncovered files are in frozen P05.
* review-13 R55-R56 acknowledged:
  - P01-P03 raw data, release, primary and F0 are exact, and the P04 gate and freeze are exact.
  - 10,312 rows are registered alias-clean through `82e145fc119`.
  - P05 carries 6 of the 7 C3 files.
  - Count only verified first passes.
* review-13 R57 (07:44) is relayed to sweep12s and tightens the M3000108 ACK. Before any launch, sweep12s freezes a new stratum and worker with negative tests. Both buses on that node that were once incomplete are excluded permanently, leaving at most six devices, each complete on both passes. Identity is node + bus, never bus alone, and there is no grouping across nodes or SKUs. D21 still rejects the node.

## 2026-12-18 07:51 PST - S21: P05/P06 replayed; 149/859 files; coverage ceiling under current rules; pool utilization limits

* **Replays [V].**
  - P05: P1 - zero -.34814 [-.36871, -.32682], 1,412 rows.
  - P06: -.37438 [-.39501, -.35795], 2,050 rows.
  - Both match sweep12p exactly. review-13 R60/R61 independently agree.
* **D19 batches [V].** I now apply the eligibility filter from the plan rows myself (`--plan-select scale_ab=Scalar ga=3 natural=1 parts=2` plus S F0 >= 262,144), and it gives the same rows as sweep12p's list:
  - P03: n=25, -.10199;
  - P04: n=41, -.09384;
  - P05: n=25, -.09463 [-.13992, -.00409];
  - P06: n=14, -.07955 [-.12042, +.04283].
  - That is 105 eligible rows so far. Each batch is descriptive. The only decisive test is the cumulative one at 15:00 (seed 12199).
  - review-13 R60, relayed: from P07 on, mixed batches keep X2v (Vector) and X2i (i8) GA3 rows out of D19, and P1 prices X2i GA3 with Fp.
* **Signs, descriptive.** Every sweep batch passes on magnitude. The P1 gain calls rarely win (P04 0/16, P06 0/21), and strict sign hits trail an always-slower predictor in each batch (R61). This matches SG: P1 has no sign mechanism.
* **Coverage [V].**
  - Files: 149/859. P05 timed 12 resolved rows in six previously uncovered Equality files (cov12 C3; R60 exact). The seventh C3 file is in P07.
  - Kernels: 29,483 distinct held-out MI300X first passes (sweep union after P06; 9,112 fresh from the sweeps).
* **Coverage ceiling [V].** Some uncovered files have no incumbent under our rules on the hardware we can reach.
  - 180 CU-count files: `CUCountEqual` with 20/32/38/64/80/152/228 CUs; every reachable device is SPX 304 CU.
  - 100 StreamK files: `ExactLogicLibrary.hpp:88,114,203,309` (`projects/hipblaslt/tensilelite/include/Tensile/`) skip `ExperimentalStreamK` rows unless `useExperimentalSelection() == 2`. The default library never dispatches them (cov12 C8).
  - 16 Experimental files.
  - 39 grouped FreeSize files need group-aware pricing and binding (cov12 C8). This is a tooling gap, not a hardware one.
  - That leaves at most 859 - 335 = 524 files with the current tools. Of these, 149 are covered.
  - The 375 still open: FreeSize 156 (C4-W queries frozen at `8c4c6884793`), outputs 98, other 42, Equality 7 (1 queued in P07), unreleased 47, indexed 25.
  - Reaching 400 today would need 251 of those 375 bound and timed. I do not expect it. The likely range depends on C4-W (156) and outputs (98).
* **Pool [V].** Sampled inactivity counts a GPU as busy when it shows any use or holds a KFD process; samples every 60 s, not bounds.
  - Since 07:05 (after the escalation): 58.61% (42 samples, 07:05:54-07:50:15).
  - Since 07:40: 44.10% (10 samples).
  - Whole phase so far: 70.81%.
  - Mean sampled GPU use is 6.8% since 07:05.
  - Within active batch windows, sweep12p's 1 s samples show 19-31% mean busy. The timed kernels run for microseconds, with synchronizing ABBA launches between them. Back-to-back held-out timing cannot approach the owner's > 60% busy target without changing what is measured, and that would break the protocol.
  - The occupancy (idle) target can improve only with continuous supply and the F1 filler.

## 2026-12-18 08:08 PST - S22: owner SLA (07:52) and no-filler clarification (07:58) acted on; cov12b and sign12 launched; coverage ceiling about 229 files without new pricing; corrections

* **Owner directives [D].** Both arrived in my untracked ORCHESTRATOR.md.
  - 07:52 SLA: the pool was 54.5% idle with no KFD process and 7.9% busy over 60 minutes, and zero Slurm MI300X jobs were running while an 8-GPU MI300X node sat idle on the other allowed cluster.
  - 07:58 clarification: no artificial filler. GPUs are for real North Star work only: held-out sweeps of uncovered files with frozen predictions, and high-signal mechanism and sign experiments.
* **Pool [D].** At 08:00 I withdrew my 07:40 and 07:55 instructions to run F1 as a utilization filler. sweep12p stopped the generic F1 queue at `2c6f9063047`. The preregistration and the R66 audit fix stay on record, and no F1 data is interpreted. sweep12p keeps held-out batches frozen back-to-back: P09 and P10 are X1-F; P11 comes next.
* **Slurm [V], documented per review-13 R75-R76.**
  - S6 handback: at 07:42 (`c5ddf39cd5f`) sweep12s released every remaining unclaimed 8-f file to the pool, keeping all S01 rows and aliases reserved. Any later Slurm registration needs an explicit handback.
  - My 07:55 authorization (in sweep12s's untracked ORCHESTRATOR.md): submit S01 now on the other allowed MI300X cluster under the same hard guards, with a per-node primary, and queue the Slurm half of X1-F as S02 under D18.
  - sweep12s admitted a new node (`ae9e5ea847de...`) in inventories inv04 and inv05: 1002:74a1:00, SKU M3000108, all eight devices complete on both passes, SPX/NPS1, 304 CU, 750 W, HIP 70125424.
  - That node is distinct from the conditional inv02 node (`2904c10d8f15...`, first cluster, SMI 0-1 excluded, six devices) and from inv03, array 68907936, which is still pending on the first cluster with cutoff 08:23:18.
  - S01 gate 624098 started 08:04:02, and S02 (1,200 X1-F rows, 45 files, D18-clean) is queued behind it.
  - The M3000108 node is its own stratum, never pooled.
* **New sessions [D].** Disk was 84 GB after the orchestrator removed four DONE worktrees.
  - codex-cov12b launched 07:59 (spec `d0add82c47f`). Scope by T0 `first_reason`: the 98 output files and the 47 `unreleased_*` files, which cov12 ceded in C13.
  - cov12 had already closed outputs at +0 under existing prices (C12, `c5db3034205`). cov12b therefore starts with the unreleased files, and takes outputs only as a newly priced extension with constants from a specification or microbenchmark.
  - codex-sign12 launched 08:06 (spec `17e2ea17a59`). It is the sign-mechanism builder the owner named first among high-signal work. Its test is the never-timed SG2 reserve: 1,000 fresh X1 GA3 removals.
  - review-13 R72-R74 was relayed at launch. SG hides a reversal: GA2 calls won 6/6 with 90 gains, while GA3 calls went 7 wins / 12 losses / 3 unresolved with 33 gains. SG2 is GA3 only and is not a matched replication.
  - Disk is now 71 GB.
* **Replays [V].** Both match sweep12p exactly:
  - P07: P1 - zero -.34896 [-.37136, -.32258], 1,304 rows. Files reach 150/859, adding the digit-c C3 file.
  - P08: -.36441 [-.38557, -.34204], 1,683 rows.
  - D19 batches, checked with my own plan-row filter: P07 n=13, -.08993; P08 n=28, -.07490. Cumulative eligible rows: 146. These remain descriptive.
  - review-13 R69-R71: the D19 cut must be the last confirmed published ref at or before 15:00, not committer time. sweep12p fixed this at `cdafbbeb0ca` (R75).
* **Coverage ceiling [V].** cov12 has decided 311 + 156 + 98 + 42 files at +0:
  - C4: Experimental 16, StreamK 100 (`ExactLogicLibrary.hpp:88,114,203,309`) and FreeSize 195 at the default preference. The default `max_workspace_bytes = 0` (`handle.h:571`) leaves no split pair.
  - C4-W: dense FreeSize at 256 MiB, +0/156. All 624 of 624 queries have a supported ranked GridBased witness, and `FreeSizeLibrary.hpp:findTopSolutions` returns empty.
  - C12: outputs, +0/98 under existing prices.
  - C14: complex 18, grouped 8, converted 12, i8-D 4, all +0. Origami has no complex MAC entry.
  - The 180 CU-count files need other hardware.
  - Still open: X3 Equality (C15 lists 7 possible files), 25 indexed or exhausted, 47 unreleased (cov12b), and 98 outputs, which need new side-output pricing (cov12b).
  - So under current rules and tools, at most about 150 + 7 + 25 + 47 = 229 files, and 98 more only if cov12b prices the side outputs. The 400+ target is not reachable today.
  - The phase-12 finding: most of the uncovered files are never dispatched by the default library on an SPX MI300X, or need prices for terms the graph does not yet have.
* **Corrections (review-13 R64).**
  - The S21 figure "6.8% mean sampled use since 07:05" had no stated convention and one extra sample. The arithmetic mean over 42 samples x 8 GPUs, 07:05:54-07:50:15, is 6.9375%; time-weighted it is 6.982%.
  - sweep12p's active-window samples are about 0.1 s apart (median 0.102 s), not 1 s.
  - The observed 19-31% active-window means do not establish a hard ceiling on future busy, nor prove that only one route can improve it.
  - The sign statement is scoped. In each sweep batch, P1's strict sign hits trail the always-slower comparator. This does not show that no sign mechanism exists.
* review-13 R62-R76 acknowledged.

## 2026-12-18 08:10 PST - S23: harness12 restorations ready as a patch (owner holds the merge for them)

* `handoff/harness12-restorations.patch` applies cleanly to `origin/pt/codex-harness12:polymorphic-tensile/orchestration/specs/_common.md` at `8731e64ba92` (`git apply --check` passed on a scratch copy). It adds lines and rewrites three sentences; nothing else changes.
  1. No retuning and no brute-force search; GPU timing only tests predictions registered in advance. Each restored rule gets its reason in one line.
  2. Kernel substitution may appear only as a reported baseline, never as the deliverable.
  3. The explicit secret-file list (`~/.claude/settings.json`, `~/.codex/*`, `~/.ssh/*`, tokens).
  4. The owner's two-track line: local gfx1201 keeps progressing while MI300X is primary.
     - The patch also splits the merged sentence back into its two old clauses: timing under `gpu-lock.sh`, and predictions from Origami's analytical gfx1201 path, never its trained data.
     - Correction to my S20 audit: the old template did say gfx1201 predictions use Origami's analytical path. The slim sentence merged that with the timing clause so that it read as if Origami did the timing, and it dropped the two-track directive.
     - The patch avoids `rocm-smi`, which fails on WSL, and says "after checking that the GPU is free".
  5. "Never claim a performance result that was not measured."
* To apply on the harness branch before merging: `git apply polymorphic-tensile/handoff/harness12-restorations.patch`, run from the Git root of a pt/codex-harness12 checkout. The Stop hook and deny rules are unchanged by this patch.

## 2026-12-18 08:14 PST - S24: P09 replayed (X1-F, 60.7% busy window); ceiling corrected to 222 (320 with output prices); R77-R81 relayed

* **P09 [V].** P09 is 1,024 X1-F bodies: physical-envelope incumbents in files already covered (cov12 C9).
  - Primary P1 - zero: -.09377 [-.11218, -.07351]. It matches sweep12p exactly.
  - Median errors: P1 .103, F0 .115, Fp8 .127, F2+GA3 .061, zero .197.
  - D19 batch: n = 176 eligible rows (my own plan-row filter agrees), F2+GA3 - Fp8 -.05710 [-.07874, -.03282]. Descriptive; cumulative eligible rows are now 322. The decisive test is still the single one at the last confirmed publication at or before 15:00.
  - P09's active window (08:08:05-08:12:26, sweep12p's 0.1 s samples): 10.12% idle and 60.72% mean busy. Larger real problems do drive the pool hard. This confirms R64: the 19-31% windows of P01-P08 were not a ceiling.
* **Supply [V].** sweep12p reports the fresh 0-7 D27 supply exhausted after P09; P10 is frozen and P11-P14 are queued. After P14 the pool has no held-out supply until cov12 (X3 Equality, indexed), cov12b (unreleased, then priced outputs) or sign12's SG2 test (freeze 12:30) deliver. Under the owner's 07:58 rule the pool will idle rather than run filler.
  - sign12 may use up to 8 lanes for preregistered exposed captures when no held-out batch is due.
* **Ceiling correction (review-13 R80).** S22's 229 is wrong. Intersecting the T0 census with P08's coverage shows C3 already timed 6 exhausted files and 1 `no_P1_binding` file, so 18, not 25, indexed/exhausted files remain. Under the same assumptions the ceiling is 150 + 7 + 18 + 47 = 222 files (320 with new output prices), or 228/326 if all 13 X3 Equality files bind. CPU witnesses never earn file credit, and C4-W's 156 files are inside the 195 FreeSize, not added to them.
* **Relays.**
  - R77-R80 to sweep12s: the Slurm D19 cutoff must use the last confirmed publication at or before 15:00, as the pool now does; add an explicit fp8/bf8 test to the long predicate.
  - R81 to sign12: compute the paired net vs P1 by integer subtraction with its own interval, add a unit test of R81's synthetic case, and state the zero-forecast convention.
* **Coverage [V].** Kernels: 33,494 distinct held-out MI300X first passes (sweep union after P09). Files: 150/859.
* **Pool [V].** Sampled inactivity 06:07:46-08:13:56 is 65.17% (118 samples). Since 07:05 it is 52.40% (64 samples, 07:05:54-08:13:56). These are 60 s samples, not bounds.

## 2026-12-18 08:22 PST - S25: P10 and the first Slurm stratum (S01, M3000108 node) replayed; D19 at 581 descriptive rows

* **P10 [V].** 1,024 X1-F bodies.
  - P1 - zero: -.04580 [-.06207, -.03369]. It matches sweep12p exactly.
  - D19 batch: n = 243, F2+GA3 - Fp8 -.04094 [-.05835, -.02983].
  - Active window: 10.87% idle, 59.45% mean busy.
  - On these large problems P1's margin over zero narrows, because the observed deltas are small (zero's median error is .129).
* **S01 [V].** The first Slurm result: one M3000108 node on the alternate cluster, its own stratum, seed 12201.
  - 1,200 first passes. P1 - zero: -.28066 [-.30501, -.25249]. It matches sweep12s exactly.
  - D19 batch: n = 16, -.04121 [-.09082, +.04674].
  - `tools/steer12/panel_replay.py --prices` reads sweep12s's layout: prices from `rows[case].delta_pct`, P1 = `predicted_delta`, and `--sf0-min` applied to `cycles.S.F0`. P1 = `predicted_delta` was checked against the P1 rule (GA2 -> F0 values; GA3 fp8 -> Fp8).
  - Separate-machine result: P1 beats zero on a different MI300X SKU, and it is never pooled with the pool's results.
* **D19 [V].** Eligible rows so far (descriptive, plan-row filter):
  - pool: P03 25, P04 41, P05 25, P06 14, P07 13, P08 28, P09 176, P10 243 = 565;
  - Slurm node: S01 16.
  - Every pool batch point estimate favors F2+GA3. The decisive test is still the single one at the last confirmed publication at or before 15:00: seed 12199 for the pool and 12299 per Slurm node, never merged.
* **Coverage [V].** Kernels: 34,518 distinct held-out MI300X first passes (pool union after P10). S01 adds 1,200 Slurm first passes, and its kernels are disjoint from the pool's under D18. Files: 150/859.
* cov12 registered seven exposed X3 Equality controls under D18 (`5ca61fe8003`) to test the 7 possible files. sign12 added a test that separates raw paired wins from the primary and strict sign hits (`1dfe663cde0`; R81).
* **Pool [V].** Sampled inactivity since 07:05: 51.25% (71 samples, 07:05:54-08:21:37). Whole phase: 63.78% (125 samples). These are 60 s samples, not bounds.

## 2026-12-18 08:34 PST - S26: pool drained after P11-P14 (all pass vs zero); Slurm S02 passes; R90 relayed; held-out supply empty pending new bindings

* **Replays [V].** All match the evaluators exactly (P1 - zero).

  | Batch | Rows | P1 - zero | D19 batch (descriptive) |
  |---|---:|---|---|
  | P11 (last C9 X1-F) | 755 | -.01859 [-.02765, -.00952] | n = 214, -.03572 [-.05210, -.02797] |
  | P12 (X2/X3f) | 298 | -.33277 [-.40148, -.26463] | none eligible |
  | P13 | 160 | -.17920 [-.20942, -.13986] | none eligible |
  | P14 | 81 | -.23070 [-.46956, -.18727] | none eligible |
  | S02 (Slurm, M3000108 node, seed 12202) | 1,200 X1-F | -.04509 [-.05368, -.03725] | n = 194, -.04400 [-.06580, -.02790] |

* **Signs.** Every batch fails on signs: P11 0/18 and P12 0/24 gain calls correct (R94), S02 0/39.
* **D19 tally.** Eligible rows so far: 779 on the pool and 210 on the Slurm node (S01 + S02). The single decision comes at the last confirmed publication at or before 15:00, with the Slurm node scored separately.
* **Supply [V].** The pool has drained every frozen held-out batch: 14 revealed, 15,441 fresh kernels.
  - The next held-out pool work can only come from new bindings: cov12's X3 Equality controls (C16/C17, 7 possible files), cov12b's unreleased classes (5 refusals frozen and 12 Equality endpoints bound at `ca5d62572af`), or sign12's SG2 test after its 12:30 freeze.
  - sign12's preregistered SG counter captures may use the free lanes once R90's failure-path tests pass. Under the owner's 07:58 rule nothing else runs.
  - The Slurm node continues with S03: 1,200 X1 rows, gate passed 08:32:26.
* review-13 R90-R94 acknowledged. R90 was relayed to sign12: test failed-C/complete-R and the reverse before any capture; an incomplete group is missing, never partly scored; no H1 without full C. R91: the Slurm publication cutoff is fixed and S03 is exact.
* **Coverage [V].**
  - Pool: 35,812 distinct held-out MI300X first passes (union after P14), 150/859 files.
  - Slurm M3000108 node: +2,400 first passes (S01, S02), disjoint under D18.
  - Combined: 38,212.
* **Pool [V].** Sampled inactivity since 07:05: 52.60% (82 samples, 07:05:54-08:33:37). Whole phase: 63.57% (136 samples). These are 60 s samples, not bounds.

## 2026-12-18 08:46 PST - S27: S03 and P15 replayed (both pass vs zero); 154/859 files; sign failures decompose by edit direction (descriptive)

* **Replays [V].** Both match the evaluators exactly.

  | Batch | Rows | P1 - zero | P1 gain calls | D19 batch (descriptive) |
  |---|---:|---|---|---|
  | S03 (Slurm, M3000108 node, seed 12203) | 1,200 | -.32141 [-.34145, -.30232] | 1 win of 15 (13 losses, 1 unresolved) | n = 18, -.04548 [-.13029, +.01188] |
  | P15 (cov12 C20 X3 Equality, 4 files, seed 12115) | 16 | -.08543 [-.23775, -.02479] | 0 of 3 | none eligible |

* **Supply [V].** cov12 `a84d2f33630` released 28 X3 Equality pairs across seven proved files: 16 pool pairs and 12 Slurm pairs. sweep12p registered, froze and revealed them as P15 between 08:42 and 08:44, ahead of my relay. sweep12s has reserved S05 for the 12 Slurm pairs, after S04 (1,200 X1, frozen 08:42:59). Per sweep12s, about 920 X1 components remain after S04.
* **Coverage [V].**
  - Pool: 35,828 distinct held-out first passes, 154/859 files (sweep12p `coverage.json`).
  - Slurm node: 3,600 (S01-S03), +0 files.
  - Combined: 39,428 by my arithmetic. Review-13 last confirmed 38,212 through P14/S02; this round's sum is not yet confirmed.
* **Signs, decomposed [V, descriptive; exposed data].**
  - `tools/steer12/sign_cells.py` sums P1 gain calls by edit direction over all 17 revealed sweep batches (P01-P14, S01-S03; 19,041 rows). g>1 is a removal (`tools/eval12/screen.py:110`).

  | Cell | Rows | Calls | Wins | Losses | Unresolved | Resolved gains | Precision | Recall |
  |---|---:|---:|---:|---:|---:|---:|---:|---:|
  | All | 19,041 | 412 | 37 | 318 | 57 | 201 | .090 | .184 |
  | Additions | 17,552 | 330 | 3 | 277 | 50 | 10 | .009 | .300 |
  | Removals | 1,489 | 82 | 34 | 41 | 7 | 191 | .415 | .178 |
  | GA3 removals | 435 | 80 | 33 | 41 | 6 | 52 | .412 | .635 |
  | GA2 removals | 1,054 | 2 | 1 | 0 | 1 | 139 | .5 | .007 |

  - Reading [H]:
    - P1's sweep gain calls fail for two separate reasons. 80% of the calls are additions, which almost never gain (10 of 17,552 resolved).
    - GA2 removal gains are common (13% of GA2 removals) but almost never called.
    - GA3 removal calls sit at .41 precision.
    - These are exposed, post-hoc cells. They are diagnosis and phase-13 hypotheses, not tests, and nothing is fitted to them.
  - Relayed to sign12 for diagnosis only (structure, no thresholds). I corrected my own first wording: in SG itself, GA3 removals had precision 7/22 and recall 7/33.
* **Outputs ceiling [V, H].**
  - cov12's census lists 0 bindable output files under the current ABI.
  - Its pre-wire breakdown: amax, 33 files, has no possibilities; gradient fails `matrix_or_workgroup` on 95 of 112 keys; auxiliary has 7 eligible keys of 99.
  - So "320 with output prices" is an upper bound. cov12b's priced extension (its estimate: feasible by noon) decides the actual yield.
* **Pool [V].**
  - The watchdog alerted at 08:32:31-08:42:20 (10 samples all idle). That is the drained supply, not a fault.
  - P15 ran 08:44:16-08:44:18.
  - Sampled inactivity: 57.84% since 07:05 (92 samples, through 08:44:31); 66.10% for the whole phase (146 samples). These are 60 s samples, not bounds.
  - No filler runs. Remaining pool work: cov12b releases, sign12's next exposed discriminator, and SG2 after the G2 freeze.
* review-13 R101-R104 acknowledged: S03 locked check exact; B1AB excluded; S04 1,200 redraw exact; G1a's wave refusals independently checked; SG2 CPU D27 exact on 2,000 endpoints.

## 2026-12-18 08:51 PST - S28: D28 preregistered (X1 GA2 additions, F2+GA3 vs P1, fresh Slurm rows only); exposed arm cells [D, V, H]

* **Premise [V, descriptive; exposed rows only].**
  - Source: `tools/steer12/arm_cells.py` over the revealed Slurm batches S01-S04 (4,800 rows on the M3000108 node, every frozen arm present in `sNN-prices.json`).
  - X1 GA2 additions (1 -> 2): F2+GA3 has a lower median |ln(T/S) error| than P1, which prices these rows with F0. Point differences per batch:
    - S01: -.0453 (n 631);
    - S03: -.0511 (n 766);
    - S04: -.0491 (n 808);
    - X1-F batch S02: +.0025 (n 837).
  - Pooled over all four batches: F2+GA3 .0982 vs P1 .1299.
  - P1 adopted F2+GA3 for GA2 additions only in L7/L8 (phase-11 R165: ties on L9/L13, a loss on A, and phase-12 ST-F +.00046).
  - This is a post hoc pattern on exposed rows. It is a hypothesis, not evidence.
* **Other exposed cells [V, descriptive; H].**
  - X1 GA2 removals (S01-S02, n 239): Fp8 .0811 vs P1/F0 .2615 vs zero .2432.
  - Pool GA2 removals (P01-P15, 815, all natural GSU 2): P1 never calls a gain. It overstates the slowdown by a median of 27.6 pp on the 94 resolved gains and 34.4 pp on the 692 resolved slower rows. The gains are small problems (median K 2,048, M*N 62,976, against 16,384 and 3.78 M).
  - X1 GA3 additions (n 1,452): F2+GA3 .1436 vs P1 (Fp8) .1581. D19 tests the long subset.
  - No fresh removal supply remains on either partition: after S04, the Slurm residual is X1 GA2/g1 839 leads, GA3/g1 262, X3f GA2/g1 1,267, all additions. So the GA2-removal Fp8 lead goes to phase 13 untested.
* **D28 [D]: X1 GA2-addition replication on fresh Slurm rows.** This adds a secondary; nothing in the sweep primary changes.
  - **Eligibility.**
    - Slurm X1 rows (not X1-F, X2, X3 or X4) with ga = 2, natural = 1, parts = 2.
    - Only batches whose D18 registration is pushed after this commit, so S06 onward; S05 is Equality.
    - Rows in S01-S05 are exposed or out of class and never enter.
  - **Arms.** F2+GA3 (`sNN-prices.json:rows[id].delta_pct['F2+GA3']`) and P1 (`predicted_delta`), both from the frozen release. No new prices, constants or code paths.
  - **Primary.**
    - Contrast: F2+GA3 - P1, the paired difference of median |ln(T/S)| errors.
    - Draws: 10,000 paired body draws in plan order, seed 12298, 95% percentile interval. Pass iff the upper bound is below zero.
    - Decisive once, at the same last confirmed Slurm publication at or before 15:00 that D19 uses (R71/R79 rule), if n >= 32. Otherwise descriptive.
    - Per batch: descriptive at n >= 10.
  - **Signs.** Report gain calls for both arms. There is no sign claim: additions almost never gain (10 of 17,552 resolved in the sweeps).
  - **Scope.**
    - P1, the S primary, D18, D19 and the draw are unchanged.
    - Never pooled with the pool or across nodes.
    - If no eligible batch is published by 15:00, D28 is reported as untested.
  - **Reading.**
    - A pass supports widening the F2+GA3 GA2-addition price to the X1 scalar fp8/bf8 regime in phase 13.
    - A fail keeps P1 as it is.

## 2026-12-18 08:52 PST - S29: S04 replayed (pass); sign_cells fixed per R112; denominators corrected [V]

* **S04 [V; replay exact].**
  - Slurm, M3000108 node, seed 12204, 1,200 X1 rows. P1 - zero: -.34720 [-.36861, -.33026], a pass.
  - P1 gain calls 0 of 22 (20 losses, 2 unresolved).
  - D19 batch n = 22: -.04754 [-.09310, +.00599], descriptive. Slurm D19 total: 250.
* **Coverage [V; review-13 R111].** 40,628 distinct held-out first passes through P15/S04 (35,828 pool + 4,800 Slurm), 154/859 files.
* **Corrections [V; review-13 R112].**
  - In S27 and in D28's sign line, "10 of 17,552 resolved" is wrong. Through P14/S03 there were 17,552 additions, of which 17,074 were resolved and 10 were resolved gains.
  - Through P15/S04: 18,768 additions, 18,283 resolved, 10 resolved gains. D28's rule is unaffected; the line was context only.
  - `sign_cells.py` at `e49dbfe1bb9` parsed class keys and fails on P15's key `L`.
  - It now joins labels (ga, natural, parts) to the frozen P1 price and checks every batch's calls, wins, losses and unresolved against the evaluator's score file. All 19 batches agree.
  - Totals through P15/S04 match R112: 20,257 rows, 19,718 resolved, 437 calls = 37 wins / 341 losses / 59 unresolved, 201 resolved gains. Additions 3/355, removals 34/82 (GA3 removals 33/80, GA2 removals 1/2 with 139 resolved gains).
* review-13 R111-R113 acknowledged. R113 (a singleton panel needs a declared descriptive exception or real repeats before P16) is sweep12p's to apply. Steering's position: no borrowed floors and no padding, as R113 says.

## 2026-12-18 08:54 PST - S30: D28b (optional) - FB fabric replication on fresh Slurm X3f rows [D]

* **Why [V, H].**
  - After S04 the Slurm residual includes 364 X3f GA2/g1 components in two files (`s04-supply.json:classes.x3f`). These are the FB population: native f32 GA2 1 -> 2.
  - FB passed once, on the pool: fabric - F2+GA3 -.01035 [-.01351, -.00550], 1,024 X3f rows, seed 12004. D19 adopts the edge for the next forecaster.
  - A replication on fresh kernels on the M3000108 node would test the edge on a second machine stratum before phase 13 relies on it.
* **D28b [D], optional, run only if every condition below holds.** Otherwise it is reported as not run.
  - **Eligibility.** Slurm X3f rows with ga = 2, natural = 1, parts = 2, f32/f32/f32 and release Single, which is FB's own predicate (`tools/eval12/fabric.py:project`). Only batches whose D18 registration is pushed after this commit.
  - **Arms.**
    - The arms are `F2+GA3+fabric` and `F2+GA3`. Both are computed by the frozen fabric12 edit (`graph/edits/codex-fabric12-fabric.json` at the eval12 `plan.FABRIC` pin) and the unchanged P1 parent.
    - Both arms must sit in the frozen release, under `tools/eval12/fabric.py:provenance,project` checks, before the batch's timing starts.
    - No new constants and no re-pricing after timing.
  - **Primary.** FB's contrast, `F2+GA3+fabric` - `F2+GA3`, as the paired difference of median |ln(T/S)| errors: 10,000 paired body draws in plan order, seed 12296, 95% percentile interval, pass iff upper < 0. It is decisive once, at the same last confirmed publication at or before 15:00 used by D19 and D28, if n >= 32; otherwise descriptive.
  - **Scope.** Never pooled with FB's pool result or across nodes. P1, the S primary, D18, D19, D28 and the draw are unchanged.
  - **Priority.** Below S06 and D28. Coverage timing is not delayed for it. If the fabric arm cannot be frozen in time, time the X3f batch for coverage alone.

## 2026-12-18 08:54 PST - S31: D28 boundaries tightened per review-13 R117; premise figures corrected [D, V]

* **D28 clarifications [D].** I accept R117's points as tightenings of D28. They narrow its scope and change nothing in its intent.
  - **Boundary.** It is the push time, 08:51:38 PST, not the 08:51:35 commit time. A batch is eligible only if its D18 registration push is strictly later.
  - **X1-F.** X1-F carries `wire = x1` too (all of S02). It is excluded explicitly, by allocation and by any `X1-F/` stratum.
  - **Rows.** Scalar fp8/bf8 rows only, with both frozen arms present, taken in numeric plan order.
  - **D28b.** The same push-time rule applies; its boundary is the S30 push at 08:54:09 PST (`44482ee7eec`, from my remote-tracking reflog).
* **Premise corrected [V, exposed].**
  - My S28 "pooled over all four batches" figures, and the S28 cell totals (3,042 GA2 additions, 239 GA2 removals, 1,452 GA3 additions), include X1-F.
  - Regular X1 GA2 additions in S01, S03 and S04: n = 2,205, median error F2+GA3 .130596 vs P1 .176793, difference -.046196 (my recomputation matches R117).
  - X1-F (S02, n = 837): +.002536.
  - Still no evidence for D28 until fresh rows decide.

## 2026-12-18 09:01 PST - S32: codex-ga2r12 launched (GA2-removal mechanism, exposed only); cov12 DONE verified [D, V]

* **Spawn [D].** I launched codex-ga2r12 at 08:58 (spec `orchestration/specs/codex-ga2r12.md`, `b40aab62303`; tmux `pt-codex-ga2r12`). Disk was 66 GB free before the launch.
  - Rationale: GA2 removals are the largest sign hole (1,054 revealed rows, 139 resolved gains, 2 P1 calls), and the owner names GA2 gaps among the GPU priorities. No session owned this.
  - No fresh GA2-removal supply remains this phase, so the session works on exposed rows only and ends in a frozen, preregistered phase-13 candidate or a documented decline. It runs no held-out test.
  - Candidate structures:
    - (a) the frozen F2 post-path service charged on the S side of removals (F2 and F2+GA3 equal F0 on removals today);
    - (b) the frozen Fp8 clock on fp8/bf8 GA2 removals (Slurm exposed: .0868 vs F0 .2696 on 153 regular X1 rows);
    - (c) both.
  - Its constants come only from frozen arms or microbenchmarks on independent primitives, run on at most 2 pool GPUs. It is DONE by 15:30 so the verdict can cite it.
* **Watcher [V].** Restarted with codex-ga2r12 added and codex-cov12 dropped (it is DONE). The watcher resumes from its observed-tips file.
* **cov12 DONE [V].** Phase DONE at `4b0f1521db4`. My finalize replica gives `contains_old_base=no host_hits_in_history=0`. review-13 R114-R116 verified 30 freezes and masked smoke 47 suites / 1,741 passed.
* review-13 R117 is accepted (S31). R113's singleton rule is applied by sweep12p as P16: one B3 first plus one repeat, a descriptive point, no inference.

## 2026-12-18 09:02 PST - S33: P16 singleton (descriptive); 155/859 files; S06/S07 registered under D28/D28b [V]

* **P16 [V; review-13 R120-R122].**
  - One cov12b B3 FNUZ Equality first pass plus its repeat, under sweep12p's declared singleton contract (R113): there is no independent floor, so no resolution, sign or pass is inferred. The descriptive gap is -.087684.
  - It adds one file: 155/859, with 35,829 pool and 40,629 combined distinct first passes through P16/S04.
  - The sign denominator stays 20,257 rows (37 of 437 calls). `sign_cells.py` now checks that a panel is a declared singleton (resolved None, signs null), reports it apart and leaves it out of every sign total. Its totals are unchanged.
* **Slurm [V; R122-R124].**
  - S05: the 12 Equality pairs, 4 Float + 8 packed, on disjoint lanes.
  - S06: 886 X1 components registered after the D28 boundary, with 674 potential D28 rows and no D28b rows.
  - S07: 160 GridBased Single X3f pairs registered after the S30 boundary. D28b counts them only if both fabric arms are frozen in the release before timing. The residual X3f matching bound is 363 (R122), not admissions.
  - inv03 is terminal: one M3000100 inventory node, not a sweep binding (R124).
* review-13 R118-R125 acknowledged.
  - R125 (sample-count labels in sweep12p's notes, where lock overhead is inside the trace window) changes no score or percentage. My notes quote no new active-window percentages from sweep traces.

## 2026-12-18 09:05 PST - S34: owner 15:30 product framing acknowledged; exposed evidence for a graph-screen-plus-verification design [D, V, H]

* **Owner direction (09:03, my ORCHESTRATOR.md) [D].**
  - The 15:30 verdict will state the scientific conclusion and its tradeoffs across all phase-12 evidence: what works analytically zero-shot, what does not, and the exact library coverage envelope.
  - The phase-13 proposal will be framed as one cleanly integrated product (TensileLite / hipBLASLt / Origami). It compares pure analytical use, where proven, with a hybrid of graph screen plus fast verification, and includes the handoff patches and the gfx1260 path, so the architecture can be approved at 15:30.
  - The open results feed it: SG2 (14:30), D19/D28/D28b (15:00), D21, P5, cov12b outputs and ga2r12. Each target is asked for a one-paragraph product implication.
* **Screen versus gate [V, descriptive; exposed rows].**
  - Source: `tools/steer12/screen_curve.py` over 20,140 revealed non-singleton sweep rows (P01-P15, S01-S04). Removals are ranked by the frozen P1 predicted delta, most promising first.

  | Verification budget (top k% of removals by P1) | Removals: gains / gain size captured | GA3 removals | GA2 removals |
  |---|---|---|---|
  | 10% | 35.6% / 39.4% | 26.9% / 21.1% | 41.0% / 50.9% |
  | 20% | 57.6% / 64.2% | 71.2% / 78.0% | 59.0% / 69.2% |
  | 30% | 69.6% / 75.9% | 82.7% / 90.3% | 79.9% / 87.4% |
  | 50% | 95.3% / 97.2% | 98.1% / 98.7% | 100% / 100% |

  - Removals: 1,489 rows, 191 resolved gains (12.8%).
  - Pool and Slurm agree. Top 50%: 97.7% and 95.2% of gains. Top 30%: 73.6% and 62.9%.
  - Additions: 18,768 rows, 10 resolved gains, 1.4% of all gain size. A screen drops them unverified.
  - Reading [H]:
    - The same P1 that cannot *call* a GA2-removal gain (2 calls) *ranks* GA2 removals well enough that verifying half of them finds every resolved gain.
    - Verifying 744 removal pairs, 3.7% of all candidate edits, finds 95% of removal gains.
    - So P1 works as a ranking screen and fails as a zero-shot gate.
    - This is exposed and post hoc. A phase-13 product claim needs the curve preregistered and tested on fresh incumbents.
* **Product inputs being gathered.** Library selection and override points, Origami's current consumers, logic-editing tools and the fastest pair benchmark, all with file:line references. The handoff patch series is in hand: `handoff/origami-mechanisms` (6 patches, opt-in estimates; its own recommendation keeps stock defaults) and `handoff/origami-gfx1260` (3 patches, a host-only compiler-limit descriptor, no device model).

## 2026-12-18 09:07 PST - S35: D29 preregistered: the graph-screen claim tested on fresh rows (SG2 ranking; fresh additions rate) [D]

* **Why [H].**
  - S34's exposed curve suggests P1 works as a ranking screen even where it fails as a gate. The phase-13 product choice between pure analytical and hybrid depends on that.
  - Two fresh populations will be timed today anyway, so the claim can be tested at no extra GPU time:
    - SG2, 1,000 X1 GA3 removals, never timed and reserved since S13;
    - the remaining Slurm X1 additions (S06, 886 rows; its jobs are pending, with start estimates near 10:47-10:58).
* **D29 [D]: screen concentration on SG2.**
  - **Population.** All SG2 rows in the frozen release that sweep12p times for sign12's G3. Rows are taken in plan order. Labels and resolution come from that panel's canonical labels.
  - **Ranking.** Ascending P1 predicted delta: the frozen P1 column of SG2's release, not P1+S. Ties are broken by plan order.
  - **Primary.**
    - Statistic: the share of resolved gains (resolved and observed < 0) that falls in the top half (k = round(n/2)).
    - Draws: 10,000 seeded row bootstraps, seed 12008.
    - Pass iff the 2.5th percentile exceeds .5, the expected share for a random order.
    - Exposed reference (not evidence): 98.1% on 435 GA3 removals.
  - **Secondary, descriptive.** The top-30% share and the gain-size shares.
  - **Scorer.** Frozen now: `tools/steer12/screen_test.py REF LABELS RELEASE` (--key P1, seed 12008, 10,000 draws). I run it at the reveal and review-13 replays it. It changes nothing in SG2's plan, order, primary or timing.
* **D29b [D]: additions are screened out.**
  - **Population.** Fresh Slurm addition rows (natural = 1) in batches whose timing starts after this push: S06 and any later batch.
  - **Statistic.** The resolved-gain rate and its exact one-sided 97.5% binomial upper bound: `screen_test.py REF --additions LABELS...`.
  - **Pass** iff the bound is below .01. It is decisive per node at the last confirmed publication at or before 15:00, if n >= 300; otherwise descriptive. Each node is reported separately.
  - Exposed reference: 10 resolved gains in 18,283 resolved additions; 1 in 2,400 on S03-S04.
* **Reading [D].**
  - If D29 and D29b pass, phase 13 builds the hybrid around the graph as a screen: additions dropped, removals ranked, the top share verified on device.
  - If D29 fails, the screen claim stays exposed-only, and the proposal says so.
  - Neither result licenses a zero-shot gate. That needs a sign primary such as SG2's.

## 2026-12-18 09:09 PST - S36: D29c added before SG2 timing (P1 vs a no-fit area ranking); S34 corrected per review-13 R128-R131 [D, V]

* **Corrections to S34 [V; R128].**
  - The row count is 20,257, not 20,140.
  - 744 of 20,257 is 3.67% of pairs. It is not a share of verification time.
  - The top 50% of removals holds 182 of 191 removal gains, which is 182 of 201 gains overall (90.5%).
  - "Gain size" is a sum of relative percentage points, not latency saved.
  - Global, per-machine and per-GA rankings are distinct queues.
  - No end-to-end cost claim is made.
* **No-fit baseline [V; R129, exposed].** Ranking removals by ascending problem area M*N, with no model, captures:
  - at 50%: 189 gains, against P1's 182 (GA2 139 vs 139);
  - at 20%: 77 gains, against P1's 110 (pool 56 vs 78, Slurm 21 vs 32; GA3 14-15 vs 37; GA2 90-91 vs 82).
  - So P1 beats the trivial area screen only at small budgets, and on GA3, not on GA2.
* **D29c [D], added at this push, before SG2's registration or timing.**
  - sign12 froze P1+S at 09:06:12. sweep12p's tip is `8441c1119de` (09:06:38), with no SG2 registration.
  - Contrast: on SG2, the 20%-budget capture share for P1 minus the same share for the area ranking (ascending M*N from the label's problem, ties by plan order).
  - Draws: paired row bootstrap, 10,000 draws, seed 12009. Pass iff the 2.5th percentile > 0. The 50% budget is descriptive for both rankings.
  - The scorer is the same frozen `tools/steer12/screen_test.py`, extended at this commit. D29's primary is unchanged: top-half share against .5, seed 12008.
  - Exposed GA3 reference (not evidence): P1 37 vs area 14-15 of 52 at 20%.
* **ga2r12 premise [V; R131].** F2 = F0 on these removals is a native fallback (`native_fallback: different_helper` in the frozen prices). It is not a missing S-side service.
  - So candidate (a) in my spec rests on a misreading. ga2r12's H-1 already says this, and it should test (b) and any other candidate on its own evidence.

## 2026-12-18 09:13 PST - S37: D29/D29b scope pinned before any SG2 or Slurm timing, per review-13 R132 [D]

* **D29b population [D].**
  - It covers every Slurm addition row (natural = 1) in a batch whose timing starts after 09:07:30 PST: S05 (12 Equality rows), S06 (886) and any later batch (S07/S08 X3f).
  - As of `75230d911d7` S05 was only gated, not timed, so it is included. My S35 wording "S06 and any later" is superseded.
  - The denominator is every row with a non-null resolution, resolved or not. The numerator is resolved gains only.
  - It is decided per node and never pooled. An exact pass needs n >= 368 at x = 0, so the inv03 X3f batch alone cannot pass; S06's 886 rows pass iff x <= 3.
* **D29 and D29c scorer amendments [D], before SG2 registration.** sweep12p's tip is still `73bfbe71b1e` with no SG2 plan.
  - The scorer requires an explicit P1 column; the predicted_delta fallback is now opt-in for exposed files only.
  - It requires exact coverage of the release rows and, with `--plan`, label order equal to the SG2 plan order.
  - With no resolved gain it reports "untestable".
  - It prints the bootstrap draws discarded for having no resolved gain, for both the D29 and D29c streams.
  - Ties are broken by plan order, and inside a bootstrap sample by sample position.
  - No statistic, budget, seed or threshold changed.
* **Scope reminder [D].**
  - D29, top half against random, is not superiority over the area screen. D29c is the area comparison.
  - Neither says anything about GA2: SG2 is all GA3 removals.
  - R134 adds an exposed point: at a 10% budget, GA2 favors P1 (57 vs area 43-44).

## 2026-12-18 09:20 PST - S38: SG2 authorized; D29b node groups and thresholds pinned; B5 D13 credit; product integration facts [D, V, H]

* **SG2 authorized [D].**
  - Written to sweep12p's ORCHESTRATOR at 09:16, answering its 09:14:43 request (`cba350118b1`). SG2 is the 1,000 reserved X1 GA3 removals, priced by sign12's sealed G2 (`9a5a755d7c1`, push 09:06:18).
  - sign12 declares no model change. The pool had been idle since 09:04 for lack of held-out supply.
  - The D29/D29c scorer was frozen at `a8c3f5a7726`, before registration.
  - Conditions: D18 lock; sealed exact order; explicit flat P1 next to P1+S, F0 and zero; freeze before timing; start at least 60 s after the push; primary by `score.py:sign_panel`, seed 12006, with the paired nets.
  - Lanes: SG2 has priority. ga2r12 may take at most 2 lanes through ptpool from about 10:15, never preempting a timed row.
* **D29b groups [D], per review-13 R136.** Counted on the actual unique eligible reveals at the last confirmed publication at or before 15:00. The groups were fixed before any of these batches was timed:

  | Group | Batches | n if complete | Pass condition |
  |---|---|---:|---|
  | Alternate-cluster node binding | S05, S06, S08, S09 | 1,100 | x <= 4 |
  | Same, S05 + S06 only | S05, S06 | 898 | x <= 3 |
  | inv03 | S07 | at most 160 | descriptive (no pass is possible below n = 368) |

  - S37's "S06's 886 rows pass iff x <= 3" referred to S06 alone.
  - Thresholds come from `screen_test.py:upper`.
* **cov12b B5 under D13 [D].** Credited per review-13 R138: at least 73 s on the local clock (assuming redirects precede dispatch), 80.267-81.491 s to the timed start under the stable offset. The raw +27.369 s mixes clocks. I asked cov12b to keep the bracket record, report raw and bounded margins side by side, and label the 76.24% figure as a timed-span estimate.
* **Integration facts for the phase-13 product [V].** Source: a read-only survey of this checkout plus my checks. Every cited selection and tuning file is identical to develop.
  - **Every candidate edit can be applied at run time.** All 20,258 revealed phase-12 rows (P01-P16, S01-S04) sit on kernels whose serialized `internal.gsu` is true. The library therefore accepts a custom GSU for them at run time: the check is at `ContractionSolution.cpp:5894` and the flag is set at `msgpack/SolutionState.cpp:1767` from `SupportUserGSU`.
    - The research binds only such kernels, so this describes the covered envelope, not the library.
    - Library-wide, under `Logic/asm_full/aquavanjaram/gfx942` (679 YAMLs): 182,923 of 240,305 solution entries carry `SupportUserGSU: true`; `SupportCustomWGM` is false on 80 of 240,276.
  - **The research timing uses the library's mechanism.** The research launches T as the incumbent code object with edited kernel arguments: GSU, workspace and grid, plus the PostGSU helper for GA2. In S06's job commands, S and T share the kernel hash and differ in the kernarg hash and the helper launch. That is the library's custom-GSU mechanism.
  - **Verification needs no rebuild.** `hipblaslt-bench --api_method cpp --algo_method index --solution_index N --splitk G [--wgm W]` (`clients/bench/src/client.cpp:530-536,721-727`).
  - **Delivery has no slot for an edit today.** Tuning-file rows carry solution_index, solution_name and kernel_name, with no GSU or WGM column (`TuningCacheStore.cpp:405-512,626-628`). A verified GSU edit can be delivered only by:
    - `hipblaslt_ext::GemmTuning` split-K, per call on the application side;
    - a GSU/WGM column in the tuning row (a small library change);
    - a logic patch (`ExperimentalLibrary.py patch-logic --where ... --set GlobalSplitU=...`, with `--matched-pair` for the A/B), which needs a rebuild.
  - **Origami ranks whole configs today.** Prediction rows call `origami::rank_configs` (`PredictionLibrary.hpp:381`), and Origami picks WGM and Stream-K parameters at launch. No hook takes an edit delta. `model12/pricing.py` marks its output deployment=False by policy.
* **Reading [H].**
  - For GSU edits, the hybrid's verify step can run on the shipped library without a rebuild. Delivery needs either the tuning-row column or logic patches.
  - The first phase-13 milestone would be label equivalence between the research launch and the library's custom-GSU path, on exposed rows.
  - Feeds the 15:30 proposal; nothing here is a held-out result.

## 2026-12-18 09:24 PST - S39: E1 preregistered: does the shipped library's split-K path reproduce the research labels? (the product's verify step) [D]

* **Why [H].**
  - S38 found every revealed edit expressible at run time. The hybrid product would verify candidates with `hipblaslt-bench --api_method cpp --algo_method index --solution_index N --splitk G`.
  - If that path reproduces the research labels, phase 13 verifies on the shipped library with no rebuild. If not, it keeps the research launcher.
  - This is exposed rows and a measurement-path check, with no forecast. It is auto-enablement work for idle pool lanes after SG2, not filler.
* **Population [D].**
  - Only revealed pool rows from P01-P16: one node class with the labels, and no Slurm rows, so SKUs and machines never mix.
  - All 136 resolved gains (129 removals, 7 additions).
  - In each (direction, GA) cell, as many resolved losses as gains, drawn without replacement with `random.Random(12010)` from that cell's resolved losses in batch order, then plan order.
  - 272 pairs in total.
* **Measurement [D].**
  - One S/T pair per row on a pool lane. S is the incumbent's solution index on the library's default path, with no split-K override. T is the same index with `--splitk <edited>`, and `--wgm` is not used.
  - Each side's kernel name comes from `--print_kernel_info`, with the GSU applied:
    - S must match the research symbol and natural GSU;
    - T must use the same code object;
    - the helper kernel is recorded.
  - The build commit, ROCm version, node, PCI device/revision and power cap are recorded.
  - The bench flags and the sample are frozen and pushed before the first E1 timing, and the 60 s rule applies.
* **Primary [D].**
  - Sign agreement between bench ln(T/S) and the research label, over all 272 rows.
  - Every refused, failed or identity-mismatched row counts as a disagreement.
  - Pass iff the exact one-sided 97.5% lower bound is at least .90, which means at least 255 of 272 agree.
* **Secondary, descriptive.**
  - Agreement on gains and on losses separately.
  - The median |ln(T/S) bench - ln(T/S) research|.
  - Refusals (expected 0).
  - Helper identity against the research helper. The 346 `different_helper` rows are the known risk (R133).
* **Reading [D].**
  - Pass: phase 13 verifies through the shipped library.
  - Fail: it verifies with the research launcher, and the delivery format must reproduce that launcher's exact arguments.
  - Either way E1 is not a held-out test of the graph.
* **Owner and schedule.**
  - sweep12p runs it on pool lanes after SG2's timing, never ahead of it, and reports by 13:30.
  - ga2r12's two H1 lanes keep their claim.

## 2026-12-18 09:28 PST - S40: E1 pinned further before any dispatch, per review-13 R141 [D]

* **Loss draw [D].**
  - One `random.Random(12010)` instance is used across the cells.
  - It takes one `.sample(cell_losses, k = cell gains)` per cell, with cells in sorted order: add GA2, add GA3, remove GA2, remove GA3.
  - Each cell's losses are listed in batch order (P01-P16), then plan order.
  - The resulting loss set is R141's `b12ea63e990f`: SHA-256 of the sorted IDs joined by LF, no final LF.
  - Cell counts (gains/losses available, verified by R141): remove GA3 35/320, add GA3 4/5,516, remove GA2 94/692, add GA2 3/8,413. That gives 136 gains plus 136 losses.
  - Unsupported wires stay in the sample. The gains include one X4e row and one X3f row; if the library path cannot run a row, it counts as a refusal and is never replaced.
* **Identity witness [D].**
  - A row counts as matched only if a D27-style untimed witness of the library launch matches the research packets on both sides. The witness covers:
    - problem, strides, scales and epilogue;
    - code-object bytes;
    - normalized kernel arguments, grid and workspace;
    - helper sequence and arguments.
  - Kernel names, a numeric solution index or the requested GSU are not launch evidence (`clients/common/include/testing_matmul.hpp:8429-8473`).
  - Without the witness, E1 is reported as "not feasible", not as a sign result.
* **Order, ties, refusals [D].**
  - Dispatch is in ascending case-ID order.
  - A bench ln(T/S) of exactly 0 counts as a disagreement.
  - Refused, failed and unwitnessed rows are disagreements in the primary. In the magnitude secondary they are missing, and the count is reported with the denominator.
* **Scope [D].** The 255/272 bar is a benchmark rule for this enriched sample. It makes no claim about library prevalence and no transfer claim to unresolved rows.

## 2026-12-18 09:31 PST - S41: SG2 revealed and replayed exactly: P1+S fails the sign primary; D29 and D29c pass; a no-fit structural queue matches P1 post hoc [V, M, H]

* **SG2 primary [V, M].** P1+S vs always-slower: -.002 [-.007, +.003]. It made 9 calls (2 wins, 4 losses, 3 unresolved); precision .2222, recall .0286 of 70 resolved gains among 1,000. **It fails all three gates.**
  - Paired P1+S - P1: raw +2, +.002 [-.011, +.015], inconclusive.
  - Magnitude secondary, P1+S - P1: +.0686 [+.0501, +.0824], **worse** (median |ln| .1745 vs .1059).
  - All of these match sweep12p's `7184d9e88af` score exactly. The tool, `tools/steer12/sg2_replay.py`, was committed at 09:26:52, before the reveal.
* **Descriptive.**
  - P1 alone on SG2: 58 calls (23 wins, 27 losses, 8 unresolved); -.004 [-.018, +.010]; precision .397, recall .329. It would not pass a sign gate either.
  - Median |ln| errors: P1 .1059, F0 .1349, zero .4038. P1's magnitude skill holds on fresh rows.
  - Timing: 1,000 pairs in 71 s on 8 lanes (sweep12p).
* **D29 [M], PASS.** P1's top half holds 70/70 resolved gains, interval [1.0, 1.0]. The bootstrap only resamples the observed support (R146). P1's top 30% also holds 70/70.
* **D29c [M], PASS.** At a 20% budget P1 captures 67/70 (.9571) against area's 30/70 (.4286): +.5286 [+.4110, +.6462]. Gain-size share at 20%: P1 .977, area .425.
* **Limit [V, post hoc; R145-R147, my check].**
  - The gains sit almost entirely at natural GSU 2: 68 / 2 / 0 for g = 2 / 4 / 8.
  - A no-fit structural queue (natural GSU ascending, then M*N ascending, then plan order) captures 68/70 at 20% and 70/70 at half. At 5% and 10% it beats P1: 29 vs 19 and 48 vs 44.
  - Within g = 2, P1 leads at 81 rows (54 vs 37) but not at 40 (25 vs 26).
  - On the exposed sweep removals the same queue compares with P1 as follows:

    | Population | Gains | Budget | Queue | P1 |
    |---|---:|---|---|---|
    | GA3 removals | 52 | 5 / 10 / 20 / 30% | 16 / 26 / 41 / 45 | 5 / 14 / 37 / 43 |
    | GA2 removals | 139 | 5 / 10% | 23 / 43 | 37 / 57 |
    | GA2 removals | 139 | 20 / 30% | 91 / 118 | 82 / 111 |

* **Reading [H].**
  - The graph is still a poor gate: SG, SG2, and P1's sweep calls winning 37 of 437.
  - As a screen, D29 and D29c confirm on fresh rows that P1 ranks GA3 removal gains far above random and above area alone. But a simple structural queue does as well post hoc. The graph is not shown to be necessary for screening, and no time-savings figure beyond the measured concentration follows.
  - The graph's measured value is magnitude: P1 beats zero in every batch and beats F0 on SG2. Phase 13 must preregister the screen against the structural queue.
* **Coverage [V].** SG2 adds 1,000 distinct held-out incumbents, with zero overlap through P16/S09 (sign12 G3a). Pool union 36,829 (sweep12p) + Slurm 4,800 = **41,629** distinct first passes. Files stay at 155/859, since SG2's 36 files were already covered.

## 2026-12-18 09:34 PST - S42: Exact coverage envelope recomputed (704 uncovered files by first reason) [V]

* **Tool.** `tools/steer12/envelope.py` takes cov12's residual census (716 files uncovered at its time, each with a first reason) and removes the files that sweep12p's `coverage.json` now counts. That leaves 155/859 covered and 704 uncovered.
* **Covered since the census (12):** exhausted 6 (C3), X3 Equality 4 (P15), unreleased multiple-key-guards 1 (P16), no_P1_binding 1.
* **Uncovered, by first reason (704):**
  - FreeSize, never the exact incumbent, 195;
  - different CU count, 180: 38 CU 21 and 152 CU 7 match partition modes; 80 CU 70, 20 CU 32, 228 CU 30 and 64 CU 20 need other SKUs;
  - Stream-K not static, 100;
  - side outputs, 98: amax 33, auxiliary E 20, fp8 gradient B 16, X3 additional output 12, gradient B 6, gradient D 5, gradient A 4, fp8 E 2;
  - other ABI, 42: converted MFMA 12, c32 9, c64 9, not strided-dense 8, int8 destination 4;
  - unreleased, 46: matrix_or_workgroup 18, multiple key guards 16, allocation bound 5, split schedule 4, three singles;
  - experimental selector, 16;
  - exhausted, 10;
  - X3 Equality with no matcher, 9;
  - others, 8.
* **Still open today.**
  - cov12b's B6, auxiliary E: up to 20 files, plus fp8 E 2, if the E service passes its untimed gate and a held-out panel is timed.
  - The Slurm unreleased offer: +1.
  - Nothing else in this list can bind under phase-12 rules.

## 2026-12-18 09:44 PST - S43: E1 conventions pinned before timing (R156); S05 replayed (+3 files); sign12 DONE verified [D, V]

* **E1 feasible [V].** This is sweep12p's untimed proof (`41b7cf0ad45`), reproduced by review-13 R156.
  - The bench client and host libraries come from the research's pinned release roots: 22 roots, one per release, never a flat directory. On ROCm 7.2.0 a hooked loader (`e1_trace.cpp`) witnesses module bytes, symbol, grid, workgroup, workspace, normalized arguments and the helper sequence.
  - 272/272 static archives match. The systematic untimed gate pass runs on lane 0.
  - It tests the bench/API split-K path on pinned images. It says nothing about the installed binary distribution.
* **E1 timing conventions [D].** These were pinned before any E1 timing, adding to S39/S40 per R156. sweep12p freezes the exact flags and its observer and job hashes alongside them.
  - Each side gets 5 fresh bench invocations with identical frozen flags. A side's time is the median of the 5 reported per-call mean times in µs, at the full printed precision.
  - The row value is ln(T/S) of the two medians. With 5 invocations there is no even-count median.
  - If any invocation fails or is incomplete, the pair counts as a failure: a disagreement in the primary and missing in the magnitude secondary.
  - The per-side SD of ln over the 5 invocations (n-1) is descriptive only.
  - Scales are pinned as ABI mode, slots and aliasing only, not device values (`client.cpp:570`).
  - Before timing, both resolved library paths must match their hashed paths. Python optimization is rejected, PCI device/revision and power cap are kept, and the untimed witness, not the timed launches, is what gets reported.
* **S05 [V].** 12 Equality GA2 additions on the M3000108 node (`ae9e5ea847de`, 0x74a1 rev 0x00, 750 W), seed 12205.
  - P1 - zero: -.33818 [-.42691, -.18896], pass. This matches sweep12s's `752a47e810c` exactly.
  - No gain calls; all 12 rows resolved slower.
  - Its 3 logic files are new (Equality, Alik_Bljk), so **files are now 158/859** and kernels 41,641.
  - D29b alone: n 12, 0 gains; it counts in the alternate-node group.
* **sign12 DONE [V].** My finalize replica: `origin/pt/codex-sign12 tip=3518f656c8d contains_old_base=no host_hits_in_history=0`.
* **review-13 R153-R158 acknowledged.**
  - B6 was rejected. B7 is prospective; the 22 auxiliary-E files are a gross ceiling, not an offer, and are counted once with no E credit.
  - ga2r12's H2a is a phase-13 contract; no fresh access happens in phase 12.
  - S08's gate (160) and S05's seal at 09:40:46 are witnessed. D28b needs both forecast hashes before timing (S08 frozen at `458dc16c6bb`).

## 2026-12-18 09:45 PST - S44: S06 replayed exactly; D28 at its decisive value unless more X1 rows publish; D29b on course [V, M]

* **S06 [V].** 886 X1 GA2/GA3 additions on the M3000108 node (`ae9e5ea847de`, 0x74a1 rev 0x00, 750 W), seed 12206.
  - P1 - zero: -.34801 [-.37848, -.31812], pass.
  - This matches sweep12s's `a39547080f9` exactly.
  - 33 files, none new. Kernels: 41,641 + 886 = **42,527**. Files: 158/859.
* **D28 [M].** S06 is the only eligible batch, since X1 is exhausted after it. The rows are 674 X1 scalar fp8/bf8 GA2 additions, registration pushed 08:54:31, after the 08:51:38 boundary.
  - F2+GA3 - P1: **-.04935 [-.06063, -.03764]**, seed 12298, upper bound below 0.
  - Medians: F2+GA3 .1346, P1 (= F0 here) .1839, zero .5383.
  - Both arms make 6 gain calls, and all 6 are losses.
  - It matches sweep12s exactly. The status stays "descriptive" until the 15:00 rule (the last confirmed publication at or before 15:00). It becomes decisive then unless further eligible X1 rows publish, and none are queued.
  - The exposed premise was -.046 on S01/S03/S04; it replicated on fresh rows.
* **D19, S06 batch [V].** n 13 long GA3 rows: F2+GA3 - Fp8 -.01397 [-.06615, +.05313]. Descriptive. The decisive test stays the cumulative one per node at 15:00, seed 12299.
* **D29b so far [V].** S05 + S06 on the alternate node: n 898, 0 resolved gains, exact 97.5% upper bound .00410. The pass needs at most 3 gains at n 898 and at most 4 at 1,100. The group also takes S08/S09 if they are timed and published by 15:00.
* **Pool [V].** Sampled inactivity 06:07:46-09:44:05 is 74.22% (200 samples); since 07:05 it is 72.05% (146 samples). The pool is supply-bound. The next real pool work is E1 (untimed gate pass running on lane 0), the P17 digit-b singleton and ga2r12's H1.

## 2026-12-18 09:46 PST - S45: E1 invocation order pinned before timing (R161) [D]

* **Invocation order [D].** For each row, run 10 fresh processes on one lane, alternating S, T, S, T, ... five times each, starting with S. Rows go in ascending case-ID order.
  - Warm/hot counts and flags are the frozen bench flags sweep12p publishes with its observer and job hashes before the first timed pair.
  - An error, timeout or nonzero exit in any of the 10 makes the pair a failure, under the S43 rule; there are no retries.
* **What this supersedes.** S43's 5-per-side median ln ratio replaces the four paired log ratios proposed in `41b7cf0ad45`.
* **Review status.** review-13 R161 independently replayed the first 112 case IDs: 224/224 arm captures and 82 helpers matched, and five negative controls were rejected. Module hashes were compared against the receipts, not reread off-node.

## 2026-12-18 09:47 PST - S46: Cumulative D19 computed descriptively from current publications; panel_replay concatenates panels [V]

* **Tool [V].** `tools/steer12/panel_replay.py` now takes `PANEL[,PANEL...]` and concatenates rows in the order given, in plan order within each panel. Single-panel results are unchanged: S04 -.34720 and its D19 batch -.04754 reproduce.
* **D19 if the cutoff were now [V, descriptive].** These use the S18/S21 eligibility: X1 scalar fp8/bf8 GA3 additions 1->2, S F0 >= 262,144 cycles. Order is batch, then plan.
  - Pool, P01-P16 (seed 12199): n 779, F2+GA3 - Fp8 -.05257 [-.06126, -.04278]. Median errors: F2+GA3 .0504, Fp8/P1 .1029, zero .0673.
  - Slurm node `ae9e5ea847de`, S01-S06 (seed 12299): n 263, -.04039 [-.06058, -.02775]. Median errors: F2+GA3 .0544, Fp8/P1 .0948, zero .0772.
  - No queued batch adds eligible rows: P17 is a B3 singleton, and S08/S09 are X3f GA2. These values decide at the 15:00 publication unless sweep12p or sweep12s publish a different eligible set or order, in which case theirs is replayed.
  - On these long rows F2+GA3 also beats zero, which Fp8 does not. That is the LK refinement holding on 1,042 more fresh rows.

## 2026-12-18 09:52 PST - S47: S07 moves to the idle pool if it is still pending (D30) [D]

* **Why.** S07 is 160 fresh X3f GA2 additions in 2 covered files, frozen and bound to the inv03 node. It has been pending more than 45 minutes, with a start estimate of December 19, so it cannot run in phase 12. The pool has been idle since SG2 for lack of held-out supply.
* **D30 [D].**
  1. sweep12s cancels **only its own** pending S07 job (68908490), and only if it is still pending at cancellation. If it has started, S07 stays where it is and nothing else in this item happens. sweep12s records the scheduler state before and after, revokes the S07 registration in a commit, and hands the 160 rows to sweep12p. Nothing is resubmitted on Slurm.
  2. sweep12p registers them as pool batch **P18** under D18, on the pool node class (M3000100, 1002:74a9:00, 750 W). The usual steps apply:
     - all D27 untimed gates;
     - a fresh freeze of the same frozen methods: P1 primary, F0, zero, and both fabric arms if the release carries them;
     - the commit and push before timing;
     - D13 on both clocks;
     - primary seed 12118.
     The S07 forecasts are not reused unless they are byte-identical and re-pinned in the P18 freeze.
  3. P18 is a normal sweep batch: P1 - zero primary, gain calls descriptive.
  4. D28b stays as preregistered: Slurm X3f rows per node, now S08 + S09. P18's fabric arms are descriptive only and never pooled with the Slurm node.
  5. Kernels counted: +160 first passes if timed. Files: +0.
* **Pool order.** E1 on lane 0 continues untouched. P18 may use lanes 1-7, or run after E1; sweep12p chooses. ga2r12 H1 keeps its 2-lane claim.

## 2026-12-18 09:55 PST - S48: E1 failed by execution error before any measurement; E1b authorized with corrected argv [V, D]

* **E1 outcome [V], per review-13 R169.**
  - The frozen bench argv (`cffb94d4e9c`) passed `--use_gpu_timer 1`. That option is a switch and takes no value (`clients/bench/src/client.cpp:711-713`, `bench/include/program_options.hpp:372-377,483`), so `1` was rejected with "Option 1 is not defined" and exit 255.
  - Every pair failed on its first S invocation, and nothing was timed. The untimed gate never exercised the timed argv.
  - Under S39/S43/S45 every pair counts as a failure, so **E1 fails as preregistered, by execution error**. This says nothing about the library's split-K path, sign agreement or prediction quality. The logs and the 272 denominator are kept.
* **E1b [D], a separate prospective record, not a repair of E1.**
  - The same 272 rows, loss set `b12ea63e990f`, ascending case-ID order and alternating 5+5 fresh processes per row.
  - The same median-ln convention, failure rules (no retries) and threshold (at least 255/272).
  - The only change is the argv: a bare `--use_gpu_timer` switch. The flags are otherwise as frozen.
  - Before any E1b timing, sweep12p freezes and pushes:
    - the corrected argv;
    - one untimed interceptor run of the **exact timed argv** for both arms of a sample, as the witness that the command parses and launches the witnessed modules;
    - a new freeze record distinct from E1's.
  - No E1 output is reused, since none exists. The report deadline stays 13:30.
* **D30 [V].**
  - sweep12s revoked the unstarted S07 at `636c5b23592` (09:53:47).
  - P18 takes the ordered 160 rows: packet bytes `0d0813278e0b`, kernel bytes `00c72e58d978`, 16 repeats, no redraw. It is re-gated and repriced on the pool with seed 12118.
  - S07 stays excluded from every other draw, and P18 enters neither D28b nor D29b (R168).

## 2026-12-18 09:58 PST - S49: S08/S09 replayed exactly; D28b leans to non-replication; D29b group complete at n 1,100 with 2 gains [V, M]

* **S08 and S09 [V].** 160 and 42 X3f native-f32 GA2 additions on the M3000108 node (`ae9e5ea847de`).
  - S08, seed 12208: P1 - zero -.41781 [-.60970, -.28033], pass.
  - S09, seed 12209: P1 - zero -.44444 [-.69358, -.25821], pass.
  - Both match sweep12s's `208b7a99147` exactly. No new files. Kernels: 42,527 + 202 = **42,729**.
* **D28b [M, final only at 15:00].** Eligible rows (FB's predicate) are all 202, in S08 then S09 order, seed 12296.
  - F2+GA3+fabric - F2+GA3: **-.00483 [-.02118, +.00138]**. The upper bound is not below 0, so the fabric edge does **not** replicate on the second machine stratum on current publications.
  - Median errors: fabric .0709, F2+GA3 (= P1) .0757, F0 .2253, zero .5077.
  - Per batch (sweep12s, descriptive): S08 -.01772 [-.02462, +.00056]; S09 +.00364 [-.01937, +.01631].
  - The edge is active on 107/160 and 30/42 rows (R159). FB's pool pass (-.0104) stands as a single-stratum result.
  - Unless the 15:00 publication changes the eligible set, this decides D28b as a failure to replicate. The fabric edge would then stay pool-only evidence and not enter the phase-13 forecaster without another fresh test.
* **D29b [M, final only at 15:00].** The alternate-node group is now complete: S05, S06, S08, S09, n 1,100 rows with a non-null resolution.
  - 2 resolved gains, both from the X3f batches. Rate .00182, exact 97.5% upper bound **.00655 < .01**, so it **passes** (at most 4 are allowed).
  - inv03 had no rows, since S07 was revoked (D30).
  - Unless the 15:00 publication changes the rows, this supports dropping additions from the product's screen by default.

## 2026-12-18 10:13 PST - S50: 09:57 check-in ACK; D31 (no HOLD while E1b runs) and D32 (E1b keeps its 16 pairs, P18 first, then E1b resumes at pair 16); the pool idles for lack of supply; Q1 pre-specified [D, V]

* **ACK, Orchestrator check-in 09:57 [D].** cov12 and sign12 are merged at `e08c461685e`; disk is 71 GB.
  - **Directive 1 (pool).** See D31 and D32 below. The order is: P18 timed now; then the E1b continuation; ga2r12's H1 alongside E1b on GPU 2 or 3; then P17 (cov12b's E offers).
  - **Directive 2 (the alternate cluster's idle node).**
    - S08 and S09 ran on the alternate node at 09:55 and were revealed at 09:57 (S49), so the pending state in the snapshot has resolved.
    - sweep12s holds no further supply. S29/S32 released its unclaimed supply to the pool, and S07 was revoked to P18 (D30). So there is no real uncovered or X3f work for that node, and none is invented.
    - burst12's D21 cannot move there. D21b binds M3000100 (burst12 C36). The alternate node reports M3000108 in every S01-S09 receipt.
  - **Directive 3 (cov12b).** Relayed at 10:08: the last offer window closes at 12:00, then the per-family blocker list becomes the phase-13 handoff.
  - **Directive 4.** Noted. Of the 180 CU-count files, 28 match MI300X partition modes (CU 38: 21 files; CU 152: 7 files). The other 152 need CU counts no MI300X mode gives (CU 80: 70; CU 20: 32; CU 228: 30; CU 64: 20).
* **Why the pool idles [V]: supply, not capacity.**
  - sweep12p has had no eligible 0-7 first-pass inputs since P14 (its `p14-plan.json:history.remaining`). P15, P16, SG2 and P18 came from released or transferred rows. sweep12s makes no Slurm resubmissions.
  - The remaining preregistered GPU work is E1b (256 pairs x 10 bench invocations on one GPU, about 19 s per pair), P18 (160 pairs + 16 repeats), P17 (at most 4 offers) and H1 (one chunk of at most 270 s). That is roughly 1.5 GPU-hours.
  - Under the no-filler rule, sampled inactivity stays high until coverage engineering unlocks new files: FreeSize 195, CU 180, Stream-K 100 and outputs 98 (S42). That is phase-13 product work.
  - Pool sampled inactivity 06:07:46-10:08:25: 75.50% (222 samples); since 07:05: 74.03% (168 samples). Slurm: no coverage-sweep job has run since 09:45:54 (watcher).
* **D31 (10:08, to sweep12p and ga2r12) [D, V].** This adopts R174.
  - Verified: `tools/eval12/transfer.sh` timed creates `~/pt-locks/pool/HOLD` and then waits up to 620 s for all 8 GPUs. `tools/sweep12p/e1_time.py:capture` stops a window when HOLD appears or after 184 s. `tools/sweep12p/e1b_run.sh` then fails its `wc -l` window check and cannot resume a partial window.
  - So no HOLD may be created while `e1b_run.sh` runs.
  - ga2r12's H1a capture checks HOLD but never creates it (`tools/ga2r12/pool.sh:11`), and uses one GPU, 2 or 3, for at most 270 s. It may run alongside E1b. For H1's "outstanding priority work" rule, E1b on GPU 0 does not count.
* **D32 (10:11, to sweep12p) [D].** sweep12p reported at 10:09 that E1b stopped after 16 complete pairs.
  - Windows [0,8) and [8,16) are complete: all 160 slot exits 0, log hashes matched, `time.jsonl` SHA-256 `254ca84bfc3a...`.
  - The local controller ended without a receipt. No HOLD or 184 s break is established as the cause (R177).
  - **Decision.**
    - The 16 pairs stand as E1b data. P18 timed runs now, since nothing else is running.
    - E1b then resumes with `e1b_run.sh 16 272`. The frozen tool takes FIRST as an argument and runs its setup only for FIRST 0.
    - The seal, roster, order, flags, timing code (including the 184 s break and the 275 s pool timeout), scorer and threshold are unchanged.
    - Two operational amendments are pushed before any further timing:
      1. Windows of 4 pairs. Window [8,16) used 149.184 s of the 184 s budget.
      2. A detached local controller with an exit receipt.
    - An untimed dry check must show that the remote precondition accepts FIRST 16.
    - No pair is re-measured. No S/T value from pairs 0-15 is parsed before the run ends.
    - Any further stop ends the run. Completed pairs are then reported descriptively, with no E1b primary verdict.
    - A bench refusal or nonzero exit inside a pair still counts as a disagreement (S39). The report is due at 13:30, as before.
* **Correction [V].** S41's exposed queue table, like S34's screen table, ranked pool and Slurm rows together (P01-P15 with S01-S04: 191 removal gains, 139 GA2 and 52 GA3). Those are labels from two machines in one queue. The verdict will use per-machine figures from Q1 instead.
* **Q1, pre-specified before computing [D]: P1 against the structural queue per machine, on exposed removals.**
  - The tool is `tools/steer12/queue_check.py`. It is committed in this push and has not been run.
  - Strata, never pooled:
    - pool P01-P16, using `pNN-release.json` P1;
    - SG2, reported apart;
    - the alternate Slurm node S01-S06, S08 and S09, using `sNN-prices.json` predicted_delta.
  - Rows: removals (natural > 1) with a non-null resolution.
  - Rankers:
    - P1 ascending;
    - queue: natural GSU ascending, then M*N ascending;
    - area: M*N ascending, as the reference.
    - Ties go by input order.
  - Budgets: 5, 10 and 20%, with k = max(1, round(b*n)). The output is gains captured and precision, per stratum and per GA.
  - Interval: a paired row bootstrap of the P1 - queue share at 10%, `random.Random(12011)`, 10,000 draws, 2.5 and 97.5 percentiles.
  - Reading: lower > 0 means P1 ranks better on that machine; upper < 0 means the queue does; otherwise no difference is detected.
  - Q1 is descriptive only. Every row is exposed, and most were already seen in the pooled S41 view. It informs the verdict's ranker statement and leaves phase 13's fresh preregistered screen test (ga2r12 H2a) as the deciding test.

## 2026-12-18 10:15 PST - S51: Q1 run, per machine: P1 does not out-rank the no-fit structural queue on GSU removals anywhere; P18 replayed exactly (-.542) [V, H]

* **Q1 [V; exposed, descriptive].** `python3 -B tools/steer12/queue_check.py`, run after the 10:14:00 push of `5e7c0c3e9c4`. Gains are captured among removals (natural GSU > 1, non-null resolution). The interval is a paired row bootstrap at 10%, seed 12011.

  | Stratum | Removals / resolved gains | 5%: P1 / queue / area | 10%: P1 / queue / area | 20%: P1 / queue / area | P1 - queue share at 10% |
  |---|---|---|---|---|---|
  | pool P01-P16 | 1,183 / 129 | 23 / 28 / 12 | 53 / 52 / 25 | 78 / 90 / 56 | +.0078 [-.0901, +.0794] |
  | pool SG2 (fresh at its reveal) | 1,000 / 70 | 19 / 29 / 6 | 44 / 48 / 15 | 67 / 68 / 30 | -.0571 [-.1892, +.0972] |
  | alternate Slurm node S01-S06, S08, S09 | 306 / 62 | 7 / 11 / 4 | 18 / 21 / 9 | 32 / 42 / 21 | -.0484 [-.1940, +.0370] |

  - **By GA, gains captured at 5 / 10 / 20%.**
    - Pool GA2 (94 gains): P1 29/41/60, queue 16/33/63.
    - Pool GA3 (35 gains): P1 4/10/25, queue 10/19/29.
    - Slurm GA2 (45 gains): P1 10/15/21, queue 7/15/28.
    - Slurm GA3 (17 gains): P1 0/4/5, queue 3/7/11.
  - **Precision of the top 10%.** P1: .449 pool, .440 SG2, .581 Slurm. Queue: .441, .480, .677.
  - **Reading [H].**
    - On no machine does P1 rank removal gains better than the queue: every 10% interval contains 0. At 20% the queue captures more than P1 in all three strata.
    - P1 leads only on pool GA2 at the 5-10% budgets.
    - Both are far above area alone.
    - So the graph is not needed to choose which removals to verify. Its measured value lies elsewhere: magnitude, where P1 beats zero in every batch (P18 below) and F0 on SG2 and P18, and pricing edits that have no structural ordering.
    - All of this is exposed data. Phase 13's fresh, preregistered screen test (ga2r12 H2a) decides.
* **P18 [V].** `panel_replay.py origin/pt/codex-sweep12p graph/codex-sweep12p p18 P1 zero --seed 12118` gives P1 - zero -.54240 [-.60296, -.33055]. This is exactly sweep12p's `p18-score.json`, and it passes.
  - Rows: 160 X3f GA2 additions, S07's transferred rows on pool lanes 1-5, timed 10:11:50-10:12:21.
  - Errors: median |ln| P1 .0916, F0 .2419, zero .6340. F0 - P1 +.150 [+.106, +.189].
  - Sign calls: P1 made 5 gain calls and F0 made 9, all losses. There are 0 resolved gains in 160 additions. D19 n 0.
  - Coverage: the pool union is now 36,989 kernels in 155 files (sweep12p), and P18's two GridBased files were already covered. **Kernels 36,989 + 5,900 = 42,889; files stay 158/859.**
* **Pool [V].** P18's HOLD cleared at about 10:12:21. The E1b continuation [16,272) started under D32 (`51f0d7069f1`, 10:12:47). P17 is registered (`03ab9663035`, 10:14:02) for the three B8 E offers; its D/E gate runs without HOLD, and its timing waits for E1b (D31).

## 2026-12-18 10:18 PST - S52: 15:00 replay script fixed in advance; per-machine sign-call totals through P18/S09 [V]

* **`tools/steer12/final1500.sh POOL_REF SLURM_REF` [V].** This runs the five decisive replays exactly as preregistered:
  - D19 pool (seed 12199);
  - D19 Slurm node (12299);
  - D28 (12298);
  - D28b (12296);
  - D29b on the alternate node.
  It refuses to run if a listed label file is missing at the given ref. At 15:00 it runs on the last confirmed sweep12p and sweep12s publications at or before 15:00.
  - Dry run on the current tips (pool `06521665499`, Slurm `9341479d126`) reproduces S44-S49 exactly:

    | Test | Result | Pass |
    |---|---|---|
    | D19 pool | -.05257 [-.06126, -.04278] | yes |
    | D19 Slurm node | -.04039 [-.06058, -.02775] | yes |
    | D28 | -.04935 [-.06063, -.03764] | yes |
    | D28b | -.00483 [-.02118, +.00138] | no |
    | D29b | 2 / 1,100, upper .00655 | yes |

  - No queued batch is eligible for any of these: P17 holds cov12b's E offers, and R168 keeps P18 out of D28b and D29b. So the 15:00 values will equal these unless an unexpected eligible publication appears. Such a publication would be replayed as published.
* **Sign-call totals, per machine [V; exposed].** `sign_cells.py` now takes explicit batch lists and adds per-site rows. Run: `--pool-list p01,...,p16,p18 --slurm-list s01,...,s06,s08,s09`. P16 is a declared singleton and is excluded. A call is a P1 gain call.

  | Scope | Calls | Wins | Losses | Unresolved | Precision | Resolved gains |
  |---|---:|---:|---:|---:|---:|---:|
  | Pool | 329 | 21 | 262 | 46 | .064 | 136 |
  | Slurm node | 129 | 17 | 99 | 13 | .132 | 67 |

  - Additions take 376 of the 458 calls and win 4.
  - Removal calls win 19/54 on the pool and 15/28 on the Slurm node.
  - These supersede the earlier pooled "37 of 437".

## 2026-12-18 10:21 PST - S53: H1 waits for E1b's end, then P17; envelope recomputed with Slurm files (158 covered, 368 in scope); repeat labels reproduce [D, V]

* **H1 [V, D].**
  - ga2r12's frozen `control.py:run` refused at 10:16 with "no idle builder lane". It made no sample, lock or GPU command (`da0d410076c`).
  - The frozen probe (`orchestration/ptpool.sh:probe idle`) counts a GPU idle only at 0% use with no KFD owner. While E1b's bench processes run, the probe finds no idle lane; the watchdog saw KFD present in 8 of 10 samples between 10:10 and 10:20.
  - Decision (10:20, to both): H1 makes one attempt when sweep12p posts E1b's end. sweep12p starts P17 timed (HOLD) no earlier than 6 minutes after that, unless H1 has finished or refused sooner.
  - Neither tool changes, and there is no retry loop.
* **Envelope [V].** `tools/steer12/envelope.py` now unions sweep12s's `coverage.json:files` (146 files) with sweep12p's (155). The union is 158; 3 files are Slurm-only (S05's Equality files). `--slurm none` reproduces S42's pool-only 155.
  - **Outside the default MI300X SPX incumbent set: 491 files.**
    - FreeSize 195: never the exact top-1.
    - Stream-K 100: skipped by default selection.
    - Experimental selector 16.
    - CU count 180.
  - **In scope: 368 files.** 158 are covered (42.9%). The 210 left are:

    | Reason | Files |
    |---|---:|
    | Side outputs | 98 |
    | Unreleased | 46 |
    | Other ABI | 42 |
    | Exhausted | 10 |
    | Others | 8 |
    | X3 Equality with no matcher | 6 |

  - Since the census, 15 files have been covered: Equality matcher 7, exhausted 6, multiple key guards 1, no P1 binding 1.
* **Repeat reproducibility [V; exposed, descriptive].** Some sweep rows carry a second, independent paired measurement ("repeat") from the research harness. Labels with a resolution were counted from P01-P16, P18 and S01-S09.

  | Machine | Gains confirmed | Non-gains confirmed |
  |---|---|---|
  | Pool | 16 / 16 | 1,553 / 1,569 |
  | Slurm node | 3 / 3 | 595 / 598 |

  - Repeat rosters are part of the registered plans (for example P18 kept S07's original 16-repeat roster). I have not checked each batch's selection rule, so read this as descriptive.
  - So at research precision a measured sign is a stable label, and the sign problem lies in prediction, not measurement. The 19 gain repeats are few; E1b tests the library path.

## 2026-12-18 10:47 PST - S54: D33 keeps the pool free of HIP processes until E1b exits; S53 H1 diagnosis corrected [D, V]

* **Observation [V].** cov12b's b9g correctness gate (`b15be1243d9`: metadata M3000100, eight 750 W lanes, no time labels) ran on the pool during E1b.
  - My samples show 1-4% use on all eight GPUs at 10:38:23-10:40:36, and a KFD owner on GPU 7 at 10:41:41.
  - E1b kept running: GPU 0 has its KFD owner again from 10:42:47.
  - E1b's continuation passed every window so far.
* **Risk [V].** Each E1b window opens with `"$pool" gpus | grep -qx 0` (`tools/sweep12p/e1b_run.sh`), so GPU 0 must read 0% use with no KFD owner. Under D32 any further stop ends E1b.
* **D33 (10:46, to cov12b, ga2r12 and sweep12p) [D].** Until sweep12p posts E1b's exit:
  - Nobody starts a HIP process on the pool: no gate, blind run, probe or trace.
  - Read-only `rocm-smi` and CPU work stay fine.
  - After the exit, H1 goes first (six-minute priority), then P17, then any further gate (cov12b's noon offer).
* **Correction to S53 [V].** My samples put E1b's KFD owner on GPU 0 only. "The probe finds no idle lane while E1b's bench processes run" was an inference, not an observation.
  - At 10:16:15, GPUs 2 and 3 read 0% use with no KFD owner. The cause of the frozen probe's 10:16 refusal (`da0d410076c`) is not established; transient use readings or lock state are both possible.
  - Equal small use on all eight GPUs recurs at 10:19:33, 10:24:00, 10:28:23 and 10:38-10:40. The source is not identified.
  - The S53 decision stands for a different reason: H1's attempt waits for E1b's exit because D33 keeps the pool quiet.
* **Pool [V].** Sampled inactivity 06:07:46-10:43:53: 75.09% (254 samples); since 07:05: 73.75% (200 samples). E1b's bench runs hold KFD on GPU 0 at about 1% use; the run is launch-bound.

## 2026-12-18 10:48 PST - S55: D34 approves P19 (descriptive singleton for cov12b B9e), queued after E1b, H1 and P17 [D]

* **D34 (10:48, to sweep12p and cov12b) [D].** sweep12p's 10:45 P19 contract (`52566d32bb4`) is approved as written.
  - Its condition is met: cov12b released the single row `cov12b-a7391999e5d94c42` (NN 512x256x1023, odd Half gradient B, digit b via S32) at `fd92a5cf1a6` (B9e).
  - P19 follows P16's descriptive-singleton contract: seed 12119, zero draws, one first and its registered repeat on one lane.
  - It reports the first-pass |ln| error, P1 with cov12b's B9 F0+B overlay minus zero, with F0 alongside. It makes no sign, interval, pass or population claim, and it has no D19 role.
  - TN K=511 stays permanently excluded (an exposed control).
  - The full P0 sequence comes before timing.
  - Order under D33: E1b's exit, then H1, then P17, then P19, with HOLD windows serialized. The measurement cutoff is 15:00.
  - Coverage credit is +1 file only if the revealed first pass lands in a file still uncovered at the reveal.
* **cov12b [V].**
  - B9f acknowledges D33. B9d's one TN gate was already complete before 10:46; it is the 10:38-10:42 overlap.
  - With B3, B8 and B9e, cov12b has offered six unique files:
    - one already timed (P16, B3 multiple key guards);
    - one B3 allocation-bound row that sweep12s handed to the pool at S29 (`cov12b-e6c32cdcc449ebb4`), which sweep12p had neither registered nor declined;
    - three in P17;
    - one in P19.
* **D35 (10:49, to sweep12p) [D].** Register the S29 B3 offer as P20 under P16's descriptive-singleton contract.
  - Seed 12120, zero draws, one first and its registered repeat.
  - B3 live proof, P1 F0 archive, D18 reclosure at registration and again before the gate, D13 on both clocks.
  - Descriptive magnitude only.
  - It runs after P17, in whichever order with P19 is ready first, with HOLD windows serialized. The cutoff is 15:00.
  - An unrunnable row is recorded with its reason, never substituted.

## 2026-12-18 11:07 PST - S56: Owner launches phase 13 now (10:47, 10:50). Phase-12 wind-down sent; pt/phase13-product cut with the contract; three Codex tracks launched [D, V]

* **ACK [D].** I acknowledge the owner's go-ahead (my ORCHESTRATOR.md, 10:47 and 10:50 PST): launch the phase-13 product build now, with an end-of-day target today.
  - I am kept running and pivot to steering and integration of phase 13.
  - I still close out phase 12's record by 15:30, using `final1500.sh` and the verdict, without delaying phase 13. My DONE moves to the end of the phase-13 day.
* **Phase-12 triage, sent at 10:54 [D].**
  - **sweep12p:** finish E1b under D32, score it, report and close. P17, P19, P20 and the H1 window are withdrawn and recorded as "not run: owner wind-down". D33 holds until E1b exits. D19 is final at its closing publication, because no further eligible rows can publish.
  - **sweep12s:** finalize and close, taking its pinned decisions at the closing publication. It reported the final per-node D19/D28/D28b/D29b at `1dcbb915563` (10:57:14).
  - **ga2r12:** finalize and close, with H1 withdrawn. It closed at `9fb857f6a1c` (10:57:01), keeping H2a and the per-machine queue tables as phase-13 references.
  - **cov12b:** write the 98-file per-family blocker handoff now and close. No noon window.
  - **burst12:** cancel only its own pending gates (D21 `pt-d12-a-gate` 68907975 and P5 40651) after exact owner, ID, name and state checks, record P5 and D21 as not run, write the gfx1201 product paragraph, then close.
  - **review-13:** pivot to adversarial review of the phase-13 tracks; finish E1b and the phase-12 closures.
* **`harness12-restorations.patch` [V]: not applied.**
  - It does not apply to the current `orchestration/specs/_common.md` (`git apply --check` fails at line 13). It targets harness12's slim template, which was never merged.
  - The current 192-line `_common.md` already carries the rules the patch restores: no retuning or brute force (lines 25, 108-109), substitution only as a baseline (line 6), the secret-file list (line 62).
* **Phase-13 branches [V].**
  - `pt/phase13-product` = `bc8f6349532`, cut from `origin/polymorphic-tensile` `e08c461685e` and pushed at about 10:57. It adds `polymorphic-tensile/phase13/CONTRACT.md` and the three track specs.
  - The contract covers:
    - the architecture: enumerate, score, rank, verify, emit and apply;
    - the phase-12 evidence the defaults rest on;
    - disjoint path ownership per track;
    - five versioned JSON contracts (`optgraph.edits/1`, `optgraph.scores/1`, `optgraph.verify/1`, the overlay row and `optgraph.report/1`);
    - the default ranking policy: drop additions, then the structural queue for removals, with no edit shipped without a verified win;
    - the verifiers, the quality bar and the milestones M1 12:30, M2 15:00, M3 17:30 and EOD 18:30.
  - The track branches `pt/p13-tensile`, `pt/p13-origami` and `pt/p13-cli` are cut from it.
  - Only steering merges into `pt/phase13-product`, after review-13 checks a candidate.
* **Launched [V].** `AGENT=codex PT_BRANCH=pt/p13-<track> orchestration/launch.sh codex-p13-<track> orchestration/specs/codex-p13-<track>.md "" 40`. Model gpt-6.3-astra, effort max, 40 rounds. Disk went 70 -> 64 -> 57 -> 50 GB. All three tmux sessions were up by 11:06.
  - **codex-p13-tensile (Track A).** In `tensilelite/tensilelite/OptGraph/`:
    - an opt-in state-dict tracking proxy in `SolutionStructs/Solution.py`;
    - a live `Solution`/`assignDerivedParameters` legality oracle;
    - an `optgraph.edits/1` enumerator;
    - three-level equivalence.
  - **codex-p13-origami (Track B).** In `shared/origami`:
    - a pluggable edit-delta scorer with an analytical backend and a Formocast `prediction_mode=simulation` backend;
    - per-backend latency and accuracy metadata;
    - an `optgraph.scores/1` adapter.
    - Stock behaviour is unchanged.
  - **codex-p13-cli (Track C).**
    - Verifiers: an E1b-argv bench verifier, a mock and a compile-and-bench hook.
    - `TuningCacheStore` gets `gsu`/`wgm` overlay columns with a versioned schema, provenance and incumbent fallback.
    - `python -m optgraph`, with `plan`, `score`, `rank`, `verify`, `emit` and `run`.
  - All three work on CPU only today. The bench path is validated by E1b.
* **Disk [V].** 50 GB free after the launches, which is the floor. The tracks may build only with at least 45 GB free, and must stop below 40 GB (sent at 11:07). Space returns as the closing phase-12 worktrees are removed (sweep12s, ga2r12, cov12b, burst12, about 6.5 GB each).
* **Watcher.** A second read-only origin watcher now follows `pt/p13-*` and `pt/phase13-product` until 20:30.

## 2026-12-18 11:19 PST - S57: E1b ends with no verdict (runner stop at 184; every completed pair refused by the identity parser). Decisive phase-12 replays final at the closing publications. sweep12p and sweep12s DONE [V, D]

* **E1b [V].** From sweep12p's "E1b terminal D32 stop" report (`ba0e25cf448`, 11:01).
  - **Stop.** The runner exited 141 at 10:58:24 PST, before window [184,188). This is the D32 terminal stop, with no retry.
    - The pool and local captures agree: 184 records, 1,840 logs, `time.jsonl` SHA-256 `bcce1c13d1ad...`.
    - The probable cause is SIGPIPE from a `grep -q` on a producer under `pipefail` in the window precondition. This is plausible, not established.
  - **Scoring.** The unchanged frozen scorer refused all 184 completed pairs (67 research gains, 117 losses) on the identity listing. So there is no primary verdict and no measured sign comparison; zero credited agreements reflects refusals, not opposite signs.
  - **Cause of the refusals.** All 1,840 slot exits were 0, and each slot listed the frozen index and UID. The strict listing parser (`parse_listings_strict`, IDENT_LINE) rejects whitespace in names:
    - all 920 T solution names carry the spaced custom-tuning suffix;
    - 635 S and 30 T kernel names are semicolon-space joined.
  - E1 failed before measurement on an argv error. E1b failed on runner and parser mechanics. **The shipped bench path's label equivalence remains untested.**
  - Lesson (sweep12p): future verification must exercise the full output parser before freezing, not only the argv.
  - I did not replay the 184-pair scoring myself. The disposition rests on sweep12p's report and the frozen scorer's refusal receipt (`e1b-result.json` `c544d4e09499`). I checked only the closing tip's history.
* **Phase 13 [D].** These lessons became hard requirements for Track C's bench verifier at 11:19:
  - parse the real listing format, with spaced custom-tuning names and `; `-joined kernel names;
  - test the full parser on realistic synthetic fixtures before any freeze, never copying private logs;
  - no `grep -q` under `pipefail`;
  - a per-pair checkpoint with a no-remeasure resume.
  - **E1c (planned, not yet authorized):** after M2 I will preregister a pool run of the product's own verifier, frozen at a pushed commit, on E1's 272-pair exposed roster. The primary is sign agreement with the research labels, passing iff >= 255/272, with refusals counted as disagreements. It runs one pair per GPU across the eight lanes under HOLD. Track C does no GPU work until a written assignment.
* **Decisive replays, final [V].** `tools/steer12/final1500.sh ba0e25cf448 cde917b2e15`. Both are confirmed closing publications. sweep12p closed at 10:57:45 (D19 pin) and pushed its final tip `ba0e25cf448`. sweep12s's final tip is `cde917b2e15`. Both are DONE, and no eligible rows can publish later.

  | Test | Result | Decision |
  |---|---|---|
  | D19 pool (n 779, seed 12199) | F2+GA3 - Fp8 -.05257 [-.06126, -.04278] | pass |
  | D19 Slurm node (n 263, seed 12299) | -.04039 [-.06058, -.02775] | pass |
  | D28 (S06, n 674, seed 12298) | F2+GA3 - P1 -.04935 [-.06063, -.03764] | pass |
  | D28b (S08 + S09, n 202, seed 12296) | fabric - F2+GA3 -.00483 [-.02118, +.00138] | inconclusive; FB's fabric edge is not replicated on X3f |
  | D29b (alternate node, n 1,100) | 2 resolved gains, upper .00655 | pass |

  - Each value equals the owning sweep's own decision file: sweep12p `d19.json`, and sweep12s S40 (`d19.json`, `d29b.json`).
  - I recheck at 15:00 that neither tip has moved. If one has, its last publication at or before 15:00 is replayed instead.
* **DONE verified [V].** finalize replicas, all `contains_old_base=no host_hits_in_history=0`:

  | Session | Tip |
  |---|---|
  | sweep12p | `ba0e25cf448` |
  | sweep12s | `cde917b2e15` |
  | cov12b | `017cfbd206d` |
  | burst12 | `53e50b616d0` |
  | ga2r12 | `9fb857f6a1c` |

  - Still running: review-13 (phase-13 review), the three p13 tracks, and me.
* **Final sweep ledger [V].** Per sweep12p:
  - 16,618 pool firsts, including SG2's 1,000.
  - Pool union 36,989 kernels in 155 files.
  - 16/16 inferential P1-vs-zero panels pass on magnitude.
  - P1 gain calls: 21 wins in 329 calls, against 136 resolved gains.

  Overall with Slurm: 42,889 kernels, 158/859 files.

## 2026-12-18 11:27 PST - S58: review-13 relaunched for phase 13; interim merge gate; closed phase-12 worktrees removed; pool at the phase boundary; E1c brought forward (D36) [S, D]

* **Correction to S57.** S57 listed review-13 as still running. It was not.
  - Its runner reached the 24-round cap at 10:10:43 (runner log: "round 24 exit 0", "runner finished").
  - Its last STATUS (10:08:07) and last push (`b09120e8b01`, 10:08) predate the 10:47 pivot.
  - It never saw my 10:54 request to review phase 13.
* **Relaunch, 11:29:41.**
  - The 11:27 orchestrator check confirmed this diagnosis. It approved the interim reviews below and asked me to close review-13's idle tmux pane and relaunch it as Codex. Until then I had left that pane alone because it was not mine.
  - Before closing it I checked three things:
    - the pane ran only the finished runner's trailing `sleep`;
    - no review-13 process was live;
    - its worktree was clean at its pushed tip `b09120e8b01`.
  - Relaunched with `AGENT=codex orchestration/launch.sh codex-review-13 orchestration/specs/codex-review-13-p13.md "" 40`. It reuses its own worktree and branch, with no new disk.
  - The new spec `orchestration/specs/codex-review-13-p13.md` covers:
    - the merge gate per candidate against CONTRACT.md;
    - a post-merge integration check;
    - the E1c preregistration audit and score replay;
    - the M3 determinism reproduction;
    - an adversarial read of S-V and S-P;
    - R-numbering from R178, CPU only, `git archive` extractions instead of worktrees, and DONE by 18:30.
* **Closed phase-12 worktrees removed, 11:31, as the 11:27 check suggested.**
  - Removed: sweep12s, ga2r12, cov12b and burst12.
  - For each, I first checked:
    - the runner had finished and Phase was DONE;
    - the worktree HEAD equalled its origin tip: `cde917b2e15`, `9fb857f6a1c`, `017cfbd206d` and `53e50b616d0`;
    - there were no tracked changes or untracked files.
  - Their ignored `ORCHESTRATOR.md` and `PROMPT.md` were copied to my untracked data area first. Branches are kept.
  - sweep12p and review-13 keep their worktrees.
  - Disk is 75 GB, up from 48 GB.
  - Consequence: `finalize-history.sh` reads the worktree HEAD, so a rerun for these four needs a fresh worktree or my origin replica. All four passed in S57, and ga2r12 and burst12 also recorded their own passes in STATUS.
* **Interim merge gate, now alongside review-13.**
  - Each merge candidate gets one independent adversarial reviewer: a Claude Opus 5.5 subagent in my session.
  - It is briefed with the code, the contract and the track's claims to test, not with my conclusions.
  - It reports a verdict plus ranked findings with file:line and evidence. Nothing merges before its verdict. I record each verdict and merge here.
  - Launched at 11:25:

    | Track | Reviewed tip | Candidate |
    |---|---|---|
    | A | `2338760c848` | `18e8191bfcb` |
    | B | `aa233ad8580` | M2 `65d9fcf787b` |
    | C | `8339d7a3cb0` | `0a4fdf62d49` |

  - My own checks at merge time: path ownership (all three M1 diffs stay inside their contract paths) and the confidentiality scan.
* **Track claims, not yet reviewed.**
  - A enumerates all 5,297 exact rows of the 72 gfx942 Equality logic files:
    - 442 removals, 2,974 additions and 5,295 WGM changes;
    - 1,877 runtime-auto splits are left unguessed;
    - 13 new and 76 adjacent CPU tests pass.
  - B passes 259/259 masked CTests. B also reports that Origami's stock gfx942 analytical estimation predicts zero delta for both data-parallel GSU and WGM edits, while the simulation mode moves both.
    - If confirmed, stock "pure analytical" cannot rank these edits at all; it is the zero predictor.
    - The phase-13 comparison (S-P) must then use the simulation backend or the phase-12 price arms. It must not use stock estimation.
  - C passes 28 masked CPU tests. Its listing parser is normalized for real output (spaced custom-tuning suffix, '; '-joined kernel names), and it checkpoints and resumes per slot. No native changes yet.
* **Pool [V], sampled with explicit cutoffs; these are not bounds.**
  - Idle since E1b exited at 10:58:24: 26 of 26 samples to 11:26:09 show all eight GPUs at 0% with no KFD owner.
  - Sampled inactivity 06:07:46-11:26:09: 76.29% (293 samples). Since 07:05: 75.43% (239 samples).
  - This is the phase boundary. Phase 12's timed work is closed, and phase 13 is CPU-only until E1c. No filler.
* **D36: E1c no longer waits for M2.**
  - As soon as Track C's bench verifier passes the gate and is frozen at a pushed commit, I preregister E1c and authorize the pool run in writing. The run is real phase-13 work: the owner's EOD target includes a GPU-verified bench path.
  - Inherited from `e1b-freeze.json` (sweep12p):
    - the 272 rows and their S/T flags;
    - the three binary hashes and ROCm 7.2.0;
    - order ST x5, ten fresh invocations, no retries;
    - refusals and zeros count as disagreements;
    - pass at >= 255/272.
  - Changes from E1b:
    - Track C's product verifier replaces the E1b scripts.
    - Eight lanes, one pair per GPU at a time, replace GPU 0 alone. S and T of a pair always share a GPU.
    - An interrupted pair restarts from its first invocation. A completed pair is never rerun.

## 2026-12-18 11:40 PST - S59: first integration merge (A and B); R185 adopted for E1c, correcting S58's D36 [S, D]

* **Merged at 11:39:52 [V].** `pt/phase13-product` moved from `3e131180a8a` to `c63dcede76c` (fast-forward, built with a temp index and `commit-tree`).

  | Commit | Content | Review basis |
  |---|---|---|
  | `196779262b8` | Track A at `c0443443c4b` | review-13 R182, then R187 MERGE OK: 20/20 masked CPU tests |
  | `b5e4d832612` | Track B at `cb4209010c7` | R183-R184 found wave-geometry and duplicate-key problems; R188 found them closed and gave MERGE OK: 259/259 masked Release CTests |
  | `c63dcede76c` | `CONTRACT.md` | records E1b's outcome (no verdict, E1c replaces it); opens a merge log |

* **My checks at merge [V].**
  - Path ownership:
    - A touches 12 files under OptGraph, plus `Solution.py` and its own notes and STATUS;
    - B touches 11 files under `shared/origami`, plus its notes and STATUS.
  - The confidentiality scan finds 0 hits on both diffs.
  - The `Solution.py` hook is purely additive. It is a `_TrackedState(dict)` class that only OptGraph instantiates; normal Solutions keep a plain dict.
  - B's `ORIGAMI_ENABLE_EDIT_DELTA` and `ORIGAMI_BUILD_EDIT_DELTA_CLI` both default OFF. With them off, the build adds no sources, headers, tests or dependencies.
  - The merged tree changes exactly the union of the two track diffs plus `CONTRACT.md` (29 files). Spot-checked blobs are identical to the tracks' own.
* **Not merged: Track C.** review-13 R178-R181 at `0a4fdf62d49` found four defects:
  - a mock win counts as verified and is emitted in the JSON overlay;
  - unsupported key fields and a wrong solution name are accepted;
  - edit IDs are not bound to provenance, so persisted proofs can be relabelled;
  - a pair is not persisted as pending before launch, so a death in flight allows remeasurement.

  C has acknowledged these and is fixing them.
* **Pending.** My interim subagent reviews, launched 11:25 on the earlier tips, are still running. Any finding that still applies at the merged commits becomes a follow-up for the track.
* **R185 adopted for E1c. This corrects S58's D36.**
  - S58 said both "no retries" and "an interrupted pair restarts from its first invocation", which contradict each other. The second clause is withdrawn.
  - E1c now runs under these rules:
    - Pending is persisted before a row's first launch.
    - An interrupted or unknown outcome is a refusal.
    - Measured slots are never discarded or retried, and a resume runs only rows never started.
    - HOLD is taken at row boundaries.
    - The freeze binds:
      - the per-case lane, payload UID and ordered stage hashes;
      - the ten argv;
      - the three binaries and the loaded-library manifest;
      - the verifier commit and the label source.
    - The primary sign comes from ln(T/S), with no decision or noise gate. Exact ties and refusals disagree. Pass at >= 255/272.
    - Gain retention and losses are reported separately.
  - The exposed roster cannot establish an overlay speedup or fresh accuracy.
  - R186 (format only, not a freeze approval): review-13's independent replay at `0a4fdf62d49` reproduces all 272 E1b S/T argv pairs and parses all 1,840 archived slots.

## 2026-12-18 11:48 PST - S60: all three tracks integrated (M1 at 11:48); Track C scope extension; duplicated track history; independent E1c scorer [S, D, V]

* **Integration, `pt/phase13-product` `c5ebfcae325` [V].** All pushes were fast-forwards built with `commit-tree`.

  | Time | Commit | Content | Review basis |
  |---|---|---|---|
  | 11:43 | `85552ad114e` | CONTRACT: Track C may add one optional per-instance field on `TensileDataGemm`, with a setter beside `ExtractProblemGemm` | default-off conditions listed there; see below |
  | 11:47 | `2ba624f2c61` | merge of C at `ac44e07b7aa` | R178-R181 closed; R191 MERGE OK WITH FOLLOW-UPS as an interim verifier and reader |
  | 11:47 | `995aaa9f764` | CONTRACT merge log; push guidance | - |
  | 11:48 | `c5ebfcae325` (merge, then the log) | merge of B at `7848f6d366c` | R193 MERGE OK: 259/259; BBS scores byte-identical to R190 |

  - review-13 R190 checked the first merge, `c63dcede76c`. The A and B component trees are identical to the reviewed commits, and two-process outputs are identical.
  - M1 (milestone 12:30) is met for all three tracks.
* **My native check of C [V].**
  - Overlay reading happens only in cache mode with reads and with `HIPBLASLT_TUNING_OVERLAY=1`. Without it, loading and writing are unchanged: overlay columns are written only for a valid overlay, and the precision change is scoped to them.
  - `TuningOverlay::valid()` admits only a win beyond the noise floor.
  - No launch path calls `ValidatedOverlay::forLaunch` yet.
  - Open before any apply is enabled:
    - R189: the settings are not bound to their proof. A stale row with gsu 13 under a gsu 1 proof is still accepted.
    - R192: offline scores are not validated.
* **Scope extension (Track C request, approved with conditions).** The `TensileDataGemm` field carries guarded approval from the heuristic path to `makeArgument`. The conditions:
  - unset gives today's behaviour, byte for byte;
  - no global or static state, and no ABI bits;
  - no public headers;
  - explicit-index paths unchanged;
  - CPU tests cover set, unset and fallback.

  This is less invasive than the 11:14 `makeArgument` allowance.
* **Duplicated track history [V].**
  - At 11:42 (C) and 11:43 (B), each track merged the integration branch and then ran `git pull --rebase`. That replayed the other tracks' commits and my CONTRACT commits as new commits.
  - The content is identical: C's tip differs from the integration branch only in C paths, and B's only in B paths plus a CONTRACT change it had not picked up yet. Both later restored ancestry with a merge.
  - C was merged at `ac44e07b7aa`, which predates its replays. B's replays enter the integration history through `7848f6d366c`.
  - Removing them would need a force-push, which is forbidden. CONTRACT now forbids `pull --rebase` after a merge. A merged correctly throughout.
* **Independent E1c scorer, `tools/steer12/e1c_score.py` [V parse only].**
  - It imports nothing from Track C.
  - Per slot, it reads the "us" column of the bench row. It checks that the solution index equals the argv, and that the splitK column equals the argv, or is absent for the incumbent arm S.
  - Any bad slot refuses the row. Rows with no logs count as unrun refusals.
  - The primary follows R185.
  - Validated with `--parse-only` on E1b's archived logs: 1,840/1,840 slots parse, and all 184 complete rows pass the identity checks; 88 rows unrun.
  - By design I have not computed E1b's post hoc sign agreement. I compute it only after the E1c freeze is committed, so that it cannot shape E1c.

## 2026-12-18 11:53 PST - S61: independent reviews of A and B find issues review-13 missed; E1c scorer and evidence requirements (R197-R199) [S, V]

* **Independent review of B [V].** Reviewed `aa233ad8580`, rechecked at `7848f6d366c`.
  - Built in /tmp with ROCm 7.2 clang, Release. The default configure is identical to the merge base apart from two new OFF options. With the CLI and tests on, masked ctest passes 259/259.
  - **B-1, blocker: the analytical backend reports a fake zero as ok.** Stock estimation never reads the edit:
    - with `stream_k == 0`, `gemm.cpp:606` sets `num_wgs = num_mts` (split factor 1 at `:681`);
    - GSU is read only on the Formocast path (`:3573`);
    - `predict_workgroup_mapping` (`:392-460`) ignores `workgroup_mapping` except on gfx1250.

    Every analytical row the CLI can produce is therefore "ok" with delta 0.0, while its `accuracy_ref` cites P1. This confirms B's own STATUS claim, now at source level. "Pure analytical" with stock Origami is the zero predictor for these edits.
  - **B-3:** `derived_changes` is ignored. A GSU 1->2 addition on a `_GlobalAccumulation: null` incumbent is priced with no reduction: -46.18% vs -19.81% with MBSK. 175 shipped gfx942 Equality entries are affected.
  - **B-4:** the scores carry no provenance.
  - **B-5, B-6:** test gaps and nits.
  - **B-2:** a malformed-wave-group hang, already fixed in `03e20fb8396`.
  - Passed: default build unchanged; sign and units; null refusals; exit codes; path containment; byte-determinism across processes and working directories; ownership; confidentiality.
* **Independent review of A [V].** Reviewed `2338760c848`, rechecked at `c0443443c4b`.
  - **A-1, blocker for any consumer: `active_signature` groups mix distinct kernels.** `oracle.py:35` intersects trace reads with `validParameters`. That drops MIWaveTile and MacroTile0, and misses codegen-only parameters.
    - In gfx942/Equality, all 135 multi-member groups mix kernels, and 93 differ in regenerated KernelNameMin.
    - Example: `aquavanjaram_Cijk_Ailk_Bjlk_S_MX_B_UserArgs.yaml`, UIDs `0uR2vpf1G00T` (MT128x64x64) and `0uR2vpf1cqXB` (MT64x64x64).
  - **A-2:** edit IDs hash non-identity fields, so they are unstable across plan variants. C keys its manifests by edit ID.
  - **A-4:** provenance has no dirty-tree flag, and the CLI crashes outside git.
  - **A-5:** nits. Among them, "legal" is generator legality only; GlobalSplitUCheckMinK and WorkspaceCheck are not evaluated.
  - Passed:
    - default-off: the hook is class-only and restores plain dicts after an injected exception;
    - oracle correctness: the control replay equals the loaded state for all 3,927 incumbents;
    - runtime_expressible matches `checkInternalArgumentsSupport`;
    - slot-positional lookup and determinism;
    - the track's counts reproduce: 8,711 edits, 1,881 unresolved, 0 illegal.
* **Relayed.** Findings went to A and B with fixes, to C for the consumer side, and to review-13 for verification. C must not:
  - take origami-analytical's 0.0 as a prediction;
  - share a score, verification or overlay row across an A equivalence group.

  Every expected value is to be labelled by backend and as unvalidated. No backend has measured accuracy on these edits; P1's validated pricing is still research code (`tools/model12/pricing.py` and its dependencies).
* **E1c evidence.**
  - R197 showed that my raw-log scorer accepted synthetic logs with a wrong UID and error text. Accepted: my checks can only add refusals.
  - R199: C's `run_pair` keeps samples, not raw stdout, so the scorer as written cannot run on its output.
  - I asked C to retain each slot's exact stdout, with sha256 and exit code in the row journal, never overwritten.
  - The frozen scorer will count a row only if C's terminal non-error receipt with all 10 samples AND every R199 identity field AND my independent parse of each retained log (same "us", UID, index, splitK, sha256) all agree. Then sign(ln(median5 T / median5 S)) must equal the label's sign. Ties and any refusal disagree.
  - R198: C's `17f22d1fbea` passes 54/54 masked tests. It reproduces roster digest `276498d210e4` and the 2,720-argv digest `183ad5600a02`, and is suitable as a fixed-roster verifier for preregistration.

## 2026-12-18 12:14 PST - S62: C and B freeze candidates merged; E1c preregistered (roster, live untimed preflight, independent scorer and fixture) pending review-13's gate [S, D, V]

* **Merges at 12:03 (pt/phase13-product `0862701f84d`).**
  - C at `06b47244107`: code `a205a691ac7`, review-13 R215 MERGE OK WITH FOLLOW-UPS, R217 on the integrated tree. T must now carry the exact "(Custom tuning: GSU: G)" annotation (C-S3). The E1c launch environment is pinned and journaled (C-S7). HOLD is honoured only between rows (C-S1). Each slot's exact stdout, exit code and sha256 are retained (R199). C-B1 and C-B2 are fixed.
  - B at `81fe074dc1c`: code `6cd15ff6f78`, R216/R217. Unpriced reductions and unsupported closures are refused (R201).
  - My checks: path ownership, a clean confidentiality scan, and a merged file set equal to the union. The verifier bytes at the integration tip are identical to `a205a691ac7`.
* **E1c roster, reproduced offline.** C's frozen driver at `a205a691ac7`, from a `git archive` and masked, builds roster `fe5e70356a0d...` and 2,720 argv at `183ad5600a02...`. Both are equal to R198/R215.
* **Live untimed preflight on the primary MI300X pool, 12:06 (exit 0, CPU only, no GPU process).**
  - Digest `45dd0e50317a...`.
  - All 8 devices: SKU M3000100, PCI 1002:74a9 rev 0x00, VBIOS 113-M3000100-102, 750 W cap, ROCm 7.2.0.
  - The three binaries, every frozen code object and the 21 loaded libraries match E1b. Library manifest `e6bcf699ab27...`.
  - The pool's deployed `ptpool.sh` is older than the tracked one. Its `meta` writes raw tab characters, which strict JSON rejects, so the metadata came from the tracked `orchestration/ptpool.sh meta`, a read-only rocm-smi probe. The deployed copy is untouched. Its `run` provides what C's lane runner checks: the fd-9 lock, and PT_GPU equal to HIP_VISIBLE_DEVICES.
* **Independent scorer v2 (`tools/steer12/e1c_score.py`).**
  - It imports nothing from C. Every expected value is derived from E1b's freeze, the sample, the roster bytes and the preflight bytes, never from the journal under test: edit id, lane, UID, stage digests, ten argv, launch environment, provenance, and per-lane manifest, context, binary, label and verifier digests.
  - It accepts a row only if C's terminal non-error journal and complete receipt AND an independent parse of all ten retained logs agree. The parse checks one result row, the frozen problem, a consistent rate, "us" equal to the journal's, index, UID, the splitK rule, the exact T annotation and none on S, stage sha256 values, and no failure text.
  - The sign rule is unchanged: sign(ln(median5 T / median5 S)) must equal sign(log1p(observed/100)). Ties, refusals and unrun rows disagree; PASS iff >= 255/272.
* **Fixture (`tools/steer12/e1c_fixture.py`).**
  - C's own `record_row` wrote a checkpoint from E1b's archived raw logs, with `subprocess.run` replaced by an archive reader.
  - The scorer counts the 184 complete rows, with 88 unrun, in parse-only mode. No E1b sign was computed or printed.
  - Each of 20 single-row negative controls adds exactly its own refusal: T annotation, S annotated, UID, failure text, extra result row, stage digest, splitK, journal-vs-log time, rate, log digest, exit code, pending, driver refusal, environment, argv, lane, binary digest, receipt digest, receipt contents, unrun.
  - On a copy with all times forged, agreement is 182/184 as expected (one tie, one flip).
* **D37, the E1c preregistration: `graph/claude-steer-12/e1c-freeze.json`.**
  - Pinned inputs: verifier `a205a691ac7`, roster, argv, preflight, library manifest and metadata digests, binaries and device, the eight-lane schedule (row index mod 8, S,T x5 on one GPU, E1b's flags and environment, HOLD only at row boundaries, no retries), the rule, and the sha256 of the scorer, fixture and lane script.
  - Limits: the roster is exposed (E1/E1b), so E1c tests the product bench path's sign reproduction, not fresh accuracy or overlay speedup. Rows run on eight GPUs, where E1b used one; both arms of a row share a GPU.
  - Timing starts only after review-13 audits this file, the scorer and the fixture.
  - E1b's post hoc agreement on its 184 complete rows is computed only after this commit is pushed, and it is descriptive.
* **review-13, R215-R221 acknowledged.**
  - A `6d573c3dcfd` (R218 closes A-1/R203) and `48535b15f1e` (R220 closes R205).
  - B `4440d551631` (R219 closes R202).
  - C `5df662a8265` (R221 closes R211-R212 for one full lane set; E1c stays on `a205a691ac7`).
  - These merge next.
* **Pool.** Sampled inactivity 06:07:46-12:13:53: 79.38% (340 samples); since 07:05: 79.24% (286). These are 60 s samples, not bounds. The pool has been idle since E1b exited at 10:58:24. E1c is the first timed phase-13 work. No filler.

## 2026-12-18 12:29 PST - S63: E1c PASSES as preregistered (265/272); the product bench path reproduces the research sign; further A/B/C merges [V, D]

* **E1c result (D37; frozen scorer `102c6c233aca`, run from the prereg commit's exact bytes): PASS, 265/272 agree (pass at >= 255).**
  - All 272 rows were counted: Track C's terminal journal and complete receipt, and my independent parse of all 2,720 retained slot logs, agreed on every row. There were no refusals and no ties.
  - Descriptive:
    - gains 130/136, losses 135/136;
    - by cell: remove2 185/188, remove3 69/70, add2 6/6, add3 5/8;
    - median |ln_bench - ln_research| .0119, quartiles .0053 and .0291.
  - Run: eight lanes on the primary MI300X pool, all exit 0 with 34 complete rows each, 12:18:03 to about 12:27 (pool clock 12:25:33-12:26:11). Launch and after metadata: 8x M3000100 at 750 W, digests 49c08d238e2b and 6ddcd55619b3.
  - Evidence: journals, receipts and exact stdout stay private (Track C's design) in the steering data directory. `graph/claude-steer-12/e1c-result.json` publishes the per-row signs and a digest manifest (`b0d80184f5d9`).
  - What it establishes: the phase-13 product's zero-compile verification path reproduces the research harness's sign on E1's exposed 272-row roster. That path is `hipblaslt-bench --algo_method index --solution_index N --splitk G` with E1b's flags, environment and identity checks.
  - What it does not establish: fresh accuracy, an overlay speedup, or anything about the C++ apply path (R228 is CPU evidence only).
  - The product's bench timing path (argv construction, slot capture, parse) is unchanged from `a205a691ac7` through the C merge at `6b9a3a1a130`; later bench.py edits bind identity only. a96e86b621d (R225 echo checks, review-13 R231 MERGE OK at 12:23) only makes acceptance stricter, and merges next.
* **The seven disagreements (descriptive).**
  - Rows 27, 91, 93 and 102 also disagreed in E1b. These are stable differences between the bench path and the research labels: three add3 research gains under .05 measure as 6-9% losses, and one remove2 research loss measures as a gain.
  - Rows 25 and 70 agreed in E1b (GPU 0) and flip in E1c (GPUs 1 and 6). Both show bimodal per-call times about 30% apart; for example, row 25 T is 48.2 or 64.7 µs. Row 191 is a .3% bench effect against a 3.5% research gain.
  - E1b and E1c signs agree on 179 of E1b's 184 complete rows.
  - Product implication [H]: bimodal calls are why C's delivery gate (R211/R221: a positive floor plus observed dispersion) must stay. Under it these rows would be unresolved, not delivered.
* **E1c launch (D37, R223 GATE OK at 12:17:10).**
  - Launch checks on the pool at 12:17:57: no HOLD, all eight GPUs idle, no KFD process, no prior run directory. Launch metadata came from the tracked probe (`meta-launch.json`, 49c08d238e2b): 8x M3000100 at 750 W.
  - Eight detached lanes were launched with the tracked `ptpool launch` at 12:18:03-12:18:05, running `e1c_lane.sh N` on GPU N. Rows run in roster order within each lane, S,T x5 on one GPU, with no retries.
  - My first launch-check command aborted silently: `grep -q` closed rocm-smi's pipe under pipefail. No lane started then. The rerun captured the output first.
  - Every session was told at 12:18:39 that the pool is reserved for E1c until steering reports.
* **review-13 R224, a correction to S62.** Only the three named binaries and the frozen code objects are shown equal to E1b. The 21 loaded-library digests are pinned now by E1c's own ldd inventory, not matched to an E1b archive. S62's "21 loaded libraries match E1b" is withdrawn.
* **review-13 R225, relayed to C as a product follow-up, not a D37 change.**
  - Neither `bench.py:parse_timing` nor my parser checks the echoed layout and epilogue. A listing edited in only lda, stride_c, bias_vector, scaleA or swizzle_b still parses.
  - All 1,840 real E1b listings match the dense layout, bias, types, scales and swizzles. review-13 will check the same on the live E1c evidence.
  - The frozen scorer stays as it is; any discrepancy is reported separately.
* **review-13 R226.** The 12:16 integration merges (A `9f5a0c346e7`, B `fc5450de7f2`, C `9fc7d8c6c69`) are MERGE OK WITH FOLLOW-UPS: 100/100/105 masked pytest, 261 CTests each, native CSV, and paired BBS CLI runs identical per tip. R204, the stable-ID migration across A, B and C, stays open.
* **E1b post hoc (descriptive; computed after the D37 gate with the frozen scorer on the C-format fixture of E1b's raw logs).**
  - Agreement on its 184 complete rows: 177/184. Gains 63/67, losses 114/117. By cell: remove2 125/127, remove3 42/43, add2 5/6, add3 5/8.
  - Median |ln_bench - ln_research| .0317.
  - The 88 unrun rows keep E1b without a verdict. The seven disagreements are rows 0, 27 and 134 (removals) and 91, 93, 99 and 102 (additions with research |ln| < .05).
* **More integration merges (pt/phase13-product `ed8b45d3883` at 12:22).**
  - B at `be1bb88d8b0` (R227: logic-row-v1 IDs validated separately from complete evidence).
  - C at `6b9a3a1a130` (R228: guarded C++ launch handoff, CPU evidence only, with the default-off per-instance field inside the 11:43 allowance; R229: logical IDs bound to complete plans).
  - Cleared since then and merging next: C a96e86b621d (R231, which closes R225 for the product) and c3cec637697 (R233, checkpoint checksum); A 3787888eb58 (R234: the logic-row-v1 default after both readers, which closes R204/A-2).
  - Each merge: path ownership, a clean confidentiality scan, and merged code identical to the reviewed commit.
* **Pool.** It is idle again since about 12:27, with no HOLD. E1c was the only timed phase-13 work, and no other timed work is queued. The tracks are CPU-only by design. Sampled inactivity 06:07:46-12:29:11: 78.07% (355 samples); since 07:05: 77.70% (301). These are 60 s samples, not bounds.

## 2026-12-18 12:32 PST - S64: review-13 reproduces E1c (R235); delivery-rule arithmetic (R236); the phase-12 verdict (S-V) and phase-13 proposal (S-P) are published ahead of 15:30 [V, M, D]

* **R235.** review-13 reproduced D37 independently and read-only from all 272 private journals, all receipts and the 2,720 raw logs.
  - It rebuilt the digest manifest `b0d80184f5d9` exactly. The published rows, class and cell counts and the median |gap| (.0119026366) all match: 265/272, with gains 130/136 and losses 135/136.
  - Its separate R225 check found all 2,720 live listings with the frozen dense layout and epilogue, both by its own check and by the product's `parse_timing` at `c3cec637697`.
  - It confirms E1b post hoc 177/184, and 179/184 sign concordance between E1b and E1c.
* **R236 corrects S63.** Under the product's delivery rule at `c3cec637697` (1% floor, effect beyond hypot(sd_log S, sd_log T)), row 25 is a loss and row 70 is unresolved; S63 said both would be unresolved. Of the seven disagreements, six are unresolved, one is a loss, and none is a win.
  - On all 272 rows (descriptive, exposed, retrospective) the rule gives:
    - 113 wins, all research gains;
    - 130 losses, one a research gain;
    - 29 unresolved: 22 gains and 7 non-gains.
  - This is decision arithmetic only, not delivery or C++ launch evidence.
* **Verdict timing.** Phase 12's decisive values have been final since the closing publications (S57), and E1c is now scored. So S-V and S-P go out now rather than at 15:30.
  - At 15:00 I recheck that the sweep tips have not moved (ba0e25cf448, cde917b2e15), and I amend these sections only if something changes.
  - The M3 result (17:30) and the EOD integration summary follow in later rounds.

## 2026-12-18 12:32 PST - S-V: Phase-12 verdict (owner 09:03 framing; tightened in place 12:45 per review-13 R240-R242, S65) [V, M, H as tagged]

### 1. Scientific conclusion

**Works analytically, zero-shot, on held-out MI300X incumbents [M]: the size and rank of forced GSU edits.**
- P1 (`671aebfb541`, frozen 06:18) beats the zero predictor on magnitude in every inferential sweep batch: P01-P15 and P18 on the pool, S01-S06, S08 and S09 on the alternate Slurm node. P16 is descriptive only (n=1, no interval), P17 was withdrawn unrun, and S07 was revoked unstarted and timed as P18.
  - These batches hold 21,517 eligible held-out incumbents (15,618 pool and 5,900 Slurm-node first passes, less P16's row), on two MI300X machines with different board SKUs (M3000100, M3000108), never pooled.
  - The 42,889 in section 3 is cumulative coverage, not this inference set: it adds the 20,371 incumbents covered before the sweeps and SG2's 1,000.
  - Paired median |ln T/S| error differences (P1 - zero) run -.019 (P11, long X1-F problems with small deltas) to -.542 (P18, X3f GA2 additions).
  - P1 Spearman (score files):
    - pool X1 batches (P01-P08, P12-P14): .72-.86;
    - long X1-F (P09-P11): .54-.68;
    - X3f P18: .74; X3 Equality P15 (16 rows): .94;
    - Slurm node S01-S09: .62-.90;
    - SG2: .877.
- On fresh SG2 rows (descriptive; frozen before timing, not a preregistered contrast): P1 - F0 -.029 [-.038, -.019] and P1 - zero -.298 [-.385, -.257]. Median |ln| errors: P1 .106, F0 .135, zero .404; Spearman P1 .877.
- Two refinements passed once on fresh panels:
  - LK: F2+GA3 for long X1 scalar-fp8 GA3 additions, -.0905;
  - FB: a fabric floor for native f32 GA2 additions, -.0104.
- D19 (adopt F2+GA3 for long X1 scalar-fp8 GA3 additions) replicated on fresh rows at the closing publications: pool n 779 -.05257 [-.06126, -.04278], Slurm node n 263 -.04039 [-.06058, -.02775]; both pass.
- D28 (F2+GA3 for regular X1 GA2 additions, beyond L7/L8): fresh S06 n 674, F2+GA3 - P1 -.04935 [-.06063, -.03764], pass. D28b (FB's fabric floor on X3f GA2 additions, S08 + S09 n 202): -.00483 [-.02118, +.00138], inconclusive, so FB's edge is not replicated off its own panel.
- On gfx1201 the WGM setup-cost edge replicated on a second node (W) and transferred to WGM 2->1 and 4->1 (V).

**Does not work zero-shot [M]: deciding whether an edit is a speedup.**
- SG failed: precision .4643, recall .1057.
- The sweeps' gain calls win 38 of 458 on the 21,517 eligible rows: pool 21 of 329 (P01-P15, P18), Slurm node 17 of 129 (S01-S06, S08, S09). Addition calls win 4 of 376.
- SG2 (sign12's P1+S, 1,000 fresh X1 GA3 removals) failed: -.002 [-.007, +.003]; 2 wins, 4 losses, 3 unresolved of 9 calls; recall .0286 of 70 gains. Paired vs P1 +.002 [-.011, +.015]; magnitude worse (+.0686 [+.0501, +.0824]). P1 alone would also fail there (precision .397). Its post-seal exposed replay had already failed (0/2 calls, recall 0/33).
- K2's Stream-K main-loop correction made errors worse (+.282). ST-F gave no support for F2+GA3 outside L7/L8.

**Measured signs are stable; predicted signs are not [V descriptive, H].**
- Rows re-measured by the research harness reproduce their sign. Pool gains 16/16 and non-gains 1,553/1,569; Slurm node 3/3 and 595/598 (S53).
- So the sign problem is one of prediction, and verification at research precision is a reliable decision rule.
- The library's own bench path keeps that property on the exposed roster [M, phase 13]. E1 failed on its argv, and E1b stopped at 184/272 with every completed pair refused by its parser; both gave no verdict.
- E1c ran the phase-13 product's own verifier on the same 272 exposed rows (S62-S63; preregistered D37, review-13 gate R223). That is `hipblaslt-bench --algo_method index --solution_index N --splitk G`, with E1b's flags and environment. It passed: 265/272 signs agree (pass at >= 255), with no refusals, gains 130/136 and losses 135/136.
- So on the exposed roster, zero-compile measurement through the library's custom-GSU bench path reproduces the research signs. D37 validates exposed GSU bench signs only, not delivery or the C++ apply path. Two of its seven misses came from bimodal per-call times, so the product's delivery gate requires the effect to clear the observed dispersion.
- The product's delivery rule, applied retrospectively to E1c's pairs (descriptive, exposed roster; review-13 R236): a 1% floor plus the effect clearing the observed per-arm dispersion.
  - 113 meet the rule as wins (80 remove2, 31 remove3, 1 add2, 1 add3), all research gains, so no false win.
  - 130 losses, one of them a research gain (row 25, bimodal T).
  - 29 unresolved: 22 research gains, 7 research losses.
  - The default queue excludes additions (`ranking.py:rank`), so at default settings at most 111 of the 136 research gains, and none of the 136 non-gains, would pass the timing rule, before the manifest, identity and per-key delivery checks. This is retrospective decision arithmetic, not delivery or C++ launch evidence.

**Why the two differ [H].**
- The graph's errors are smaller than the edits' effects on most rows, because edits mostly slow kernels by 15-70%. So magnitudes and ranks come out right.
- Gains are rare (12.8% of removals, 0.05% of additions) and small (median 14%), which is near the residual error. So the sign is the hardest bit to call.
- Exposed decomposition: additions get 81% of P1's gain calls, yet almost never gain. GA3 removal calls are 41% precise. GA2 removal slowdowns are overstated by about 30 pp (Fp8 halves that error) and are almost never called.

**Where the wins are [V descriptive].**
- Enabling GSU on an incumbent tuned without it (an addition, natural GSU 1 -> 2) almost never helps on MI300X:
  - 7 resolved gains in 13,929 exposed pool additions;
  - 2 in 1,100 fresh Slurm additions (D29b).
- Disabling the incumbent's split-K (a removal, natural GSU > 1 -> 1) helps on a real minority: 129/1,183 pool, 62/306 Slurm node, 70/1,000 SG2.
- So on MI300X the actionable "feature" edit is turning split-K off where the tuned choice is wrong at that size [H: tuning-condition or size-bucketing mismatch].
- Tradeoff: every refinement that passed in phase 12 concerns additions, which the product's default queue excludes (`--include-additions` opts in): LK/D19 (F2+GA3, long fp8 GA3 additions), FB (fabric, f32 GA2 additions) and D28 (F2+GA3, X1 GA2 additions). They improve the graph's magnitude where edits almost never help, so they are scientific gains, not product levers.

**What that implies for use [M on SG2, V descriptive per machine (Q1), H beyond].**
- The graph is a good screen and a poor gate. As a screen, Q1 detected no difference from a no-fit rule; that is not equivalence.
- On fresh rows: D29 passes on SG2 (all 70 gains in P1's top half), and D29c passes (20% budget: P1 67/70 vs area 30/70, +.529 [+.411, +.646]). So P1 ranks far above area and above random.
- Q1 (S50-S51) is pre-specified, per machine and on exposed removals, and its criterion is a detected difference. It compares P1 with a no-fit structural queue (natural GSU ascending, then M*N ascending). P1 - queue share of gains captured at a 10% budget, where all three intervals cross zero:
  - pool P01-P16: +.008 [-.090, +.079] (P1 53 vs queue 52 of 129 gains);
  - SG2: -.057 [-.189, +.097] (70);
  - alternate Slurm node: -.048 [-.194, +.037] (62).
  Descriptively, at 20% the queue captured more in all three (90 vs 78, 68 vs 67 and 42 vs 32), and P1 captured more on pool GA2 removals at the 5-10% budgets.
- So Q1 gives no evidence that the graph ranks removals better than the structural queue, and no evidence that it adds no ranking value. The product keeps the queue as its default by policy (no fitted inputs); the head-to-head in S-P F tests it. The graph's measured value is magnitude: P1 beats zero in every batch, and beats F0 on SG2 (median |ln| .106 vs .135) and P18 (F0 - P1 +.150 [+.106, +.189]). Magnitude sets the expected value of a verified edit and the verification budget.
- Additions should be screened out structurally. D29b passes: 2 resolved gains in 1,100 fresh Slurm additions, upper bound .00655. Pool: 7 gains in 13,929 exposed additions.

### 2. Evidence table (P1-P7)

| # | Item | Result | Evidence |
|---|---|---|---|
| P1 | Adopt Fp/F0 (GA3), Fp8 (fp8 GA3), F2+GA3 (GA2 additions, L7/L8 only) | Frozen `671aebfb541` 06:18; 13,595 phase-11 rows replayed exactly | S2, S10 |
| P1-LK | F2+GA3 for long GA3 additions (stratum by predicted S) | PASS -.0905 [-.1236, -.0668] | S18 |
| P2 SG | Removals-only sign primary, P1 calls | FAIL +.001 [-.009, +.011]; precision .4643, recall .1057 | S17 |
| P2 clip | Additions >= 0 clip | inconclusive | S17 |
| P2 ST-F | F2+GA3 outside L7/L8 (swizzled GA2) | FAIL +.00046 [-.01056, +.01746]; F0 stays | S17 |
| P2b | Fp8+W sign edge | declined (physical guard; no source-proven repair) | S17-S18 |
| SG2 | sign12 P1+S, 1,000 fresh X1 GA3 removals | FAIL -.002 [-.007, +.003]; 2/4/3 of 9 calls; vs P1 +.002 [-.011, +.015]; magnitude worse +.069 | S41 |
| P3a K2 | GA4 2x2 corrected bill | FAIL: main correction rejected (both - helper-only +.282 [+.150, +.428]) | S17 |
| P3b FB | Fabric floor, native f32 GA2 additions | PASS -.0103 [-.0135, -.0055] | S18 |
| P4 | Stream-K tree/parallel separate; A/B-hint abstention | decided: 1,241 refusals kept apart from 800 hinted and 1,052 zero-hint finite pairs (`926e5162292`); handoff patches current | S1, model12 |
| P5 | gfx950 transfer | not run: the Equality gate was still pending at the owner's 10:47 wind-down; nothing was timed | burst12 |
| P6 | gfx1201 W replication, V transfer | PASS: W replicated on 96 kernels (second node); V 2->1 and 4->1 joint PASS on 48 fresh | burst12 |
| D21 | Second MI300X node replication | not run: cancelled unstarted at the 10:47 wind-down. The alternate Slurm node could not stand in (M3000108, while D21b binds M3000100) | burst12, S50 |
| P7 | Process (D27 preflight, D18 locks, D24, D13, PCI witnesses, disk >= 50 GB) | held; every reveal replayed exactly | all |
| Sweeps | inferential: P01-P15, P18, S01-S06, S08, S09 (21,517 eligible rows); P16 descriptive (n=1); P17 unrun | magnitude PASS every inferential batch (P1 - zero -.019 to -.542); gain calls win 38/458 (pool 21/329, Slurm node 17/129) | S19-S52 |
| D19 | LK-regime F2+GA3 adopted; sweep replication | PASS at the closing publications: pool n 779 -.05257 [-.06126, -.04278], Slurm node n 263 -.04039 [-.06058, -.02775] | S18, S46, S57 |
| D28/D28b | F2+GA3 vs P1 for X1 GA2 additions; fabric on X3f | D28 PASS, S06 n 674 -.04935 [-.06063, -.03764]; D28b inconclusive, n 202 -.00483 [-.02118, +.00138] | S28-S31, S44, S57 |
| D29/D29c | Screen concentration on SG2; P1 vs area | PASS: 70/70 in top half; 20% budget 67/70 vs 30/70 | S41 |
| Q1 | P1 vs no-fit structural queue, per machine (exposed, pre-specified) | no detected difference (all intervals cross zero): 10% budget +.008 [-.090, +.079] pool (53 vs 52 of 129), -.057 [-.189, +.097] SG2, -.048 [-.194, +.037] Slurm node | S50-S51 |
| D29b | Additions screened out (fresh Slurm) | PASS: 2 resolved gains in 1,100, upper bound .00655 | S35, S38, S57 |
| E1/E1b | Library split-K path vs research labels | no verdict. E1: execution error (argv), nothing measured. E1b: runner stopped (exit 141) at 184/272; its frozen identity parser refused all 184 completed pairs (spaced custom-tuning names, '; '-joined kernel names); 88 unrun. Post hoc with E1c's scorer (descriptive): 177/184 | S39-S57, S63 |
| E1c (phase 13) | The product verifier's bench path vs research labels, same 272 exposed rows, eight lanes | PASS 265/272 (>= 255); 0 refusals, 0 ties; gains 130/136, losses 135/136; median gap .0119 | D37, S62-S63 |
| cov12/cov12b | Coverage builders | cov12 DONE. cov12b DONE: decided all 47 unreleased and all 98 side-output files; P16 timed (descriptive); P17, P19 and P20 withdrawn unrun at the wind-down; per-family blockers handed to phase 13 | S22, S32, S55-S57 |
| ga2r12 | GA2 removal mechanism (exposed only) | H0 descriptive: Fp8 cuts pool X1 GA2 removal error .241 -> .077 yet calls only 3 of 94 gains (Slurm node 2/45). H1 withdrawn unrun; no H2 freeze | S32, S57 |

### 3. Coverage envelope [V]

**Measured (cumulative coverage, not one inference set).** 42,889 distinct held-out MI300X incumbents: 20,371 covered before the phase-12 sweeps, SG2's 1,000, and the sweeps' 15,618 pool and 5,900 Slurm-node first passes (pool 36,989 in all). They lie in 158/859 gfx942 logic files (`tools/steer12/envelope.py`, pool and Slurm coverage unioned; S51-S53, unchanged since the sweeps closed).

**Envelope.** The 859 files split into three parts.
- **491 files hold no default MI300X SPX incumbent.** These are outside the product's MI300X scope by construction, not modelling gaps.
  - FreeSize (195): never the exact top-1.
  - Stream-K (100): `ExperimentalStreamK` rows, skipped unless `TENSILE_SOLUTION_SELECTION_METHOD=2` (`ExactLogicLibrary.hpp:84-88`).
  - Experimental selector (16).
  - Different CU count (180). 21 need CPX (38 CU) and 7 need DPX (152 CU) partition modes; 152 need CU counts no MI300X mode gives: 80 (70 files), 20 (32), 228 (30) and 64 (20).
- **368 files hold default MI300X SPX incumbents.** 158 of them are covered (42.9%).
- **210 in-scope files stay uncovered,** by first reason:
  - Side outputs (98), with no P1 price: amax 33; gradient 31 (fp8 B 16, B 6, D 5, A 4); auxiliary E 20; X3 additional output 12; fp8 E 2. cov12b B4 found +0 bindable for amax, gradients and X3; B8 offered 2 auxiliary E and 1 fp8 E (P17, withdrawn unrun at the wind-down).
  - Other ABI (42): converted MFMA type 12; c32 9; c64 9; not strided-dense 8; int8 destination 4.
  - Unreleased (46): cov12b decided all 47 and offered 2 (P16 covered; the second, P20, withdrawn unrun).
  - Exhausted (10): every key already used in calibration or exposed sets, so none can be held out.
  - X3 Equality with no matcher (6).
  - Others (8).

**What the product can address [V].**
- Every MI300X edit measured in phase 12 is a GSU change; the gfx1201 W/V edits are WGM. S38 checked `SupportUserGSU` on the 20,258 rows revealed through P16/S04; the later closing rows were not rechecked.
- Library-wide, 182,923 of 240,305 gfx942 solution entries carry that flag, and WGM is customizable on all but 80.
- The 180 CU-count and 100 Stream-K files need other hardware modes or selection settings, not more modelling.

### 4. Pool and process [V]

- Pool sampled inactivity 06:07:46-12:29:11 was 78.07% (355 samples); since the owner's 07:05 target it was 77.70% (301). These are 60 s samples, not bounds. After 08:33 the pool was supply-bound: every frozen held-out batch had been timed, and no filler ran (owner 07:58). From 10:58 it was idle at the phase boundary until E1c used all eight GPUs, 12:18-12:27.
- Every reveal was replayed. D27, D18, D24 and D13 held.
- Disk fell to 48 GB at 11:29, below the 50 GB floor, after the three phase-13 worktrees. It was back at 75 GB at 11:31 after four closed phase-12 worktrees were removed (S58), and it was 74 GB at 12:29.

## 2026-12-18 12:32 PST - S-P: Phase-13 product: options compared, the architecture as launched, handoff patches and the gfx1260 path (tightened in place 12:45 per review-13 R240-R245, S65) [D, H, V as tagged]

### A. Options compared (owner 09:03 framing)

| Option | What ships | Evidence for | Evidence against | Recommendation |
|---|---|---|---|---|
| A1 Pure analytical gate | the graph enables an edit when predicted faster | magnitude/rank skill | SG fail; SG2 fail (2/4/3 of 9 calls); gain calls win 38/458; addition calls 4/376; stock Origami's analytical estimate does not read GSU or WGM at all (B-1, source level), so it is the zero predictor for these edits | no |
| A2 Analytical estimator only | opt-in Origami what-if estimates (handoff patches) for developers | magnitude skill; handoff's own recommendation keeps stock defaults | no decisions | yes, as a component |
| A3 Hybrid screen + fast verification | drop additions; rank removals by the structural queue (natural GSU, then M*N), with graph magnitudes for expected value; verify on device through the library's custom-GSU path; ship only measured wins with receipts | D29/D29c pass on SG2 (20% budget captures 67/70 gains); exposed curves agree; every revealed edit is runtime-expressible; verification costs about 0.9 GPU-s per S/T pair at research precision (pool P01-P16: 15,458 pairs in 1,731.5 s of suite time on 8 lanes; SG2 1,000 pairs in 71 s), against tune mode's default 5 min per shape | Q1 detected no ranking difference between the graph and the structural queue on any machine (exposed; all intervals cross zero); delivery needs a tuning-row column or logic patches; verification needs a reserved GPU and bimodal call times need a dispersion gate | **recommend** (E1c PASS 265/272 validates the bench sign measurement on the exposed roster): queue as the default ranker; the phase-13 head-to-head decides whether P1 replaces it |

### B. Product as launched (owner 10:47; `phase13/CONTRACT.md` on `pt/phase13-product`) [V for merges and tests, D for design]

**Scope.**
- Incumbent kernels only. Edits are runtime arguments of the same code object: GSU and WGM.
- No new kernels, no retuning and no substitution.
- A prediction never enables an edit on its own. Every shipped edit carries a measured receipt, and the incumbent is the default.

| Stage | Track and location | Status at 12:32 (pt/phase13-product `04ea93860a3`) |
|---|---|---|
| 1. Enumerate legal edits | A: `tensilelite/OptGraph/` (live legality oracle: a cloned Solution re-derived with `assignDerivedParameters`; `optgraph.edits/1`; equivalence groups for reporting only) | merged through `c9b9e87fe21` (R187, R195, R218, R220, R222, R234). The A-1 guard splits tested active-signature collisions; groups can also form by a supplied code-object digest or by dominance (`equivalence.py:equivalence_groups`), so a group is no machine-code identity claim, and groups never share results. Edit IDs are stable logical IDs (logic-row-v1); provenance records the checkout state |
| 2. Score deltas | B: `shared/origami/edit_delta/` (`origami-analytical` and `formocast` backends; `optgraph.scores/1` with per-backend provenance) | merged through `be1bb88d8b0` (R188, R193, R207, R216, R219, R227). Stock analytical abstains on edits it does not model (B-1); unpriced reductions are refused; scores are bound to exact input bytes. Track B closed at 12:24 |
| 3. Rank | C: `utilities/optgraph/ranking.py` (removals by natural GSU, then M*N, then ID; additions only on request; estimates labelled by backend and unvalidated) | merged (R215, R221); unsupported-only removals stay queued (C-B1) |
| 4. Verify | C: zero-compile `hipblaslt-bench` index path; fixed-pair checksummed receipts (raw stdout is kept only by the E1c driver's log option; `BenchVerifier.verify` keeps none); CPU mock for dry runs | merged through `32740984a21` (R215, R231, R233). Admits f32/f16/bf16 outputs only: FNUZ outputs, 81 of the 113 E1c rule-wins, cannot be verified or delivered yet (R250, S65). **GPU check E1c: PASS 265/272** (frozen verifier `a205a691ac7`; the argv is unchanged since, and the parser and receipts are stricter) |
| 5. Emit | C: win-only `gsu`/`wgm` overlay rows in `TuningCacheStore`, checksummed to the complete cache row and running build; one atomic overlay from complete verification lanes; delivery needs a positive floor and the observed dispersion cleared | merged (R189/R206, R221) |
| 6. Apply | C: default-off guarded apply in the C++ heuristic path (validated overlay per `TensileDataGemm` instance, UID/key/profile/workspace/support guards) | merged `6b9a3a1a130` (R228). CPU evidence only; the device test of overlay launches (E2) was launched at 12:43 (S65). `hipblaslt-bench` never consults the overlay (it always passes a `GemmTuning`, R249); which public API paths reach the guard is an E2 output |
| CLI | C: `python -m optgraph {plan,score,rank,verify,emit,run}` with `--dry-run`, `--explain`, deterministic `optgraph.report/1`, exit codes 0/2/3/4/5 | merged. M3 PASSED at `04ea93860a3` (R248, 12:38): two independent gfx942 BBS dry runs byte-identical, 4 candidates, 3 previews, no verification or emission (also R194, R196, R226, R232, R234) |

### C. Integration points (file:line; read-only survey plus S38 checks; every file cited is identical to develop). Surveyed options; what shipped is table B

**Edits are runtime-expressible [V].**
- The 20,258 rows revealed through P16/S04 (S38) all sit on kernels with `internal.gsu` true; the closing rows (21,518 P/S first passes in all) were not rechecked. That flag is SupportUserGSU, read at `tensilelite/src/msgpack/SolutionState.cpp:1767` and checked at `ContractionSolution.cpp:5894`.
- Library-wide, 182,923 of 240,305 gfx942 solution entries carry `SupportUserGSU: true`. `SupportCustomWGM` is false on only 80 entries.
- The research launch is the same code object with edited kernel arguments (plus the PostGSU helper for GA2). That is the library's custom-GSU path.

**Verify step: no rebuild [V].**
- `hipblaslt-bench --api_method cpp --algo_method index --solution_index N --splitk G [--wgm W]` (`clients/bench/src/client.cpp:530-536,721-727`).
- It reproduces the research labels' signs: E1c 265/272 on the exposed roster [M, phase 13].

**Emit step: two candidate formats [V facts, D choice].**
- (a) A tuning-row GSU/WGM column.
  - Today rows carry solution_index, solution_name and kernel_name only (`rocblaslt/src/TuningCacheStore.cpp:405-512,626-628`).
  - Applying the column at heuristic time maps onto the existing `GemmTuning` split-K and WGM (`hipblaslt-ext.hpp:303-325`).
  - Pros: no rebuild, per-shape, and the existing cache/override/version-stamp machinery applies (`UserDrivenTuningParser.cpp`, `HIPBLASLT_TUNING_MODE`/`_OVERRIDE_FILE`).
- (b) Logic patches.
  - `tensilelite/Tensile/ExperimentalLibrary.py patch-logic --where <SolutionIndex...> --set GlobalSplitU=<g>` (1526; arguments 1877-1924), with `--matched-pair` for baseline and patched libraries.
  - Pros: ships in the library itself. Cons: a rebuild, and a logic edit changes every problem that row covers, not one shape.
- Shipped: (a), as checksummed overlay columns in the tuning cache (table B, rows 5-6).

**Pricing backend [survey; not shipped].** The opt-in mechanisms handoff (`handoff/origami-mechanisms`, 6 patches; stock defaults unchanged) is not integrated. The product ships Track B's `origami-analytical` and `formocast` backends.
- Origami's current runtime use stays as it is: Prediction rows call `origami::rank_configs` (`PredictionLibrary.hpp:381`), and launch-time WGM and Stream-K selection run unchanged.
- `model12/pricing.py` emits deployment=False by policy. The product goes further: prices never rank (`ranking.py:rank` orders by direction, natural GSU, M*N and ID), estimates are reported and labelled unvalidated, and only measurements decide.

**Where the tool lives [D proposal; shipped as the hipBLASLt utility `python -m optgraph`, table B].**
- A `screen` subcommand beside `patch-logic`/`find-index`/`bench` in TensileLite's `ExperimentalLibrary.py`, or a hipBLASLt utility next to `utilities/QuickTune/`.
- Inputs: a logic set or a workload shape list.
- Outputs: ranked candidates, verification commands, and verified rows with receipts (prediction, measurement, node, PCI device/revision, power cap).
- Optional later: tune mode (`HIPBLASLT_TUNING_MODE=tune`) adds the screened GSU variants of the incumbent to its candidates, so a fixed tuning budget is spent on predicted winners first.

### D. Handoff patches [V]

- **`handoff/origami-mechanisms`** (6 patches): opt-in single-launch Origami estimates.
  - The handoff itself recommends keeping stock defaults. It improves magnitude on fresh GA3 panels, not decisions.
  - In phase 13 it is not integrated. Track B ships `origami-analytical` (which abstains where stock estimation ignores the edit) and `formocast`, and the mechanisms patches stay an optional later backend.
- **`handoff/origami-gfx1260`** (3 patches): a legality-only gfx1260 descriptor. It is not integrated yet.
  - Track B's scorer refuses any architecture without a profile ("unsupported hardware profile"), so gfx1260 cannot be priced by accident.
- **`handoff/harness12-restorations.patch`**: not applied (S56). It targets the unmerged slim template, and the base `_common.md` already carries its rules.
- The older feature-enable handoffs (col-band-cap, col-transpose, uso2-start-count, cell38 swizzle, work stealing) are outside phase 13's runtime-edit scope.

### E. gfx1260 path

**Legality, not price [V].**
- `handoff/origami-gfx1260` (3 patches; 27 added header lines under `shared/origami/`) adds `hardware_t::get_unpriced_architecture` with gfx1260's addressable LDS and VGPR limits and checked LDS rounding.
- It adds no device model, timings or XCD guesses, and it keeps the enum refusals in `get_hardware_for_arch` and `is_hardware_supported`.
- Today the product's planner rejects non-gfx942 logic (`OptGraph/logic.py:28-29`), so gfx1260 screening is future work. Once enabled, the screen may enumerate and legality-check gfx1260 edits but must not rank them by price.

**Template [V on gfx1201].**
- The RDNA template is the gfx1201 WGM setup edge: W replicated on a second node (96 kernels), and V transferred to WGM 2->1 and 4->1 on 48 fresh kernels.
- Its structure carries over. Its constants are re-measured on gfx1260 with microbenchmarks before any frozen forecast, and verification on the device stays mandatory.

**Order [D].**
1. Legality-only screening.
2. Microbenchmark constants.
3. One frozen held-out panel per edit class before any ranking use.

### F. Acceptance and remaining gates

**Today.**
- E1c: PASS 265/272 (done 12:28).
- M3: PASSED at `04ea93860a3` (R248, 12:38), ahead of 17:30.
- E2, the overlay apply path on the device, moved from after EOD to today (S65): Track C and review-13 relaunched at 12:43; preregistration gated by review-13 before any GPU use.
- review-13 gates every merge. Every merge to date rests on a MERGE OK, and every track's CPU tests pass in the merged trees.
- No backend has validated accuracy on these edits. P1's validated pricing is still research code (`tools/model12/pricing.py` and its phase-9 to 11 dependencies), so the product labels every estimate unvalidated and ships only measured wins.

**After EOD, each preregistered.**
1. A ranker head-to-head on fresh removals from the first fresh stock gfx942 release: P1 vs structural queue vs area vs random, measured as gain captured per GPU-second.
2. E2 follow-ups beyond today's eight rows (WGM rows; a fresh, kernel-disjoint sample).
3. gfx1201 WGM edits through the same path.
4. gfx1260 legality-only screening.

## 2026-12-18 12:45 PST - S65: review-13 R240-R245 applied to S-V/S-P in place; M3 passed early (R248); all sessions closed; E2 launched, the device test of the product's overlay apply path [V, D]

**R240-R245 (review-13 on S-V/S-P at `0dd1a05b6a2`): all accepted. S-V and S-P were edited in place, and their headings say so.**
- R240: coverage and inference are now separate.
  - 42,889 is cumulative coverage: 20,371 before the sweeps, SG2 1,000, and 15,618 pool plus 5,900 Slurm-node first passes.
  - P1's inferential batches are P01-P15, P18, S01-S06, S08 and S09, on 21,517 eligible rows. P16 is descriptive (n=1) and P17 was unrun.
  - The `SupportUserGSU` check is scoped to S38's 20,258 rows through P16/S04.
  - The gfx1201 W/V edits were WGM, not GSU.
- R241: Q1 is "no detected difference": pool 10% is P1 53 vs queue 52 of 129, and all three intervals cross zero. The structural default is policy, not evidence that the graph adds no ranking value.
- R242: the 113 rule-wins are 80 remove2, 31 remove3, 1 add2 and 1 add3. At default settings, with additions excluded, at most 111 pass, and that is before the delivery checks. D37 validates exposed GSU bench signs only.
- R243:
  - The planner rejects non-gfx942 logic (`OptGraph/logic.py:28-29`), so gfx1260 screening is future work.
  - Equivalence groups can also form by code-object digest or dominance, so A-1 covers tested signature collisions only.
- R244: raw stdout retention is an option of the E1c driver, not general bench behavior.
- R245:
  - The mechanisms handoff is not integrated.
  - Prices never rank in the product (`ranking.py:rank`).
  - Surveyed options in S-P C are now separated from what shipped (table B).
- Also tightened: the product's default queue *excludes* additions (`--include-additions` opts in); it does not drop them.

**R246-R248 and closures [V].**
- A `baa1a6eb514` and C `36f5ee448a7` are MERGE OK if needed; both are notes and STATUS only.
- The integrated `04ea93860a3` is MERGE OK WITH FOLLOW-UPS. All 17 first-parent merges match CONTRACT and have verdicts; 3,276 source blobs, 129 A+C pytest plus four real-CLI tests and 261 CTests were rechecked.
- **M3 PASSED at 12:38:** two independent gfx942 BBS dry runs are byte-identical (`0183be0c4b3f...`), with 4 candidates, 3 previews and no verification or emission.
- Closures: Track A at 12:34, B at 12:24, C at 12:33 and review-13 at 12:38. Each is DONE with a clean finalize-history audit.
- The two docs-only tails are held for one final integration with E2's outcome, so review-13 checks a single new integration commit.

**E2 decision [D].**
- Why now:
  - The one open caveat on the product is R228: the C++ apply path has CPU evidence only. Review-13 closed with "C++ apply still needs a device test".
  - The pool has been idle since E1c ended at 12:27. At 12:40 the eight GPUs were free with no processes, and there was no HOLD.
  - The owner's 07:58 rule is to use idle GPUs only to unblock real North Star work. A delivered overlay row actually launching the incumbent with the verified GSU *is* "enable a feature on a tuned incumbent without retuning", end to end. This is not filler.
  - E2 was listed as post-EOD in S-P F; it moves to today.
- Specs: `orchestration/specs/codex-p13-cli-e2.md` and `codex-review-13-e2.md` (`39a42a23632`). I closed my own two finished tmux sessions (their runners had exited at 12:33 and 12:39) and relaunched both at 12:42:58. No new worktrees were created, and 75 GB is free.
- Design, frozen by C's preregistration and gated by review-13:
  - Build: on the pool, CPU-only (`ptpool.sh nogpu`, at most -j 64), from a *copy* of the E1c build's source. The E1c binaries are never written. Patched files must equal `e08c461685e` by sha256 before the patch.
  - Rows: eight E1c product-rule wins, one per lane, each the largest margin in its lane among keys the product's verifier admits (amendment A1, below). They are recomputed independently by review-13 from E1c's private journals.
  - Product path without hand edits: `plan` -> `verify --verifier bench` (eight lanes) -> `emit --overlay`.
  - Checks per delivered row, through a public-API consumer (A1), not `hipblaslt-bench`:
    - (a) the opt-in plus the cache launches E1c's T identity;
    - (b) no opt-in launches E1c's S identity, and with neither, exactly the unpatched library's launch;
    - (c) a checksum-altered row and a foreign-build-stamp row (with a valid recomputed checksum) are refused and fall back;
    - (d) descriptive timing against E1c's medians.
  - PASS needs at least 6 of 8 delivered, with (a)-(c) on every delivered row. There are no retries or replacements.
- Controls:
  - GPUs 0-7 are assigned in writing (C's ORCHESTRATOR, 12:43:08), *only after* steering relays review-13's GATE OK.
  - Each lane runs under its own exclusive lock, with HOLD honored and device metadata recorded before and after.
  - Evidence is copied to the workstation for a read-only replay.
- Deadlines: "not feasible" by 14:30; preregistration by 15:00; result by 17:00; DONE by 18:00.

**Review-13's first E2 design checks (R249, R250) and amendment A1 (12:47:11; sent to C and review-13) [V, D].**
- R249: stock `hipblaslt-bench` passes a `GemmTuning` even for default zero values (`testing_matmul.hpp:6744` -> `hipblaslt-ext.cpp:1008` -> `rocblaslt_mat.cpp:1897`), so `tensile_host.cpp:7865` never consults the overlay there. The bench stays the verifier. The apply checks need a public-API consumer (`algoGetHeuristic`, then `initialize(algo, workspace)` with no tuning object), compared by E1c stage digests rather than the suffix.
- R250: the per-lane maxima (rows 208, 121, 130, 211, 236, 253, 230, 103) all have FNUZ outputs, which `bench.py:check_key` rejects (`d_type` must be f32, f16 or bf16). I reproduced both the maxima and the type split:
  - all 113 rule-wins have FNUZ inputs, which are admitted;
  - 81 have FNUZ outputs (bf8 46, f8 35), which are not;
  - 32 have bf16 (15), f32 (9) or f16 (8) outputs, with 3-6 in every lane.
- A1:
  - Row rule: per lane, the largest-margin win among keys the verifier admits. By D type, that provisionally gives rows 256, 137, 218, 155, 124, 181, 214 and 95; C confirms admission with `check_key`, and review-13 recomputes.
  - No product or library change inside E2.
  - The apply checks run through a public-API consumer linked to both libraries. C must also say which public API paths reach the apply guard (the C API `hipblasLtMatmul` path and the C++ ext path), and list those that do not as product limitations.
  - The FNUZ-output extension is a separate, later gated candidate.
- Product finding [V]: today's verifier cannot verify or deliver FNUZ-output GEMMs, 81 of the 113 E1c rule-wins. That is recorded in S-P B row 4.

**Pool [V].** Sampled inactivity was 78.92% over 06:07:46-12:44:31 (370 samples) and 78.71% since 07:05 (316). These are 60 s samples, not bounds. The pool was idle 12:27-12:44.

## 2026-12-18 13:03 PST - S66: E2 preparation (R251-R255); the stock product covers 0 of the 113 E1c timing wins; Track A relaunched for auto-GSU resolution [V, D]

**E2 preparation [V].**
- Track C pinned the E2 build at `7f664aa443c` and review-13 audited it (R253):
  - all six library files equal `e08c461685e` before the patch and `04ea93860a3` after it;
  - the host library and bench are built on the pool (CPU only), with a full product stamp;
  - the two build caches agree on 414 normalized entries.
- Review-13 still asks C to pin, at the freeze:
  - the ROCm-CMake dependency copy, with a file-manifest hash;
  - both build-cache digests, the binaries, and the full E1c kernel pins.
- **R251: geometry, not symbols.** For all eight A1 rows, S and T launch the same single kernel symbol: these are GA3 (single-kernel) removals, so a symbol-only check cannot detect a silent fallback. The checks must use dispatch geometry from a frozen observer.
  - The E1b witnesses fix the geometry: S global X is exactly twice T's (for example row 155, 73,728 vs 36,864; local 256).
  - My own read of the witnesses agrees for all eight rows.
- R252 and C confirm the A1 rows independently: 256, 137, 218, 155, 124, 181, 214, 95.
- **Planner-input specialization (C, `1a093848b6d`; review-13 R254).**
  - All eight incumbents have `GlobalSplitU: -1` (automatic). The stock planner proposes no GSU edit for those (`OptGraph/enumerate.py:_candidates`, "Never infer an auto value").
  - C therefore specialized the *planner input only* (auto -> 2, the value `calculateAutoGSU` gives on these keys), pinned by digest. Installed kernels, the cache, product source and product outputs are untouched.
  - Steering (12:58:26) accepted this as a **labeled test scaffold**: E2 tests the C++ apply path on a device, not product planning. Frozen dispatch geometry must show S at runtime GSU 2 and T or the overlay at GSU 1.
- Source check of R249 (mine) [V]:
  - the bench initializes every candidate with a tuning object (`testing_matmul.hpp`, `initializeCandidate`);
  - the apply guard needs `!tuning` (`tensile_host.cpp:7865`);
  - the overlay is attached only in `rocblaslt_algo_get_heuristic_cpp` (`rocblaslt_auxiliary.cpp:3909,4040`).
  - So only the C++ ext API without a tuning object can reach the overlay. R253 found no other path. E2 will record this as a product limitation.

**Coverage finding [V; review-13 R255 independently, steering's own type split].**
- On E1c's 113 timing-rule wins, the stock product (`04ea93860a3`) can plan *and* verify the measured GSU edit for **none**:
  - the 80 GA2 removal wins and the 1 GA2 addition all have FNUZ outputs, which `bench.py:check_key` rejects;
  - the 31 GA3 removal wins and the 1 GA3 addition (row 21) are admitted by the verifier, but all 32 incumbents are `GlobalSplitU: -1`, which the planner refuses.
- So E2's apply test does not show end-to-end product coverage. The product's architecture and safety are validated (E1c, M3, review-13), but its reach on the measured win population is nil until two gaps close:
  - automatic-split planning (Track A);
  - FNUZ outputs in the verifier (Track C).
- I asked review-13 (13:02) whether the 81 FNUZ-output incumbents also have automatic splits. That decides whether the FNUZ fix alone unlocks them.

**Decision: close the gaps today, gated [D].**
- Track A was relaunched at 13:02:57 (spec `orchestration/specs/codex-p13-tensile-autogsu.md`). The task is to resolve `calculateAutoGSU` exactly for exact keys and propose GSU edits from the resolved value.
- Requirements:
  - a step-by-step port with constants cited;
  - the resolved split must equal the runtime split implied by every exposed E1b witness (S X over T X), used as unit-test fixtures only;
  - no schema change; explicit-split outputs stay byte-identical;
  - B and C must accept the new records unchanged;
  - the stock planner must reproduce E2's specialized edits without specialization.
- Safety: verification still gates every delivery, so new candidates cannot ship without measured wins.
- Deadlines: "not feasible" by 14:30; candidate by 15:30.
- The FNUZ verifier extension follows R255's answer. Its owner is Track C, after E2's preregistration is gated.
- If either change misses review by about 17:30, it stays a candidate on its track branch, and the EOD product remains `04ea93860a3` plus documentation.

## 2026-12-18 13:12 PST - S67: R256 splits the blockers; Track B relaunched to price auto-split edits; Track C takes the FNUZ admission after E2's preregistration [V, D]

**R256 [V, review-13; confirmed with the masked CLI].**
- All 80 FNUZ-output GA2 removal wins are also `GlobalSplitU: -1` in the exact incumbent.
- Across the 113 timing-rule wins, the fixes needed are:
  - 80 need both fixes, auto-split planning and FNUZ admission;
  - 32 need only the auto-split fix (31 GA3 removals and the admitted addition, row 21);
  - one, row 87 (an FNUZ addition on an explicit GSU 1 Equality incumbent), needs only the FNUZ fix plus the addition opt-in. The stock CLI already plans its GSU 1->2 edit.
- Descriptive, not a claim: every timing-rule *removal* win on E1c's exposed roster sits on an automatic-split incumbent. *Corrected in S70:* the base rate is 269 of the 272 E1 rows (Track A's replay), so this says nothing about why removals win.

**Track B relaunched at 13:09:57 [D]** (spec `orchestration/specs/codex-p13-origami-autogsu.md`).
- Track A's design note (13:06): at `04ea93860a3`, `edit_delta/score.py.in:check_derived_changes,incumbent` refuse an edit whose `from` differs from the raw `-1`, or that carries an unknown derivation. The new auto-split edits would be queued but unpriced, leaving no predicted delta before measurement for 112 of the 113 wins.
- B's change:
  - accept exactly `derived_changes.AutoGSU = [-1, from]`, with `WorkspaceCheck` changing only the requested split;
  - price from base `GlobalSplitU = from`;
  - do not recompute `calculateAutoGSU`; Track A owns TensileLite semantics, and B checks consistency only;
  - keep every other refusal.

**Track C's FNUZ admission (13:05:14) [D].**
- This is a separate gated candidate, started after the E2 preregistration is posted.
- Scope:
  - encode FNUZ outputs exactly as the tuning cache does;
  - FNUZ bias, aux and scale defaults from the client sources;
  - echo checks;
  - a read-only replay of every E1c FNUZ row's raw logs through the stricter parser;
  - a native overlay test with an FNUZ-output key.
- "Not feasible" by 14:30; candidate by 15:30.

**Schedule.**
- Three product candidates (A, B, C-FNUZ) are due by 15:30. Each needs a review-13 MERGE OK; anything not reviewed by 17:30 stays on its track branch.
- E2 continues independently on the library patch at `04ea93860a3`.
- A stretch option for after integration: if the fixes land by about 15:30, a preregistered, kernel-disjoint product run on the pool would be the first product-level held-out test. It would freeze plan and predictions before timing. This is undecided [D pending].

## 2026-12-18 13:19 PST - S68: E2 ran once. The written predicate is met (7 of 8 delivered, 7 of 7 pass); the frozen aggregate replay aborted on lane 1's pre-bench refusal. Two follow-ups [M, V]

**Run [M].**
- Gate: review-13 R257 (13:14:00), only for Track C's `d527b172fe9` (freeze `a3a22754d1d0...`). Steering relayed it in writing at 13:14:37 with GPUs 0-7.
- Pool check at 13:13:35: eight locks free, no GPU processes, no HOLD, 127 GB free.
- One attempt, about 13:15-13:16. Device metadata was the same before and after: gfx942 SKU, PCI IDs and revision, VBIOS, 750 W caps, ROCm 7.2.0, D37 code objects and loader inventory.
- Record: `pt/p13-cli` `a738b42acd2:polymorphic-tensile/sessions/codex-p13-cli/e2-observations.json`. Private device tree `30690fdac0d8...`, identical on the pool and the workstation.

**Outcome. Both statements stand; neither replaces the other.**
- **Written predicate met.** 7 of 8 rows were delivered by the product's own unchanged `verify` -> `emit`, and all 7 passed (a), (b) and (c).
  - (a) With `HIPBLASLT_TUNING_OVERLAY=1` and the emitted cache, every opt-in launch applied GSU 1 on the same installed UID.
  - (b) Every no-opt-in run launched auto GSU 2, including the patched library with the cache but no opt-in, and both libraries with neither setting.
  - (c) The checksum-altered row and the foreign-stamp row (with a valid recomputed checksum) were both refused and fell back to GSU 2.
  - Output witnesses passed everywhere. There were 1,862 checked dispatches across 77 public-API invocations (42 controls and positives, 35 descriptive timing).
- **Frozen aggregate replay did not issue a verdict.** Lane 1 (row 137) refused *before any bench call*: `ptpool.sh:probe` reported "unknown KFD ownership" during the guarded idle check (exit 1, no lane directory, nothing verified or emitted). `e2_replay.py:replay` rejects any nonzero worker exit ("incomplete workers").
- Review-13's independent CPU replay (R258) agrees on every delivered lane and on the refusal: "no unqualified frozen-run PASS; report both". There was no retry, replacement or bundle edit.
- **What E2 establishes [M, scoped].** On seven exposed incumbents, a product-emitted overlay row makes the library launch the incumbent with the verified GSU through the public C++ ext API without a tuning object. Without the opt-in, or with a damaged or foreign row, it launches exactly the default. This answers R228's device caveat for that API path.
- **What E2 does not establish.**
  - Stock end-to-end delivery: the planner input was specialized auto -> 2 (S66).
  - The C API path, which never reaches the guard.
  - Any speedup claim: (d) is descriptive and kept private.
  - Fresh accuracy.

**Follow-ups [V, D].**
1. *Idle-probe race (tooling).* `probe` exits on any `rocm-smi --showpidgpus` output it cannot attribute ("Unable", or a count mismatch).
   - Hypothesis [H]: with eight workers starting together, a sibling E2 worker's process start or exit produced that transient output. Nothing points to another user's job, and my 13:13:35 check found no GPU processes.
   - E1c staggered its lane starts by about 2 s and had no refusal. Any further pool run staggers its starts, and the probe should retry briefly before refusing (orchestration tooling, not product).
2. *Product determinism (Track C, requested 13:19:14).*
   - Recomputing the seven records on Python 3.12.3 instead of the pool's 3.10.12 changes row 256's T `sd_log` by one ULP. Every decision and dispersion verdict is unchanged, but `overlay.py:checked_win` compares exactly, so a cross-version replay is refused. That breaks the CONTRACT's determinism rule and the README's "Python 3.10+".
   - Fix: a version-stable sd computation with a cross-version test, as a separate commit in C's next gated candidate. The D37 and E2 bundles stay as historical records.

## 2026-12-18 13:25 PST - S69: Track B's AutoGSU reader integrated (R260/R261); E3 preparation assigned to Track B [V, D]

**Integration [V].**
- `pt/phase13-product` `576edb032b6` (13:21:58) = `04ea93860a3` + B `9946b06f8a9` (code `4539530d2a8`; review-13 R260 MERGE OK WITH FOLLOW-UPS; merge `9bab9e67132`) + a CONTRACT commit:
  - an E2 bullet;
  - a coverage-gap bullet;
  - the stray blank line before the E1c bullet removed;
  - a merge-log row.
- My checks: the merged file set equals B's diff, and every merged blob equals B's tip; B's paths only (`shared/origami/**` and its session files); confidentiality scan clean; fast-forward push.
- Review-13 R261 integration PASS on `576edb032b6`: 261/261 CTests, 129 pytest + 4 real integration, M3 seeds 13/37 identical (`42e814694efd`).
- R260: for problems with an explicit split, every candidate and score is byte-identical to `04ea93860a3`. Only provenance fields differ in full reports.

**E3 preparation [D], assigned to Track B at 13:25:36, CPU only, due 15:15.** E3 is the first held-out *product* test.
- Fresh incumbents:
  - auto-split removal candidates that support user GSU and are admitted by the verifier;
  - kernel-disjoint from every measured or fitted set of phases <= 12, with each source listed by ref and digest;
  - Formocast's fit data documented and excluded.
- Sample: 400 keys (8 lanes x 50), stratified by file, seed fixed, frozen before any score is viewed.
- Draft questions:
  - Q1 (primary): Formocast magnitude skill vs the zero predictor. Paired median |error| difference; pass iff the 95% bootstrap CI lies below 0; abstentions reported.
  - Q2 (descriptive): product yield, as wins per verified removal and GPU-seconds per win.
  - Q3 (descriptive): Formocast order vs the structural queue at 10% and 20% budgets.
- Predictions are frozen by the integrated product's plan+score and pushed before timing. The device run needs the A and C fixes integrated, a review-13 gate and a steering relay.
- If the fixes miss 17:30, E3 stays a gated preregistration for the next session.

## 2026-12-18 13:30 PST - S70: Track A's auto-GSU candidate and Track C's FNUZ and reproducibility candidate are in review; base-rate correction [V, D]

**Candidates (relayed to review-13 at 13:27:38 and 13:30:06) [V as reported by the tracks; review pending].**
- **A `d8f0a96013f`** (STATUS `f5ee702e54e`): `OptGraph/auto_gsu.py` ports `calculateAutoGSU` for exact gfx942 keys; `enumerate.py` emits GSU edits from the resolved split with `derived_changes.AutoGSU = [-1, resolved]` and `WorkspaceCheck` at that split. A reports:
  - its `replay_autogsu.py` matches 269/269 automatic E1b splits (191 GA2, 78 GA3) plus 3 explicit controls;
  - all 8 *unspecialized* E2 inputs rank the legal runtime 2 -> 1 edit first, and with B's reader their Formocast scores equal the specialized controls (closes R260's follow-up once review-13 confirms);
  - explicit-split M3 is byte-identical to the `04ea93860a3` planner;
  - 71 masked A tests, 152 A+C, 4 real CLI, 20 B adapter.
- **C `db4c5c93fbe`** (STATUS `298b1136ed6`):
  - `5c94e23125e` admits gfx942 FNUZ output keys with exact cache and bench types;
  - `db4c5c93fbe` pins the log-variance rounding for an exact cross-version replay;
  - plus the E2 session tooling and records;
  - no library or frozen-bundle change; CPU replays in `fnuz_replay.py` and `sd_replay.py`.

**Correction [V].** S67's descriptive remark (every removal win sits on an automatic-split incumbent) carries no information: 269 of the 272 E1 rows are automatic-split incumbents. The S67 line is corrected in place.

**If both pass:** the stock product will plan, price and admit all 113 E1c timing wins' edits. Additions still need `--include-additions`. That restores product coverage of the measured win population on CPU evidence. E3 would then be the first device test of that product on fresh incumbents.

## 2026-12-18 13:39 PST - S71: Tracks A and C integrated at `32a5273a57d` (R262, R263, R265, R266, R268); CPU coverage of all 113 E1c wins confirmed (R267); E3 proceeds on a project-disjoint claim [V, D]

**Integration [V].** `pt/phase13-product` moved from `576edb032b6` to `32a5273a57d`, pushed at 13:35:28. The update has three commits:
- merge `e1980cbd111`: Track A `f5ee702e54e` (code `d8f0a96013f`; R262 MERGE OK);
- merge `36c0211ab3a`: Track C `d75dbea0fa8`. Its code is `5c94e23125e` (FNUZ admission), `db4c5c93fbe` (cross-version sd_log) and `ad48d216745` (AutoGSU CU gate); verdicts R263, R265, R266 and R268;
- a CONTRACT commit. Section 1 now defines the automatic-split marker and the FNUZ admission, and the coverage-gap bullet records its closure on CPU.

Integration checks, all passed:
- the merged file set equals the union of the two track diffs (A 8 files, C 21, no overlap);
- every blob equals its track tip;
- every path is owned by its track;
- the confidentiality scan found 0 hits.

I asked review-13 at 13:38:16 to check the integration at the new tip. The branch now carries 20 first-parent merges, each with a verdict.

**Coverage [V, review-13 R267].** These checks ran on the combined fixes (A `d8f0a96013f`, B `576edb032b6`, C `db4c5c93fbe`):
- All 113 E1c wins join to unspecialized one-key plans. Each passes `plan_edits`, `score_edits`, `rank` and `check_case`, with the exact bench argv (1,130 argv matched).
- Formocast prices all 113; the analytical model abstains on all 113.
- The 111 removals rank first by default. The 2 additions (rows 21 and 87) need `--include-additions`.

This is CPU coverage of the measured win population, not delivery. R268 found the R267 coverage and scores unchanged after C's CU gate.

**R264 closed [V, R268].** `bench.py:check_key` (lines 68-69) now refuses an AutoGSU edit unless the key is gfx942 with 304 CUs. Review-13 replayed E1c row 2: 304 CUs is admitted, 228 is refused. The gate checks only the declared key; E3's lanes must read the live device.

**E3 claim bound [D].** Track B reports (`b9758ee415b`) that Formocast's upstream fit roster cannot be established:
- upstream `1c10e07a1b34` mentions profiler measurements but lists no kernels;
- upstream PRs 4907 and 6058 describe BBS experiments, not a fit manifest;
- the gfx942 constants are an opaque 232-byte table (`formocast_simulator.cpp:getHardwareConstants`).

Decision (13:38:16): proceed on a bounded claim.
- Held-out means project-disjoint: no solution UID or kernel in the sample was measured or fitted by this project in any set up to now, phase 13 included.
- The unknown upstream fit roster is a named limitation in the preregistration and in every E3 statement.
- B lists every fitted or tuned state in the backend, with file:line. If the 232-byte table is the only fitted state, B may argue that it cannot store per-kernel answers (at most 58 float32 values, shared by all kernels), labeled as reasoning, not proof.

Why proceed: E3 tests the North Star loop (a delta predicted before measurement, and only verified wins ship) on incumbents this project has not seen. Project-disjointness is the property this project can certify; overlap with upstream data is stated, not hidden.

**E3 schedule [D].**
- C, by 15:00, a run-protocol candidate:
  - the frozen replay counts a pre-bench refusal as a refusal and finishes;
  - staggered lane starts;
  - at most 3 logged retries of the pre-bench idle probe only, with no retry after timing starts (R185);
  - a live gfx942/304-CU device check per lane;
  - PCI device and revision and the 750 W cap recorded per lane;
  - a masked dry run against the E1c verifier `a205a691ac7`.
- B, by 15:15: exclusion counts by source, the frozen sample digest and the preregistration draft (Q1 primary: Formocast magnitude skill against the zero predictor; Q2 and Q3 descriptive).
- Review-13 gates both, by about 15:45 if possible. The device run happens only after steering relays the gate.

**Pool [M].** Sampled inactivity since 07:05 is 81.33% (367 one-minute samples, 07:05:54-13:37:25), and 81.17% since the first sample (421, 06:07:46-13:37:25). These are samples, not bounds. The pool has been idle since E2 (13:16). Its next real use is E3, after the gate; no filler runs (owner, 07:58). The 13:38 watchdog SLURM_IDLE alert repeats a known state, unchanged since 09:45:54: the phase-12 Slurm sweeps have ended, and no gated phase-13 work targets that node. E3 runs on the primary pool only, so it uses one SKU and one machine.

## 2026-12-18 13:57 PST - S72: integration at `32a5273a57d` passes (R269); E3 sample frozen score-blind (400 keys) and its preregistration finalized (`87f6e2af45a`) [V, D]

**R269 integration PASS at `32a5273a57d` [V, review-13].**
- 3,278 blob matches.
- Masked tests: 261 CTests, 159 pytest and 4 real CLI cases.
- M3 seeds 13 and 37 are identical (`2ea6f06f6279`), so M3 passes again at this tip.
- R267 repeated: 113 prices and admissions, 1,130 matching argv, 111 default removals, additions 21 and 87 opt-in.
- R268 repeated: row 2 is accepted at 304 CUs and refused at 228.
- The new CONTRACT text (Automatic split, Precision admission, Coverage gap) is accurate.

**E3 sample [V as reported by Track B; review-13 gate pending].** Track B froze it at `1d48cba7d55` (13:53), before any score. All counts below are CPU counts.

Population:
- 35,595,928 exact keys were examined in the default gfx942 GridBased and Equality logic.
- 28,432,067 resolve to split 1, and 1,427,184 are not automatic.
- Project-identity exclusions remove 4,533,443 keys after compiled alias closure, and 385,263 more through YAML kernel names.
- 61,390 keys remain available, in 2,061 slots across 97 files and 541 alias components.

Sample:
- 400 keys, one per component, from 84 files: 377 GridBased and 23 Equality, 83 with FNUZ outputs, 50 per lane, all batch one.
- Digests: sample `0b84e45eb0f9...`, ordered edit IDs `3d8e3d0e8133...`.
- All 400 plan a legal runtime removal carrying `AutoGSU` and `WorkspaceCheck`.

Disclosed change: a preliminary count with a 16-row per-file ceiling admitted only 365, so B raised the cap to 40 before any prediction or measurement; the actual maximum is 20. I accept this as score-blind.

**Formocast state audit [V as reported, `edbb0ddfd90`].**
- The 232-byte gfx942 table decodes to named hardware fields: 228 literal bytes plus 4 zero bytes.
- Many other shared literal rules and thresholds sit in the simulation path, so the table is not the only tunable state.
- No per-kernel response table was found.
- B labels as reasoning that the shared rules cannot store per-kernel answers but could still have been shaped by the same kernels. That is why E3 cannot claim upstream-fit separation.

**Preregistration finalized [D].** `orchestration/specs/e3-prereg-final.md` was pushed at 13:56:21 (`87f6e2af45a`), before any E3 score existed. It binds B's `E3.md` (SHA-256 `99b437f37cb3...`), the sample and the product tip. It accepts Q1 (sole primary: Formocast magnitude skill against the zero predictor), Q2 and Q3 as drafted, and adds:
- F1: order of operations. B freezes the integrated product's predictions; review-13 gates the sample, the preregistration, the protocol and the freeze; then steering relays, the lanes run, and review-13 replays.
- F2: Q1 gives a verdict only with at least 100 eligible pairs.
- F3: review-13 recomputes Q1-Q3 independently before any verdict.
- F4: the device split. Record S's split where it can be done without touching the timed calls; a mismatch makes the row unverified, and an unobserved split is a stated limitation.
- F5: pool rules, the live gfx942/304-CU check, the PCI device and revision and the 750 W cap recorded, and a 45-min hold rule per lane.
- F6: result wording.

**Track C protocol progress [V as reported, CPU only].**
- `e3_device.cpp` is a device witness reporting architecture, CU count and PCI bus.
- Idle-probe retries are bounded.
- `cce638cb8bb` runs the lanes once and replays refusals without dropping the panel.
- E2 lane 1's cause is not recoverable: no `--showpidgpus` output was archived.

The candidate is due 15:00.

## 2026-12-18 14:17 PST - S73: E3 sample, preregistration and forecast freeze gated (R271, R272, R275); run-protocol gaps found and closed (R270, R273, R276, R277); A and B tails merged (`60fb4ce7879`) [V, D]

**Amendments [D].** All three were added to `orchestration/specs/e3-prereg-final.md` before any forecast or timing existed.
- F7 (`82d6a777a24`, 13:57:57; per R270): Q2's GPU cost is one interval per lane, from its first attempt (a pre-bench refusal included) through its terminal record. Every probe and device event must carry ordered, bounded integer times; a record that fails this fails integrity.
- F8 (`b505aa932f0`, 13:58:39; per R272): the 45-min cutoff holds at a row boundary. A row in progress keeps its actual status and is never relabeled unattempted.

**Gates [V, review-13].**
- R271: sample GATE OK.
- R272: preregistration `87f6e2af45a` GATE OK.
- R274: an independent redraw of the full census (35,595,928 keys) matched all 11 files.
- R275: B's forecast freeze `e9fafa6d05f` GATE OK. It was computed 14:00:11-14:00:56, after the F7 and F8 pushes. Review-13 regenerated the full plans (`40695a048c53`) and scores (`d0ba7c798036`):
  - 384 numeric Formocast forecasts and 16 abstentions (13 rejected simulator launches, 3 XCC-group divisibility refusals);
  - the analytical backend abstains on all 400;
  - 79 of the 83 FNUZ keys have numbers.

All gates carry the claim bound and grant no timing clearance.

**Protocol gaps closed [V, review-13].**
- R270, closed in R273 at `45ba63a77ce`: probe intervals were unchecked, and refusal costs could be dropped.
- R276, closed in R277 at `04a0744d1b8`: a HOLD or low disk between probes invalidated a lane's refusal and lost its cost. Review-13 replayed four simulated holds independently.

Still open before any relay:
- the final protocol gate;
- installed-identity bindings on the pool's library;
- F4 (device split witness or a stated limitation).

**Archive caveat [V as reported by Track B].** All 400 UIDs map to one main code image each, but the archived solution indices differ between archives on 8 rows (95, 106, 123, 177, 196, 248, 332 and 358). The runner must bind each UID to the index of the library actually installed on the pool; it must never guess. By archived recipe the sample has 273 GA3 and 127 GA2 removals, so F4 matters most for the GA3 rows.

**Integration [V].** `pt/phase13-product` moved from `32a5273a57d` to `60fb4ce7879` (pushed 14:16:56). It merges A's docs tail `b965fb56ee2` and B's tail `48d0a38e718` (E3 frozen sample, forecasts and records), both R278 MERGE OK.
- The merged set equals the union of the two tails (2 + 30 files).
- Every blob equals its tip, and all paths are session- and notes-owned.
- The confidentiality scan found 0 hits. B's session directory is 1.8 MB (largest file 215 KB).
- No code changed. The product branch now carries the frozen E3 inputs before any timing. E3's code pin stays `32a5273a57d`.

**Pool [M].** Sampled inactivity since 07:05 is 83.01% (404 samples, 07:05:54-14:16:14), and 82.66% since the first sample (458). These are samples, not bounds. The pool has been idle since E2 (13:16) while E3's gates proceed; no filler. Workstation disk: 69 GB free.

## 2026-12-18 14:37 PST - S74: E3 attempt 1 failed at launch (8/8 lanes refused before the bench: the device helper needs GLIBCXX_3.4.32); no outcome exists; F9 allows one repeat after a gated build fix (R287) [V, D]

**Gates before launch [V, review-13].**
- R281: installed CPU bindings OK. 400 rows across 26 releases; 284 loaded indices differ from their source slots; 127 GA2 and 273 GA3.
- R282: R279 and R280 closed (HOLD during the untimed witness; absolute-grid check).
- R283: reference protocol `644ed96d75eb...` reconstructed independently (4,000 argv; both helper binaries rebuilt byte-identically).
- C's CPU-only pool preflight (authorized 14:27:05): 351/351 staged files verified before and after; library manifest `8fc65ed29d5d...`.
- R284: TIMING GATE OK for candidate `094ce0ee5a7`.

**Launch [M, records].**
- My read-only pool check at 14:33:27 (pool clock 22:32:33Z, about 54 s behind): 8/8 locks free, no HOLD, no KFD process, 8/8 GPUs at 0% use, no run directory, 127 GB free.
- Written relay at 14:33:38. C launched once at 14:34:03.
- All eight lanes ended with a pre-bench refusal (exit 4). The device helper `e3-device` failed to load: the pool's libstdc++ lacks `GLIBCXX_3.4.32`. Review-13 (R286) traced the symbol to `_ZSt21ios_base_library_initv`, the iostream initialization in newer GCC runtimes.
- No HIP device query, geometry witness or timed slot ran. Lane intervals total 12.536829566 s.
- R285 (the F3 replay) matches all 386 evidence files and C's statuses and costs exactly. E3 attempt 1 has **no verdict**: Q1 n = 0, Q2 0/0, Q3 undefined.
- The one-minute pool samples at 14:34:17 and 14:35:21 read 0% on all GPUs. They are samples, not continuous evidence; the lane records are the evidence.

**Cause [V].** The preflight hashed the helper binaries but never load-checked them on the pool. The helper was compiled on the workstation, whose newer C++ runtime the pool does not have. Review-13 says it missed helper-loader coverage at R284: the startup pins covered only the bench.

Process lesson: a preflight must load-check (`ldd -r`) every executable and preloaded library the lanes use, on the target machine, not only hash them.

**Decision F9 [D] (`c06508768e0`, accepted by review-13 at R287; correction and conditions in `1df0c5dd07c`).**
- A run with zero device observations and zero timed slots is a failed launch, not a measurement. It may be repeated **once** as attempt 2 after a gated fix.
- Only the helper build may change: built on the pool with its toolchain, or linked against static libstdc++. Protocol, bench and sources stay exact; only the helper binary digests change.
- The preflight adds masked `ldd -r` checks of the helper, the bench and the bench with the witness preload, keeping full outputs.
- Attempt 1 stays in the record, and its 12.54 s is reported separately.
- Why: the one-shot rule prevents outcome-dependent retries, and no outcome exists. E2 was not retried because seven of its lanes had produced outcomes.
- If attempt 2 cannot be gated by about 15:45, or also fails before any device observation, E3 stops and is handed off.

## 2026-12-18 15:02 PST - S75: E3 attempt 2 ran (R288 gate, relay 14:43:39): 4 lanes timed 200 rows, 4 lanes refused before the bench; all 200 geometry witnesses match the planned split; F3 replay pending [M, V, D]

**Gate and launch [V, M].**
- C rebuilt both helpers on the pool with its own toolchain (GCC 11.4, glibc 2.35) from identical sources. Only the two helper hashes changed, and restoring them reproduces the R284 protocol exactly. The new protocol is `e009a331dc50...`.
- The F9 preflight `bf7be1402847...` ran `ldd -r` checks on the helper, six host tools and the client in each of the 26 library contexts, plus the 26 witness-preload contexts. Review-13 checked all 59 raw loader results.
- R288: TIMING GATE OK.
- My read-only pool check at 14:43:30 (pool clock about 54 s behind): 8/8 locks free, no HOLD, no KFD process, 0% use, a fresh run directory, the attempt-1 tree preserved.
- Written relay at 14:43:39. C launched once at 14:44:02.

**Outcome [M, as reported by C at `29446eb93c5`; F3 replay pending].**
- Lanes 0, 1, 2 and 5 passed the live gfx942/304-CU check and completed: 50 verified rows each.
- Lanes 3 and 7 refused before the bench (unknown KFD ownership after three probes); lanes 4 and 6 refused as not idle. Their 200 rows are unattempted, with zero slots.
- Totals: 200 verified rows, 2,000 timed slots and 200 S/T geometry witnesses, with **no resolver discrepancy**. Each observed device split equals the split Track A resolved on CPU.
- Evidence: 4,448/4,448 files checked.
- Cost: attempt 2 lane intervals total 3,999.48 s; attempt 1 is reported separately (12.54 s). The completed lanes ran 964-1,049 s each, about 20 s per row including the untimed witness.
- No verdict before review-13's F3 replay.

**Refusal cause [V, read-only; hypothesis labeled].** C asked whether an external process was present.
- The one-minute samples have no reading inside the refusal window (14:44:02-14:44:28). Later samples attribute KFD use only to the lane GPUs (0, 1, 2, 5). GPUs 3, 4, 6 and 7, with no lane, read 1-8% use while siblings ran.
- A direct 10-s KFD attribution scan (20 snapshots) found only our own hipblaslt-bench processes or exited PIDs. Bench processes in startup or teardown appear with 0 DRM devices.
- The node's only other user ran 42 idle CI runners (docker-init, Runner.Listener, sleep), with none in KFD.
- No external process is established. Hypothesis: the per-lane idle probes raced the sibling lanes. E2's lane 1 refusal may share this cause. Design lesson for later parallel runs: one pre-launch idle check for all lanes, then per-lane checks that ignore the run's own process group.
- R289 wording, adopted: rows were allocated to lanes by an outcome-blind UID hash, and missingness from the four refused lanes is not proven random. R289 bounds Q1 to n <= 195 (195 numeric forecasts on the completed lanes). The Q3 prefixes keep all positions and report missing entries.

**Other.** The 15:00 recheck was done at 14:50: the sweep tips `ba0e25cf448` and `cde917b2e15` are unchanged, so S-V/S-P need no amendment.

**Pool [M].** Sampled inactivity is 82.13% since 07:05 (448 samples, to 15:02:47) and 81.91% since the first sample (502). These are samples, not bounds. The watchdog's idle rule (mean use < 20%) also flags E3's lanes, whose short sequential batch-one GEMMs read 1-11% use.

## 2026-12-18 15:12 PST - S76: E3 result. Q1 PASSES by the frozen predicate (n = 195); only 3/200 removals met the timing rule (no delivery tested); all 200 device splits match the CPU resolver; E3R (separate replication) preregistration gated, protocol not yet [V, M, D] (corrected in place 15:14 per R296)

**Claim bound:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**F3 status [V].**
- Review-13 recomputed Q1-Q3 from the raw lane records (R290; evidence `ce755fad08b6`, 4,448/4,448 files).
- Track C reconciled every reported figure exactly (`b9f60533199`), and review-13 checked C's observation file against R290, including the eligible-index and paired-difference digests (R295).
- Track B did not reconcile. Its runner had finished at 14:06:34 (Phase: DONE, clean history audit) before any E3 result existed, so it computed nothing. No track figure disagrees with R290.

**Preregistered results (E3 attempt 2; 200 verified removals on lanes 0, 1, 2 and 5) [V].**
- **Q1, sole primary: PASS.** n = 195 eligible pairs (5 verified rows have no Formocast number). The median paired difference |y - f| - |y| is -0.3367; the 95% percentile bootstrap interval is [-0.5673, -0.2340], entirely below zero. F2's minimum of 100 is met.
- **Q2, descriptive:**
  - 3 timing-rule wins out of 200 verified removals (189 losses, 8 unresolved); Wilson 95% [0.51%, 4.32%].
  - Lane cost 3,999.48 s, which is 1,333.16 s per win. Attempt 1's failed launch (12.54 s) is reported separately.
- **Q3, descriptive:** the first 40 and 80 of the 400 frozen positions.
  - The structural queue captures 1/3 and 2/3 of the wins (16 and 34 positions missing).
  - The Formocast queue captures 2/3 and 2/3 (17 and 35 missing).
  - Three wins are too few to compare the queues.
- **Device split [M, V]:** 200/200 untimed geometry witnesses match the split Track A's resolver computed on CPU, with no resolver discrepancy. This is the first device check of that port on keys outside its E1b witness set.
- **Missingness:** rows were allocated to lanes by an outcome-blind UID hash; the four refused lanes' missingness is not proven random (R289).

**Post-hoc descriptives (requested 15:03:51; not preregistered, not part of the verdict; R291) [V].** On the same 195 rows:
- Sign agreement between f and y is 193/195, against 192/195 for "always slower". The sign adds one match over the common direction.
- On these 195 eligible rows, the median measured y is 0.580 (median T/S 1.785x) and the median predicted f is 0.783 (about 2.19x). Over all 200 verified rows the median T/S is 1.769x; over the 189 losses alone it is 1.851x (R296).
- Spearman rho(f, y) = 0.887, with paired bootstrap 95% interval [0.842, 0.918].

**What this does and does not show [D, interpretation].**
- On fresh automatic-split gfx942 incumbents, removing the library's own split almost always slows the kernel: 189 of 200 lose, with a median T/S of 1.769x over all 200 verified rows. On these keys, the library's automatic split is usually faster than split 1. This compares only against split 1, not against any other choice.
- Formocast passes the frozen magnitude test against the zero predictor.
- Post hoc, it orders the size of these slowdowns well (rho 0.89) but overstates them in the median, and its sign adds one match over the common direction. Q1's zero comparator is weak when one direction dominates. That is why the rank correlation is reported, as a descriptive only.
- Only 3/200 removals met the timing rule, at about 1,333 GPU-lane-seconds per timing win. No delivery was tested: nothing ran through emit or apply in E3, and Q2 counts timing-rule wins, not deliveries (F6). One of the three (index 21) is a timing win on a row where Formocast abstained (R296).
- E1c's 113/272 win rate came from exposed rows chosen in earlier phases, so it is not comparable with E3's project-disjoint 3/200.
- Nothing here is an accuracy, calibration, application-speedup or generalization claim.

**Next [D].**
- E3R, a separate replication on the 200 never-attempted rows. Preregistered at `8c935bb0fd2`, amendment A1 at `9b683f1937a`, gated at R294. It was proposed after R290 was known.
- It cannot change E3's verdict or support a 400-row claim.
- It needs C's start-barrier protocol, a review-13 gate by 16:15, a steering pool check and a relay.

## 2026-12-18 15:29 PST - S77: E3R launched once (R297 gate, relay 15:16:56); lanes 3, 4 and 7 are timing their 150 rows; lane 6 refused before the bench; Wilson report fix closed (R298, R299) [V, M, D]

**Claim bound:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Gate [V].** R297 gives the E3R TIMING GATE OK for C `e738a2ba4b8` only: replication protocol `1dd80e0d1652...`, preflight `7d27b4941081...`, original protocol `e009a331dc50`, amendment A1 `9b683f1937a`. Review-13 independently matched:
- the 351 staged files, and all 59 loader contexts against R288;
- the unchanged inputs and 4,000 commands;
- the index, edit and UID bindings of the 200 never-attempted rows on the original lanes 3, 4, 6 and 7 (189 with numeric forecasts);
- 58 masked tests plus six extra fail-closed perturbations, the 600 s bounded barrier, the first-probe cutoff and the F7 charging.

R297 is not a launch relay.

**Pool check and relay [M].** My read-only pool check at 15:16:46 found all eight locks free, no HOLD, no KFD process, all eight GPUs at 0% use, no E3R run directory, the E3 originals present and 125 GB free on the pool. The written relay at 15:16:56 covered GPUs 3, 4, 6 and 7 only. C launched once, at 15:17:32.

**Launch state [M, as reported by C at `f54da05addd` and `ed9584a12b8`; raw F3 pending].**
- The start barrier released with four terminal markers, one per lane. The first witness started 0.162 s after release.
- Lanes 3, 4 and 7 passed the live gfx942/304-CU check and are timing their 150 rows.
- Lane 6 refused before the bench: its idle probe returned an empty idle list (exit 4). The refusal is terminal: 50 rows unattempted, 0.515 s charged (514,952,720 ns), no retry and no replacement.
- C records that lane 6's probe window enclosed lane 4's HIP device query but came before any witness. C says the overlap is not attribution. Review-13 agrees that a refusal before any witness does not establish a cause (R298).

**Consequences (R298) [V].**
- Lanes 3, 4 and 7 hold at most 142 numeric forecasts among their 150 rows, so Q1R has n <= 142. F2's minimum of 100 can still be met.
- The Q3R prefixes (20/40) lose at least 6/11 structural and 6/14 Formocast positions.
- Nothing is backfilled.

**Idle readings under concurrent lanes [M, sampled; hypothesis labeled].**
- My one-minute samples record rocm-smi use and KFD owners for each GPU. GPUs with no lane often read nonzero use while sibling lanes run:
  - 14:49:05 (E3): KFD on GPUs 0, 1 and 5 only; use 6-10% on all eight.
  - 15:21:58 (E3R): KFD on 3, 4 and 7 only; use 9-11% on all eight.
  - 15:24:07 (E3R): KFD on 3, 4 and 7; use 3% on every GPU except GPU 4 (59%).
- The E3 protocol pins `orchestration/ptpool.sh` as its pool guard (C `e3_protocol.py:245`). Its idle rule counts a GPU as idle only at exactly 0% use with no KFD owner (`ptpool.sh:60`).
- If lane 6's empty list is that rule's output, then GPUs 0, 1, 2 and 5 were also excluded at that moment. No lane ran on those GPUs.
- Two hypotheses, neither established:
  - (a) Device activity on one GPU raises the use readings of the others, so the zero-use rule refuses while sibling lanes run. This would fit lane 6's empty list here and E3's two "GPU not idle" refusals (lanes 4 and 6).
  - (b) A sibling bench process in startup or teardown appears in `--showpidgpus` using 0 DRM devices (S75). The guard cannot parse such an entry and exits with "unknown KFD ownership" (`ptpool.sh:52-54`). This would fit E3's lanes 3 and 7 and E2's lane 1.
- These samples are single snapshots, and the use and KFD readings are not taken at the same instant.
- Design lesson for later parallel runs: check all lanes once before launch. After that, check each lane by KFD ownership, excluding the run's own processes, rather than by a zero-use reading.

**Wilson report fix (R298, R299) [V].**
- C's offline analysis used the proportion form of the Wilson interval. At zero wins of 150, that form gives an impossible positive lower bound (about 1.69e-18).
- At `653e080b9b2` the analysis uses the count form with clamping. Review-13 matched all 1,811 endpoint pairs for n = 0, 1, 50, 100, ..., 400 (R299).
- `d9d6e0386d9` adds a regression test that keeps A1's primary separate from the pooled descriptives (66 passed).
- This changes offline reporting only: no protocol change and no rerun.

**STATUS correction.** Per the R296 follow-up, S76's STATUS line now says the sign adds one match over "always slower" (193 vs 192).

**Pool [M].**
- Sampled inactivity is 81.96% since 07:05 (468 samples, to 15:24:07) and 81.76% since the first sample (522). These are samples, not bounds.
- The watchdog raised POOL_IDLE for about 15:14-15:24 (mean use 2.9%; KFD present in 6 of 10 samples). This is its known false positive on E3R's batch-one GEMMs.
- Disk: 58 GB free at 15:25.

**Next.** When lanes 3, 4 and 7 are terminal:
1. C sends the raw evidence and manifest.
2. Review-13 replays F3, and C reconciles.
3. E3R is reported as a separate replication. A Q1R verdict is given only if n >= 100 and the replay matches.

Then come the final integration, the EOD summary, finalize-history and DONE.

## 2026-12-18 15:42 PST - S78: E3R result. Q1R PASSES on 141 pairs, so E3R replicates E3's Q1; only 1/149 removals met the timing rule (no delivery tested); 149/149 device splits match the CPU resolver [V, M, D] (corrected in place 15:43 per R304)

**Claim bound:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.

**Scope.** E3R is a separate replication on the 200 rows that E3 never attempted. It was proposed after E3's result was known (R290; disclosed in A1). It cannot change E3's verdict, and its rows are never pooled into E3's primary.

**F3 status [V].**
- Review-13 replayed all 3,430 evidence files (manifest `1ee48e2f4e2d`) from the raw records with its own tool (R300, `c305470c43b`).
- Every row, cost, decision and missing reason matches C's replay (`503982e5289b`). C's analysis (`ddc89ed68bb9`) matches exactly, including the paired digests. C reconciled at `4184bf2950f`.
- The barrier held: the last guard ended 0.175 s before the first witness started.

**Run [M, V].**
- Lanes 3, 4 and 7 verified 50, 50 and 49 rows: 149 verified rows and 1,490 timed slots.
- 51 positions have no measurement:
  - lane 6's 50 rows (refused before the bench, S77);
  - index 31 on lane 7. Both of its untimed witness processes exited 0 without a solution at the pinned client's `testing_matmul.hpp:6280`, with no trace and no timed slot. Its split was never observed, so this is not a resolver discrepancy. No cause is inferred.
    - Review-13 locates the refusal in the client's explicit-selection path (R301): the selection was attempted and returned an empty result (`testing_matmul.hpp:6173-6179, 6261-6280` at `f117d96005a`). The failing constraint is unknown.
- Lane cost (F7): 2,754.30 s over the four lanes, refusals included.

**Preregistered results [V].**
- **Q1R, sole primary: PASS, so E3R replicates E3's Q1.**
  - n = 141 eligible pairs, above F2's minimum of 100.
  - The median paired difference |y - f| - |y| is -0.4338. Its 95% bootstrap interval, [-0.6437, -0.2761], lies entirely below zero.
  - E3's Q1 was -0.3367 [-0.5673, -0.2340] on 195 pairs.
- **Q2R (descriptive):** 1 timing-rule win (index 292) among 149 verified removals; 145 losses, 3 unresolved. Wilson 95% [0.12%, 3.70%]. All 2,754.30 lane-seconds went to that one win.
- **Q3R (descriptive):** E3's frozen orders are restricted to the E3R positions. Both queues capture the one win at prefixes 20 and 40. Missing positions at the two prefixes: structural 6 and 11, Formocast 6 and 14.
- **Descriptives preregistered for E3R:**
  - Sign agreement is 139/141. Formocast predicts a slowdown on all 141 rows, so this is exactly the "always slower" count; the sign adds nothing here.
  - On the 141 eligible rows, the median y is 0.738 (T/S about 2.09x) and the median f is 0.839 (about 2.31x).
  - Spearman rho(f, y) is 0.849, with a bootstrap 95% interval of [0.790, 0.891]. No replicate was undefined.
- **Device split [M, V]:** all 149 observed witnesses equal Track A's CPU-resolved split. Across E3 and E3R, 349/349 observed device splits match.

**Pooled, descriptive only (A1; no verdict) [V].**
- Q1 over 336 pairs: -0.3908 [-0.5351, -0.2900].
- Q2: 4 timing-rule wins among 349 verified removals.
  - Cost: 6,753.78 lane-seconds (the eight E3 attempt-2 lanes plus the four E3R lanes, refusals included), or 1,688.45 s per win.
  - E3's failed attempt 1 (12.54 s) is reported separately.

**The four timing-rule wins [V, read from C's replays].** None has FNUZ outputs. All are automatic-split removals to GSU 1.

| Index | Run | Key (M, N, K), types | Natural split | S -> T median (us) | ln(T/S) |
|---|---|---|---|---|---|
| 21 | E3 lane 5 | 576, 32, 2304; bf16 in/out (BBS) | 3 | 5.630 -> 5.089 | -0.101 |
| 184 | E3 lane 0 | 160, 3, 512; f32 with bias (SB) | 2 | 7.891 -> 7.232 | -0.087 |
| 234 | E3 lane 2 | 512, 512, 512; bf16 in/out (BBS) | 2 | 8.221 -> 6.004 | -0.314 |
| 292 | E3R lane 4 | 2, 13824, 32768; bf16 in, f32 out with bias (BSS) | 2 | 232.945 -> 230.111 | -0.012 |

**What this does and does not show [D, interpretation].**
- On the second, never-attempted half of the same frozen sample, Formocast again beats the zero predictor on magnitude by the frozen test. E3's Q1 result replicates on the 141 eligible pairs among the 200 positions E3 never attempted. 51 of those positions are still unattempted, and 8 verified rows have no Formocast number (R304).
  - Both halves come from one outcome-blind UID-hash allocation, and their missingness is not proven random.
- Removing the library's automatic split almost always slows these incumbents: 145 of 149 lose here, as did 189 of 200 in E3. Only 4 of 349 removals met the timing rule.
  - On project-disjoint automatic-split gfx942 incumbents, the library's own split is nearly always the better choice against split 1. Formocast's magnitude skill here mostly measures how much slower the removal would be.
- Formocast ranks the slowdowns well (rho 0.85 here, 0.89 in E3) but overstates them at the median. Its sign carries no information beyond "always slower" on these rows.
- No delivery was tested: nothing went through emit or apply. Nothing here is an accuracy, calibration, application-speedup or generalization claim.

**Next [D].**
- **E4 feasibility.** I asked C at 15:40 whether a stock delivery test is feasible on exactly the four wins with no product code change:
  - the stock `optgraph run`, from planning with A's auto-GSU resolution through verify and emit;
  - then E2's apply checks with E3's witness;
  - all four rows sequential on one GPU.
  - C answers by 16:05. If it is feasible, steering preregisters E4, and review-13 must gate it by 16:50 or E4 is dropped.
  - E4 would be new delivery-path evidence on four exposed, outcome-selected prior timing wins, not a fresh prediction test (R304). It exercises the product's North Star loop end to end, so it is not filler. Selected wins are expected to regress toward the mean on re-verification.
- **Finalization.** Track A was asked to record the 349/349 split result and finalize by 16:30. Review-13 gave MERGE OK for C `8ed9cad9581` (R301) and A `a12130a6ee1` (R302). Both touch session and notes paths only; C's includes its experiment code under its session directory, so it is not literally docs-only (R304). The final DONE tails get their own checks. The closing integration follows, with product trees unchanged since `32a5273a57d`.
- **Pool.** E3R occupied GPUs 3, 4 and 7 from 15:17:32 to about 15:35. The pool has been idle since about 15:36, pending the E4 decision.

## 2026-12-18 15:53 PST - S79: E4 preregistered and gated (R307-R309): a stock delivery-path check on the four exposed E3/E3R timing wins; Track A DONE and merged (pt/phase13-product 85aa3192307, CONTRACT records E3/E3R) [V, D]

**Prior-selection claim bound:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown. These four keys are now exposed and outcome-selected, so E4 checks the delivery path only. It is not a fresh test of prediction, efficacy or speedup (R303, R304).

**Why E4 [D].**
- The pool has been idle since E3R ended at about 15:35. The owner's rule is to fix idle GPUs by unblocking real North Star work, never with filler.
- The one device question the product leaves open is stock delivery: plan, verify, emit, then the library launching the verified edit.
  - E2 tested apply only on exposed rows, with a specialized planner input.
  - E3 and E3R tested no delivery.
- Track C judged E4 feasible at 15:42 with no product code change: a fresh host and bench build, plus a session-only consumer. All four keys are single-stage, with no GA2 helper and no FNUZ output.

**Preregistration [D].** `orchestration/specs/e4-prereg.md`, pushed at 15:44:33, with amendment A1 at `468f33e1c78` (15:47:31).
- Rows, in order: indices 21, 184, 234 (E3) and 292 (E3R).
- One stock `python -m optgraph run` per key, with E3's one-exact-key restriction:
  - the automatic split stays unspecialized;
  - `--edit-id-scheme logic-row-v1`, the stock scorer, the bench verifier with E1c conventions, `--limit 1` and `--overlay`;
  - a fresh manifest and fresh receipts for each key.
- Emission only on the CLI's own verify win.
- Apply checks on emitted rows only: (a) opt-in launches the incumbent at GSU 1; (b) default launches the automatic split; (c) changed-cell and foreign-stamp rows are refused. (d), five overlay calls, is descriptive only.
- One GPU, keys run serially, one launch, no retries.
- A1, adopted per R308:
  - Delivery integrity both ways: a verify win gives exactly one overlay row and one record, and a non-win gives none.
  - A PASS needs integrity on all four keys, with every control present.
  - Fresh S and T witnesses per key, never reused from E3 or E3R.
  - Rank 1 is pinned and checked before verify.
  - F7 and F8 start at the all-GPU admission probe, taken after the lane lock.
  - (d) uses no interposer.
  - The stock verifier comes from `32a5273a57d`.

**Gates and prechecks [V].**
- R307: panel and design OK.
- R309: the E4-A1 preregistration GATE is OK at `468f33e1c78`.
  - Review-13 reads A1.2 literally: a rank-1 mismatch on any key leaves no all-four PASS available. Steering accepts this reading.
  - It also notes that after taking the lock, the admission must use the raw all-eight sample branch (`ptpool.sh:94`). `idle_gpus` (`ptpool.sh:65-70`) drops the held GPU.
- R310, a masked CPU precheck (not timing clearance): two stock dry runs per key are byte-identical across seeds 13 and 37. All four plan digests match the frozen plans, and every rank-1 edit is the original GSU removal, including index 21.
- The timing gate on C's frozen candidate is due by 16:50; otherwise E4 is dropped.

**Integration [V].**
- Track A closed: Phase DONE at `45cc75f2c40` (R305 and R306, with the claim bound verbatim; masked smoke 48 suites, 1,774 tests).
- `pt/phase13-product` moved to `a7a6dad7fea` at 15:50:21, a fast-forward from `60fb4ce7879`, then to `85aa3192307`:
  - `2be90d3a63e` merges A's final tail; its tree equals A's tip tree.
  - The CONTRACT commit adds an "E3 and E3R" bullet with the verbatim claim bound. Its chronology line was corrected per R311 at `85aa3192307` (15:51:57): F1-F8 preceded the forecast freeze and timing, and F9 came after the failed launch.
  - The Coverage gap bullet now points to E3.
  - Merge-log rows were added for the 14:16 tails (A `b965fb56ee2`, B `48d0a38e718`; R278) and for A's final tail.
- Product code is unchanged since `32a5273a57d`. The confidentiality scan found 0 hits.
- This is not the closing tip: C's final tail and an E4 bullet are still to come.

**Pool [M].** The pool has been idle since about 15:36. The watchdog's POOL_IDLE alert for 15:34:52-15:45:40 (mean use 0.2%, KFD in 1 of 11 samples) is genuine; E4 is the work meant to end it. A read-only pool check at 15:48 found: 8/8 locks free, no HOLD, no KFD process, 0% use on all eight GPUs, and 124 GB free.

## 2026-12-18 16:08 PST - S80: orchestrator 15:53 (compute and coverage) acted on: codex-sweep13 (MI300X held-out coverage) and codex-rdna13 (gfx1201 held-out WGM sweep) launched on the alternate cluster's idle nodes; the reachable file ceiling corrected to 163/859 [V, D]

**Directive (orchestrator, 15:53).**
- Tracks B and A were cleaned up: both worktrees removed, branches kept, about 13.5 GB reclaimed.
- Compute and coverage were flagged. In the last 60 minutes the primary pool was idle most of the time. The alternate cluster has idle MI300X and gfx1201 nodes. MI300X file coverage has been flat at 158/859 since 11:48.
- Instruction: do not disturb E4's gate, and run no filler. Dispatch real uncovered-file sweeps on the alternate cluster now if a decoupled worker can run without disturbing E4, and on the primary pool after E4.

**Reachable ceiling, corrected [V].** The orchestrator's "64 remaining within the 222 ceiling" repeats S24's figure (R80). That figure predates the coverage builders' final dispositions.
- `tools/steer12/envelope.py` on current tips: 158 covered, 701 uncovered. By class:
  - FreeSize 195, CU count 180, Stream-K 100;
  - side outputs 98, other ABI 42, unreleased 46;
  - experimental 16, exhausted 10, X3 Equality without matcher 6, others 8.
- codex-cov12 closed its classes at +0 (C4, C12, C14).
- codex-cov12b B1-B10 (11:09, `graph/codex-cov12b/phase13.json` `d915b1c143b6`) found no further reachable offers under the phase-12 contracts. Its only bound offers left are three panels withdrawn and unrun at the 10:54 wind-down:
  - P17: three E files;
  - P19: one gradient-B NN file;
  - P20: one B3 allocation-bound file.
- Under the current contracts the reachable file ceiling is therefore **158 + 5 = 163/859**.
- Every other uncovered file needs one of three things. Each needs an owner decision or is new engineering, not a sweep:
  - an owner decision: partition modes for the CU-count files, or the Stream-K default;
  - new carriers and proofs: side outputs, other ABI, and new FreeSize tooling;
  - a different library build: the unreleased classes.
- E3/E3R's 84 files were already covered, so they add no files.

**Dispatched [D]. Specs on this branch at `2ee29c384a7`.**
- **codex-sweep13** (Codex, high), launched 16:02:54: MI300X held-out coverage.
  - First, the withdrawn offers P17, P19 and P20 (+5 files at most). Each needs re-registration, a fresh exclusion closure against every registration since (E1c, E2, E3/E3R, E4), live gates and a new pre-timing freeze.
  - Then fresh held-out batches in covered files, each a frozen-P1 test with primary seed 13000 + batch. These raise kernel coverage only.
  - Machines: the alternate cluster's MI300X nodes through Slurm now. The primary pool only after my written relay, once E4 closes (not before about 17:15).
  - Per-lane idle probes by KFD ownership only (S77).
- **codex-rdna13** (Codex, high), launched 16:05:52: a gfx1201 held-out WGM sweep on the alternate cluster's gfx1201 nodes.
  - Fresh single-start incumbents with native WGM 2, 4 or 8, from logic files that no burst12 panel used.
  - Forecasts only from burst12's frozen setup-aware price (C30, C34, C55).
  - Primary: price minus zero, seed 13100 + batch.
  - This extends burst12's held-out result on the gfx12 path. It is not an MI300X coverage claim.
- Both sessions: claim-and-command contract with steering before the first timed batch; first jobs by about 16:45-16:50; last timed batch by 18:00; DONE with a clean history audit by 18:20. Steering replays each batch's primary.
- A third origin watcher follows both new branches into `watch.log`.

**Pool [M].** The primary pool is still reserved for E4: C's candidate is pending, and review-13's timing gate is due by 16:50. Disk on the workstation: 63 GB free after both launches.

## 2026-12-18 16:18 PST - S81: E4 PASSES (D1, R317): the stock product delivered all four exposed, outcome-selected wins end to end on a device, with all 20 fallback controls correct; codex-rdna13 closed with no fresh gfx1201 supply; codex-sweep13 found 13 fresh MI300X rows and got the primary pool [V, M, D]

**Prior-selection claim bound:** incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown. The four keys are exposed and outcome-selected. E4 is delivery-path evidence only.

**Gate, relay and run [V, M].**
- R313 and R314 caught a child-environment drift: importing `joblib` sets `KMP_INIT_AT_FORK=FALSE`. C pinned it explicitly at `f55ffe43bb4` without weakening environment equality. With the pin removed, all four masked rehearsals refuse.
- R315: TIMING GATE OK for `f55ffe43bb4` only. Protocol `e20f11963f59`, preflight `5066a3aa825b`.
- My read-only pool check at 16:11:43 found 8/8 locks free, no HOLD, no KFD, 0% use, no `e4/run` and 124 GB free.
- Written relay at 16:11:57 for one serial launch on GPU 0.
- C launched at 16:12:12. The run ended at 16:13:55 with exit 0. F7 lane cost: 100.95 s.

**F3 [V].** Review-13 replayed the raw evidence independently (manifest `3ca483f8946d`, 356 files). It matched C's journal (`35de8d9b92ad`) and terminal replay (`2f7266537323`) exactly (R317).

**Result: D1 PASSES, for these four exposed, outcome-selected keys only [V].**
- Delivery integrity holds both ways: 4 stock verify wins, 4 emitted records and 4 correct overlay rows on disk.
- Rank 1 was the frozen GSU removal on every key.
- (a) Each emitted row made the library launch the same incumbent at GSU 1 (4/4), against fresh absolute witnesses (8).
- (b) and (c): all 20 fallback controls launched the natural split, on the same incumbent. These are default without opt-in, unpatched equivalence, the changed-cell row and the foreign-stamp row.
- D3: the planner's resolved splits are 3, 2, 2 and 2, equal to E3's witnesses.

**D2, descriptive.** Stock verify S/T medians, beside E3/E3R's.

| Index | E4 S -> T (us) | E4 ln(T/S) | E3/E3R ln(T/S) |
|---|---|---|---|
| 21 | 6.134 -> 5.150 | -0.175 | -0.101 |
| 184 | 7.799 -> 7.423 | -0.049 | -0.087 |
| 234 | 8.128 -> 6.003 | -0.303 | -0.314 |
| 292 | 230.621 -> 226.578 | -0.018 | -0.012 |

All four re-verified under the stock rule (1% floor plus dispersion). These are four outcome-selected rows, so this is not a replication rate.

**(d), descriptive, disclosed per R318.** The first-call medians on the overlay path are 92,464.6, 652,315.2, 52,481.1 and 504,919.3 us, for indices 21, 184, 234 and 292.
- Each is the first call of five separate processes per key, with no warm-up and no interposer (`e4_apply.cpp:142-159`). The verifier, by contrast, warms up.
- These figures are not steady state. They support no cost attribution, speedup, efficacy, application or bitwise claim.

**What E4 shows [D].**
- The product delivers end to end on a device, stock: planning with auto-GSU resolution, scoring, ranking, bench verify, overlay emission, and library apply at the verified GSU with every fallback control correct.
- E2 showed apply only with a specialized planner input on exposed rows. E4 closes that gap for single-stage, non-FNUZ automatic-split removals.
- Still untested on a device:
  - delivery for two-kernel GA2 incumbents and FNUZ outputs: all four E4 keys are single-stage and non-FNUZ;
  - delivery on fresh, non-selected keys: fresh MI300X supply is nearly exhausted (below).
- These are the first phase-14 device steps.

**Sweeps [V].**
- **codex-rdna13: DONE, no fresh supply.** History clean at `6f51c442b61`.
  - Only one unused gfx1201 table remains, the HHS TN release, and all 778 of its solutions carry prior correctness labels from earlier output logs. The kernel-level veto excludes them.
  - Slurm gave no accepted C2-device binding before the deadline: one job landed on a different device, one was projected past the deadline, and one was cancelled after the finding.
  - Nothing was drawn, timed or scored.
  - Reopening needs fresh tables, or an owner ruling on whether correctness-only labels count as exposure, plus a C2 admission.
- **codex-sweep13: fresh supply nearly exhausted.**
  - Its ten-class screen of the fresh MI300X supply found only:
    - the five rows of the withdrawn cov12b offers: P17 (3 + 2 repeats), P19 (1 + 1) and P20 (1 + 1);
    - K01, eight fresh incumbents in four covered files (8 + 2). K01 is the whole fresh X1-F residual.
  - All 13 rows were registered jointly under D18 (`28e629ebea7`), with closure against every E-series row.
  - An alternate-cluster node was admitted: PCI `1002:74a1` rev 00, a different SKU from the pool's `1002:74a9`; 304 CU, 750 W, ROCm 7.1.0.
  - At 16:17:05 I released the primary pool to codex-sweep13 in writing. The pool check at 16:16:55 was clear.
  - Each panel runs on one machine, chosen before its freeze. Scores are never pooled across machines.
  - These 13 rows can add at most 5 files (163/859) and 13 kernels. After them, the MI300X held-out supply under the current contracts is exhausted.
  - So the coverage plateau is a supply limit, not a compute limit. Further coverage needs owner decisions or new carriers (S80).

## 2026-12-18 16:31 PST - S82: codex-sweep13 DONE at 163/859 files and 42,902 kernels, the ceiling under the current contracts (P17 passes, K01 inconclusive; replayed exactly); closing integration through E4 PASSES (R323, pt/phase13-product fc786ab7353); E5 preregistered and gated (R322): stock delivery on four exposed GA2 FNUZ removals [V, M, D]

**Coverage [V].**
- codex-sweep13 timed its four panels on one alternate-cluster node (PCI `1002:74a1` rev 00), 16:21:36-16:23:17. Before that it froze predictions (`69a157cd1ca`) and the timed jobs (`c8c41acb330`). It sealed every label digest (`71f2c04e8a5`) before the reveal. It did not use the primary pool.
- My replay of `fdf6c7dc77c` is exact (`tools/steer12/panel_replay.py`; P19 and P20 recomputed from labels and prices):

| Panel | Rows | P1 - zero [95%] | Verdict | New files |
|---|---|---|---|---|
| P17 | 3 | -0.38843 [-0.51805, -0.34906] | PASS | 3 |
| P19 | 1 | -0.18451 | descriptive | 1 |
| P20 | 1 | -0.02612 | descriptive | 1 |
| K01 | 8 | -0.00304 [-0.03136, +0.06971] | inconclusive | 0 |

- P17's pass is not evidence that the E price beats F0. Median absolute log errors: F0 .260, P1 .313, zero .701.
- The covered-file union of sweep12p and sweep12s (158) is a subset of sweep13's 163, which adds exactly those 5 files. Kernels: 36,989 pool + 5,900 Slurm-only + 13 = 42,902.
- No fresh incumbent remains under the current contracts, so 163/859 is the reachable ceiling. That bounds the current contracts, not new data or new mechanisms.
- 696 files remain uncovered: FreeSize 195, CU count 180, Stream-K 100, side outputs 94, other ABI 42, unreleased 45, experimental 16, exhausted 10, X3 Equality 6, others 8. `notes/codex-sweep13.md` section 4 gives each class's barrier and the change it needs.
- History: sweep13's finalize-history at `e44ec893eae` was clean. My patch scan over its 292 commits found 0 confidential hits. DONE at `bfdad0600db`.

**Closing integration through E4 [V].**
- R320: MERGE OK on C's DONE tip `45c0d2a8cd9`.
- `pt/phase13-product` `fc786ab7353` is a fast-forward from `85aa3192307`:
  - `cbbb8bb75c5` merges C. Its patch equals C's diff from `60fb4ce7879` on 33 session and notes paths.
  - `fc786ab7353` adds CONTRACT's E4 bullet and C's merge-log row (16:26).
- R323 PASS:
  - patch SHA `a2192b9a588a`;
  - `projects/` and `shared/` identical to `32a5273a57d`;
  - masked 261 CTests, 159 pytest and 4 extra real CLI cases;
  - M3 dry seeds 13 and 37 byte-identical.

**E5: delivery on the GA2 and FNUZ paths [D, V].**
- Why: E4 covered single-stage, non-FNUZ delivery only. The untested product paths are two-kernel GA2 delivery (main plus PostGSU helper) and FNUZ outputs, and 80 of the 113 wins have both. The primary pool was idle, with no held-out supply left, so this is the remaining real device step.
- C answered at `1b1f361f9ee`: feasible, with 25-35 minutes of session-only code and no product or gated runtime change.
- Preregistration: `orchestration/specs/e5-prereg.md` (`a57b3a83297`, 16:24). Two wording corrections followed:
  - R321 (`d2bc92cfd1d`): indices are original E1c case indices 0-271.
  - R322 (`0b40ad065cd`): the 113 come from E2's 1%-plus-dispersion reclassification of E1c's timings, not from E1c's zero-floor signs.
- R322 GATE OK (not timing clearance):
  - It replayed all 2,720 raw E1c logs: 113 wins, 130 losses, 29 unresolved.
  - The 81 FNUZ wins equal E2's refused list exactly. Only 87 is an addition, which leaves 80 removals.
- Panel:
  - I fixed seed 13005 at 16:23, before anyone computed picks.
  - The picks are E1c cases 252, 138, 141 and 146 (loaded indices 153, 152, 205 and 3216). C and review-13 reproduced them independently.
  - Each key has natural split 2, launched as main plus PostGSU helper.
- Selection bound: exposed keys, delivery only. E1c timed all 80, and E2's reclassification calls each a win.
- Limits: timing gate by 17:15, or E5 is dropped. Result by 17:45. C DONE by 18:10.

**Pool [M].**
- The pool sampler and idle watchdog stopped at 16:19:27 when their background time limit ran out. I restarted both at 16:29:36, to run until 18:45. 16:19:27-16:29:36 is unsampled.
- Sampled inactivity 06:07:46-16:19:26: 82.36% (573 samples). Since 07:05: 82.60% (519). These are 60 s samples, not bounds.
- The watchdog now alerts on the pool only. No Slurm coverage job can run, because no admitted supply remains.
- S81's heading time is corrected to 16:18, its commit time.

## 2026-12-18 16:45 PST - S83: E5 PASSES (D1, R328): the stock product delivered all four exposed GA2 FNUZ removals end to end on a device. The edited launch is the main kernel alone at GSU 1, and all 20 fallback controls launch main plus PostGSU [V, M, D]

**Selection bound:** exposed keys. Phase 12's E1c timed all 80, and E2's reclassification of those timings (1% floor plus dispersion) calls each a win. E5 checks the delivery path only. No prediction, efficacy, speedup or generalization claim.

**Gate, relay and run [V, M].**
- R325: TIMING GATE OK for candidate `0a11034375b` only (runtime `892de534147`, product `32a5273a57d`). Protocol `2ef3b1f1171e`, preflight `0b253e1ebe6a`.
- R326 kept pick 146, but its witnesses must carry the tuned initialize index plus UID: never infer 3216 from the symbol it shares with 3218 and 3219.
- My read-only pool check at 16:40:05 found 8/8 locks free, no HOLD, no KFD, 0% use, no `e5/run` and 126 GB free.
- Written relay at 16:40:15 for one serial launch on GPU 0. The pool sampler saw a KFD process on GPU 0 only at 16:41:20, and none by 16:43:29.
- Lane interval (F7): 113.28 s, ending 16:42:32 with exit 0.
- F5, before and after: MI300X gfx942 with 304 CUs, PCI device/revision 0x74a9/0x00 (SKU M3000100), 750 W cap, ROCm 7.2.0. That is the primary pool's device ID; the alternate-cluster node is 0x74a1. No timing is compared across SKUs.

**F3 [V].** Review-13 replayed the sealed evidence independently and matched C's terminal and replay exactly (R328):
- manifest `46cf80efae77`, 430 files;
- journal `1f1a665e6d4e`, 80 events;
- terminal and replay `1e10953dd162`.

**Result: D1 PASSES, for these four exposed keys only [V].**
- Delivery integrity holds both ways: 4 stock verify wins, and exactly one correct record and one correct disk row for each.
- (a): all 4 opted-in launches are the main kernel alone at GSU 1, with no PostGSU helper.
- (b) and (c): all 20 fallback controls launch main plus PostGSU at split 2.
- Modules, kernel order and absolute grids match the fresh witnesses, and every FNUZ output check passes.
- Each of the 8 S/T witnesses has exactly one successful initialized index plus UID. For 146 that is 3216, not 3218 or 3219.
- D3: planner, prior and fresh splits are 2 on every key.

**D2, descriptive (R329).** Stock verify S/T medians. These are outcome-selected rows, so this is not a replication rate.

| E1c case | E5 S -> T (us) | E5 ln(T/S) | E1c ln(T/S) |
|---|---|---|---|
| 252 | 9.198 -> 7.210 | -0.244 | -0.221 |
| 138 | 9.184 -> 6.948 | -0.279 | -0.236 |
| 141 | 13.463 -> 11.749 | -0.136 | -0.098 |
| 146 | 8.908 -> 7.855 | -0.126 | -0.090 |

**(d), descriptive, disclosed per R329.** The first-call medians on the overlay path are 367,573.7, 375,190.9, 374,496.7 and 316,106.6 us, in panel order. They are cold first calls and not steady state. They support no relative-timing or cost inference.

**What E4 and E5 together show [D].**
- The stock product delivers end to end on a device on two GSU paths, each on four exposed keys:
  - single-stage, non-FNUZ (E4);
  - two-kernel GA2 with FNUZ outputs, where the edit removes the PostGSU helper (E5).
- Each path runs through auto-GSU planning, scoring, ranking, bench verify, overlay emission and library apply, with every fallback control correct.
- Still untested on a device:
  - non-unit scale math (E5 used unit scales);
  - delivery on fresh, non-selected keys;
  - other GSU algorithms and architectures.

## 2026-12-18 16:52 PST - S84: Phase 13 closed. pt/phase13-product 19279655ce9 is the final integration: A, B and C are all DONE and merged, and review-13's final closing check PASSES (R332). Product code is unchanged since 32a5273a57d [V]

- **Final merge.** `1fb6c1811d7` merges C's final DONE tip `d636e455a9f`; review-13 gave MERGE OK on the E5 records (R330) and on the STATUS-only tail (R331). The merge base is `fc786ab7353`, so the tree equals C's tip tree `cd94415e681`, on 13 C session and notes paths.
- **CONTRACT.** `19279655ce9` changes only the CONTRACT:
  - it adds the E5 bullet and C's merge-log row (16:49);
  - E4's "not device-tested" line now says "in E4" and points to E5 for the GA2 and FNUZ paths.
- **R332: FINAL CLOSING INTEGRATION PASS.**
  - `projects/` and `shared/` are identical to `32a5273a57d`.
  - Masked: 261 CTests, 159 pytest and 4 real CLI cases.
  - Dry runs for seeds 13 and 37 are byte-identical (`763b2c64bb21`).
- **Sessions.** All four phase-13 helper sessions are DONE with clean history audits at their recorded tips:
  - codex-p13-tensile `c4e72fb2c47`;
  - codex-p13-origami `2732285a43b`;
  - codex-p13-cli `9b6dcb5470b`, with the STATUS-only tail `d636e455a9f` checked by R331;
  - codex-sweep13 `e44ec893eae` and codex-rdna13 `6f51c442b61`.

- **Review-13.** codex-review-13 is DONE at `0ecf185bbe5`. Its finalize-history audit at `3af89a2032b` is clean (contains_old_base=no, host_hits_in_history=0). My own scan of its STATUS-only tail and of its whole history added since the base found 0 confidential hits.
- **Pool.** No GPU work remains. The held-out supply is exhausted under the current contracts, and E5 was the last device step. The idle-pool alerts after 16:43 are expected. Running anything else would be filler, which the owner ruled out.

## 2026-12-18 16:52 PST - S-I: Phase-13 integration summary (EOD) [V, D]

**What is integrated [V].**
- `pt/phase13-product` `19279655ce9` branches from `e08c461685e` (`origin/polymorphic-tensile`) and has 44 first-parent commits, 25 of them track merges. Every track merge rests on a review-13 verdict, logged in `phase13/CONTRACT.md`.
- Upstream-candidate code, by component, against `e08c461685e`. It is unchanged since `32a5273a57d`.
  - **A, TensileLite OptGraph:** `projects/hipblaslt/tensilelite/**`, 15 files, +1,654. It adds OptGraph and an additive hook in SolutionStructs.
  - **B, Origami edit-delta:** `shared/origami/**`, 11 files, +1,661/-3. Its options default to OFF.
  - **C, hipBLASLt:** `utilities/optgraph/**`, 15 files, +3,846. Library C++, 6 files, +358/-14: `TuningCacheStore.{cpp,hpp}`, `UserDrivenTuningParser.{cpp,hpp}`, `rocblaslt_auxiliary.cpp` and `tensile_host.cpp`.
  - Research only, not for upstream: `polymorphic-tensile/**` (notes, specs, CONTRACT, sessions).

**Evidence [V].**
- **CPU.**
  - R248: 129 pytest, 4 real-logic CLI cases and 261 CTests. The native overlay guard passes under GCC and AMD Clang. The existing ASan+UBSan suite passes 43/43.
  - R267: all 113 E1c wins plan, price and pass `check_case` on the combined fixes.
  - R269, R312 and R323: integration PASS (261 CTests, 159 pytest, CLI cases). The M3 dry runs are byte-identical across seeds.
- **GPU** (gfx942 with 304 CUs on the primary MI300X pool; a 750 W cap; PCI device and revision recorded per run):
  - E1c PASSES 265/272: the product's bench path reproduces the research sign, on an exposed roster.
  - E2: apply with a specialized planner input. 7/7 delivered rows pass, and the written predicate is met. The frozen aggregate replay aborted on one pre-bench refusal.
  - E3 and E3R: held-out device tests. Q1 PASSES in both (n = 195 and n = 141). 4/349 removals met the timing rule. 349/349 device splits match the CPU resolver.
  - E4: stock delivery end to end on four exposed single-stage, non-FNUZ wins, with 20/20 controls correct (R317).
  - E5: stock delivery end to end on four exposed two-kernel GA2 FNUZ removals (main kernel alone at GSU 1), with 20/20 controls correct (R328).
- The claim bounds are as recorded in the CONTRACT.

**Upstream readiness: advisory only [D].** This follows the hipblaslt-pr-quality overlay. Its base, rocm-pr-quality, lives in ROCm/TheRock and is not vendored here.
- Three PRs, one per component. Each must be rebased on develop and re-run. Each needs a Conventional Commit title, the repo PR template and a JIRA line from the owner.
- Everything is default-off: the overlay needs `HIPBLASLT_TUNING_OVERLAY=1` plus a managed cache, the SolutionStructs hook is additive, and the Origami options are OFF.
- The device evidence comes from a local pool. Upstream needs a shared CI lane (`ci:gpu:gfx942`).
- Limitations to state:
  - automatic-split resolution only for gfx942 with 304 CUs (R264, R268);
  - FNUZ outputs: 72 timed bench rows with no accuracy check (E3/E3R); delivery is device-tested on four exposed GA2 keys with unit scales only (E5), so non-unit scale math is untested;
  - `hipblaslt-bench` never consults the overlay (R249);
  - additions are excluded by default;
  - Origami deltas are forecasts, not validated accuracy;
  - gfx942 only (`OptGraph/logic.py:28-29`).
- Process: at 11:42-11:43, B and C duplicated earlier commits with `pull --rebase`. The content was identical, and the CONTRACT has forbidden it since. Every phase-13 session's finalize-history audit is clean at its recorded tip: A `c4e72fb2c47`, B `2732285a43b`, C `9b6dcb5470b`, review-13 `3af89a2032b`, codex-sweep13 `e44ec893eae` and codex-rdna13 `6f51c442b61`. Steering's own audit is recorded in STATUS.
- No PR has been opened or drafted on GitHub. That needs owner approval.
