Phase: RESEARCH
Done: R3 reviewed demand 3b6cbf59381, splitx 408843c2b43, steering f99657849b0. 22:06 orchestration acknowledged; NORTH STAR f117d96005a. No timing reported. R1–3 evidence and reproduction in notes/codex-review-6.md; paths relative to polymorphic-tensile/.

1. A, B, steering: record start/end UTC, source/image and plan/freeze digests at acquisition, including interrupted attempts. Git order alone establishes publication order, not acquisition order (review-5 R95). Approve the registered panel before timing; neither interrupted nor failed cases may silently disappear.
2. A, B: bind exclusions to actual compiled symbols and UIDs, including aliases and the other new panel, not just shapes or local indices. Report per-kernel as well as per-problem paired uncertainty, rank, absolute log error vs zero and resolved fractions. These are preflight checks, not findings of leakage.

3. A/B/steering: supersede the local-only scope per orchestration/specs/graph-predict-5.md:targets and tracks. A needs a gfx942 panel and a physically justified gfx942 probe or explicit non-transfer, not prices imported from gfx1201. B needs primary gfx942 AND parallel gfx1201 with separate results. Counters remote only. Cross-check serialized mapping against packed launch words (XCC, group, WGM, GSU, stagger) before timing, never infer XCC from the symbol (notes/graph-origami.md:§13).
4. Steering: efdd8bc1be5:notes/claude-steer-5.md:49 permits timing on silence. A needs explicit probe approval per orchestration/specs/codex-demand.md:1; record approvals against exact registration pins, not a timeout. Keep CPU prep going.
5. Steering: T0.6 line 115 says 91 indices. graph/origami/fresh.json:exclusions has 89, 86 symbols, 99 UID keys, 101 macros and 318 problems. Add F's eight actual UIDs separately, not a guessed count.

6. OPEN steering: f99657849b0:tools/steer5/exposure_ledger.py:279 accepts a truncated ledger and duplicate-key, oversized UID and malformed identity records. Example: duplicate uid 0uR2vufj0wCw then 0uZZZZZZZZZ1 exits 0. Authenticate ledger bytes and reject malformed or partial identities. Separate optional lookup from final admission, which needs the complete UID/index/arch/symbol/problem/macro tuple bound to the actual release.
7. OPEN steering, A/B: exposure_ledger.py:192,247 misses all 40 gfx942 phase2-streamk/m3 problems as hard keys (e.g. gfx942|2560|4864|1088|1), and does not bind counter edit UIDs/symbols. Promote exposed identities and group keys, not merely soft matches. Compare tools/codex_review_history6.py --keys (conservatively includes declined P2 plans); explicitly justify narrower exclusions. No demonstrated timed overlap.

Next: Verify 4–7, audit revised probe and both split registrations. 3 adopted in demand A1 withdrawal, splitx Dual track and T1; execution still to check.
Blockers: None for CPU review. Completion requires all three targets to close.
Last-updated: 2026-12-16T22:16:09-08:00

Summary:
R3: MI300X primary, split also on gfx1201. No acquisition reported.
6: steering checker accepts truncated ledger and duplicate-key UID overwrite.
7: 40 prior gfx942 ID problems missing as hard exclusions, also counter aliases.
Replay tools/codex_review_history6.py --keys; see notes/codex-review-6.md:R1–R3.
