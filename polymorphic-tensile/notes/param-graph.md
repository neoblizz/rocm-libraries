# The TensileLite tuning-parameter graph (v1)

Session: `param-graph`. Status: first version, research only — **no benchmarking was done for
this note and no performance claim in it is measured by us.**

Goal: make the TensileLite tuning-parameter space explicit enough to reason about
*analytically* — so that when we add or remove an optimization we can predict which shipped
solutions it affects and what has to be re-tuned, instead of re-running a brute-force search.

Everything below is one of:

- **Fact (code)** — read from the generator source; cited `path:line`.
- **Fact (shipped)** — measured by counting the shipped library-logic YAMLs with
  `tools/logic_param_stats.py`; reproducible.
- **Hypothesis** — our inference. Labelled as such, with what would confirm it.

Paths are relative to the repo root. TensileLite source paths are abbreviated below as
`tensilelite/` = `projects/hipblaslt/tensilelite/tensilelite/`.

---

## 1. Deliverables and how to reproduce

| Artifact | What it is |
|---|---|
| `polymorphic-tensile/graph/param-graph.json` | The graph: 456 nodes, 4023 edges. |
| `polymorphic-tensile/tools/logic_param_stats.py` | Parses the shipped logic YAMLs; per-arch value distributions and pairwise NMI. |
| `polymorphic-tensile/tools/logic_param_cond.py` | Class-conditional analysis: joint distributions, pooled-vs-conditional NMI, default-share. |
| `polymorphic-tensile/tools/param_graph_build.py` | Builds `param-graph.json` from the generator source + the stats + the conditional NMI. |
| `polymorphic-tensile/tools/param_graph_query.py` | Queries the graph (`show`, `touches`, `blast`, `reads`, `impact`, `formula`, `shipped`, `pairs`, `subsystem`, `stats`). |
| `polymorphic-tensile/notes/param-stats-summary.md` | Generated per-arch summary of the shipped distributions. |
| `polymorphic-tensile/notes/param-cond-nmi.md` | Generated pooled-vs-conditional NMI tables for all six archs. |
| `polymorphic-tensile/notes/param-streamk-policy.md` | Generated resolved Stream-K execution policy per arch. |
| `polymorphic-tensile/notes/param-default-share-all-archs.md` | Generated default-share table over all seventeen shipped archs. |
| `polymorphic-tensile/tools/param_graph_formulas.py` | Checks the graph's derivation formulas against the shipped logic. |
| `polymorphic-tensile/notes/param-formulas.md` | Generated formula-verification report. |

```bash
ARCHS="--arch gfx1200 --arch gfx1201 --arch gfx1151 --arch gfx1250 --arch aquavanjaram --arch gfx950"

# 1. distributions over the shipped logic (writes ~3 MB to ~/pt-data/param-graph)
python3 polymorphic-tensile/tools/logic_param_stats.py --jobs 10 \
    --repo-summary polymorphic-tensile/notes/param-stats-summary.md
# 2. class-conditional NMI (~3.5 min; separates interaction from data-type structure)
python3 polymorphic-tensile/tools/logic_param_cond.py nmi $ARCHS \
    --json ~/pt-data/param-graph/pair_nmi_cond.json
# 3. build the graph (picks up both of the above)
python3 polymorphic-tensile/tools/param_graph_build.py
# 4. ask it things
python3 polymorphic-tensile/tools/param_graph_query.py touches StaggerU
python3 polymorphic-tensile/tools/param_graph_query.py blast StaggerU --depth 2
python3 polymorphic-tensile/tools/param_graph_query.py pairs --kind empirical
# "if I force this parameter to this value, how many shipped solutions change?"
python3 polymorphic-tensile/tools/param_graph_query.py impact StaggerU=0
# every generator function that reads a parameter
python3 polymorphic-tensile/tools/param_graph_query.py reads StaggerU
# 5. ad-hoc conditional questions
python3 polymorphic-tensile/tools/logic_param_cond.py default-share $ARCHS
python3 polymorphic-tensile/tools/logic_param_cond.py joint --arch gfx1201 \
    --keys StaggerU,StaggerUStride,StaggerUMapping,WorkGroupMapping
python3 polymorphic-tensile/tools/logic_param_cond.py policy $ARCHS
python3 polymorphic-tensile/tools/param_graph_query.py formula MacroTile0
# 6. check the extracted formulas against real shipped solutions (~3.5 min)
python3 polymorphic-tensile/tools/param_graph_formulas.py \
    --md polymorphic-tensile/notes/param-formulas.md
```

Run over the six archs the spec names: 2380 logic YAMLs, 614 099 solutions, a few minutes on 10 cores.

**Reproducibility.** Every generator is deterministic: re-running any of them, including under
a different `PYTHONHASHSEED`, reproduces its output byte for byte, so a diff in a regenerated
artifact always means a real change. This was not free — the graph builder originally iterated
Python sets whose string-hash order varies per process, which made `param-graph.json` differ
between runs of identical code while the edge *content* was the same. Anything that reaches
the artifact now iterates in sorted order. The code-only fallback (no `~/pt-data`) is also
exercised: it yields 3603 edges, dropping only the empirical layer.

---

## 2. Method

### 2.1 Where parameters come from

**Fact (code).** A TensileLite solution is a flat dict. Three layers define it:

1. **`validParameters`** — `tensilelite/Common/ValidParameters.py:265-1434`. The name →
   allowed-values registry, 206 entries. A value of `-1` is a sentinel meaning "validated
   elsewhere" (`ValidParameters.py:1720`). `validParametersForArch`
   (`ValidParameters.py:1437`) widens `LdsPad*` / `LdsBlockSizePerPad*` for gfx1250 only.
2. **`defaultBenchmarkCommonParameters`** — `tensilelite/Common/GlobalParameters.py:577-779`,
   a list of single-entry dicts folded into `defaultSolution` at
   `GlobalParameters.py:782-785`. 182 parameters have a default this way.
3. **Derived fields** — computed in `tensilelite/SolutionStructs/Solution.py`
   (`assignDerivedParameters` / `assignProblemIndependentDerivedParameters`). 249 further
   names are written as `state["X"]` but are in neither table: `MacroTile0`, `LoopIters`,
   `LdsNumBytes`, `DirectToLdsA`, `_staggerStrideShift`, and so on. They appear in shipped
   logic and are what most knobs actually act through, so the graph carries them as nodes with
   `"kind": "derived"`.

Coverage of the spec's ">= 80% of the validParameters-style table": **206 of 207 tunable nodes
have a definition site** (99.5%); 182 have a default; 161 have at least one kernel-generation
reference; 199 appear in the shipped logic of at least one arch.

Codegen references are recorded at **function** granularity, not just file: 410 parameters
carry at least one reading function (median 4, max 405). File granularity alone is close to
useless for the modules that matter — "DepthU is read in `KernelWriter.py`" narrows nothing,
since that module reads nearly every parameter. `param_graph_query.py reads <param>` prints
them grouped by file; `StaggerU` resolves to exactly four functions
(`_disableRuntimeStaggerU` and `assignDerivedParameters` / `depthUIteration` in `Solution.py`,
`removeGROffsetsVariableSgprsFromPool` in `KernelWriterAssembly.py`), which is a tractable
reading list rather than two large modules.

### 2.2 The shipped logic comes in two formats — and the current one stores only deviations

**Fact (code), and the single most useful thing we learned about the corpus.**

The logic YAMLs under
`projects/hipblaslt/library/src/amd_detail/rocblaslt/src/Tensile/Logic/asm_full/<arch>/` exist
in two shapes:

- **Legacy** — a top-level YAML *sequence*: `doc[4]` is the `ProblemType`, `doc[5]` the
  solution list. Every solution spells out every parameter.
- **Current** — a top-level YAML *mapping* with `ProblemType:`, `DefaultSolution:` and
  `Solutions:` blocks. `LibraryIO._removeDefaultVals`
  (`tensilelite/LibraryIO.py:1318-1321`) deletes from each solution every key whose value
  equals the file's `DefaultSolution`, which is itself a snapshot of `defaultSolution`
  (`LibraryIO.py:1301`). Reading it back refills them —
  `LibraryIO.fillSolutionDefaults`, `LibraryIO.py:550-561`.

The current format now dominates: 847/859 files on gfx942, 755/763 on gfx950, 171/360 on
gfx1250, but only 16/165 on gfx1200 and 16/162 on gfx1201.

Two consequences:

1. **Any analysis that reads the current-format files without refilling defaults is wrong.**
   Our first run counted 12 solutions for gfx950; the correct count is 85 489.
   `logic_param_stats.py` refills, and its output is validated key-for-key against a real
   `PyYAML` parse on one file of each format.
2. **It hands us a free signal.** Because a key survives the write *only* if the tuner moved
   it off the default, the set of keys present in a current-format solution is exactly "what
   this tuning run decided to change". The tool records that separately as `explicit_frac`.
   Legacy-format files spell out everything, so `explicit_frac` is ~1.0 there and is not
   comparable across formats — gfx1200/gfx1201 numbers below should be read with that in mind.

### 2.3 Edge kinds

| kind | source | directed | what it means |
|---|---|---|---|
| `constraint` | `reject(state, …)` sites in `Solution.py` | no | a hard validity rule that mentions both parameters; a solution violating it is discarded |
| `derivation` | `state["X"] = …` referencing `state["Y"]` | yes (Y → X) | X's value is computed from, or forced by, Y |
| `codegen` | both read inside the same function of `KernelWriter*.py` / `Components/` | no | they shape the same emitted code |
| `empirical` | normalized mutual information over an arch's shipped solutions | no | they co-vary in a library that was actually tuned |

Counts: 618 constraint, 869 derivation, 2116 codegen, 420 empirical.

Extraction details that matter for trusting the edges:

- Guards are attributed from the **two innermost enclosing `if` tests**, plus
  **single-assignment local aliases** (`bufferLoad = state["BufferLoad"] and …`,
  `Solution.py:3865`), plus **`state.get("X", default)`** reads.
- **Helper functions that mutate state are resolved, transitively.** Without this, the single
  most important case study loses almost all its edges: `StaggerU` is rarely turned off by an
  inline assignment, it is turned off by `_disableRuntimeStaggerU(state)`
  (`Solution.py:568-572`), which is itself called from `_disableUnsupportedRuntimeStaggerU`
  (`Solution.py:575-592`).

### 2.4 Limitations (read before quoting an edge)

- **Empirical edges are correlational.** A floor of `n >= 500` solutions is applied (without
  it, pairs carried by one small tuning family score NMI = 1.000 — on gfx1151,
  `TileProcessingStrategy` paired with seven different parameters at exactly 1.000 over
  n = 339). Pooling across problem classes is now measured and corrected for — see §2.5 —
  but an empirical edge is still a lead to check against the code edges, never a causal claim.
- **Constraint/derivation edges are static over-approximations.** An edge can name a parameter
  the guard reads but that does not decide the outcome. Every edge carries `path:line`. For
  *derivation* edges there is now an empirical check available: §2.6 replays a field's rule
  against shipped solutions, so for the 38 fields reproduced exactly the dependency is
  confirmed rather than merely inferred from the source.
- **`codegen` edges are weak by construction** and only kept above 6 shared functions;
  `KernelWriter.py` reads nearly everything somewhere.
- The graph models the **compile-time** solution. A significant part of the behaviour —
  `StaggerU` and `WorkGroupMapping` in particular — is decided at **run time** (§5).

### 2.5 Class-conditional NMI: separating interaction from family structure

**Fact (shipped).** The pooled NMI of §2.3 confounds two different things: a genuine
interaction between two knobs, and two knobs that each simply track the data type. The fix is
to measure NMI *within* a problem class and average over classes, weighted by class size.

A **problem class** here is `(DataTypeA, DataTypeB, DestDataType, ComputeDataType,
TransposeA, TransposeB)` read from each logic file's `ProblemType`. It is the grain at which a
tuning campaign is actually run, and it is the same grouping Origami keys its models by
("logic stem"). gfx942 has 140 such classes; gfx1151 has 5.

