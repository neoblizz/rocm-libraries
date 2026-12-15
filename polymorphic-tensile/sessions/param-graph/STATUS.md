# param-graph session status

## Phase
RESEARCH

## Done
- Read repo + project guidance (AGENTS.md, CLAUDE.md, polymorphic-tensile/notes/*).
- Parameter sources located: Common/ValidParameters.py (validParameters, 1795 lines),
  Common/GlobalParameters.py (defaultBenchmarkCommonParameters -> defaultSolution, lines 577-785),
  SolutionStructs/Solution.py (559 reject() sites + derivations), Components/.
- tools/logic_param_stats.py written and validated exactly against a real YAML parse on
  both shipped logic formats.
- Finding: the shipped logic YAMLs come in TWO formats. The current one (mapping with
  ProblemType/DefaultSolution/Solutions) stores only each solution's DEVIATIONS from the
  file's DefaultSolution (LibraryIO.py:1318); it is the majority of gfx942/gfx950/gfx1250.
  The tool refills defaults, mirroring LibraryIO.fillSolutionDefaults (LibraryIO.py:550),
  and separately records which keys a tuning run actually moved.

## Next
- Finish the 6-arch stats run; build graph/param-graph.json from validParameters +
  defaults + reject() constraints + derivations + empirical NMI.
- Write notes/param-graph.md incl. StaggerU / Stream-K sections and "Origami as the
  analytical base".

## Blockers
None.

## Last-updated
2026-12-15

Summary:
- Phase RESEARCH; parameter inventory and stats tooling in place.
- logic_param_stats.py handles both shipped logic YAML formats, validated against PyYAML.
- Key finding: current-format logic files record only deviations from DefaultSolution.
- Next: param-graph.json + notes/param-graph.md (incl. StaggerU, Stream-K, origami).
- No GPU work this session (research only).
