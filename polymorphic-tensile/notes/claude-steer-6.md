# Claude steering for graph-predict-6 (session graph-steer-6, pt/graph-steer-6)

Paths are relative to `polymorphic-tensile/`. `O/` = `shared/origami/` and `T/` =
`projects/hipblaslt/tensilelite/`, both at repository root.

Tags:
* **[V]** read from source or metadata;
* **[S]** computed from structure only (no outcome);
* **[M]** existing committed measurement;
* **[R]** reported by another session's committed notes;
* **[H]** hypothesis;
* **[D]** steering decision.

**Role** (`orchestration/specs/graph-steer-6.md`):
* approve each registered probe, constant set and panel design, with explicit `APPROVED <step>
  <full SHA>` lines and an issued UTC;
* choose what mechanism comes next;
* check direction against the graph-as-deliverable goal;
* write the final phase-6 verdict table.

**Targets:**
* pt-codex-splitcost: item 1, the split cost term and the long-K g=4 underfill test;
* pt-codex-usotail: item 2, the priced USO1 -> TIME edge and the determinism fact.

The per-target steering text lives in each target's untracked `sessions/<name>/ORCHESTRATOR.md`
(append-only). This file records the decisions and their reasons. Approval ordering uses
workstation clocks only (steer-5 T45.1).

## 2026-12-17 04:16 PST - T0: starting point, ledger 6, first decisions

### T0.0 Starting point [R]

Phase 5 closed in steer-5 T47 as corrected in T48 (`notes/claude-steer-5.md`). Phase 6
(`orchestration/specs/graph-predict-6.md`) acts on T47's "what would move the answer next".
* **Item 1 is about magnitude.** The split edge already beats zero on P:
  * gap -.15175 [-.40385, -.07681];
  * rho .932;
  * signs 18/20.
  But every signed change is underpredicted by more than its floor (0/20 within one floor). The
  median forecast is +20.90% against +46.81% observed.
* **Item 2.** The USO1 -> TIME paths are unpriced: the A and kstart panels tie zero at the frozen
  endpoints. The two resolved FP16 tails are +14.30% and +11.41%. The determinism fact has not yet
  been promoted into the graph.

### T0.1 Ledger 6 [V]

* Commit `d9871fcac46`, `graph/steer6/exposure-ledger.json`, sha256
  `918d7ca3d7fe882b29ee4d1af05832c091ccc0d086a4a03a7d2035dcba0780cc`. The tool is
  `tools/steer6/exposure_ledger.py`; its tests are in `tools/steer6/test_exposure_ledger.py`
  (11/11 pass).
