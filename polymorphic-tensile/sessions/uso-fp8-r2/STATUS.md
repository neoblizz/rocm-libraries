# uso-fp8-r2 STATUS

Phase: DONE

## Done
- Harness bench/gfx1201/uso_timing_harness.cpp: USO per matmul DESCRIPTOR (OFF/ON/POL/NUL), solution pinned, in-process ABBA, CPU-reference validation and every launch status checked; POL decided+set per launch inside the timed region; TENSILE_DB=0x40 launch probe.
- Task 3: rule extent > MT_min, 4 fp8/bf8 pairs x both axes x extents 16/17/32/33, all admissible solutions: 0 misses / 1280 f32 verdicts (only 320 at the 8 policy-OFF cells; 100 false positives above the threshold), tight at 17, USO on 0 non-uniform, admit/refuse ID sets identical 32/32. Checker fails closed (no IDs, missing MT, repeated ALGO, no SUMMARY; negative tests). [M]
- Predictions P1-P6 committed (d8c269810d7) BEFORE timing; row-gate prediction committed (9bcd97f570f) BEFORE the row gate.
- Task 1 [M]: 168/168 cells retained, null median |.| 0.10%. USO cost (GPU-event time): f16 +17.45%, f8/f8 +6.45%, bf8/bf8 +5.11%, f8/bf8 +6.62%. fp8 band GMs ~0 from 2048 tokens; f16 band GMs +1.83/+1.29% there but per cell f16 kv +14.151% (2048) / +7.610% (8192). KV N64: bf8/bf8 +19.927%, f8/f8 +25.455%, f8/bf8 +26.536%. fp8 strata NOT shown equal: paired active f8/f8 over bf8/bf8 +1.375% [+0.100,+2.695] (exploratory).
- Task 2 [M]: policy saving D = +2.24 pt, two-stage [+1.24,+3.80], shape-cluster [+0.97,+4.05] -> resolved; predicted +2.44; half-width 1.3-1.5 pt (not <1 as predicted).
- Task 4 [M + projection]: column-only mode (uso=2), 23/24 selected cells retained. The 5 ACTUAL column repairs: COL/OFF GM +3.761% (5/5 slower), ON/OFF +3.099%, paired COL/ON +0.658%. All gains come from 11 inert flips on already-column-uniform cells (-22.335%). 168-cell figure is a PROJECTION (151 imputed zeros): -1.5424% (n=167), -1.5333% (drop=0), -1.6022% (drop measured). Mode-2 selection = OFF 24/24; column gate 72/72 uniform.
- finalize-history.sh uso-fp8-r2 (at 8bcab51f19b): `pt/uso-fp8-r2 tip=8bcab51f19b contains_old_base=no host_hits_in_history=0`; branch contains current origin/polymorphic-tensile (merged in f8d73c0e524, no force push).
- Gates on the 168 timed pins, shipped library, alpha 2^-10, 2 repeats, 0 non-finite [M]: column USO off 163 uniform / 5 break (168/168 as predicted); row USO off 147 break / 21 uniform (0 falsifying; 4 f16 K<=4096 16-token false positives, [H] output-rounding masking); row USO on 168/168 uniform.

## Corrections addressed (correction round 2026-12-16)
Acknowledged: correction-round PROMPT and ORCHESTRATOR.md steering (Codex review entries through 01:20 PST); every tagged item is below.
| item | fix | evidence commit |
|---|---|---|
| -1.5% column mode called measured over 168 | relabelled PROJECTION over 167 (16 measured flips + 151 zeros) with variants -1.5333 / -1.6022 / -1.5355; selected-23 GM -10.687% shown separately; analyzer prints all variants | 15ba8c041b0 |
| Five actual repairs slower, gains only from inert flips | stated plainly in notes §6 + scorecard: COL/OFF +3.761% (5/5), COL/ON +0.658%; per-cell table; "free" claim withdrawn | 15ba8c041b0 |
| No row gate on 168 | prediction committed first; row gate USO off (147/4/0/17) and USO on (168/168) run, scored fail-closed | 9bcd97f570f, a84961a2789 |
| Gate build + pin command missing from recipe; gate scripts reuse any SUMMARY | Reproduce lists build_uso_r2_gate_harness.sh, uso_r2_gate_pins.sh (col/row, uso 0/1), uso_r2_gate_score.py; harness stamps alpha in SUMMARY; script reuses only complete alpha-stamped logs; legacy col logs scored as legacy | 9bcd97f570f, 15ba8c041b0 |
| Analyzer: mixed COL/POL labels, no mode-2 validation, duplicate key, no-pred pass | fail closed on mode/label, VALID uso=2 required for COL, duplicate keys, frame coverage (cells.txt), missing --pred; tools/test_uso_r2_failclosed.sh (20/20 negative/positive cases pass) | 15ba8c041b0, a84961a2789 (scorer exit = pre-declared falsifier) |
| KV N64 BF8 +25-27% | +19.927% bf8/bf8 (f8/f8 +25.455, f8/bf8 +26.536) | 15ba8c041b0 |
| "fp8 strata equal each other"; CI overlap | withdrawn; paired f8/f8 over bf8/bf8 +1.375% [+0.100,+2.695], f8/bf8 +1.540% [+0.043,+3.143], exploratory | 15ba8c041b0 |
| f16 "<=1.8%" at >=2048 | band GMs only; per-cell kv +14.151 / +7.610% | 15ba8c041b0 |
| P3 cluster CIs | exact 7^7 resampling: -8.749 [-17.497,-0.052], -9.987 [-19.443,-0.756], -8.601 [-17.602,-0.096]; not "several points" | 15ba8c041b0 |
| P5 old CI in scorecard | [+1.24,+3.80] / [+0.97,+4.05]; half-width and 17/168 floor exceedances stated | 15ba8c041b0 |
| P6 scorecard omitted 3 FP8 losses | all 5 repairs listed (fp8 +1.09/+1.13/+1.69%, 14/15 rounds each; S 8->16 not monotone; WGM8 local-start [H]; 32 MiB); f16 10132 instability (+8.27 median / +6.12 pooled / -2.13 min-block) | 15ba8c041b0 |
| Round 1 vs 2 attribution; host/API latency from GPU events | attribution withdrawn (several method differences); GPU-event bound only, host enqueue fp8-only | 15ba8c041b0 |
| Policy fail-closed (no IDs, missing MT, partial repeats, failed launches) | rule checker raises on all (negative tests added); timing analyzer drops incomplete rounds and requires DONE (harness aborts on any failed launch) | 15ba8c041b0 |
| PROMPT.md in early history (607cc921729..d8c269810d7) | untracked since 1307c0254e0, now gitignored upstream; history rewrite left to orchestrator (no force push) | OPEN (orchestrator) |

