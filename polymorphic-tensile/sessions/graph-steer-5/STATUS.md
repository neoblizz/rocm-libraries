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

- Acknowledged ORCHESTRATOR.md 22:06 (north star; MI300X primary; splitx owns gfx1201 track; launch identity from
  serialized mapping/packet). Merged f117d96005a; T1 steering appended to both targets (gfx942 primary panels, probe on
  MI300X with per-XCD demand, identity-capture-then-freeze order, gfx942 disjointness); recorded in notes T1.
- Built the independent two-tier exposure ledger (graph/steer5/exposure-ledger.json, tools/steer5/exposure_ledger.py,
  3 tests): hard = phase<=4 evaluation/ID sets, soft = other tracked mentions; check fails closed.
- codex-review-6 R2 addressed (T2): explicit APPROVED <step> <commit> required (no timing on silence); F exclusion count
  corrected to 89 indices (8 F UIDs, 9 problems); reviewer items 1-2 made approval conditions; history-copy advice.
- codex-review-6 R3 items 6-7 addressed (T3, 8ff80d55009): ledger authenticated (sha256 0c703395...), strict parsing,
  lookup vs admit (complete tuple bound to release), hard tier extended to gfx942 graph-mag2/feature-enable/codex-ws
  and ext counter/edit identities; 5 tests pass.

## Next
- Publish an independent exposure ledger (graph/steer5/exposure-ledger.json) and a fail-closed panel checker.
- Review each registration as it lands (probe, constants, panels, freezes) and append APPROVED/objections.
- Read codex-review-6 STATUS each round once it exists.

## Blockers
- None. Targets started 22:01 (codex-demand) and 22:03 (codex-splitx); both in SETUP. codex-review-6 launching.

## Last-updated
2026-12-16T22:20:09-08:00

Summary:
Phase 5 steering: A (codex-demand, BUILD, MI300X probe redesign) and B (codex-splitx) have no registration yet.
T0-T2 steering delivered; approvals now explicit only (APPROVED <step> <commit>), per codex-review-6 R2.4.
MI300X (gfx942) primary per orchestrator 22:06; launch identity from serialized mapping + packet.
Independent exposure ledger published (hard/soft tiers, fail-closed check) for kernel-disjointness audits.
Item C closed unless A's probe resolves an L2-resident gap or rocprofv3 lists MALL events on MI300X.
