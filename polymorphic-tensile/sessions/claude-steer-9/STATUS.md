# STATUS: claude-steer-9 (phase 9 steering)

Phase: RESEARCH

## Done
- S0: read spec/practices/phase-8 notes; all six targets alive; pool idle at 12:20 PST (8/8 GPUs 0%, locks free), pool clock 51.5 s behind workstation; base smoke exit 1 at the known catalog check (graphfix9 owns).
- S1 steering round posted to all six targets (12:21-12:22 PST): D1 GPU allocation, D2 perfwave9 tranche A/B embargo for busyrate9, D3 handoff base = develop 9adc6cf7502, fast-forward only.
- S1.4/S1.5 pre-registered next-mechanism rule and GA2/GA3, fill-saturation, duration contrasts (3fe1b486f69, before any label); label-free covariates + analysis tool tools/steer9/residuals.py (14230e0cd94, pool idle at commit).
- perfwave9 freeze ca39d019f5b (12:23:42 PST) verified: tranche B = 193 (independent re-derivation agrees); S1.6 independent disjointness spot check (0 UID/symbol/body overlap with waves 1-3, split8).
- S1.2: relayed review-10 R4 (tranche-B release binding to busyrate9 forecast hash + exact IDs + origin time; AG/ST reuse; proposal exclusions).
- S2: busyrate9 clock ladder (10.9% drop quarter->full) explains a small part of split8 optimism (-23.9 -> -21.4 pp); exploratory split8 residual tracks fill change (rho .58), not 1/T.
- S3/S4.1: freeze precedence verified from run records: perfwave9 A 12:31:14 after ca39d019f5b/079c535fa8f; B 12:33:29 after busyrate9 c50bc78913c + release 40f857223da.
- S4: perfwave9 first results 12:35 (5,046 pairs, 778/778 gated): GSU ext .197 vs zero .618 (rho .79); SU0/USO ~free on MI300X (median .67%, p90 1.9%); WGM recovery 0/553. busyrate9 B: rate term -.0108 [-.0326,-.0011] (R0 passes narrowly).
- S4.5 decision D4 (frozen rule applied): keep rate term; next mechanism = split-K reduction service per accumulation path (GA2 helper/partials, GA3 inline proxy), attribution first; power-representative clock probe. Ledgered (steer9_next_mechanism).
- S2 steering round 12:43 PST: perfwave9 -> SK freeze+timing, panel C frame (embargoed), replication; busyrate9 -> attribution + power probe, C freeze by 16:30; gfx1201-9 -> separate K-start term gap / edge weight / recovery; review-10 -> replay B and S4.3.
- Merged graphfix9 3da32409cae; ptgate smoke green on my branch (exit 0, 110 s, 650 passed).

## Next
- Watch perfwave9 SK freeze -> timing (precedence), panel C frame disjointness, replication check.
- busyrate9 attribution (GA2 helper split, power probe) and possible C freeze by 16:30; gfx1201-9 final 224; handoff9 table.
- Phase-10 proposal once targets are DONE.

## Blockers
- None.

## Last-updated
2026-12-17T12:43:32-08:00

Summary:
First results 12:35: perfwave9 778 fresh MI300X incumbents, GSU ext .197 vs zero .618; SU0/USO ~free (median .67%).
busyrate9 rate term held-out B: -.0108 [-.0326,-.0011] (small); GA2 split bias persists; WGM recovery 0/553.
D4: next Origami mechanism = split-K reduction service per accumulation path; attribution first; power-real clocks.
All freezes verified to predate timing; ptgate smoke green on pt/claude-steer-9 (graphfix9 merged).
Next: SK timing, panel C (embargoed), busyrate9 attribution; DONE by 19:00.
