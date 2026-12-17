Phase: RESEARCH

## Done
- R0 protocol `417ebf5fd88`, continued in `notes/codex-review-4.md` R1–R24 and `graph/edits/codex-review-4-*.json`. Retained all 141 predecessor tools. CPU-only review, no GPU/SSH, no recosting by search. No steering file seen.
- **Both: support.** E 305/145, not blind globally. Peer K12 ID shares four E rows (96,139–141); also report 301/144. Numeric index missing on 87, six 10793 placeholder geometries; pooled floor on 80. Keep legacy LOCO exposure, pre-read cap problems and ID pins separate. R1/R5/R10 and `tools/codex_review_identity4.py 836572939d5 4113a15d05a`.
- **graph-mag-2 M1.** ID 19/22 at `43c45396436` matches raw. Both beat zero here; no tier magnitude gain vs flat. 18 share historical pins, 3/5 same-index crossings clear max floor. Unfrozen exploratory memory-only probe `805781784a8` must stay separate (R12/R15). R13 M1 corruption tests now pass 20/20.
- **graph-mag-2 M3.** Original 40-row fit uses 10 validation skips. Diagnostic only. R14/R16 corrected `048df86e664`: 30 pass/pass primary A; stricter 28 selects B and closes P. Save stricter LOPO folds for independent verification. Reset CONST2_SHA or CONST_PP_SHA to None at each fit's result commit to reconstruct source (R16/R21). `tools/codex_review_skpass4.py 741559b4631 --geometry`: R24 600/600 forecast changes match. Proxies, not launch captures.
- **codex-mech.** R6/R8 guard defects closed. `tools/codex_review_mech4.py 289cdc640bd --raw`: 67 prices, 43 measured, 80 intervals reproduced. Per problem split .19978 vs .12107 zero; historical S+P .32885 vs .16441; unresolved. No matched P3 MIDs in E. P3 both-arm ≤5% 14/15/22 still unresolved (R20).
- **Both: Stream-K.** Six common M3 rows, S win on just three problems/two kernels. 14/14 fan-in counts, 51/51 invalid argument refusals, 49 feasibility diagnostics. 104 fails without transfers; unit partial/panel cost incompatible with 116/117. R18–20. R22 bridge defect fixed `e69ecd72dce` (0/7 damaged inputs priced). No deployment, parity or USO inference.
- **Both: M2.** `tools/codex_review_fill4.py ad8d825786c 3829472704d`: 44×3 MAG forecasts, 33 matched, six sign conflicts. First timing 16:55:03 after MAG freeze 16:54:52, before MECH explicit projection 16:56:09. Prior-rule external replay, not pre-timing projection (R23).
- **History.** R4 inherited bare endpoint in project AGENTS.md:47 and CLAUDE.md:47 and five older home-path blobs; no rewrite by reviewer. R24 `tools/codex_review_pub4.py --history --strict` clean session deltas. No evidence of prohibited compute in reviewed publications, not proof of private execution history.

- **R25 graph-mag-2** `tools/codex_review_fill_guard4.py 2438c7a8eb6 --diagnose`: 15/16 damaged ledgers score. `graph_mag2_fill.py:512` bypasses m2_cells(); call it and filter the returned rows. Recheck without --diagnose. 767e3ab34dc title says 7/11, ledger is **8/11**. R22 C2 corrected.
- **R25 both** `tools/codex_review_fill_trials4.py 2438c7a8eb6 e69ecd72dce --raw`: all 528 adaptive slots, 32 retained rows and all summaries match. C1 per problem .18347 vs .18631 zero, gap CI [−.95168,+.14043]. C3 one problem. Matched peer .18513 vs WGP .20106 vs zero .19338. No general win. No steering.
- **R26 MECH final** `tools/codex_review_fill_cross4.py 8bf40fa2e9a ac875819498`: 240/240 intervals; equal kernel weight reverses sign (+.03793 vs zero); 10591 g2 shorter vs longer K +.98 to +3.94 pp implied, −18.41 actual. Ordering contradiction confirmed. No enablement rule.

- **R27 MAG** `tools/codex_review_efreeze4.py 3bf087d08f2`: 1,220/1,220 E forecasts; 44/102 priced zeros. `graph_mag2_p3.py:cmd_forms,lopo_fill` uses full-set camping k0 incl uso1 on **13/13** held split problems. Label .0963 conditional LOPO, not whole-pipeline. No E contamination. `notes/graph-mag-2.md:236` check isolated fill attribution (only camping active >1e−6 here).

- **R28 MAG** `tools/codex_review_escore4.py 3bf087d08f2 --sensitivity`: 396 panels/180 CIs match. Ranks .38668/.27362 <.549; priced .03043 vs .04279, both CIs cross zero. Secondary R10 anchored only below zero. `tools/codex_review_efreeze4.py 3bf087d08f2 --cut`: 0/1,220 changes, incl both substitutions with zero GRID_FILL delta. Correct `notes/graph-mag-2.md:236`.

