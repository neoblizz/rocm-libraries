Phase: DONE
Done: Model, prototype, validation, replay and notes/codex-remap.md pushed. CPU: 732 assemblies, 0 control and 3 intended prologue differences. GPU: 48 verification launches and 36 mirrored timing blocks. Replay, Ruff, Bash syntax and diff checks passed; pre-commit unavailable. No steering file present.
  Base origin/polymorphic-tensile (4f60f5508e7) is an ancestor. Output of polymorphic-tensile/orchestration/finalize-history.sh codex-remap:
  pt/codex-remap tip=2ca1dd1b4e7 contains_old_base=no host_hits_in_history=0
Next: No session work remaining. Do not deploy as a dense replacement; layout support and stagger-on parity remain open.
Blockers: None for the study. The prototype missed the performance target on gate128.
Last-updated: 2026-12-16T00:12:41-08:00

Summary:
- PanelPitchA: same three gfx1201 kernels, 256-byte gaps between packed weight tiles, fixed K order.
- Both axes pass; 40,894,464 outputs bitwise equal to dense USO.
- Paired median latency 3.31–37.39% below dense USO; packing excluded.
- Not at parity: gate128 +1.14% vs stagger-on, paired SD 0.48 pp; q128 noisy.