## Earlier reviewer corrections (rounds 1-11) — status
- Round-1 notes (exactness, 8 paired cells, B not A, column-only threshold sweep, N=17): corrected inline. DONE.
- Handle-flag/unpinned timing: replaced by descriptor-level pinned harness. DONE.
- Session PROMPT.md was tracked (account name): untracked (not deleted) in 1307c0254e0; still present in 607cc921729..d8c269810d7 history -> flagged for authorized history cleanup before integration; no force push (per ORCHESTRATOR.md). OPEN (orchestrator).
- Rule checker fail-open on col0= field: named-field parsing, fail closed on missing MT/SUMMARY mismatch/zero admitted/duplicates/missing pairs; regression passes. DONE.
- Witness wording (3 MT_N=16 / 6 MT_M=16 indices), f16 column-only in round 1, masking is [H], symbol calculateAutoStaggerU: corrected in notes. DONE.
- Analyzer: slot/label checks, duplicates, exact rounds, pin+MT match vs probe, frame coverage, shape-cluster CIs, active-only P3, literal P5 falsifier (0/168 > max(1%,3x floor); 17/168 > own floor). DONE.
- POL timing excludes setter: fixed (setter + decision inside timed region). Launch statuses checked. DONE.
- predict.py strips whole internalArgs: now compares low 16 bits and resolves GSU before the clamp. DONE.
- Magnitudes are an empirical transfer (graph_delta SPREAD_VALUE_PCT), labelled as such. DONE.
- P3: not supported as transfer, not a causal dtype claim (shape-cluster CI upper ends ~0). DONE.
- P5 half-width claim wrong (1.3-1.5 pt, not <1): stated. DONE.
- f16 cells lack host measurement: disclosed. DONE.
- Gate alpha overflow on f16 pin 10132: new gate harness (alpha 2^-10, NONFINITE count, 3 repeats), gates re-run. DONE.
- Mode-2 selection equality + arg identity: probed 24/24. DONE.
- 151 mapping-0 "already column-uniform": now GATED on all 168 timed pins (USO off): 163 uniform / 5 break, 168/168 match the committed per-pin prediction, 0 non-finite. DONE.

- Column gate on all 168 timed pins (USO off): 168/168 agree with committed axis_at_risk prediction; shipped launches already column-uniform on 163/168. notes §6b.
- finalize-history.sh uso-fp8-r2: `pt/uso-fp8-r2 tip=256c519a8f7 contains_old_base=no host_hits_in_history=0` ; final tip e7bc8a9a68f: contains_old_base=no host_hits_in_history=0; branch based on current origin/polymorphic-tensile.


## Next
- None. Orchestrator: authorized history cleanup of the PROMPT.md commits (607cc921729..d8c269810d7) before integration.

## Blockers
None.

## Last-updated
2026-12-16T02:11:50-08:00

Summary:
- Correction round done: every reviewer item fixed, table above; numbers labelled measured vs projected.
- USO cost [M]: f16 +17.5%, f8/f8 +6.5%, bf8/bf8 +5.1%, f8/bf8 +6.6%; policy D +2.24 pt [0.97,4.05] resolved.
- Column mode: 5 real repairs +3.761% vs OFF (+0.658% vs ON); -1.53..-1.60% over 168 is a PROJECTION from inert flips.
- Gates on 168 pins: col USO-off 168/168 as predicted; row USO-off 0 falsifying (4 f16 false pos.), USO-on 168/168.
- Open for orchestrator: PROMPT.md history cleanup (607cc921729..d8c269810d7); no force push done.
