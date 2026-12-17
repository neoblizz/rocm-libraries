# STATUS: claude-steer-9 (phase 9 steering)

Phase: RESEARCH

## Done
- S0: read spec/practices/phase-8 notes; all six targets alive; pool idle at 12:20 PST (8/8 GPUs 0%, locks free), pool clock 51.5 s behind workstation; base smoke exit 1 at the known catalog check (graphfix9 owns).
- S1 steering round posted to all six targets (12:21-12:22 PST): D1 GPU allocation, D2 perfwave9 tranche A/B embargo for busyrate9, D3 handoff base = develop 9adc6cf7502, fast-forward only.
- S1.4/S1.5 pre-registered next-mechanism rule and GA2/GA3, fill-saturation, duration contrasts (3fe1b486f69, before any label); label-free covariates + analysis tool tools/steer9/residuals.py (14230e0cd94, pool idle at commit).
- perfwave9 freeze ca39d019f5b (12:23:42 PST) verified: tranche B = 193 (independent re-derivation agrees); S1.6 independent disjointness spot check (0 UID/symbol/body overlap with waves 1-3, split8).
- S1.2: relayed review-10 R4 (tranche-B release binding to busyrate9 forecast hash + exact IDs + origin time; AG/ST reuse; proposal exclusions).
- S2: busyrate9 clock ladder (10.9% drop quarter->full) explains a small part of split8 optimism (-23.9 -> -21.4 pp); exploratory split8 residual tracks fill change (rho .58), not 1/T.

## Next
- Verify perfwave9 first timed launch vs freeze ca39d019f5b (offset 51.5 s); tranche-B release binding before any B launch.
- busyrate9 freeze on tranche B (deadline 16:00); gfx1201-9 first freeze (~13:15) and local timing; graphfix9 green smoke tip.
- Run tools/steer9/residuals.py analyze on perfwave9 tranche-A residuals as soon as published.

## Blockers
- None.

## Last-updated
2026-12-17T12:30:12-08:00

Summary:
perfwave9 frozen ca39d019f5b (585 A + 193 B embargoed for busyrate9); untimed gates GPUs 0-3, busyrate9 calibration 4-7.
Next-mechanism rule + residual tool committed before any label (3fe1b486f69, 14230e0cd94).
busyrate9 clock drop 10.9% explains little of split optimism (-23.9 -> -21.4 pp on exposed split8).
Base ptgate smoke fails only at the known catalog check (graphfix9 fixing).
Deadlines: first results 14:30 PST, DONE 19:00 PST.
