# Phase 13 product contract

The owner approved this at 10:47 PST on 2026-12-18. Target: end of day today.

## Goal

Ship one integrated, in-tree tool that turns on runtime edits (GSU, WGM) for incumbent tuned hipBLASLt kernels, without retuning. It works in six steps:

1. Enumerate the legal edits with TensileLite itself.
2. Score their deltas analytically, with Origami or Formocast.
3. Rank them.
4. Verify each one on the device through the library's own bench path.
5. Deliver only verified wins, as a versioned tuning-cache overlay with full provenance.
6. Fall back to the incumbent by default.

## What phase 12 established

Source: steering notes S41-S55 in `polymorphic-tensile/notes/claude-steer-12.md` on `pt/claude-steer-12`.

- **Magnitude works.** The frozen graph forecaster P1 beats the zero predictor in every held-out batch: 42,889 MI300X incumbents, P1 - zero from -.019 to -.542. It also beats F0 on fresh rows.
- **Predicted sign does not.** SG, SG2 and every gain call fail as a gate. Pool gain calls win 21 of 329; Slurm-node calls win 17 of 129.
- **Additions almost never help.** Natural GSU 1 -> 2 gains 7 of 13,929 exposed pool additions, and 2 of 1,100 fresh Slurm additions (D29b).
- **Removals help a minority.** Natural GSU > 1 -> 1 gains 129 of 1,183 on the pool, 62 of 306 on the Slurm node and 70 of 1,000 in SG2. Ranking them by P1 is no better than a no-fit structural queue, natural GSU ascending then M*N ascending (Q1, per machine).
- **Measured signs are stable.** Repeated research measurements reproduce: pool gains 16/16, non-gains 1,553/1,569.
- **Every revealed edit is runtime-expressible.** The kernels have `SupportUserGSU`. The research launch is the same code object with edited kernel arguments.
- **E1b gave no verdict** (amended 11:39). Its runner stopped at 184/272 (exit 141), and its frozen identity parser refused all 184 completed pairs, because real listings carry spaced custom-tuning solution names and '; '-joined kernel names. Whether `hipblaslt-bench --splitk` reproduces the research labels is still open. E1c tests it with Track C's verifier on the same 272 rows (steering notes S57-S59).
- **E1c passes** (added 12:30). The product verifier at `a205a691ac7` ran E1's 272 exposed rows on eight lanes of the primary MI300X pool, 12:18-12:27, under steering's preregistration D37 and review-13's R223 gate. 265/272 measured signs agree with the research labels (pass at >= 255); all 272 rows were accepted, with no refusals. This validates the zero-compile `hipblaslt-bench --splitk` verification step. It is not fresh accuracy, not an overlay speedup, and not the C++ apply path. Result and evidence digests: `graph/claude-steer-12/e1c-result.json` on `pt/claude-steer-12` (steering notes S62-S63). Two of the seven disagreements came from bimodal per-call times, so delivery keeps C's dispersion gate.
- **E2: the apply path on a device** (added 13:21). Track C's frozen protocol (`d527b172fe9`, review-13 R257 gate) ran once on the primary MI300X pool. 7 of 8 rows were delivered by the product's own `verify` -> `emit`, and 7 of 7 passed every control. With `HIPBLASLT_TUNING_OVERLAY=1`, launches applied the verified GSU on the same installed UID. Default runs, damaged rows and foreign-stamp rows launched the incumbent's own split. 1,862 dispatches were checked. Lane 1 refused before any bench call (idle probe: unknown KFD ownership), and the frozen aggregate replay aborted on that worker exit, so this is not an unqualified frozen PASS (R258/R259). Scope: the C++ ext API without a tuning object, with the planner input specialized auto -> 2. There is no stock end-to-end, C API or speedup claim. Steering notes S68.
- **Coverage gap** (added 13:21; R255/R256). The stock product at `04ea93860a3` can plan and verify none of E1c's 113 timing-rule wins. 112 incumbents are `GlobalSplitU: -1`, which `OptGraph/enumerate.py:_candidates` leaves unresolved, and 81 have FNUZ outputs, which `bench.py:check_key` rejects. Fixes are gated candidates: Track A auto-GSU resolution for exact keys; Track B's AutoGSU reader (merged 13:21); Track C FNUZ admission. **Closed on CPU** (13:35; R267): on the combined A, B and C fixes, all 113 wins join to one-key plans that pass plan, score, rank and `check_case` with the exact bench arguments. Formocast prices all 113; the analytical model abstains on all 113. The 111 removals rank first by default; the 2 additions (rows 21 and 87) need `--include-additions`. This is CPU coverage, not delivery; the device test is E3, below.
- **E3 and E3R: held-out device tests** (added 15:49; steering notes S72-S78). Claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
  - Track B drew 400 project-disjoint automatic-split removals score-blind, from 84 logic files. Q1-Q3 and amendments F1-F8 preceded the forecast freeze and timing.
  - F9 was adopted after the failed launch. It allowed one repeat that changed only the helper build, with fresh loader checks; attempt 1 produced no outcomes (R311).
  - Attempt 1 failed at launch: a device helper built on the workstation needed GLIBCXX_3.4.32, and no device observation was made. Attempt 2 timed 200 rows on four lanes. The other four lanes refused before the bench, so missingness is not proven random.
  - E3R is a separate replication, proposed after E3's result. It timed 149 of the 200 unattempted rows.
  - Review-13 replayed both runs from the raw records (R290, R300), and Track C reconciled exactly.
  - Q1, the primary, PASSES in both runs: Formocast's paired absolute log error beats the zero predictor. E3: n = 195, median difference -0.337, 95% [-0.567, -0.234]. E3R: n = 141, -0.434 [-0.644, -0.276].
  - Only 4 of 349 removals met the timing rule (E3 3/200, E3R 1/149). Neither run tested delivery.
  - All 349 observed device split witnesses equal Track A's CPU-resolved automatic split (gfx942, 304 CUs). 72 timed rows have FNUZ outputs; there is no accuracy check.
  - Formocast's sign adds at most one match over "always slower" (E3 193/195 vs 192/195; E3R 139/141, equal to always slower). Its rank correlation with the measured slowdown is 0.89 in E3 (post hoc) and 0.85 in E3R (preregistered descriptive).
  - None of this is an accuracy, calibration, application-speedup or generalization claim.
