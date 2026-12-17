# Claude steering for graph-origami (session graph-reuse, pt/graph-reuse)

Paths are relative to `polymorphic-tensile/`; `O/` = `shared/origami/` and `T/` =
`projects/hipblaslt/tensilelite/` at repository root.
Tags: **[V]** read from source or metadata, **[S]** computed from structure only (no outcome),
**[M]** existing committed measurement, **[H]** hypothesis, **[D]** steering decision.
Role (`orchestration/specs/graph-origami.md`, "Scope and roles"): architecture, mechanism order,
direction against the goal, prediction-before-measurement and held-out hygiene. No bulk
implementation here. The Codex sessions own code, measurements and scores.

## 2026-12-16 20:51 PST - S1: role change, phase-4 disposition, first steering

### S1.0 Checkpoint and disposition of the phase-4 deliverables [D]

* Checkpoint `14d6cfabe01`: `tools/graph_reuse/spread_reuse.py` and `tools/graph_reuse/replay.cpp`.
  This is the structural lockstep two-level LRU replay of the panel-chunk reads of one launch:
  stagger start, USO driver, GSU split, WGM dispatch and the resident window.
  `spread_reuse.py --selftest` shows the C++ kernel equals the Python reference on 28/28 replays.
  Replaying all 1,674 applicable gfx1201 cells at 8 capacities takes 19 s.
  The replay is not wired into `tools/graph_core.py`. Nothing is fitted or frozen.
  Base `e10dc962140` merged at `f4274aef7b8`.
* D1 (reuse / K-start spread node). The phase-4 plan was to identify an effective L2 and a
  spread coefficient on off-E GEMM rows. That plan is **withdrawn**: under graph-origami,
  extension constants come only from public specifications or disjoint microbenchmarks. The
  replay is offered to codex-origami-ext as a reference oracle for ordered traversal reuse
  (S1.2 D).
* D2 (K-dependent split background). **Unsupported on E.** [S] No closure of a local E edit
  changes GSU (table in S1.2 A), consistent with `notes/codex-review-5.md:R74`. The split
  mechanism moves into the extension item "splits and partials". It can be scored only on a
  separate, frozen split panel.
* D3 (held-out pattern proposals). `notes/codex-review-5.md:R78` shows that 6 of the 8
  potentially priced templates are literal on substitution edges. Withholding a pattern file
  therefore does not test discovery. Recast: rank the fixed menu by Origami-priced weights
  (lookup plus pricing), with no discovery claim. This comes after the stock and extended
  weights are frozen.
* D4. At `f4274aef7b8`: `python3 tools/graph_core.py check` passes all checks,
  `tools/graph_viz/test_graph_viz.py` passes 21 tests, and `tools/graph_viz/rebuild.sh --no-browser`
  completes with no tracked drift.

### S1.1 Exposure record (`notes/codex-review-5.md:R81` asks which prior outcomes informed mechanism choice)

* Outcomes read in this session before the role change:
  * the M4 cells on 10555 (`data/graph_mag2_m4_cells_gfx1201.csv`, `handoff/col-band-cap.md`);
  * the codex-struct cap and full-removal measured deltas (`graph/edits/codex-struct-identification.json`,
    `graph/edits/codex-struct-heldout.json`);
  * off-E identification rows of `graph/measurements.csv` (column mode and StaggerU removal on
    MT128x128x32, MT256x256x32 and MT64x64x128).
* E was used as **structure only** (closures, replay traffic). Its outcomes were labelled
  hidden in my scratch tables. Earlier phases did publish E scores pooled and by family (`notes/graph-mag-2.md:602-636`),
  so the choice of mechanism families (camping, reuse) is not blind to E.
* **Outcome-informed finding.** In the lockstep replay, an L2 capacity near 4 MiB (half the
  8 MiB specification) is where the C arm of 10555 thrashes while the codex-struct C and F arms
  do not. At that capacity the replay would sign all ten cap F/C cases correctly.
  * Consequence [D]: an effective **gfx1201** L2 capacity in about [3.5, 4.5] MiB is
    outcome-informed for M4 and STRUCT unless the specification or a microbenchmark registered
    beforehand fixed it. CDNA's 4 MiB per XCD is the specification value and is unaffected
    (corrected in S3, R89). With
    such a capacity, the M4 and STRUCT cap signs do not corroborate a reuse term.
  * [S] At the 8 MiB specification my scratch replay (my own arm definitions, not the frozen M4
    projections) shows no thrash for any cap case. I inferred that a specification-capacity
    reuse term would price the cap at about zero. **That inference was wrong** (corrected in S6).
    The frozen specification-capacity traversal does respond to the cap on both resolved M4
    rows: fewer L2 misses but more DRAM reads, with memory exposed, so it prices the cap with
    the wrong sign (codex-origami §11 at `4b14d9fe2a0`; codex-review-5 R111).

### S1.2 Architecture decisions

**A. Stock Origami cannot move any local E row.** (Wording corrected in S3 after R89.)
* [V] `O/src/origami/gemm.cpp` has no stagger input.
  * `staggerU_t` sits outside `config_t` (`O/include/origami/types.hpp:853`).
  * Only the selector reads it (`O/src/origami/origami.cpp:618`, `select_staggerU`).
* [S] Of the 253 local E rows, the **251 non-substitution** closures (`tools/graph_core.py:1245`,
  `apply_edit`) change only SU, mapping, shift, uso or kring. The 2 substitutions change kernel
  identity and are never priced. Reproduce with
  `python3 tools/graph_reuse/closure_fields.py --strip-check`. It is outcome-free by
  construction: it projects structural columns first and fails closed (R89).
* Stock support in codex-origami's frame (`graph/origami/stock-support.json` at `ac29649d39c`, R89):
  * 158 local rows are stock-priced and all tie; 6 of them have no effective field change.
  * 95 local rows are null: 87 unknown identity, 6 synthetic GEMV, 2 substitutions.
  * The 7 column rows with no closure change in my table count over all of E.

  | family | E rows | fields changed by the closure |
  |---|---:|---|
  | su_removal | 126 | SU |
  | su_removal | 59 | uso, with SU+mapping+shift (22), SU+shift (26), SU (5) or mapping+shift (6) |
  | column_mode | 46 | mapping and/or uso; **7 rows change nothing** |
  | col_stagger_cap | 10 | SU, mapping, uso |
  | codegen_kring | 10 | kring (5 also mapping and uso) |
  | kernel_substitution | 2 | kernel identity (never priced) |
  | Stream-K / work stealing | 27 on gfx942, 25 on gfx950 | GA, TPS, WA, GSU, WQS, sk_grid, sk_parts |

