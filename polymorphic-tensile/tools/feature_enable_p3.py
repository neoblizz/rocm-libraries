#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: feature_enable_p3.py <select|predict|fingerprint|fpreport|profverify|ids|xccreport|devreport> [options]

Phase 3 of notes/feature-enable.md (section 12): make work stealing run on the
incumbents' own tuned kernels and measure it against predictions frozen first.

The graph edit. Phase 2 requested stealing as WorkAssignment=Hybrid + WQS=1;
the host resolved it to StaticGrid because the Hybrid -> dynamic edge is a
per-call API node (streamk_tile_scheduling, default OFF:
ContractionSolution.cpp:6287-6291), never a logic node. Phase 3 rewires the
assignment node instead: WorkAssignment StaticGrid -> DynamicWorkQueue (sk4),
plus WorkQueueStealing=1 (sk4_ws). A DynamicWorkQueue kernel always launches
dynamic (ContractionSolution.cpp:6705-6706); nothing else in the state changes.

  select       Phase-3 cell table: the phase-2 frozen rows of the chosen cells,
               unchanged, for `feature_enable_p2.py mklogic --variant sk3
               --variant sk4 --variant sk4_ws`.
  predict      Per cell, the frozen prediction of every arm vs the incumbent:
               sk3 keeps its phase-2 prediction; sk4 / sk4_ws come from the
               host's dynamic decomposition (StreamK.cpp Dynamic::computeSplit,
               transcribed in dynamic_split), the per-XCD queue schedule
               (queue_makespan) and the phase-2 critical-path terms
               (feature_enable.predict_entry). Writes delta_best_<arm>,
               delta_worst_<arm>, predicted_delta_<arm>, decision_<arm> for
               `feature_enable_p2.py analyze`. Commit it BEFORE any timing.
  fingerprint  Stealing fingerprint: predicted makespan (in work items) of WQS0
               and WQS1 for `items` whole tiles on a grid capped at G
               (TENSILE_PERSISTENT_MAX_CUS), and their ratio.
  fpreport     Measured fingerprint runs (fe2_run.py, one cap per run) through
               the analyze replay, S/Q S/A Q/A contrasts next to the frozen ratio.
  profverify   Re-verify every profiled frame (per-XCC counters, gfx950 device
               time) with the v7 fail-closed drivers offline; certified CSVs.
  ids          Trusted (index, UID, name, kernel) table of a compiled library,
               for feature_enable_p2.py analyze --ids.
  xccreport    Per-XCC tile equivalents, S - Q, net items moved, conditional
               ring-steal counts from the certified counter CSV.
  devreport    Device vs host time per cell and arm from the certified trace CSV.

Examples:
  ./feature_enable_p3.py select --frozen ../data/feature_enable_p2_frozen_gfx942.csv \\
      --cells 3,6,8 --out ../data/feature_enable_p3_cells_gfx942.csv
  ./feature_enable_p3.py predict --cells-table ../data/feature_enable_p3_cells_gfx942.csv \\
      --logic-dir ~/pt-data/feature-enable-p3/logic942 --cu 304 \\
      --out ../data/feature_enable_p3_frozen_gfx942.csv
  ./feature_enable_p3.py fingerprint --items 304 --grids 8,12,14,15,16
  ./feature_enable_p3.py fpreport --run RUN/fp14v5 --run RUN/fp15v5 --run RUN/fp16v5 \\
      --frozen ../data/feature_enable_p3_frozen_gfx942.csv --logic-dir LOGIC942 \\
      --names NAMES942.csv --cells cells942_fp.txt \\
      --pred ../data/feature_enable_p3_fingerprint_pred.csv --out fp.csv