`tools/logic_param_cond.py` computes this, and `param_graph_build.py` now attaches
`nmi_cond`, `classes` and a `verdict` to every empirical edge. **All 420 empirical edges carry
it.** Across the 935 per-arch evidence items: 640 `survives`, 156 `weakened`, **139
`family-structure`** — so roughly 15% of the pooled empirical signal was an artefact of
pooling, and is now labelled as such.

The correction cuts both ways, which is the useful part:

| pair | arch | pooled | conditional | verdict |
|---|---|---:|---:|---|
| `GlobalReadVectorWidthA` / `GlobalReadVectorWidthB` | gfx1250 | 0.973 | 0.771 | family-structure |
| `StaggerU` / `LocalReadVectorWidth` | gfx1151 | 0.288 | **0.000** | family-structure |
| `StaggerU` / `GlobalSplitU` | gfx1151 | 0.214 | **0.004** | family-structure |
| `WorkGroupMapping` / `LocalReadVectorWidth` | gfx1151 | 0.390 | **0.000** | family-structure |
| `StaggerU` / `WorkGroupMapping` | **gfx942** | 0.106 | **0.264** | survives (strengthens) |
| `StaggerU` / `GlobalSplitU` | **gfx942** | 0.230 | **0.441** | survives (strengthens) |
| `StaggerUStride` / `DepthU` | **gfx942** | 0.243 | **0.528** | survives (strengthens) |
| `GlobalSplitU` / `StaggerUMapping` | **gfx1201** | 0.300 | **0.703** | survives (strengthens) |
| `MIWaveGroup` / `WorkGroup` | gfx1200 | 0.996 | 1.000 | survives |
| `LdsPadA` / `LdsPadB` | gfx1151 | 0.887 | 0.943 | survives |

Pooling *hides* real couplings as well as inventing false ones. `StaggerUStride`/`DepthU`
more than doubles once the data type is held fixed — which is exactly what the code says
should happen, since the stride floor is `DepthU * bpeAB` (`Solution.py:5538`) and `bpeAB` is
constant within a class. A derivation that the code states plainly is invisible in the pooled
statistic and obvious in the conditional one. That is the strongest available evidence that
the conditional figure is the one to trust.

### 2.6 Executable derivations

**Fact (code + shipped).** A derivation edge that only points at a `path:line` tells you
*that* one field depends on another. The graph also records *how*: for every assignment to a
derived field, `param_graph_build.py` keeps the symbolic right-hand side, the assignment
operator, and the guard, with the sites held in source order. 264 fields carry at least one
such site.

`param_graph_query.py formula <field>` prints them. Augmented assignments keep their
operator, which matters: `LoopIters` is set at `Solution.py:8802` and then *divided* at
`:8804` and `:8807`, and storing only right-hand sides would render `LoopIters //=
MatrixInstK` as "LoopIters = MatrixInstK" — simply false.

**A field is rarely one expression, so the rule has to be composed.**
`tools/param_graph_formulas.py` replays a field's sites in source order against real
solutions: a site applies only when its guard evaluates true, and `//=` and friends mutate
the running value. The result is compared with what the generator actually wrote. Over
**26 235 solutions** sampled across the six archs, **71 fields resolved at least once** and
for **38 of them the composed rule reproduces the shipped value on every solution** — 21
computing from other fields, 17 constants, and **13 requiring more than one site**:

| field | composed rule | sites | solutions |
|---|---|---:|---:|
| `MacroTile0` | `SubGroup0 * ThreadTile0` | 1 | 26 186 |
| `MacroTile1` | `SubGroup1 * ThreadTile1` | 1 | 26 186 |
| `LoopUnroll` | `= DepthU // LocalSplitU; //= InnerUnroll` | 2 | 26 093 |
| `NumGlobalWriteVectorsPerThread` | `NumElementsPerThread // GlobalWriteVectorWidth` | 1 | 26 186 |
| `LoopIters` | `= LoopUnroll; //= MatrixInstK if EnableMatrixInstruction; //= NumDotElements * NumWaveSplitK if UseDotInstruction` | 3 | 20 579 |
| `NumThreads` | `SubGroup0 * SubGroup1 * LocalSplitU * NumWaveSplitK` | 1 | 20 641 |
| `UnrollMajorLDSA` / `B` | four guarded sites keyed on `TransposeLDS` and `UseDotInstruction` | 4 | 6 636 |

**Correction to an earlier figure in this note.** A previous revision reported "57 of 180
formulas verified". That number was inflated: the checker evaluated each site's expression
*without* evaluating its guard, so it scored sites that do not apply. `NonTemporalA =
state['NonTemporal']` is guarded by `NonTemporal != -1` (`Solution.py:3732`), and shipped
solutions have `NonTemporal == -1`, so the site never fires — yet it was counted as a
disagreement. Evaluating guards and composing sites gives fewer claims and far higher
precision: 38 of 71 resolved fields (54%) against the old 57 of 180 (32%), and the fields that
drop out are now honestly reported as *unresolved* rather than scored. `LoopUnroll` is the
clearest illustration: its single-site form matched only because `InnerUnroll` is 1 by
default; the composed two-site rule is the actual rule.

The 33 fields that match only partially are reported with a counter-example each. A partial
result does not mean a wrong rule — it means something outside the recorded sites also sets
the field (a helper, a site in another module, or control flow this replay does not model).
Listing them is what stops the graph being read as computing fields it cannot. Full table:
`notes/param-formulas.md`.

**Why the other 193 fields never resolve — the ceiling is the data, not the extraction.**
Counting every (field, solution) attempt over a sample, the failures break down as:

| reason | share | fixable? |
|---|---:|---|
| the field is absent from the shipped solution | 46% | no — 106 of 264 fields are never serialized |
| guard references something outside the solution | 17% | no — `isaInfoMap`, `asmCaps`, `archCaps`, `isa` |
| guard evaluates but raises | 16% | no — it reads another non-serialized field |
| expression raises | 6% | mostly no — `DataType` methods (§ below) |
| no site applies | 7% | n/a — the field is set outside the recorded sites |

Two structural blockers, both verified rather than assumed. First, **the shipped logic records
the selected solution, not the generator's full intermediate state**: 106 of the 264 derived
fields never appear in a logic YAML at all, so nothing can be checked against them. Second,
the rules that survive often call into objects the YAML flattens — 20 recorded rules call
`.numBytes()` and another 28 call `DataType` predicates such as `.isHalf()` / `.is8bitFloat()`,
which cannot run because the YAML stores the data type as an integer, not a `DataType` object.
Architecture capability tables (`isaInfoMap`, `asmCaps`) are outside a solution dict by
construction for the same reason.

Inlining single-assignment locals (`bufferLoad = state["BufferLoad"] and ...`,
`Solution.py:3865`) into the recorded rules was worth doing — it cut "guard not evaluable" by
16% and raised resolved attempts by 22%, taking resolved fields from 64 to 71 — but it does
not move either structural blocker. Going further would mean reimplementing the generator's
`DataType` and capability tables, which is a far larger undertaking than the graph warrants.

Two further limits: a *constant* rule agreeing only says the sampled corpus never took a
branch setting the field otherwise; and the sample excludes logic files above 12 MB, since a
real YAML parse of the largest shipped files costs minutes for no extra coverage.

---

## 3. Parameter inventory by subsystem

207 tunable parameters. "shipped: distinct values per arch" counts how many distinct values
that parameter actually takes across the arch's shipped solutions; `1` means the library pins
it, `-` means it never appears. Column order: gfx1200 / gfx1201 / gfx1151 / gfx1250 /
aquavanjaram(gfx942) / gfx950.

A distinct count of `1` is the single most actionable number in this table: it says the
parameter is *not* a degree of freedom in that shipped library, so a change to it moves
every solution or none. Its complement is the default-share view
(`logic_param_cond.py default-share`, §5.3a): a parameter with several distinct values can
still be ~100% default, which means it was forked somewhere and almost never moved.

<!-- generated: see §1 reproduce steps -->

### tile (9)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `MacroTile` | `None` | 361 values | Common/ValidParameters.py:883 | -/-/-/-/-/- |
| `MatrixInstruction` | `[]` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:909 | 2/2/2/6/11/13 |
| `MaxOccupancy` | `64` | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, | Common/ValidParameters.py:874 | 2/2/5/2/4/3 |
| `Sparse` | `None` | 0, 1, 2 | Common/ValidParameters.py:1222 | -/-/-/-/1/1 |
| `ThreadTile` | `[4, 4]` | 5625 values | Common/ValidParameters.py:882 | 6/6/18/2/76/3 |
| `WaveSplitK` | `False` | False, True | Common/ValidParameters.py:1238 | 1/1/2/1/1/2 |
| `WavefrontSize` | `-1` | -1, 32, 64 | Common/ValidParameters.py:884 | 1/1/2/1/1/1 |
| `WorkGroup` | `[16, 16, 1]` | 1854 values | Common/ValidParameters.py:878 | 11/13/21/17/26/27 |
| `WorkGroupReduction` | `False` | False | Common/ValidParameters.py:1220 | 1/1/1/1/1/1 |

### depthu (3)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `AssertSummationElementMultiple` | `1` | 1, 2, 4, 8, 16, 32, 64, 128, 256 | Common/ValidParameters.py:664 | 7/7/6/4/9/5 |
| `DepthU` | `-1` | 1024 values | Common/ValidParameters.py:1112 | 7/8/9/9/9/10 |
| `InnerUnroll` | `1` | 1, 2, 4, 8, 16, 32, 64 | Common/ValidParameters.py:1181 | 5/4/3/1/1/2 |

### global-read (25)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `BufferLoad` | `True` | False, True | Common/ValidParameters.py:547 | 1/1/1/1/1/1 |
| `DirectToLds` | `0` | 0, 1, 2, 3 | Common/ValidParameters.py:576 | 1/1/1/1/2/4 |
| `DirectToLdsMetadata` | `1` | 0, 1 | Common/ValidParameters.py:580 | 2/2/2/1/2/2 |
| `DirectToVgprA` | `False` | False, True | Common/ValidParameters.py:554 | 2/2/1/1/2/1 |
| `DirectToVgprB` | `False` | False, True | Common/ValidParameters.py:555 | 2/2/1/1/2/1 |
| `DirectToVgprMXSA` | `False` | False, True | Common/ValidParameters.py:556 | 1/1/1/1/1/1 |
| `DirectToVgprMXSB` | `False` | False, True | Common/ValidParameters.py:557 | 1/1/1/1/1/1 |
| `DirectToVgprSparseMetadata` | `False` | False, True | Common/ValidParameters.py:558 | 1/1/1/1/1/1 |
| `GlobalReadPerMfma` | `1.0` | 3199 values | Common/ValidParameters.py:507 | 1/1/4/1/13/1 |
| `GlobalReadVectorWidthA` | `-1` | -2, -1, 1, 2, 3, 4, 6, 8, 16, 32 | Common/ValidParameters.py:1032 | 5/5/6/6/5/6 |
| `GlobalReadVectorWidthB` | `-1` | -2, -1, 1, 2, 3, 4, 6, 8, 16, 32 | Common/ValidParameters.py:1033 | 5/5/6/6/5/6 |
| `MinGRIncPerMfma` | `-1` | -1, 1, 2, 3, 4, 5, 6, 7, 8, 9 | Common/ValidParameters.py:528 | 2/2/2/1/2/4 |
| `NumLoadsCoalescedA` | `1` | 66 values | Common/ValidParameters.py:1099 | 5/7/6/3/21/13 |
| `NumLoadsCoalescedB` | `1` | 66 values | Common/ValidParameters.py:1100 | 5/7/4/3/20/11 |
| `ScheduleGROverBarrier` | `-1` | -1, 0, 1 | Common/ValidParameters.py:1282 | 2/2/2/1/3/3 |
| `ScheduleGlobalRead` | `1` | 0, 1 | Common/ValidParameters.py:492 | 1/1/1/1/1/1 |
| `SwapGlobalReadOrder` | `0` | 0, 1 | Common/ValidParameters.py:306 | 1/1/1/1/1/2 |
| `UnrollLoopSwapGlobalReadOrder` | `0` | 0, 1 | Common/ValidParameters.py:300 | 2/2/1/1/2/2 |
| `Use64bShadowLimit` | `True` | True, False | Common/ValidParameters.py:641 | 1/1/1/1/1/2 |
| `Use64bShadowLimitMX` | `False` | True, False | Common/ValidParameters.py:643 | 1/1/1/1/1/1 |
| `UseInstOffsetForGRO` | `0` | -1, 0, 1 | Common/ValidParameters.py:635 | 1/1/1/1/2/1 |
| `UseSgprForGRO` | `-1` | -1, 0, 1 | Common/ValidParameters.py:639 | 1/2/2/2/3/3 |
| `WaveSeparateGlobalReadA` | `0` | 0, 1, 2 | Common/ValidParameters.py:296 | 1/1/3/1/3/3 |
| `WaveSeparateGlobalReadB` | `0` | 0, 1, 2 | Common/ValidParameters.py:297 | 2/2/2/2/3/3 |
| `WaveSeparateGlobalReadMetadata` | `0` | None |  | 1/1/1/1/1/1 |

