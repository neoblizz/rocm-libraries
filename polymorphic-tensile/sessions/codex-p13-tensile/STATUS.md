Phase: RESEARCH

Done:
- Track A on pt/p13-tensile (integration base bc8f6349532). Read component guidance; no newer develop changes in scope.
- ACK 11:07 steering: no new native build needed. Reused the CPU rocisa binding with masked devices; disk 50 GB (45 GB start / 40 GB stop).
- Executed the gfx942 loader on a real Equality row. Traced assignment, rejection and the runtime GSU/WGM paths in notes/codex-p13-tensile.md.

Next:
- M1: opt-in trace, live oracle and first CPU tests. Proposed Track C call: tensilelite.OptGraph.enumerate_edits(logic_file) -> dict. No merge candidate yet.

Blockers:
- None.

Last-updated: 2026-12-18T11:07:54-08:00

Summary:
Real gfx942 logic loads on CPU; no native build or GPU needed.
Runtime auto GSU (-1) needs launch data, not a guessed split.
Proposed interface: tensilelite.OptGraph.enumerate_edits(logic_file) -> dict.
M1 next; no blockers. ACK disk guidance 11:07.