"""

import argparse
import csv
import heapq
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import feature_enable as fe  # noqa: E402

#: origami per-arch XCD count = baked work-queue count (StreamK.cpp:155-170).
NUM_QUEUES = {"aquavanjaram": 8, "gfx942": 8, "gfx950": 8}
#: per-queue counter stride: one cache line (StreamK.cpp:184-191).
CACHE_LINE = 128
#: ContractionSolution.hpp:123.
FLAG_ELEMENTS = 2048


# ---------------------------------------------------------------------------
# the queue schedule
# ---------------------------------------------------------------------------

def queue_makespan(items, grid, steal, num_queues=8, slots_per_queue=None, item_time=None,
                   stats=None):
    """Makespan, in item times, of `items` work items on `grid` workgroups
    (WorkAssignment.py fetch loop; host queue layout StreamK.hpp:355-370):

      item i sits in queue i % num_queues; workgroup r's home queue is
      r % num_queues (its raw launch rank; the dispatcher deals ranks round
      robin over the XCDs, so the home queue is the workgroup's XCD); a
      workgroup pops its home queue until the first empty fetch; with stealing
      it then latches "home empty" (sticky) and pops only (q+1) % num_queues
      until that one is empty too, then exits.

    slots_per_queue (default: unlimited) bounds how many workgroups of one
    queue/XCD are resident at once: a grid above the resident capacity starts
    its later ranks as earlier ones exit. Every item takes item_time(i)
    (default 1). Ties go to the lower rank. Returns (makespan, items stolen).

    stats (a dict) receives per victim queue: `misses` (empty fetches: one per
    home workgroup, plus one per stealing neighbour) and `stolen` (items a
    neighbour actually took). Misses are fixed by the grid alone; only
    `stolen` is a useful transfer."""
    if items <= 0 or grid <= 0:
        return 0.0, 0
    cost = item_time or (lambda i: 1.0)
    queues = [list(range(q, items, num_queues)) for q in range(num_queues)]
    head = [0] * num_queues
    ranks = [list(range(q, grid, num_queues)) for q in range(num_queues)]
    cap = slots_per_queue or grid
    nxt = [min(cap, len(ranks[q])) for q in range(num_queues)]
    heap = [(0.0, r) for q in range(num_queues) for r in ranks[q][:nxt[q]]]
    heapq.heapify(heap)
    stealing = [False] * grid
    makespan, stolen = 0.0, 0
    misses, taken = [0] * num_queues, [0] * num_queues

    def exit_(now, q):
        nonlocal makespan
        makespan = max(makespan, now)
        if nxt[q] < len(ranks[q]):                 # a waiting rank takes the slot
            heapq.heappush(heap, (now, ranks[q][nxt[q]]))
            nxt[q] += 1

    while heap:
        now, r = heapq.heappop(heap)
        q = r % num_queues
        if not stealing[r]:
            if head[q] < len(queues[q]):
                i = queues[q][head[q]]
                head[q] += 1
                heapq.heappush(heap, (now + cost(i), r))
                continue
            misses[q] += 1
            if not steal:
                exit_(now, q)
                continue
            stealing[r] = True
        s = (q + 1) % num_queues
        if head[s] < len(queues[s]):
            i = queues[s][head[s]]
            head[s] += 1
            stolen += 1
            taken[s] += 1
            heapq.heappush(heap, (now + cost(i), r))
            continue
        misses[s] += 1
        exit_(now, q)
    if stats is not None:
        stats.update(misses=misses, stolen=taken)
    return makespan, stolen


# ---------------------------------------------------------------------------
# the host's dynamic decomposition
# ---------------------------------------------------------------------------

def tree_fixup_exceeded(tiles, iters, grid, threads):
    """StreamK.hpp:786-804 (exceedsTreeFixupBounds)."""
    max_tiles = (2 ** 32) // max(threads, 1)
    return iters >= 65536 or (grid > 0 and tiles * iters // grid >= 65536) \
        or tiles * iters >= max_tiles


def dynamic_split(tiles, iters, cu, occupancy, partial_tile_bytes, workspace, batch,
                  allow_split, uneven=True, threads=256, num_queues=8, max_cus=0):
    """The launch of a DynamicWorkQueue (SK4) kernel, transcribed:

      ContractionSolution::streamKDynamicDecomposition (ContractionSolution.cpp:7960-8040)
        staticGrid = selectStaticGrid(tree), or tiles past the tree-fixup bounds;
      StreamK::Dynamic::computeSplit (StreamK.cpp:304-386)
        allWhole = splitTiles(0, 2): items = tiles, grid = min(items, resident);
        split = staticGrid / tiles when allowSplit and staticGrid is a multiple
        of tiles above it, kept only with >= 2 parts whose partials fit the flag
        region (2048 - 8 queues x 128 B / 4 = 1792 slots) and the workspace;
        then grid = min(items, resident, flag slots);
      residentGrid = CU x max(occupancy, 1), capped by TENSILE_PERSISTENT_MAX_CUS
        (StreamK.cpp:423-430);
      getPersistentGridImpl (ContractionSolution.cpp:7598-7800): the grid is
        raised to min(items, queues), then (tree reduction) a grid past the
        tree-fixup bounds becomes tiles (or CU x occupancy).

    Hybrid's parallel path is not reachable from SK4. Returns a dict."""
    resident = cu * max(1, occupancy)
    if max_cus > 0:
        resident = min(resident, max_cus)
    flag_slots = FLAG_ELEMENTS - (CACHE_LINE * num_queues) // 4
    static_grid, note = tiles, ""
    if allow_split and tiles > 0:
        budget = min(cu, max_cus) if max_cus > 0 else cu
        g, note = fe.sk_grid(tiles, iters, budget, occupancy, partial_tile_bytes, workspace,
                             batch, reduction_parallel=False)
        static_grid = tiles if tree_fixup_exceeded(tiles, iters, g, threads) else g
    sk_tiles, split, per_item = 0, 2 if uneven else 2, iters
    items, grid = tiles, min(tiles, resident)
    if allow_split and tiles > 0 and static_grid > tiles and static_grid % tiles == 0:
        want = static_grid // tiles
        if uneven:
            sp = min(want, iters)
            ipw = math.ceil(iters / sp)
        else:
            ipw = math.ceil(iters / want)
            sp = math.ceil(iters / ipw)
        slots = tiles * sp
        if sp >= 2 and slots <= flag_slots and slots * partial_tile_bytes <= workspace:
            sk_tiles, split, per_item = tiles, sp, ipw
            items = tiles * sp
            grid = min(items, resident, flag_slots)
        else:
            note = note or "partials do not fit: whole tiles"
    if not sk_tiles:
        split = min(2, iters) if uneven else math.ceil(iters / math.ceil(iters / 2))
    grid = max(grid, min(items, num_queues))
    tree_fallback = tree_fixup_exceeded(tiles, iters, grid, threads)
    if tree_fallback:
        grid = cu * max(1, occupancy) if tiles >= (2 ** 32) // threads else tiles
    return {"static_grid": static_grid, "sk_tiles": sk_tiles, "split": split, "items": items,
            "grid": grid, "iters_per_item": per_item, "whole": sk_tiles == 0,
            "tree_fallback": tree_fallback, "resident": resident, "note": note}


def predict_dynamic(fr, cu, workspace, steal, allow_split, noise, num_queues=8, max_cus=0):
    """Predicted delta of the sk4 (steal=False) / sk4_ws (steal=True) edit vs the
    incumbent in the phase-2 critical-path units (mainloop iterations): the
    makespan of the queue schedule times the iterations per item, plus the
    arrival-fixup term of split tiles (c_fix per partial read, best: one,
    worst: all split+1 serialised), against the incumbent's dp_waves x
    ceil(iters / gsu) (feature_enable.predict_entry)."""
    tiles, iters = int(fr["tiles"]), int(fr["iters"])
    mt0, mt1, du = int(fr["mt0"]), int(fr["mt1"]), int(fr["depthu"])
    gsu = max(1, int(fr["gsu_eff"] or 1))
    occ = max(1, int(float(fr["occupancy"] or 1)))
    batch = max(1, int(fr["B"] or 1))
    bpe_c = int(float(fr["ws_bpe"] or 4))
    dt_a = fr.get("pt_DataTypeA") or fr.get("pt_DataType")
    bpe_ab = fe.DTYPE_BYTES.get(int(dt_a), 2) if dt_a not in (None, "") else 2
    dp_grid = tiles * gsu
    slots = cu * occ
    dp_waves = math.ceil(dp_grid / slots)
    dp_path = dp_waves * math.ceil(iters / gsu)
    d = dynamic_split(tiles, iters, cu, occ, mt0 * mt1 * bpe_c, workspace, batch,
                      allow_split, num_queues=num_queues, max_cus=max_cus)
    per_queue_slots = max(1, d["resident"] // num_queues)
    rounds, stolen = queue_makespan(d["items"], d["grid"], steal, num_queues,
                                    slots_per_queue=per_queue_slots if d["grid"] > d["resident"]
                                    else None)
    path = rounds * d["iters_per_item"]
    if d["whole"]:
        fix_lo = fix_hi = 0.0
    else:
        c_fix = (2.0 * mt0 * mt1 * bpe_c) / ((mt0 + mt1) * du * bpe_ab)
        fix_lo, fix_hi = c_fix, (d["split"] + 1.0) * c_fix
    d_scaled = (path + fix_lo) / dp_path - 1.0
    d_saturated = (path + fix_hi) / dp_path - 1.0
    lo, hi = min(d_scaled, d_saturated), max(d_scaled, d_saturated)
    return {**{f"dyn_{k}": v for k, v in d.items()}, "dyn_rounds": rounds,
            "dyn_stolen": stolen, "dyn_path": path, "dp_path": dp_path,
            "delta_best": round(lo, 4), "delta_worst": round(hi, 4),
            "predicted_delta": round(0.5 * (lo + hi), 4),
            "decision": "candidate" if lo < -noise else "keep"}


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------

def cmd_select(args):
    with open(args.frozen, newline="") as fh:
        rows = list(csv.DictReader(fh))
    want = [c.strip() for c in args.cells.split(",") if c.strip()]
    have = {r["cell"]: r for r in rows}
    missing = [c for c in want if c not in have]
    if missing:
        sys.exit(f"cells not in {args.frozen}: {missing}")
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        for c in want:
            w.writerow(have[c])
    print(f"wrote {args.out}: {len(want)} cells")
    return 0


def _arrival_ok(logic_dir, manifest_row):
    """SupportStreamKArrivalFixup of the sk4 edit (Solution.py:607-613): no
    DebugStreamK, no PrefetchAcrossPersistent, not a handwritten custom kernel
    (gfx942/gfx950 have the returning scalar atomic)."""
    import yaml
    path = Path(logic_dir) / manifest_row["out_file"]
    with open(path) as fh:
        data = yaml.load(fh, Loader=getattr(yaml, "CSafeLoader", yaml.SafeLoader))
    idx = int(manifest_row.get("sk4_built_index") or manifest_row["sk4_index_in_file"])
    st = next(s for s in data["Solutions"] if int(s["SolutionIndex"]) == idx)
    ck = st.get("CustomKernel")
    handwritten = isinstance(ck, dict) and ck.get("name") and not ck.get("generated")
    return (int(st.get("DebugStreamK", 0) or 0) == 0
            and not int(st.get("PrefetchAcrossPersistent", 0) or 0)
            and not handwritten)


def cmd_predict(args):
    with open(args.cells_table, newline="") as fh:
        cells = list(csv.DictReader(fh))
    with open(Path(args.logic_dir) / "manifest.csv", newline="") as fh:
        man = {r["cell"]: r for r in csv.DictReader(fh)}
    out = []
    for fr in cells:
        row = dict(fr)
        # sk3: the phase-2 prediction, unchanged
        for k in ("delta_best", "delta_worst", "predicted_delta", "decision"):
            row[f"{k}_sk3"] = fr[k]
        mr = man.get(fr["cell"])
        arrival = _arrival_ok(args.logic_dir, mr) if mr and mr.get("sk4_index_in_file", "") != "" \
            else False
        row["sk4_arrival_fixup"] = arrival
        for arm, steal in (("sk4", False), ("sk4_ws", True)):
            p = predict_dynamic(fr, args.cu, args.workspace, steal, arrival, args.noise_floor)
            for k, v in p.items():
                if k.startswith(("dyn_", "dp_path")):
                    row[f"{arm}_{k}"] = v
                else:
                    row[f"{k}_{arm}"] = v
        out.append(row)
    cols = []
    for r in out:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols)
        w.writeheader()
        w.writerows(out)
    print("| cell | stratum | tiles | iters | gsu | sk3 [best, worst] | sk4 parts = items / grid "
          "| sk4 [best, worst] | sk4_ws rounds (stolen) | sk4_ws [best, worst] |")
    print("|---:|---|---:|---:|---:|---|---|---|---|---|")
    for r in out:
        print(f"| {r['cell']} | {r['stratum'].split()[0]} | {r['tiles']} | {r['iters']} | "
              f"{r['gsu_eff']} | [{float(r['delta_best_sk3']):+.1%}, {float(r['delta_worst_sk3']):+.1%}] | "
              f"{'whole' if r['sk4_dyn_whole'] else str(r['sk4_dyn_sk_tiles']) + 'x' + str(r['sk4_dyn_split'])}"
              f" = {r['sk4_dyn_items']} / {r['sk4_dyn_grid']} | "
              f"[{r['delta_best_sk4']:+.1%}, {r['delta_worst_sk4']:+.1%}] | "
              f"{r['sk4_ws_dyn_rounds']:g} ({r['sk4_ws_dyn_stolen']}) | "
              f"[{r['delta_best_sk4_ws']:+.1%}, {r['delta_worst_sk4_ws']:+.1%}] |")
    print(f"wrote {args.out}")
    return 0


def cmd_fingerprint(args):
    rows = []
    for g in [int(x) for x in args.grids.split(",")]:
        s0, s1 = {}, {}
        m0, _ = queue_makespan(args.items, g, False, args.queues, stats=s0)
        m1, stolen = queue_makespan(args.items, g, True, args.queues, stats=s1)
        rows.append({"items": args.items, "grid": g, "rounds_wqs0": m0, "rounds_wqs1": m1,
                     "ratio_wqs1_wqs0": round(m1 / m0, 4), "stolen_items": stolen,
                     "stolen_by_victim": "-".join(map(str, s1["stolen"])),
                     "misses_by_victim_wqs0": "".join(map(str, s0["misses"])),
                     "misses_by_victim_wqs1": "".join(map(str, s1["misses"]))})
        print(rows[-1])
    if args.out:
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        print(f"wrote {args.out}")
    return 0


def cmd_fpreport(args):
    """Fingerprint runs (synthetic case 111: cell 11's names on a 304 x 1024 x
    16384 problem, grid capped by TENSILE_PERSISTENT_MAX_CUS) through the
    analyze replay (feature_enable_p2._bind_log / _validation_problems, every
    logged call re-checked), then S/Q, S/A and Q/A on per-call host us: mean,
    min-call, floor max(1%, both arms' own pair nulls), per block and the
    matched-position estimate, next to the frozen ratio for that cap."""
    import feature_enable_p2 as p2
    with open(args.frozen, newline="") as fh:
        base = {r["cell"]: r for r in csv.DictReader(fh)}[str(args.names_cell)]
    exp = p2._expected_names(args.logic_dir, args.names).get(int(args.names_cell), {})
    with open(args.pred, newline="") as fh:
        pred = {int(r["grid"]): r for r in csv.DictReader(fh)}
    cells_args = {}
    for line in open(args.cells):
        f_ = line.rstrip("\n").split("|")
        if len(f_) > 1 and f_[1].strip():
            cells_args[int(f_[0])] = f_[1]
    out = []
    for d in args.run:
        meta, t, pos, raw = p2._load_run(d)
        for cell, mm in sorted(meta.items()):
            pargs = cells_args.get(cell, "").split()
            val = lambda f: pargs[pargs.index(f) + 1] if f in pargs else ""  # noqa: E731
            fr = dict(base, M=val("-m"), N=val("-n"), K=val("-k"), B=val("--batch_count") or "1")
            arm_list = (mm.get("arms") or "").split()
            bind, bad, probes, problem = p2._bind_log(mm["_dir"], cell, mm, arm_list, exp,
                                                      raw.get(cell, []), fr, args.min_guard,
                                                      cells_args)
            bad += p2._validation_problems(mm["_dir"], cell, mm, arm_list, bind, probes, problem)
            bad += [(None, x) for x in p2._slot_problems(mm, arm_list, raw.get(cell, []),
                                                          p2._int(mm.get("repeats")) or 0)]
            env = dict(kv.split("=", 1) for kv in (mm.get("env") or "").split() if "=" in kv)
            cap = int(env.get("TENSILE_PERSISTENT_MAX_CUS", "0") or 0)
            valid = all(mm.get(f"{a}_valid") == "pass" for a in arm_list)
            row = dict(run=Path(d).name, cell=cell, cap=cap, status=mm.get("status", ""),
                       guard_version=mm.get("guard", ""), all_validated=int(valid),
                       problems="; ".join(sorted({m for _, m in bad})))
            for a in ("sk4", "sk4_ws"):
                row[f"{a}_final"] = mm.get(f"{a}_final", "")
                row[f"{a}_totalItems"] = mm.get(f"{a}_totalItems", "")
                row[f"{a}_numQueues"] = mm.get(f"{a}_numQueues", "")
            nb = p2._int(mm.get("repeats")) or 0
            arms = t.get(cell, {})
            matched = p2._matched(arms, arm_list, nb) if not bad else None
            for num, den in (("sk4_ws", "sk4"), ("sk4_ws", "inc"), ("sk4", "inc")):
                if bad or num not in arm_list or den not in arm_list:
                    continue
                c = p2._contrast(arms[den], arms[num], nb, 0.01)
                k = f"{num}_vs_{den}"
                row.update({f"{k}_mean": round(c["mean_d"], 5), f"{k}_mincall": round(c["min_d"], 5),
                            f"{k}_floor": round(c["gfloor"], 5),
                            f"{k}_faster_blocks": sum(x < -c["gfloor"] for x in c["blocks"]),
                            f"{k}_matched": round(math.exp(matched[num] - matched[den]) - 1, 5)
                            if matched else ""})
            for a in arm_list:
                us = [u for b in range(nb) for u in arms.get(a, {}).get(b, [])]
                row[f"{a}_mean_us"] = round(sum(us) / len(us), 3) if us else ""
            pr = pred.get(cap)
            row["pred_S_over_Q"] = round(float(pr["ratio_wqs1_wqs0"]) - 1, 5) if pr else ""
            row["pred_stolen_items"] = pr["stolen_items"] if pr else ""
            out.append(row)
            print({k: row[k] for k in row if k in ("run", "cap", "status", "problems",
                                                   "sk4_ws_vs_sk4_mean", "sk4_ws_vs_sk4_mincall",
                                                   "sk4_ws_vs_sk4_floor", "sk4_ws_vs_sk4_matched",
                                                   "pred_S_over_Q")})
    if args.out and out:
        cols = []
        for r in out:
            cols += [k for k in r if k not in cols]
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(out)
        print(f"wrote {args.out}")
    return 0


#: The profiled frames of phase 3 under DATA_ROOT (untracked; see notes section 12.9):
#: (frame, driver, cells file, cell, meta, arms, caps, out dir). Pins come from the timed
#: run's meta; caps other than the meta's need the MI300X CU count (304).
PROF_FRAMES = (
    [(f"fp_rep{i}", "xcc", "cells942_fp.txt", "111", "remote942v5/fp14v5/meta.csv",
      "inc,sk4,sk4_ws", "14,15,16,304", f"remote942v5/xcc1/fp_rep{i}") for i in (1, 2, 3)]
    + [(f"cap_rep{i}", "xcc", "cells942_fp.txt", "111", "remote942v5/fp14v5/meta.csv",
        "sk4,sk4_ws", "100,152,200,300", f"remote942v5/xcc2/rep{i}") for i in (1, 2)]
    + [(f"cell{c}", "xcc", "cells942.txt", str(c), f"remote942v5/{run}/meta.csv", "inc,sk4,sk4_ws", "304",
        f"remote942v5/xcc1/cell{c}")
       for run, cells in (("v5a", (3, 8, 11, 12)), ("v5b", (14, 15, 19, 22)), ("v5c", (26, 38, 41, 42)),
                          ("v5d", (6,))) for c in cells]
    + [("dev950", "devtime", "cells950.txt", "2,5,8,9,10,11,25,26,28,30", "remote950/run950v5/meta.csv",
        "inc,sk3,sk4,sk4_ws", "", "remote950/dev950")])


def cmd_profverify(args):
    """Re-verify every profiled frame offline with the v7 fail-closed drivers
    (bench/remote/fe3_xcc.py, fe3_devtime.py --offline --legacy) and merge the certified
    rows, with a frame column, into two CSVs. Any refused frame fails the command."""
    import subprocess
    root, remote = Path(args.data_root).expanduser(), HERE.parent / "bench" / "remote"
    xcc_rows, dev_rows, failed = [], [], []
    for frame, kind, cells_file, cell, meta, arms, caps, out in PROF_FRAMES:
        cells_args = {}
        for line in open(root / cells_file):
            f_ = line.rstrip("\n").split("|")
            if len(f_) > 1:
                cells_args[f_[0]] = f_[1]
        cmd = [sys.executable, "-I"]
        if kind == "xcc":
            with open(root / meta, newline="") as fh:
                row = {r["cell"]: r for r in csv.DictReader(fh)}[cell]
            cmd += [str(remote / "fe3_xcc.py"), "--bench", "-", "--args", cells_args[cell],
                    "--meta", str(root / meta), "--cell", cell, "--cus", "304",
                    "--counter", "SQ_INSTS_MFMA"]
            cmd += [x for a in arms.split(",") for x in ("--arm", f"{a}:{row[a + '_index']}:{row[a + '_uid']}")]
            cmd += [x for g in caps.split(",") for x in ("--cap", g)]
        else:
            cmd += [str(remote / "fe3_devtime.py"), "--bench", "-", "--cells", str(root / cells_file),
                    "--meta", str(root / meta), "--only", cell, "--arms", arms,
                    "--hot", "500", "--cold", "50", "--rounds", "2"]
        cmd += ["--out-dir", str(root / out), "--offline", "--legacy"]
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode:
            failed.append(frame)
            print(f"{frame}: REFUSED\n{p.stderr.strip()[:2000]}")
            continue
        rows = list(csv.DictReader(p.stdout.splitlines()))
        for r in rows:
            r.pop("symbol", None)
            r.update(frame=frame, cell=r.get("cell", cell))
        (xcc_rows if kind == "xcc" else dev_rows).extend(rows)
        print(f"{frame}: certified, {len(rows)} rows")
    for path, rows in ((args.out_xcc, xcc_rows), (args.out_dev, dev_rows)):
        if path and rows:
            cols = ["frame", "cell"] + [k for k in rows[0] if k not in ("frame", "cell")]
            with open(path, "w", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=cols)
                w.writeheader()
                w.writerows(rows)
            print(f"wrote {path}")
    return 1 if failed else 0


def _ring_steals(delta):
    """Conditional on XCC q running exactly queue q's home workers: work[q] =
    home[q] - x[q] + x[q+1] (x = items taken from victim q by its ring neighbour),
    solved with min(x) = 0; returns sum(x) or None when the deltas do not close."""
    n, x = len(delta), [0.0]
    for q in range(n - 1):
        x.append(x[-1] + delta[q])
    if abs(x[-1] + delta[n - 1] - x[0]) > 1e-6:
        return None
    lo = min(x)
    return round(sum(v - lo for v in x), 2)


def cmd_xccreport(args):
    """Per-XCC work of the certified profiles (profverify --out-xcc): tile equivalents
    (counter / counter per tile, the per-tile count being the conserved total over the
    tiles), S - Q per XCC, the net items moved sum(max(0, S - Q)) and the ring-steal
    count that the S - Q deltas imply IF XCC q runs queue q (conditional; codex-review-2
    round 48 gives the placement-free lower bound). Separate profiler dispatches, not
    the timed calls."""
    rows = list(csv.DictReader(open(args.csv, newline="")))
    by = {}
    for r in rows:
        by.setdefault((r["frame"], r["cell"], int(r["cap"])), {})[r["arm"]] = [int(r[f"PT_C_X{q}"]) for q in range(8)]
    out = []
    for (frame, cell, cap), arms in sorted(by.items(), key=lambda kv: (kv[0][1] != "111", kv[0])):
        total = sum(next(iter(arms.values())))
        items = int(args.items) if cell == "111" else None
        per = total / items if items else None
        rec = dict(frame=frame, cell=cell, cap=cap, total=total)
        if "sk4" in arms and "sk4_ws" in arms:
            unit = per or 1
            q = [v / unit for v in arms["sk4"]]
            s_ = [v / unit for v in arms["sk4_ws"]]
            d = [b - a for a, b in zip(q, s_)]
            rec.update(Q_xcc=" ".join(f"{v:g}" for v in q), S_xcc=" ".join(f"{v:g}" for v in s_),
                       unit="tiles" if per else "counts",
                       net_moved=round(sum(max(0.0, v) for v in d), 2),
                       ring_steals_if_identified=_ring_steals(d))
        out.append(rec)
        print(rec)
    if args.out:
        cols = []
        for r in out:
            cols += [k for k in r if k not in cols]
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(out)
        print(f"wrote {args.out}")
    return 0


def cmd_devreport(args):
    """Device vs host time of the certified gfx950 frame (profverify --out-dev): per cell
    and arm the mean over its calls (2 rounds x 2 positions) of the per-call hot-dispatch
    mean, its delta to the incumbent in us and %, the host - device gap, and the other
    kernels launched per call. Under the profiler; the timed host numbers are the v5 runs."""
    rows = list(csv.DictReader(open(args.csv, newline="")))
    by = {}
    for r in rows:
        by.setdefault(r["cell"], {}).setdefault(r["arm"], []).append(r)
    out = []
    for cell in sorted(by, key=int):
        inc = by[cell]["inc"]
        dinc = sum(float(r["dev_mean_us"]) for r in inc) / len(inc)
        for arm, rs in by[cell].items():
            dev = sum(float(r["dev_mean_us"]) for r in rs) / len(rs)
            host = sum(float(r["host_us"]) for r in rs) / len(rs)
            others = sorted({r["other_kernels"] for r in rs})
            rec = dict(cell=cell, arm=arm, calls=len(rs), wgs=rs[0]["wgs"], dev_us=round(dev, 3),
                       dev_delta_us=round(dev - dinc, 3), dev_delta=round(dev / dinc - 1, 4),
                       host_minus_dev_us=round(host - dev, 3),
                       overlap_pairs=sum(int(r["overlap_pairs"]) for r in rs),
                       other_kernels=others[0] if len(others) == 1 else "VARIES: " + " | ".join(others))
            out.append(rec)
            print({k: rec[k] for k in rec if k != "other_kernels"})
    if args.out:
        with open(args.out, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(out[0]))
            w.writeheader()
            w.writerows(out)
        print(f"wrote {args.out}")
    return 0


def cmd_ids(args):
    """Trusted identity table of a compiled library: every solution's index, UID (the
    msgpack solutionUid in the bench's 0u base62 form), name and kernel from the
    TensileLibrary_*.dat.zlib files the bench loads; index and UID must be unique.
    Independent of any run log, for `feature_enable_p2.py analyze --ids`."""
    import hashlib
    import zlib
    import msgpack
    b62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"

    def enc(v):
        v, out = v & (2 ** 64 - 1), ""
        while v:
            v, r = divmod(v, 62)
            out = b62[r] + out
        return "0u" + out
    rows = []
    files = sorted(Path(args.lib).expanduser().glob("TensileLibrary_*.dat.zlib"))
    for f in files:
        d = msgpack.unpackb(zlib.decompress(f.read_bytes()), raw=False, strict_map_key=False)
        for sol in d.get("solutions", []):
            if not sol.get("solutionUid"):
                raise SystemExit(f"{f.name}: solution {sol.get('index')} has no UID")
            rows.append({"index": sol["index"], "uid": enc(sol["solutionUid"]), "name": sol["name"],
                         "kernel": sol["kernelName"], "file": f.name,
                         "file_sha256": hashlib.sha256(f.read_bytes()).hexdigest()})
    for key in ("index", "uid"):
        if len({r[key] for r in rows}) != len(rows):
            raise SystemExit(f"repeated {key} in the compiled library")
    with open(args.out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: r["index"]))
    print(f"{len(rows)} solutions from {len(files)} library files -> {args.out}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("select")
    s.add_argument("--frozen", required=True)
    s.add_argument("--cells", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_select)
    p = sub.add_parser("predict")
    p.add_argument("--cells-table", required=True)
    p.add_argument("--logic-dir", required=True)
    p.add_argument("--cu", type=int, required=True)
    p.add_argument("--workspace", type=int, default=134217728)
    p.add_argument("--noise-floor", type=float, default=fe.DEFAULT_NOISE_FLOOR)
    p.add_argument("--out", required=True)
    p.set_defaults(fn=cmd_predict)
    f = sub.add_parser("fingerprint")
    f.add_argument("--items", type=int, required=True)
    f.add_argument("--grids", required=True)
    f.add_argument("--queues", type=int, default=8)
    f.add_argument("--out")
    f.set_defaults(fn=cmd_fingerprint)
    r = sub.add_parser("fpreport")
    r.add_argument("--run", action="append", required=True, help="fe2_run.py fingerprint run dir")
    r.add_argument("--frozen", required=True, help="frozen table holding the names cell's row")
    r.add_argument("--names-cell", type=int, default=11)
    r.add_argument("--logic-dir", required=True)
    r.add_argument("--names", required=True)
    r.add_argument("--cells", required=True, help="the fingerprint cells file (exact args)")
    r.add_argument("--pred", required=True, help="data/feature_enable_p3_fingerprint_pred.csv")
    r.add_argument("--min-guard", type=int, default=5)
    r.add_argument("--out")
    r.set_defaults(fn=cmd_fpreport)
    v = sub.add_parser("profverify")
    v.add_argument("--data-root", default="~/pt-data/feature-enable-p3")
    v.add_argument("--out-xcc")
    v.add_argument("--out-dev")
    v.set_defaults(fn=cmd_profverify)
    i = sub.add_parser("ids")
    i.add_argument("--lib", required=True, help="compiled library dir (TensileLibrary_*.dat.zlib)")
    i.add_argument("--out", required=True)
    i.set_defaults(fn=cmd_ids)
    x = sub.add_parser("xccreport")
    x.add_argument("--csv", required=True)
    x.add_argument("--items", type=int, default=304, help="whole tiles of synthetic case 111")
    x.add_argument("--out")
    x.set_defaults(fn=cmd_xccreport)
    d = sub.add_parser("devreport")
    d.add_argument("--csv", required=True)
    d.add_argument("--out")
    d.set_defaults(fn=cmd_devreport)
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