### lds (27)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `1LDSBuffer` | `0` | -1, 0, 1 | Common/ValidParameters.py:390 | 2/2/2/1/2/2 |
| `ClusterLocalRead` | `1` | 0, 1 | Common/ValidParameters.py:354 | 2/2/2/2/2/2 |
| `ConvertAfterDS` | `False` | False, True | Common/ValidParameters.py:1224 | 1/1/1/1/2/1 |
| `DtlPlusLdsBuf` | `-1` | -1, 0, 1 | Common/ValidParameters.py:364 | 2/2/2/1/3/3 |
| `LDSSegmentBRotate` | `0` | 0, 1 | Common/ValidParameters.py:421 | -/-/1/2/1/1 |
| `LDSSegmentInterleave` | `0` | -1, 0, 1 | Common/ValidParameters.py:412 | 1/1/1/2/1/1 |
| `LDSTrInst` | `False` | False, True | Common/ValidParameters.py:1233 | 1/1/1/2/2/2 |
| `LDSTrStoreShuffle` | `0` | 0, 1, 2 | Common/ValidParameters.py:1084 | -/-/-/1/1/1 |
| `LdsBlockSizePerPadA` | `-1` | -1, 0, 16, 32, 64, 96, 128, 192, 256, 320, 384, 448, 512, 576, 640, 70 | Common/ValidParameters.py:1126 | 8/11/13/8/59/45 |
| `LdsBlockSizePerPadB` | `-1` | -1, 0, 16, 32, 64, 96, 128, 192, 256, 320, 384, 448, 512, 576, 640, 70 | Common/ValidParameters.py:1128 | 9/11/10/8/55/45 |
| `LdsBlockSizePerPadMXSA` | `-1` | -1, 0, 64, 128, 256, 512, 1024, 2048 | Common/ValidParameters.py:1127 | 2/2/1/2/2/2 |
| `LdsBlockSizePerPadMXSB` | `-1` | -1, 0, 64, 128, 256, 512, 1024, 2048 | Common/ValidParameters.py:1129 | 2/2/1/2/2/2 |
| `LdsBlockSizePerPadMetadata` | `-1` | -1, 0, 64, 128, 256, 512, 1024, 2048 | Common/ValidParameters.py:1130 | 2/2/1/1/3/2 |
| `LdsPadA` | `-1` | -1, 0, 1, 2, 3, 4, 8, 16, 32, 48, 64 | Common/ValidParameters.py:1117 | 7/7/5/10/8/12 |
| `LdsPadB` | `-1` | -1, 0, 1, 2, 3, 4, 8, 16, 32, 48, 64 | Common/ValidParameters.py:1119 | 7/7/5/10/9/12 |
| `LdsPadMXSA` | `-1` | -1, 0, 1, 2, 3, 4, 8, 16, 32, 48, 64 | Common/ValidParameters.py:1118 | 2/2/1/2/2/2 |
| `LdsPadMXSB` | `-1` | -1, 0, 1, 2, 3, 4, 8, 16, 32, 48, 64 | Common/ValidParameters.py:1120 | 2/2/1/2/2/2 |
| `LdsPadMetadata` | `-1` | -1, 0, 1, 2, 3, 4, 8 | Common/ValidParameters.py:1121 | 2/2/2/2/2/2 |
| `LocalReadVectorWidth` | `-1` | -1, 1, 2, 4, 8, 16, 32 | Common/ValidParameters.py:1043 | 4/4/3/6/6/6 |
| `LocalReadVectorWidthA` | `-1` | -1, 1, 2, 4, 8, 16, 32 | Common/ValidParameters.py:1044 | 2/4/4/6/6/7 |
| `LocalReadVectorWidthB` | `-1` | -1, 1, 2, 4, 8, 16, 32 | Common/ValidParameters.py:1045 | 2/4/4/6/6/7 |
| `LocalWritePerMfma` | `-1` | 3200 values | Common/ValidParameters.py:521 | 1/1/4/1/18/1 |
| `MaxLDS` | `-1` | -1, 65536, 163840, 327680 | Common/ValidParameters.py:877 | 2/2/2/2/2/3 |
| `ScheduleLocalWrite` | `1` | 0, 1 | Common/ValidParameters.py:495 | 1/1/1/1/1/1 |
| `TDMPlusLdsBuf` | `0` | -1, 0, 1 | Common/ValidParameters.py:378 | 1/1/1/2/1/1 |
| `TransposeLDS` | `-1` | -1, 1, 0, 2 | Common/ValidParameters.py:1138 | 4/4/3/4/4/4 |
| `TransposeLDSMetadata` | `-1` | -1, 1, 0 | Common/ValidParameters.py:1139 | 2/2/2/2/2/2 |

### prefetch (16)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `ExpandPointerSwap` | `True` | False, True | Common/ValidParameters.py:487 | 2/2/2/2/2/2 |
| `HalfPLR` | `0` | 0, 1, 2, 3 | Common/ValidParameters.py:1426 | 1/1/1/4/1/1 |
| `OptNoLoadLoop` | `1` | 0, 1, 2 | Common/ValidParameters.py:546 | 2/2/2/2/3/2 |
| `PostLoopStoreInNll` | `True` | False, True | Common/ValidParameters.py:1276 | -/1/-/2/2/2 |
| `PrefetchGL2` | `0` | 0, 1, 2 | Common/ValidParameters.py:337 | 1/1/1/3/1/1 |
| `PrefetchGL2Inc64Bit` | `False` | False, True | Common/ValidParameters.py:342 | -/-/-/1/1/1 |
| `PrefetchGL2SAddr` | `False` | False, True | Common/ValidParameters.py:350 | -/-/-/2/1/1 |
| `PrefetchGlobalRead` | `1` | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 | Common/ValidParameters.py:319 | 3/3/3/2/3/5 |
| `PrefetchGlobalReadA` | `None` | -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 | Common/ValidParameters.py:322 | -/-/-/-/-/- |
| `PrefetchGlobalReadB` | `None` | -1, 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 | Common/ValidParameters.py:323 | -/-/-/-/-/- |
| `PrefetchLocalRead` | `1` | 129 values | Common/ValidParameters.py:325 | 3/3/4/2/5/3 |
| `PreloadKernArgs` | `True` | False, True | Common/ValidParameters.py:1185 | 2/2/1/2/2/2 |
| `SuppressNoLoadLoop` | `False` | False, True | Common/ValidParameters.py:459 | 1/1/1/2/1/1 |
| `SwInstructionPrefetch` | `1` | -1, 0, 1, 2, False, True | Common/ValidParameters.py:483 | 1/2/2/3/1/2 |
| `TailloopInNll` | `False` | False, True | Common/ValidParameters.py:1272 | 1/1/1/1/2/2 |
| `UsePLRPack` | `0` | 0, 1 | Common/ValidParameters.py:1287 | 1/1/1/1/1/2 |

### tdm (9)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `MXLoadInst` | `'Auto'` | Auto, TDM, BufferLoad, GlobalLoad | Common/ValidParameters.py:1407 | 2/2/2/2/2/2 |
| `MXScaleFormat` | `'Auto'` | Auto, NoSwizzle, HostPreSwizzle, InMemorySwizzle, HostPreSwizzle128x4 | Common/ValidParameters.py:1396 | 2/2/2/2/2/4 |
| `MXScaleVgprInterleaveExtraVgpr` | `False` | False, True | Common/ValidParameters.py:430 | -/-/-/-/-/1 |
| `TDMFuse` | `None` | 0, 1, 2, 3 | Common/ValidParameters.py:1378 | -/-/-/4/-/- |
| `TDMInst` | `0` | 0, 1, 2, 3 | Common/ValidParameters.py:1293 | 1/1/1/2/1/1 |
| `TDMIterateMode` | `0` | -1, 0, 1, 2, 3 | Common/ValidParameters.py:1433 | 1/1/1/4/1/1 |
| `TDMLoadWaveSync` | `False` | False, True | Common/ValidParameters.py:1306 | 1/1/1/1/1/1 |
| `TDMSplit` | `False` | False, True | Common/ValidParameters.py:1301 | 1/1/1/1/1/1 |
| `TDMStoreInst` | `False` | False, True | Common/ValidParameters.py:1313 | -/-/-/1/-/1 |

### gsu (6)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `AdaptiveGemmGSUA` | `0` | 0, 1 | Common/ValidParameters.py:1256 | 1/1/1/1/1/1 |
| `GlobalSplitU` | `1` | 1026 values | Common/ValidParameters.py:449 | 5/5/4/3/124/5 |
| `GlobalSplitUAlgorithm` | `'MultipleBuffer'` | SingleBuffer, MultipleBuffer, MultipleBufferSingleKernel, AtomicDest | Common/ValidParameters.py:456 | 1/1/1/2/2/2 |
| `GlobalSplitUCoalesced` | `False` | False, True | Common/ValidParameters.py:786 | 1/1/1/1/2/1 |
| `GlobalSplitUWorkGroupMappingRoundRobin` | `False` | False, True | Common/ValidParameters.py:792 | 1/1/1/2/2/1 |
| `MbskPrefetchMethod` | `-1` | -1, 0, 1 | Common/ValidParameters.py:1243 | 2/2/2/3/3/2 |

### streamk (11)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `DebugPersistentKernelLoopForever` | `False` | False, True | Common/ValidParameters.py:1021 | 1/1/1/1/1/1 |
| `DebugStreamK` | `0` | 0, 1, 2, 3 | Common/ValidParameters.py:1017 | 1/1/1/1/1/1 |
| `StreamK` | `None` | 0, 3, 4, 5 | Common/ValidParameters.py:982 | 1/1/1/1/2/3 |
| `StreamKAtomic` | `0` | 0, 1 | Common/ValidParameters.py:989 | 1/1/1/1/1/1 |
| `StreamKFixupTreeReduction` | `0` | 0, 1 | Common/ValidParameters.py:1008 | 1/1/1/1/1/2 |
| `StreamKForceDPOnly` | `None` | 0, 1 | Common/ValidParameters.py:985 | 1/1/-/1/2/1 |
| `StreamKWorkStealing` | `None` | 0, 1 | Common/ValidParameters.py:998 | 1/1/-/1/1/1 |
| `StreamKXCCMapping` | `None` | 0, 2, 3, 4, 5, 6, 7, 8 | Common/ValidParameters.py:1004 | 1/1/1/1/4/6 |
| `TileProcessingStrategy` | `'None'` | None, DataParallel, StreamK | Common/ValidParameters.py:979 | -/-/2/2/2/3 |
| `WorkAssignment` | `'StaticGrid'` | StaticGrid, DynamicWorkQueue, Hybrid | Common/ValidParameters.py:980 | -/-/1/1/1/2 |
| `WorkQueueStealing` | `0` | 0, 1 | Common/ValidParameters.py:997 | -/-/1/1/1/1 |

### persistent (2)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `PrefetchAcrossPersistent` | `0` | 0, 1 | Common/ValidParameters.py:435 | 1/1/1/2/1/1 |
| `ReuseAcrossPersistent` | `0` | 0, 1, 2 | Common/ValidParameters.py:444 | 1/1/1/1/1/1 |

