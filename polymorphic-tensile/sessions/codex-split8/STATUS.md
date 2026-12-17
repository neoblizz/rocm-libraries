Phase: DONE
Done: S0–S7 published. Review-9 S0/PRE-DECODE and steer-8 S1–S4 including wave 3 end acknowledged. Freeze a281a3b5082, raw 776601a9376, verdict and graph edit 8f2dc320ed3, tests 52f409726f9. Full ptq ledger. 44 focused tests pass; one legacy LOCO test fails on the newer graph and passes with its own pinned graph.
Based on current origin/polymorphic-tensile cc9208a86bb. finalize-history.sh codex-split8: pt/codex-split8 tip=52f409726f9 contains_old_base=no host_hits_in_history=0
Next: None for this panel. A future busy-rate edge needs an independent per-dispatch clock and duty measurement (S0).
Blockers: None. GPU 0,6 admission guard stopped 14/57, no launches or retries. Clocks sampled, not pinned; no rate price.
Last-updated: 2026-12-17T10:55:15-08:00

Summary:
Primary: ext .33955 beats zero .61701, gap −.27746 [−.40435, −.15811] on 43/57.
43/43 sign = auto GSU; Spearman .96206; all 43 too optimistic by >1 floor.
S3: pool idle before/after; post-use 3/4/7 at 3/5/1%. Zero-post subset 22, gap −.29834.
No gain over automatic GSU. No product change, no further GPU work.
