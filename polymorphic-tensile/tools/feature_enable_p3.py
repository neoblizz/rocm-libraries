#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: feature_enable_p3.py <select|predict|fingerprint> [options]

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

Examples:
  ./feature_enable_p3.py select --frozen ../data/feature_enable_p2_frozen_gfx942.csv \\
      --cells 3,6,8 --out ../data/feature_enable_p3_cells_gfx942.csv
  ./feature_enable_p3.py predict --cells-table ../data/feature_enable_p3_cells_gfx942.csv \\
      --logic-dir ~/pt-data/feature-enable-p3/logic942 --cu 304 \\
      --out ../data/feature_enable_p3_frozen_gfx942.csv
  ./feature_enable_p3.py fingerprint --items 304 --grids 8,12,14,15,16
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
    a = ap.parse_args()
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