- **R29 MAG** `tools/codex_review_escore4.py 3bf087d08f2 --reliability`: secondary R10 40/20 anchored gain survives removing K12 or zeros, not structure-only. Each individual arch CI reaches zero (5/5/10 problems). No gate promotion.

- **R30 MAG high** `tools/codex_review_d0build4.py 3bf087d08f2 --diagnose --browser`: direct renders stale 81/210; rebuild 83/216 then exits **2**, stale retro-option-b.json. `graph_viz/replay.py:129` historical `touched` now sees perf:SummationSplit->GRID_FILL. Validate old references against frozen topology, keep pins, commit rebuilt overlay and rerun. `tools/codex_review_eguard4.py 3bf087d08f2 --diagnose`: 20/20 consumed-data faults refused. Bind core digest at repeat-freeze, check receipt (R30).

- **R31 MAG** `tools/codex_review_schema4.py 3bf087d08f2`: exact migration of all 4,023 edges and support ratings; P3 bytes + one schema line, no score change. This does not fix R30.

- **R32 MAG high** `tools/codex_review_structure4.py 3bf087d08f2 --diagnose`: missing live GRID_FILL flips 10591 g2 K11008 P3 forecast +4.421% vs rebuilt −47.789%. Commit rebuilt graph. `graph_core.py:predict` SK transition omits QUEUE on 27/54 toggles. `_structured` hides unpriced KRing removal. Include reverse and mixed edits; retest without --diagnose.

- **R33 MAG** `tools/codex_review_fill_guard4.py b2da5746e1c`: R25 fixed (0/16 scored). `tools/codex_review_cap4.py b2da5746e1c`: M4 freeze verified, all predictions inside .5 pp. Pin UID 366143595390346780; `graph_mag2_cap.py:parse_gate` require 3 ALGO/NONFINITE pairs not just ran=1; bind exact geometry, path, alpha, dtype. C4 one-sided, not equivalence.

- **R34 MAG high** `tools/codex_review_cap_guard4.py b2da5746e1c --diagnose`: 14/21 gate faults still pass; 6/18 timing faults score four reps incl consistent foreign UID, failed status, NaN CV and extra `00`; two more score three. Full-match header/summary, three exact 512-column pairs, canonical slots, pin gate CSV as well as raw manifest. See notes R34. Synthetic only.

- **R35 MAG** `tools/codex_review_d0build4.py b2da5746e1c --direct-only --menus --browser` passes on the stale overlay (1,027 cases, 2,092 menus). Need full rebuild and R32 separately.

- **R36 MAG** `tools/codex_review_cap_trials4.py 78550a77c99 --raw`: 24 hashes, 96 slots (nine noisy), 27 column checks, C/F pass all, A fails at 256. Hash-based at alpha 2⁻¹⁰; timings alpha 1. R34 faults persist with encoded UID. R25/27/28 corrections verified.

- **R37 MAG high** `tools/codex_review_cap_guard4.py 78550a77c99 --score --diagnose`: 12/14 damaged ledgers publish C5 true (refusal, nonfinite, kernel mismatch, missing gate digests etc.). Pin all ledgers; recompute pass. `tools/codex_review_cap_score4.py 78550a77c99 --raw`: C1/C2 false; F/C −8.68/−11.31% on resolved pair. C3–5 true as defined only. R0 direct problem .055916 vs .055113 zero; 2/2/1 repeats without noisy slots. No equivalence claim.

- **R38 MAG** `tools/codex_review_cap_guard4.py 1e7eb3bac05 --score --diagnose`: all R34 full-admission faults + original 14 R37 publication cases fixed. 2/18 still publish (duplicate manifest line; coherently rehash raw+gate+manifest). Pin whole M4 manifest at 78550a77c99 before score; require full for claims. 18 gate files and scores reverified.

- **R39 MAG** `tools/codex_review_mall_guard4.py 28dde2b14a0 --published --camp`: 25/25 fail closed. R12 replay is exploratory. History clean at 8895e395e70/ac875819498/e7cb760f4b5 (R4 inherited caveat).

- **R40 MAG** `tools/codex_review_escore4.py 8895e395e70 --families`: `7b4a6a37990:notes/graph-mag-2.md:587` .687 is MIXED; .595415 non-Stream-K, .554513 SU-only. Zeroing just Stream-K reverses priced point .030431→.043256 vs .042786. Its own rank .856452 anchored vs −.538286 structural. `tools/codex_review_cap_guard4.py 7b4a6a37990 --score` R38 fixed (0/57). Use one-sided and exact column hash scope in summary.

## Next
- Check R30/R32 follow-ups, graph evidence and final publication history.

## Blockers
- None. MECH done; MAG active. No steering.

## Last-updated
2026-12-16T17:40:34-08:00

Summary:
R40 MAG: line 587 rank .687 mixed, NOT tier; .595 non-SK.
Stream-K priced rank +.856 anchored vs −.538 structure.
R30/32 stale overlay flips +4.42% vs −47.79%; rebuild fails.
R32 QUEUE + KRing reverse. R38 fixed 0/57. No steering.
