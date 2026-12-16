Phase: DONE

Done: Published the case study, private generators, validation and replay tools, paired archives, packing costs, integration contract and comparison with option B and column-only mode. See polymorphic-tensile/notes/codex-remap-r2.md.
  Predictions before measurement: db699cee3b0 (B pitch, rejected) and b74969f889f (A strips). Same three incumbent symbols; CPU comparison across 732 assemblies, only three affected by each A edit. No substitution, sweep or installed library change.
  Verified two prefills each of integer, replicated row, replicated column and general inputs. Strip, panel and pitch each matched dense USO on 81,788,928 FP16 words. All 160 strip-module validation calls matched their API reference; all 130 per-worker general-fill checks passed.
  Kept 170+40 API and 220+48 separate same-address device blocks, all event sections and CPU times. Two pre-launch busy checks delayed, not dropped, device batches. Symmetric ±1% passed 2/4, no-loss guard 3/4. The gate128 residual is real; the full cause of the earlier +1.14% is not identified.
  Acknowledged ORCHESTRATOR 01:56, 02:02, 02:09, 02:11, 02:16, 02:20 and 02:29; addressed review rounds 25–28, 30 and 32. Checked raw launch bytes and device identities, per-symbol 204/208-byte ABI, shared-region sensitivity, order, cluster and warmup effects, aggregation, conversion thresholds and synthetic contradictions. No history rewrite requested.
  Both archive reports matched scratch. Full local checks and mutation tests passed, as did Ruff, shell syntax, both HIP client syntax checks and git diff --check. Pre-commit was unavailable. Based on current origin/polymorphic-tensile 30cb77a58a1.
  finalize-history.sh codex-remap-r2: pt/codex-remap-r2 tip=df348fb23ad contains_old_base=no host_hits_in_history=0
Next: No further trials planned. Treat strips as a private prepack prototype, not an automatic enablement rule.
Blockers: None for the study. No blanket parity or hardware-channel attribution is supported.
Last-updated: 2026-12-16T02:33:48-08:00

Summary:
- Gate128 strip/on +0.303% [0.265,0.384], inside ±1% but above noise. Strip/panel −0.223%.
- Down128 −10.67%, gate512 −0.78% vs on. Q128 −9.75% but null upper +1.024%, sensitive to time in slot.
- Both axes pass: 81,788,928 strip words identical to dense USO. Same three gfx1201 incumbents.
- Reject B pitch and per-call packing. Gate128 device prepack needs about 309 uses to fit +1%; never beats exact on.
