Phase: BENCH

Done:
- Confirmed clean session branch and read both parity specs and project decisions.
- Read guidance, merged evidence, review and upstream context. No review correction tagged to this session. Fold rounds 15/17 into new gates.
- Froze a full-tile K-address ring on six pins; predictions and strict protocol in notes/codex-col-parity.md. No peer design read.
- Pushed prediction freeze 7bbfe913e27 before implementation. Added tools/col_ring generator overlay, manifest, build and client. Guard math passed 7104 phase/limit transitions. Host and client compile.
- 6a62488a359 built. Repeated CPU baseline identical; six of 820 assembly files changed. Linked main loops −30 instructions per two steps and unchanged resources. No steering or tagged review correction at this checkpoint.
- 30 library probes and 360 replay gates passed. C and ring agree on all bytes; baseline fails columns on 9/10 as expected. One strict teardown-warning format issue isolated and full gate reacquired.

Next:
- Acquire the fixed 32 short locks and mutate the evidence reader; compare with the other committed design once available.

Blockers:
- None. No steering file present.

Last-updated: 2026-12-16T06:14:49-08:00

Summary:
- Prediction 7bbfe913e27: fold 18 scalar descriptor operations into four on guarded full tiles.
- Six changed symbols verified, 30 library probes matched exact UID, grid and packets.
- 10/10 ring and current column gates pass, 9/10 ordinary A controls break columns.
- Next: 256 complete paired blocks and evidence mutations. No timing verdict yet.
