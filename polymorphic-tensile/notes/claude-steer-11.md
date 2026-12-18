# Claude steering, phase 11: coverage, the additions price, commit-reveal, pool scheduling (session claude-steer-11)

Paths are relative to `polymorphic-tensile/` unless they start with `projects/` or `shared/`. Tags: [V] verified from
commits, reflogs or files; [M] measured; [R] reported by a target and not yet replayed by me; [D] decision; [H]
hypothesis. Clock: the MI300X pool clock runs about 52 s behind the workstation (phase-10 S0, re-seen at 19:57 today);
pool stamps are converted before any freeze-versus-launch comparison.

Targets: codex-cover11 (builder, P2 coverage), codex-add11 (builder, P1 adoption, P3 additions, P4 attribution),
codex-eval11 (evaluator: panels, timing, commit-reveal labels, P7), codex-cpu11 (CPU-only workstation track, P6),
codex-review-12 (adversarial review). Plan of record: `notes/claude-steer-10.md:S28` (rows 1-10, P1-P7) and S29.

## 2026-12-17 19:56 PST - S0: starting state [V, M]

* **Base [V].** origin/polymorphic-tensile `268675db651` (phase-11 specs on top of the merged phase-10 tips). Only
  codex-cover11 had a worktree at 19:56; the launcher brought up add11 (19:59), eval11 (20:01), then cpu11 and
  review-12.
* **Pool [M], 19:57 PST.** All 8 MI300X GPUs at 0% use, no KFD process, all 8 pool locks free. Pool `date` printed
  03:56:05 UTC at workstation 19:56:58 PST (03:56:58 UTC) incl. ssh round trip: the ~52 s offset still holds.
  `tools/steer10/pool_sampler.sh` (read-only, 60 s) samples per-GPU use and KFD ownership until 06:15 PST into the
  untracked `~/pt-data/claude-steer-11/pool-use.jsonl`; `tools/steer10/pool_idle.py` gives the time-weighted idle
  fraction. Phase-10 baseline: 89.5% idle (16:18-19:28). Target for phase 11: well under 50%.
* **Origin watcher.** `tools/steer11/watch_origin.sh` (copy of steer10's with this session's branch list and
  ORCHESTRATOR path) records the first time I see each target tip (`PT_OBSERVED`, untracked) for freeze chronology
  with `tools/steer10/freeze_check.py`.
* **Local GPU [V].** Off by user directive (19:37). My smoke runs hide /dev/dxg (`unshare -rm sh -c 'mount --bind
  /dev/null /dev/dxg && exec orchestration/bin/ptgate smoke'`).

## 2026-12-17 20:05 PST - S1: first steering round [D, V]

### What the coverage ceiling really is [V]

The phase-10 census (`graph/eval10/l-census.json`, rule `tools/eval10/census.py:reason`) assigns each refused file its
*first* unsupported reason. The interface accepts five dtypes only (`census.py:57`: f16/f16/f16, bf16/bf16/bf16,
f16/f16/f32, bf16/bf16/f32, f32/f32/f32 with XFloat32), so every fp8 file stops at "operand/output type" before its
scale ABI is examined. Reading each refused file's ProblemType (`tools/steer11/abi_census.py`, output
`graph/steer11-abi-census.json`):

| Group (GridBased unless noted) | Files | ExactLogic keys |
|---|---:|---:|
| today's interface (`check_serialized_release`) | 30 | 6,130,048 |
| fp8×fp8, UseScaleAB=Scalar, no ScaleCD, full epilogue, no amax, no converted MFMA | 47 | 13,689,790 |
| same with UseScaleCD (scalar) | 32 | 9,316,625 |
| fp8×fp8, UseScaleAB=Vector | 5 | 1,450,691 |
| i8×i8 → i32 (no full epilogue) | 4 | 1,164,578 |
| fp8×fp8 converted MFMA, scalar scale | 1 | 285,319 |
| complex (c32/c64) | 18 | 41,913 |
| f64 | 4 | 11,413 |
| fp8 with amax (32 files), fp8 Equality, fp8×f16 mixed, i8 → i8 | ~90 | < 3,000 together |
| scale/aux class: one bf16 UseE/Gradient file | 1 | 143,664 |
| scale/aux class: the other 35 files (UseE/Gradient) | 35 | 140 |

"fp8" here is any of f8n, b8n, f8b8n, b8f8n operands (fnuz on gfx942). Consequences:

* **Types and scalar scales must be bound together.** Widening the dtype list alone opens almost nothing with exact
  keys: 79 of the 84 large fp8 files also need scalar scaleA/scaleB pointers (32 of them scaleC/scaleD too). One
  extension X1 = {fp8 operand types} + {UseScaleAB=Scalar, UseScaleCD scalar} + today's full epilogue takes the
  interface from 30 files / 6.13 M keys to 109 files / 29.1 M keys.
* **The "scale/aux 36" class has almost no key mass** except one bf16 UseE/Gradient file (143,664 keys).
* **Origami can price fp8 on gfx942 today**: the gfx942 instruction map lists the fp8/bf8/f8b8/b8f8 fnuz MFMA
  (`shared/origami/include/origami/hardware.hpp:476-490`). Complex is a TODO there
  (`hardware.hpp:459-460`), so complex needs an Origami extension first; with 41,913 keys it is last.

