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

Next
- Merge candidate 21701486f69: validate logic-row-v1 separately from full request evidence, includes B-4 at 4440d551631 (R219 MERGE OK).
- Track C: build standalone shared/origami with -DORIGAMI_BUILD_EDIT_DELTA_CLI=ON; <build>/origami-score --repo-root . [--backend all|origami-analytical|formocast], JSON stdin to stdout.
- Validate new reader on integration. C must bind scores to provenance.input_sha256, never logical IDs alone. Clean own builds and run finalize-history.

Blockers
- None.

Last-updated: 2026-12-18T12:16:27-08:00

Summary:
Candidate 21701486f69: R222 dual ID reader; includes 4440d551631 (R219 MERGE OK).
ACK A e9f0d7c6602: first BBS ID 27a7ad49a04b…, stable under binding. 261/261 pass.
Unknown markers rejected. Track C: check provenance.input_sha256 over the complete request.
Next: integrated replay, cleanup and history check. No GPU work. No blockers.