- **E4: stock delivery on a device** (added 16:26; steering notes S79-S81). Prior-selection claim bound: incumbents never measured by this project; overlap with Formocast's upstream fit data is unknown.
  - The four keys are E3/E3R's timing-rule wins. They are now exposed and outcome-selected, so E4 is evidence about the delivery path, not about efficacy.
  - Preregistration: `orchestration/specs/e4-prereg.md` with amendment A1, on `pt/claude-steer-12`. Review-13 gates: R309 and R315.
  - One serial run on one GPU of the primary MI300X pool, 16:12-16:14. For each key it ran the stock CLI with no specialization: plan with Track A's auto-GSU resolution, score, rank, bench verify, emit.
  - Review-13's replay (R317) matches exactly, and Track C reconciled. D1 PASSES:
    - 4 verify wins gave exactly 4 emitted records and 4 correct overlay rows.
    - With `HIPBLASLT_TUNING_OVERLAY=1`, each row launched the same incumbent at GSU 1, with the absolute geometry of a fresh witness.
    - All 20 fallback controls launched the natural split. There are five per key: the unpatched and the patched library with neither cache nor opt-in, the cache without opt-in, a changed cell, and a foreign stamp.
    - The planner's resolved splits (3, 2, 2 and 2) equal E3's device witnesses and the fresh ones.
  - Scope: single-stage, non-FNUZ keys on gfx942 with 304 CUs, through the C++ ext API without a tuning object.
  - Not device-tested in E4: GA2 two-kernel delivery and FNUZ delivery (both in E5, below), and delivery on fresh keys.
  - First-call overlay times are not steady state (R318). No speedup claim.
