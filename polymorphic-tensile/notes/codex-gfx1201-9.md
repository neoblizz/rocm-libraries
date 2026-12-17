# Can the graph price a change to a fresh gfx1201 incumbent?

## Registration, December 17, 2026 — before GPU work

**Question.** On one exact problem per new body, does the change in Origami's
analytical time predict the signed change in kernel latency better than zero?
Can an already proposed graph edit recover a resolved USO loss? No selection,
retuning, substitution, cross-size comparison, or counter collection. Paths
below are relative to `polymorphic-tensile/` unless they begin with `projects/`
or `shared/`.

**CPU facts.** [Inventory](../graph/gfx1201-9/inventory.json) and
[draw](../graph/gfx1201-9/panel.jsonl), `tools/gfx1201_9/panel.py:panel,draw`:
264 distinct incumbent bodies across 155 joint strata and 21 tile/depth triples;
240 multi-start and 24 single-start controls. TN 84, TT 81, NT 55, NN 44;
179 f32, 47 f16 and 38 bf16 destinations. This tests transfer, not library
prevalence. The 12 GridBased tables are the same source families as phase 8,
not the same kernels. `tools/gfx1201_axis/frame.py:read_table,describe` joins
the release's serialized table to all 96,096 ExactLogic entries, checks the
mapping against the YAML, and does not parse kernel names for settings.

* Exposure = registration, including refusals. Take both tiers through phase 6,
  phase 7 candidate files, waves 1–3, split8, all 1,300 axis registrations and
  attempts. See `tools/gfx1201_9/panel.py:exposure` and `inventory.json:sources`
  for the exact lists and hashes. The MI300X frames also block by UID and
  available symbol/body keys; an MI300X device index isn't a gfx1201 index.
* `panel.py:release,expand` joins the inverse UID map and each indexed code
  object. Close aliases transitively by index, UID, symbol digest, linked text
  digest and digest after stripping terminal zero padding. The last check can
  overexclude. 13,858 entries checked; the 70 legacy argument-v0 records are
  outside this v3 study. Prior axis UIDs collapse to **1,242** text groups.
  No UID, symbol, device-text group or index overlaps the axis panel. Shapes
  and tile geometries may recur. This is a kernel holdout, not a shape holdout.
* Keep batch = split = 1, both tile counts > 1, exact unit reference, 2²⁸ to
  2³⁶ operations, at most 128 MiB of A+B+D and 2²⁴ outputs. 7,200 keys qualify.
  Draw scarce transfer cohorts first, then round-robin across input, output,
  layout, natural driver, size bin and tile/depth triple. Within a stratum
  order by seeded SHA-256; never replace a refused launch. Registration is
  before looking up any candidate's model price.

### Tests and decision rules [predictions to be sealed]

`tools/graph_core.py:apply_edit,correctness,effective_su` supplies the fixed
constraints. The natural `on` launch is A. `remove_node(StaggerU)` clears
the count only; strict USO1 clears count, shift **and** driver. Both should
preserve both duplicate axes and give identical D. For the other axis use
column mode 2 (M driver) on natural N, or a row-only N rewire on natural M.
The latter is an experiment, not a new API. The other direction already
has the required driver and needs no new timing. Compare every promised
axis bitwise within each arm; do not require mode 2 and USO1 to agree.

Recovery proposals are determined by layout and grid **before** prices:

* 24 packed-A probes on full K-contiguous tiles (12 of each driver): add
  PanelPitchA or StripA on top of USO1. StripA is the prespecified two-axis
  proposal, panel alone its ablation. Both include the 256-byte gap. Require
  prepacked weights, the matching private module and exact equality to dense
  USO1, including on general inputs. Packing time is not included.
* Nine two-tile N bands: rewire the column driver to M and cap its count at
  two. Sixteen eight-tile bands test the analogous cap at eight separately.
  These are **unqualified transfers**, not tests of the exact UID guard in
  `559a01d9c0f:projects/hipblaslt/tensilelite/src/ContractionSolution.cpp:useTwoTileColumnBand`.
  The qualified UID is exposed. No production enablement follows.
* Otherwise the proposed one-axis recovery is the rewire for the axis not
  structurally protected by A. It is **not** a two-axis fix. Negative controls
  with a single start are kept separate.

Primary comparison: strict USO1/A on all valid active bodies. Secondary:
each other edit/A, recovery/strict and cap/uncapped on their own bodies.
Use one paired log ratio per body, median over mirrored blocks; positive
means slower. Floor = max of the sample SD and median absolute log ratio
of a concurrent A/A clone and each comparator's median absolute log
first-to-second-slot movement. Direction resolves above one floor, magnitude
above two. Report fraction resolved, sign accuracy on resolved cases (zero
forecasts are not hits), midrank Spearman (undefined for constant vectors),
median absolute log error vs zero, and a paired body bootstrap for the
primary error gap. Never pool correlated edits as independent bodies.

Count recoveries only among active bodies with a resolved **loss** of the
trigger against A. Report the fraction with |recovery/A log ratio| ≤ floor,
faster separately, and a stricter nonregression check requiring a direct
resolved improvement vs trigger, ≤ one floor slower than A, floors ≤ 0.03
and absolute median A/A drift ≤ 0.01. Report zero opportunities as undefined,
not successes. Within-noise is descriptive, not demonstrated equivalence.