### workgroup-mapping (9)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `ClusterAIDMapping` | `-1` | -2, -1 | Common/ValidParameters.py:1420 | -/-/1/1/1/1 |
| `ClusterDim` | `[1, 1]` | [1, 1], [1, 2], [1, 3], [1, 4], [1, 5], [1, 6], [1, 7], [1, 8], [1, 9] | Common/ValidParameters.py:1412 | 1/1/1/13/1/1 |
| `MagicDivAlg` | `2` | 0, 1, 2 | Common/ValidParameters.py:796 | 1/1/1/1/1/1 |
| `PersistentXCCMapping` | `0` | 0, 2, 3, 4, 5, 6, 7, 8 | Common/ValidParameters.py:1003 | -/-/1/1/3/7 |
| `SFCWGM` | `[[1, 1], [1, 1]]` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:? | -/-/-/-/-/- |
| `SpaceFillingAlgo` | `[]` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:? | 1/1/1/1/1/1 |
| `WorkGroupMapping` | `8` | 2049 values | Common/ValidParameters.py:821 | 2/4/9/10/55/23 |
| `WorkGroupMappingXCC` | `1` | -1, 1, 2, 4, 8, 16, 32 | Common/ValidParameters.py:826 | 1/1/1/6/7/7 |
| `WorkGroupMappingXCCGroup` | `-1` | 1025 values | Common/ValidParameters.py:838 | 2/2/1/1/27/3 |

### staggeru (3)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `StaggerU` | `32` | 0, 2, 4, 8, 16, 32, 64 | Common/ValidParameters.py:763 | 3/3/6/6/7/5 |
| `StaggerUMapping` | `0` | 0, 1, 2, 3, 4 | Common/ValidParameters.py:782 | 2/2/2/1/3/2 |
| `StaggerUStride` | `256` | -1, 0, 16, 32, 64, 128, 256, 512, 1024, 2048 | Common/ValidParameters.py:774 | 6/7/6/7/9/8 |

### store (19)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `ActivationAlt` | `False` | False, True | Common/ValidParameters.py:1218 | 1/1/1/1/1/1 |
| `ActivationFuncCall` | `True` | False, True | Common/ValidParameters.py:1215 | 2/2/2/2/2/2 |
| `ActivationFused` | `True` | True | Common/ValidParameters.py:1212 | 1/1/1/1/1/1 |
| `AdaptiveGemm` | `0` | 0, 1 | Common/ValidParameters.py:1253 | 1/1/1/2/2/2 |
| `AdaptiveGemmNTAB` | `0` | 0, 1 | Common/ValidParameters.py:1260 | 1/1/1/1/1/1 |
| `BufferStore` | `True` | False, True | Common/ValidParameters.py:548 | 1/1/1/1/1/1 |
| `CompactLoopStore` | `False` | False, True | Common/ValidParameters.py:551 | 1/1/1/2/1/1 |
| `GroupLoadStore` | `False` | False, True | Common/ValidParameters.py:966 | 1/1/1/1/2/1 |
| `InterleaveAlpha` | `0` | 0, 1, 2 | Common/ValidParameters.py:540 | 1/1/1/1/1/1 |
| `NumElementsPerBatchStore` | `0` | 257 values | Common/ValidParameters.py:956 | 2/2/4/3/27/8 |
| `SourceSwap` | `False` | False, True | Common/ValidParameters.py:926 | 2/2/2/2/2/2 |
| `StoreCachelineAlign` | `True` | False, True | Common/ValidParameters.py:592 | -/-/-/1/-/1 |
| `StorePriorityOpt` | `False` | False, True | Common/ValidParameters.py:952 | 1/1/2/2/2/2 |
| `StoreRemapVectorWidth` | `0` | -1, 0, 1, 2, 4, 8 | Common/ValidParameters.py:924 | 1/1/1/1/3/3 |
| `StoreSyncOpt` | `0` | 256 values | Common/ValidParameters.py:962 | 1/1/3/1/6/3 |
| `StoreVectorWidth` | `-1` | -1, 1, 2, 3, 4, 6, 8 | Common/ValidParameters.py:1092 | 5/5/4/5/5/5 |
| `VectorStore` | `-1` | -1, 0, 1 | Common/ValidParameters.py:1088 | 1/1/1/1/1/1 |
| `VectorWidthA` | `-1` | -1, 1, 2, 3, 4, 6, 8 | Common/ValidParameters.py:1057 | 5/5/4/5/6/6 |
| `VectorWidthB` | `-1` | -1, 1, 2, 3, 4, 6, 8 | Common/ValidParameters.py:1058 | 5/5/4/5/6/6 |

### cache-hints (33)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `NonTemporal` | `-1` | -1, 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1154 | 1/1/1/1/2/1 |
| `NonTemporalA` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1148 | 1/1/1/1/7/8 |
| `NonTemporalB` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1150 | 1/1/1/1/8/8 |
| `NonTemporalC` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1147 | 1/1/1/1/8/8 |
| `NonTemporalD` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1146 | 1/1/2/1/8/8 |
| `NonTemporalE` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1144 | 1/1/1/1/1/1 |
| `NonTemporalGate` | `-1` | -1, 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1145 | 1/1/1/1/1/1 |
| `NonTemporalMXSA` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1149 | 1/1/1/1/1/1 |
| `NonTemporalMXSB` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1151 | 1/1/1/1/1/1 |
| `NonTemporalMetadata` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1153 | 1/1/1/1/1/1 |
| `NonTemporalWS` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1152 | 1/1/1/1/1/1 |
| `NonVolatile` | `-1` | -1, 0, 1 | Common/ValidParameters.py:1168 | 1/1/1/2/1/1 |
| `NonVolatileA` | `0` | 0, 1 | Common/ValidParameters.py:1173 | 1/1/1/2/1/1 |
| `NonVolatileB` | `0` | 0, 1 | Common/ValidParameters.py:1175 | 1/1/1/2/1/1 |
| `NonVolatileC` | `0` | 0, 1 | Common/ValidParameters.py:1172 | 1/1/1/2/1/1 |
| `NonVolatileD` | `0` | 0, 1 | Common/ValidParameters.py:1171 | 1/1/1/2/1/1 |
| `NonVolatileE` | `0` | 0, 1 | Common/ValidParameters.py:1169 | 1/1/1/2/1/1 |
| `NonVolatileGate` | `0` | 0, 1 | Common/ValidParameters.py:1170 | 1/1/1/1/1/1 |
| `NonVolatileMXSA` | `0` | 0, 1 | Common/ValidParameters.py:1174 | 1/1/1/2/1/1 |
| `NonVolatileMXSB` | `0` | 0, 1 | Common/ValidParameters.py:1176 | 1/1/1/2/1/1 |
| `NonVolatileMetadata` | `0` | 0, 1 | Common/ValidParameters.py:1178 | 1/1/1/2/1/1 |
| `NonVolatileWS` | `0` | 0, 1 | Common/ValidParameters.py:1177 | 1/1/1/2/1/1 |
| `TemporalHint` | `-1` | -1, 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1156 | 1/1/1/1/1/1 |
| `TemporalHintA` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1161 | 1/1/1/3/1/1 |
| `TemporalHintB` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1163 | 1/1/1/3/1/1 |
| `TemporalHintC` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1160 | 1/1/1/2/1/1 |
| `TemporalHintD` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1159 | 1/1/1/4/1/1 |
| `TemporalHintE` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1157 | 1/1/1/1/1/1 |
| `TemporalHintGate` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1158 | 1/1/1/1/1/1 |
| `TemporalHintMXSA` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1162 | 1/1/1/3/1/1 |
| `TemporalHintMXSB` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1164 | 1/1/1/3/1/1 |
| `TemporalHintMetadata` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1166 | 1/1/1/1/1/1 |
| `TemporalHintWS` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:1165 | 1/1/1/1/1/1 |

### scheduling (8)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `DebugDisableInstrMask` | `0` | 0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19,  | Common/ValidParameters.py:1025 | -/-/-/1/-/1 |
| `ExtraLatencyForLR` | `0` | 0, 2, 4, 6, 8, 10, 12, 14, 16, -80, -70, -60, -50, -40, -30, -20, -10 | Common/ValidParameters.py:1263 | 1/1/1/1/2/1 |
| `ExtraMiLatencyLeft` | `-1` | -1, 0, 1, 2, 3, 4, 6, 8 | Common/ValidParameters.py:1267 | 1/1/1/1/2/2 |
| `MIArchVgpr` | `False` | False, True | Common/ValidParameters.py:969 | 2/2/2/2/2/2 |
| `ScheduleIterAlg` | `3` | 0, 1, 2, 3, 4 | Common/ValidParameters.py:499 | 3/3/3/3/1/2 |
| `StinkyTofuParameters` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:1317 | -/-/-/-/-/- |
| `StinkyTofuRegisterAllocation` | `0` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:1336 | -/-/-/1/1/1 |
| `UseCustomMainLoopSchedule` | `-1` | -1, 0, 1 | Common/ValidParameters.py:? | 2/2/2/1/2/3 |

### assertions (18)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `AssertAIGreaterThanEqual` | `-1` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:741 | 1/1/1/1/1/1 |
| `AssertAILessThanEqual` | `-1` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:742 | 1/1/1/1/1/1 |
| `AssertAlphaValue` | `None` | 1 | Common/ValidParameters.py:717 | -/-/-/-/-/- |
| `AssertAnySizeLessThan` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:737 | -/-/-/-/-/1 |
| `AssertFree0ElementMultiple` | `1` | 1, 2, 4, 8, 16, 32, 64, 128, 256 | Common/ValidParameters.py:682 | 1/1/1/5/5/4 |
| `AssertFree1ElementMultiple` | `1` | 1, 2, 4, 8, 16, 32, 64, 128, 256 | Common/ValidParameters.py:690 | 1/1/1/5/5/2 |
| `AssertMXScalesPreSwizzled` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:733 | -/-/-/-/-/1 |
| `AssertSizeEqual` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:695 | 5/5/-/-/-/6 |
| `AssertSizeGreaterThan` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:700 | -/3/5/-/-/4 |
| `AssertSizeLessThan` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:704 | -/2/5/-/-/7 |
| `AssertStrideAEqual` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:710 | 1/1/-/-/-/1 |
| `AssertStrideAMultiple` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:721 | -/-/-/-/-/1 |
| `AssertStrideBEqual` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:711 | 1/1/-/-/-/1 |
| `AssertStrideBMultiple` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:722 | -/-/-/-/-/1 |
| `AssertStrideCEqual` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:712 | 1/1/-/-/-/1 |
| `AssertStrideDEqual` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:713 | 1/1/-/-/-/1 |
| `AssertTensorBytesLessThan` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:729 | -/-/-/-/-/1 |
| `NoReject` | `False` | False, True | Common/ValidParameters.py:1210 | 1/1/1/1/2/1 |

### isa-arch (9)

| parameter | default | allowed values | defined at | shipped: distinct values per arch (1200/1201/1151/1250/942/950) |
|---|---|---|---|---|
| `A2APeerGroups` | `0` | 0, 1, 2, 3, 4, 5, 6, 7 | Common/ValidParameters.py:597 | -/-/-/1/-/3 |
| `A2ASubRounds` | `1` | 1, 2, 4 | Common/ValidParameters.py:594 | -/-/-/1/1/3 |
| `CustomKernel` | `None` | unconstrained (sentinel -1: validated elsewhere) | Common/ValidParameters.py:1207 | -/-/-/-/-/- |
| `ForceDisableShadowInit` | `False` | False, True | Common/ValidParameters.py:1226 | 1/1/2/2/2/1 |
| `ISA` | `None` | (0, 0, 0) | Common/ValidParameters.py:1192 | -/-/-/-/-/- |
| `InitCIterWmma` | `-1` | -1, 0, 1 | Common/ValidParameters.py:1231 | 2/2/2/2/2/2 |
| `KernelLanguage` | `'Assembly'` | Assembly | Common/ValidParameters.py:1190 | 1/1/1/1/1/1 |
| `UseDualFMAC` | `False` | False, True | Common/ValidParameters.py:930 | 2/2/1/1/1/1 |
| `UseSubtileImpl` | `False` | False, True | Common/ValidParameters.py:584 | 1/1/1/1/1/2 |


---

## 4. Key hard constraints

**Fact (code).** 618 constraint edges; the ones that structure the space:

| Rule | Where | Effect |
|---|---|---|
| `BufferLoad=0` forces `StaggerU=0` | `Solution.py:3866-3872` | StaggerU exists only on the buffer-load path |
| `StaggerUStride` is raised to at least `DepthU * bpeAB` | `Solution.py:5538-5548` | the stride is not free; `DepthU` sets its floor |
| `StaggerU=0` forces `StaggerUMapping=0`, `StaggerUStride=0` | `Solution.py:5534-5536` | the three collapse to one node when off |
| more than one summation index forces `StaggerU=0` | `Solution.py:4293-4297` | |
| TDM + PrefetchAcrossPersistent + `StaggerU!=0` is rejected | `Solution.py:4482-4483` | |
| `PrefetchGlobalRead>=2` requires `BufferLoad` | `Solution.py:3874` | |
| `DirectToVgprA/B` require `BufferLoad` | `Solution.py:3876-3882` | |
| `PrefetchGL2` forces StaggerU off | `Solution.py:8898-8902` | gfx1250 GL2 prefetch and stagger are exclusive |
| cluster (`ClusterDim != [1,1]`) forces StaggerU off | `Solution.py:580-583` | stagger breaks cross-WG multicast |
| `ReuseAcrossPersistent` forces StaggerU off | `Solution.py:585-592` | the comment records a **measured wrong-answer** bug on gfx1250, not a perf choice |
| `1LDSBuffer=1` with PGR2 under TDM is rejected | `ValidParameters.py:365-378` | |
| `TDMFuse` 1-3 need `TDMInst=3`, >1 wave, no `UseSubtileImpl` | `ValidParameters.py:1357-1372` | |

A full, always-current list is `param_graph_query.py touches <param> --kind constraint`.

---

## 5. StaggerU — case study 1

### 5.1 What it is

**Fact (code).** `ValidParameters.py:743-782` defines the triple:

- `StaggerU` ∈ {0, 2, 4, 8, 16, 32, 64}, default **32** (`GlobalParameters.py:644`) — the
  number of distinct starting offsets in the summation (K) dimension.
- `StaggerUStride` ∈ {-1, 0, 16 … 2048}, default **256** (`GlobalParameters.py:645`) — bytes
  per "click"; internally raised to a multiple of `DepthU * bpeAB` (`Solution.py:5538`).
- `StaggerUMapping` ∈ {0..4}, default **0** (`GlobalParameters.py:646`) — which workgroup
  coordinate picks a tile's offset (0 = wg0, 1 = wg1, 2 = wg2, 3 = wgSerial, 4 = debug).

The purpose, per the source comment (`ValidParameters.py:752-761`): for `TLU=0` matrices with
a large power-of-2 K, every row of a tile starts an exact power of 2 apart, which lands them
in the same DRAM/TLB channels. Staggering the K start spreads the traffic. The same comment
states outright: *"StaggerU and WorkGroupMapping interact and should be tuned together."*

### 5.2 The premise, checked

The spec's premise is that StaggerU makes numerics run-to-run / shape dependent, and that
removing it buys determinism. **Partially confirmed, with an important correction.**

**Fact (code).** `ValidParameters.py:747-749`: *"The tile assignment C are same as with
StaggerOffset=0; the difference is the order that the summation elements are added."* So
StaggerU changes **floating-point summation order**, which changes the result bit-for-bit. It
does *not* change which workgroup computes which tile.

**Correction to the premise.** StaggerU is not purely a compile-time property, so "remove it
from the RDNA libraries" is not only a logic-YAML edit:

- The kernel can take its stagger from a **runtime** field. `InternalSupportParams`
  `SupportCustomStaggerU` (`GlobalParameters.py:538`) declares that, and
  `KernelWriterAssembly.py:1625` allocates the stagger SGPRs when
  `kernel["StaggerU"] > 0 or kernel["InternalSupportParams"]["SupportCustomStaggerU"]`.
  **Fact (shipped):** `SupportCustomStaggerU: true` is the modal setting on gfx1200, gfx1201,
  gfx1151, gfx942 and gfx950; on gfx1250 the modal value is `false`.
- The host picks the value in `ContractionSolution::calculateAutoStaggerU`
  (`projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:1610-1720`). On the persistent
  + Stream-K-grid path with `workGroupMapping == 0` and `workGroupMappingXCC == -1`, it does
  **not** use the tuned value at all — it calls `origami::select_staggerU` (§7) and caches the
  answer. Otherwise it uses `sizeMapping.staggerU` from the logic file.
- `TENSILE_FIXED_STAGGERU*` environment overrides are applied after that
  (`ContractionSolution.cpp:1687-1693`).

**Fact (code).** A determinism mode already exists upstream.
`problem.getParams().uniformSummationOrder()` forces all three stagger fields to 0
(`ContractionSolution.cpp:1700-1710`), deliberately placed after the env overrides so they
cannot reintroduce a stagger, and after the cache write so concurrent callers who did not ask
for determinism still see the real prediction. There is a sizeable gtest suite for it
(`projects/hipblaslt/clients/tests/src/row_uniformity_gtest.cpp`).

**Hypothesis.** Because the deterministic path already exists and already forces StaggerU to
0, the real question for case study 1 is not "can we remove StaggerU" but **"what does the
RDNA library lose when `uniformSummationOrder` is on, and can re-tuning recover it"**. That
reframes the work from a code change to a measurement-plus-retune problem, and it means an
A/B can be run today with an existing flag rather than a modified generator.
*Confirm by:* running the RDNA perf set with and without `uniformSummationOrder` on the
gfx1201 workstation (not done — this session does no benchmarking).

### 5.3 How much StaggerU is actually in the shipped libraries

**Fact (shipped).** Share of solutions by `StaggerU` value:

| arch | solutions | `0` | `32` | `16` | `8` | other | entropy (bits) |
|---|---:|---:|---:|---:|---:|---|---:|
| gfx1200 | 85 950 | 84 (0.1%) | **85 855 (99.9%)** | – | – | `4`×11 | 0.013 |
| gfx1201 | 13 578 | 92 (0.7%) | **13 475 (99.2%)** | – | – | `4`×11 | 0.068 |
| gfx1151 | 3 457 | 629 (18%) | **2 426 (70%)** | 66 | 294 | `2`,`4` | 1.297 |
| gfx1250 | 46 596 | **46 464 (99.7%)** | 107 | 8 | 4 | `2`,`64` | 0.031 |
| gfx942 | 378 676 | **188 199 (50%)** | 2 787 | 168 438 (44%) | 12 510 | `2`,`4` | 1.346 |
| gfx950 | 85 447 | **75 677 (89%)** | 1 287 | 3 360 | 5 111 | `4` | 0.675 |

This is the key empirical result for case study 1, and it is a sharp split:

- **The RDNA discrete libraries have essentially not been retuned for StaggerU=0.** gfx1200
  and gfx1201 sit at the generator default (`StaggerU=32`, `StaggerUStride=256`) for >99% of
  solutions. That is the signature of a parameter that was never swept, not one that was
  swept and won.
- **gfx1250 and gfx950 already are near-zero.** gfx950 at 89% zero is consistent with upstream
  PR ROCm/rocm-libraries#17802, which converted 3109 gfx950 Equality solutions from `SUx` to
  `SU0` and retuned 184 sizes to hold parity. gfx1250 is zero by construction:
  `origami::select_staggerU` returns `{0,0,0}` for gfx1250 unconditionally
  (`shared/origami/src/origami/origami.cpp`, in `select_staggerU`).
- **gfx942 is the genuinely mixed library** (50/44 split between 0 and 16).

**Hypothesis (the central one for case study 1).** On gfx1200/gfx1201 the measured cost of
forcing `StaggerU=0` will be *small for most shapes and concentrated in a minority*, because
the tuner never established that 32 beat 0 for those shapes — it simply never asked (§5.3a
settles that it never asked). The shapes at risk are the ones the source comment names:
`TLU=0` operands with large power-of-2 K.
*Confirm by:* an A/B restricted to that shape class, which is a far smaller measurement
budget than a retune. This is exactly the kind of prediction the graph is meant to produce,
and §5.2 shows it can be run today with `uniformSummationOrder` and no generator change.

**Fact (shipped), supporting.** `StaggerUMapping` is *not* at its default on RDNA — gfx1200 is
87% mapping 0 / 13% mapping 1, gfx1201 61%/39%, gfx1151 59%/41%. So the mapping *was* tuned
even where the magnitude was not, which makes the "never swept" reading specific to `StaggerU`
itself rather than to the whole subsystem.

### 5.3a The "never swept" inference, settled

The §5.3 reading was an inference from a marginal distribution. Three further checks turn it
into a direct result.

**Fact (code).** The in-tree tuning template
(`tensilelite/Utilities/tensile_generator/tuning_template.yaml:261-263`) forks
`StaggerU: [0, 4]`, `StaggerUStride: [256]`, `StaggerUMapping: [0]`, and
`WorkGroupMapping: [1, 4]` (`:267`). **`32` is not in the `StaggerU` fork list and `8` is not
in the `WorkGroupMapping` fork list** — yet those are precisely the shipped gfx1200/gfx1201
values, and precisely the `defaultSolution` values (`GlobalParameters.py:644`, `:657`). The
template also sets `WorkGroupMappingXCCGroup: [20]`, an XCC concept that only exists on CDNA,
so this template targets gfx942 and not RDNA. The RDNA campaign's own config is not in-tree.

**Fact (shipped).** Joint distribution of the four parameters on gfx1201 — 13 928 solutions,
only **19 distinct combinations**:

| StaggerU | StaggerUStride | StaggerUMapping | WorkGroupMapping | solutions | share |
|---|---|---|---|---:|---:|
| `32` | `256` | `0` | `8` | 7 724 | 55.5% |
| `32` | `256` | `1` | `8` | 5 173 | 37.1% |
| `32` | `256` | `0` | `1` | 329 | 2.4% |
| `32` | `512` | `0` | `8` | 144 | 1.0% |
| … 15 further combinations | | | | | 4.0% |

**92.6% of the library is the exact default triple `(32, 256, 8)`, with only
`StaggerUMapping` varying.** (About 2% of rows show the keys as unset: handwritten/custom
kernels that carry no stagger fields.)

**Fact (shipped).** Share of solutions sitting *exactly* on the generator default, which
discriminates "never forked" from "forked and the default won"
(`logic_param_cond.py default-share`):

| parameter | default | gfx1200 | gfx1201 | gfx1151 | gfx1250 | gfx942 | gfx950 |
|---|---|---:|---:|---:|---:|---:|---:|
| `StaggerU` | `32` | **99.9%** | **99.2%** | 70.2% | 0.2% | 0.7% | 1.5% |
| `StaggerUStride` | `256` | **99.5%** | **98.5%** | 86.8% | 0.5% | 14.2% | 18.0% |
| `WorkGroupMapping` | `8` | **99.6%** | **95.9%** | 64.6% | 0.2% | 13.7% | 2.6% |
| `StaggerUMapping` | `0` | 87.2% | 60.7% | 41.3% | 100.0% | 19.8% | 29.7% |
| `PrefetchGlobalRead` | `1` | 51.2% | 52.1% | 22.1% | 1.0% | 0.5% | 3.4% |
| `1LDSBuffer` | `0` | 62.8% | 70.4% | 83.5% | 100.0% | 24.6% | 41.5% |
| — *parameters the RDNA campaign clearly did sweep* — | | | | | | | |
| `DepthU` | `-1` | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `GlobalReadVectorWidthA` | `-1` | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% |
| `LdsPadA` | `-1` | 0.1% | 0.5% | 0.0% | 0.0% | 0.0% | 0.1% |
| `LdsBlockSizePerPadA` | `-1` | 0.1% | 0.5% | 0.0% | 0.0% | 0.0% | 0.1% |
| `WorkGroup` | `[16, 16, 1]` | 0.1% | 0.7% | 0.2% | 0.0% | 21.5% | 11.9% |
| `MatrixInstruction` | `[]` | 0.4% | 2.4% | 17.3% | 0.1% | 0.0% | 0.0% |

