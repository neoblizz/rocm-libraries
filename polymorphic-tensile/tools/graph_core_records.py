#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_records.py [--eval-dir graph/eval] [--out-dir graph/edits]

Write one edit record per held-out case family (graph/edits/graph-core-retro-<family>.json) from
the LOCO fold outputs of tools/graph_core_eval.py.

Each record lists:
  - every edit of the family, with the node and edge ids it touches in graph-v2.json;
  - the fold's constants and purge counts;
  - per measured row, the held-out prediction of both arms next to the measured delta.
These are RETRODICTIONS. The measurements existed before the model; the records say so.
Predictions made before any measurement (the P3 freeze) live in graph-core-p3-frozen.json.
"""
import argparse
import collections
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

TOUCH = ("clamp", "gate", "requires", "perf", "breaks", "substitution", "derivation")
ALIAS = {"StaggerU": "StaggerU", "SU": "StaggerU", "StaggerUMapping": "StaggerUMapping",
         "mapping": "StaggerUMapping", "strideShift": "strideShift", "shift": "strideShift",
         "GlobalSplitU": "GlobalSplitU", "GSU": "GlobalSplitU", "GSUC": "GlobalSplitUCoalesced",
         "prepacked": "PREPACKED_WEIGHTS"}


def touched(edit, g):
    nodes = set()
    for op, args, kw in gc.parse_edit(edit):
        if op in ("add_node", "remove_node"):
            nodes.add(args[0])
        elif op == "rewire_edge":
            nodes.add("StaggerUMapping")
        elif op == "set":
            nodes.update(ALIAS.get(k, k) for k in kw)
    ids = {n["id"] for n in g["nodes"]}
    nodes = sorted(n for n in nodes if n in ids)
    edges = sorted(e["id"] for e in g["edges"] if e["type"] in TOUCH and e["source"] in nodes)
    return nodes, edges


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--eval-dir", default=os.path.join(gc.GRAPH_DIR, "eval"))
    ap.add_argument("--out-dir", default=os.path.join(gc.GRAPH_DIR, "edits"))
    a = ap.parse_args()
    g = json.load(open(gc.V2_PATH))
    folds = {f["fold"]: f for f in json.load(open(os.path.join(a.eval_dir, "folds.json")))}
    meas = {r["mid"]: r for r in csv.DictReader(open(os.path.join(gc.GRAPH_DIR,
                                                                  "measurements.csv")))}
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in csv.DictReader(open(os.path.join(a.eval_dir, "predictions.csv"))):
        if r["usable"] != "1" or not r.get("loco_anchored_pct"):
            continue
        m = meas[r["mid"]]               # group on the CONCRETE action, not the label alone
        by[r["family"]][(r["edit_id"], m["base_edit"], m["edit"])].append(r)
    for fam, edits in sorted(by.items()):
        fold = folds.get(f"LOCO:{fam}", {})
        recs = []
        for (eid, base_edit, edit), rs in sorted(edits.items()):
            assert all((meas[r["mid"]]["edit"], meas[r["mid"]]["base_edit"]) == (edit, base_edit)
                       for r in rs)          # every MID in a record carries the record's ops
            nodes, edges = touched(edit, g)
            bnodes, bedges = touched(base_edit, g) if base_edit else ([], [])
            recs.append({"edit_id": eid, "edit": edit, "base_edit": base_edit,
                         "node_ids": nodes, "edge_ids": edges,
                         "base_node_ids": bnodes, "base_edge_ids": bedges, "n": len(rs),
                         "predictions": [{"mid": r["mid"], "edit": meas[r["mid"]]["edit"],
                                          "base_edit": meas[r["mid"]]["base_edit"],
                                          "shape": r["shape"], "N": r["N"],
                                          "dtype": r["dtype"],
                                          "pred_anchored_pct": float(r["loco_anchored_pct"]),
                                          "pred_structure_pct": float(r["loco_structure_pct"]),
                                          "meas_pct": float(r["meas_pct"]),
                                          "noise_pct": r["noise_pct"],
                                          "noise_is_floor": r["noise_is_floor"] == "1"}
                                         for r in rs]})
        doc = {"schema": "polymorphic-tensile/graph-v2-edit-record/1",
               "id": f"graph-core-retro-{re.sub(r'[^A-Za-z0-9]+', '-', fam)}",
               "session": "graph-core",
               "status": "retrodiction: leave-one-case-family-out fold; the measurements "
                         "existed before the model, so this is not a pre-registered prediction",
               "model": "tools/graph_core.py at the commit that adds this record",
               "fold": fold.get("fold"), "n_test": fold.get("n_test"),
               "purged_same_problem": fold.get("purged_same_problem"),
               "purged_shared_source": fold.get("purged_shared_source"),
               "constants": {arm: v.get("constants") for arm, v in fold.get("arms", {}).items()},
               "edits": recs}
        path = os.path.join(a.out_dir, doc["id"] + ".json")
        with open(path, "w") as f:
            json.dump(doc, f, indent=1)
            f.write("\n")
        print(f"{os.path.relpath(path, gc.PT)}: {sum(r['n'] for r in recs)} predictions, "
              f"{len(recs)} edits")
    return 0


if __name__ == "__main__":
    sys.exit(main())
