#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: python3 tools/graph_reuse/closure_fields.py [--set graph/eval/graph-mag2-split.csv]
                 [--measurements graph/measurements.csv] [--strip-check] [--diagnostic]

Structure only. For every row of an evaluation manifest, the cell fields that the graph's forced
closure changes between the closed reference (tools/graph_core.py:apply_edit of base_edit on
tools/graph_core_ingest.py:row_cell) and the edited cell, counted by (case, arch, changed
fields). A row whose changed fields are all invisible to a backend is a projected tie for that
backend by construction (for stock Origami: SU, mapping, shift, uso, kring).

Outcome-free by construction (codex-review-5 R89): each measurement row is projected onto
STRUCT_COLS before anything else reads it, so no outcome, noise, timing or eligibility column
can change the result. --strip-check recomputes the table from a file holding only STRUCT_COLS
and requires it to be identical.

Strict and fail-closed (codex-review-5 R96); exit 1 on any of:
  * a duplicate, missing or extra-but-required column (every STRUCT_COLS name exactly once);
  * a duplicate measurement ID, a duplicate or missing manifest ID;
  * a non-integer numeric field (blank = unknown is allowed), an unknown arch, case, layout or
    transpose, a blank or unparsable edit, a refused closure;
  * a structural field that disagrees with the manifest's own copy (MANIFEST_COLS);
  * for the registered E manifest, a projected-structure digest other than PINNED (the audit is
    authoritative only on those exact structural bytes). --diagnostic skips the pin and the
    manifest cross-check, for a generic look at another manifest; its output is not an audit.
