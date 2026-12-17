Phase: DONE

## Done
- Read specs (graph-steer-5, graph-predict-5, graph-origami "Scope and roles", codex-demand, codex-splitx, codex-review-6),
  notes/graph-origami.md sections 9-13, notes/claude-steer.md S1-S7 and the ext note (origin/pt/codex-origami-ext).
- T0 (22:08): steering to both targets (base + replay test, order of work, probe and panel checklists, item C gate).
- T1 (22:10): acknowledged ORCHESTRATOR.md 22:06 (north star; MI300X primary; splitx owns the gfx1201 track; launch
  identity from serialized mapping + packet). Merged f117d96005a; gfx942 primary panels; probe on MI300X.
- T2/T3 (22:16/22:19): codex-review-6 R2-R3 addressed: explicit APPROVED <step> <commit> only; F count 89 indices;
  authenticated, strict ledger with lookup vs admit.
- T4 (22:24/22:26): demand probe A2a not approved (O1: transfer law dropped the low-demand penalty; O2-O4).
  APPROVED panel 5ecb01fd1f7 (splitx B1): independent admit 0 hits on both lists; recommendations R-a (underfilled
  support), R-b (environment class), R-c (StreamK/MLPNet files claim the same problem type).
- T5 (22:32): APPROVED probe 461c2e21081 (demand A2b; two-knot law verified). Acquisition needs a separate
  APPROVED acquisition after the fail-closed service fix (codex-review-6 R7.14).
- codex-review-6 R4-R7 addressed: item 8 accepted (exposure follows the incumbent; T2.1 allowance withdrawn; ledger
  schema 4 adds all 45 shipped P2 gfx942 incumbents resolved from logic: hard UIDs 211->232, macros 150->162);
  item 12 (one-to-one crosswalk, tile vs macro/name, screen scope; 7/7 tests); items 13-14 endorsed to targets.
  B1 re-admitted on ledger f2459165... (0 hits, exit 0); codex-review-6's own --steering check: 0 missing keys.
- T6 (22:38/22:41): APPROVED acquisition 59a2510d330 (demand probe windows 00-26, MI300X bare node; service diagnostics
  quarantine verified 6/6). APPROVED workspace a8dad317c11 (splitx B3: one corrected untimed gate for the 8 gfx942
  pre-dispatch workspace stops and the 34 unattempted gfx1201 cases; 4 status-3 refusals stay in the denominator).
- T7: demand window 00 failed in the loader before main (glibc mismatch, no dispatch; refused.json published).
  APPROVED acquisition a493078a3d0 (A2d: target-built host, identical device sections). codex-review-6 R10 resolves
  items 8 and 12 on ledger 4 and agrees with T6 on the four status-3 refusals.
- T8: reviewer R11 item 17 reconciled: added the exact design-pin line APPROVED workspace 1d8c067bffa... (full SHA,
  as splitx's prepare.py checks); code pin a8dad317c11 must be the gate's --pin; full SHAs for all future approvals.
- T9: demand MI300X probe 27/27 windows (2030b852aea); my CPU replay reproduces constants.json byte for byte: mall, hbm,
  exposure null, l2_candidate false. APPROVED constants 15ac5d5179f (null). Item C CLOSED for phase 5. Demand steered
  to a prospective MI300X panel (ext vs stock vs zero; ext+demand identical by construction; publish ext-vs-stock diffs).
- T10/T11: reviewer R13 item 18 (A2d start vs approval). T10 read the remote receipt clock as a breach; T11 corrects it:
  demand's bracket shows the remote clock ~52 s behind, so window 00 began ~2-46 s after my approval (consistent with
  compliance, unverifiable). Safeguards kept: approval-line check, issued UTC on approvals, clock brackets in receipts.
- T12: APPROVED panel 666e90adc6e (demand A6: 111 MI300X FP16 incumbents, USO 0->1; 91 active, 20 inactive), issued
  07:07:26Z, untimed gates only; my admit 111/111 clear, no overlap with splitx. Freeze needs a pre-declared decision
  rule, the ext-stock table, the L2-label breakdown and a USO1 bitwise determinism table.
- T13: demand A6b preregisters the primary (ext vs zero; win iff CI upper < 0), Wilson rates and 15/20 inactive
  specificity; R16 item 20 made a freeze condition (fixed in validate.py). splitx advised a two-stage freeze so the
  idle gfx1201 GPU can time now, with a declared Slurm deadline for the 4 queued gfx942 gates.
