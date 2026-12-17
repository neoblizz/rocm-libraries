Phase: RESEARCH

## Done
- **Steering acknowledged** at R45 publication: MECH closed after merge check, add `pt/codex-struct` (STRUCT) alongside MAG. R46 protocol `notes/codex-review-4.md:R46` at spec `cbc30b578f0`. The R45 no-steering footer is superseded.
- CPU-only R0 protocol `417ebf5fd88`; `notes/codex-review-4.md`, seven `graph/edits/codex-review-4-*.json`. All predecessor tools retained. No timing, GPU/SSH, search, substitution or product changes by reviewer.
- **Verdict:** guarded same-incumbent checks only. No general magnitude, parity or USO guarantee. No search found in either published procedure. Forecast vs retrospective chronology, masks, bootstrap, proxy and admission caveats below.
- **MAG E** R27–29 `tools/codex_review_escore4.py 8895e395e70 --sensitivity --reliability`: 1,220 forecasts, 396 panels/180 CIs. 305/145 disjoint by own keys, not globally blind: four peer K12 rows, cap previously read, 87 indices absent plus nine nonnumeric, 80 pooled floors. Rank .387/.274 below .549. Priced 102/68 incl 44 zeros, .03043 vs .04279, both CIs include 0. R10 secondary anchored only. GRID_FILL changes 0/1,220; LOPO conditional (R27/28 corrected).
- **MAG R40 correction** `tools/codex_review_escore4.py 8895e395e70 --families`: `7b4a6a37990:notes/graph-mag-2.md:587` .687 is mixed, .595415 non-Stream-K, .554513 SU-only. Zeroing only Stream-K reverses priced point .030431→.043256 vs .042786. Its own rank .856452 anchored vs −.538286 structural.
- **MAG M1** R12/15/39: 19/22, no tier magnitude gain vs flat, 18 prior pins. Memory-only `805781784a8` lacks earlier forecast: exploratory. `tools/codex_review_mall_guard4.py 28dde2b14a0 --published --camp` 25/25 faults closed.
- **Both M2** R23–26: 528 slots, 8/11 retained. `tools/codex_review_fill_guard4.py b2da5746e1c` R25 closed. Matched 33 forecasts/6 sign conflicts; MECH explicit projection 5e8aad9d9e8 after six starts, prior-rule replay. `tools/codex_review_fill_cross4.py 8bf40fa2e9a ac875819498`: 240 CIs; MECH .18513 vs WGP .20106 vs zero .19338 unresolved. Equal kernel weighting reverses sign. 10591 g2 short minus long K +.98 to +3.94 pp implied vs −18.41 observed.
- **Both M3** R14/16/18–24: 40 incl 10 validation skips diagnostic only. MAG pass/pass 30 primary A, stricter 28 chooses B/closes P. Save stricter folds; use source at result commit with CONST2_SHA/CONST_PP_SHA unset. `tools/codex_review_skpass4.py 741559b4631 --geometry` 600/600 changes match, not launch captures. MECH S win only 3 problems/2 kernels. 14/14 fan-in counts, 51/51 invalid args refused; 104 fails without transfers, unit cost incompatible 116/117.
- **MECH** R6–11/22 evidence faults repaired. `tools/codex_review_mech4.py 289cdc640bd --raw`: 67 prices, 43 measured, 80 CIs; split .19978 vs .12107 zero; S+P .32885 vs .16441, unresolved. No matched P3 MIDs in E.
- **MAG M4** R33–38/40 `tools/codex_review_cap_score4.py 7b4a6a37990 --raw`: 24 hashes, 96 slots (nine noisy), 27 column gates. F/C −8.68/−11.31% on resolved pair, both signs wrong. C4 one-sided, NOT equivalence. C/F pass 512 column hashes at gate alpha only; A first diff 256. `tools/codex_review_cap_guard4.py 7b4a6a37990 --score` R38 closed (0/57).
- **MAG D0 open** R30–32/35 `tools/codex_review_d0build4.py 3bf087d08f2 --diagnose --browser`: stale 81/210 vs 83/216, rebuild exits 2 on historical retro-option-b touched list. `tools/codex_review_structure4.py 3bf087d08f2 --diagnose`: 10591 g2 K11008 +4.421 vs rebuilt −47.789%; 27/54 queue toggles omit QUEUE, reverse KRing falsely complete. Commit rebuilt overlay; validate history separately; retest both without --diagnose. E score pin holds; bind generator and receipt too (R30).
- **Publication** R41 `tools/codex_review_pub4.py --records --strict --history --tips 7b4a6a37990 ac875819498 8626c43d34d`: 23 changed edit records, all links resolve on expected refs. Clean session deltas. R4 inherited endpoint in project AGENTS.md:47 and CLAUDE.md:47 plus five older home-path blobs; no rewrite by reviewer. No published evidence of prohibited compute, not certification of private execution.