"""
import argparse
import collections
import csv
import hashlib
import io
import os
import re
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
INT_COLS = ("M", "N", "K", "batch", "MT0", "MT1", "DU", "PGR", "WGM", "SU", "shift", "mapping",
            "GSU_inc", "SU_eff_override", "bpe_d", "ws_bpe", "occupancy")
REQUIRED = ("mid", "case", "edit", "arch", "dtype", "M", "N", "K")
CASES = ("codegen_kring", "col_stagger_cap", "column_mode", "kernel_substitution",
         "layout_remap", "option_b", "streamk", "stride_shift", "su_removal", "work_stealing")
LAYOUTS = ("", "natural", "PanelPitchA", "StripA")
TRANS = ("", "N", "T")
# Structural columns the E manifest carries itself; a measurement row must agree with them.
MANIFEST_COLS = ("case", "arch", "dtype", "dtypeB", "M", "N", "K", "batch", "MT0", "MT1", "DU")
# Registered audit: E manifest -> sha256 of its projected structural input (this tool's bytes).
PINNED = {"graph/eval/graph-mag2-split.csv":
          "4cdf013c660862724a2906f0220b5ba0d31bfeae6170aa3ce1e3af1566cd5ff4"}
IGNORED = ("base_us", "note", "features", gc.REQ)
INT_RE = re.compile(r"-?\d+")


class Refused(ValueError):
    pass


def header(path):
    with open(path, newline="") as f:
        cols = next(csv.reader(f), [])
    dup = sorted(c for c, n in collections.Counter(cols).items() if n > 1)
    return cols, dup


def validate(p):
    """Strict structural checks on one projected row; raises Refused."""
    m = p["mid"]
    for c in REQUIRED:
        if not p[c]:
            raise Refused(f"{m}: required field {c} is blank")
    for c in INT_COLS:
        if p[c] and not INT_RE.fullmatch(p[c]):
            raise Refused(f"{m}: {c}={p[c]!r} is not an integer")
    if p["arch"] not in gc.ARCH:
        raise Refused(f"{m}: unknown arch {p['arch']!r}")
    if p["case"] not in CASES:
        raise Refused(f"{m}: unknown case {p['case']!r}")
    if p["layoutA"] not in LAYOUTS:
        raise Refused(f"{m}: unknown layoutA {p['layoutA']!r}")
    if p["transA"] not in TRANS or p["transB"] not in TRANS:
        raise Refused(f"{m}: unknown transpose {p['transA']!r}/{p['transB']!r}")
    try:
        ops = gc.parse_edit(p["edit"])
        gc.parse_edit(p["base_edit"])
    except Exception as ex:
        raise Refused(f"{m}: unparsable edit: {ex}") from None
    if not ops:
        raise Refused(f"{m}: edit parses to no operation")


def project(path):
    """{mid: structural row}; raises Refused on column or ID problems."""
    cols, dup = header(path)
    if dup:
        raise Refused(f"duplicate columns {dup} in {path}")
    missing = [c for c in STRUCT_COLS if c not in cols]
    if missing:
        raise Refused(f"missing columns {missing} in {path}")
    out = {}
    for r in csv.DictReader(open(path, newline="")):
        p = {k: (r.get(k) or "") for k in STRUCT_COLS}
        if p["mid"] in out:
            raise Refused(f"duplicate measurement id {p['mid']}")
        out[p["mid"]] = p
    return out


def table(manifest, meas, diagnostic=False):
    mcols, mdup = header(manifest)
    if mdup:
        raise Refused(f"duplicate columns {mdup} in {manifest}")
    man = list(csv.DictReader(open(manifest, newline="")))
    want = [r["mid"] for r in man]
    dup = [m for m, n in collections.Counter(want).items() if n > 1]
    rows = project(meas)
    missing = [m for m in want if m not in rows]
    count, refused = collections.Counter(), []
    for mr in man:
        m = mr["mid"]
        if m not in rows:
            continue
        p = rows[m]
        try:
            validate(p)
            if not diagnostic:
                for c in MANIFEST_COLS:
                    if c in mcols and (mr.get(c) or "") != p[c]:
                        raise Refused(f"{m}: {c}={p[c]!r} disagrees with manifest "
                                      f"{mr.get(c)!r}")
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


def projected_bytes(want, rows):
    proj = io.StringIO()
    w = csv.DictWriter(proj, fieldnames=STRUCT_COLS, lineterminator="\n")
    w.writeheader()
    for m in want:
        if m in rows:
            w.writerow(rows[m])
    return proj.getvalue()


def run(manifest, meas, strip_check=False, diagnostic=False, out=sys.stdout):
    """Exit status (0 ok, 1 refused) and the printed report."""
    try:
        want, rows, count, dup, missing, refused = table(manifest, meas, diagnostic)
    except Refused as ex:
        print(f"refused: {ex}", file=out)
        return 1
    text = render(want, count, dup, missing, refused)
    print(text, end="", file=out)
    proj = projected_bytes(want, rows)
    digest = hashlib.sha256(proj.encode()).hexdigest()
    print("projected structural input sha256", digest, file=out)
    bad = bool(dup or missing or refused)
    key = os.path.normpath(manifest)
    if not diagnostic:
        pin = next((v for k, v in PINNED.items() if os.path.normpath(k) == key
                    or key.endswith(os.sep + os.path.normpath(k))), None)
        if pin is None:
            print("refused: no pinned digest for this manifest (use --diagnostic for a generic, "
                  "non-authoritative look)", file=out)
            bad = True
        elif pin != digest:
            print(f"refused: projected digest differs from the pinned {pin}", file=out)
            bad = True
    else:
        print("diagnostic: no pin and no manifest cross-check; not an authoritative audit",
              file=out)
    if strip_check:
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "structure.csv")
            with open(path, "w", newline="") as f:
                f.write(proj)
            try:
                again = render(*[table(manifest, path, diagnostic)[i] for i in (0, 2, 3, 4, 5)])
            except Refused as ex:
                again = f"refused: {ex}"
        same = again == text
        print(f"strip-check: table from structural columns only is "
              f"{'identical' if same else 'DIFFERENT'}", file=out)
        bad = bad or not same
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--set", default="graph/eval/graph-mag2-split.csv")
    ap.add_argument("--measurements", default="graph/measurements.csv")
    ap.add_argument("--strip-check", action="store_true")
    ap.add_argument("--diagnostic", action="store_true")
    a = ap.parse_args()
    return run(a.set, a.measurements, a.strip_check, a.diagnostic)


if __name__ == "__main__":
    sys.exit(main())
