Phase: BUILD
Done: Primary and precision A/B reported, with offline replay. Gate128 missed parity. No steering file present.
Next: Check the USO-only closure on CPU: can the same kernel drop its now-dead wrap path? Only validate if the loop diff supports a prediction.
Blockers: No workflow blocker. Placement alone is not a complete speed fix.
Last-updated: 2026-12-16T00:08:14-08:00

Summary:
- Target: same incumbent, two-sided bitwise equivalence on gfx1201.
- Gate128 +1.14% vs stagger-on, above 0.48 pp paired SD. Q128 noisy, median +3.29%.
- PanelPitchA maps each weight tile to a physical panel with a 256-byte gap; needs packed weights.
- Both axes pass; 40,894,464 outputs bitwise equal to USO. Paired median time −3.31% to −37.39% vs dense USO.
