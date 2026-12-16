Phase: BENCH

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

Next:
- Finish 27 timing batches, verify and archive. Emit graph records and compare to the independent design when available.

Blockers:
- None. No peer design published yet.

Last-updated: 2026-12-16T06:28:14-08:00

Summary:
- Ring: 256/256 strict blocks and 10/10 bitwise column gates. No general parity.
- gate128 C/A +0.037% within null SD 0.152%; ring −0.137% [−0.164,−0.080].
- FP8 repairs +1.77…1.82%, kv8192 +5.40% with high null. Address issue model refuted.
- Placement: 9/9 matched-order gates passed. Timing now; graph/edits records next per 06:20 steering.