**This is the result, and it is stronger than the §5.3 inference.** The gfx1200/gfx1201
libraries are *not* lightly tuned — `DepthU`, both global-read vector widths, the LDS pad and
block-pad family, `WorkGroup` and `MatrixInstruction` are off the default in 99.5–100% of
solutions, so those axes were swept hard. The stagger and workgroup-mapping group is the
specific exception, at 96–99.9% default. And the contrast with the gfx942 / gfx950 / gfx1250
libraries is categorical: `StaggerU` is off-default in 98.5–99.8% of *their* solutions
(gfx1250 99.8%, gfx942 99.3%, gfx950 98.5%), with `StaggerUStride` and `WorkGroupMapping`
also largely moved (82–99.8%, the loosest being `StaggerUStride` on gfx942 at 85.8%).

§5.3c widens this to all seventeen shipped architectures, which both strengthens the
conclusion and corrects the grouping used in this paragraph: `StaggerU` and
`WorkGroupMapping` turn out to have *different* histories, so treating them as one
"exception group" is wrong even though both sit at default here.

**Fact (shipped), the one qualification.** gfx1151 sits between the two regimes (70.2% /
86.8% / 64.6%), so "RDNA" is not uniform — the discrete RDNA4 parts gfx1200/gfx1201 are the
untouched ones, while the gfx1151 APU library did move.

So the premise can now be stated without hedging: **on gfx1200 and gfx1201 nothing ever
compared `StaggerU=32` against `StaggerU=0`.** The shipped value is an inherited default, not
a measured winner. That makes the expected cost of forcing it to zero low, and — more
usefully — it makes the measurement needed to find out small, because only `StaggerUMapping`
co-varies with it and the rest of the solution is already tuned around a constant stagger.

### 5.3c The same test across all seventeen shipped architectures

§5.3a used the six architectures the spec names. Those six are a *minimum*, and the tree
ships eleven more (navi31/32/33, gfx1103, gfx1150, gfx1152, gfx1153, gfx1170, gfx1171, plus
aldebaran = gfx90a and arcturus = gfx908). Running the same default-share test over all of
them is the strongest available check on the §5.3a inference, because it can falsify it:
if gfx1200/gfx1201 were simply an under-tuned pair, their neighbours would look different.

**Fact (shipped),** share of solutions sitting exactly on the generator default:

| parameter | arcturus | aldebaran | gfx942 | gfx950 | navi31 | navi32 | navi33 | gfx1103 | gfx1150 | gfx1151 | gfx1152 | gfx1153 | gfx1170 | gfx1171 | gfx1200 | gfx1201 | gfx1250 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `StaggerU` (32) | 39.7 | 13.7 | **0.7** | **1.5** | 97.9 | 93.6 | 98.0 | 98.0 | 75.4 | 70.2 | 98.0 | 98.1 | 99.3 | **100.0** | 99.9 | 99.2 | **0.2** |
| `WorkGroupMapping` (8) | 98.3 | 99.3 | **13.7** | **2.6** | 91.5 | 93.0 | 97.4 | 97.4 | 58.0 | 64.6 | 97.4 | 97.5 | 99.0 | 99.9 | 99.6 | 95.9 | **0.2** |
| `DepthU` (-1) | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 | 0.0 |

**The §5.3a inference survives, and is stronger than stated.** `StaggerU` sits at the
generator default in 70–100% of solutions on *every one of the twelve RDNA libraries* —
gfx1171 at exactly 100.0% — while `DepthU` is off-default in 100% of solutions everywhere.
"Nothing ever compared StaggerU=32 against 0" is therefore not a property of two
under-tuned libraries; it is how RDNA has been tuned for four generations.

**But the grouping in §5.3a was wrong, and the wider data shows why.** `StaggerU` and
`WorkGroupMapping` do not share a history:

- **`StaggerU` sweeping is a CDNA-lineage practice from the beginning.** arcturus (gfx908)
  is already down to 39.7% default and aldebaran (gfx90a) to 13.7%, long before gfx942.
  RDNA never adopted it.
- **`WorkGroupMapping` sweeping is recent.** Old CDNA leaves it at default as thoroughly as
  RDNA does (arcturus 98.3%, aldebaran 99.3%); only gfx942 (13.7%), gfx950 (2.6%) and
  gfx1250 (0.2%) moved it.

So the axis is not "RDNA versus CDNA" as §5.3a implied. For `StaggerU` it is lineage —
CDNA always swept it, RDNA never did. For `WorkGroupMapping` it is vintage — only the three
newest libraries sweep it, regardless of family. **gfx1250 is the single RDNA-family library
that adopted the CDNA practice on both**, which is worth knowing for the gfx1260 goal: the
relevant precedent for a new RDNA part's tuning campaign is gfx1250, not gfx1200/gfx1201.

Reproduce with:

```bash
python3 polymorphic-tensile/tools/logic_param_cond.py default-share \
    --arch arcturus --arch aldebaran --arch aquavanjaram --arch gfx950 \
    --arch navi31 --arch navi32 --arch navi33 --arch gfx1103 --arch gfx1150 \
    --arch gfx1151 --arch gfx1152 --arch gfx1153 --arch gfx1170 --arch gfx1171 \
    --arch gfx1200 --arch gfx1201 --arch gfx1250 \
    --keys StaggerU,WorkGroupMapping,DepthU
```

### 5.3b Impact of forcing StaggerU=0, in solutions

**Fact (shipped),** from `param_graph_query.py impact StaggerU=0`. The graph answers "what
does StaggerU touch" in *parameters*; this is the same question answered in *solutions*,
which is the number that decides whether a change is a logic edit or a tuning campaign.

| arch | solutions carrying the key | already at 0 | would change | share |
|---|---:|---:|---:|---:|
| gfx1200 | 85 950 | 84 | **85 866** | 99.9% |
| gfx1201 | 13 578 | 92 | **13 486** | 99.3% |
| gfx1151 | 3 457 | 629 | 2 828 | 81.8% |
| gfx942 | 378 676 | 188 199 | 190 477 | 50.3% |
| gfx950 | 85 447 | 75 677 | 9 770 | 11.4% |
| gfx1250 | 46 596 | 46 464 | 132 | 0.3% |
| **total** | **613 704** | 311 145 | **302 559** | 49.3% |

**Read this carefully: "would change value" is not "would regress."** It counts solutions
whose recorded `StaggerU` differs from 0, i.e. the size of the mechanical edit. It is an
upper bound on the work, not an estimate of the risk. §5.3a is what separates the two: on
gfx1200/gfx1201 essentially all of those 99 000 solutions sit at the never-swept default, so
the edit is mechanical and the measurement burden falls only on the shapes where a stagger
could plausibly have been earning its keep (`TLU=0`, large power-of-2 K). On gfx942, by
contrast, half the library is *already* at 0 and the other half was genuinely tuned to 16,
so a forced zero there is a real tuning question rather than a default sweep.

The asymmetry is the useful product of this table: the same change is a ~99% rewrite of the
RDNA4 discrete logic, a coin-flip on gfx942, and a rounding error on gfx1250 (0.3%) which is
already zero by construction.

### 5.4 StaggerU's neighbourhood

**Fact (code), from `param_graph_query.py touches StaggerU`:**

Forced off by (derivation, incoming): `BufferLoad`, `KernelLanguage` (`Solution.py:3872`),
`ClusterDim` (`:583`), `ReuseAcrossPersistent` (`:592`), `PrefetchAcrossPersistent` + `TDMInst`
(`:579`), `PrefetchGL2` (`:8902`), `TailloopInNll` and MX-on-persistent (`:4800`),
`ProblemType` (multi-summation, `:4297`; FusedA2A, `:3212`).

Forces (derivation, outgoing): `StaggerUMapping`, `StaggerUStride` (`Solution.py:5535-5536`).

Codegen: `KernelWriterAssembly.py` only (the stagger SGPRs and wrap logic,
`KernelWriterAssembly.py:1625`, `:1711`, `:8489-8508`), gated on `self.states.staggerUCode`
(`KernelWriter.py:619`, `:3506`, `:3563`, `:3804`).

**Fact (shipped), empirical couplings of `StaggerU`.** Pooled NMI alongside the
class-conditional figure (§2.5). The conditional column is the one to read:

| partner | arch | pooled | conditional | reading |
|---|---|---:|---:|---|
| `StaggerUStride` | gfx1151 | 0.370 | **0.521** | real; the stride floor is `DepthU * bpeAB` (`Solution.py:5538`) and `bpeAB` is fixed within a class |
| `GlobalSplitU` | gfx942 | 0.230 | **0.441** | real and *understated* by pooling; both reshape the K traversal |
| `WorkGroupMapping` | gfx1151 | 0.494 | **0.410** | survives conditioning; on gfx942 it *strengthens*, 0.106 → **0.264** |
| `LocalReadVectorWidth` | gfx1151 | 0.288 | **0.000** | **artefact** — entirely data-type structure |
| `GlobalSplitU` | gfx1151 | 0.214 | **0.004** | **artefact** on this arch (contrast gfx942 above) |
| `DepthU` | gfx942 | 0.053 | 0.057 | weak but real |
| `GlobalReadVectorWidthA` | gfx942 | 0.062 | 0.045 | weak |

Two corrections to what the pooled numbers suggested. `LocalReadVectorWidth` and, on gfx1151,
`GlobalSplitU` are **not** coupled to `StaggerU` at all — their apparent association was
entirely the data type. And the `StaggerU`/`WorkGroupMapping` coupling that the source comment
at `ValidParameters.py:759-761` predicts is confirmed more strongly than the pooled statistic
showed: it survives conditioning on gfx1151 and more than doubles on gfx942, the library with
140 problem classes and 378 676 solutions behind the estimate.

**Also surfaced by conditioning, on the case-study-1 target arch:** `GlobalSplitU` /
`StaggerUMapping` on gfx1201 goes 0.300 pooled → **0.703** conditional, the strongest
stagger-subsystem coupling on that arch and one the pooled view largely hid. Since
`StaggerUMapping` is the one stagger field gfx1201 actually tunes (§5.3a), any retune that
moves `StaggerU` should expect `GlobalSplitU` to move with it.

**Blast radius.** `param_graph_query.py blast StaggerU --depth 2` gives the set of parameters
a StaggerU change can reach over hard edges. Use it to scope a retune.

---

## 6. Stream-K and work stealing — case study 2

### 6.1 The parameter set

**Fact (code).** Stream-K is mid-migration from a single integer to a pair of selectors:

- Legacy: `StreamK` ∈ {0, 3, 4, 5} (`ValidParameters.py:982`), plus `StreamKForceDPOnly`
  (`:985`) described in the source as a "legacy regeneration alias".
- Current: `TileProcessingStrategy` ∈ {`None`, `DataParallel`, `StreamK`} and
  `WorkAssignment` ∈ {`StaticGrid`, `DynamicWorkQueue`, `Hybrid`}
  (`ValidParameters.py:979-980`). The source states "Legacy input aliases are removed before
  solution derivation" (`:981`).
- Support knobs: `StreamKAtomic` (`:989`), `StreamKXCCMapping` / `PersistentXCCMapping`
  (`:1003-1004`), `StreamKFixupTreeReduction` (`:1008`), `DebugStreamK` (`:1017`).

**Work stealing specifically** is `WorkQueueStealing` (`ValidParameters.py:997`), with
`StreamKWorkStealing` (`:998`) as its sibling name. The source documents it precisely:
*"Codegen-time toggle for single-hop next-neighbor work stealing in the dynamic-queue StreamK
fetch (SK4 / SK5-dynamic). Queue count = `archCaps['NumXCD']` (8 on gfx942/gfx950). When a
workgroup's home queue empties, it makes one atomic attempt on its next-neighbor per-XCD
queue. Valid only for StreamK with DynamicWorkQueue or Hybrid."*

So **work stealing is not a separate feature to add — it already exists in the generator.**
Implementation: `tensilelite/Components/StreamK.py`, `Components/WorkAssignment.py`,
`Components/TileProcessingStrategy.py`, `Components/PersistentLoop.py`.

### 6.2 What ships today

**You must resolve both spellings or you will get this wrong.** A shipped solution states its
execution policy either with the canonical `(TileProcessingStrategy, WorkAssignment)` pair or
with the legacy `StreamK` integer, and the two are the *same* information:
`normalize_execution_policy_with_defaults` (`tensilelite/ExecutionPolicy.py:172-176`) maps
`{StaticGrid: 3, DynamicWorkQueue: 4, Hybrid: 5}`, with `0` meaning
`TileProcessingStrategy=None`. Counting only the canonical keys says gfx950 ships 10% `Hybrid`;
resolving both says 85%. `logic_param_cond.py policy` does the resolution.

