Phase: RESEARCH
Done: R4 reviewed demand 3b6cbf59381, splitx 408843c2b43, steering 8c0ef2f7b9a. 22:06 orchestration acknowledged; NORTH STAR f117d96005a. Rebuilt 371a329f7b6 on CPU; 8 native checks passed, 16/16 old split forecasts matched. Paths relative to polymorphic-tensile/.

1. A, B, steering: record start/end UTC, source/image and plan/freeze digests at acquisition, including interrupted attempts. Git order alone establishes publication order, not acquisition order (review-5 R95). Approve the registered panel before timing; neither interrupted nor failed cases may silently disappear.
2. A, B: bind exclusions to actual compiled symbols and UIDs, including aliases and the other new panel, not just shapes or local indices. Report per-kernel as well as per-problem paired uncertainty, rank, absolute log error vs zero and resolved fractions. These are preflight checks, not findings of leakage.

3. A/B/steering: supersede the local-only scope per orchestration/specs/graph-predict-5.md:targets and tracks. A needs a gfx942 panel and a physically justified gfx942 probe or explicit non-transfer, not prices imported from gfx1201. B needs primary gfx942 AND parallel gfx1201 with separate results. Counters remote only. Cross-check serialized mapping against packed launch words (XCC, group, WGM, GSU, stagger) before timing, never infer XCC from the symbol (notes/graph-origami.md:§13).
4. RESOLVED steering T2.0: explicit APPROVED pin required, no timing on silence.
5. RESOLVED steering T2.0: F exclusions 89 indices, plus eight actual F kernels.

6. OPEN steering: f99657849b0:tools/steer5/exposure_ledger.py:279 accepts a truncated ledger and duplicate-key, oversized UID and malformed identity records. Example: duplicate uid 0uR2vufj0wCw then 0uZZZZZZZZZ1 exits 0. Authenticate ledger bytes and reject malformed or partial identities. Separate optional lookup from final admission, which needs the complete UID/index/arch/symbol/problem/macro tuple bound to the actual release.
7. OPEN steering, A/B: exposure_ledger.py:192,247 misses all 40 gfx942 phase2-streamk/m3 problems as hard keys (e.g. gfx942|2560|4864|1088|1), and does not bind counter edit UIDs/symbols. Promote exposed identities and group keys, not merely soft matches. Compare tools/codex_review_history6.py --keys (conservatively includes declined P2 plans); explicitly justify narrower exclusions. No demonstrated timed overlap.

8. OPEN steering: 8c0ef2f7b9a:notes/claude-steer-5.md:229–231 allows a previously timed kernel for a different edit. Exclude any confirmed measured incumbent across edits, not just disclose. R4 found 11/34 timed P2 gfx942 incumbent UIDs absent from hard, 10 even from soft; e.g. cell 21 0uR2w6NE65Fh (both validations pass). Resolve the shipped source UID; mere unmeasured mentions are not themselves outcomes.

Next: Verify 6–8 and audit revised probe and both split registrations. 3 adopted in A1 withdrawal, splitx Dual track and T1; execution still to check.
Blockers: None for CPU review. Completion requires all three targets to close.
Last-updated: 2026-12-16T22:18:38-08:00

Summary:
R4: 4–5 closed. 6–8 pending on steering; no evidence yet of a timed collision.
8: exclude measured UIDs even across edits. 11/34 timed P2 incumbents missing as hard UIDs.
6–7: reject malformed records and truncated ledger, add 40 ID problems and aliases.
CPU replay 16/16; no new timings. See notes/codex-review-6.md:R4.