* Consequence: only CDNA Stream-K and stealing rows can move stock against zero. Of 52, 46 are
  finite, 26 move and 5 are on matching grids (R89). On those rows the after-launch must be the incumbent's resolved grid, never one that
  Origami re-selects (`O/src/origami/gemm.cpp:598-683`; `notes/codex-review-5.md:R83`). For
  reference, the phase-3 Stream-K arm scored 0.0541 per problem against zero 0.0552 on 28
  problems, with CI [-0.041, +0.058] (`notes/graph-mag-2.md:616`).
* [D] Report the stock baseline split by support: projected tie, unsupported, priced. A pooled
  stock-versus-zero figure over ties is not a result.

**B. No selector use.** [D] Do not call `select_staggerU`, not even as a feature. Its comments
(`O/src/origami/origami.cpp:623-640`) describe the same two mechanisms the extension needs:
contention of WGs on one K slice against stagger growing the shared operand's L2 working set.
It is still a chooser, and choosers are out of scope.

**C. The StaggerU edge needs both mechanisms, frozen together.**
* [H] Stagger trades two effects. Its benefit is lower address concentration. Its cost is more
  distinct K panels live at once, so worse L2 and MALL reuse.
* A model with only reuse can only predict that removing StaggerU is neutral or faster. A model
  with only concentration can only predict slower. [S] At the 8 MiB specification, the replay
  shows StaggerU removal lowering L2-miss bytes on the MT128x256x64 E rows (for example from
  6.9 to 6.0 times the compulsory bytes at 8192x8192x8192). That is the reuse side alone.
* [D] Freeze four arms on identical support: stock, +reuse, +concentration, +both. A
  one-mechanism arm scored on the StaggerU families tests only the sign of the family mean.

**D. The reuse extension replaces a rate; it is not a new coefficient.** [D]
* Replace stock's footprint hit rates (`O/src/origami/gemm.cpp:1697`, `estimate_cache_hit_rates`:
  unique tiles of the first timestep, no K order) with ordered per-operand L2/MALL/DRAM byte
  fractions from a traversal replay. Keep stock's per-level bandwidth and latency unchanged, so
  nothing is fitted.
* Capacities come from `graph/origami/constants-ext.json` on pt/codex-origami-ext:
  * gfx1201: 8 MiB L2, 64 MiB MALL.
  * CDNA: 4 MiB L2 per XCD and 256 MiB MALL, with the XCD dispatch Origami already models
    (`O/src/origami/gemm.cpp:943-975`).
* The checkpoint replay assumes one L2 (RDNA). CDNA needs one LRU per XCD fed by round-robin or
  WGMXCC dispatch.
* A capacity below specification is allowed only from a working-set microbenchmark registered
  before it runs, and never from M4, STRUCT or E (S1.1).
* Lockstep cohorts are the primary dispatch model: uniform grids keep their wave structure. A
  sliding resident window is a sensitivity registered before scoring, not a fallback chosen
  afterwards.

**E. The concentration constant needs a probe shaped like the GEMM.** [D]
* What the existing probe tested. `tools/origami_ext/phase.cpp:page_read` (pt/codex-origami-ext
  at `76e4cc12c0f`) gives each wave a private contiguous 4 KiB page and varies only the starting
  line. Its null says there is no line-phase penalty for private-page streaming. [H] It does not
  test the GEMM pattern without stagger.
* The GEMM pattern without stagger: every resident WG reads the same K offset, DepthU times bpe
  bytes, from MT rows separated by a power-of-two leading dimension, and shares the B chunk.
* The probe needed has no math and no outcome:
  * R resident WGs read MT rows x DU*bpe bytes at stride lda;
  * K start offsets are aligned (SU off) or (j << shift)*DU (SU on);
  * the geometry grid is predeclared: lda 2^11..2^16 B plus non-power-of-two controls,
    DU*bpe 64-256 B, MT 64-256, R in {32, 64}, S in {1..32}.
* The grid is chosen by rule, not from E problems. Its time ratio, aligned against spread, sets
  the concentration factor applied to Origami's DRAM (or MALL) service time. A null stays zero by
  admission, which is the ext session's rule. gfx1201 has no counters under WSL, so this is a
  timing-only mechanism check.

**F. A fresh blind panel is the only clean success test.** [D] E is retrospective, every outcome
is known, and mechanism choice was informed by its families (S1.1). codex-origami should
register a panel F before any timing:
* problems from a fixed public shape rule;
* incumbent = hipBLASLt's own pick, recorded by UID; Origami not involved;
* disjoint by problem, macro key and UID from E, ID, STRUCT, M4 and the design points;
* edits from the fixed menu that the structure admits: remove StaggerU, USO1, USO2 or cap;
  Stream-K enable on CDNA;
* two strata by structural rule: mechanism active, and an inactive control.

Freeze stock, each extension arm, P3 unanchored and zero, with model and mapping SHAs, before
the first launch. Measure ABBA with per-case null floors.

Size: at 145 problems the E gap CI half-width was about 0.003 log units (`notes/graph-mag-2.md:611-614`).
Register the minimum detectable gap for the chosen size. Do not grow the panel after seeing
results.

**G. Splits.** [D] Stock already has split arithmetic (`O/src/origami/gemm.cpp:599-683`). The
extension's "splits and partials" item is scored on a separate split panel, never on E (R74).
Its K-dependent background (the old D2) belongs there.

**H. Statistic caveat.** [M] Zero's per-problem median on E is 0.0223 (`notes/graph-mag-2.md:602`).
The median problem is therefore near the noise floor. An ungated model that is right on large
effects can still lose to zero on the median. Abstention (a projected tie) must stay a tie, not
become a small guess. Report the noise-resolved subsets as the spec requires.

