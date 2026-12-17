#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 tools/graph_reuse/closure_fields.py [--set graph/eval/graph-mag2-split.csv]
                 [--measurements graph/measurements.csv] [--strip-check]

Structure only. For every row of an evaluation manifest, the cell fields that the graph's forced
closure changes between the closed reference (tools/graph_core.py:apply_edit of base_edit on
tools/graph_core_ingest.py:row_cell) and the edited cell, counted by (case, arch, changed
fields). A row whose changed fields are all invisible to a backend is a projected tie for that
backend by construction (for stock Origami: SU, mapping, shift, uso, kring).

Outcome-free by construction (codex-review-5 R89): each measurement row is projected onto
STRUCT_COLS before anything else reads it, so no outcome, noise, timing or eligibility column
(meas_pct, meas_min_pct, noise_*, base_us, n, coverage, valid, exclude, tags, note, ...) can
change the result. Fails closed (exit 1) on duplicate or missing manifest IDs, duplicate
measurement IDs, malformed fields or a refused closure. --strip-check reruns the count from a
temporary CSV holding only STRUCT_COLS and requires an identical table.
"""
import argparse
import collections
import csv
import hashlib
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import graph_core as gc  # noqa: E402
import graph_core_ingest as gi  # noqa: E402

# Everything tools/graph_core_ingest.py:row_cell and the edit algebra read, minus base_us.
STRUCT_COLS = ("mid", "case", "edit", "base_edit", "arch", "dtype", "dtypeB", "transA", "transB",
               "layoutA", "M", "N", "K", "batch", "MT0", "MT1", "DU", "PGR", "WGM", "SU",
               "shift", "mapping", "GSU_inc", "SU_eff_override", "bpe_d", "ws_bpe",
               "occupancy")
IGNORED = ("base_us", "note", "features", gc.REQ)


def project(path):
    """{mid: structural row}; raises on a duplicate measurement ID."""
    out = {}
    for r in csv.DictReader(open(path, newline="")):
        p = {k: (r.get(k) or "") for k in STRUCT_COLS}
        if p["mid"] in out:
            raise ValueError(f"duplicate measurement id {p['mid']}")
        out[p["mid"]] = p
    return out


def table(manifest, meas):
    want = [r["mid"] for r in csv.DictReader(open(manifest, newline=""))]
    dup = [m for m, n in collections.Counter(want).items() if n > 1]
    rows = project(meas)
    missing = [m for m in want if m not in rows]
    count, refused = collections.Counter(), []
    for m in want:
        if m not in rows:
            continue
        p = rows[m]
        try:
            cell = gi.row_cell(p)
            base, _, _ = gc.apply_edit(cell, gc.parse_edit(p["base_edit"]))
            edit, _, _ = gc.apply_edit(base, gc.parse_edit(p["edit"]))
        except Exception as ex:                       # fail closed: report, never count
            refused.append((m, f"{type(ex).__name__}: {ex}"))
            continue
        diff = sorted(k for k in set(base) | set(edit)
                      if k not in IGNORED and str(base.get(k)) != str(edit.get(k)))
        count[(p["case"], p["arch"], ",".join(diff) or "(none)")] += 1
    return want, rows, count, dup, missing, refused


def render(want, count, dup, missing, refused):
    s = io.StringIO()
    s.write("rows\tcase\tarch\tchanged_fields\n")
    for (case, arch, diff), n in sorted(count.items()):
        s.write(f"{n}\t{case}\t{arch}\t{diff}\n")
    s.write(f"counted {sum(count.values())} of {len(want)} manifest rows; duplicate ids "
            f"{len(dup)}, missing {len(missing)}, refused closures {len(refused)}\n")
    for m, why in refused:
        s.write(f"refused {m}: {why}\n")
    for m in missing:
        s.write(f"missing {m}\n")
    for m in dup:
        s.write(f"duplicate {m}\n")
    return s.getvalue()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", default="graph/eval/graph-mag2-split.csv")
    ap.add_argument("--measurements", default="graph/measurements.csv")
    ap.add_argument("--strip-check", action="store_true")
    a = ap.parse_args()
    try:
        want, rows, count, dup, missing, refused = table(a.set, a.measurements)
    except ValueError as ex:
        print(f"refused: {ex}")
        return 1
    text = render(want, count, dup, missing, refused)
    print(text, end="")
    proj = io.StringIO()
    w = csv.DictWriter(proj, fieldnames=STRUCT_COLS, lineterminator="\n")
    w.writeheader()
    for m in want:
        if m in rows:
            w.writerow(rows[m])
    print("projected structural input sha256",
          hashlib.sha256(proj.getvalue().encode()).hexdigest())
    bad = bool(dup or missing or refused)
    if a.strip_check:
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "structure.csv")
            with open(path, "w", newline="") as f:
                f.write(proj.getvalue())
            again = render(*[table(a.set, path)[i] for i in (0, 2, 3, 4, 5)])
        same = again == text
        print(f"strip-check: table from structural columns only is "
              f"{'identical' if same else 'DIFFERENT'}")
        bad = bad or not same
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
