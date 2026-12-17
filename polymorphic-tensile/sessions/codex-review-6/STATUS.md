Phase: DONE
Done: R53 verified all four DONE: demand 5d07f81ac35, splitx e8ba747ad7d, steering 68ed0628b21, K-start bc5d056d9cf. 22:06 and 23:54 acknowledged. All 42 review items verified, resolved or accepted. Paths relative to polymorphic-tensile/.
Verdict and CPU replays: notes/codex-review-6.md:R13–14,R19–24,R30–45,R49–53; graph/edits/codex-review-6-admission.json:measured_delta. No new GPU work, retuning, substitution or product change.

1. VERIFIED A, K, L, P GEMMs (R19–24, R35–41, R49–50): authorization, UTC, source/image, plan and freeze digests; limitations #18,26,40. Git order alone is publication order.
2. VERIFIED registered UIDs, symbols, cross-panel and release aliases (R8, R16–17, R26, R30–33); L limitation #28. R23/R41/R43/R51 checked published paired UIDs and problems including rank, median absolute log error vs zero and resolution on A/K/L/P.

3. RESOLVED scope: gfx942 primary, separate gfx1201 split replication, remote probe counters only; no transfer of fitted prices. R10/R19–24/R29–40/R49–50 verified serialized mapping and actual launch words (XCC, group, WGM, GSU, stagger), not name inference.
4. RESOLVED steering T2.0: explicit APPROVED pin required, no timing on silence.
5. RESOLVED steering T2.0: F exclusions 89 indices, plus eight actual F kernels.

6. RESOLVED original malformed-record witnesses: T3 checker passed 5/5 incl. truncation and duplicate UID. Release consistency follow-up 12.
7. RESOLVED original missing 40 group problems and counter symbols: tools/codex_review_history6.py --steering 00c791264f8 finds zero missing symbols/problems. Remaining 21 gfx942 UIDs and 12 macros under 8.

8. RESOLVED T5.1: withdraw different-edit exception, add 45 shipped P2 UIDs; tools/codex_review_history6.py --steering 197e589ca2c reports no missing keys.

9. RESOLVED A2a: hash exact regular counter collection under lock and verify at capture and reduction.
10. RESOLVED A2a: 4/4 tests, independent wrong-symbol, ID-gap, mixed-agent and partial-counter witnesses rejected.
11. RESOLVED A2a: prelaunch busy distinguished, registration ancestry and acquisition end bounded by publication. R13 verified actual receipts, subject to #18.
12. RESOLVED T5.2: one-to-one crosswalk and macro consistency; exclusion screen only. 7/7 tests, 0 hits on B1.
13. ACCEPTED B2/B12: 31 local UIDs / 28 bodies planned, 26/25 complete. R43 verified text sensitivity. R51 verified primary 25/25 planned, 20/20 complete UIDs/bodies.

14. RESOLVED A d859f365852: quarantine bad service counters. Reproduced on R7 fixtures and 6/6 tests.
15. RESOLVED: paired attempts checked at acquisition and reduction (cc8ef31e978), 35/35 tests passed.

16. ACCEPTED: only 119 exceeds 256 MiB padded, all four status-3 cases violate 128 MiB logical cap. R20/R23 verify T7's 8 + 34 amendment, four status refusals retained.

17. RESOLVED T8: code pin a8dad317c11 and design pin 1d8c067bffa separately recorded. R20/R23 verify the amendment receipts.

18. ACCEPTED limitation T11/T45: later remote lag about 52 s, so A2d sequence consistent with approval but not independently proven. No rerun. GEMM approval SHA, UTC and clock brackets verified except #26 refusal.
19. RESOLVED at aca60f12180: 10/10 tests, malformed metadata refused, all real rows pass, constants still 0ffc8e2c33f8.

20. RESOLVED at e7fe9b1a494: validate.py:pairs,validate_pair rejects all three R16 cases. R23 actual replay: 109/109 match.
21. RESOLVED T13/B7: 17 prices + 4 refusals + 4 pending. Untimed cutoff met. R24/R27: P preserved all 50 L prices and six refusals, only four new prices, separate T16/T18 approvals.
22. ACCEPTED T16/A8b: non-causal contrast, report group floors and resolved fractions, 109 priced timings only.

