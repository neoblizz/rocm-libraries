# Spec: graph-origami - solve the prediction problem with Origami as the backend for graph edge weights (2026-12-16)

## Why
User directive (2026-12-16 20:22 PST): "solve the prediction problem" BEFORE productizing the graph/viewer, and asked
whether an analytical model is used. Change of plan (20:23 PST): do NOT build a new analytical model from scratch. Use
Origami, the existing analytical GEMM performance model in this repo (shared/origami, Python bindings in
bindings/python/rocm-origami, used by hipBLASLt/TensileLite), as the BACKEND for graph edge weights. This OVERRIDES the
2026-12-15 22:10 rule "origami is a reference only".

Current state: graph edges use semi-analytical terms with constants fitted to data (occ_roof, kappa_camp, rho0, I0,
split_wg_cost, sk_fixed_us, sk_tile_us). Held-out rank correlation is ~0.55, but magnitude error does not beat the zero
predictor (predict "no change"). A missing reuse term flips the sign of the M4 column-band cap effect. Phases 3
(graph-mag-2, codex-mech, codex-struct) ended as honest negatives.

All other standing directives in _common.md apply (graph is the deliverable; no retuning; no brute-force search; same
incumbent kernel; no kernel substitution; recovery patterns + handoff series; stable visualization-ready schema; allowed
compute only, never the retired mi355x cluster; gpu-lock on shared GPUs; never develop/upstream).

## Principle
- The graph remains the STRUCTURE: nodes, constraint/derivation/codegen/performance/substitution edges, edit algebra,
  recovery patterns.
- Origami becomes the EDGE WEIGHT FUNCTION:
      predicted delta(edit, incumbent config, regime) = Origami(config after edit) - Origami(config before edit)
  evaluated on the SAME incumbent kernel's parameters, before and after the edit's forced closure.
- Origami is NOT used for kernel selection or substitution. It only scores a given incumbent configuration and its
  edited variants.

## Deliverables
1. BASELINE FIRST: stock Origami deltas on the existing held-out set (the frozen evaluation sets used by graph-mag-2 /
   codex-struct / graph-reuse, e.g. graph/eval). Report rank correlation and median |log| vs the zero predictor, by family
   and pooled, to see how far stock Origami already gets. Freeze this baseline before any extension.
2. MAPPING: document and implement the mapping from graph nodes/parameters (MacroTile, DepthU, wave/work-group mapping,
   prefetch, GlobalSplitU / Stream-K, StaggerU fields, USO mode, remap/strip, swizzle, dtype, transpose, arch, problem
   M/N/K/batch) to Origami inputs (problem, config, hardware). Record it in graph/origami/mapping.json and list every graph
   parameter Origami does not consume.
3. EXTENSIONS: where Origami lacks a mechanism the graph needs, extend Origami with that term as a MINIMAL, CLEAN change
   on top of the stock code (small commits, upstream style; it is also a handoff candidate for the product team, so keep a
   pt/handoff-origami-* series and handoff note). Candidate mechanisms:
   - StaggerU / USO clamp / remap / channel camping;
   - L2 and MALL/Infinity-Cache reuse as a function of grid traversal order (work-group mapping, stagger, remap, swizzle);
   - split-K / Stream-K partial fixup costs;
   - work stealing.
   Extension constants come from public hardware specs or dedicated microbenchmarks (cache latency/bandwidth per level,
   streaming bandwidth, launch overhead), NOT fitted to the evaluation sets. Record each constant and its source in
   graph/origami/constants.json. Keep stock Origami selectable so baseline and extended results are always comparable.
4. GRAPH INTEGRATION: attach the (extended) Origami delta to performance/substitution edges as their weight; expose
   predict(edit, incumbent config, regime) through the edit algebra and recovery-pattern proposal. Keep the stable,
   visualization-ready JSON schema: additive fields only, documented in graph/schema-v2.md.
5. COUNTER-LEVEL VALIDATION on MI300X and MI355X on the allowed clusters (never the retired mi355x cluster): compare each
   mechanism term's implied quantities (HBM bytes, L2 hit rate, LLC/MALL hit rate, occupancy, busy cycles, MFMA counts)
   with rocprofv3 hardware counters, per (incumbent config, edit, regime). Report per-mechanism agreement, not only
   end-to-end time. rocprof counters are unavailable / rocprofv3 segfaults under WSL on the local gfx1201 machine
   (notes/su0-retune.md, notes/uso-column-mode.md); if counters cannot be collected on a remote host, record the blocker
   with the exact error.