- **R42 MAG** `tools/codex_review_d0build4.py 7b4a6a37990 --guards --diagnose`: 1/7 malformed inputs renders. `tools/graph_viz/generate.py:Inputs.verify_evidence` takes last digest for a duplicate file. Require uniqueness before building dict; retest without --diagnose. No evidence the published pins are damaged.

- **R43 MAG** `tools/codex_review_escore4.py 7b4a6a37990 --anchors`: 17 references trace to incumbent A, not edited time. 11 acquisitions, 10 problems (gfx942 128×128×640 in two runs); structural minus anchored problem CI [−.01434,+.34853]. Rank reversal is not a magnitude guarantee.

- **R44 MAG** `tools/codex_review_structure4.py 7b4a6a37990 --cycles --diagnose`: all 54 structural log identities hold; 27 forward and 27 reverse incremental receipts omit queue provenance. Keep prices unchanged in fix.

- **R45 MAG** `tools/codex_review_structure4.py 7b4a6a37990 --cycles --cut --diagnose`: removing QUEUE_ATOMIC→TIME nulls all 27 incremental prices as expected; all 27 direct S/A still link the removed edge. Separate cut from live IDs in `_structured`.

- **R46 MECH final** `ac875819498` merged unchanged in `9d9d52d31e7`, 107 blobs clean, all 14 pins reachable on shared/MAG origins. Closed. R26 negative stands.

- **R47 STRUCT preflight** `tools/codex_review_struct4.py 7b4a6a37990 --list`: M1 22/7 pins; M2 11/9 plus 5 probe-only attempts; M3 10/5 tiles; M4 three observed 10555. Check BOTH pin and macro key, see R47. 32 archived replay commands finished; E guard diagnostic is not closure.

- **R48 STRUCT** spec deliverable 3: `graph/schema-v2.md:1` and `tools/graph_viz/generate.py:V2` require graph-v2/3. Schema 2 refers to param-graph.json on MAG. Do not downgrade. `tools/codex_review_pub4.py --active` for new scope.

- **R49 MAG** `65a93e8692b:notes/graph-mag-2.md:506,590` R40/43 corrected. M4 record adds only `evidence_scope`; score + record regenerate exactly, 0/57 damaged controls. Use same narrow wording in final summary.

- **R50 STRUCT** `tools/codex_review_struct4.py 65a93e8692b --archive --reservations 056a9856db3`: ID 10580/10450 and 11 tests all distinct in local metadata; no known alias with MAG, including prior ID, M2 probes and E. Reservation only. Across the 893-row legacy frame, no kernel key is wholly unexposed to both MAG ID and E.

- **R51 both** `tools/codex_review_struct4.py 346ddd09c3a --registry --reservations 056a9856db3`: union agrees (196 attempts). MAG `graph-mag2-sets.json:3848,3876` 210 retained but skipped validation on both arms. Keep excluded, label group attempted or add fit flag. Old primary fit already excludes 210; no score change. UID lists incomplete by design; also check pins + tiles.

- **R52 MAG** `5318d6bf017` D0 closed: `tools/codex_review_structure4.py 5318d6bf017 --cycles --cut --compare e85d26a48c5`, `tools/codex_review_d0build4.py 5318d6bf017 --browser` and `--guards` pass. Rebuilt and direct −47.789463% for the witness, 1,026 old prices unchanged, 21 viewer tests; all menus match. Not a magnitude result. `34a55cd11db` R51 fixed (21+9 eligible), 23/23 inputs refused.

- **R53 STRUCT** prospective checks `notes/codex-review-4.md:R53`, registration `29b3a5e09e4`, corrected control `0cb92e8c984`. Test against own reference, not shipped. Keep both primary and all-valid, report pin dependence. No new timings in that diff.

- **R54 STRUCT action** `tools/codex_review_struct_panel4.py 0cb92e8c984 --guards`: git-only `panel.py:read_pins` accepts 6/12 damaged panels incl empty UID. `--release` and `topology.binding()` each refuse 12/12. Document and use `binding()` on every path, not bare `read_pins`; keep registration immutable. No original-panel error. All 25 ID/test keys clear; 10431/10495/10501 cross under/full; just two cap test pins. Both topology denominators match (D4 −47.797135% vs clamp).

## Next
- STRUCT publication order, ID and held-out problem/family CIs. MAG final publication check.

## Blockers
- None. MAG and STRUCT in scope.

## Last-updated
2026-12-16T18:12:33-08:00

Summary:
R54 STRUCT: use topology.binding, not git-only read_pins.
25 shapes clear; two cap pins. D4 −47.797135% vs clamp.
R46 steering acknowledged; MECH merged, MAG + STRUCT.
Numerical reproducibility is not magnitude validation.