- T14: demand A6 untimed MI300X gates 111/111: USO1 row+column bitwise equivalence on all 111 UIDs; OFF differences on
  84/91 active and 0/20 inactive (verified from bitwise.json). Determinism-target graph fact.
- T15: demand A8: stock = ext = demand = zero = 0% on all 109 priced UIDs (2 stock refusals); the primary is a tie by
  construction. Freeze must pre-declare the missed-signal analysis (active vs inactive |log ratio|, resolved fractions,
  specificity) so timing measures USO1's time price on MI300X.
- T16: APPROVED freeze 9ceb4d14962 (demand MI300X timing, 109 pairs; issued 07:26:57Z) and APPROVED freeze af105a91dcc
  (splitx L: gfx1201 timing only, 33 problems; issued 07:27:52Z). gfx942 split timing awaits freeze P (deadline 09:30 UTC).
  splitx D1/D2 accepted (128 MiB logical WorkspaceCheck explains all 4 refusals; dense reduction payload).
- T17: demand A8b checked (raw 3e821ca664a, scores 22434c1bc11): 109 receipts carry the T16 line, earliest start
  07:29:54Z workstation-equivalent; my recompute matches (gap +.003207, my bootstrap [.001007,.004897]; 10/89, 3/89,
  0/20). USO1 time price on MI300X: median ~0, tail +14.3% (2048^3) and +11.4% (1536x2048x2048). splitx L acquired
  after its approval (29/35); gate P on time, 21/25 eligible; freeze P conditions sent (T12).
- T18: APPROVED freeze 83247f9094f (splitx P: gfx942 timing of 21 eligible, 12 bare + 9 scheduled; issued 07:56:26Z)
  after an independent replay on my own stock/native Origami builds: 54/54 forecasts byte-identical, 50 L prices
  and 6 refusals unchanged. Official L (86ce461e8e5): no resolved speedup, median +34.38%; UID gap -.06906
  [-.12431,+.07700] (inconclusive).
- T19: orchestrator 23:54 acknowledged: merged 3e83152e5f5 (c68b47d9521); codex-kstart added as a target, T0 steering sent
  (approval protocol; probe conditions per reviewer R26 items 24-25). R26 item 23: T17.0 corrected in place (not a
  2048-K panel; excess variation, not a K-start mechanism; constants only from specs or a registered microprobe).
- T20: exposure ledger 5 (6f4c58062bb, c54c6479...): ledger 4 plus phase-5 A6 (111 rows, 191 alias UIDs, 111 bodies)
  and B1 (60 rows, 56 UIDs, 53 bodies) as hard keys; new body key required by admit; 8/8 tests; reviewer history tool
  0 missing keys; A6 and B1 candidates now all VIOLATION.
- T21: APPROVED quarantine 00b833e26a7 (splitx B15/B16: index 42 bare transport loss, missing clock brackets ->
  irrevocable refusal, no retry; 11 bare cases continue; max 20/25). kstart T1: ledger 5 pin and admit recipe.
- T22: reviewer R28 item 27 fixed (8639bc7ab58): admit enforces identity -> body and identity -> macro per release (aliases
  and shared macros still pass); 9/9 tests; ledger bytes unchanged. kstart T2: new tool pin; >=2 actual K starts per spread arm.
- T23: APPROVED probe 0330df99ac3 (kstart K1 design: 8 disjoint BF16 TN MI300X bodies, S/A/C/R roles on both axes,
  matched work, signed law ext*exp(-rate*Q) with a null rule; issued 08:13:11Z). My ledger 5 admit 8/8 clean; every
  spread arm has >=2 actual starts. Acquisition needs its own approval.
- T24: splitx bare lane acquired (11 bracketed, 08:08-08:11Z, after T21.0); APPROVED reallocation d9b517295fb
  (conditional: terminal scheduled job with zero files -> one identical allocation for the 9 cases).
- T25: reviewer R29: B7's 09:30Z deadline governed only the untimed gate start; T24/T15 extension to timed starts
  withdrawn (splitx T16). APPROVED acquisition 6607b168161 (kstart: 8 K1 cases, bare MI300X; issued 08:19:39Z).
- T26: kstart probe receipts 8/8 after the acquisition approval (first opening 08:20:36Z); splitx B19 alias disclosure
  (old local proxy timing behind gfx1201 index 4034 -> 4119): L not fully kernel-disjoint, post-hoc macro mask only.