6. EVALUATION (frozen):
   - kernel-disjoint held-out split (hold out whole incumbent kernel configurations), plus leave-one-case-study-out;
   - commit (freeze) predictions and the model commit SHA BEFORE measuring or scoring held-out cases;
   - rank correlation and median |log| vs the ZERO predictor on the same cases, for stock Origami, extended Origami and
     the previous graph model;
   - per-case measurement noise floor from repeat runs (ABBA / interleaved); report the fraction of held-out deltas whose
     SIGN and whose MAGNITUDE are resolved beyond noise, and accuracy on the resolved subset separately.
   SUCCESS: on kernel-disjoint held-out cases, magnitude error beats the zero predictor with a CI excluding zero, sign
   accuracy on noise-resolved deltas clearly above chance, and counter-level agreement per mechanism. Report an honest
   negative if not, naming the mechanism terms that fail.
7. notes/graph-origami.md: baseline, mapping, extensions (and handoff status), constants and sources, counter validation,
   frozen evaluation, failures, and what remains.

## Coordination
- pt-graph-reuse (Claude) adopts this spec as its next phase; its reuse node becomes the Origami-backed reuse/traffic term.
- pt-codex-analytic (Codex), if launched, independently maps and extends Origami and freezes its version before reading
  the Claude work, then cross-checks.
- pt-codex-review-5 reviews the Origami backend, especially for any fitting to evaluation sets, leakage, and whether
  Origami is used for selection (not allowed).


## Scope and roles (2026-12-16 20:25 PST, user)
1. SCOPE: the structural graph edges (constraint, derivation, codegen) are FIXED and treated as given. Origami is used
   ONLY where an edge needs a performance estimate (performance/substitution edges). The question to answer: how close
   does graph structure + Origami estimates get to a usable prediction approach? Report that honestly: baseline stock
   Origami first, then minimal extensions, each compared with the zero predictor on kernel-disjoint held-out cases.
2. ROLES (role flip):
   - Codex (gpt-6.3-astra, max reasoning) does the BULK of the engineering: Origami integration, graph-to-Origami
     adapters, mechanism extensions, evaluation harness, measurements, counter validation.
     - pt-codex-origami: main implementation (spec specs/codex-origami.md).
     - pt-codex-origami-ext: parallel implementation of Origami mechanism extensions and rocprof counter validation
       (spec specs/codex-origami-ext.md), coordinating file ownership with pt-codex-origami.
     - pt-codex-handoff continues the product-team handoff (second deliverable).
     - pt-codex-review-5 is the adversarial reviewer.
   - Claude (claude-opus-5-5[1m], effort max), as pt-graph-reuse in a STEERING role, is NOT the main implementer:
     architecture, choosing which mechanisms to add next, checking direction against the goal, sanity-checking
     predictions-before-measurement and held-out hygiene, and writing short steering notes by APPENDING dated sections to
     the Codex sessions' polymorphic-tensile/sessions/<name>/ORCHESTRATOR.md (never deleting existing text). It commits
     its steering decisions and rationale to notes/claude-steer.md on pt/graph-reuse.


## 2026-12-16 22:06 PST - targets and tracks (user)
- PRIMARY: MI300X (gfx942). pt-codex-demand (item A) runs its prospective held-out panel on MI300X incumbent kernels,
  measured on the allowed MI300X machines; counters only on remote machines.
- PARALLEL gfx1201 TRACK: pt-codex-splitx (item B) owns gfx1201 as well: keep its gfx1201 cross-kernel split panel (local
  timing under gpu-lock, Origami analytical gfx1201 path), AND run the same frozen split-panel design on MI300X incumbent
  UIDs as the primary result. Report gfx942 and gfx1201 separately.
- The phase-4 MI300X counter frame was refused by evidence validation (XCC8 in the serialized mapping vs XCC1 assumed from
  the kernel name), not by Slurm or policy. Use the actual serialized mapping/packet for launch identity.
