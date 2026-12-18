# claude-steer-11 STATUS

Phase: DONE

## Done
- S0 (19:56-20:00 PST): read steer-10 S26-S29, the five phase-11 target specs and practices.md. Pool sampler started
  (1-min, read-only, until 06:15 PST; untracked ~/pt-data/claude-steer-11/pool-use.jsonl). Pool at 19:57: 8/8 GPUs idle,
  no KFD PIDs, all pool locks free.

- S1 (20:05): plan of record (notes/claude-steer-11.md:S1). Finding [V, tools/steer11/abi_census.py]: fp8 types and
  scalar scale ABI must be bound together (79 fp8 files, 23.0 M keys vs 6.13 M in today's 30 files). D1 owners, D2
  panels GA2c/L3/A and primaries, D3 commit-reveal, D4 pool lanes + HOLD rule, D5 deadlines. Sent to add11, cover11,
  eval11 at 20:04-20:05.

- S1 also sent to cpu11 and review-12 (20:05). Smoke at dfcad6a9bee with /dev/dxg hidden: exit 0, 33 suites, 893 passed,
  145 s.
- S2 (20:09): review-12 R1 adopted: frozen Fp = F0 outside f16/bf16 (tools/busyrate9/reduction.py:55-58), so L3's
  primary becomes adopted GA3 price (Fp=F0 on fp8) - zero (D7), optional Fp8 (fp8 array microbenchmark) and PA as
  declared secondaries. R2: GA2c dropped, no fresh GA2 1->2 batch-1 supply (eval11 E2) (D6). Contracts accepted:
  cover11 C1, add11 A1/A2, eval11 E1, cpu11 A. D8: no held-out timing possible before PA/X1 forecasts (~23:30).

- S3 (20:13): P1 adopted (add11 90d06a53960/1df0c28938f; review-12 R5 replay exact). D9 panel A scope.
- S4 (20:21): add11 P3 contract accepted: launch-bound traffic predictions frozen for all 2,648 exposed additions
  (e3ea9f4f04e) before counters. D10: A-batch stratum on (add11 confirms multi-batch adapter in the PA freeze).
- S5 (20:29): A registered (eval11 cd3f096fb2b: 287 GA3 + 16 A-batch + 7 GA2 = 310) and gated (2,480 untimed checks).
  My spot check (tools/steer11/disjoint_check.py): 0 id/body/symbol/problem hits; 23 UID hits are L/L2 screen
  refusal witnesses, never timed.
- S6 (20:33): D11 sequencing of A and L3 timing; eval11 L3 contract E8 accepted (up to 2,000 fp8 rows, file-first).

- S7 (20:40): cpu11 DONE accepted (9c3ef857160, review-12 R15). D12: fp8 pressure clock (Fp-reuse as an L3 secondary;
  Fp8 measured profile as L4's primary if on origin before L4 registers). D13 (20:46): L4 only after A/L3 labels.
  review-12 R16 guard gaps relayed 20:48 (exact fp8 profile binding, delta round-trip, both L3 forecasters mandatory).
- S8 (20:56): P3 census captured 2 h early (add11 ed26ddb0dcc, 2,626 valid of 2,648). PA and P4 D/R preregistered.
  X1 closed (cover11 dcde717abdf, 928/928 proofs; 109 files, 29.1 M keys source ceiling).
- S9 (21:10): ACK orchestrator 20:58 USER DIRECTIVE: local gfx1201 GPU available again under gpu-lock, MI300X stays
  primary. Relayed to all five targets 21:10:08 (they had not received it). D14 gfx1201 track P6b: G1 forced-split
  transfer to gfx1201 -> add11 (builder) + eval11 (panel GF, seed 11007, local timing under gpu-lock, P7); W (cpu11's
  WGM same-body shadow arm) needs a cpu11 relaunch. D15: time A now (pool 0/8 busy 21:07-21:09). E16 accepted:
  L5 = X2v (seed 11005), L6 = X2i (seed 11006), registered with L4 after A/L3 labels.
- S9.1 (21:12): both L3 forecasts on origin (add11 PA 9bc3180e86c, cover11 7ba41fb4d25; review-12 R21 rebuilt both);
  the joint-HOLD note was overtaken (eval11 had timed A alone, digest 294550af706 at 21:11:23; L3 gets its own HOLD); fp8 microbenchmark right after it; labels when no forecast is open. L3 gated with 16,000
  untimed checks (11e8832f1e69); my spot check and review-12 R19: 0 kernel-identity hits.

- S10 (21:21): first wave revealed (eval11 5ec85535795) and replayed exactly by me: A GA3 PA-Fp -.00492
  [-.06466,.03977] FAIL; A GA2 PA-(F2+GA3) +.00103 [.00014,.00724] FAIL (n=7); L3 GA3 Fp(=F0)-zero -.18053
  [-.20011,-.16613] PASS (fp8, 79 new files, nothing refit). PA not adopted (worse than Fp on L3 additions, +.082).
  Chronology verified (first batches 21:10:30.7 / 21:12:14.7 after all forecasts on origin). D16: L4 secondaries
  (Fp-reuse-F0, Fp8-Fp-reuse, GA2 by direction). D17: add11 not mandatory on L4-L6.

- S11 (21:41): L4/L5/L6 registered (eval11 21be7868633: 2,000 fp8 scalar / 2,000 vector-scale / 1,893 i8, 88 new
  files in the phase); my whole-token spot check: 0 id/body/symbol/problem hits (UID hits only in phase-10 census
  witnesses); L4 forecast frozen (cover11 5cc0145d92f); L5/L6 due 22:12. G1: 341 gfx1201 GA2 auto bodies, no GA3.

- S12 (21:59): wave 2 revealed (eval11 b05982c6137) and replayed exactly: L4 GA3 Fp8-F0 -.03537 [-.04489,-.02605]
  PASS (fp8 clock from microbenchmark only), Fp-reuse-F0 -.027 replicates; L5 -.260 and L6 -.244 vs zero PASS. Signs
  no better than "always slower". D18: L7 (X2g bf16 gradient, GA2 1->2, F2+GA3 - Fp) approved. cpu11 relaunched (W).

- S13 (22:22): ACK orchestrator 22:00 USER DIRECTIVE (keep the 8x pool fed; parallel Codex sessions; second Slurm
  cluster for MI300X overflow after the pool is saturated and for Linux gfx1201 counters). Pool was 100% idle
  21:55-22:11. Launched codex-xcov11 (22:13, X3f/X3s, 43 files), codex-attr11 (22:16, pool counter attribution on
  revealed bodies), codex-burst11 (22:19, second-cluster enablement), codex-tcov11 (22:22, residual type + small
  classes, 210 files). D19 pipelined timing (no joint HOLDs; fillers <=10 min, <=5 while a frozen forecast waits).
  D20 second-cluster plan (GF stays local). R33/R35 corrected signs (registered masks): L4 913 vs 909 of 975, L5
  1,405 vs 1,417 of 1,466, L6 1,336 vs 1,345 of 1,385; gains 20/40, 9/33, 11/34. L7 registered (ce86141e3d6, 384
  BF16 gradient GA2 bodies) and frozen early (cover11 f38d63da96c 22:19:53); my disjointness check clean.

- S14 (22:31): L7 revealed (eval11 a427478d19f), my replay exact: (F2+GA3) - Fp -.06812 [-.07930,-.05459] PASS
  (fresh BF16 B-gradient ABI, one new file); signs 372/380 vs 379 always-slower, gains 1/13. ACK orchestrator 22:24:
  second cluster approved for maximum use (Slurm hygiene: own pt-* jobs only). D21: burst11 replicates revealed panels
  A, L3-L7 on its MI300X nodes with eval11's kit (1d425e1e136), preregistered, per-node A/A floors. SSH access fix
  relayed (no names tracked). tcov11 T0: no bindable residual supply (L10 unused; S13's "80 undrawn" corrected);
  X4t -> L11. Contracts accepted: attr11 T1, xcov11 X0/X1, burst11 B0, tcov11 T0/T2a. codex-review-11b launched.

- S15 (22:47): DISK EMERGENCY caused by my launches (five 6.5 GB worktrees + a failed sixth on a nearly full disk):
  filesystem full at 22:37, stopping GF local timing (pre-timing, E42) and cpu11's exposed W pilot repeat. Removed
  the failed eqcov11 worktree; review-11b stopping (STOP sentinel; scopes back to review-12); D22 headroom rule to
  all sessions (start >=4 GiB, stop <1 GiB); alert below 5 GB. GF recovery exception approved (untimed case only, no
  repeated timing); W new attempt approved. Equality extension back to tcov11 (3rd priority). cover11 DONE verified
  (replica clean). North-star table from registered scorecards in notes S15.

- S16 (23:03): L8 registered (eval11 120009d86b3: 2,000 native f32, 4 files; GA3 433 primary Fp - zero seed 11008;
  GA2 1,567 additions as secondaries); my whole-token check clean (47 UID hits only in the phase-10 source census).
  attr11 T5 (exposed L4/L3): the pressure input does not order measured main reads (GA3 additions rho -.399); GA2
  additions' fabric change ranks the residual (+.59/+.65; output/post path); hit-fraction change orders GA3
  residuals. Pool 19.5% idle since 22:36; disk 16 GB free.

- S17-S18 (23:16-23:25): GF stopped again (E47, 23:04, cause unknown); D23 outcome-blind resolution (quarantine 11
  unsealed timed repeats; one resumption of 169 fresh repeat processes; primary on the 229 sealed first passes as
  registered; another failure -> descriptive only), amended and cleared by review-12 R46. L8 gate re-run in bounded
  halves (E48). W seeds fixed (draw 1201120, bootstrap 11020). L12 designed (tcov11 Equality, 10 files; primary
  (F2+GA3) - F0 on GA2 additions). D24: freeze fast, reveal/register sequencing so P7 windows do not chain.

- S19 (23:40): GF terminal (E53: -11 on process 402 of the D23 continuation; 397 sealed) -> descriptive only,
  confirmed by review-12 R53 (no score, transfer claim, retry or reuse); GF on a Linux node rejected as a third
  attempt. D25: no held-out timing on the workstation for the rest of phase 11 (W1b: clone gap .311 log, 0/28
  resolved); W is timed on one gated native Linux gfx1201 node via burst11 or not at all (gate fixed before the
  controls run there; deadline 03:30). L8 forecast frozen 23:33:25 (deadline 23:41:23), suite released 23:34:48;
  review-12 R52 replayed all 2,000 prices. R48 closed (burst11 ed5d7c768ea). attr11 T8: 432/435 resolved wins are
  removals; signs +12 vs always-slower on removals, -41 on additions. ACK ORCHESTRATOR.md review-12 R47-R53
  (23:25-23:35) and R54-R55 (23:39), all acted on; D25a-c (23:40-23:44, final in D25c): one prospective control trial for W on an untouched Linux node, gate record 5cdc9e09275, or no W.

- S20 (23:50): L8 revealed (eval11 c295f7eb0b5), my replay exact: GA3 Fp(=F0) - zero -.23227 [-.25922,-.20819] PASS
  (2,000 native f32, 4 new files); GA2 additions (F2+GA3) - F0 -.127 [-.141,-.113] (L7's GA2 price replicates on a
  third ABI; F0 - zero ties at -.004); signs GA3 401/418 vs 417 always-slower, GA2 1,247/1,476 vs 1,469 (gains
  2/235). L11 registered (3c1d06724e8, 405 explicit-type TN); my check: 0 kernel-identity hits. W protocol converged
  on D25c (gate 5cdc9e09275, untouched-node freeze 275fb104f7e). Coverage 10,587 timed incumbents, 119/859 files.

- S21 (00:00): L11 revealed (eval11 afd09006678), my replay exact: Fp8 - zero -.42679 [-.46632,-.36669] PASS (405
  explicit F8/B8 -> BF16 TN GA3, one new file; Fp8 .160 vs F0 .255, Spearman .901). Launched codex-gfx950-11 (P5
  groundwork, CPU first, no held-out timing; MI355X cluster had no idle node). add11 DONE verified (fe2922b85f7). W:
  three untouched gfx1201 allocations refused on identity before any payload (D25c).

- S22 (00:03): ACK orchestrator 23:58: base 18690473d08 (cover11 + add11) merged into my branch (7f1bc1ee756); disk
  floor >= 50 GB relayed (D22a) to eval11, attr11, burst11, gfx950-11; state check after the 22:37 disk-full: cpu11,
  tcov11 and xcov11 lost no pushed work (xcov11 lost its conversation thread at 23:44 and rebuilt from durable
  state). L9 registered (5b3d2a48bc8, 1,927 swizzled, 8 files); my check: 0 kernel-identity hits.

- S23 (00:23): L9 revealed (eval11 639ea7559c5), my replay exact: GA3 Fp - zero -.37873 [-.41455,-.34024] PASS (1,927
  swizzled, 8 files; Spearman .904); GA2 additions (F2+GA3) - F0 tie (-.006). Coverage 12,919 timed incumbents,
  128/859 files. gfx950 census: 85,003 of 85,489 entries are GA4 (PartialsBuffer), GA3 0, no supply for the frozen
  split edit; P1b (GA4 semantics) set as gfx950-11's priority; masked CPU build acked.

- S24 (00:37): L12 refused as a whole before timing (eval11 E75 aab5345a0e8: 2 live top1 mismatches, 0 timed slots;
  tcov11 d805c051ebf: 10/84 registered ExactLogic choices fail AssertSummationElementMultiple 32 on K). D27: no subset
  or retry; L13 now with predicate binding and a full identity preflight; L14 = fresh X4e redraw (seeds 9421114/11014),
  pipelined behind L13. gfx950 P1b accepted (945f7980906): GA4 = Stream-K, stored GSU 0; the only same-UID runtime edit
  is workspace ample -> zero (removal only, F0 static_region_model); ga4-01 masked packet probe acked with conditions.
  xcov11 DONE verified (replica 2f9043ee8d4 clean, base is an ancestor). Pool idle since 00:26 -> attr11 L6 C/L3 C fillers.

- S25 (00:52): L13 registered (927b0ae0449, 32 X4m incumbents, 5 files) after the frozen L12 withdrawal; my check clean
  (tcov11 hits only in 3 CPU supply screens); forecast frozen 00:49:05. D27a: X4e redraw cancelled (one key left; FNUZ
  Equality GA2 untested this phase); L14 = X4p (plain BF16/Half/XF32, GA3 Fp - zero primary). D25d verified by review-12
  R69-70 (6 generic-name + 1 batch-startup refusal, corrected). codex-sk11 launched 00:48: gfx942 Stream-K GA4 (about
  61,300 entries outside the frozen interface; S28 P2 third extension), held-out L15 only if ready by 03:15.

- S26 (01:00): L13 revealed (573ea59afee), my replay exact (= review-12 R71): (F2+GA3) - F0 -.00755 [-.02684, +.00454]
  FAILS (tie, like L9); vs zero -.025 [-.110, +.059]; 8 of 26 resolved rows are real speedups, price finds 7 (precision .47);
  signs 17 vs 18 always-slower. Coverage 12,951 timed incumbents, 127 files; 133/859 cumulative. Acks: sk11 K0 (CPU on the
  pool host, nice, no GPU), gfx950-11 P4 (one untimed correctness gate). attr11 asked for T19 (L8/L7/L9/L11 counters).

- S27-S28 (01:08-01:17): W qualified on the B23 Linux gfx1201 node (B26, R73: one trial, all E56 limits met) and
  registered (700da730c44, 96 cases), forecast frozen 01:10. L14 registered (1908bd69dfd, 63 X4p), my check clean,
  frozen 01:07, revealed 01:14 after both forecasts froze; my replay: GA3 Fp(=F0) - zero -.32777 [-.51279, -.23634] PASS
  (Spearman .941; signs = always-slower); GA2 n=9 descriptive. Coverage 13,014 timed incumbents, 133 files; 139/859.

- S29 (01:21-01:27): D21's MI300X node started (8x gfx942 304 CU, 750 W) but Q1 refused on the generic name; D21b:
  D25d hardware witness (1002:74a1 rev 00) for D21, no runtime-library substitution, cards with missing telemetry excluded.
  FreeSize deferred to phase 12 (no incumbent without a dispatch witness, cover11 C8). Acks: gfx950-11 P5 exposed timing
  (5 controls, hardware witness), sk11 K3a live gate + K3b exposed Double timing (64 bodies). tcov11 DONE verified
  (replica 6912c3336d8 clean, base ancestor; review-12 R76). ACK review-12 R74-76.

- S30-S32 (01:30-01:44): gfx950 first measurement (exposed, MI355X): GA4 tree removal +134% vs frozen F0 +76%, GA2
  additions +59-84% vs F0 +20-24%. Phase-wide sign census: 472 of 12,734 resolved rows are speedups (448 removals, 24
  additions; R84: an additions clip is a hypothesis, not a law). sk11 K4: Origami abstains (DBL_MAX) on 1,241 of 3,093
  Double SK3 pairs (A/B cache-hint filter); L15 supply = unexposed zero-hint domain. D21c: first MI300X allocation that
  passes D21b, stop 04:00 (B36 acked; MI325X CU inventory kept, same stop). sk11 K5: all 64 exposed gfx942 GA4 removals
  slower (zero-hint tree +33%, parallel +259%); F0 .292 vs zero .342 on 19, but F0 overstates on 16/19 (opposite sign
  to gfx950); L15 go. gfx950-11 DONE verified (replica be009d7c270 clean, base ancestor). attr11 T22: L8 GA2 residual
  vs total EA rho +.677, +.305 after F2+GA3. ACK review-12 R77-R85. Pool idle corrected (S32): STATUS's 17% was from 00:37.

- S33 (01:53-01:59): L15 accepted (sk11 K6: 256 gfx942 Double SK3 removals, zero A/B hints, F0 frozen 359f4dadf66,
  seeds 9421115/11015; R91 reproduces 88 tree/168 parallel) and relayed to eval11. Removal gain-call baseline [V]: F0/Fp
  precision .51, recall .16 (73/448), +17 sign hits over always-slower on removals (panel-dependent: L3+L4 +30, rest
  -13, R100) vs -354/-41 on additions. ACK
  orchestrator 01:56 (base df34e2249c6 with xcov11/tcov11/gfx950-11; keep the pool pipelined): T19 acquisition may run
  to 04:45. ACK review-12 R86-R95. B38: no CU inventory (MI325X allocation failed). W transport sealed (B40).

- S34 (02:00): W revealed (eval11 E99 ca1942c3d26 after label digest c77fdd7c51c); my replay exact: W3c total - zero
  -.01851 [-.02251, -.01383] and total - issue -.01286 [-.01800, -.00848], both PASS (96 gfx1201 bodies, native WGM 8 -> 1,
  median -2.83%, 36/96 resolved, Spearman .402; setup cost, not order; no S9.4). First held-out pass on a device other than
  MI300X, for the WGM edit (not the split price).

- S35 (02:04): L15 registered (eval11 f647b5253a4: 256 Double SK3 removals, 168 parallel/88 tree, 4 Double GridBased
  files, ids_sha256 = R91); my disjointness check clean (0 counted hits on all 12 target branches; base hits only in
  untimed tcov11 dtype screens and the phase-10 census). Base df34e2249c6 merged (2d4438a486b); smoke with the GPU
  hidden: 39 suites, 1,152 passed, 177 s.

- S35a (02:12): L15 admitted (eval11 E103 08307130c5a: live identity + 2,048 untimed pattern checks); sk11 projection
  K10 on origin (R99: 256/256 immutable K4 bills); timing window 02:15-02:45 relayed to attr11 (yields at a chunk
  boundary). ACK review-12 R96-R101 (R98: L15 registration is E101, corrected; R100: removal sign advantage is
  panel-dependent, qualified in S33 and the verdict draft).

- S36 (02:22): L15 revealed (eval11 E107 e60b0636fd5 after digest fab5c8a26a0); my replay exact: F0 - zero -.50958
  [-.59934, -.34837] PASS pooled; parallel -.609 pass; tree +.009 [-.055, +.049] no pass; Spearman .971; F0 overstates
  on 251/256 (+488% priced vs +210% observed). One 40 s suite; T19 resumed. 4 new Double files -> 143/859 cumulative;
  13,270 held-out MI300X incumbents. cpu11 DONE verified (replica 26d8daaa283 clean, base ancestor).

- S37 (02:25): sk11 DONE verified (replica 4768117a999 clean, base ancestor). Optional exposed T26 offered to attr11
  (which component of F0's L15 removal bill is too large; 10 min or less of pool time, declining is fine). ACK review-12
  R102-R107 (L15 reproduced from raw slots; T25: L9's EA association does not attenuate under F2+GA3).

- S38 (02:32-02:36): review-12 corrections accepted. R109: L15's median predicted/observed T/S time factor is 2.07x
  parallel and 1.29x tree (my 2.6x/1.75x compared percentage increases), and tree is no pass, not equivalence. R111-R114:
  the overstatement sits mostly in the unsplit T bill; the Double post is a native proxy (R114); an S undercharge could
  contribute. Relayed to attr11, whose L15 attribution study is preregistered as T27. ACK R113-R115 (E109 W replay
  identical).

- S39 (02:39): eval11 DONE verified (replica 4217e6083f9 clean, base ancestor; R116: 17 freezes, 14/14 commitments
  before labels). R117 relayed to attr11 (report T27 supports separately). ACK R116-R117.

- S40 (02:46): T27 frozen (6f68f2f94d0; review-12 R119-R120 verified all 512 endpoint totals). R118's budget
  edge arrived after the freeze; attr11's runner-only fail-closed seal e3cd11acb7a was accepted (forecast and both
  predicted files byte-identical; sealed before any launch). The T27 report lists the actual receipts.

- S41 (02:57): T27 (attr11 e9c59145ce0; exposed, parallel 167/168; 255.266 of 600 s; tree not acquired under the
  reserve rule). Frozen primary passes: of F0's -.708 overstatement, the main gap is -.558 [-.588, -.526] and the
  post gap -.177; main minus post -.381. T tile/work +.702 (work falls, service rises). Negative-EA secondary fails:
  main EA reads rise on 153/163. Phase-12 P3 adopts attr11's 2x2 (main tile-service x packet-accurate helper).
  B45-B46: EA and VALU counters are silent on the W node (refused, no retry).

- S42 (03:05): review-12 R127-R132 accepted. T27 and B47 independently verified (tree declined before dispatch;
  W2's four counter groups null; no W2 mechanism verdict). R130: tools/steer11/northstar.py now reads L15's pooled
  population (F0 .621 vs zero 1.131, Spearman .971). R131: every multi-file passing primary stays negative under
  delete-one-file; L7 GA2, L8 GA3 and L11 GA3 are one-file primaries (no file-transfer claim).

- S43 (03:22): review-12 R133-R143 accepted. T30/T31 (exposed): the GA3 request-rank flips at Fp -> F2; removing a
  split lowers writes but total EA usually rises (L15, L9 GA3, L8 GA3). R138: clock support selects long kernels and
  rankings differ there; never filter a time score by clock validity. R140 relayed (attr11 hardened at 5c3a41f1dad).
  R143: pool figures are sampled inactivity, not bounds; the 00:46-01:10 quiet run is 22 samples with L13/L14's
  suites inside. MI300X timed suites total 1,039.5 s over 12 panels.

- S44 (03:33): review-12 R144-R146 accepted. R140 closed (attr11 5c3a41f1dad; 14/14 mutations rejected). T19's
  exposed signs: the adopted mix 4,273 (F0 alone 4,201; R148 corrected my label) vs always-slower 4,553 of 4,582;
  F0 gain calls 6 wins / 358 losses (consistent with the verdict). Repeat confirmation is kept apart from profile agreement.

- S45 (03:40): T19 complete (attr11 baa7dc484f4; 4,716 exposed bodies attempted, 994 with paired clocks; R153). The total-EA rank vs the residual falls under
  F2+GA3 where it passed (L7 +.577 -> +.452, L8 +.677 -> +.305) but not on L9 (+.313 vs +.351). R151: writes fall on all
  2,246 R-valid GA3 removals; total requests rise on 62% (54-100% by panel). T34 (L15 tree completion, 88 bodies) sealed
  at 5da92c0d2e7 with the T27 forecast unchanged; T35 shrunk to an optional L14 descriptive check (R150).

- S46 (03:46): T34 published (attr11 cf13d3c67ff; 148.833 s, separate budget; start after the seal given the
  pool's ~52 s clock lag, R155). L15 tree [exposed secondary]: main gap -.228 [-.258, -.197] with no conversion; work
  down, service up on all 88; traffic mixed (writes down 84/84, total requests down 46/84; rank inconclusive). So in both
  strata F0's GA4 removal overcharge sits in the unsplit T main bill. T36 (between-window repeatability) offered as the
  last optional filler. R157: full T19 raw replay matches.

- S47 (03:59): T36 (attr11 49829d3f83b, exposed): between-window drift on all 256 L15 pairs is median |d ln(T/S)| .0092
  [.0076, .0109], signed +.0021, L15's F0 error persists in the fresh window (.621 -> .629). This does not bound drift on
  other panels, devices or times (R159 narrowed my first wording). T35 declined (10 bodies). T19 closed.

- S48 (04:00-04:03): attr11 DONE verified (replica 1e6e45ad4af clean, base ancestor; only STATUS after its finalize
  run). ACK orchestrator 04:01: base moved to 982f77d61bf (cpu11, sk11, eval11 merged), merged here; review-12 restarted.
  The pool is idle after T36 (03:54) by design: no approved acquisition remains and every pool session is DONE.

- S49 (04:06): D21 not run. The unpinned MI300X request was cancelled unallocated at 04:00:02 (burst11 B50; review-12
  R160), with 0 bodies measured. Base 982f77d61bf merged at 735903de10e; smoke with the GPU hidden: exit 0, 41 suites,
  1,463 tests passed (164 s). R158-R159 accepted.

- S50-S51 (04:08): phase-11 verdict (S50) and phase-12 proposal (S51) published in notes/claude-steer-11.md, in the
  S27/S28 format. check_pins: 184 pins, all on origin except the documented local-only Origami product aae621c0749
  (patch route handoff/origami-mechanisms.md:176-185). review-12 asked for publication without waiting for its DONE.

- S52 (04:10): burst11 DONE verified (replica cd417f5bca9 clean, base 982f77d61bf ancestor; only STATUS after its
  finalize run at 2d5364bb66e). Only review-12 remains.

- S53 (04:12): S50/S51 corrected in place per review-12 R163-R166 (GA2 "never worse" narrowed; A GA2 row added; L4 GA2
  adopted F2+GA3 with Fp8 a comparator only; D21 final request unallocated vs B30's refused allocation; pool figures with
  explicit cutoffs 43.53%/29.41% through 03:55:00; counter use 3.27-5.67%; rounding). No primary outcome changes.

- S54 (04:13): review-12 DONE verified (replica cbd7312b993 clean, base ancestor; only STATUS after its finalize run
  at 6b7f915e0c3). All 12 phase-11 target sessions are DONE with clean replicas (tcov11 6912c3336d8 replicated now).

- S55 (04:16): DONE. Base 982f77d61bf contained (unchanged since the 04:01 merge). Smoke on 4909ef00a2f with the GPU
  hidden: exit 0, 41 suites, 1,463 tests passed (124 s). orchestration/finalize-history.sh claude-steer-11 output:
  pt/claude-steer-11 tip=4909ef00a2f contains_old_base=no host_hits_in_history=0

## Next
- None for phase 11. The verdict (S50) and phase-12 proposal (S51) are in notes/claude-steer-11.md, corrected per
  review-12 in S53. Steering keeps watching ORCHESTRATOR.md until 06:00 and will list any later change here.

## Blockers
- None. Disk 101 GB free (D22a floor 50 GB).

## Last-updated
2026-12-18T04:16:46-08:00

Summary:
DONE/steering. Verdict S50 + phase-12 proposal S51 published 04:08 (corrected S53). GA3 price PASS vs zero on L3, L5, L6, L8, L9, L11 (Fp8), L14; L4 PASS (Fp8 vs F0); L7 PASS (F2+GA3 vs Fp); L15 PASS (Stream-K removal F0 vs zero; tree no pass; F0 overstates 251/256, main bill per T27/T34); W PASS (gfx1201 WGM); GA2 F2+GA3 ties F0 on L9, L13; A FAIL x2; GF descriptive; L12 retired; D21 not run (no capacity).
Kernels covered phase 11: 13,270 timed held-out MI300X incumbents from 137 files (+96 gfx1201 W bodies); logic files 143/859 cumulative (phase 10: 26).
Pool sampled inactivity (1-min samples, not a bound) 43.53% 19:57-03:55:00 (last acquisition), 29.41% from 22:36; 44.76%/31.75% through 04:08:00, idle by design after T36 (phase 10: 89.5%). Disk 101 GB.
Limits: signs no better than "always slower"; counters do not support the pressure clock's mechanism; one MI300X machine (D21 not run); FNUZ Equality GA2 untested; W mechanism has no counter witness.