- T27: APPROVED constants a52657ebc6d (kstart: both rates null; N CI excludes 0 but 0/8 resolved; ext+kstart = ext).
  USO1 bitwise clean on 8/8 BF16 UIDs. Panel follows as registered, with frozen descriptive endpoints (tail rate etc.).
- T28: APPROVED panel a2e253e85ea (kstart K5: 19 disjoint BF16 GSU1 MI300X incumbents, 10 bare + 9 scheduled; untimed
  gates only; issued 08:34:01Z): my ledger 5 admit 19/19 clean, no probe overlap. T27 corrected per reviewer R33 #30.
- T29: reviewer R34 #31: with null constants only ext+kstart = ext is forced (ext still prices stagger); T27/T28 corrected
  in place; kstart T9 asks for any wider tie to be shown from the frozen priced endpoints.
- T30: kstart scheduled untimed gates pending 20 min (08:54:54Z, zero files): T10 deadline, declared before any outcome:
  must start by 10:00:00Z, else cancel, 9 not acquired in the planned 19, freeze/time the 10 bare; no reallocation.
- T31: reviewer R36 #32: kstart T10b (written 09:02:13Z) fixes the cutoff before 10:00Z: unit = the one allocation; event = first
  scheduled opening clock exchange; clock = workstation UTC; else cancel + terminal/zero-attempt proof; late or partial
  records quarantined. T30 corrected: descriptive endpoints depend on the 9 (only ext+kstart = ext is forced).
- T32: kstart's scheduled dispatch client was lost in its 08:58Z session rollover (my read-only process check agrees);
  T11: stop the lane now per its frame (no exchange possible), cancel with proof, 9 not acquired (transport), no
  resubmission; freeze over the 10 bare. splitx appears to be using T15 (new scheduled transport 09:04Z); to verify.
- T33: splitx B24 (45eb9e4e1f3) accepted as the single T15 reallocation: original FAILED 1:0 at allocation (08:59:27Z),
  zero entries, one identical request 09:04:28Z; its new transport runs outside the Codex session (survives rollover).
- T34: reviewer R37 #33: T31-T33 times were typed estimates; corrected in place from commit, header and listing records
  (kstart T11a, splitx T17a appended). Every stated time is now computed or taken from a record.
- T35: kstart K6c (cd0366ab542) verified on my own base build: gates replay reproduces panel and gate-raw digests; 10 bare
  unchanged; 9 not acquired match the scheduled rows; cancel proof after T11. T12 freeze conditions sent. Host screen 0.
- T36: APPROVED freeze b812956bfa6 (kstart K7; issued 09:20:34Z) after my byte-identical replay on my base build (forecast
  1e801126..., freeze edit 7a04106e...): 10 priced bare rows, stock = ext = ext+kstart = zero = 0% exactly at the native
  endpoints (shown, not forced); 9 not acquired carried; bare timing of the 10 only.
- T37: reviewer R39 #34 endorsed to splitx (T18): raw archive must reject spans longer than the scheduler elapsed time plus
  a pre-derived tolerance, before raw.json is published.
- T38: kstart timing receipts (a9b501e6d45) verified: 10/10 complete, openings 09:24:20-09:25:54Z after the 09:20:34Z freeze
  approval, each binding the exact freeze line and forecast 1e801126...; K7a: modeled L2 maximum unchanged on the 20 priced
  endpoints (explains this tie only; R40 #35). splitx B26 fixes R39 #34 with a pre-declared 2.000001 s tolerance.
- T39: reviewer R40 #35: T38's 'no path' narrowed to the 20 priced endpoints (structural path remains; model property, not a
  hardware finding; nine unpriced). Corrected in place.
- T40: kstart scores (58a3c1eaa2d) reproduced byte for byte (scores 4a593045..., measured edit 1ffd5ad9...): 10/19, all arms
  median |log| .002812, gap 0 [0,0], rank undefined, 0/10 resolved or >10%, USO1 clean 10/10; edge stays unpriced. T14 sent.
- T41: kstart DONE (bc5d056d9cf) checked: finalize output recorded (0 host hits), my screen of the DONE tip 0 hits, on
  current base. My CPU replay of splitx.check --track L at 86ce461e8e5 agrees (29 pairs, 180 comparisons).
- T42: provisional phase-5 verdict table and 'what would move the answer next' committed (A, B L, C, kstart rows from
  replayed score files; B gfx942 row waits on P).