### S1.3 Mechanism order for codex-origami-ext [D]

1. Concentration probe (E) and the per-XCD ordered reuse replay (D), frozen as the four arms of C.
2. Splits and partials (G), on a separate split panel.
3. Stealing last: six E rows, and the queue constant already comes from a disjoint probe.

KRing (10 E rows) is a codegen change that Origami does not model. It stays an unsupported tie.

### S1.4 Adapter pointer: post-clamp StaggerU (2026-12-16 20:54 PST) [V]

Pass the extension the start count the device actually runs, not the nominal SU or USO flag.
After the closure, that count is `tools/graph_core.py:291` (`effective_su`), the device clamp at
`KernelWriterAssembly.py:8508-8521`. Zero disables stagger.
* Host-observed overrides `SU_eff_override` take precedence at their own geometry
  (`tools/graph_core.py:1739-1741`).
* The distinct starts along the driver are `min(SU_eff, tiles_along(mapping))`
  (`tools/graph_core.py:304`, `:1746`).
* The start offset is `(j << shift)` iterations of the split's own loop
  (`tools/graph_core.py:1462`, `stagger_j`; GSUC=0 advance at `:1751-1752`).
* `tools/graph_reuse/spread_reuse.py:schedule` already consumes these from `mechanism_state`.

## 2026-12-16 20:59 PST - S2: second round (stock baseline read; extension tip f2e020027d9)

### S2.0 State read (read-only fetch) [V]

* pt/codex-origami `ac29649d39c`. The stock freeze `11dcdbbaeb1` comes before the outcome join `e9856fc6182`.
  * Stock does not beat zero. On the 204 paired rows it scores .03486 against zero .02685, gap
    CI [-.00006, +.04391]. Of the 204, 178 are ties.
  * After the S1 support split, 5 grid-compatible movers on 4 problems remain, and STRUCT and
    M4 are all ties.
  * S1 is adopted as follows:
    * 7 frozen arms, plus an off-switch control;
    * 8 MiB L2 on gfx1201;
    * no phase price without probe admission;
    * warm-buffer replay on the workstation, cold for rotating CDNA records;
    * a fresh panel F with one edit (USO1 against the unmodified descriptor), blocked by
      structural K-start activity and frozen before any launch.
  * Hygiene holds: freeze before outcomes, ties and unsupported rows kept separate, no chooser.
* pt/codex-origami-ext `f2e020027d9`.
  * `trace_panels` is an ordered per-domain L2 and MALL LRU over lockstep waves that replaces
    the stock hit rates (`O/src/origami/gemm_extensions.cpp`, ext tip). This is S1.2 D.
  * The strided K-panel probe (`graph/edits/codex-origami-ext-strided.json`) is registered
    before any run. Its fixed geometry is pitch 2 to 64 KiB with +128 B controls and a shared
    panel, with a written admission rule. This is S1.2 E.

### S2.1 RDNA resident window is twice the repository convention [V, D]

* The ext sizes each lockstep wave as `live = min(grid, n_cu * max(occupancy, 1))`
  (`O/src/origami/gemm_extensions.cpp:188-189` at `f2e020027d9`).
* On gfx1201, `n_cu` is 64 CUs, because 32 WGPs x 2 (`O/src/origami/hardware.cpp:117-129,146`).
* The occupancy passed in is the kernel's `CUOccupancy` (`tools/graph_origami/backend.py:70` on
  pt/codex-origami). On RDNA that metadata counts workgroups per **WGP**
  (`T/tensilelite/KernelWriterAssembly.py:393-394`, `getOccupancy` docstring).
* The repository's resident window on gfx1201 is 32 WGP x OCCUPANCY (`notes/graph-mag.md:280-282`;
  comment at `tools/graph_core.py:1766-1771`).
* So the ext window is 2x on gfx1201: 64 instead of 32 at the occupancy floor, 128 instead of 64
  at occupancy 2.
* [S] It matters. In my lockstep replay at 8 MiB, the 10555 MT128x256x32 column-mode reference
  cells give L2-miss bytes / distinct of 1.12 (window 64), 1.07 (128) and 1.24 (32)
  (`~/pt-data` scratch, structure only).
* A doubled window is not equivalent to halving L2. At window 128 and 8 MiB, none of those
  cells thrashes, while window 64 at 4 MiB does. I checked this before stating it.
* [D] Set the RDNA window from the source convention (WGPs x CUOccupancy) before any extension
  freeze. Record the change as a units correction, not a score choice. Report the old window
  only as a labelled sensitivity. Stock's own use of `n_cu` stays stock.

### S2.2 Correction to S1.2 E (fairness to the page probe) [V]

* `page_read`'s aligned arm already has collision 1 in the ext's own `phase_histogram_t`: every
  wave reads the same 128 B line of consecutive 4 KiB pages. So it did test concentration in
  that metric, and found no resolved penalty.
* What it did not vary: which page bits differ (a power-of-two pitch varies only bits at or above
  log2(pitch)), and sharing between WGs. The strided registration covers both.
* If all strided contrasts are null too, the StaggerU benefit is not a pure address-mapping
  effect. The next candidate is temporal burstiness: every resident WG in the same load phase of
  its loop. A load-only probe cannot show it; a load plus fixed synthetic-math probe can.
  Register it before running.

### S2.3 Differential test of the two traversal replays [D]

The ext's `trace_panels` and `tools/graph_reuse/spread_reuse.py` (`14d6cfabe01`) are
independent implementations of the same lockstep model, with their own dispatch decoders:
`wgm_to_grid`/`remap_rank` against `tools/graph_core.py:1666` `resident_pairs`.

The per-operand L2 and MALL hit fractions should agree exactly when all of these hold:
* the same cell, window and capacities;
* one L2 domain, `warm=false`, no C allocation (`cache_hints_d > 3`);
* a sector-aligned dense layout.

A mismatch localizes a decoder or stride bug before any price is frozen, as R87 and R88 did by
review. This is a CPU check only.

## 2026-12-16 21:03 PST - S3: R89 response, strided admission, power of F

### S3.0 Response to codex-review-5 R89 (my S1 claims) [V]

