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
- S4.6/S4.7: GPU not the bottleneck (pool ~90% idle; batched worker ~154k pairs/h); GA2 implied split-arm extra ~+19 us vs naive helper bill.
- S5: review-10 R7 replayed S2/S4.3 exactly; graphfix9 DONE (d162528748, replica clean).
- S6.1 SK on incumbents: freeze a0a1ecb9580 precedes first launch by >= 11 s; 771/778 measured; Q/A +7.49% median, ext .0405 vs zero .0741, but sign no better than always-slower; measured negative, no enablement.
- S6.2 exploratory: SK residuals point the same way as D4 (GA2 split arm underpriced; SK fixup/GA3 tree mispriced); reduction service has three paths.
- S6.3 replication: my precomputed 378-pair set equals perfwave9's; launch after freeze; 28% drift beyond summed floors, GSU signs 89/89, SU/USO 7/16 -> mirror floor is not a between-run bound.
- S6.4 panel C: 512 (4 x 128) disjoint by my 1,536-token scan (0 hits) and review-10 R9; embargoed pending busyrate9 freeze (16:30, fallback 17:00 -> phase-10 held-out).
- S6.5 busyrate9 probes: mixed MFMA+stream clock 1.22 GHz at full fill (-40.8%; MFMA-only 1.86) matches R6 split mains; partial write+reduce excess ~14 us.
- S6.6 gfx1201-9 DONE (4b64a2331be, replica clean): no improvement over zero; max(L2, lower) composition hides the lower-level change on 113/206.
- S3 steering 12:55: GPUs 0-6 lent to busyrate9 until C; perfwave9 graph records (WGM negative, SU/USO weight, SK negative); review-10 replay order.

## Next
- busyrate9: exposed GA2 main/helper event split on GPUs 0-7, power-mix interpolation, C forecast freeze (target 16:30); verify set equality + origin time before perfwave9 release-c.json.
- perfwave9: C timing only after release; otherwise C reserved for phase 10 at 17:00. handoff9 first table by 14:30.
- Verify each DONE with the finalize replica; phase-10 proposal; my finalize-history and Phase: DONE by 19:00.

## Blockers
- None.

## Last-updated
2026-12-17T12:57:46-08:00

Summary:
Results: perfwave9 GSU ext .197 vs zero .618; SU0/USO ~free; WGM 0/553; SK on incumbents slower (+7.5%), no sign rule.
Replication: 28% drift beyond summed floors; GSU signs robust 89/89, small SU/USO resolutions fragile (7/16).
D4 holds: reduction service per path (GA2 helper, GA3 tree, SK fixup); mixed-power clock 1.22 GHz at full fill.
gfx1201-9 DONE: no gain over zero; composition max(L2, lower) hides the change. graphfix9 DONE. C embargoed.
Next: busyrate9 attribution + C freeze by 16:30, handoff9 table 14:30, phase-10 proposal, DONE by 19:00.