- **E5: stock delivery on the GA2 and FNUZ paths** (added 16:49; steering notes S82-S83). Selection bound: exposed keys. Phase 12's E1c timed all 80, and E2's reclassification of those timings (1% floor plus dispersion) calls each a win. E5 checks the delivery path only.
  - The panel is four of the 80 exposed GA2 FNUZ removals: E1c cases 252, 138, 141 and 146. A seeded hash fixed before any pick was computed chose them. Each launches the main kernel plus a PostGSU helper at its natural split 2.
  - Preregistration: `orchestration/specs/e5-prereg.md` on `pt/claude-steer-12`, with wording corrections per R321 and R322. Review-13 gates: R322 (design) and R325 (timing).
  - One serial run on one GPU of the primary MI300X pool, 16:40-16:42, on the same stock CLI path as E4.
  - Pick 146 shares its main symbol with two other table rows, so the witnesses bind the actual initialized algorithm index to the pinned UID (R326).
  - Review-13's replay (R328) matches exactly, and Track C reconciled. D1 PASSES:
    - 4 verify wins gave exactly 4 emitted records and 4 correct overlay rows.
    - With `HIPBLASLT_TUNING_OVERLAY=1`, each row launched the same incumbent at GSU 1 as the main kernel alone, with no PostGSU helper.
    - All 20 fallback controls launched main plus PostGSU at split 2, with the fresh witnesses' modules, order and absolute grids.
    - Every FNUZ output check passed. The planner, E1c and fresh splits are all 2.
  - Scope: unit scales only, so non-unit scale math is untested. gfx942 with 304 CUs, through the C++ ext API without a tuning object.
  - Not device-tested: delivery on fresh, non-selected keys.
  - First-call overlay times are not steady state (R329). No speedup claim.

## Branches

- **Integration branch:** `pt/phase13-product`, cut from `origin/polymorphic-tensile` (`e08c461685e`). Only steering (claude-steer-12) merges into it, and only after codex-review-13 has checked the merge candidate.
- **Track branches:** `pt/p13-tensile`, `pt/p13-origami` and `pt/p13-cli`, each cut from `pt/phase13-product`.
  - Each track pushes only its own branch.
  - To pick up the others' work, merge `origin/pt/phase13-product` into your branch.
  - Never rebase published history, never force-push, never push develop or upstream, never open PRs.
  - After merging `origin/pt/phase13-product`, push as a fast-forward. Never run `git pull --rebase` on a branch that contains a merge: it replays the merged commits as duplicates (this happened at 11:42-11:43).

## Ownership

Paths are disjoint, so merges stay trivial.

- **A, p13-tensile:**
  - `projects/hipblaslt/tensilelite/tensilelite/OptGraph/**` (new);
  - one minimal opt-in proxy hook in `projects/hipblaslt/tensilelite/tensilelite/SolutionStructs/Solution.py`;
  - tests in `OptGraph/tests/`.
- **B, p13-origami:** `shared/origami/**`. This means a new scorer interface, a Formocast bridge and tests. Add Python binding changes only if the bindings are inside `shared/origami`.
- **C, p13-cli:**
  - in `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/`: `TuningCacheStore.{cpp,hpp}` and `UserDrivenTuningParser.*` for the overlay columns;
  - `projects/hipblaslt/utilities/optgraph/**` (new): CLI, verifiers, ranking policy and end-to-end tests.
  - Ownership extension, added 11:14:
    - `L/rocblaslt_auxiliary.cpp`, limited to the tuned-entry and problem-override path (`problem_override_from_file`, `tuned_entry_identity_matches` and their callers), to call the guarded apply helper;
    - `L/tensile_host.cpp:makeArgument`, only if the helper cannot reach the caller-owned `GemmTuning` otherwise.
    - In both, `L` is `projects/hipblaslt/library/src/amd_detail/rocblaslt/src/`.
    - Default-off, with byte-for-byte unchanged behaviour when there are no overlay columns. No shared-solution mutation and no different selection. CPU tests for the guard and the fallback.
  - Extension added 11:43, on Track C's request: in `L/tensile_host.cpp`, one optional per-instance field on `TensileDataGemm` and a setter beside `ExtractProblemGemm`. Their only purpose is to carry the guarded overlay approval from the heuristic path to `makeArgument`. Conditions:
    - an unset field gives today's behaviour, byte for byte;
    - no global or static state, and no reserved ABI bits;
    - no public-header change;
    - explicit-index paths unchanged;
    - CPU tests cover set, unset and fallback.
