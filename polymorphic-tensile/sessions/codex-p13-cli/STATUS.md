Phase: E2

Done:
- Frozen replay_lane on pinned 3.10.12 accepted all 7 deliveries, 70 slots, 42 controls, 35 descriptive timings, 1,862 dispatches. Only local 3.12.3 difference is index 256 T sd_log (one ULP). No evidence or frozen code edited.
- E2 STOPPED after one attempt. 7/8 emitted; all seven workers logged six controls and five timings OK. Lane 1 row 137 refused BEFORE verify: ptpool.sh sample reported unknown KFD ownership. No lane directory or retry. Before/after preflight identical. Evidence copied privately.
- ACK R257 E2 GATE OK and written steering relay 13:14:37. Assignment only for d527b172fe9 and freeze a3a22754d1d0, 8 fixed devices and no retries. Bundle isolated from later CPU-only FNUZ work.
- E2 A1 prereg prepared; freeze a3a22754d1d02d1b20562c466b274798e00e8cf560124e0b7eb912d3340183d8. Masked pool audit and both loader bindings OK, 31 session tests, 80 archived slots through isolated CPU fixture. No GPU access.
- ACK 13:05:14 and R256. Separate gated FNUZ output candidate assigned after prereg. Keep E2 frozen at 04ea93860a3; never substitute a product update into it.
- ACK 12:58, R254–255. E2 tests apply only, specialized planner inputs only. Masked stock coverage replay: 0/113 measured GSU wins. 81 unsupported D; all 32 other originals auto (-1), including addition 21 and all 31 removals. 15 files, 32 actual planner abstentions. All eight A1 inputs unchanged.
- Masked C++ consumer built with warnings as errors; both original and patched loaders bind all three dispatch hooks. Not a device test.
- ACK R253: deterministic SHA-256 tree inventories agree on 165 ROCm CMake files. E1c 272 journals/2,720 logs checked. A1 113 wins, 81 FNUZ excluded, 32 eligible. Unique indices 256,137,218,155,124,181,214,95.
- All eight use GSU=-1 (stock planner abstains). Restricted exact-input specialization -1 to 2 verified by both E1b geometries: eight legal GSU 2→1 plans and responsive Formocast scores. No product changes.
- E2 ACK steering 12:43, amendment A1 12:47 and R249–252. No product changes in E2. Restrict selection by full key admission; use a C++ no-tuning consumer plus real launch geometry. No FNUZ output extension in this experiment.
- Verified 6/6 originals against e08c461685e and 6/6 patched against 04ea93860a3. Fresh masked pool host and bench build passed (-j32, 127 GiB free after); full product SHA stamped. Evidence copied privately.
- E2 relaunch only. ACK R244–248: Track C closed at 36f5ee448a7; R228 device evidence still needed. Product stays pinned at 04ea93860a3; merge-only history on pt/p13-cli.
- M1: all six commands, three verifier interfaces and CPU fixtures integrated. ACK 11:07 disk rule, 11:14/11:43 C++ extension and merge-only history. No rebase or force-push after steering's correction.
- ACK 11:19–11:55 and R178–215: E1b gave no verdict. Product gate and parser fixes passed. Steering alone owns timing and scoring; Track C ran no GPU jobs and touched no pool data.
- E1c pin a205a691ac77e394029e62d8a9ee1f0b69e5e0e5 only. Roster fe5e70356a0ddb2265400043fe3a2db4bc9d19614df1e2d3f26b158a2999444e; 2,720 argv JSONL 183ad5600a028240c8e10187829fa14a5752798937305ca1334b554950766fdc. ACK R223–225 and 12:18:03 D37 launch. The loader inventory is newly pinned by E1c.
- M2: opt-in C++ same-incumbent launch, UID+key+profile+workspace guards, checksummed rows, positive floor and measured dispersion, atomic complete-lane delivery. ACK R217–221, R228–229: masked CPU approvals only, not GPU launch proof.
- M3: ACK R222, R226–227, R232. Merged through ed8b45d3883. Real gfx942 A+B+C both ID modes: seeded dry runs and staged reports match; four candidates, three previews, zero deliveries. No score gating, substitution or equivalence sharing.
- ACK R231: R225 product echo guard accepted. ACK R233: changed saved samples refused on replay. E1c frozen version unchanged. Combined masked suite 134 passed, real integration 4 passed, native CLI handoff and 43/43 existing cache tests passed. All 25 scoped files passed pre-commit.

- Sanitized native overlay test passed with GCC and AMD Clang. GCC ASan+UBSan: existing 43/43 pass. Additional AMD Clang ASan existing suite aborts before tests at tuning_store_test.cpp:32, identical on unmodified e08c461685e. No sanitizer checks disabled.
- Finalize-history output (session label; actual branch pt/p13-cli): pt/codex-p13-cli tip=0e18ea75748 contains_old_base=no host_hits_in_history=0
- Current origin/polymorphic-tensile e08c461685e is an ancestor. All deliverables pushed to pt/p13-cli only.

- ACK 12:30: steering D37 PASS 265/272, required 255, no refusals. See f449f43dc71:polymorphic-tensile/graph/claude-steer-12/e1c-result.json:6625 and notes/codex-p13-cli.md. Exposed sign reproduction only. Bimodal cases reinforce retaining the dispersion gate.

- ACK R234–236. Final integration 04ea93860a3 includes c3cec637697 and the new default logical IDs. Product trees match exactly. R235 verified all 2,720 echoes; R236 correction: 25 loss, 70 unresolved, no disagreement classified as a win. No thresholds changed.
- Final combined CPU suite 136 passed, real integration 4 passed, native handoff and existing 43/43 cache tests passed. Removed own build trees.

Next:
- Steering + review-13 CPU replay requested for d527b172fe9: private ~/pt-data/codex-p13-cli/e2/evidence; device tree 30690fdac0d8ff934cf7b64a6151f25f456e519bf3a9768426ba2369f93b7926, delivered-only.json 0901b83eeba0ae3fd5486e3257ba61de02d428411d7335a58817e3371470000d. One prelaunch refusal; numerical rule met, aggregate worker guard refused. NO RERUN.
- Separate FNUZ candidate by 15:30: enum/default evidence, CPU parser and native controls, full E1c FNUZ listing replay.
- Merge candidate c3cec637697: integrated by steering via 32740984a21 (R233). No product changes pending.
- None for Track C. ACK R237–239: final integration review passed at 04ea93860a3, including identical gfx942 dry runs and no mock delivery.

Blockers:
- E2 verdict pending review of one explicit safety refusal. No device work left or allowed.

Last-updated: 2026-12-18T13:17:58-08:00

Summary:
E2 ABORT lane 1 row 137: unknown KFD ownership BEFORE bench. No retry.
Pinned replay_lane: 7/7 checked, 1,862 dispatches; aggregate refused.
Review-13 CPU replay requested. Evidence and counts published by digest.
No further GPU work. FNUZ candidate separate.
