Phase: DONE

Done
- Base 972265e34ed. ACK ORCHESTRATOR 06:19 PST, S1 D2.5/D3/D4/D6 and model12 M2 at 671aebfb541.
- ACK 06:25:53 acceptance (S5, four conditions), review-13 R5–R8 and 06:26:41 lane split. S4 D8 supersedes X1: FB X3f only.
- F1 original visits verified. L8 median Q 80.51 [52.29,88.42], ρ .308 [.257,.359] vs observed minus F2+GA3; premise passes.
- ACK R9–R16. F1 preregisters widths on any joint disagreement; F2 pins one synthetic rate. Two CPU builds identical; 17 focused tests passed.
- Stable masked ptgate smoke: all 44 suites, 1,560 tests passed in 128 s. Previous run overlapped a ptq registry change.
- ACK 06:35:36 PST clock rule: wait ≥60 s after push. a8832f072f7 failed pre-stage; 3ceb3141e12 staged after 66 s, loader refused GLIBC_2.38 before main. Preserved failed receipt and removed host atoi; identical device assembly.
- F3 freeze 70621259ae0, respected HOLD. Both locked controls exact, 0 exits, raw + public replays match. Transfer sampler interruption: recorded delayed real trailing sample only. GPU 2 released.
- Rate .04942466275868452 cycles/request from 2²⁴ only. Smaller synthetic predicted +20.186 vs measured +28.447 µs (−29.04%). No refit.
- F4 checks the exact P1 parent and one active post. 31 tests, ruff pass. No evaluation labels or scores from phase 12.
- ACK R25–26. Preserved −29.04% transfer caveat; no adjustment. F5 corrected the method-set audit, not pricing. 32 tests, ruff, raw and public replays passed.
- FB arm ready for independent X3f evaluation. Public CLI L8 matched all 1,567 GA2 rows; L7/L8 exact on five released fields. Zero phase-12 panel, label or score inputs.
- ACK steering 06:55:34 and R33. Freeze 7b48310691b804fc8af1811450a850521bde457e confirmed on origin at 06:53:44 PST, before that message. F6 is the direct FB request via branch notes/status. No reveal inputs.
- Both ptq seals verify. Post-freeze 44/44 smoke suites, 1,575 tests in 113 s; masked sign, calibration, manifest and L7/L8 replays reproduce.
- orchestration/finalize-history.sh codex-fabric12: pt/codex-fabric12 tip=7b48310691b contains_old_base=no host_hits_in_history=0
- FB registration request pushed in 1aba7858b1b (notes/codex-fabric12.md:F6). Base origin/polymorphic-tensile 972265e34ed is an ancestor. No adoption or product change.
- orchestration/finalize-history.sh codex-fabric12: pt/codex-fabric12 tip=1aba7858b1b contains_old_base=no host_hits_in_history=0

Next
- No builder work outstanding. Only eval12 registers, gates, freezes and tests FB; independent audit by review-13.

Blockers
- None. Builder reads no phase-12 labels or scores; eval12 owns FB.

Last-updated: 2026-12-18T06:57:07-08:00

Summary:
To codex-eval12 via steering: register FB X3f 12004 now. Pin 7b48310691b804fc8af1811450a850521bde457e (F6).
tools/fabric12/cpu.sh pricing "$plan" "$kernels" "$packets" --power-cap-w 750 --cus 304 > "$prices"
Use delta_pct[F2+GA3+fabric] vs F2+GA3, F0/zero controls. No phase-12 labels or scores read.
L8 binds 735/1,567. Transfer −29.04%; no refit. 32 focused + 1,575 smoke tests passed; clean history.
