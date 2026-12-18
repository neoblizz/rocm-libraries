Phase: DONE

Done
- ACK R273–275 (14:05:09 PST): review-13 reproduced the full census (all 11 files) and accepted the prediction freeze e9fafa6d05f after regenerating both digests, the lane records and both queues. This is a forecast gate only, not timing clearance. E3: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
- F1.1 completed on the clean pin 32a5273a57d. First forecast 14:00:11–14:00:56 PST after the preregistration and F7 pushes. Seeds 13/37, three/four workers, all nine files byte-identical. Manifest 08dd957c02e4c838f0d9d2a73d00ceda284ca606069f89274c7bbb89462684bc; ordered plans 40695a048c53…, full scores d0ba7c798036…. Status: 384 numeric unvalidated Formocast, 16 abstentions (13 sentinel, 3 XCC), 400 stock abstentions. Endpoint arithmetic and both 400-permutations checked independently. No measurements.
- ACK 13:56:43 F1.1 assignment, 13:57:57 F7, R269 and R270–272. Verified 87f6e2af45a and 82d6a777a24 on the steering branch before scoring. Sample and preregistration gated, NO device clearance. Incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
- Masked integrated run: 261 CTests, 159 A/C tests, four real CLI cases passed. No post-score edits to either preregistration document. Removed temporary builds and detached snapshots.
- Track C archive cross-check via sk11/fresh.py:prior,cache: 400/400 UIDs map to one main image each but archived indices differ on rows 95,106,123,177,196,248,332,358. Do not guess the loaded index. 273 GA3 and 127 GA2 by archived recipe, not device observations.
- Score-blind draw 1d48cba7d55 before any predictions: 35,595,928 keys → 4,980,096 structural → 61,390 unexposed candidates in 541 alias components. 400 distinct components (84 files, max 20, 83 FNUZ outputs), eight lanes of 50. All 400 unspecialized integrated plans, WorkspaceCheck and bench keys/arm diffs passed twice.
- Independent full integrated census and replay reproduced all 11 JSON files byte-for-byte. 165 source records, 2,469 supplemental historical blobs. e3-sample.json index 8315ea5769e5… binds full digest 0b84e45eb0f9cec084df0064a5f945e1fcf5566bcfb361854b90dc44127f91e4. Explanation, CPU commands and Q1–3 draft in E3.md.
- ACK 13:38:16 steering: E3 proceeds as project-disjoint only, pinned 32a5273a57d, 304 CUs. Formocast audit: 228 explicit bytes plus four zeros, **not** the only tuning-like state; additional cache, split, store and occupancy rules in E3-formocast.md.
- ACK R262–264 and R267. Merged 32a5273a57d at a2ef98ca0e6 (A and C incl. R268). Gfx942 304 CUs required in every E3 key and device check. No new product edits.
- ACK R261 and 13:25:36 E3 assignment. R260 follow-up passed at A d8f0a96013f: 8/8 raw -1 E2 keys produce GSU 2 → 1, correct marker and workspace, numeric unvalidated Formocast predictions identical to the frozen controls; analytical abstains. Old reader priced 0/8. No device work.
- ACK R260 confirmation 13:21:29 and integration 13:22:04: steering merged 9946b06f8a9 at 9bab9e67132. Merged 576edb032b6 at 8c5f2a0e492; Origami identical to 4539530d2a8. Four real CLI cases passed again.
- Masked stable-ID probe: changed only derived evidence in 214 malformed variants of the same GSU 2 → 1 request. Both backends refused every variant, and the original result reproduced after restoring evidence.
- ACK R259/R260 13:20:36. R260 MERGE OK WITH FOLLOW-UPS for 4539530d2a8. Rebuilt eight E2 exact inputs with original -1 and checked source, solution, slot and exact digests. Original planner: 0/8 GSU candidates. No inference from device outcomes.
- Compared original and new readers on 72 gfx942 Equality plans. All 17,422 score rows byte-identical (including existing refusals); only the adapter source stamp changes in each scores document.
- AUTO-GSU candidate 4539530d2a8 pushed. The new valid addition and removal tests failed before the change, then matched their explicit endpoints exactly. Invalid evidence returns unsupported with null numbers on both backends.
- Masked Release 261/261, A+C 129/129 and 4/4 real logic; hooks, Black 25.12 and Ruff F passed. No new develop commits in scope. No harness database set. No assembly change.
- Clean M3 BBS at 4539530d2a8: seeds 13/37 byte-identical per scorer; candidate report cbc21e7b03b4…. Identical candidates including scores vs original (67192784be37…). Across binaries only scorer_source_hash and its two dependent digests differ; never pin a stale source stamp.
- ACK 13:09:57 relaunch, R237–239 and R246–248. Reopened from 7254033d408 at reviewed integration 04ea93860a3. Only the Track B reader, tests, docs and this track's records are in scope. Merge-only, masked CPU, review-13 gate.
- Track B reviewed, pushed to pt/p13-origami and integrated via be1bb88d8b0 (R227/R230). Product ed8b45d3883 and this branch have identical shared/origami trees. Usage and evidence: shared/origami/README.md and polymorphic-tensile/notes/codex-p13-origami.md.
- ACK 11:07, 11:31, 11:40, 11:43 and 11:48 steering: standalone CPU builds, reviewed candidates, merge integration, no rebasing merges. Prior replayed commits retained as instructed. All build/install trees and temporary source archives removed.
- M1: default-off C++ registry, estimation and Formocast pass-through, deterministic optgraph.edits/1 to optgraph.scores/1. ACK R183/R184/R188/R190/R193/R194/R196: wave geometry, exact positional identity, duplicate and empty inputs covered.
- M2: ACK 11:51 B-1 to B-6 and R200–202/R207/R214/R216/R217/R219. B-1 at 97627207f3e refuses ignored stock overrides instead of fake zeros. B-2 at 03e20fb8396 bounds malformed launches. B-3/5/6 at 6cd15ff6f78 guard reductions, closure and fallbacks. B-4 at 4440d551631 records model, hardware and input provenance.
- ACK R222/R226/R227: separate logical IDs from full-input proof (21701486f69). 72 live gfx942 Equality plans, 8,711 distinct edit IDs, no errors in 17,422 rows. Stock abstained on all edits. Formocast 5,735 OK and 2,976 unsupported. 175 null-buffer slots include two unreferenced; 173 gave 197 refused additions. No accuracy claim.
- M3: ACK R228/R229/R230 and 12:16/12:21/12:22 merges. Clean ed8b45d3883 A → B → C mock dry run: identical per-scheme BBS reports across two seeds (legacy 2e838a6db1d2…, logical c35122f0420a…). Full plan digests matched. Four unvalidated forecasts, three previews, zero verifications or emitted rows. Both stale binding variants refused.
- Masked CPU checks: Release 261/261, static OLC-off 235/235, C++-only 234/234 and installed consumer, default-off 253/253, UBSan 18 CLI cases, 107 A/C pytest cases. Pre-commit, formatting and diff checks passed.
- ACK 12:18 and 12:30 D37: E1b had no verdict. Steering reports E1c PASS 265/272 at frozen verifier a205a691ac7. No pool access, HOLDs, GPU measurements or device claims by this track.
- Both origin/polymorphic-tensile e08c461685e and integration 32a5273a57d are ancestors of pt/p13-origami. finalize-history.sh codex-p13-origami output before this status-only commit (label uses the session name):
pt/codex-p13-origami tip=2732285a43b contains_old_base=no host_hits_in_history=0

Next
- No remaining Track B work. Product candidate 4539530d2a8 integrated via 9bab9e67132, R260 follow-up closed at R262. F1.1 candidate e9fafa6d05f1a4d1c283aa5f12fb5988616397c0 pushed at 14:02:28 PST, accepted at R275. Replay: E3-2026-12-18-forecasts.md.
- Steering and C: the prediction manifest binds through F7 at 82d6a777a24. Bind F8 at b505aa932f0 in the separate run freeze. Protocol, installed identities and timing require separate clearance. No substitutions.

Blockers
- No blocker under the 13:38:16 bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown. No claims about upstream fit separation.

Last-updated: 2026-12-18T14:06:21-08:00

Summary:
AutoGSU 4539530d2a8 integrated. 8/8 unspecialized E2 priced; 17,422 explicit score rows byte-identical.
R275 accepted forecasts e9fafa6d05f: 384 unvalidated Formocast numbers, 16 abstentions; stock abstained on all 400.
Masked CPU only. History clean. Steering/C: bind F8 in the run freeze. No timing clearance.
Claim: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