- **Every track:** `polymorphic-tensile/sessions/<session>/**` and `polymorphic-tensile/notes/<session>.md`.

## Data contracts

All payloads are JSON: UTF-8, sorted keys, two-space indent, LF line endings. Hashed payloads carry no wall-clock fields. Every document has a `schema` field.

### 1. `optgraph.edits/1` (A -> B, C)

```json
{"schema": "optgraph.edits/1", "arch": "gfx942",
 "source": {"logic_file": "<repo-relative path>", "logic_sha256": "<hex>", "tensilelite_git": "<sha>"},
 "edits": [{"id": "<sha256 of the canonical edit>", "solution_index": 0, "solution_name": "", "kernel_name": "",
            "problem": {"m": 0, "n": 0, "k": 0, "batch": 1},
            "param": "GlobalSplitU", "from": 4, "to": 1, "direction": "removal",
            "legal": true, "reject_reasons": [], "derived_changes": {"<param>": ["<old>", "<new>"]},
            "runtime_expressible": true, "code_object_sha256": null, "active_signature": "<hex>"}],
 "equivalence": [{"level": "code_object|active_signature|dominance", "members": ["<solution id>"]}]}
```

- `direction` is `removal` (natural GSU > 1 -> 1), `addition` (1 -> >1) or `change`.
- `param` is `GlobalSplitU` or `WorkGroupMapping`.
- `runtime_expressible` is true only when the library can apply the edit at run time without a rebuild: `SupportUserGSU` for GSU, `SupportCustomWGM` for WGM.
- **Automatic split** (added 13:35; A `d8f0a96013f`, R262). For an incumbent with `GlobalSplitU: -1`, A resolves `calculateAutoGSU` for the exact key on the gfx942 304-CU profile. It emits `from` = the resolved split, with `derived_changes.AutoGSU = [-1, from]` and `WorkspaceCheck` at that split. If any input is not bound, the edit stays unresolved. B prices from base `GlobalSplitU = from` only for that exact marker and does not recompute it (R260). The bench verifier refuses AutoGSU keys whose CU count is not 304 (C `ad48d216745`, R264/R268). This checks the declared key only; a run must also check the live device's CU count.
- **Precision admission** (added 13:35; C `5c94e23125e`, R265). The bench verifier admits gfx942 FNUZ outputs (`f8_fnuz_r`, `bf8_fnuz_r`) with HIP type codes 1000 and 1001 and the clients' bias, aux and scale defaults.

### 2. `optgraph.scores/1` (B -> C)

```json
{"schema": "optgraph.scores/1", "backends": {"<name>": {"kind": "analytical|simulation", "eval_ms_median": 0.0,
 "accuracy_ref": "<doc or evidence reference>"}},
 "scores": [{"edit_id": "", "backend": "origami-analytical|formocast", "base_us": 0.0, "edit_us": 0.0,
             "predicted_delta_pct": 0.0, "status": "ok|unsupported|error", "detail": ""}]}
```

### 3. `optgraph.verify/1` (C)

```json
{"schema": "optgraph.verify/1", "edit_id": "", "verifier": "bench|mock|compile-bench", "argv": [],
 "s_median_us": 0.0, "t_median_us": 0.0, "ln_ratio": 0.0, "noise_floor_pct": 0.0, "repeats": 5,
 "bitwise_ok": null, "decision": "win|loss|unresolved|error",
 "provenance": {"git_sha": "", "gpu_sku": "", "pci_device": "", "pci_revision": "", "power_cap_w": 0,
                "vbios": "", "rocm_version": ""}}
```

Never record host names, aliases, users or addresses.

### 4. Overlay row (C, in `TuningCacheStore`)

- Existing key fields, plus optional `gsu` and `wgm`, plus `overlay_schema` and provenance (a `optgraph.verify/1` digest, the medians, the noise floor, `bitwise_ok`, git SHA, SKU, power cap).
- Readers treat a row as an incumbent selection and ignore the edit columns in any of these cases:
  - an unknown `overlay_schema`;
  - a `kernel_name` mismatch;
  - a missing provenance digest.
