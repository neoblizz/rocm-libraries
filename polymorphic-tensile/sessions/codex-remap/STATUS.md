Phase: BENCH
Done: Predictions committed. Generated and compared 732 assemblies per build; baseline repeated exactly, only the three target prologues changed. No steering file present.
Next: Validate launches against the CPU, both axes and full dense USO outputs; time only after those checks.
Blockers: Waiting for the shared GPU. Device guard now uses the runtime's physical CU query after an initial pre-launch refusal.
Last-updated: 2026-12-15T23:58:14-08:00

Summary:
- Target: same incumbent, two-sided bitwise equivalence on gfx1201.
- Permuting dense tiles alone cannot change their low address residues at aligned K.
- PanelPitchA maps each weight tile to a physical panel with a 256-byte gap; needs packed weights.
- CPU gate passed, including linked baseline repeatability. No GPU result yet.
