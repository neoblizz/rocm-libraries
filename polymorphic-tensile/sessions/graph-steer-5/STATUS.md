Phase: RESEARCH

## Done
- Read specs (graph-steer-5, graph-predict-5, graph-origami "Scope and roles", codex-demand, codex-splitx, codex-review-6),
  notes/graph-origami.md sections 9-13, notes/claude-steer.md S1-S7 and the ext note (origin/pt/codex-origami-ext).
- T0 (22:08): steering to both targets (base + replay test, order of work, probe and panel checklists, item C gate).
- T1 (22:10): acknowledged ORCHESTRATOR.md 22:06 (north star; MI300X primary; splitx owns the gfx1201 track; launch
  identity from serialized mapping + packet). Merged f117d96005a; gfx942 primary panels; probe on MI300X.
- T2/T3 (22:16/22:19): codex-review-6 R2-R3 addressed: explicit APPROVED <step> <commit> only; F count 89 indices;
  authenticated, strict ledger with lookup vs admit.
- T4 (22:24/22:26): demand probe A2a not approved (O1: transfer law dropped the low-demand penalty; O2-O4).
  APPROVED panel 5ecb01fd1f7 (splitx B1): independent admit 0 hits on both lists; recommendations R-a (underfilled
  support), R-b (environment class), R-c (StreamK/MLPNet files claim the same problem type).
- T5 (22:32): APPROVED probe 461c2e21081 (demand A2b; two-knot law verified). Acquisition needs a separate
  APPROVED acquisition after the fail-closed service fix (codex-review-6 R7.14).
- codex-review-6 R4-R7 addressed: item 8 accepted (exposure follows the incumbent; T2.1 allowance withdrawn; ledger
  schema 4 adds all 45 shipped P2 gfx942 incumbents resolved from logic: hard UIDs 211->232, macros 150->162);
  item 12 (one-to-one crosswalk, tile vs macro/name, screen scope; 7/7 tests); items 13-14 endorsed to targets.
  B1 re-admitted on ledger f2459165... (0 hits, exit 0); codex-review-6's own --steering check: 0 missing keys.
- T6 (22:38/22:41): APPROVED acquisition 59a2510d330 (demand probe windows 00-26, MI300X bare node; service diagnostics
  quarantine verified 6/6). APPROVED workspace a8dad317c11 (splitx B3: one corrected untimed gate for the 8 gfx942
  pre-dispatch workspace stops and the 34 unattempted gfx1201 cases; 4 status-3 refusals stay in the denominator).
- T7: demand window 00 failed in the loader before main (glibc mismatch, no dispatch; refused.json published).
  APPROVED acquisition a493078a3d0 (A2d: target-built host, identical device sections). codex-review-6 R10 resolves
  items 8 and 12 on ledger 4 and agrees with T6 on the four status-3 refusals.
- T8: reviewer R11 item 17 reconciled: added the exact design-pin line APPROVED workspace 1d8c067bffa... (full SHA,
  as splitx's prepare.py checks); code pin a8dad317c11 must be the gate's --pin; full SHAs for all future approvals.
- T9: demand MI300X probe 27/27 windows (2030b852aea); my CPU replay reproduces constants.json byte for byte: mall, hbm,
  exposure null, l2_candidate false. APPROVED constants 15ac5d5179f (null). Item C CLOSED for phase 5. Demand steered
  to a prospective MI300X panel (ext vs stock vs zero; ext+demand identical by construction; publish ext-vs-stock diffs).
- T10/T11: reviewer R13 item 18 (A2d start vs approval). T10 read the remote receipt clock as a breach; T11 corrects it:
  demand's bracket shows the remote clock ~52 s behind, so window 00 began ~2-46 s after my approval (consistent with
  compliance, unverifiable). Safeguards kept: approval-line check, issued UTC on approvals, clock brackets in receipts.
  splitx D1/D2 accepted (128 MiB logical WorkspaceCheck explains all 4 refusals; dense reduction payload).

## Next
- demand: review the MI300X panel registration (ledger 4 + splitx exclusions, launch identity, ext-vs-stock diff rows,
  MDE), then the freeze; watch the acquisition.
- splitx: corrected-gate results; D1/D2; freeze review with post-gate support and recomputed MDE.
- Read codex-review-6 each round; draft the phase-5 verdict table as results land.

## Blockers
- None. Orchestrator ORCHESTRATOR.md has no steering after 22:06 (acknowledged).

## Last-updated
2026-12-16T22:54:23-08:00

Summary:
A: MI300X demand probe done (27/27); replayed exactly; no demand constants (mall/hbm/exposure null); APPROVED constants.
A next: prospective kernel-disjoint MI300X panel scoring ext and stock vs zero (ext+demand = ext on gfx942).
B: splitx panel approved; first gfx942 gate 13/25 pass, 4 refusals kept; corrected gate approved for 8 + 34 cases.
Item C CLOSED for phase 5: no MALL/HBM counters on MI300X and the 19 MiB L2 candidate is false.
Reviewer codex-review-6 R12: no open steering items; ledger 4 has 0 missing keys.