### D1, order of work and owners (S28 P1-P7)

* **add11.** P1 (adopt Fp as the graph's GA3 GSU-edge price, CPU regression of E/G/L/L2) → P3 (counters on exposed
  additions → one frozen Origami-backed additions price PA → panel A) → P4 round 2 (exposed F skinny removals, DRAM
  bytes; TIME → CLOCK ramp attribution). P1 changes the graph/tooling default only; stock Origami defaults and the
  product handoff stay as they are (`handoff/origami-mechanisms.md`: "keep stock defaults").
* **cover11.** P2: census baseline into the ledger → X1 (fp8 + scalar scale, above) → X2 (vector scaleAB, then i8 →
  i32 and the one large UseE/Gradient file) → FreeSize/StreamK family adapters (design note first; a panel only if
  built and gated before 04:00).
* **eval11.** P7 commit-reveal; panels GA2c (row 4), L3 (X1), A (P3); untimed gates; timing; scoring with the
  eval10 scorer.
* **cpu11.** P6: row 9 (WGM gain: issue slots vs tile-order locality → L2 traffic) from archived phase-10 gfx1201
  data; gfx1260 Origami architecture entry from public constants; StaggerU/USO recovery patterns.
* **review-12.** Adversarial review of all five, including me.
* **P5 (gfx950)** stays deferred: it is allowed only if pool work is saturated, and the pool will not be.

### D2, panels and their primaries (each frozen before timing)

All primaries: difference of median |ln(T/S) predicted − ln(T/S) observed| between two arms, 10,000 paired body
draws, pass iff the 97.5th percentile < 0. Every panel also reports, per arm: the contrast against the zero
predictor, Spearman ρ (predicted vs observed ln ratio) with interval, the fraction of rows resolved beyond the
between-run floor, sign accuracy, predicted-gain precision and the S9.4 cells (reported, never an enablement claim).

1. **GA2c (S28 row 4).** Fresh GA2 1 → 2, batch 1, from today's 30-file interface. Forecast: add11 prices it with the
   pinned phase-10 arms (F0, Fp, F2, F2+GA3, zero), no new code. Primary (F2+GA3) − Fp.
2. **L3 (X1).** Fresh L-style stratified panel from the newly covered fp8 files (stratified by file, dtype triple,
   ScaleCD, layout, macro class, size class, GA2/GA3 and direction). Forecast: cover11, pinned Fp/F0/F2/F2+GA3 model
   code plus type/ABI plumbing only. Primary Fp − F0 on GA3 rows (as L); GA2 rows (F2+GA3) − Fp as a declared
   secondary. Nothing refit for fp8: this is a transfer test.
3. **A (S28 rows 5-6).** Fresh additions panel stratified by base time × required workspace, GA2/GA3, batch 1/> 1.
   Forecast: add11's PA. Two pre-registered primaries, each its own claim: GA3 PA − Fp; GA2 PA − (F2+GA3).

### D3, commit-reveal (P7)

* At timing eval11 publishes the receipt and the SHA-256 of the canonical labels file, nothing else.
* Labels are released only when no peer forecast is open. A forecast is *open* from the registration of its panel
  until its freeze is on origin. GA2c's labels therefore wait for PA's freeze (A is registered before GA2c is timed).
* Restricted secondaries are listed in each registration before timing.
* No outcome words in any STATUS or note while a peer forecast is open. I do not relay outcomes to a builder with
  an open forecast; review-12 reads them but does not relay either.
* A forecast is due within 45 minutes of its panel's registration, so that holds stay short.

### D4, pool scheduling

* Lanes from now: GPUs 0-3 add11 (exposed counter captures), 4-5 eval11 (untimed gates), 6-7 cover11 (untimed fp8
  packet and bitwise proofs on exposed bodies). A lane idle for 10 minutes may be used by any target's queued
  in-scope work (`ptpool run auto`, per-GPU lock).
* GPU jobs run in chunks of at most 10 minutes, each under its per-GPU lock.
* Timed held-out suites run on an otherwise idle pool: eval11 writes `~/pt-locks/pool/HOLD` on the pool host (one
  line: session, panel, time), waits for running chunks, times, then removes it. Builders check HOLD before starting a
  chunk. Timed suites are batched where forecasts allow.
* Builders measure exposed material only (calibration); eval11 times held-out material only.

### D5, deadlines (PST)

| Who | Item | By |
|---|---|---|
| all | plan + first claim-and-command contract on origin | 20:45 |
| add11 | GA2c forecast frozen (pinned arms) | within 45 min of GA2c registration |
| add11 | P1 adopted, E/G/L/L2 CPU regression exact | 21:30 |
| add11 | P3 counter contract 21:00; exposed captures done 22:45; PA frozen and pushed | 23:15 |
| eval11 | GA2c registered with a 0-hit disjointness scan | 21:00 |
| eval11 | A registered (no prices needed) | 21:45 |
| eval11 | L3 registered | 45 min after cover11's X1 census delta |
| cover11 | census baseline in the ledger | 21:00 |
| cover11 | X1 code, unit tests, exposed bitwise proofs, census delta | 23:00 |
| cpu11 | row 9 attribution 23:30; gfx1260 entry 02:30 | |
| all | first results | 23:30 |
| me | phase-11 verdict and phase-12 proposal | 05:30 |
| all | DONE with finalize-history output | 06:00 |
