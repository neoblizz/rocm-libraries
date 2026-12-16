Phase: BENCH
Done: 732 assembly comparisons, three changed prologues. CPU and GPU correctness gates passed all four problems; exact launch arguments checked. No steering file present.
Next: Six mirrored blocks per case (three arms) and comparison to the committed predictions.
Blockers: None. HIP reports 32 units versus 64 physical CUs reported by rocminfo; documented.
Last-updated: 2026-12-16T00:01:29-08:00

Summary:
- Target: same incumbent, two-sided bitwise equivalence on gfx1201.
- Permuting dense tiles alone cannot change their low address residues at aligned K.
- PanelPitchA maps each weight tile to a physical panel with a 256-byte gap; needs packed weights.
- Both axes pass; 40,894,464 outputs bitwise equal to USO. Performance pending.