* Ledger 6 is ledger 5, with the same rules, rebuilt from committed objects at `d611b122582`.
  The following are added as HARD keys (the spec's exclusions, T47 item 6):
  * **kstart K1 probe frame:** `graph/origami/kstart/probe.json`, 8 rows, sha256-pinned to the
    approved registration `0330df99ac3`;
  * **kstart K5 panel frame:** `graph/origami/kstart/panel.json`, all 19 planned rows including
    the 9 never acquired, pinned to `a2e253e85ea`;
  * every declared release alias and every body of both kstart frames;
  * **the B20 crosswalk** (`graph/splitx/aliases.json`, `4f6e204f510`): every alias UID, symbol,
    body and macro of every group on both arches, the gfx1201 alias indices, and the B19
    historical collision.
* Counts, hard tier, from ledger 5 to ledger 6: UIDs 479 -> 529, bodies 164 -> 191, symbols
  457 -> 489, macros 248 -> 267, problems 608 -> 635, gfx1201 indices 128 -> 138.
* Ledger 5 hard is a subset of ledger 6 hard. Every ledger 5 soft key is in ledger 6 soft or hard
  (tested). A rebuild is byte-identical.
* **Cross-check with review-7 R1 #1 / R2 #1.** I ran the reviewer's `tools/codex_review_exposure7.py
  --keys` at `3dea315b3a0` (output sha256 `a080e718...`, as the reviewer reports). Every body,
  UID, symbol, macro, problem and tile key in that union is in ledger 6 hard or soft. The only
  difference is gfx942 release-scoped index keys. By design, ledger 6 does not key gfx942 indices
  across builds; it matches gfx942 identities through UID, symbol and body.
* Three UIDs from the reviewer's union are soft in ledger 6: `0uR2wL172Ehu`, `0uR2wL1DcZb4` and
  `0uR2wL1INngI`. Soft hits fail `admit` unless declared. I require zero declared soft hits, so
  the screens agree.

### T0.2 Approval protocol [D]

The same as phase 5, after steer-5 T2:
* an explicit `APPROVED <step> <full SHA>` line, followed directly by `issued <UTC>`;
* silence never permits;
* steps are `probe`, `panel` (untimed gates), `acquisition` (probe timing or counters),
  `constants` and `freeze` (panel timing);
* remote transport is detached from the agent session, with clock brackets on both clocks and no
  conversion between them (T47 item 5).

### T0.3 splitcost C0-C2 (registration `d6719b7c22e`) [V, D]

* **[V] Screen.**
  * Ledger 6 `admit`: `CANDIDATES-gfx942.json` 122/122 and `CANDIDATES-gfx1201.json` 94/94 pass,
    with 0 violations, 0 undeclared soft hits and 0 warnings.
  * Probe and test rows are disjoint on uid, symbol, body, macro, problem and source on both arches.
  * splitcost (BF16) and usotail (FP16) are disjoint on every key, including same-release indices.
* **[S] Structure of the plan** (`graph/splitcost/plan.json`, sha256 `eaabfc7b...`):

  | arch | stratum | n | T/S | K | g | MN |
  |---|---|---:|---|---|---|---|
  | gfx942 | probe | 12 | .022-1.062 | 512-1024 | 2/4 | .33M-6.6M |
  | gfx942 | long4 | 27 | .184-.378 | 6144-12416 (median 8192) | 4 | 31K-7.5M |
  | gfx942 | near2 | 27 | .556-.816 | 1536-3072 | 2 | 88K-16.6M |
  | gfx942 | bridge2 | 27 | .184-.414 | 6144-12288 | 2 | 31K-8.3M |
  | gfx942 | exact | 3 | .474-.947 | 576-1728 | 2/4 | .15M-2.4M |
  | gfx1201 | probe | 12 | .312-5.05 | 512-1024 | 2/4 | 82K-3.3M |
  | gfx1201 | long4 / near2 / bridge2 | 20 each | .109-.812 | 1536-13056 | 4/2/2 | 4K-1.2M |
  | gfx1201 | exact | 7 | .5-10.7 | 512-8192 | 2 | 49K-3.1M |

  long4 is the registered long-K g=4 underfill stratum (T47 item 2, qualified per R52 #42).
  bridge2 decouples g from fill.
* **[D] C0 scope.**
  * BF16 only.
  * gfx942 Equality NN+TN and gfx1201 TN.
  * Fixed-body transfer as the confirmatory population. It is a model test of the split edge on a
    shipped tuned body, not a claim about the library's pick at the run shape and not
    substitution.
  * Source key, run key and the exact/transfer flag are kept per row (review-7 R1 #2). The exact
    companions are descriptive.
* **[D] Approvals.**
  * `APPROVED probe d6719b7c22e9f6301c204bff254338840666afd1`, issued 2026-12-17T12:16:03Z.
  * `APPROVED panel d6719b7c22e9f6301c204bff254338840666afd1`, issued 2026-12-17T12:16:03Z.
  * Both cover the design and untimed gates only. No timing.
* **[D] Conditions on later steps.**
  * acquisition:
    * frozen pre-probe predictions for all 24 probe rows;
    * gfx1201 first;
    * detached transport.
  * constants:
    * F, R and W with CIs, the support rule and the null rule;
    * a leave-one-body-out check on the probe;
    * a coverage table of test byte levels against the probe range, with an `extrapolated`
      descriptive stratum (gfx942 near2 reaches 4gMN of about 133 MB against a probe maximum of
      about 106 MB);
    * a CPU identity test: term off gives byte-identical ext prices.
  * freeze:
    * H2 = ext+cost minus ext, confirmatory only after H1 passes (fixed sequence);
    * signed bias with a CI;
    * within-floor rates for signed change and for absolute size;
    * no P or L pricing with the new term before the freeze commit.
* **Why H2 [D].**
  * P showed that ext already beats zero, so H1 alone can pass while the magnitude stays as wrong
    as in phase 5.
  * The phase-6 question is whether the mechanism term fixes the magnitude. That is ext+cost
    against ext.
  * A fixed sequence leaves H1's alpha unchanged.
* **Why I approved the C2 form [S, M-descriptive].** In P (exposed), the observed split cost falls
  steeply with K:
  * +103.6% at 1152^3;
  * +136.98% at 8192x2048x1024;
  * +38.5% at 3584^3 and +38.5% at 4096^3;
  * +21.7% at 4096x4096x8192.

  `all` sits at about 0.3-0.5x of the observed change throughout. On the full-size cases, the
  absolute excess looks like "fixed + about 5 ps per output element at g=2" (4.71-6.09 ps on the
  five complete full-stratum rows; *corrected at T4.2 from "about 6 ns", review-7 R4 #8*). That is consistent
  with u = F + R(4g+2)MN (reduction pass) plus v = W(4g-2)MN (excess partial stores). This sets
  no constant; it only says the C2 form targets the right order of effect.
* **[H] Recommendation, optional.**
  * v attributes every K-independent main residual to stored bytes.
  * The probe's MN and round count covary (T = 20, 110, 323).
  * If a per-round fixed cost exists, W absorbs it and transfers wrongly to near2 (1 -> 2 rounds)
    and to bridge2 (1 -> 1).
  * A descriptive comparator arm with v fitted to c*(rounds_after - rounds_before) would show
    which form transfers.

### T0.4 usotail U0-U2 (registration `619fe78f46d`) [V, D]

* **[V] Screen.**
  * Ledger 6 `admit`: probe 8/8, panel 32/32 and local 6/6 pass with 0 hits.
  * Probe, panel and local are mutually disjoint, and disjoint from splitcost.
  * The gfx942 release digest `20170ea1...` is the kstart release; ledger 6 holds all K1/K5 aliases.
* **[D] U0 (determinism fact) accepted as scoped.** review-7 R2 #4 replayed it.
  * Ingest it into the canonical graph with additive fields (`graph/schema-v2.md`), carrying the
    scope and the "not a guarantee" text.
  * The fact covers:
    * A6 gfx942 FP16 111/111;
    * K1 8/8;
    * K8 10/19 (9 transport losses, not passes);
    * B gfx942 21 UIDs and gfx1201 29 UIDs, USO1 in both arms at g = 2 and 4.
  * OFF -> ON at g>1 is untested.
* **[D] `APPROVED panel 619fe78f46de7df8c31a0ea47af153370443c562`**, issued 2026-12-17T12:16:03Z.
  * Untimed gates only, on the natural shipped keys of all three cohorts:
    * identity;
    * the natural default g=1 packet (review-7 R2 #5);
    * placement;
    * USO1 rows and columns.
  * No counters or timing.
* **[D] The probe design is not approved. U3 amendments are required.**
  1. **Observable.** `tools/usotail/balance.yaml` registers only `reduce(TCC_READ,max)` and
     `reduce(TCC_REQ,max)`, the per-instance maxima of whole-dispatch totals.
     * [H] Under lockstep camping, every WG starts at the same K and sweeps the same channel(s)
       together, so every channel still gets the same total over the dispatch.
     * Totals cannot detect it. usotail itself notes in U1 that transient concentration can be
       missed.
     * Time-integrated contention counters can detect it. Examples are `TCC_EA0_RDREQ_LEVEL` per
       request, `TCC_TAG_STALL`, the credit stalls, TA stalls on TC, TCP pending stalls and
       `TCC_BUSY` per instance.
     * Every name is in the committed inventory `graph/origami/demand/counters.txt` (479 names;
       there is no direct L2 read-latency counter).
     * Totals and hit rate remain as controls: H predicts them unchanged.
  2. **Necessity control.**
     * Add a padded leading-dimension arm in the same body and problem, with identical K and
       work; only the stride words change. The design is 2x2: {OFF, USO1} x {natural, padded}.
     * The address-aliasing hypothesis predicts an interaction. Any other K-start effect predicts
       none.
     * It goes in the probe, the panel and the local gfx1201 leg.
  3. **A forecast that varies.**
     * With every panel row at K=2048 and natural ld, a constant-price edge has undefined rank.
     * A structural concentration predictor is required: ld bytes, DU, the OFF placement from the
       packet, and resident groups per XCC.
     * The interleave comes from spec or from a counter microprobe (stride sweeps on a private
       reader).
     * The functional form and the null rule are registered before the probe. Constants come
       only from the probe or a spec.
  4. **Context [M-descriptive, exposed A6, not calibration].**
     * Of the 7 active K=2048 A6 cases, the two tails are DU=128 (K/DU 16), N-driven, N=2048.
     * The five DU=64 (K/DU 32) cases are +0.10% to +3.30%.
     * K power of two: 3/38 resolved slowdowns; non-power-of-two: 1/51.
     * usotail's K/DU 16 vs 32 split is the right contrast.

### T0.4a Visibility of the T0 approvals [V]

* Each approval's `issued` time is when I made the decision: 2026-12-17T12:16:03Z, taken from the
  workstation clock before writing.
* The files appeared later (birth time, workstation clock):
  * splitcost `ORCHESTRATOR.md` at 04:16:37.84 PST = 12:16:37Z;
  * usotail at 04:17:01.10 PST = 12:17:01Z.
* Both T0 approvals cover untimed gates only, and a target cannot act on a line before it exists.
  So the start of any approved step is bounded by the visibility time.
* From T3 on, each approval's issued time is taken immediately before the append, and the append
  is checked against the file's mtime.

### T0.5 Direction against the goal [D]

* **Item 1.**
  * If F, R and W fix the magnitude (H2 passes), the graph gains a priced
    `SummationSplit -> {REDUCTION_TRAFFIC, EXTRA_LAUNCH} -> TIME` edge whose constants come from a
    probe.
  * If long4 then still misses speedups, the next mechanism is grid fill against bandwidth: a
    memory-bound skinny GEMM that does not speed up with more WGs. Example: P index 95,
    7680x16x6144, forecast -6.32%, observed +6.36%. This is a Little's-law per-CU bandwidth
    ceiling, which Origami's fill model may lack. [H] Not yet tested.
* **Item 2.**
  * If the 2x2 shows the interaction, the graph gains a regime-conditioned edge: USO1 ->
    K_START_ALIGN -> CHANNEL_CONCENTRATION(ld bytes, DU, placement) -> TIME.
  * The case study then gains a "remove StaggerU => add address spread" recovery pattern on
    MI300X, the CDNA analogue of the RDNA PanelPitchA/strip remap. Padded ld is the regime
    condition; an in-kernel USO-safe remap is the codegen fix.
  * If there is no interaction, the tails are not address aliasing, and the edge stays unpriced
    with a recorded negative.
* **The local GPU.** Both targets' gfx1201 legs go first: splitcost's local probe, and usotail's
  local gates and then its 2x2.

## 2026-12-17 04:20 PST - T1: splitcost probe coverage supplement S1; reviewer R3 [V, R, D]

*Heading corrected: it first read 04:22. The record times are splitcost ORCHESTRATOR.md mtime 04:20:30 PST and commit `f63361e7e76` 04:20:40 PST. T1 has no approval line.*

* [R] review-7 R3 (`283dcab0d47`) independently checked ledger 6 and C2:
  * ledger 6 contains every R2 key except the deliberately non-portable gfx942 indices;
  * 11/11 tests;
  * `admit` passes 122 and 94 entries;
  * 19/19 mutations are rejected.

  R3 #6 quantifies service extrapolation. R3 #7 is a usotail `parse_frame` defect: the arm count
  is inferred from the images; fix it before relying on the reader.
* [V] My recomputation from `plan.json`, with byte levels (4g+2)MN for post and (4g-2)MN for main:

  | arch | test rows above the probe's top level | below its bottom level |
  |---|---|---|
  | gfx942 | post 19/81 (15 near2, 4 long4), up to 1.74x (median 1.40x); main 13/81, up to 1.42x | post 11/81, down to 1/13 |
  | gfx1201 | none | 44/60 (post) and 48/60 (main), down to 1/20-1/27 |

  * The largest gfx942 test row is near2, g=2, 4096x4048, 4gMN = 132.6 MB.
* [D] **Supplement S1** (T1 in splitcost's ORCHESTRATOR.md), fixed before any probe data:
  * one large level per gfx942 probe body: g=2, K 512/1024, the largest full-tile grid with
    4gMN at or below 128 MiB logical;
  * one small level per probe body on both arches: 2x2 tiles, the body's alternating g;
  * the fit rule is unchanged and fits the union;
  * leverage and leave-one-body-out are published with the constants.
* [D] Order: the gfx1201 probe acquisition may start on the C2 rows as registered, so the local GPU
  works. The gfx942 acquisition waits for C2 plus S1 with gates passed.
* Why [D]:
  * The rows outside the probe range are the near2 cases where P's shortfall was largest.
  * A single high-leverage point would make W's transfer depend on one measurement.
  * Both are cheap to fix before acquisition and impossible to fix after it without a new probe.
  * The reviewer's "not a request to refit or rerun" concerns the registered endpoints. S1
    changes only the probe's support, before any data.

## 2026-12-17 04:21 PST - T2: usotail U3a acknowledged; overlay ledger rule; predictor needs the address map [V, D]

*Heading corrected: it first read 04:31, which was not a recorded time. The record times are usotail ORCHESTRATOR.md mtime 04:21:52 PST and commit `8720458214a` 04:21:52 PST. T2 has no approval line. From now on every heading takes its time from the workstation clock when it is written.*

* [V] usotail U3a (`eee1d016724`):
  * withdraws the whole-dispatch rate as a candidate before any data;
  * keeps the frozen stock and ext pre-device forecasts (stock zero; ext zero except local index
    10635, +7.844816%);
  * fixes review-7 R3 #7 (`tools/usotail/frame.py:bound_launch,parse_frame` plus tests);
  * binds the natural untimed gates to T0, ledger 6 and the detached two-clock exchange.
* [D] **U0 ingestion.** The canonical overlay is a `tools/graph_core.py build` product. A new node
  or edge needs, in the same commit:
  * a `graph/graph-additions.json` entry;
  * `rebuild.sh` and `additions.py --check`;
  * an `evidence.sha256` update (`graph/schema-v2.md`).

  The least invasive form attaches the scoped receipts as provenance on the existing
  `clamp:USO1->*` and `breaks:row K_START_SPREAD -> ROW_UNIFORM` edges.
* [D] **Predictor.** U3's `concentration` H (1 - OFF concentration of driver positions) is
  independent of ld, so the 2x2's interaction could not be forecast. The registered forecast must
  combine H with an aliasing factor from the ld bytes, the DU/vector footprint and the channel
  interleave.

## 2026-12-17 04:23 PST - T3: splitcost S1 approved (untimed); C3-C5 checked [V, D]

* [V] splitcost C3-C5 (`f15c794dc0a`):
  * C3 rebuilt the host only for the bare node's GLIBC 2.35, with GPU images, source and choices
    unchanged (`graph/splitcost/runtime.json`). Re-admit on ledger 6 passes 122 + 94.
  * C4 locks H2 = ext+cost minus ext in fixed sequence after H1, the signed bias, and the
    `extrapolated` flag (outside admitted pair support on dense, post or main bytes; never a
    selector). It also locks block-resampled F/R/W intervals conditional on the two bodies, the
    leave-one-body-out predictions, and the descriptive rounds comparator
    (regressor ceil(gT/S) - ceil(T/S)).
  * C5 registers S1 (`graph/splitcost/supplement.json`, sha256 `0e1343c5...`): 12 rows.
  * C2 probe gates passed 12/12 bare MI300X and 12/12 local.
* [V] My S1 screen:
  * all 12 problem keys are clean against ledger 6 (both tiers), the C2 test and source keys, the
    C2 probe keys, and usotail's 46 cohorts;
  * the large gfx942 levels have 4gMN = 134,184,960 and 134,217,728 bytes (at or below 128 MiB
    logical; equality passes per B4 D1);
  * their (4g+2)MN of about 167.7M covers the largest test row (165.8M).
* [D] `APPROVED supplement f15c794dc0a9bd2e99f49aeb1aaf4ae40eacfd1e`, issued 2026-12-17T12:23:27Z.
  The file mtime is 04:23:27.04 PST. It covers untimed gates for the 12 S1 rows only.
* [D] Next is `acquisition` for gfx1201, once the frozen pre-probe predictions for the complete
  C2+S1 union and the permit are on origin.

## 2026-12-17 04:33 PST - T4: usotail full-release gates, both splitcost probe acquisitions, review-7 R4-R6 [V, D]

* **T4.0 Review-7 read through R6 (`283478905d8`).** Each correction and where it was addressed:
  * R4 #8 (my unit error): fixed at T4.2.
  * R4 #9 (positive clocks and model continuity at ingress): fixed by both targets and verified at
    R5. It is also repeated as a condition in both approvals below.
  * R4 #10 (predicted address-spread change before any padding interaction): made a condition in
    usotail T2 and T3.
  * R5 #6 (7/81 primary and 9/60 local outside probe support): splitcost T3 condition 5. Keep the
    estimand and add a separately labelled extrapolation subset.
  * R5 #11 (offline replay of the full gate): usotail T2 condition 5; fixed at U5/U6 and verified
    at R6.
  * R6 #12 (semantic validation of the freeze at permit and replay time): splitcost T5, required
    before `constants`. The real C8 freeze passes the reviewer's mutation check, so the probe
    acquisitions are not blocked.
  * R6 #13 (numerical replay vs artifact identity): splitcost T5.
  * R6's request that steering corroborate U6 and C8: T4.1 and T4.3 below.
* **T4.1 [D] usotail T2: `APPROVED panel 221454f1dc9b9f2f7302ba94b6413e500f9a9c0e`, issued
  2026-12-17T12:26:32Z.**
  * File mtime 04:26:32.78 PST. approval_sha256 prefix `bcc9ff2e723dcff8`, lines_sha256 prefix
    `885bcff1dcdfb27f`.
  * Scope: untimed natural gates on the same six local keys, run through `tools/usotail/fullgate.py`
    with all 309 files of the original release staged.
  * Rationale: the first gate (index 10484) failed before any PICK, so no identity or outcome
    existed to select on. A full-release re-gate is a harness fix, not outcome-driven selection.
  * Conditions: the 10484 refusal is permanent; a different OFF winner is a refusal; stop if the
    pre-PICK failure recurs; no timing or counters; R4 #10 and R5 #11 as above.
  * Result (U6, verified by review-7 R6):
    * 6/6 USO1 duplicate rows and columns pass;
    * OFF rows differ on 4/6 and columns on 0/6;
    * 10484 picked cleanly on the full release;
    * one no-launch busy deferral.
* **T4.2 [V] Correction, R4 #8.** The T0.3 rationale said "about 6 ns per output element". It is
  **4.71-6.09 ps**. I recomputed it from the five complete full-stratum g=2 rows of
  `d611b122582:graph/splitx/primary/scores.json`; for example 4096x4096x8192 gives
  (573.3458 - 471.1621) us / 16.78M = 6.09 ps.
  * Corrected in place in T0.3 and appended to splitcost ORCHESTRATOR T3.
  * No forecast or constant used the figure. It stays exposed and descriptive only.
* **T4.3 [D] splitcost T3: `APPROVED acquisition 0da9213644b1d0dc4ad06d936e0edbddf0c687e2`,
  issued 2026-12-17T12:29:11Z.**
  * File mtime 04:29:11.87 PST. approval_sha256 prefix `f6015a6340cc0ded`, lines_sha256 prefix
    `fe66a46c1aabe8fc`. These match the target's permit `cc190899476:graph/splitcost/
    probe-gfx1201-permit.json` (created 12:29:45 UTC).
  * Scope: gfx1201 probe timing, 16 cases, D/M/C arms.
  * Checked before approving:
    * the freeze `3339f3a78c83...` holds exactly the 24 C2 probe-gate passes plus the 12 S1 passes
      (role probe, 0 refusals): 20 gfx942 and 16 gfx1201;
    * plan and supplement digests equal the T0/T2 registrations;
    * priors only (no fitted rate);
    * committed at 04:26:21 PST, before any probe timing.
  * Conditions:
    1. permit before launch, gpu-lock, idle guard, R4 #9;
    2. refusals are final, with no substitutes;
    3. no fit until all 36 are accounted for, and the D/M/C priors are scored descriptively;
    4. the `constants` package: fit, block CIs, leverage, leave-one-body-out (LOBO), coverage,
       term-off identity;
    5. an extrapolation subset;
    6. make the gfx942 layout guard in `service.hpp` explicit, or justify it.
* **T4.4 [D] splitcost T4: `APPROVED acquisition bb6f1d2afab128dac2ee72571dec445a5f881496`,
  issued 2026-12-17T12:30:48Z.**
  * File mtime 04:30:48.77 PST. approval_sha256 prefix `3aef965f0f6a5c04`, lines_sha256 prefix
    `4d52fea69582ede2`.
  * Scope: MI300X probe timing, 20 cases, same freeze, separate request manifest.
  * Lane rules, declared before any unseen case is gated:
    * If the scheduled allocation has not started by 04:55 PST on the workstation clock, cancel it,
      confirm the cancellation, and gate the unseen cases on the bare lane after probe timing.
    * Never gate a case twice, and record the lane in each receipt.
    * Test timing runs on the same lane and runtime as that arch's probe, or the freeze states the
      cross-lane transfer.
    * The two local test-gate interference refusals stay final as attrition.
* **T4.5 [V, D] usotail T3: U5 and U6 accepted.**
  * I verified the graph topology is unchanged: 83 and 216 ids are identical, with five appended
    measurements carrying the scope and qualification.
  * Next graph step: extend the determinism fact to the U4 and U6 natural scopes, with the failing
    OFF axis recorded per scope.
    * The OFF direction depends on layout: columns on MI300X TT, rows 4/6 on gfx1201.
  * Requested the local OFF vs USO1 timing leg on the six gated keys, scored against the U3 frozen
    stock, ext and zero forecasts. These keys become exposed, so the priced edge needs its own
    disjoint set.
* **T4.6 [D] Direction.** The splitcost term will be delivered, if H1 holds, as a minimal patch to
  the Origami extension (term-off identical), with probe-only constants, the SummationSplit
  edge-weight change, and a recovery pattern. If H1 fails, the delivery is the negative result
  with its scope.
* **GPU.** At 04:32 the local lock is held (splitcost local probe timing). The remote scheduled
  lane is queued, and the bare lane is active.

## 2026-12-17 04:39 PST - T5: usotail local timing leg, splitcost constants, lane decision, review-7 R7-R8 [V, D]

* **T5.0 Review-7 R7-R8 (`e4d69de7259`).**
  * R7 #12: the semantic validator works in isolation. It is required in archival replay and on
    the test permit, and is now a `freeze` condition.
  * R8 #14 (on my T4.6 and T5): H1 is measured against zero, so an H1 pass can happen even when
    the cost term adds nothing over ext. Only a negative H2 upper bound after H1 supports added
    value. Accepted. **Corrected direction:** an endorsed graph edge weight needs H1 *and* H2. With
    H1 alone, the term may ship as a scoped opt-in implementation, and the verdict says "no
    demonstrated improvement over ext". Both results are reported either way.
  * R8 #15 (on my T4.5): the OFF failure axis is **not** identified by layout. All TT gfx942 cases
    are N-driven and all TN gfx1201 cases are M-driven, so layout, arch and driver are
    confounded. My "layout-dependent" wording is withdrawn and the correction is in usotail T4.
    usotail's graph extension `82f65b6eb6f` now records arch, layout, driver (U4/U6) and the
    failing OFF axes for each cohort. The A6 TN cohort itself failed on both axes (cols 59,
    rows 25).
* **T5.1 [D] usotail T4: `APPROVED acquisition c9a6d5478c46bdb0ef32864b80fbff6bf3c9b00a`,
  issued 2026-12-17T12:36:58Z.** File mtime 04:36:58.19 PST.
  * Scope: local gfx1201 timing of the six U6 keys, OFF vs USO1 on the same body, with the U7
    protocol: 10 counterbalanced blocks, the U7 warm and replay counts, the U7 delta and floor,
    one key per lock.
  * It is scored descriptively only, against the U3 frozen `local-pre.json` (`69ae3dbf5c05...`,
    unchanged since `5d4b390595b`; checked).
  * The six keys become exposed: never a test of the USO1->TIME price, never a constants source.
  * Raw records are published before scoring. Inside-floor results are reported as "not
    resolved".
* **T5.2 [V] usotail graph extension `82f65b6eb6f`.** The 83 node and 216 edge ids are unchanged.
  The five edges each carry one appended measurement, now pinned to determinism file
  `98c5ac2973fb...` with U4 and U6 scopes and the 10484 and 10635 non-observations.
* **T5.3 [V] splitcost C10 probes.** 36/36 paired probes, 6 mirrored D/M/C blocks each, with no
  refusal or repeat.

  | arch | decision (UTC) | permit committed (UTC) | brackets (UTC, workstation) |
  |---|---|---|---|
  | local | 12:29:11 | 12:29:58 | 12:30:12-12:32:22 |
  | bare | 12:30:48 | 12:31:52 | 12:31:57-12:33:14 |

  The bare permit's push time relative to its first bracket is not recorded in Git, so I asked
  splitcost to report it. The decision and the freeze preceded both brackets regardless.
  Term-off identity holds on 374/374 endpoints (14 identical DBL_MAX refusals). 7 gfx942 test rows
  are unpriced by ext (indices 75 and 177); they are forecast refusals, not ties.
* **T5.4 [D] splitcost T6: `APPROVED constants b04e7717bee83b9e641a08ae41ea64ae15e22614`, issued
  2026-12-17T12:38:31Z.** File mtime 04:38:31.86 PST. `constants.json` sha256 `820e374f7307...`.

  | arch | F (cycles) | R (cycles/byte) | W (cycles/byte) |
  |---|---:|---:|---:|
  | gfx942 | 8212 [7822, 8767] | 534.91e-6 [521.17, 550.77] | 197.12e-6 [158.63, 273.35] |
  | gfx1201 | 13167 [12153, 15935] | 2071.74e-6 [1960.10, 2124.84] | 0 (boundary) |

  * **[V] Independent refit.** NNLS (scipy) on the published per-pair u, v and byte features
    reproduces F, R and W exactly. The features equal 4gMN, (4g+2)MN and (4g-2)MN.
  * Fit coverage: each arch has two bodies, both g values and the S1 levels.
  * Leave-one-body-out (MAE in reference cycles):
    * the post charge improves in every fold (10402->2860, 18186->500, 25611->7859, 12865->2985);
    * W improves both gfx942 folds and is a no-op on gfx1201.
  * The prior missed D as well, so the split charge alone cannot fix base-time error. Probe
    split-delta error under ext was -47.75 pp (gfx942) and -19.66 pp (gfx1201): ext underprices
    the split at probe sizes.
  * The u/v derivation from raw slots is left to review-7's components replay. That replay must
    agree before I approve `freeze`.
  * `freeze` conditions:
    * four forecasts per admitted test row, under the R6 #12 semantic join;
    * C4 refusal handling;
    * the extrapolation flag;
    * the H1 -> H2 sequence;
    * the declared lane;
    * a descriptive host-pacing sensitivity.
* **T5.5 [D] Lane.** The scheduled allocation started and then failed device attestation before
  any `begin` (zero attempts).
  * No identical retry: the failure is a configuration property, and bare is the MI300X timing
    lane anyway.
  * Before any launch, commit a lane amendment with `scheduled-stop.json` and the exact untouched
    remainder. Then gate the remainder on bare with the same guard.
  * No case is gated twice, and interference refusals are not retried.

## 2026-12-17 04:40 PST - T6: review-7 R9, MI300X lane for usotail, condition-4 amendment [V, D]

* **[V] R9.** Review-7 replayed C11 from the raw slots:
  * 1,296 slots and both clock domains;
  * all rates, CI endpoints and leave-one-body-out folds, to within 8e-12;
  * `constants.json` byte for byte from a clean archive.

  The probe brackets start strictly after their permit commits (12:29:58 -> 12:30:12 local;
  12:31:52 -> 12:31:57 bare). This settles the T5.3 publication-order question at commit level.
  The `freeze` prerequisite from T5.4 is met.
* **[D] Amendment to splitcost freeze condition 4 (R9 #16).** I withdraw the descriptive
  host-pacing refit: it adds an analysis path, and R9 rules out pruning or refitting on that
  diagnostic. The report instead:
  * gives the slot-ratio distribution (gfx942 .172/.804/.999, gfx1201 .063/.199/.291 for
    median/p99/max);
  * calls F "fixed cost per split including submission-path effects";
  * calls local W = 0 a boundary solution.
* **[D] usotail MI300X lane.**
  * Why: the scheduled lane refused before READY. It remapped the device (physical 1 shown as
    visible ordinal 0) and runs a HIP digest different from the bare lane's.
  * Decision: it is closed for usotail in phase 6. All remaining MI300X work runs bare: panel
    gates, padded gates, counters and timing.
  * Before launch, commit a lane amendment with the remainder list, the runtime digest and one
    attested GPU per process.
  * The counter probe and the panel timing share that runtime, on a GPU distinct from splitcost's.
* **R9 #17 relayed.** Replay frozen forecasts from the registration archives, never from a merged
  checkout with relaxed graph hashes. This matters once both targets merge into the base.

## 2026-12-17 04:44 PST - T7: usotail local leg result (descriptive) and bare-lane binding [V]

* **[M, descriptive] Local gfx1201 OFF -> USO1 (U10, `9d9b5f0e233`).**
  * Six exposed natural TN keys, all M-driven; protocol and scoring per T4 / U7.
  * Median paired time change **+6.62%**. Five signs are resolved, all slower, and four
    magnitudes are resolved. 10484 is inside the floor (+0.72%, floor 2.24%).
  * Largest change: 10635 at +17.05%, the only key ext prices (+7.84%: right sign, under half
    the size).
  * The median absolute log errors of stock, ext and zero tie at 0.0641 (ext - zero = 0
    [-0.041, 0]). None of them is within one floor on any resolved key.
  * Reading: USO1 costs time on gfx1201 as well, with a different driver and layout from the
    MI300X tails. So the cost is not specific to the MI300X channel layout, but these keys
    cannot say why.
  * These keys are now exposed. They are not a test of any later L2 term.
* **[V] Lane binding (U10).**
  * `G/remainder.json` holds exactly the 16 U2 identities that were scheduled, with only the lane
    changed.
  * GPU 1 on the bare node, distinct from splitcost's GPU 0, with a single visible GPU and a bus
    match attested.
  * One pinned runtime (`36fb0b13...`) for all remaining gates, counters and timing.
  * The natural panel gates proceed under the T0 `panel` approval. Timing and counters still need
    `probe`/`acquisition` after the 2x2 registration.

## 2026-12-17 04:46 PST - T8: splitcost test freeze approved [V, D]

* **[D] `APPROVED freeze b34ec47cc06df57bcfaf2dd76e9a6d07fd76a592`, issued 2026-12-17T12:46:03Z.**
  File mtime 04:46:03.81 PST. `test-freeze.json` sha256 `46235eeeb8f9...`, bound by both
  request manifests.
  * Scope: the common priced set only, 65 local gfx1201 rows and 77 bare MI300X rows (GPU 0, the
    probe runtime).
  * The 9 refused rows are never timed: 2 local interference, and 7 `stock_rejected` on indices
    75 and 177.
* **[V] Freeze checks.**
  * 142 + 9 = all 151 C2 test cases. Constants pin and sha are the approved C11 ones.
  * Every ext+cost "after" price recomputes exactly as ext - native_post + F + R(4g+2)MN +
    W(4g-2)MN (0 mismatches on 142 rows). Direct endpoints are unchanged and `delta_pct` is
    consistent.
  * Stock is 0 on every priced row (`dp_gsu_unmodeled`). No test timing file exists before the
    approval.
* **[M, frozen predictions, not outcomes]** Median predicted latency change per stratum (Δ%,
  negative faster):

  | arch | stratum | n | ext | ext+cost |
  |---|---|---:|---:|---:|
  | gfx942 | long4 | 25 | -44.29 | -39.87 |
  | gfx942 | near2 | 25 | +24.43 | +42.45 |
  | gfx942 | bridge2 | 25 | -45.10 | -41.59 |
  | gfx1201 | long4 | 19 | -62.18 | -51.42 |
  | gfx1201 | near2 | 20 | -5.19 | +6.98 |
  | gfx1201 | bridge2 | 19 | -44.69 | -39.20 |

  * The cost term trims the predicted underfill win and adds to the near2 penalty. Every gfx942
    long4 prediction says faster.
  * H1: ext+cost minus zero on the gfx942 transfer UIDs. H2: ext+cost minus ext, sequential.
* **Next.** Test timing (local and bare in parallel, on different devices), raw publication, then
  scores. I replay the headline numbers independently before the verdict.

## 2026-12-17 04:47 PST - T9: usotail mechanism and price form chosen; natural panel gates [D, V]

* **[D] The form I will approve for item 2** (usotail T6, written 04:47:18; a clarification at
  04:47:27 says padded gates need a new `panel` line).
  * **Mechanism.** USO1 sets SU to 0, so WGs start at the same K offset. Their reads are then
    pow2-stride aliased onto few channels, which causes channel queueing and slower L2 service.
  * **Predictor.** An address-aware effective channel count C_eff = 1 / sum p_c^2, taken over the
    first-wave resident WGs per XCD. It uses the actual stagger offsets for OFF and zero offsets
    for USO1. The channel interleave comes from a cited spec or a kernel-independent stride-sweep
    microbenchmark (the microbenchmark constants).
  * **Price.** On the L2 service roof only, divide bandwidth by C / C_eff in each arm. Nothing is
    fitted on probe or panel times. The counter probe tests the mechanism and does not calibrate
    the price.
  * **Null rule.** The mechanism is supported only if:
    * contention rises by more than 2 floors on natural ld;
    * the natural - padded interaction has the predicted sign where the predicted C_eff change is
      nonzero;
    * totals stay within the floor.

    Otherwise the edge is reported "unpriced: mechanism not supported".
  * **Panel test.** Once, on the 32 natural keys. Forecasts are stock, ext, ext+alias and zero;
    the primary is ext+alias - zero with upper 95% < 0, then H2 (ext+alias - ext).
  * **Why this form.**
    * It is the graph's existing `StaggerU -> K_START_SPREAD / POW2_K_ALIAS` path, priced
      through Origami's own L2 service roof. That keeps Origami as the edge-weight backend and
      avoids an end-to-end fudge.
    * Spec or microbenchmark constants keep the panel test honest: nothing about the panel or
      probe times enters the price.
* **[V, M] U11 natural panel gates (bare MI300X).**
  * 32/32: USO1 is clean on both axes. OFF columns differ on 28/32 and rows on 0/32 (all TT,
    N-driven).
  * With U4 (8/8 columns), OFF never broke rows on the 40 N-driven TT gfx942 bodies. That matches
    the graph's `der:StaggerUMapping->K_START_SPREAD` (the stagger varies only along the driver
    axis).
  * It also supports the existing column-only and one-axis recovery logic
    (`sub:StaggerUMapping(free0)~StaggerU`) as an observation on these cohorts. It is not a causal
    proof (R8 #15).
* **splitcost.** Test timing permits are bound (`8134bd85bca`) and test timing is starting on
  both lanes.

## 2026-12-17 04:51 PST - T10: review-7 R11 #20 on my T9 price form [D]

* **Correction accepted.** In T9 I called the multiplier C / C_eff = C sum(p^2) a bandwidth
  identity. It is a size-biased average load. For a bandwidth roof served by equal-rate parallel
  channels, the makespan identity is C max(p); with shares .5/.25/.25 over 16 bins the two give
  6 vs 8.
* **[D] usotail T7 (04:51).**
  * **Price and assumption.**
    * C max(p) is the single priced form; C sum(p^2) is descriptive only.
    * The lockstep-persistence assumption is stated.
  * **Shares p, all registered before any counter:**
    * the first-wave resident set per XCD under the actual XCD and WGM permutation;
    * one DU chunk of A and one of B per WG at its K-start;
    * fixed A/B base phases by suballocation;
    * this device's channel map, from a cited MI300X spec or a kernel-independent stride and
      offset sweep that recovers the selecting bits;
    * C max(p) per XCD, then the maximum over XCDs.
  * **Interaction.** It is informative only where the pad changes the predicted USO1 multiplier by
    a margin registered beforehand. With fewer than two qualifying bodies it is "not
    identifiable", never "null".
* **Scope.** Neither a supported mechanism nor gate differences is TIME skill. Only the frozen
  panel test can credit the edge.

## 2026-12-17 04:52 PST - T11: review-7 R12 [D]

* **R12 #21 accepted; usotail T8.**
  * The interaction margin is stated on the test's scale:
    log(USO1/OFF)_natural - log(USO1/OFF)_padded. A padding main effect alone does not qualify a
    body.
  * The L2-roof activity and slack are reported for each problem. Rows where another roof binds
    are priced at zero change by construction.
* **R12 #14.** Review-7 has an independent C2/C4 scorer that agrees with splitcost's on 22 fixture
  populations. My own lighter replay (`score_split.py`, untracked helper) covers the headline H1
  and H2 when the receipts land.

## 2026-12-17 04:58 PST - T12: item 1 verdict, independently replayed [V, M, D]

* **[V] Independent replay.** I wrote my scorer before reading splitcost's C17. It runs from the
  pinned raw archive `b4ea5453b86`; committed as `tools/steer6/split_replay.py`; run it from
  `polymorphic-tensile/` as `python3 tools/steer6/split_replay.py` (*since T15 the pin and input
  hashes are fixed in the file and the script takes no argument*). Splitcost C17,
  review-7 R13 (also before seeing peer scores) and R14 agree to the printed precision.

  | population | UIDs | zero | ext | ext+cost | ext+cost - zero [95%] | ext+cost - ext [95%] |
  |---|---:|---:|---:|---:|---|---|
  | **gfx942 transfer (primary)** | 25 | .3085 | .3224 | .2632 | **-.0452 [-.1387, +.0820]** | -.0591 [-.1045, -.0423] (descriptive: H1 failed) |
  | gfx1201 transfer (descriptive) | 20 | .2778 | .2444 | .1675 | -.1102 [-.2279, -.0440] | -.0769 [-.1200, -.0469] |

  Medians are median absolute log errors per UID, then across UIDs.

  * **H1 is not confirmed**: the upper endpoint is positive. H2 therefore cannot be claimed.
  * Graph + Origami(+cost term) does **not** beat zero on magnitude for the split edge on MI300X.
  * The term lowers error relative to ext on both arches, descriptively only.
* **[M] Per stratum (gfx942).**

  | stratum | observed median | ext+cost median | resolved signs right |
  |---|---:|---:|---:|
  | long4 | -19.31% | -39.87% | 20/23 (3 resolved slower) |
  | bridge2 | -22.30% | -41.59% | 22/25 |
  | near2 | +60.98% | +42.45% | 24/25 |

  * Sign skill is high: 66/73 resolved and Spearman .948 per problem.
  * Only 1/73 is within one floor. 71/75 forecasts sit below the observed change by more than a
    floor: the graph is too optimistic about the split.
* **[M, descriptive, post hoc] Where the magnitude error lives.** Median predicted over observed
  absolute time at reference clocks:

  | gfx942 stratum | ext before | ext+cost after |
  |---|---:|---:|
  | long4 | 1.447 | 1.033 |
  | bridge2 | 1.398 | 1.039 |
  | near2 | 1.058 | 0.979 |

  * A shared clock-scale error cannot produce this asymmetry between the arms.
  * With the probe-calibrated service term, the split endpoint is priced within about 4% on
    underfilled long K. The optimistic delta comes mostly from the **unsplit, underfilled base
    being overpriced by about 40-45%**. (*Corrected at T15, review-7 R16 #27: "within about 4%"
    is a median bias only, and only the clock-invariant before/after quotient is identified, 1.380
    long4 and 1.308 bridge2. Relative to the split endpoint the unsplit underfilled base is
    overpriced by about 30-40%; which arm carries the absolute error is not identified.*)
  * This matches the C11 probe finding that the prior was already wrong on D.
* **[H, next mechanism]** Origami's per-CU bandwidth share (`bw_per_cu` scaling with active CUs)
  may undercount what an underfilled grid can draw. That inflates both the base time and the
  predicted fill gain.
  * Next probe: unsplit kernels at fixed K and body with T/S swept across underfill. Fit only a
    per-CU bandwidth cap on probe data, then freeze and test on a new panel.
  * This is what would most likely move H1, more than refining the split service term.
* **[D] Item 3 for splitcost (T9).**
  * Make a schema-stable update to `graph/patterns/graph-core-uso1-split.json` with MI300X held-out
    evidence: underfilled long K mostly faster, near-full g=2 slower 25/25, graph price not
    established against zero.
  * Add one line to `handoff/two-axis-recoveries.md`.
  * No product patch: H1 failed, which matches the T4.6/R8 #14 rule.
* **[D] usotail T9 (04:58).** Review-7 R13 #21-23:
  * the first-wave map uses the released TensileLite `wgmXCC` (prefix-of-eight remap with a raw
    remainder), not Origami's balanced `remap_rank`;
  * partial-tile footprints are clipped or justified.

## 2026-12-17 04:59 PST - T13: usotail channel reader approved [D]

* **[D] usotail T10: `APPROVED probe` and `APPROVED acquisition ca9d2c3001b54575bb6f8807465a4ac5882d2648`,
  both issued 2026-12-17T12:59:21Z.** File mtime 04:59:21.26 PST.
  * Scope: the kernel-independent channel reader only. That is 960 single-address dispatches on
    bare MI300X GPU 1 with the pinned runtime `36fb0b13...`, two TCC counters on every XCC and
    TCC instance through the SDK callback API, and no GEMM and no timing.
* **Why.** No public MI300X address-to-channel function was verified, and the 128 B line default
  in Origami is not a mapping. So the T7 "microbenchmark constants" must be measured, and which
  probe bodies qualify for padding depends on the map. The reader comes first.
* **Registered at this pin, before any data:**
  * decode: XOR columns from zero plus one-hot in region 0, with region 1 and all other offsets
    confirming;
  * falsifier: at least 90% single-instance dominance per metric, XCD and dispatch, all 16
    labels, zero map errors;
  * otherwise "unidentified map", meaning no price, no interaction claim and no fitting;
  * the static `wgmXCC` placement and the clipped 64 B sector rule;
  * L = max over XCDs of 16 max(p);
  * the pad rule (K+64; N+64, or N+128 when N = 64 mod 128) and the log(1.05) margins on both
    contrasts.
* **Item 2 decision tree.**
  * If the map is identified: padded `panel` gates on the qualifying bodies, then the 2x2 counter
    probe (`probe`/`acquisition`), then the panel freeze (stock, ext, ext+alias, zero), then one
    test.
  * If it is unidentified: the USO1->TIME edge is reported unpriced, with the mechanism inputs
    unidentified.

## 2026-12-17 05:01 PST - T14: review-7 R15 [D]

* **R15 #25.** The reader's expected sums alias: offset bits 25-27 wrap mod 2^32, leaving
  405/480 unique per pool. **T10 is superseded for launching** (usotail T11, 05:00:53).
  * Fix the tag (a unique nonzero dispatch ordinal, or an exact non-wrapping sum) and re-request
    `probe` and `acquisition` on the new pin.
  * No reader raw was on origin when I wrote this, and no permit was published. If anything did
    run, record the limitation and do not retry.
* **R15 #24.** My T6 wording ("divide by C/C_eff(USO1) relative to C/C_eff(OFF)") was ambiguous.
  The reviewer showed the absolute form (L_off, L_on) and the relative form (1, L_on/L_off) differ
  when roofs compete.
  * **Decision:** the relative form is the single price.
  * **Why:** ext's L2 constant describes stagger-on (OFF) kernels as they normally run, and the
    edge under test is the USO1 increment. The absolute form would reprice every baseline and
    break the frozen ext control.
  * **Consequence:** rows where L2 does not bind after the edit get no increment.
* **R15 #23.** The padded harness must use the fixed A/B origin and the N+128 rule (probe indices
  262 and 694), with origin and packet attestation for every role.
* **R15 #22 wording, adopted for the verdict.** Item 1 "did not establish a gain over zero". That
  is not evidence of equality, and not an equivalence test.

## 2026-12-17 05:03 PST - T15: review-7 R16 corrections to my replay and wording; usotail reader re-approved [V, D]

* **R16 #26: replay helper hardened.** `tools/steer6/split_replay.py` previously accepted invalid
  inputs. Now it:
  * pins the archive and checks the SHA-256 of all four inputs, including `test-raw.json`, which
    must equal `test.json:attempts_sha256`, before parsing;
  * validates the joins with explicit checks, not asserts: the partition into 151 rows, identities
    and arch, 8 x 2 x 2 positive finite slots, and finite forecasts for all four methods;
  * counts a sign hit only when pred*obs > 0.

  With the hashes pinned as shipped, nine in-memory mutations are all refused, including every one
  R16 listed. The headline output is unchanged.
* **R16 #27: wording corrected.** T9 and T12 said "the split endpoint is priced within about 4%".
  That is a **median bias** only.
  * The median absolute relative error of the split arm is 9.98% (long4) and 9.12% (bridge2), with
    p10-p90 of .887-1.385 and .915-1.425.
  * Under the reference-clock convention, a common clock factor scales both arm ratios. Only
    their quotient is identified: the median predicted/observed before/after quotient is 1.380
    (long4), 1.308 (bridge2) and 1.103 (near2) on gfx942.
  * So: **relative to the split endpoint, the unsplit underfilled base is overpriced by about
    30-40%**. Which arm carries the absolute error is not identified.
  * The per-CU bandwidth idea stays a hypothesis for the next probe. It is not an identified cause
    or a calibration.
* **[D] usotail T12: `APPROVED probe` and `APPROVED acquisition f3f0086ffe6d62b6e04576328a3266cfc38f5f80`,
  both issued 2026-12-17T13:02:16Z.** File mtime 05:02:16.29 PST.
  * Scope: the tagged reader (`tagged.json`) only, with each dispatch's tag set to 512 x its
    one-based ordinal (no wrap).
  * T10's `ca9d2c3001b` lines were never used for a launch (`reader-permit.json`) and are
    superseded.
  * The relative price form (1, L_on/L_off) is restated as the single law. Only roof and slack
    diagnostics were added.

## 2026-12-17 05:15 PST - T16: both targets DONE and verified; final phase-6 verdict [V, M, R, D]

### T16.1 Target closures [V, R]

* **splitcost: DONE at `220f71133a6`.**
  * Its STATUS records `orchestration/finalize-history.sh codex-splitcost` on `02696087267`:
    `contains_old_base=no host_hits_in_history=0`. The closing commit changes STATUS only.
  * My read-only replica of that check gives the same result on `220f71133a6`. It uses the same
    old-base tip and host pattern, has no `--fix`, and runs on the origin ref from this worktree.
* **usotail: DONE at `71b8b1a2405`.**
  * Its STATUS records the same check on `692adbb1921`, clean. The closing commit changes STATUS
    only.
  * My replica is clean on `71b8b1a2405`.
* Both branches descend from the current `origin/polymorphic-tensile` (`d611b122582`).
* Review-7 R19 (`d916bcb13eb`) verified both DONE claims: tests, regenerated pattern and graph,
  and zero host hits.
* Accepted in the targets' ORCHESTRATOR.md: splitcost T9-T11 and usotail T13-T14.

### T16.2 U17 checked before accepting [V]

* **Graph.** I compared `692adbb1921:graph/graph-v2.json` with its parent.
  * Node and edge ids are the same (83 and 216), and no node changed.
  * Only the second provenance item changed, on the five USO1 edges (`clamp:USO1->StaggerU`,
    `->StaggerUMapping`, `->strideShift`, `breaks:row`, `breaks:col`). Its digest moved from
    `98c5ac29...` to `d831d34a...`, and it gained one scope entry, `U11`. Every earlier scope entry
    is identical.
  * So the item-2 determinism promotion stays provenance-only, with topology and schema unchanged.
* **Raw gates.** I decoded `c3d22fdd7f1:graph/origami/usotail/panel-gate-raw.json` with my own
  parser.
  * 32 complete attempts, 32 distinct keys, all gfx942 on the bare lane.
  * The USO1 arm differs in zero elements on all four gates (exact, rows, cols, general) in 32/32.
  * The OFF arm differs on columns in 28/32 and on rows in 0/32.
  * This matches U17 and R19.
* **[M, post hoc] OFF never broke both axes.** Read from the facts in
  `692adbb1921:graph/edits/codex-usotail-determinism.json`:
  * 175 bodies were gated with an OFF arm: A6 111, K1 8, K8 10, U4 8, U11 32 and U6 6.
  * 131 failed on exactly one axis, and none failed on both.
  * Within gfx942 TN (A6), 25 failed on rows and 59 on columns, so layout and arch alone do not
    decide the axis.
  * A6, K1 and K8 have no recorded driver axis. This is descriptive only.

### T16.3 Final phase-6 verdict [D]

The phase question (`orchestration/specs/graph-predict-6.md`): does graph + Origami(+terms) now
beat zero on magnitude for the split edge, and is the USO1 edge priced?

| item | question | verdict | key numbers | evidence |
|---|---|---|---|---|
| 1 | Does graph + Origami + split cost term beat zero on magnitude for USO1,GSU1 -> USO1,GSU g? | **Gain over zero not established** (not an equivalence result) | H1 ext+cost - zero -.0452 [-.1387, +.0820], 25 MI300X transfer UIDs | C17 `2fd12d31f98`; archive `b4ea5453b86`; T12/T15 replay; R13-14, R18-19 |
| 2a | Is the USO1 -> TIME edge priced? | **Unpriced: mechanism inputs unidentified** (null, not zero) | 1,432 / 7,680 channel labels wrong (288 + 1,144) | raw `31d4b6c271b`; U16 `cbd8eb1b83a`; R17-18 |
| 2b | Is USO1 row/column bitwise equivalence in the graph? | **Promoted as scoped provenance**, not a guarantee | USO1 46/46 natural bodies on both axes; OFF on TT: columns 36/40, rows 0/40 | `692adbb1921` determinism fact; T16.2; R19 |
| 2c | Local gfx1201 OFF -> USO1 timing | **Descriptive only** | USO1 +6.62% median; 5/6 resolved slower; stock, ext and zero tie (.0641) | `9d9b5f0e233:graph/origami/usotail/local-score.json`; T7 |
| 3 | Recovery patterns and handoff | **Split pattern qualified; no USO1 change; no patch** | `graph-core-uso1-split.json` `9bd940816bac...` | C21 `02696087267`; R18-19 |

**Item 1, details.**

* **Data:** archive `b4ea5453b86:graph/splitcost/{test,test-raw,test-freeze}.json`. My hardened
  replay at `2a71ffdebae:tools/steer6/split_replay.py` was re-run for this verdict, with the same
  output.
* **H2** (ext+cost - ext = -.0591 [-.1045, -.0423]) is descriptive only, because H1 failed.
* **ext alone** is not better than zero: +.0139 [-.0548, +.1491].
* **Signs are right**: 66/73 resolved.
* **Magnitude is unpriced**:
  * 1/73 cases are within one floor;
  * 71/75 forecasts are more favorable to the split than observed.
* **Gfx942 medians, observed vs ext+cost:**

  | stratum | observed | ext+cost | resolved faster |
  |---|---:|---:|---:|
  | long4 | -19.31% | -39.87% | 20/23 |
  | bridge2 | -22.30% | -41.59% | 22/25 |
  | near2 | +60.98% | +42.45% | none (25/25 resolved slower) |

* **Where the error is (post hoc).** The clock-invariant before/after quotient is 1.380 (long4),
  1.308 (bridge2) and 1.103 (near2). So relative to the split endpoint, the unsplit underfilled
  base is overpriced by about 30-40%. Which arm carries the absolute error is not identified.
* **Local gfx1201** (descriptive): ext+cost - zero = -.1102 [-.2279, -.0440] on 20 UIDs.
* **Protocol** (T5.4, T8):
  * F, R and W were fitted on probe data only and approved at `b04e7717bee`;
  * every forecast was frozen at `b34ec47cc06` before measurement;
  * no fitted weight was installed and no patch was made.

**Item 2, details.**

* **Reader.** It was registered with its decode law and zero-error falsifier before any data
  (`f3f0086ffe6`, T15). It failed that falsifier:
  * in one allocation, single-bit offsets fail from 2 MiB;
  * in the other, the first failure is a two-bit offset at 24 MiB;
  * the 0 vs 2 MiB collision differs between the two allocations.
* **Stop.** The run stopped before GEMM exposure: no MI300X GEMM timing, no freeze and no test.
  The 8 probe and 32 panel bodies remain untimed.
* **Determinism fact.** It is attached as provenance on five existing edges. U17 states that it
  authorizes no row-only mode, no rule and no time effect.

**Item 3, details.**

* The split recovery uses existing launch controls and has no patch series. So no `pt/handoff-*`
  branch carries it, and none changed. Its handoff text is one line in
  `handoff/two-axis-recoveries.md`.
* `pt/handoff-origami-mechanisms` (the parallel Stream-K reduction fix) is unaffected.
* No USO pattern changed, because nothing was priced.

**Held-out hygiene: approvals issued this phase.** Each was issued as an `APPROVED <step> <full
SHA>` line followed by `issued <UTC>`, using workstation clocks only:

| target | step | pin | issued (UTC) | used for |
|---|---|---|---|---|
| splitcost | probe, panel | `d6719b7c22e` | 12:16:03Z | untimed gates |
| splitcost | supplement | `f15c794dc0a` | 12:23:27Z | untimed coverage S1 |
| splitcost | acquisition | `0da9213644b` | 12:29:11Z | gfx1201 probe timing, 16 cases |
| splitcost | acquisition | `bb6f1d2afab` | 12:30:48Z | MI300X probe timing, 20 cases |
| splitcost | constants | `b04e7717bee` | 12:38:31Z | probe-only F, R, W |
| splitcost | freeze | `b34ec47cc06` | 12:46:03Z | 142 forecasts and 9 refusals, frozen before test timing |
| usotail | panel | `619fe78f46d` | 12:16:03Z | natural untimed gates (U4, U11) |
| usotail | panel | `221454f1dc9` | 12:26:32Z | full-release local gates (U6), untimed |
| usotail | acquisition | `c9a6d5478c4` | 12:36:58Z | local OFF/USO1 timing, six exposed keys, descriptive |
| usotail | probe, acquisition | `ca9d2c3001b` | 12:59:21Z | superseded (tag aliasing, R15); never launched |
| usotail | probe, acquisition | `f3f0086ffe6` | 13:02:16Z | tagged channel reader only, no GEMM |

### T16.4 Direction against the graph-as-deliverable goal [D]

* Each phase-6 change to `graph/graph-v2.json` and its patterns is one of three things:
  * a priced edit frozen before measurement and then scored (the split edge);
  * an edge explicitly left unpriced, with the failing input recorded (USO1 -> TIME);
  * provenance on existing edges (the bitwise fact).
* No retuning, search, kernel substitution or stale experimental kernel was used, and no product
  patch was made.
* Origami served only as the edge-weight backend, never for kernel selection.
* What the graph now says:
  * **Split edge:** sign established in the tested strata (underfilled long K faster, near-full
    g=2 slower), magnitude unpriced.
  * **USO1:** bitwise fact scoped; time unpriced.
* Steering mistakes this phase, each corrected in place and acknowledged: the ns -> ps unit error
  (R4 #8), H1 vs added value (R8 #14), the confounded OFF axis (R8 #15), the bandwidth identity
  (R11 #20), the margin scale (R12 #21), absolute vs relative price (R15 #24), replay input checks
  (R16 #26), and bias vs error (R16 #27).

### T16.5 What would move the answer next [H, D]

Each step needs its own registration, fresh kernel-disjoint bodies where timing is involved, and
new `APPROVED` lines.

1. **Item 1: price the underfilled base, not the split.**
   * **Why:** the quotient (1.38, 1.31) puts the relative error on the unsplit underfilled base.
   * **[H]** Origami's per-CU bandwidth share undercounts what an underfilled grid can draw.
   * **Plan:**
     * probe unsplit incumbents at fixed K and body, with T/S swept across underfill, on kernels
       disjoint from C16;
     * fit one cap per arch, on probe data only;
     * freeze ext+cost+cap on a new panel and test H1 once.
   * **Stop rule:** stop if the cap does not shrink the probe quotient.
2. **Item 1: identify which arm carries the absolute error.**
   * Under reference clocks, only the quotient is identified.
   * Record per-dispatch busy cycles, or time at a pinned clock, in the same blocks. Then a verdict
     can say whether the base or the split endpoint is mispriced.
3. **Item 2: identify the channel phase per allocation before any price.**
   * **What we know:** in U17, all 193 sampled offsets below 2 MiB in each allocation agree with
     the registered law (post hoc). Errors start at 2 MiB in one allocation and at 24 MiB in the
     other.
   * **[H]** The selection bits at 2 MiB and above follow physical page placement.
   * **First step:** a reader that measures each 2 MiB page's channel phase for the actual A, B and
     C allocations (or uses physical layout from the driver), checked with the same zero-error
     falsifier on a fresh allocation.
   * **Only if it passes:** resume the T13 decision tree:
     * padded gates;
     * the 2x2 counter probe;
     * a freeze of stock, ext, ext+alias and zero;
     * one test on bodies that are still untimed.
4. **Determinism at lower cost: predict the preserved axis from the graph.**
   * **Why:** OFF never broke both axes on 175 gated bodies (T16.2).
   * **[H]** OFF preserves equivalence on the axis that does not drive `StaggerUMapping`
     (`der:StaggerUMapping->K_START_SPREAD`).
   * **Cheap falsifier first:** a CPU-only derivation of each A6, K1 and K8 body's driver axis
     from its own solution parameters, compared with the committed failing axis. This is
     retrospective, not held out.
   * **Then:** freeze per-body axis predictions on new bodies that span both layouts and both
     driver axes, which breaks the R8 #15 confound, and gate each launch bitwise.
   * Only a passing test could add a row-only or driver-conditioned pattern. That pattern would
     let row-only or column-only callers keep stagger and avoid USO1's cost (+6.62% locally,
     unpriced on MI300X).
   * The existing column-mode candidate `pt/handoff-uso2-start-count` drives K rotation by the M
     tile. It is the incumbent-parameter route for column-only callers and was not tested on
     MI300X this phase.

## 2026-12-17 05:17 PST - T17: review-7 R20; history check; DONE [V, R, D]

* **R20 #29 [R].** In an isolated combined archive of the four branches, the C21 pattern and U17
  graph bytes regenerate. All 33 pins pass. `tools/steer6/split_replay.py` and both independent
  reviewer replays pass, with identical output.
* **R20 #30, accepted.** My `sessions/graph-steer-6/STATUS.md` stayed at the 04:48 version
  through T10-T15, while the notes moved on. This was a process slip: the decisions were in the
  notes and the targets' ORCHESTRATOR.md, but STATUS did not reflect them. STATUS was brought
  current at `676e33a86da` (T16).
* **History check.** `orchestration/finalize-history.sh graph-steer-6` reported:
  `pt/graph-steer-6 tip=676e33a86da contains_old_base=no host_hits_in_history=0`.
  The branch descends from the current `origin/polymorphic-tensile` (`d611b122582`).
* **[D] Phase DONE.** Both targets are DONE and verified (T16.1). The final verdict is in T16.3,
  and the next steps in T16.5.