23. RESOLVED T19.0: K=32–19536; excess variation noncausal. Constants specs or registered independent microprobe only.

24. RESOLVED K1/K4/K5/K7/K8: matched contrasts and signed transfer frozen before timing. Both rates null by rule. T36 authority and dated attempts verified.
25. RESOLVED K5/K6c: all A/B/probe registrations and aliases excluded. 19 planned, 10 admitted, 9 not acquired (proof checked). No replacements.

26. RESOLVED B29/B30: exact approved B16 overlay, B15 digest 4c22540fd8ae… refused unchanged; 11 bare + 9 scheduled accepted. R50: 41/41 malformed variants rejected. R51: index 42 priced without outcome, under 3/4, overall 20/25 in score and graph.

27. RESOLVED 8639bc7ab58: 9 tests pass, R28 contradictory body and macro both rejected, legitimate reuse and alias controls pass.

28. ACCEPTED T26/B21: proxy 4034 → 4119. Full L descriptive only. Frozen B12 intact, no replacement. Replayed both local masks incl. four-case macro. No P hit. K5 joins aliases first.

29. RESOLVED K5: admission.py:preflight on dispatch.py panel path. 19 pass; strict numeric launch UID/index rejects 8 mutations. No pinned K3 mismatch or retime.

30. RESOLVED T28/K5a: measured floors, original 4/8 vs either S axis 5/8 corrected.

31. RESOLVED T29: only kstart=ext forced by null rates. R39 verified the wider tie at the native frozen endpoints.

32. RESOLVED T31/K6b: first workstation opening, whole lane. T32 supersedes cutoff on transport stop. R38 verified nine not acquired, preserving 19.

33. RESOLVED T34: estimates corrected; no approval reconstructed. K6c proof uses actual brackets and no-attempt inventories.

34. RESOLVED B26/B28: 128 tests pass. R39 193/60 refused; +2.000001 s boundary passes and one extra µs fails. Actual 35.667229 s lower bound in 38 s. See 40.

35. RESOLVED T39: modeled maximum unchanged at these 20 endpoints, not a hardware or structural assertion.

36. RESOLVED T43 and 8834589e307: registered arm vs zero, only P UID all-minus-zero confirmatory for B. Two USO panels tie at frozen endpoints. P is a separate third panel.

37. RESOLVED T43: B USO1 gates include GSU2/4, both axes: gfx942 17+4, gfx1201 27+6. No OFF vs ON isolation at g>1.

38. RESOLVED T43: orphaning is a hypothesis for B. Terminal failure, zero files, no attempt. K transport stop separate.

39. RESOLVED T43: future screen includes K1/K5 (8+19 planned, including 9 not acquired) and release aliases including B20 beyond ledger 5.

40. RESOLVED B29/T45: opening/closing clock offsets disjoint on 9/9 scheduled and 4/11 bare (scheduled index 34 gap 1.525582 s). No constant correction. B26 checks job plausibility, not synchronization. Per-exchange order and HIP event timing stand. No exclusion, repair or rerun.

41. RESOLVED T48: every signed latency change underpredicted by more than its floor. Index 97 overstates absolute size; 95 matches absolute size within floor but misses direction. Registered hits 0/20 unchanged.

42. RESOLVED T48: underfill is a proposed test of missed g4 forecasts, not the only possible test of a split win. No speedup on measured support; g4 and underfill coincide on P.

Finalization: orchestration/finalize-history.sh codex-review-6: pt/codex-review-6 tip=50b8dd68088 contains_old_base=no host_hits_in_history=0
Current origin/polymorphic-tensile bc5d056d9cf verified as an ancestor. R53 and all deliverables pushed. 128 archived CPU tests and four independent scorer tests passed; 252 primary and 180 parallel score comparisons agreed.
Next: None. Retain the same incumbent; these results do not establish parity or justify enabling a split.
Blockers: None.
Last-updated: 2026-12-17T03:18:28-08:00

Summary:
R53 all four targets DONE; 42 checks closed. History clean.
MI300X split 20/25: UID gap −.151747 [−.403852,−.076808], rank .932.
All slower (+46.81% median), 18 signs, 0 within floor. No enablement.
Demand 109/111 and K 10/19 tie zero, not parity. gfx1201 descriptive only.
