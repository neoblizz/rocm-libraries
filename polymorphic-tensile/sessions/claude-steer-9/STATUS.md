# STATUS: claude-steer-9 (phase 9 steering)

Phase: RESEARCH

## Done
- S0: read spec/practices/phase-8 notes; all six targets alive; pool idle at 12:20 PST (8/8 GPUs 0%, locks free), pool clock 51.5 s behind workstation; base smoke exit 1 at the known catalog check (graphfix9 owns).
- S1 steering round posted to all six targets (12:21-12:22 PST): D1 GPU allocation, D2 perfwave9 tranche A/B embargo for busyrate9, D3 handoff base = develop 9adc6cf7502, fast-forward only.
- S1.4 pre-registered rule for choosing the next Origami mechanism from perfwave9 residuals (before any label).
- Pool sampler (read-only, 60 s) running into ~/pt-data/claude-steer-9/pool-use.jsonl for time-weighted GPU idle %.

## Next
- Watch perfwave9 freeze commit(s) and first pool launch; verify precedence (offset 51.5 s) and the tranche-B rule.
- Watch busyrate9 ladder/calibration; gfx1201-9 first freeze (target 13:15); graphfix9 green smoke tip.

## Blockers
- None.

## Last-updated
2026-12-17T12:23:22-08:00

Summary:
S1 steering posted to all six targets; decisions D1 (GPU split), D2 (tranche B embargo), D3 (handoff base 9adc6cf7502).
Pool idle at 12:20 PST; perfwave9 frame 778 kernels, timing from its freeze (~13:00); busyrate9 holds GPUs 4-7 meanwhile.
Next-mechanism selection rule frozen before perfwave9 labels (notes S1.4: M1 busy-rate .. M5 occupancy).
Base ptgate smoke fails only at the known catalog check (graphfix9 fixing).
Deadlines: first results 14:30 PST, DONE 19:00 PST.
