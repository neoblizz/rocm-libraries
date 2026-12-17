# Spec: @NAME@ (Codex) - Origami mechanism extensions + rocprof counter validation

Read specs/graph-origami.md in full, including "Scope and roles", and _common.md. Parallel implementation alongside
pt-codex-origami (which owns baseline, mapping/adapters, harness, edge-weight integration). Your scope:
1. Identify mechanisms Origami lacks that the graph's performance edges need: StaggerU / USO clamp / remap / channel
   camping; L2 and MALL reuse from grid traversal order (work-group mapping, stagger, remap, swizzle); split-K / Stream-K
   partial fixup; work stealing. Propose priority order to the Claude steering session via notes on your branch.
2. Implement each as a MINIMAL, CLEAN Origami extension (upstream style, handoff candidate: pt/handoff-origami-* series +
   handoff note), switchable so stock Origami remains available. Constants from public hardware specs or dedicated
   microbenchmarks, never fitted to evaluation sets; record sources in graph/origami/constants-ext.json.
3. Counter validation on MI300X and MI355X on allowed clusters (never the retired mi355x cluster): rocprofv3 counters vs
   each term's implied quantities (HBM bytes, L2/LLC hit rates, occupancy, busy cycles, MFMA counts). rocprof is
   unavailable under WSL locally; record exact errors if remote counters fail.
Work in your own files where possible; coordinate shared-file changes with pt-codex-origami through commits and steering.
Read sessions/@NAME@/ORCHESTRATOR.md each round. Standing directives apply. Push only pt/@NAME@.
Done: canonical "Phase: DONE" with per-mechanism counter agreement and held-out effect of each extension.
