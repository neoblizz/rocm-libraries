Phase: BUILD

Done:
- E3 launcher and offline replay draft. Python 3.12 masked D37 dry run: all 272 journals and 2,720 commands matched a205a691ac7 apart from validated receipt checksum, receipt link and dispersion_log. Digests in notes. 143 masked tests passed; synthetic refused lane counted (no abort); failed slot terminal.
- E3 guard CPU tests: 15 passed. First attempt plus two retries (1 s, 2 s) on ambiguous ownership only. Busy, malformed and timed-out probes refuse. Checks HIP architecture, CUs, bus, PCI IDs, VBIOS, SKU, clocks and cap. No live probes or timing.
- E3 incident: lane-1.log line 5 preserves only the generic KFD refusal; ptpool.sh discards raw --showpidgpus output. No PID or specific parse branch recoverable. Built e3_device.cpp masked; link-only passed and masked live request rejected before HIP.
- ACK 13:38:16: E2 closed at 2e4a2e3c81a; reopening for E3 CPU-only protocol. Product integration 32a5273a57d already merged at d511b79811d. No pool run or live device access authorized.
- Final integration 32a5273a57d (steering 13:35; A e1980cbd111, C 36c0211ab3a) merged back in d511b79811d and pushed to pt/p13-cli. Product trees identical. Masked 190 tests, 4 real CLI cases, native overlay, 43/43 store, and 88/88 C tests each on 3.10 and 3.11 passed. FNUZ and SD replay digests unchanged. Pre-commit passed on all 21 scoped files. Local build and planner scratch copies removed.
- Finalize-history output (session label, actual branch pt/p13-cli): pt/codex-p13-cli tip=d511b79811d contains_old_base=no host_hits_in_history=0
- Current origin/polymorphic-tensile e08c461685e is an ancestor. All deliverables pushed; E2 evidence and historical bundles preserved.
- E2 one-shot complete. ACK 12:43 relaunch, 12:47 A1, 12:58 scope and R249–259. R257 gate d527b172fe9, steering relay 13:14:37. Frozen SHA-256 a3a22754d1d02d1b20562c466b274798e00e8cf560124e0b7eb912d3340183d8. 6/6 preimages equal e08c461685e, 6/6 patched equal 04ea93860a3; masked host + bench build, 165-file CMake pin and both loader checks passed.
- Apply only: the planner input specializes auto → 2 for eight exact incumbents; the installed logic is unchanged. At 04ea93860a3 the stock path covers 0/113 E1c wins (81 FNUZ outputs, 32 other auto splits). No substitution, retuning, stock end-to-end or speedup claim.
- Observations at a738b42acd2. ACK R258–259 + steering 13:19:14: written predicate met (7/8 emitted, 7/7 controls passed); aggregate e2_replay.py:replay aborts on lane 1 exit 1, NOT an unqualified frozen PASS. Index 137 refused before bench (unknown KFD ownership); no retry, replacement or bundle edits.
- Seven public C++ no-tuning launches applied GSU 1 on the incumbent; bare/off/damaged/foreign controls ran auto at GSU 2. Pinned replay: 70 slots, 42 controls, 35 descriptive timings, 1,862 dispatches. Private evidence ~/pt-data/codex-p13-cli/e2/evidence. All 737 pool files match; removed own pool build and source copies only.
- ACK 13:05:14 FNUZ and 13:19:14 sd_log assignments. R263, R265–266 MERGE OK: 5c94e23125e admits gfx942 FNUZ outputs, db4c5c93fbe pins log variance rounding. Both native opt-in states checked; 1,580 archived listings passed. D37 272/272 and E2 7/7 exact across Python 3.10/3.11/3.12; emitted caches byte-identical. All last-bit differences documented in notes/codex-p13-cli.md.
- ACK 13:22:04 merge of 576edb032b6 in 751d7caed15, R260–262, R264 and R267–268. Separate R264 guard ad48d216745 MERGE OK. AutoGSU keys require gfx942/304 on verify and emit; operators still check live devices. Masked 167 + 4 real CLI, 43 existing store and native CSV passed on this base. No C++ library changes after E2.
- Combined candidate check (A d8f0a96013f, B 576edb032b6, C ad48d216745): all 272 full keys and 2,720 argv match at 304 CUs. At 228, 269/269 auto edits refused, 3/3 explicit unchanged. R267–268: 113/113 exposed wins plannable and admissible; additions 21,87 require opt-in. CPU coverage only.
- Track C M1–M3 closed at 36f5ee448a7 (R178–248, agreement through 04ea93860a3). ACK initial disk and ownership extensions, merge-only history and E1b no verdict. D37 frozen a205a691ac7: 265/272 sign agreement on exposed rows. Earlier gate log and sanitized-test caveat in notes and 36f5ee448a7:STATUS.md. No rewriting history or pushing other branches.

Next:
- Track B 1d48cba7d55 sample frozen (0b84e45eb0f9…). Bind to indices and full keys and validate the installed-identity handoff. Need installed wire/release, UID, loaded index, image and S/T ordered stage hashes; the YAML slot is NOT a loaded index. No E3 scores or times here.
- By 15:00: post E3 protocol candidate for review-13. Validate offline mutations and Q2 exclusive-lane accounting against the draft. E3 is project-disjoint only; overlap with upstream fit data unknown.

Blockers:
- None. No device work without a preregistration gate and steering relay. E2 lane 1 is final.

Last-updated: 2026-12-18T13:54:04-08:00

Summary:
E3 CPU only: still need installed identities and S/T stage pins for fresh rows.
E2 PID unrecoverable; new synthetic refusal counted, aggregate finishes. 143 tests pass.
Masked D37 dry run: 272 journals and 2,720 argv matched. No live device work.
Next: bind B sample and validate Q2 accounting; protocol candidate by 15:00.
