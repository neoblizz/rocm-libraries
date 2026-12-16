#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_zeros.py [--meas graph/measurements.csv] [--out graph/eval/structural_zeros.json]

Structural zeros of the graph's price (codex-review-2 08:45): usable rows whose predicted delta
is exactly 0 for EVERY constant draw in a grid of nonnegative camping / local / reuse penalties,
knees and decay scales, so no calibration can move them.  Each zero is classed:

  identity  the edit leaves the launch word unchanged (graph_core.final_action of base and
            edit equal, ignoring the host-side USO flag), so 0 is the right answer (a control);
  unpriced_feature  only an unpriced feature differs (KRing: SCALAR_LOOP_OVERHEAD prices 0);
  active    the launch changes but no priced state does: a structural blind spot.

An active zero whose measured |delta| exceeds max(1 pp, its noise floor) is an ACTIONABLE miss.
Retrospective and descriptive: nothing here is fitted or used by the evaluator.
"""
import argparse
import collections
import csv
import itertools
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc            # noqa: E402
import graph_core_ingest as gi     # noqa: E402

GRID = {"kappa_camp": (0.3, 3.0), "kappa_local": (0.0, 1.0), "kappa_reuse": (0.0, 1.0),
        "rho0": (0.5, 5.0), "I0": (16.0, 8192.0)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--meas", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--out", default=os.path.join(gc.GRAPH_DIR, "eval", "structural_zeros.json"))
    ap.add_argument("-v", action="store_true", help="list the actionable misses")
    a = ap.parse_args()
    k0 = gc.load_constants()
    draws = [dict(k0, **dict(zip(GRID, v))) for v in itertools.product(*GRID.values())]
    rows = [r for r in csv.DictReader(open(a.meas))
            if r["valid"] == "yes" and not r["exclude"]
            and r["case"] not in ("streamk", "work_stealing", "streamk_p3")]
    out, summary = [], collections.defaultdict(collections.Counter)
    for r in rows:
        try:
            cell = gi.row_cell(r)
            base, _, _ = gc.apply_edit(cell, gc.parse_edit(r["base_edit"]))
            edit, _, _ = gc.apply_edit(base, gc.parse_edit(r["edit"]))
            ops = gc.parse_edit(r["edit"])
            zero = all(abs(gc.predict(base, ops, k)["dlog"]) < 1e-12 for k in draws)
        except Exception as ex:                       # fail closed: report, never price
            summary[r["case"]]["unpriceable"] += 1
            out.append({"mid": r["mid"], "case": r["case"], "error": str(ex)[:200]})
            continue
        fam = r["case"]
        summary[fam]["rows"] += 1
        if not zero:
            continue
        fb, fe = list(gc.final_action(base)), list(gc.final_action(edit))
        fb[3] = fe[3] = None             # the USO flag alone is host-side: same launch word
        identity = fb == fe
        unpriced = not identity and [x for i, x in enumerate(fb) if i != 11] == \
            [x for i, x in enumerate(fe) if i != 11]          # only KRing differs (unpriced)
        meas = float(r["meas_pct"])
        floor = float(r["noise_pct"] or 0.0)
        actionable = (not identity) and abs(meas) > max(1.0, floor)
        cls = ("identity" if identity else "unpriced_feature" if unpriced else
               "active_actionable" if actionable else "active")
        summary[fam][cls] += 1
        out.append({"mid": r["mid"], "case": fam, "edit_id": r["edit_id"], "shape": r["shape"],
                    "problem": "|".join(r[c] for c in ("arch", "dtype", "M", "N", "K", "batch")),
                    "edit": r["edit"], "class": cls, "meas_pct": meas, "floor_pct": floor,
                    "base_action": list(gc.final_action(base)),
                    "edit_action": list(gc.final_action(edit)), "source": r["source"]})
    doc = {"schema": "polymorphic-tensile/graph-v2-structural-zeros/1",
           "generated_by": "tools/graph_core_zeros.py",
           "grid": GRID, "n_draws": len(draws),
           "rule": "zero = |predicted dlog| < 1e-12 for every draw; identity = same final "
                   "action; actionable = active and |meas| > max(1 pp, floor)",
           "summary": {f: dict(c) for f, c in sorted(summary.items())}, "rows": out}
    with open(a.out, "w") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    for fam, c in sorted(summary.items()):
        print(f"{fam:<20} {dict(c)}")
    for x in out:
        if x.get("class") == "active_actionable" and len(sys.argv) > 1 and "-v" in sys.argv:
            print(f"  ACTIONABLE {x['mid']} {x['case']:<16} {x['shape'][:28]:<28} "
                  f"{x['problem']:<34} meas {x['meas_pct']:+.3f}% floor {x['floor_pct']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