**Fact (shipped), resolved execution policy:**

| arch | None/StaticGrid | StreamK/StaticGrid | **StreamK/Hybrid** | unrecorded |
|---|---:|---:|---:|---:|
| gfx1200 | 99.18% | – | – | 0.82% |
| gfx1201 | 95.92% | – | – | 4.08% |
| gfx1151 | 69.54% | 6.99% | – | 23.47% |
| gfx1250 | 1.14% | **98.86%** | – | 0.01% |
| gfx942 | 77.95% | **21.99%** | – | 0.06% |
| gfx950 | 0.52% | 14.37% | **85.06%** | 0.05% |

(gfx950 also has 2 solutions at `DataParallel/StaticGrid`. "Unrecorded" means the solution
spells neither selector — handwritten kernels, and new-format files whose `DefaultSolution`
block does not list the key, so the §2.2 refill cannot reach it.)

Four things follow, and the first two are sharper than the canonical-key view suggested:

1. **`WorkQueueStealing` is `0` in every shipped solution that records it** (gfx1151,
   gfx1250, gfx942, gfx950; gfx1200 and gfx1201 do not carry the key at all). The feature is
   implemented in the generator and enabled in no shipped library. For case study 2 that makes
   the task "turn on and tune an existing codegen path", not "implement work stealing".
2. **On gfx950 the precondition is already met for 85% of the library, and stealing is still
   off everywhere.** `WorkQueueStealing` is valid only for Stream-K with `DynamicWorkQueue` or
   `Hybrid` (`ValidParameters.py:990-997`); gfx950 ships `Hybrid` for 72 716 solutions. So
   gfx950 — not gfx942 — is where the feature can be evaluated today by flipping one codegen
   flag on an existing, already-tuned solution set. That is a far cheaper experiment than the
   case-study-2 target implies, and it would establish whether stealing pays at all before
   anyone pays for the gfx942 migration.
3. **gfx942 ships no dynamic or hybrid assignment at all** — 21.99% Stream-K, every one of it
   `StaticGrid`. Work stealing is therefore not merely disabled on gfx942, it is
   *inapplicable to every shipped gfx942 solution*. Enabling it there requires first moving
   solutions to `DynamicWorkQueue`/`Hybrid`, which is a much larger change than the stealing
   toggle, and which the graph says drags `PrefetchAcrossPersistent` (`Solution.py:3383`),
   the spatial-cluster rule (`:734`) and the TDM/PAP rule (`:4480`) with it.
4. **gfx1250 is almost entirely Stream-K/StaticGrid (98.86%)** while gfx1200/gfx1201 ship
   essentially none. So "RDNA has no Stream-K" is true only of RDNA4 discrete; the newest
   part is the opposite. For the gfx1260 product goal that matters: the relevant precedent is
   gfx1250, not gfx1200/gfx1201.

**Hypothesis, revised.** My earlier reading — that gfx950's Hybrid solutions are a template to
port to gfx942 — survives but is no longer the cheapest path. The cheaper experiment is to
toggle `WorkQueueStealing` on the gfx950 Hybrid set and measure, since the queue count is
`archCaps['NumXCD']` = 8 on both parts and the finding transfers.
*Confirm by:* a CPU-only assembly A/B first (the toggle is codegen-time, so
`projects/hipblaslt/harness/ab.md` tier 1 applies directly and will enumerate exactly which
kernels change), then GPU only on those. Needs an MI355X node.

**Hypothesis.** gfx950's `Hybrid` majority is the template for gfx942: the per-XCD queue count
is `archCaps['NumXCD']` = 8 on both, so the codegen precondition is already met on gfx942.
*Confirm by:* diffing the gfx950 `Hybrid` solutions' other parameters against the gfx942
`StreamK=3` ones — a pure CPU analysis, well within this project's budget.

### 6.2a Impact of enabling work stealing, in solutions

**Fact (shipped),** from `param_graph_query.py impact WorkQueueStealing=1`, **and a
worked example of why a raw impact count can mislead.**

The tool reports that the flag is recorded on 75 227 solutions and that 100% of them are at
`0`, so "every one would change". Taken literally that is wrong in the way that matters: the
flag is only *valid* for Stream-K with `DynamicWorkQueue` or `Hybrid`
(`ValidParameters.py:990-997`), and is inert on a `StaticGrid` solution. The command prints
the node's caveat above the table for exactly this reason.

The addressable set is the Hybrid/Dynamic share of the **resolved** policy (§6.2), not the
recorded set:

| arch | solutions recording the flag | actually addressable (StreamK + Hybrid/Dynamic) |
|---|---:|---:|
| gfx950 | 13 493 | **72 716** (85.06% of the library) |
| gfx942 | 15 207 | **0** — ships no dynamic or hybrid assignment at all |
| gfx1250 | 46 188 | 0 — Stream-K, but `StaticGrid` |
| gfx1151 | 339 | 0 — `StaticGrid` |

Note that gfx950's addressable set (72 716) is *larger* than the number of solutions that
record the flag (13 493), because most of its Hybrid solutions spell their policy with the
legacy `StreamK=5` integer and so inherit the flag's default rather than recording it. A
reader who trusted the recorded column alone would conclude the opposite of the truth about
which architecture this feature can be tested on.

### 6.3 Prior RDNA Stream-K evidence (upstream)

**Fact (upstream docs).** The branch `vmijovic/streamk-rdna-findings` carries
`docs/campaign-archive/`, a gfx1100 campaign archive (~159 000 configurations measured). Read
with `git fetch upstream vmijovic/streamk-rdna-findings && git show FETCH_HEAD:<path>`. The
load-bearing lessons for us:

- `origami-catalog/FINAL_CATALOG_REPORT.md`: a **58-kernel distilled catalog reaches parity
  with the shipped 298-solution selector** — a 5× smaller catalog. Strong support for the
  thesis that the shipped libraries are heavily over-provisioned and that analytical selection
  can replace much of the search.
- `BRANCH_MATRIX.md`: **tuning and catalog distillation are substitutes** — tuning buys +2.74%
  on a broad catalog and ~nothing on a distilled one.
- `STREAMK_CAMPAIGN.md`: 54 000 runs over 8 Stream-K grid modes; the shipped predictor is
  vindicated **on geomean** — but the same data gives 96.95% by per-shape geomean and 102.17%
  by wall-clock, so the conclusion is metric-dependent.
- **Measurement discipline, and the part to internalise:** the campaign's noise floor is ~1
  point, **differences under ~1.5 points are not real**, and the bootstrap CIs understate the
  uncertainty because they resample shapes and cannot see run-to-run variation. Separately,
  the benchmark iteration scheme changes the answer by 5 points (99.95% tiered vs 94.86%
  amortised for the same artifact), because a larger library pays more one-time
  initialisation and a tiered harness charges it to the shortest-measured arm. **A tiered
  protocol systematically favours small catalogs** — which is exactly the direction our own
  thesis wants to be true, so we must not use a tiered protocol to argue it.

---

## 7. Origami as the analytical base

**Fact (code).** `shared/origami` is an analytical GEMM solution-selection library already in
this repo and already wired into hipBLASLt. It is the natural base for our model.

### 7.1 What it models

A candidate is an origami `config_t` (`shared/origami/include/origami/types.hpp`) plus an
optional backend blob `tensile_params_t` in the same header. Together they carry **about 60
fields**, and they are much closer to TensileLite's solution than `config_t` alone suggests:

- `config_t`: `mt{m,n,k}`, `mi{m,n,k}`, `occupancy`, `workgroup_mapping`,
  `cache_hints_{a,b,d}`, `stream_k`, `reduction_strategy`, `grid_selection`, `grvw_a/b`,
  `gwvw_d`, `vector_width_a/b`, `cluster_dim`, `subtile`, `hand_optimized_main_loop`,
  workspace sizes.
- `tensile_params_t` (41 further fields): `depth_u`, `global_split_u`, `global_accumulation`,
  `local_split_u`, `direct_to_vgpr_a/b`, `direct_to_lds_a/b`, `num_loads_coalesced_a/b`,
  `wave_num`, `wavefront_size`, `wave_group_m/n`, `prefetch_global_read`,
  `prefetch_local_read`, `prefetch_gl2`, `buffer_load`, `buffer_store`, `one_lds_buffer`,
  `source_swap`, `unroll_major_lds_a/b`, `lds_transpose_read_a/b`, `tdm_inst`, `tdm_fuse`,
  `half_plr`, `multicast`, `adaptive_gemm`, `temporal_hint_a/b/d`, `workgroup_mapping_xcc`,
  `workgroup_mapping_xcc_group`, `global_split_u_coalesced`,
  `global_split_u_wgm_round_robin`, `swizzle_a/b`, `math_clocks_unrolled_loop`,
  `stream_k_per_tile_extra_iters`.

So Origami already reaches into the GSU, prefetch, LDS-mode, TDM and cache-hint subsystems —
not just tile shape. Mapping it onto our subsystems:

| our subsystem | tunables | represented in origami | gap |
|---|---:|---|---|
| tile | 9 | `mt`, `mi`, `occupancy`, `wave_num`, `wave_group_m/n`, `wavefront_size`, `local_split_u` | `ThreadTile` detail, `Sparse`, `WaveSplitK` |
| depthu | 3 | `depth_u` | `InnerUnroll`, `AssertSummationElementMultiple` |
| gsu | 6 | `global_split_u`, `global_accumulation`, coalesced / round-robin | `MbskPrefetchMethod`, `AdaptiveGemmGSUA` |
| global-read | 25 | `grvw_a/b`, `direct_to_vgpr_a/b`, `direct_to_lds_a/b`, `num_loads_coalesced_a/b`, `buffer_load` | `WaveSeparateGlobalRead*`, `UseSgprForGRO`, `SwapGlobalReadOrder`, GR scheduling |
| prefetch | 16 | `prefetch_global_read`, `prefetch_local_read`, `prefetch_gl2`, `half_plr` | `OptNoLoadLoop`, `SuppressNoLoadLoop`, `ExpandPointerSwap`, `SwInstructionPrefetch`, `TailloopInNll` |
| lds | 27 | `one_lds_buffer`, `unroll_major_lds_a/b`, `lds_transpose_read_a/b` | **all `LdsPad*` and `LdsBlockSizePerPad*`**, `LocalReadVectorWidth*`, `LocalWritePerMfma`, `ClusterLocalRead`, `LDSSegment*` |
| workgroup-mapping | 9 | `workgroup_mapping`, `workgroup_mapping_xcc(_group)`, `cluster_dim` | `SpaceFillingAlgo`, `SFCWGM`, `MagicDivAlg` |
| streamk | 11 | `stream_k`, `grid_selection`, `reduction_strategy`, `stream_k_per_tile_extra_iters` | `WorkAssignment`, **`WorkQueueStealing`**, `StreamKAtomic`, `StreamKFixupTreeReduction` |
| cache-hints | 33 | `cache_hints_{a,b,d}`, `temporal_hint_{a,b,d}` | the per-tensor `NonTemporal*` / `NonVolatile*` fan-out |
| store | 18 | `gwvw_d`, `vector_width_a/b`, `source_swap`, `adaptive_gemm` | `StoreRemapVectorWidth`, store scheduling, activation/bias |
| scheduling | 8 | `math_clocks_unrolled_loop` | **`ScheduleIterAlg`, `UseCustomMainLoopSchedule`, `ExtraLatencyForLR`, `ExtraMiLatencyLeft`** |
| tdm | 9 | `tdm_inst`, `tdm_fuse`, `multicast` | `TDMSplit`, `TDMStoreInst`, `TDMIterateMode`, `MXScaleFormat`, `MXLoadInst` |
| staggeru | 3 | **none in `config_t`** — handled by a separate entry point, `select_staggerU` | — |
| persistent | 2 | none | `PrefetchAcrossPersistent`, `ReuseAcrossPersistent` |
| assertions | 18 | none | the whole `Assert*` family |