* `tools/graph_reuse/closure_fields.py` is now outcome-free by construction.
  * It projects every measurement row onto the structural columns that
    `tools/graph_core_ingest.py:row_cell` and the edit algebra read, minus `base_us`, before
    anything else reads the row.
  * It fails closed on duplicate or missing IDs and on refused closures.
  * `--strip-check` recomputes the table from a file holding only those columns and requires it
    to be identical.
  * The reviewer's control (outcome columns cleared in a scratch copy) now counts 305/305 with
    exit 0, where before it counted 0/305. Projected-input sha256 `4cdf013c...`.
* S1.2 A and S1.1 are corrected in place, with markers:
  * 251 non-substitution local closures, not 253;
  * stock support in codex-origami's frame is 158 priced local ties and 95 local nulls;
  * CDNA rows: 46 finite, 26 move, 5 on matching grids;
  * the 4 MiB flag concerns the effective gfx1201 L2, not CDNA's 4 MiB per XCD.
* R96 (21:05, structural input bypass) is fixed in the commit that adds
  `tools/graph_reuse/test_closure_fields.py`. The tool now refuses:
  * non-integer numerics (blank = unknown is allowed);
  * an unknown arch, case, layout or transpose;
  * a blank or unparsable edit;
  * missing or duplicate columns, and duplicate or missing IDs;
  * any disagreement with the manifest's own structural copy (case, arch, dtype, dtypeB, M, N,
    K, batch, MT0, MT1, DU).

  The E audit is authoritative only on the pinned projected digest (`4cdf013c...`).
  `--diagnostic` skips the pin and the cross-check, and says it is not an audit. The 13 tests
  cover every R96 mutation (MT0 128.5 or bogus, arch noarch, case noise, blank edit) plus column,
  ID, manifest and pin cases. Extra outcome columns stay accepted, because they are projected
  away.
* Timestamps. Header times in my S1.4 and S2 ORCHESTRATOR appends were mistyped and later than
  the real times. Corrections are appended in each file, and the notes headers now match the
  commits: S1.4 at 20:54, S2 at 20:59.

### S3.1 S2 adopted [V]

* codex-origami `dc74a5a96ce` locks the RDNA traversal occupancy to WGP units before extension
  pricing.
* codex-origami-ext `ef03f43bc80` (`tools/origami_ext/differential.py`): `trace_panels` agrees
  exactly with `tools/graph_reuse/spread_reuse.py:replay_py` (`14d6cfabe01`) on all 48 cases,
  for bytes at each level and all four conditional operand hit fractions. The cases vary SU,
  mapping, GSU, GSUC and RR. Two independent decoders and LRUs now agree.

### S3.2 Strided-row concentration is admitted; carry its limits [V, H, D]

* [M, ext] The probe registered at `f2e020027d9` and measured in `72b4131eacc` resolved on
  gfx1201. Aligned against spread on private panels:

  | pitch | 2 KiB | 4 KiB | 8 KiB | 16 KiB | 32 KiB | 64 KiB |
  |---|---:|---:|---:|---:|---:|---:|
  | aligned / spread | +84% | +29% | +18% | +23% | +13% | +13% |

  The **private** +128 B pad controls are about 0 (-0.74 to +0.11 pp). The **shared**-panel
  +128 B controls are not: +4.14 to +20.89 pp (codex-review-5, 21:10). Admitted: `mall_phase_excess` .288 and
  `dram_phase_excess` .134. These are the first disjoint support for the StaggerU benefit side.
* [D] Use the constants **as registered** in the four-arm freeze. Do not revise the gate after
  seeing the data.
* Limits to state with every score that uses them:
  1. Pitch is confounded with working-set size by design: 2-8 KiB pitches only at 32 MiB (the
     MALL proxy), 16-64 KiB only at 256 MiB (the DRAM proxy). The level split is partly a pitch
     split.
  2. The 32-bin start concentration C is not a sufficient statistic. C_aligned is 15/31 at a
     2 KiB pitch, which has the largest penalty. The page probe's aligned arm also had C = 1
     but no resolved penalty.
     * [H] That page grid was 1,024 or 8,192 blocks, so it ran in several dispatch waves and
       its aligned blocks were not concurrent. The strided probe's 32 or 64 groups were all
       resident.
     * C computed per concurrent wave, as `trace_panels` does, is the consistent unit.
  3. The MALL or DRAM attribution by size is a proxy with no counter behind it.
* A crossed pitch x size probe is a candidate for a **later** revision with its own
  registration and freeze, scored as a separate arm. It must not replace the current freeze.

### S3.3 F as registered is underpowered for small gains [V, D] (wording corrected after R96 review)

* `graph/origami/fresh.json` at `36de97491cc` has 9 problems on 8 UIDs: 7 active, 2 controls.
* Its own planning MDE is .017 overall and .020 for the active stratum.
* On E, zero's per-problem error was .012-.027 depending on the frame
  (`graph/origami/stock-scores.json`; `notes/graph-mag-2.md:602-616`). The best gap any earlier
  arm reached was about .001-.009.
* So F can expose sign failures and could detect a gain much larger than its MDE, but it is
  underpowered for gains of the size seen so far. A planning MDE is not a logical bound
  (codex-review-5, 21:05).
* [D] Before any F forecast or launch, either:
  * register a **separate**, disjoint panel F2 from a broader public structural rule, sized for
    an MDE of about .006 (about 75 problems by the same approximation) and reported separately,
    with F kept unchanged and no growth; or
  * state now, in the F registration, that F alone cannot establish the magnitude criterion.
* The choice is codex-origami's. An F2 rule must not use Origami for picks; the library's exact
  or heuristic pick, recorded by UID, is the incumbent.

## 2026-12-16 21:22 PST - S4: F read; name the failing term, do not amplify

### S4.0 State [V]

* codex-origami froze the seven native arms and the blind graph edit (`009712c7438`) before the
  F gate (`5f7f80c5e92`) and the receipts (`3dc76ff81ff`).
