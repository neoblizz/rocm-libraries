Phase: DONE

Done:
- Confirmed clean session branch and read both parity specs and project decisions.
- Read guidance, merged evidence, review and upstream context. No review correction tagged to this session. Fold rounds 15/17 into new gates.
- Froze a full-tile K-address ring on six pins; predictions and strict protocol in notes/codex-col-parity.md. No peer design read.
- Pushed prediction freeze 7bbfe913e27 before implementation. Added tools/col_ring generator overlay, manifest, build and client. Guard math passed 7104 phase/limit transitions. Host and client compile.
- 6a62488a359 built. Repeated CPU baseline identical; six of 820 assembly files changed. Linked main loops −30 instructions per two steps and unchanged resources. No steering or tagged review correction at this checkpoint.
- 30 library probes and 360 replay gates passed. C and ring agree on all bytes; baseline fails columns on 9/10 as expected. One strict teardown-warning format issue isolated and full gate reacquired.
- f9bd6d5c2b6: acquired 256/256 blocks, 2048 slots. No dropped frames. Raw and published reducers and mutation tests pass. Results contradict the exposure model. No peer design yet at the last check.
- Primary result 86d25580d3a pushed. Froze one follow-up on the WGM issue-sequence edge and a matched-order validation control. No peer design read; local branch still at common base.
- 69643e459ce follow-up: all 1888 scheduled groups covered once. Exactly eight setup instructions added on five symbols; loop bodies and resources unchanged. Original archive replay passes.
- Acknowledged 06:20 PST steering (4c9fb1784e3): the graph is the deliverable. Will publish per-edit, per-regime graph records under graph/edits/codex-col-parity-*.json, including the failed forecasts.
- bbcaa6b1502: 27/27 square probes and 324/324 replay gates. A fails column equivalence on all nine; F and T pass and agree on every output byte. Began frozen timing under short locks.
- 216/216 square blocks, 1,728 slots, no drops. Two idle refusals before work; resumed only missing batches. Both panels revalidate from raw and git. WGM-order sufficiency refuted. No general parity.
- Graph records graph/edits/codex-col-parity-{ring,band,square}.json: 10+9+9 rows, cell evidence spans and checked frozen predictions. Reuse shared slots only once. No tagged correction yet.
- Acknowledged 06:29 PST steering (85cccfff5a5) authorizing a separate fork-only patch series. Plan pt/handoff-col-band-cap + graph/patterns/col-band-cap.json. No general enable or new tuning.
- Compared both forecasts to peer 908e3dc289a/d8dfa72072e only after 01bbefa9c74. Independent F/E1 overlap on over-spread pins, not cost models. Added graph/patterns/col-band-cap.json with paired and historical effects separated.
- Acknowledged 06:39 reviewer steering. Reproduced 6/32 adverse accepts on EACH old panel; 0/32 after exact reference, disjoint extents, float event, digest and external provenance checks. Biggate512 T/N unresolved; F/N remains a tie. Seven portable and eight local tests pass per panel.
- Built a separate host and CPU coverage target. Predeclared direct library packet/byte transfer checks on three guarded cells and three fallbacks, no further timing.
- Pushed pt/handoff-col-band-cap on the fork: c2208e89851 implementation, 63e38335903 test, 6a55be3ebd7 handoff. The new regression is red on the original, 31/31 host tests green on the patch. No device code changes.
- 18/18 direct library calls across three guarded and three fallback shapes agree with archived words and full output digests, including repeated columns (no fixed stagger). Report, provenance and mutation checks pass: 8 portable / 9 local per panel. Review closed at 565a7044fb6 in e390151a453.
- Replayed both panels, graph records, host transfers and reviewer negatives from a fresh git archive. Ruff, shell syntax, changed C++ format and diff checks pass. No full CI. Both branches synchronized; current base 2ee83fea517 is an ancestor. All three steering entries acknowledged.
- Finalize-history output: pt/codex-col-parity tip=576925e160a contains_old_base=no host_hits_in_history=0

Next:
- None for this session. Keep deployment limited to review: four noisy repairs and a clear kv8192 residual are not evidence of general parity.

Blockers:
- None.

Last-updated: 2026-12-16T06:49:43-08:00

Summary:
- 472 complete blocks; 19/19 edited bitwise gates. gate128 already column-safe, +0.037% vs SU-on.
- Host cap on 10555: gate512 −1.480%, bigq512 −1.297%, biggate512 +0.034% [−0.695,+0.435] ties.
- No universal parity: transpose still +3.453% at kv8192; other four real repairs too noisy. No retuning.
- pt/handoff-col-band-cap 6a55be3ebd7: 31 tests, 18 probes. Graph edits, pattern, comparison and reviewer fixes pushed.