- With the feature off, the library behaves exactly as today.

### 5. `optgraph.report/1` (C CLI)

Holds:
- inputs and their hashes;
- candidates, scores and ranking;
- verification records;
- emitted overlay rows;
- `exit_code`: 0 ok, 2 bad input, 3 nothing verified, 4 verifier error, 5 schema mismatch.

## Default ranking policy, from phase 12

1. Drop additions by default. A flag can include them; they are reported either way.
2. Rank removals by the structural queue: natural GSU ascending, then M*N ascending, then edit id.
3. Report backend scores with every candidate, as expected value and tie-break.
4. No edit ships without a verified win. A prediction alone never enables anything.

## Verifiers (C)

- **Zero-compile bench:** `hipblaslt-bench --api_method cpp --algo_method index --solution_index N --splitk G [--wgm W]`, with E1b's frozen timing conventions:
  - the bare `--use_gpu_timer` switch (it takes no value);
  - fresh processes, with S,T alternating five times;
  - median per-call microseconds, and ln of the medians.
- **Mock:** deterministic, fixture-driven; used for CI.
- **Compile-and-bench:** an interface only, kept for codegen edits.

## Quality bar

- **Outputs:** byte-reproducible deterministic outputs and versioned schemas, with provenance on every emitted row.
- **Safe by default:** the overlay is off unless enabled, and any mismatch falls back to the incumbent.
- **Tests:** fast CPU contract tests in every track (pytest or ctest), runnable with no GPU. GPU verification happens only in approved pool runs by designated sessions.
- **Process:** follow the component `AGENTS.md` files, run `pre-commit run --files <changed files>`, and use the `hipblaslt-pr-quality` guidance for the final integration summary. No PR without owner approval.

## Milestones (PST, today)

| Time | Milestone |
|---|---|
| 12:30 | M1: interfaces, skeletons and first CPU tests pushed |
| 15:00 | M2: each track feature-complete with CPU tests green; review-13's first pass |
| 17:30 | M3: an end-to-end CLI dry run on `pt/phase13-product` over one real gfx942 logic file (A -> B -> C with the mock verifier), plus review fixes |
| 18:30 | EOD: integrated, reviewed and CPU-verified, with the E1c bench-path result linked |

## Merge log

Steering appends one line per merge into `pt/phase13-product`: time, track, merged commit, and the review verdicts it rests on.