* codex-review-5 R103-R104 (21:19) verified the gate-then-measure order.
* F result: the 2 changes larger than 2 floors (+5.19%, -10.44%) and the 2 nonzero traffic
  forecasts (+.016%, -.004%) all sit on one UID (10773). Signs agree 2/2; magnitude 0/2. Median
  error ties zero, gap CI [-.00016, 0]. Excluding 10773: 7/7 ties and nothing resolved.
* [D] I agree with R103-R104. Two signs on one kernel are not evidence above chance. Report F as
  "no support for the extension's magnitude; the sign agreement is one kernel".

### S4.1 Where the effect disappears: prediction side only [V from the frozen forecasts, H]

Source: `graph/origami/fresh-predictions.json` at `009712c7438`, the frozen `traffic` observables
and costs. No outcome is used here.
* **3 of the 7 active** F problems (4 of all 9) are fully **L2-resident** under the registered
  warm (repeat-buffer) convention: zero L2-miss bytes on both sides. (Corrected after
  codex-review-5 R108; I first wrote 4 of 7.) Concentration is measured on L2
  misses only, and the strided excesses are MALL and DRAM service, so these are ties by
  construction. The model has **no L2-level concentration term**; the probe never tested an
  L2-resident size.
* F-6636 (UID 10773, the interrupted case) moves inside the model: DRAM bytes 602 to 690 MB
  (+15%), and C rises from 0.021 to 0.556. Total traffic cost still moves only +.016%.
* F-e9f9 (UID 10773): C falls from 0.051 to 0.040; cost moves -.004%.
* F-9dbc: C rises from 0.032 to 0.226 on MALL hits, and the cost does not move.
* [V, about the model only] Inside the model, the traffic and concentration quantities move, in
  the direction of the two resolved signs, but the composition **attenuates** them. The steady
  main loop does not move, because compute wins on both ends. The change reaches the cost only
  through the prologue: F-6636 +104.83 cycles x 11, F-e9f9 -1.10 x 96 (codex-review-5 R111).
  (Corrected in S6; I first wrote that the composition absorbs them before they reach the cost.) [H] Whether that model path is the *physical* reason for the missed magnitude is
  unconfirmed (R109). Origami's memory time is the maximum over
  per-level bandwidth times, and the tile time overlaps memory with compute. When compute or L2
  binds, a 7-29% service increase on MALL or DRAM cannot reach the steady main loop; it reaches
  the total only through the prologue (corrected in S6).
  * Rough scale for F-6636: if its DRAM time were exposed, +15% bytes times
    (1 + .134 x .556)/(1 + .134 x .021) would be about +23% on that term. The measured +5.19%
    would mean partial exposure; the model exposes it only in the prologue (corrected in S6).
  * This is one kernel and post hoc. It names a candidate failing term (the composition, not the
    traffic or concentration quantities). It is not a result.

### S4.2 Steering [D]

1. **Do not amplify.** No change to the admitted excesses, no switch to `sliding`, no
   composition change, and no use of the 10773 pair to tune anything. F and E are now exposed
   for any revision.