**The honest summary.** Origami covers the parameters that dominate a roofline — tile shape,
depth, occupancy, GSU, prefetch depth, the coarse LDS mode, cache hints. What it does not
represent is (a) the **LDS layout detail** (`LdsPad*`, `LdsBlockSizePerPad*` — 27 tunables,
and among the most-varied in the shipped libraries), (b) the **instruction-scheduling**
knobs, (c) the **`Assert*` predicates**, which are not performance knobs but *applicability*
predicates that decide whether a solution may run at all, and (d) **`StaggerU`**, which sits
outside `config_t` in its own entry point.

**Fact (shipped), supporting (a).** Distinct values / entropy in bits per arch, columns
gfx1200 / gfx1201 / gfx1151 / gfx1250 / gfx942 / gfx950:

| parameter | 1200 | 1201 | 1151 | 1250 | 942 | 950 |
|---|---|---|---|---|---|---|
| `LdsBlockSizePerPadA` | 8 / 2.36 | 11 / 2.16 | 13 / 2.35 | 8 / 2.31 | **59 / 3.22** | **45 / 3.12** |
| `LdsBlockSizePerPadB` | 9 / 2.25 | 11 / 2.02 | 10 / 2.32 | 8 / 2.07 | **55 / 3.04** | **45 / 3.09** |
| `LdsPadA` | 7 / 2.24 | 7 / 2.02 | 5 / 1.70 | 10 / 1.89 | 8 / 2.53 | 12 / 2.16 |
| `LdsPadB` | 7 / 2.17 | 7 / 1.79 | 5 / 1.68 | 10 / 1.80 | 9 / 2.50 | 12 / 2.12 |
| `DepthU` (modelled, for scale) | 7 / 1.80 | 8 / 2.02 | 9 / 1.84 | 9 / 2.00 | 9 / 2.47 | 10 / 2.51 |
| `ScheduleIterAlg` | 3 / 1.04 | 3 / 0.96 | 3 / 1.09 | 3 / 0.01 | 1 / 0.00 | 2 / 0.01 |

On gfx942 and gfx950 the LDS block-pad parameters carry *more* entropy than `DepthU`, which
Origami does model. They are the largest unmodelled source of variation in the two libraries
Origami calls "optimized". By contrast `ScheduleIterAlg` is nearly pinned on gfx942/gfx950/
gfx1250 and only varies on RDNA, so its absence from the model costs little where it matters.

That shapes our contribution. The graph's job is not to replace Origami's model but to supply
what a ranking model structurally cannot: **the validity rules** (§4) that say whether a
proposed configuration is even realisable, and **a per-arch map of which unmodelled
parameters actually vary** (§3's distinct-value column), which bounds how much a purely
analytical ranking can be expected to achieve on that arch.

### 7.2 Where it already decides things

**Fact (code).** Origami is not only a ranker; hipBLASLt calls it for individual parameters:

- `origami::select_staggerU` (`shared/origami/include/origami/origami.hpp:106`,
  implemented at `shared/origami/src/origami/origami.cpp:618`) returns
  `staggerU_t{staggerUMapping, staggerU, staggerUStrideShift}`. Its documented approach:
  bound the stagger by K (`numMT_K`), estimate the L2 tile shape from WGM and XCD count,
  choose the mapping direction with an A-vs-B **contention model** (row-major WGM makes
  consecutive workgroups share A, so their temporal overlap amplifies A contention as a
  squared term), validate the resulting L2 working set, and optionally override for MALL
  benefit. Early exits: batch != 1, `numMT_K > 64`, split-K, and **gfx1250 unconditionally**.
- `ContractionSolution::calculateAutoStaggerU` (`ContractionSolution.cpp:1610`) calls it on
  the persistent + skgrid path; `calculateAutoWGM` (`:1465`) is the WGM equivalent.
- `rank_configs` / `select_config` rank whole candidate lists; `compute_gemm_intermediates`
  (`shared/origami/include/origami/gemm_intermediates.hpp`) exposes the model's internals,
  and the OLC re-rank backend turns 163 of them into features.

**Fact (shipped).** Origami-selected logic already ships for RDNA4: there is an `Origami/`
logic directory for **gfx1201** and **gfx1151** (alongside `Equality/`, `GridBased/`,
`Range/`). Per `shared/origami/README.md`, gfx1201 is "functional" but not "optimized"
(only gfx942 and gfx950 are optimized).

### 7.3 What our graph should feed into Origami

**Hypothesis / proposed direction**, for the next session rather than this one:

1. **A validity oracle.** Origami can propose a `config_t` that no TensileLite solution can
   realise, because the hard constraints in §4 are not in its model. The graph's constraint
   edges, projected onto Origami's 16 inputs, give a cheap pre-filter.
2. **A blindness map, used to bound confidence.** For a given arch, a parameter that takes one
   distinct value across the shipped library is one Origami can safely ignore; one that varies
   widely and is *not* in `config_t` / `tensile_params_t` (§7.1) bounds how well any purely
   analytical ranking can do there. §3's distinct-value column crossed with §7.1's gap column
   is that map, and the LDS-padding family is where it is widest.
3. **StaggerU is the tractable first target** because Origami already models it
   (`select_staggerU`) but only applies it on the persistent + skgrid path, and returns zero
   for gfx1250. Extending that call to the ordinary RDNA path would replace a tuned constant
   with an analytical prediction — which is case study 1's goal arrived at from the other
   direction.
4. **Feed the empirical layer back as a prior.** The shipped distributions in §3 are, in
   effect, 614 099 labelled tuning decisions. They are the natural calibration set for any
   added term, and they already exist.

---

## 8. Notable per-arch differences

**Fact (shipped).** Beyond StaggerU (§5.3) and Stream-K (§6.2):

- **Library size varies by two orders of magnitude**: gfx1151 ships 3 460 solutions, gfx942
  378 676. Per-arch: gfx1200 85 950, gfx1201 13 928, gfx1250 46 596, gfx950 85 489.
- **`WorkGroupMapping` is pinned on RDNA discrete and open on gfx942/gfx950.** gfx1200 takes 2
  distinct values (99.6% at `8`), gfx1201 4; gfx942 takes 55 and gfx950 23. gfx1250 and gfx950
  sit mostly at `0` (predict at runtime), gfx1200/gfx1201 at the default `8`.
- **`GlobalSplitU` encoding differs by generation.** gfx1200 is mostly `1` (no GSU);
  gfx1201 and gfx942 are mostly `-1` (choose at runtime via `calculateAutoGSU`); gfx1250 and
  gfx950 are overwhelmingly `0` (GSU support compiled out). `0` and `1` are not the same
  thing — `0` means the kernel has no GSU code at all (`ValidParameters.py:447`).
- **`InternalSupportParams` diversity tracks arch maturity**: 4-5 distinct combinations on
  gfx1200/gfx1201/gfx1151, 21 on gfx942, 24 on gfx1250, 32 on gfx950.
- **Tuning practice splits by lineage and vintage, not by ISA family** (§5.3c, all
  seventeen shipped archs). `StaggerU` is swept on every CDNA library back to gfx908 and on
  no RDNA library except gfx1250; `WorkGroupMapping` is swept only on gfx942, gfx950 and
  gfx1250, with old CDNA leaving it at default as thoroughly as RDNA does.
- **gfx1250 is a different kernel family.** It is the only arch using `TDMInst`,
  `PrefetchGL2`, `LDSSegmentInterleave`, and the gfx1250-only `TemporalHint*` / `NonVolatile*`
  modifiers, and the only one where `validParametersForArch` widens the valid set
  (`ValidParameters.py:1448`).

---

## 9. Open questions

### Resolved since the first draft

1. ~~**Condition the empirical layer.**~~ **Done** — §2.5. All 420 empirical edges now carry
   `nmi_cond`. 139 of 935 per-arch evidence items turned out to be data-type structure rather
   than interaction, and several real couplings that pooling had *hidden* came out
   (`StaggerUStride`/`DepthU` 0.243 → 0.528; `GlobalSplitU`/`StaggerUMapping` on gfx1201
   0.300 → 0.703).
2. ~~**Is the gfx1200/gfx1201 `StaggerU=32` really untested?**~~ **Settled, yes** — §5.3a. The
   in-tree tuning template forks `StaggerU: [0, 4]` and `WorkGroupMapping: [1, 4]`, neither
   containing the shipped RDNA values; 92.6% of gfx1201 is the exact default triple
   `(32, 256, 8)`; and the same libraries are 99.5–100% *off* default on `DepthU`,
   `GlobalReadVectorWidth*`, `LdsPad*`, `WorkGroup` and `MatrixInstruction`, so the stagger
   group is a specific gap and not general under-tuning.

### Still open

3. **What exactly does the runtime path do on RDNA?** `calculateAutoStaggerU` only consults
   Origami on the persistent + skgrid path with `WGM==0` and `WGMXCC==-1`
   (`ContractionSolution.cpp:1625`). §5.3a now shows gfx1200/gfx1201 ship `WGM=8` in 95.9–99.6%
   of solutions and no Stream-K at all (§6.2), so the condition is false for essentially the
   whole library and the logic-file value is what runs. That is a strong inference but still
   not a direct observation — confirm with `TENSILE_DB` property-evaluation printing on the
   gfx1201 workstation. Needs a built device library, so it is out of scope for a research
   session.
4. **Does `uniformSummationOrder` cost anything on RDNA?** The flag already forces the whole
   stagger triple to zero at run time (§5.2), so the A/B needs no generator change. Given
   §5.3a, the prediction is "little, outside `TLU=0` with large power-of-2 K". This is the
   first measurement worth spending GPU time on, and it is cheap.
5. **gfx1260.** No file under `projects/hipblaslt` or `shared/` mentions gfx1260, and
   `tensilelite/AGENTS_reference.md`'s supported-target list does not include it. The product
   goal is therefore extrapolation, and §3's distinct-value map crossed with §7.1's
   Origami-gap column is the honest statement of how much of the space we would have to
   predict blind. §5.3c sharpens *which* library to extrapolate from: across all seventeen
   shipped architectures, gfx1250 is the only RDNA-family library whose campaign swept
   `StaggerU` and `WorkGroupMapping` the way the modern CDNA campaigns do. Taking
   gfx1200/gfx1201 as the RDNA precedent would inherit four generations of not sweeping
   either.
6. ~~**Derived-node semantics.**~~ **Done, and the ceiling is now characterised** — §2.6.
   Every assignment site of a derived field is recorded with its guard and operator, with
   single-assignment locals inlined so the rule is self-contained; `param_graph_formulas.py`
   composes them and checks against 26 235 shipped solutions. 38 of the 71 fields that
   resolve are reproduced exactly, 13 needing multi-site composition.
   **This is close to the achievable limit, and the limit is the shipped data rather than
   the extraction**: 106 of 264 derived fields are never serialized into a logic YAML, and
   most surviving rules depend on `DataType` objects the YAML flattens to integers or on
   architecture capability tables (`isaInfoMap`, `asmCaps`) that are not solution fields at
   all. Going further means reimplementing those, which is a much larger project than the
   graph warrants — so treat this item as closed rather than merely parked.

7. **Problem classes are a coarse conditioning variable.** gfx1151 has only 5, so its
   conditional NMI is estimated from few groups and its `family-structure` verdicts are less
   reliable than gfx942's (140 classes). Conditioning additionally on macro-tile would be
   finer but risks conditioning away the very couplings we are looking for.

---

## 10. Pointers

- Shipped distributions, generated: `polymorphic-tensile/notes/param-stats-summary.md`.
- Pooled vs conditional NMI, generated: `polymorphic-tensile/notes/param-cond-nmi.md`.
- Resolved Stream-K policy, generated: `polymorphic-tensile/notes/param-streamk-policy.md`.
- Default-share, all 17 archs: `polymorphic-tensile/notes/param-default-share-all-archs.md`.
- Formula verification, generated: `polymorphic-tensile/notes/param-formulas.md`.
- Raw per-arch CSV/JSON (not committed): `~/pt-data/param-graph/`.
- Repo agent guidance inventory: `polymorphic-tensile/notes/existing-agentic-flows.md`.
- Verification order for any change: `projects/hipblaslt/harness/HARNESS.md`, `ab.md`,
  `PROFILING.md` — CPU assembly A/B first, GPU only where the assembly differs.
