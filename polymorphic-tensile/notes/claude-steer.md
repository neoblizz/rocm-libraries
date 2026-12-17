# Claude steering for graph-origami (session graph-reuse, pt/graph-reuse)

Paths are relative to `polymorphic-tensile/`; `O/` = `shared/origami/` at repository root.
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
  * Consequence [D]: an L2 capacity in about [3.5, 4.5] MiB is outcome-informed for M4 and
    STRUCT unless the specification or a microbenchmark registered beforehand fixed it. With
    such a capacity, the M4 and STRUCT cap signs do not corroborate a reuse term.
  * [S] At the 8 MiB specification the replay shows no thrash for any cap case. A
    specification-capacity reuse term therefore prices the cap at about zero, and the M4 sign
    question stays open.

### S1.2 Architecture decisions

**A. Stock Origami ties on all local E rows by construction.**
* [V] `O/src/origami/gemm.cpp` has no stagger input.
  * `staggerU_t` sits outside `config_t` (`O/include/origami/types.hpp:853`).
  * Only the selector reads it (`O/src/origami/origami.cpp:618`, `select_staggerU`).
* [S] The closure of all 253 local E rows (`tools/graph_core.py:1245`, `apply_edit`) changes only
  SU, mapping, shift, uso or kring. Reproduce with `python3 tools/graph_reuse/closure_fields.py`
  (structure only):

  | family | E rows | fields changed by the closure |
  |---|---:|---|
  | su_removal | 126 | SU |
  | su_removal | 59 | uso, with SU+mapping+shift (22), SU+shift (26), SU (5) or mapping+shift (6) |
  | column_mode | 46 | mapping and/or uso; **7 rows change nothing** |
  | col_stagger_cap | 10 | SU, mapping, uso |
  | codegen_kring | 10 | kring (5 also mapping and uso) |
  | kernel_substitution | 2 | kernel identity (never priced) |
  | Stream-K / work stealing | 27 on gfx942, 25 on gfx950 | GA, TPS, WA, GSU, WQS, sk_grid, sk_parts |

* Consequence: stock-versus-zero on E is decided only by the 52 CDNA Stream-K and stealing
  rows. On those rows the after-launch must be the incumbent's resolved grid, never one that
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

### S1.4 Adapter pointer: post-clamp StaggerU (2026-12-16 20:58 PST) [V]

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