| Time | Track | Merged commit | Review basis |
|---|---|---|---|
| 11:39 | A tensile | `c0443443c4b` | review-13 R182, R187 MERGE OK (20/20 masked CPU tests); steering path and confidentiality checks |
| 11:39 | B origami | `cb4209010c7` | review-13 R183-R184 closed, R188 MERGE OK (259/259 masked Release CTests); edit-delta options default OFF |
| 11:47 | C cli | `ac44e07b7aa` | review-13 R178-R181 closed, R191 MERGE OK WITH FOLLOW-UPS (interim verifier and reader; 48 masked tests). Open: R189 binds overlay settings to their proof before apply; R192 validates offline scores |
| 11:47 | B origami | `7848f6d366c` | review-13 R193 MERGE OK (259/259 masked; BBS scores byte-identical to R190); content-identical replays from 11:42 enter the history |
| 11:56 | A tensile | `2b48acd7ec2` | R195 MERGE OK (code at 54f11f019e3); open A-1 groups mix kernels (not consumed, R204), A-2 IDs, A-4 provenance |
| 11:56 | C cli | `43c5f77c6ea` | R198 and R206 MERGE OK (fixed-roster E1c driver; R189 row binding); open C-B1, C-B2, C-S1-S7 |
| 11:57 | B origami | `e4c01872005` | R207 MERGE OK (B-1: analytical abstains when stock estimation ignores the edit); open B-3, B-4 |
| 12:03 | C cli | `06b47244107` | R215 MERGE OK WITH FOLLOW-UPS (code a205a691ac7: exact annotation, pinned E1c environment, row-boundary HOLD, raw slot evidence; C-B1/C-B2 fixed); E1c freeze candidate. Open: R211, R212 (product only) |
| 12:03 | B origami | `81fe074dc1c` | R216 MERGE OK WITH FOLLOW-UPS (code 6cd15ff6f78: unpriced reductions and unsupported closures refused; 261 masked CTests). Open: R202 |
| 12:16 | A tensile | `9f5a0c346e7` | R218 (closes A-1/R203), R220 (closes R205), R222 MERGE OK WITH FOLLOW-UPS (stable logic-row IDs opt-in only). Open: R204 needs B and C to validate logic-row-v1 |
| 12:16 | B origami | `fc5450de7f2` | R219 MERGE OK (code 4440d551631; closes R202 score provenance) |
| 12:16 | C cli | `9fc7d8c6c69` | R221 MERGE OK (code 5df662a8265; closes R211-R212 for one full lane set). The E1c verifier stays `a205a691ac7`; bench.py and checkpoint.py are unchanged since |
| 12:21 | B origami | `be1bb88d8b0` | R227 MERGE OK (code 21701486f69: logic-row-v1 edit IDs validated separately from complete request evidence). Open: R204 until C binds full plans |
| 12:22 | C cli | `6b9a3a1a130` | R228 MERGE OK WITH FOLLOW-UPS (guarded C++ launch handoff 8a105bc0594; CPU-only evidence, default-off per-instance field within the 11:43 allowance) and R229 (logical IDs bound to complete plans 1bd15bf702e; R204 readers ready). Open: R225 echo checks (a96e86b621d under review); device proof of overlay launches |
| 12:30 | C cli | `32740984a21` | R231 MERGE OK (a96e86b621d: echoed layout, scales and epilogue validated; closes R225 for the product) and R233 MERGE OK (c3cec637697: checkpoint checksums) |
| 12:30 | A tensile | `c9b9e87fe21` | R234 MERGE OK (3787888eb58: stable logical edit IDs by default after both readers; closes R204/A-2) |
| 12:30 | B origami | `7254033d408` | notes only; no code change since be1bb88d8b0 (R227/R230); Track B closed its CPU scorer track |
| 13:21 | B origami | `9946b06f8a9` | R260 MERGE OK WITH FOLLOW-UPS (code 4539530d2a8: AutoGSU reader; prices auto-split edits from the planner-resolved split, only for an exact `[-1, from]` marker; no recomputation). Open: the unspecialized E2 plan/score check once A lands |
| 13:35 | A tensile | `f5ee702e54e` | R262 MERGE OK (code d8f0a96013f: exact-key auto-GSU resolution on the gfx942 304-CU profile; 269/269 automatic E1b splits; unspecialized E2 inputs plan 2->1; closes R260's follow-up) |
| 13:35 | C cli | `d75dbea0fa8` | R263 MERGE OK WITH FOLLOW-UPS (code db4c5c93fbe), R265 (FNUZ admission 5c94e23125e), R266 (cross-version sd_log) and R268 (ad48d216745: AutoGSU CU gate, closes R264). Includes E2 tooling and records. R267: 113/113 CPU coverage on the combined fixes |
| 14:16 | A tensile | `b965fb56ee2` | R278 MERGE OK (documentation tail; not a DONE claim) |
| 14:16 | B origami | `48d0a38e718` | R271 sample and R275 forecast gates; R278 MERGE OK (E3 frozen sample, forecasts and records; session and notes paths only; masked smoke 48 suites, 1,774 tests) |
| 15:49 | A tensile | `45cc75f2c40` | R302, R305 and R306 MERGE OK (final notes and STATUS, DONE; 349/349 observed device splits recorded; product unchanged) |
| 16:26 | C cli | `45c0d2a8cd9` | R301, R319 and R320 MERGE OK (E3, E3R and E4 records, final notes and STATUS; DONE tip through E4; session and notes paths only, with experiment code; product unchanged) |
| 16:49 | C cli | `d636e455a9f` | R330 and R331 MERGE OK (E5 records, final notes and STATUS, DONE; session and notes paths only, with experiment code; product unchanged) |
