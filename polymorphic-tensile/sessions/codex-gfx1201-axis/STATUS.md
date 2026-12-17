Phase: BENCH

Done:
- Fast-forwarded to 4f37c8e01cc. Checked the phase 8 brief, working practices and wave-1 ledger: 1,458 valid rows but only 803 distinct UIDs. No steering file present.
- Found 162 gfx1201 YAMLs / 13,928 SolutionIndex entries. The 12 GridBased f16/bf16 tables use positional YAML, not the wave-1 parser's dictionary form. Float destinations cover all layouts; native 16-bit destinations cover TN/TT.
- Acknowledged ORCHESTRATOR.md 10:12:34: exclude SUM outside 0/1 and non-single splits, require packet and runtime identity, count actual UIDs. Use targeted tests, not the smoke wrapper.
- Registered 1,300 distinct UIDs and symbols, 823 joint strata. CPU regeneration matched; four targeted tests passed. Built the local detaxis gate against the shared baseline.

Next:
- Run the registered prefix under gpu-lock, ledger it, then complete the fixed sample. No kernel substitutions or timing.

Blockers:
- WSL SMI unavailable. The locked dxg and process checks found the GPU idle. No counter work.

Last-updated: 2026-12-17T10:13:02-08:00

Summary:
Predictions frozen before gates for 1,300 distinct UIDs/symbols.
OFF: rows 323 / columns 439 / both 538. USO1: both on all.
12 typed GridBased tables, 823 sampled joint strata. Strict refusal per 10:12 steering.
About to run first locked prefix. First results due 11:30 PST.
