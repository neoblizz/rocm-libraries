Phase: RESEARCH

## Done
- Read specs (graph-steer-5, graph-predict-5, graph-origami "Scope and roles", codex-demand, codex-splitx, codex-review-6),
  notes/graph-origami.md sections 9-13, notes/claude-steer.md S1-S7 and the ext note (origin/pt/codex-origami-ext).
- Verified base facts: the Origami extension (pt/codex-origami-ext, model pin 371a329f7b6) is NOT merged into
  origin/polymorphic-tensile 0d7271087f7; pt/handoff-origami-mechanisms (d4a29fdb585) is a local branch only.
- T0 steering appended to both targets' ORCHESTRATOR.md (untracked): base and replay test, order of work, probe
  checklist (demand isolated in one image, pitch x footprint crossed, physical arithmetic reference, exposure on
  absolute gaps, one acquisition), panel checklist (kernel-disjoint by UID/index/macro key, structural strata, MDE,
  frozen arms), item C gate.

## Next
- Publish an independent exposure ledger (graph/steer5/exposure-ledger.json) and a fail-closed panel checker.
- Review each registration as it lands (probe, constants, panels, freezes) and append APPROVED/objections.
- Read codex-review-6 STATUS each round once it exists.

## Blockers
- None. Targets started 22:01 (codex-demand) and 22:03 (codex-splitx); both in SETUP. codex-review-6 launching.

## Last-updated
2026-12-16T22:08:00-08:00

Summary:
Phase 5 steering started; targets codex-demand (A) and codex-splitx (B) in SETUP, T0 steering delivered.
Base gap flagged: the ext model (371a329f7b6) is not on origin/polymorphic-tensile; build on pt/codex-origami-ext.
Approval rule: registration commit binds; timing after APPROVED or 20 min without objection.
Item C: closed unless A's probe resolves an L2-resident gap or MALL counters exist.
Next: independent exposure ledger and panel checker; review registrations.
