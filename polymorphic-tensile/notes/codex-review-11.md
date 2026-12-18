# Phase 10 independent review — December 17, 2026

Paths relative to `polymorphic-tensile/` except `shared/`. All replays here
are offline. No change to dispatch, no new performance edge or measurements.
R28/S6 applies: do not send labels to an open forecaster. `tools/review10_watch.sh`
records observations of fork refs (UTC in private `origin.tsv`), upper bounds
on publication, not server push times. Commit dates alone do not prove order.

## R1 — independent registrations, not timing clearance

* `python3 -B tools/review9_panel.py graph/perfwave9/e-plan.json`:
  SHA-256 `c70dd922bd589a06d4fa94303a17cffb2283715837ce602fe11ebce1cbe15cdc`.
  78 image hashes, 506 unique GA3 incumbents in 19 bands, zero overlap.
  `tools/review9_panel.py:prior,inspect_table,main` closes UID, symbol and
  binary text aliases from five gfx942 releases, verifies grid picks, problems,
  size mappings and starts against phase 5–7 ledgers, waves 1–3, split8,
  underfill, axes, queue and A/B/C/D. 160 have multiple natural starts.
* `python3 -B tools/review10_panel.py` at evaluator `d41367a66ca`: all 883
  P20 cases map back to exposed A/B/C, no E collision. All 1,012 192-byte
  main packets (`graph/eval10/e-packets.tsv`, SHA-256 `6106666b9d78a84b1258364dc90de291ac64bbf63898ea134996f98cd6ac8bf9`)
  bind to the serialized command hashes. Decoded strict S→T, no helper,
  same symbol/index/UID, dimensions, WGM, grid and width checked against
  registration. 128 each 1→2, 2→1 and 4→1; 122 8→1. Reconstructed 52 hash
  replicas (13 per cell). These are launch plans, not live launch evidence.
* `python3 -B tools/review10_rdna.py` at `b148bf1764b` reproduced all 264
  gfx1201 registered bodies and control words. `tools/review9_rdna.py:inspect`
  checks grid picks and closes aliases including zero-stripped code over the
  release. The 1,300 axis and 264 previous registrations span 1,506 such
  text groups. No historical or archive overlap. 212 dense, 24 controls,
  16 band8, 10 packN, 2 packM. Reproduced 92 hash replicas in seven groups.
  Phase-9 regression run at `daafdb1f540` still clears all 264 registrations
  before archive filtering. `43941be1dd5:shared/origami/src/origami/gemm.cpp:memory_latency_impl`
  changes max to L2 + max(MALL, DRAM) only on opt-in; `gemm_extensions.cpp:estimate_with_serial_l2`
  guards static single-part gfx1201. No constant change in that diff.
