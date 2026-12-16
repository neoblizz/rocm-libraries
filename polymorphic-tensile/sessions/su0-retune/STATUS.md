# su0-retune

Phase: DONE

## Done
All six spec tasks complete. Full write-up in polymorphic-tensile/notes/su0-retune.md.

- **Task 0 VERIFIED, both sides.** CPU: six TensileLite variants differing only in
  StaggerU/Stride/Mapping produced byte-identical .s/.o/.hsaco/.co from four distinct generator
  cache keys, with the compare.md self-check passing. HW: TENSILE_DISABLE_STAGGERU=1 is bit
  identical to TENSILE_FIXED_STAGGERU=0, both differ from baseline, FIXED=8 gives a third value,
  all with the same selected solution and no rebuild. Extra: 0 of 13928 gfx1201 solutions reach
  the runtime auto-stagger path, so a logic-side conversion has full coverage.
- **Task 1 / E3.** On a saturated M=N=4096 square the stagger COSTS 12.6-12.8% at numMT_K>=128
  (15.5-18.7% on min_us), monotonic in stagger amount, flat within +-1% at numMT_K<=64. Class-0
  null control passes (+0.60%/-0.39%), validating the 26.2% analytical exclusion. Origami's 128B
  stride recovers 5.4% of the cost at K=8192; SU=0 still beats every stride by a further 5.2%.
- **Task 1 / E1.** StaggerU is run-to-run deterministic in every arm of every experiment -- the
  session premise is false, as phase 1 predicted. It DOES break row uniformity, graded with its
  magnitude (16 / 8 / 1 distinct rows of 4096 for SU 32 / 8 / 0) and solution-dependent.
- **Task 2 / E2.** No detectable aggregate change: geomean +0.42% +- 0.41%, inside 2 sigma, over
  111 Class 2/3 shapes; reproducible wins vs regressions balanced 24 vs 22; no predictor of which
  is which (the narrow-N hypothesis was tested and rejected, r=+0.013). The report measures its
  own noise (4.35% per-shape sd, not the 0.68% big-shape floor) rather than inheriting it.
- **Task 4 / THE CORRECTION.** On real LLM traffic, removing StaggerU COSTS 7-20%, concentrated at
  small batch (M=16 +17%, M=128 +20%, M=512 +7%, M=2048 -0.3%, M=8192 +1.4%; worst shape +50%).
  Confirmed a true stagger effect, not a build artifact: two-library fairpair +6.81% vs
  same-binary env lever +7.92%, per-shape r=+0.892. E3's "removal is free" framing was
  over-generalised from one saturated regime and is corrected in the notes.
  Structural checks: all 152 .co code objects byte-identical between the two builds, identical
  file-name sets, and ZERO reselection in all 332 fairpair groups.
- **Task 3.** The loss is a selection problem and is recoverable: the best SU=0 solution reaches
  parity (geomean +0.34% vs shipped, 5/8 shapes matching or beating it). The parameter-graph
  ranking FAILED (median winner rank ~550 of 780, no better than chance); ranking by DepthU
  descending then MT0 ascending gives median rank 24. Analytical top-3 costs 0.4% of brute force
  and captures 90.2% of the achievable gain at the median (57.8% mean). Validated at 4 repeats:
  SU=0 incumbent +32.87%, analytical replacement +16.09%, keep-better guard +6.28%.
- **Task 5.** Final report written: verified/measured/hypothesis split, measurement budget vs
  brute force (10761 spent, 7800 of it deliberate ground truth), what could not be settled, and a
  Proposed-changes section recommending retune-then-convert over a blanket conversion.

## Headline conclusion (contradicts the spec's premise -- stated plainly in the notes)
The spec's goal, "every shipped entry at StaggerU=0 with no performance regression beyond noise",
is NOT achievable on gfx1201 by converting the logic alone: blanket removal costs 7-20% on exactly
the small-batch LLM inference traffic the deterministic-RL use case depends on. The loss is
recoverable by solution reselection (parity is measured), but reselection must be explicit in the
logic -- the heuristic never reselects on its own.

## Next
- Nothing in this session. Follow-ups for the project: measure the fp8/bf8 strata (52% of the
  benchset, unmeasured here); settle the low-occupancy mechanism with counters on a non-WSL host;
  extend to gfx1200 and the other RDNA parts; and consider the StaggerUStride retune, which is a
  smaller and more reversible lever than removal.

## Blockers
- none

## Last-updated
2026-12-15T16:04:32-08:00

Summary:
- CORRECTION to the spec premise: removing StaggerU is NOT free on gfx1201 -- it costs 7-20% on small-batch LLM shapes (verified two ways, r=0.892).
- StaggerU is regime-dependent: costs 12.8% on saturated square GEMMs, worth 7-20% at low batch occupancy, neutral across the stratified mix.
- The loss is a selection problem and is recoverable: best SU=0 solution reaches parity (+0.34%); analytical top-3 recovers half for 0.4% of brute force.
- Whole-library proof: converting all 13195 StaggerU fields leaves all 152 device code objects byte-identical; the heuristic never reselects (332/332).
- All deliverables committed and pushed; finalize-history.sh clean (no old base, 0 host-name hits).
