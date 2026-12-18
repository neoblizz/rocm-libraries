Phase: WRITEUP

Done
- Track B on pt/p13-origami from bc8f6349532. M1 API, registry and adapter integrated. ACK 11:07, 11:31, 11:40, 11:43 and 11:48 steering: targeted CPU builds, one reviewed candidate, merge integration, fast-forward pushes only. Retained replayed commits as directed.
- ACK R183/R184/R188/R190/R193/R194/R196: wave geometry, duplicate keys, empty-plan validation and positional row identity. Integrated M1 mock report matched independent review.
- ACK 11:51 B-1 through B-6, R200–202/R207/R214/R216: B-1 at 97627207f3e rejects ignored stock overrides with null scores. B-2 at 03e20fb8396 bounds malformed descriptors. B-3/5/6 at 6cd15ff6f78 guard closure, reductions, approximations and input validation.
- ACK R217: merged 0862701f84d at b243a33cbce. ACK R219 MERGE OK for B-4 at 4440d551631: exact input, model, hardware and source provenance closes R202.
- M2 CPU: masked Release shared 261/261, Debug static OLC-off 235/235, default-off 253/253. UBSan 16 CLI tests and 17,422 score rows. No GPU work. See notes/codex-p13-origami.md.
- Corpus: 8,711 stock refusals. Formocast 5,735 OK, 2,976 unsupported. Confirmed 175 null accumulation slots; 173 referenced by 197 additions, two unreferenced. No reduction guessed.
- Candidate integration rehearsal at b243a33cbce: 81 masked A/C tests passed. Real BBS dry runs, two seeds, SHA-256 6e45acf36bde…; four unvalidated Formocast predictions, three previews, zero verifications or emissions. E1b no verdict; E1c outside this track.
- Cross-build B-4: byte-identical scores for all 72 plans. C++-only Release 234/234 with OLC and Python discovery off; installed consumer linked and ran.
- ACK R222. Reader 21701486f69 supports logic-row-v1 and legacy without marker. Real A e9f0d7c6602 BBS vector matches. Four plans with and without synthetic bindings: 0/4 stable vs 4/4 legacy IDs changed, both complete input digests changed. 261/261 CTests including 18 CLI cases.
- ACK 12:16 integration and R226/R227. Merged 30d00df08cd at aa287fee75c. M3 exact product fresh Release 261/261; two BBS mock reports 53faa06c747e…, no verification/emission. Dual reader: 105 A/C tests, static 235/235, 18 UBSan cases. Live stable-ID census: 8,711 distinct, 17,422 scores, counts unchanged.
- ACK 12:18 steering: E1c D37 running separately with verifier a205a691ac7. No pool access, HOLDs or contact with steering data. No verdict assumed.
- finalize-history.sh codex-p13-origami: pt/codex-p13-origami tip=aa287fee75c contains_old_base=no host_hits_in_history=0
- ACK R228/R229/R230, 12:21 merge. Fast-forwarded 2593c1b45b4 (B integrated via be1bb88d8b0), 261/261 and 105/105 masked. Clean BBS mock reports match b74c81a871e6…; unchanged candidates and queue. C 1bd15bf702e separately accepted all four live/file pairs and rejected crossed evidence both ways with exit 5.
- ACK 12:22 C integration: ed8b45d3883 merged at aa264bae0a8. Both reader schemes passed actual integrated two-seed BBS dry runs (legacy 2e838a6db1d2…, logical c35122f0420a…). Full plan digests match, three previews only. All 107 masked A/C tests passed.

Next
- Integrated candidate be1bb88d8b0 (R230 MERGE OK): complete opt-in B scorer with dual ID reader 21701486f69 and separate source/request provenance.
- Track C: build standalone shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON; <build>/origami-score --repo-root . [--backend all|origami-analytical|formocast], JSON stdin to stdout.
- Close out CPU work, remove own remaining builds and recheck final history. No B code awaiting integration.

Blockers
- None.

Last-updated: 2026-12-18T12:23:46-08:00

Summary:
Both readers integrated at ed8b45d3883; B reviewed and merged (R227/R230).
261/261 + 107/107 masked; identical BBS runs per scheme. No verification or emission.
Stable/legacy hashes c35122f0420a… / 2e838a6db1d2…. Stale variants rejected by C.
D37 reserved to steering. No GPU work. Cleanup and final history check next.