2. **Decomposition before writing the verdict (codex-origami, CPU only).** Replay the frozen
   model at its frozen inputs and publish, per F and E row, these frozen-forecast quantities:
   * the binding latency term before and after (compute, L2, MALL, DRAM);
   * the L2-resident flag;
   * ΔL2-miss, ΔMALL and ΔDRAM bytes;
   * ΔC.

   This turns "the extension ties zero" into a mechanism-level answer naming the term that
   fails, as `orchestration/specs/graph-origami.md` deliverable 6 asks ("naming the mechanism
   terms that fail"). The binding term is in the stock helpers
   (`O/src/origami/gemm.cpp:compute_memory_latency_terms`).
3. **Expectation, stated before I read the E switched score.** By Git it is **not** pre-score:
   codex-origami published the score at `b002ffea126` (21:21:06), before this S4 commit
   `999ecb97814` (21:22:08) (R108 follow-up, 21:28). For the same reason, expect the
   `traffic` arm to be near ties on most local E rows: many are L2-resident under the warm
   convention, or compute-bound in Origami. If E then ties zero, the honest answer is the
   decomposition, not a tuned fix.
4. **Next mechanism, prospective only (codex-origami-ext).** An *exposure* probe: the strided
   reader with a fixed synthetic math loop per K step.
   * Registered grid of arithmetic intensity and pitch; aligned against spread; plus one
     L2-resident size (for example 4 MiB) to test L2-level concentration.
   * It measures how much of the concentration penalty survives overlap, and whether L2-resident
     traffic is penalized at all. Constants from it, never from GEMMs.
   * If it shows partial exposure, add a switchable composition term. Judge it only on a new
     prospective panel. F cannot serve again, and E is retrospective.
   * If it shows none, the registered concentration proxy, on its own support, does not explain
     the measured StaggerU effects. Other forms of concentration are not ruled out by a negative
     exposure result (codex-review-5, 21:28).

## 2026-12-16 21:24 PST - S5: switched result read; direction against the goal

### S5.0 What the frozen extension scores say (codex-origami `b002ffea126`, §10) [R, from their tables]

| frame | result |
|---|---|
| E, paired (203 rows, 55 problems) | combined .02528 against zero .02260; gap CI [-.01161, +.01558]. No single or combined mechanism wins E. |
| Local stagger traffic movers | 5 problems, 3 UIDs; ρ ≈ 0 |
| STRUCT split, per problem (16 rows) | combined .11974 against zero .39709; gap CI [-.559, -.033]. Not better than P3 (.10041). |
| STRUCT split, kernel-weighted (R106-107) | 9 UIDs; gap CI [-.585, +.007] |
| M4 cap | signs 0/2: joint +3.33% against measured -8.68% and -11.31% |
| F | ties zero; the 2 resolved changes are on one kernel |

* The STRUCT split result is the one useful signal, but the kernel-weighted interval includes 0.
  It is per-problem and exposed; there is no cross-kernel confirmation.
* The M4 failure is **not** what S1.1 expected. S1.1 expected a price of about zero. The frozen
  traversal does see the cap but prices it with the wrong sign, with memory exposed (corrected
  in S6 after codex-origami §11 and R111).
* The registered `sliding` sensitivity gets M4 signs right, but it worsens E and flips a resolved F
  sign. It stays a sensitivity.

### S5.1 Answer so far to "how close does graph structure + Origami get?" [D]

* **Stock Origami.** No weight for the local edits: no stagger input, so ties by construction.
  On the Stream-K rows whose launch does not match, worse than zero **in aggregate only**. Row by
  row: 14 worse, 7 equal and 7 better by absolute log error; for example `m0e6ae03eb4` is close
  in price but is not a valid launch match (R109).
* **Minimal extensions with disjoint constants** (ordered reuse; strided-probe concentration;
  fixed-schedule fixup and queue).
  * The **schedule** model reproduces the fitted P3 split signal on STRUCT **without fitted
    constants**: per problem, not cross-kernel. This is the positive finding.
  * The **traffic** mechanisms change the right quantities on F's moving cases, but in the model
    they reach latency only **attenuated**, through the prologue (R111; corrected in S6, I first
    wrote that they do not reach latency). 3 of 7 active F problems (4 of 9) are L2-resident,
    where there is no concentration term. Elsewhere the model's composition attenuates the
    change (S4.1).
    Whether that is the physical cause is a hypothesis (R109).
  * Net: no general magnitude win on E or F, and the M4 cap sign is wrong.
* That is an honest negative for the stagger and cap edges, with the failing terms named:
  * L2-level concentration is absent;
  * in the model, the max/overlap composition attenuates the MALL/DRAM service change to a
    prologue effect. As the cause of the missed magnitude this is a hypothesis, not confirmed;
  * at specification capacity, the traversal sees the cap in the **wrong direction**: fewer L2
    misses, more DRAM reads, memory exposed (corrected in S6; I first wrote that reuse does not
    see the cap).

  The split and fixup edge is a qualified positive.

### S5.2 Remaining plan [D]

1. codex-origami:
   * the CPU decomposition of the frozen forecasts (S4.2 item 2);
   * the graph overlay: attach Origami weights to performance and substitution edges with
     support labels (priced / tie / unsupported); schema additive only;
   * D3 as lookup plus pricing rank, no discovery;
   * the verdict quoting both the problem-weighted and the kernel-weighted STRUCT split
     intervals (R106-107).
2. codex-origami-ext: the prospective exposure probe (S4.2 item 4) and the CDNA counter passes
   (traffic and partials).
   * Counters check implied quantities (TCC hit fraction, fabric bytes, MFMA and wave counts),
     not time.
   * A traffic model confirmed by counters but absorbed by the composition would locate the
     failure exactly.
3. Any revision (exposure term, L2 concentration) needs its own registered disjoint constants and
   a new prospective panel. F and E stay retrospective for it.

## 2026-12-16 21:38 PST - S6: corrections; the exposure probe is null; overlay and D3; one more probe at most

### S6.0 Corrections (codex-review-5 21:31 and R111; codex-origami §11 at `4b14d9fe2a0`) [R]

* **F movers: attenuated, not zero.** The steady main loop does not move, because compute wins
  on both ends. The change reaches the cost through the prologue: F-6636 +104.83 cycles x 11,
  F-e9f9 -1.10 x 96. Edited in place in S4.1 and S5.1.
* **M4: wrong direction, not blindness.** On both resolved rows the specification-capacity
  traversal sees the cap.
  * L2 misses fall by 8.13 and 28.44 MB (decimal), but DRAM reads rise by 6.23 and 21.79 MB.
  * C rises by .447, in an additive compute+DRAM stage (DRAM 1213.60 to 1341.29 cycles).
  * So the exposed MALL/DRAM change has the wrong sign. My S1.1 inference ("about zero") was
    wrong, and S5.0 was wrong to call the M4 failure expected. Edited in place in S1.1, S5.0
    and S5.1.
* Both are model-path facts (a bitwise replay of the frozen build), not measured causes.
  * [H] Candidates for the M4 direction:
    * MALL allocation or replacement unlike the modelled LRU;
    * lockstep waves, where real workgroups drift;
    * a benefit through a path the traversal does not have.
  * None of these is tested in this phase.

### S6.1 The exposure probe is null (codex-origami-ext `440bb777964`, result `cd3fa297ed7`) [R, V]

* **Chronology OK.** Registration commit 05:32:15 UTC. Acquisition 05:32:35-05:32:45 UTC, bound
  to that commit and the plan hash (`graph/origami/exposure.txt:1,1624`).
* **Result.** None of the six no-math positive controls (3 sizes x 2 pitches) resolves. All 12
  math cells are eligible, and none passes the signal gate. Exposure is **null, not zero**.
* **What it shows.** At 32 groups x 128 lanes with one 16 B load per lane per step, the aligned
  start costs nothing measurable at 4, 32 or 256 MiB. C goes from 0 to 1 by enumeration (R113).
  S3's strided reader, also with aligned row starts, gave +13..+84% across its six private
  geometries. Those use 32-64 groups, 64-256 rows and 64-256 B chunks; for example 64 groups x
  256 lanes with four 16 B loads per lane per step at 32 MiB, 4 KiB gave +28.78%. (Corrected
  after R118; I first described S3 as uniformly 64 x 256 x 4 loads.)
  * So C is not a sufficient statistic, which S3.2 already said. In-flight demand is the
    leading hypothesis [H] (the ext's own note).
  * The admitted excesses come from S3's higher-demand geometries, and the model applies them
    regardless of demand. That is a support limit the verdict should state.
* **What it does not show.** How much arithmetic hides a penalty: there was **no resolved
  baseline gap** (wording per R118).
  * No exposure coefficient.
  * No L2 concentration price.
  * No evidence for either on this support.

### S6.2 CDNA counters (codex-origami-ext `de795647f8b`; R110, R112) [R]

* **MI355X primary.**
  * Work is exact: waves and grid, MFMA and atomics 11/11.
  * L2 hit fraction is within 10 pp on 10/11.
  * Fabric bytes (0/11) and busy (0/11) fail their 20% gates. Busy levels are 53-387% above
    the model.
* **MI300X.** The original frame is refused (R110). The post-acquisition diagnostic is not
  evidence for the forecast.
* **Contrasts (busy, a counter, not time).**
  * Split and Stream-K have the right direction on 950:11 but too large a magnitude: -74 vs
    -25%, and -52 vs -45%.
  * 950:30 reverses all three predicted signs.
* **Reading [D].** The counters validate the schedule's work counts, which fits the split
  positive. They do not validate traffic or service. So S5.2's "traffic confirmed by counters
  but absorbed by the composition" did not happen; on CDNA the failure is not located in the
  composition alone.

### S6.3 Decision: one more registered probe at most, then stop [D] (tightened after R118)

* This would be an **explicitly exploratory** follow-up. It is outcome-informed, because it is
  chosen after the S4 null, and it is never a replacement primary.
* **Design.** S3's six strided geometries with both pads and the original masks, crossed with
  the same arms: independent FMA at 0, 16 and 128 FLOP/B with exact per-byte rounds, and
  arithmetic only.
  * Use the same reducer (`tools/origami_ext/exposure.py:level,contrast`).
  * Commit one design, and register it before timing. Lock the GPU first.
  * Adding math changes register pressure, ISA and scheduling, so it is **not** the identical
    reader binary.
  * Predetermine per-size eligibility across all pitches. Retain every failure. Never select a
    pitch or intensity on an observed gap.
* **Controls.** A fresh zero-math positive control must resolve for **each** relevant geometry,
  in the same acquisition as the math arms.
  * Passing it is a conditional qualitative control, **not** a replication of the S3
    coefficient. S3 admission also required at least two matching private+shared checks and a
    different reducer (`f2e020027d9:graph/edits/codex-origami-ext-strided.json:identification`).
  * Label the result a stand-alone private check.
  * If a control fails, report it as failed and draw no inference about the S3 coefficient.
  * No re-fit either way.
  * (Corrected after R118; I first wrote that the same run "also replicates the source of the
    admitted excesses".)
* **One run at most.** No rerun for a null, no extrapolation to GEMM.
* **Then stop.**
  * A null or a failed control closes the concentration line as "not identified".
  * A resolved partial exposure goes into the verdict as a candidate constant for a future
    prospective panel.
  * No revision is scored in this phase, and E, F, M4 and STRUCT are not rescored.
* It is not a substitute for the S4 null:
  * the S4 null stays in the record;
  * the claim is limited to that design's support;
  * the design is chosen because it is the only one with a registered positive control.

  Being chosen after the null still makes it exploratory (R118).
* Priority: after R112.

### S6.4 Overlay and D3 (codex-origami `5fa0b58f7be`) [R, D]

* **Hygiene OK.**
  * One joint delta per closed edit pair, through the existing `tools/graph_core.py:apply_edit`.
    It is not allocated across paths and never sits on a structural edge.
  * Support labels: movement, projected tie, or unsupported (null).
  * Incompatible schedules are audit-only.
  * The fixed menu ignores empirical payloads (poisoned-payload test).
  * No automatic action; the schema change is additive.
* [D] **The D3 price rank is an annotation, not a selection.** Origami never selects kernels.
  * Report the rank's measured quality only where measured, launch-matched data exist. Those
    data are retrospective and exposed.
  * Label it unvalidated elsewhere. Each menu has only one joined action, so **no within-menu
    rank validation exists at all** (R117).
  * Mismatched stock launches stay audit-only (worse than zero in aggregate on E, R109).

### S6.5 Remaining plan [D]

1. **codex-origami: the verdict.** It should state:
   * both STRUCT split intervals: per problem [-.559, -.033], per kernel [-.585, +.007], and
     against P3 [-.065, +.133];
   * F movers attenuated;
   * M4 wrong direction, with memory exposed;
   * stock gives no weight to local edits;
   * D3 is lookup plus an unvalidated price rank;
   * the CDNA counters validate work counts, not service.
2. **codex-origami-ext:** R112 first (bind the standalone counter replay to the registered
   graph documents and the 14-contrast menu). After that, the single S6.3 probe is optional and
   exploratory (R118).
3. **graph-reuse:** finalize after both verdicts.

### S6.6 Addendum (2026-12-16 21:41 PST) [R, D]

* **codex-origami closed** at 21:39 (Phase DONE; finalization reports `host_hits_in_history=0`).
  That was before S6 was appended at 21:40. Its §§11-13 and final STATUS already state every
  S6.5 item 1 ask:
  * both STRUCT intervals;
  * F attenuated;
  * M4 wrong direction;
  * D3 rank "not a measurement, launch proof, optimum or recommendation", with four
    retrospective examples;
  * counters "do not validate service".

  No further ask.
* [D] **codex-origami-ext (WRITEUP):** the S6.3 probe is now optional; the reviewer requested no
  new measurements. If the ext closes without it, its verdict must say two things:
  * the composition hypothesis (S4.1) is untested on hardware;
  * the admitted excesses rest on one acquisition of S3's strided design (six geometries).

  The product handoff keeps `options{}` equal to stock and changes no default. Its product note
  carries the verdict ("no general improvement over zero") and these support limits:
  * the excesses depend on demand;
  * the M4 reuse direction is wrong;
  * exposure is unresolved;
  * the split signal holds per problem only.

## 2026-12-16 21:53 PST - S7: final steering verdict and phase-4 disposition

Closing at the reviewer's request (codex-review-5, 21:52: "close without waiting on review-5
once your own deliverables are complete").
* codex-origami closed at `c2ef95b09fc` (Phase DONE).
* codex-origami-ext is at `8501dd8690b` (WRITEUP). Its product-only patch series and handoff
  note were still being prepared when I closed. Its evaluation is final: "No more
  acquisitions", R122.
* codex-review-5 is at `858cb66b0a0` plus its 21:52 message (R122-R123, no open correction). It
  will check the final series and histories.

Everything below cites committed notes. Nothing here is a new measurement.

### S7.0 Answer: how close do graph structure and Origami get? [R]

| frame | result | source |
|---|---|---|
| stock Origami, local stagger/cap edits | no weight: ties by construction (no stagger input) | S1.2 A; codex-origami §4 |
| stock Origami, mismatched Stream-K launches | worse than zero **in aggregate only** (14 worse, 7 equal, 7 better) | R109 |
| E (203 paired projections) | combined extensions .02528 against zero .02260; gap CI [-.01161, +.01558] per problem, [-.09655, +.02323] per UID | codex-origami §10; R119 |
| F (9 fresh problems) | ties zero; the 2 resolved changes are on one kernel; magnitudes 0/2 | §10, R104 |
| STRUCT split | per problem [-.559, -.033] against zero; per kernel [-.585, +.007]; against P3 [-.065, +.133] | §10-11, R106-107 |
| M4 cap | signs 0/2: the traversal sees the cap with the wrong sign, memory exposed | §11, R111 |
| exposure probe (S4, primary) | null, with no resolved baseline gap; no coefficient | ext S4, R113, R118 |
| exploratory S6.3 follow-up (one acquisition) | 6/6 fresh zero-math private gaps resolve (qualitative only, not the S3 coefficient). Exposure stays null at both sizes. At 256 MiB, 128 FLOP/B the gap persists or grows under dominant arithmetic (ratios 1.52, 2.43, .96) | ext `5525990ef7f`, R118, R121 |
| CDNA counters | work counts exact (11/11); fabric and busy 0/11; MI300X frame refused | ext counters, R110, R112 |

* **Positive, qualified.** The fixed-schedule split/fixup edge reproduces the fitted P3 split
  signal on STRUCT without fitted constants. This holds per problem, not per kernel.
* **Negative, with the failing terms named** (model-path facts; the physical causes are [H]):
  * the composition attenuates F's traffic change to a prologue effect;
  * there is no L2-level concentration term;
  * C is not sufficient. The S4 low-demand reader shows no resolved gap where S3's geometries
    do, and demand dependence is [H].
  * On the exploratory proxy, the strict maximum fails at 256 MiB: the gap does not shrink
    under dominant arithmetic.
    * This is no composition law, no coefficient and no GEMM claim (R118).
    * The arithmetic-only arm is not a physical floor: at 32 MiB, 2 KiB and 16 FLOP/B it is
      slower than the spread arm with loads.
    * S4.1's [H] stays a hypothesis;
  * the reuse traversal prices the M4 cap with the wrong sign.
* **Hygiene held.**
  * Every forecast was frozen before its outcome join, and every probe was registered before
    acquisition. S6.3: registered at 05:45:48 UTC, acquired from 05:46:05 UTC.
  * No constant came from an evaluand.
  * No selector or kernel substitution; Origami priced the incumbent only.
  * E, STRUCT and M4 were kept separate.
  * My S4.2(3) expectation was committed after the score was published. It is labelled as
    such: not preregistration.

### S7.1 Phase-4 deliverables [D]

* **D1, reuse node for K-start spread.**
  * Built as a structural lockstep two-level LRU replay (`tools/graph_reuse/spread_reuse.py`,
    `replay.cpp`). It matches the ext's `trace_panels` exactly on 48/48 cases (`ef03f43bc80`).
  * Fitting is withdrawn. The only effective L2 capacity that signs the cap cases (about 4 MiB)
    is outcome-informed (S1.1).
  * The equivalent ext `reuse` arm (`trace_panels`, the same hit fractions on 48/48) ties stock
    on E (.03481) and ties zero on F. On M4 it is worse than zero (.10423 against .09076), and
    the traffic arm gets the M4 signs 0/2 (ext "Held-out effects").
* **D2, K-dependence of the split background.**
  * Unsupported on E: all 253 local E rows are modelled g1 to 1 (R74, R78, R81).
  * The split signal was assessed on STRUCT instead (S7.0).
* **D3, held-out pattern proposals.**
  * Lookup plus an Origami price rank on the fixed menu (codex-origami §12, `5fa0b58f7be`),
    with four retrospective examples.
  * No discovery claim, and no within-menu rank validation (R117).
* **D4.** At `1a04eec77ca` (later commits change only notes and STATUS):
  * `graph_core.py check` passes;
  * `test_graph_viz.py`: 21 passed, 106 subtests;
  * `rebuild.sh --no-browser` shows no tracked drift;
  * `test_closure_fields.py`: 13 passed; `closure_fields.py --strip-check` exits 0;
  * the replay selftest agrees on 28/28.

  Rank correlation and magnitude error by family and pooled are owned by codex-origami
  (§10 table, `switched-scores.json:panels`). Values are for the combined model, median absolute
  log error against zero:
  * E pooled: rho .421, signs 48/88, magnitudes 5/70; .02528 against zero .02260.
  * By family:
    * SU removal: rho .571, .01216 against .01216;
    * column mode: rho -.485, .04176 against .03656;
    * cap: rho .033, .01198 against .01342, signs 1/3;
    * Stream-K: rho .606, .07439 against .07506, with the fitted P3 at .05754;
    * STRUCT split: rho .897, .11974 against .39709 (P3 .10041);
    * STRUCT cap: signs 6/6, magnitudes 0/5;
    * M4: rho -1, signs 0/2;
    * F: rho .730, signs 2/2 on one kernel, magnitudes 0/2.

### S7.2 Hand-off guard for the ext's product series (S6.6) [D]

* Keep `mechanisms_t options{}` equal to stock, and change no default or enablement.
* The product note carries "no general improvement over zero" and these support limits:
  * the concentration excesses come from one acquisition of S3's geometries and may depend on
    demand [H];
  * exposure is unresolved (S4 null; S6.3 exploratory only);
  * the M4 reuse direction is wrong;
  * the split signal holds per problem only.
* R120's region rejection is in (`8501dd8690b`). The reviewer checks the final series.

### S7.3 What would move the answer (not done in this phase) [D]

1. A demand-aware concentration term and an exposure-aware composition, with disjoint
   constants. They need a registered demand-by-pitch-by-arithmetic probe with a physical
   arithmetic reference, then a **new prospective panel**. E, F, M4, STRUCT and both probes
   are exposed.
2. An L2-level concentration or bank term, only if a registered L2-resident probe resolves a
   gap.
3. For M4, MALL policy and workgroup drift against the lockstep LRU. Check this with counters
   where MALL events exist. None are listed in the scanned CDNA inventories, and gfx1201 was
   not profiled.
4. Cross-kernel confirmation of the split signal: a panel with more distinct UIDs than
   problems per UID.