- Merged origin/polymorphic-tensile bc5d056d9cf (kstart DONE) as a995f7d1955; read-only finalize-history precheck:
  pt/graph-steer-5 tip=a995f7d1955 contains_old_base=no host_hits_in_history=0.
- T43: reviewer R45 #36-39 corrected in T42 (registered arm vs zero; ties cited from frozen endpoints; B USO1 gates at g>1
  in the determinism scope; B24 cause a hypothesis; next-panel exclusions add K1/K5 and B20).
- R46 accepts T43; its #36 follow-up applied in T42 (the two USO panels; observed endpoint ties vs forced null increments).
- T44: splitx P raw (B28, 85675565a4c) verified: my splitx.raw --at replay reproduces raw.json 0a1219ee...; 21 attempts, all
  binding the T13 freeze line; 9 scheduled ran 10:58:31-10:59:03Z on the single T15 job (COMPLETED); no repeats. T19 sent.
- T45: splitx B29 (9064da5d79b) verified: my splitx.primary measure --at replay reproduces measure.json 79a6f97e...; attempts
  equal B28 (d675c4173792...); overlay pinned at the T21.0 quarantine 00b833e26a7; passed near 12/12, full 5/9, under 3/4
  (20/25). Reviewer R49 #40 addressed: no constant compute-clock offset (disjoint 9/9 scheduled, 4/11 bare; index 34 gap
  1.525582 s); T44 qualified in place (08:08:21.559652Z is a recorded workstation time), T17.0/T26 cross-clock remarks
  marked non-evidence; orderings use workstation clocks only; B26 is plausibility, not synchronization.
- T46: splitx P score (B30, ce9c0a57054) verified: my splitx.check --track P replay reproduces scores.json e3fe988a... and the
  measured edit byte for byte (252 comparisons agreed); my own code reproduces every point estimate and, with another seed,
  the CI upper bound -.07681. Accepted: all minus zero -.15175 [-.40385, -.07681] on 20 UIDs, rho .932, 20/20 slower
  (median +46.81% vs +20.90% predicted), 0/20 within one floor. splitx T21: finish writeup and DONE.
- T47: final phase-5 verdict table (supersedes T42) with the P row, the final phase-level reading and what would move the
  answer next (split cost-size microprobe; g=4 underfill panel; USO1 FP16 tails; determinism graph fact; coverage, clocks).
- T48: splitx DONE checked (e8ba747ad7d: my host screen 0, base bc5d056d9cf an ancestor, P and L checks replayed at the tip).
  Reviewer R52 applied in T46/T47: #41 every signed latency change underpredicted by more than its floor (index 97 overstates
  absolute size, 95 matches it within floor; registered 0/20 unchanged); #42 the underfill panel tests the missed g=4
  forecasts, not any split win. T21a sent to splitx. All targets DONE: demand 5d07f81ac35, splitx e8ba747ad7d, kstart bc5d056d9cf.
- finalize-history (polymorphic-tensile/orchestration/finalize-history.sh graph-steer-5, no --fix; base bc5d056d9cf):
  pt/graph-steer-5 tip=bcbd737f79d contains_old_base=no host_hits_in_history=0

## Next
- None. All targets DONE; final verdict T47 (corrected per R52 in T48); finalize-history output recorded under Done.

## Blockers
- None for steering. Orchestrator ORCHESTRATOR.md: 22:06 and 23:54 acknowledged (kstart is a steering target).
- Resolved: splitx P's scheduled lane ran on the single T15 request (10:58:29-10:59:07Z); raw published and verified (T44).
- Resolved (reviewer branch hygiene): 38faa02905a carried 18 patch-equivalent replays of the kstart base commits without the
  base as ancestor; the reviewer merged origin/polymorphic-tensile at 97384d0a5e7 (base is an ancestor again, no force-push).

## Last-updated
2026-12-17T03:16:53-08:00

Summary:
A DONE: no demand weight; USO1 bitwise 111/111; time price median ~0 with tails +14.3%/+11.4% (K=2048 rows).
B L gfx1201 (descriptive): all-zero CI crosses 0; all slower (median +34.4%); no split speedup on either arch.
B P confirmed (T46): all-zero -.15175 [-.40385,-.07681], 20/25, rho .932; 20/20 slower, none within floor.
kstart DONE: 10/19 timed; 4-way tie (gap 0), 0/10 resolved, USO1 bitwise 10/10; edge unpriced (replayed).
Reviewer R52 #41-42 applied (T48): signed underprediction; underfill tests g=4 forecasts. All targets DONE.
