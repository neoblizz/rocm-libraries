Phase: BENCH
Done: Primary A/B complete. Panel vs dense USO faster in 24/24 blocks, vs stagger-on unresolved in 4/4 problems. No steering file present.
Next: Check only the two high-noise comparisons with the same binaries and fourfold longer timing windows. Write up limitations.
Blockers: None. One timing outlier retained; means and medians reported.
Last-updated: 2026-12-16T00:03:55-08:00

Summary:
- Target: same incumbent, two-sided bitwise equivalence on gfx1201.
- Permuting dense tiles alone cannot change their low address residues at aligned K.
- PanelPitchA maps each weight tile to a physical panel with a 256-byte gap; needs packed weights.
- Both axes pass; 40,894,464 outputs bitwise equal to USO. Paired median time −3.31% to −37.39% vs dense USO.
