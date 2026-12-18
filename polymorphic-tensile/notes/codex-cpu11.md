# P6 — what can a traversal edit explain without a device?

Paths without `projects/` or `shared/` are relative to `polymorphic-tensile/`.
S1 (`dfcad6a9bee:notes/claude-steer-11.md`), S28 row 9 and S29
(`notes/claude-steer-10.md`) specify **CPU only**. No new timing,
selection, substitution, dispatch or change to the structural graph.

## A. Attribution contract — exposed phase-10 data, before the replay

**CLAIM.** How far does the existing +8-only issue term go, and do
changes in concurrent reuse and modeled L2 misses point the same way as
the remainder? An answer reports the two mechanisms and their overlap,
including negative controls. A coefficient, a causal share inferred by
subtraction, or a better in-sample fit would **not** answer this question.
The labels and the phase-10 failures are already known
(`notes/codex-gfx1201-10.md`, results 2 and 3). This is not another
held-out trial. Do not reinterpret an unresolved label as a win.

**Decision before analysis.** On each unchanged body, set only
`WorkGroupMapping=1` from 8. Compare the signed after-minus-before cycles
and log ratios of stock, the frozen issue-only model and the archived
reuse/phase models separately. Stock predicts zero. For a verified
33-VALU window, the issue counterfactual is `−33 × timesteps ×
ceil(waves/2)` cycles under `tools/gfx1201_10/issue/estimate.cpp:estimate`.
It is prospective only on the 96 original issue cases. Do not add a fitted
multiplier or combine failed time bills. The other path is `WGM → tile
order → panels shared at the same K step → L2 requests/misses → time`.
Hold the incumbent's K rotation fixed per logical tile. Compute distinct
A and B panel bytes in the resident cohorts of Origami's trace, accounting
for rotation, clipped edge tiles and the last K step. This is a sharing
opportunity, **not** an observation that the hierarchy merges loads.

Report `observed log ratio − issue log ratio` against the signed changes
in distinct bytes and in Origami warm misses, including zero-change
groups. More bytes should correlate positively with this residual if the
corresponding locality mechanism dominates. Check signs, midrank
correlations, the clone placebo, body-resampled intervals (10,000 draws,
seed 1217) and repeat stability. Keep WGM multi-start (240), secondary
single-start (24) and the issue panel (96) separate. Do not treat the
last two as tile-order nulls. Direct attribution would need independent
variation of arithmetic and order, not just their common intervention.

**COMMAND.** Input pin `268675db651c93441d66d8cce1babe4f32e12e74`,
native Origami `43941be1dd518a18b62be68ca57557768a793f8b`, phase-10
WGM/issue forecasts `5549aed7a84` / `4e9f0ca677e`. From `polymorphic-tensile/`:

```sh
tools/gfx1201_10/cpu.sh -m gfx1201_10.traversal_score
tools/gfx1201_10/cpu.sh -m gfx1201_10.issue_score
tools/cpu11/replay.sh wgm --check
python3 -B tools/cpu11/attribute.py --check
python3 -B -m unittest discover -s tools/cpu11
```

The two new tools also take `--write` for initial artifact creation.
Pin the implementation on the session branch before running the diagnostic.
The CPU scripts mask `/dev/dxg` before importing HIP-linked modules.

**DONE by December 17, 2026, 23:30 PST.** Reproduce the two panels from
the registered packets, record a per-body offline trace and attribution
in `graph/cpu11/`, a non-enabling graph edit with evidence under
`graph/edits/`, this note and a future disjoint test design. Include the
signal and its limitations; no new price. Also plan a separate public-only
gfx1260 architecture entry and a guarded StaggerU/USO recovery update.

**Implementation pin.** S2 accepted A at `341c871e839`. The first
commit adding `tools/cpu11/native.py` and `attribute.py` is the replay
pin (`git log --diff-filter=A --format=%H -- tools/cpu11/native.py`).
Initial commands as above with `--write` instead of `--check` for new
products. No GPU contact. Normalize signed byte deltas for correlation
by the invariant requested A+B sector bytes; also partition by sign.

## B. Architecture contract — no device inference

**CLAIM.** Can Origami describe the *public compiler target* gfx1260,
perform useful CPU resource checks and still reject a performance request?
An answer is a typed native entry with a pinned source for each known
field, a negative test for unknown performance inputs, and a CPU mock of
same-incumbent structural edits. A fabricated CU count, an alias to a
priced target, or a reachable scoring path on missing constants fails.
Use the public LLVM change `7e97a27c1db257c2e994ca5122b5c7fecd121332`.
Ship the product series as portable patches in `handoff/origami-gfx1260/`,
applied and tested on the pinned Origami source in a scratch directory.
This keeps session commits scoped to `polymorphic-tensile/` without
requiring changes to the live selector, bindings or the canonical graph.

**COMMAND.** Input pin `268675db651c93441d66d8cce1babe4f32e12e74`.
`tools/cpu11/replay.sh gfx1260 --check` from `polymorphic-tensile/`
under the same device guard; `--write` creates the first mock record.
Pin the implementation before running. **DONE by December 18, 02:30 PST**:
native entry, native tests, CPU replay, source table, refusal edit,
handoff costs/limits and evidence. No architecture transfer of pricing.

## C. Pattern contract — recovery evidence, not a selector

**CLAIM.** Can an edit consumer distinguish a one-axis alternative to
removal, a packed two-axis recovery and a target refusal? Match the
registered phase-10 proposals to measured primary and confirmation
outcomes. Record requirements, direct and incumbent comparisons, costs,
and non-transfer guards. WGM-only data cannot validate USO recovery.
An answer never picks the fastest observed arm or grants enablement.

**COMMAND.** Input pin as in B. Run `python3 -B tools/cpu11/patterns.py
--check` (`--write` first), `python3 -B -m unittest discover -s tools/cpu11`,
and `unshare -rm sh -ec 'mount --bind /dev/null /dev/dxg; exec orchestration/bin/ptgate smoke'`.
**DONE by December 18, 06:00 PST**: machine-readable rules in `graph/edits/`,
test evidence, the final note and history audit. Never update the frozen
phase-10 publications in place.
