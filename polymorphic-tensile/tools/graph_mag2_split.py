#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_split.py build [--out graph/eval/graph-mag2-split.csv]
       graph_mag2_split.py check
       graph_mag2_split.py kernels              (print the identification kernel keys)
       graph_mag2_split.py selftest             (admission faults on scratch copies must refuse)

Session graph-mag-2, deliverable 1 (notes/graph-mag-2.md section 1.2): the KERNEL-DISJOINT
held-out split E of the existing evaluation, predeclared before any phase-3 price is scored.

Universe: the 893 usable MIDs of the phase-2 frozen predictions (graph/eval/graph-mag-
predictions.csv, sha256 pinned), joined to graph/measurements.csv (sha256 pinned).

Kernel keys of a row (fail closed: a row without MT0, MT1 and DU is not in E):
  macro    (arch, dtype, MT0, MT1, DU)
  solution (arch, dtype, solution index)          when the row carries a solution label
A row is in E iff neither key equals a key of ANY identification set below, and its problem is
not a design problem.

Identification sets (every cell, retained or not; files pinned by sha256):
  * graph-mag ID set, gfx1201: every complete row of data/graph_mag_probe_gfx1201.csv (dtype
    from data/graph_mag_idset_gfx1201.csv);
  * graph-mag split set, gfx1201: every complete row of data/graph_mag_split_probe_gfx1201.csv;
  * graph-mag Stream-K set, gfx942: data/graph_mag_sk_idset_gfx942.csv (five incumbents);
  * this session's new identification sets are constrained by `e_kernel()`: a new ID cell
    whose incumbent has a macro or solution key of an E row is dropped before its freeze, so E
    never changes after this file is committed.
Design problems (rows of E read by this session before the split was frozen; notes 1.2): the
gfx1201 problems 4096x128x14336 and 3584x128x18944, every dtype and family.

The output carries structure only (no measured value): mid, case, family, arch, dtype, problem,
kernel keys, working-set tier (gfx1201 MALL 64 MiB, warm repeated call), rho/token/k band.
`check` re-derives it and fails unless the committed bytes are identical.  Every input digest is
installed at import, and `e_kernel()` validates E (digest, schema, 305 rows / 145 problems)
before answering, so an empty, header-only, truncated or edited file is refused, never read as
"no collision" (codex-review-4 R5).
"""
import argparse
import collections
import csv
import hashlib
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

PT = gc.PT
MEAS = os.path.join(PT, "graph", "measurements.csv")
PRED2 = os.path.join(PT, "graph", "eval", "graph-mag-predictions.csv")
OUT = os.path.join(PT, "graph", "eval", "graph-mag2-split.csv")
SUMMARY = os.path.join(PT, "graph", "eval", "graph-mag2-split.json")
PINS = {
    "graph/measurements.csv":
        "29ce0ee56410c112a1d93adf4d3224b53035b1907f555d8dc23c0f85ef82cb85",
    "graph/eval/graph-mag-predictions.csv":
        "d0b00ace74e0b87285b46524435d26d7db0667597fb40dea796d1768eeed1d68",
    "data/graph_mag_idset_gfx1201.csv":
        "db90561d74c93cafe3d6b7624a8f9c3eb639eca77ecf8d686605567ab37ef3ec",
    "data/graph_mag_probe_gfx1201.csv":
        "5afe98bb640fe6cc5935a24f762e521641600b5f9b5c868d124fc9f40d99c423",
    # the phase-2 split and Stream-K sets as merged on origin/polymorphic-tensile (installed at
    # import, not only on CLI entry: codex-review-4 R5 showed an imported build() accepting a
    # header-only split probe or SK set while the digests were still unset)
    "data/graph_mag_split_set_gfx1201.csv":
        "4378a248f08a74beb0eb3ffb0dee8af5e648f149f893550260a804ceebdf4c45",
    "data/graph_mag_split_probe_gfx1201.csv":
        "cf935a3342d73a8742a2b790f6ba30693ddb09135196ccd072337958cba33ec2",
    "data/graph_mag_sk_idset_gfx942.csv":
        "e080a4c685a2806dda022bc8312119afb45afc82c95687658eef9b6716a66124",
}
# The predeclared split E as committed in ebf1d9b8718 (`check` rebuilds it from the pinned inputs).
# Every membership query validates the committed file against these before answering.
E_SHA = "12fc3ff3159a65500f0572dd3e1a9e68332bfd1546bb399a47a5361739f45110"
E_ROWS, E_PROBLEMS = 305, 145
DESIGN_PROBLEMS = {("gfx1201", 4096, 128, 14336), ("gfx1201", 3584, 128, 18944)}
MALL_BYTES = {"gfx1201": 64 * 2 ** 20}
COLS = ["mid", "case", "edit_id", "family", "arch", "dtype", "dtypeB", "problem", "M", "N", "K",
        "batch", "MT0", "MT1", "DU", "solution", "macro_key", "solution_key", "ws_mib", "tier",
        "rho_band", "token_band", "k_band"]


class Refused(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def pinned_rows(rel):
    path = os.path.join(PT, rel)
    want = PINS.get(rel)
    if not want:
        raise Refused(f"{rel}: no pinned digest")
    got = sha256(path)
    if got != want:
        raise Refused(f"{rel}: sha256 {got} != pinned {want}")
    rows = list(csv.DictReader(open(path)))
    if not rows:
        raise Refused(f"{rel}: no data rows")
    return rows, got


def macro(arch, dtype, mt0, mt1, du):
    return f"{arch}|{dtype}|{int(mt0)}|{int(mt1)}|{int(du)}"


def id_kernels():
    """{macro keys}, {solution keys}, {source: count} of every identification set."""
    mac, sol, src = set(), set(), collections.Counter()
    ids, _ = pinned_rows("data/graph_mag_idset_gfx1201.csv")
    dt = {r["cell_id"]: r["dtype"] for r in ids}
    probe, _ = pinned_rows("data/graph_mag_probe_gfx1201.csv")
    for r in probe:
        if r["complete"] != "1":
            continue
        d = dt[r["cell_id"]]
        mac.add(macro("gfx1201", d, r["MT0"], r["MT1"], r["DU"]))
        sol.add(f"gfx1201|{d}|{int(r['pin'])}")
        src["graph-mag ID set (gfx1201)"] += 1
    sset, _ = pinned_rows("data/graph_mag_split_set_gfx1201.csv")
    sdt = {r["cell_id"]: r["dtype"] for r in sset}
    sp, _ = pinned_rows("data/graph_mag_split_probe_gfx1201.csv")
    for r in sp:
        if r["complete"] != "1":
            continue
        d = sdt[r["cell_id"]]
        mac.add(macro("gfx1201", d, r["MT0"], r["MT1"], r["DU"]))
        sol.add(f"gfx1201|{d}|{int(r['pin'])}")
        src["graph-mag split set (gfx1201)"] += 1
    sk, _ = pinned_rows("data/graph_mag_sk_idset_gfx942.csv")
    for r in sk:
        mac.add(macro("gfx942", r["dtype"], r["MT0"], r["MT1"], r["DU"]))
        src["graph-mag Stream-K set (gfx942)"] += 1
    if not mac:
        raise Refused("no identification kernels")
    return mac, sol, dict(src)


def row_keys(m):
    for f in ("MT0", "MT1", "DU"):
        if not str(m[f]).strip().isdigit():
            return None, None
    mk = macro(m["arch"], m["dtype"], m["MT0"], m["MT1"], m["DU"])
    sk = f"{m['arch']}|{m['dtype']}|{m['solution']}" if m["solution"].strip() else ""
    return mk, sk


def tier_of(m):
    a = m["arch"]
    if a not in MALL_BYTES:
        return "", ""
    rg = gc.regime({"arch": a, "dtype": m["dtype"], "dtypeB": m["dtypeB"] or None,
                    "bpe_d": int(m["bpe_d"]) if m["bpe_d"] else None, "M": int(m["M"]),
                    "N": int(m["N"]), "K": int(m["K"]), "batch": int(m["batch"] or 1)})
    ws = rg["bytes"]
    return f"{ws / 2 ** 20:.1f}", ("MALL" if ws <= MALL_BYTES[a] else "DRAM")


def build():
    meas, msha = pinned_rows("graph/measurements.csv")
    pred, psha = pinned_rows("graph/eval/graph-mag-predictions.csv")
    by_mid = {r["mid"]: r for r in meas}
    mids = [r["mid"] for r in pred]
    if len(set(mids)) != len(mids) or len(mids) != 893:
        raise Refused(f"universe: {len(mids)} rows, {len(set(mids))} unique (expected 893)")
    mac, sol, src = id_kernels()
    out, why = [], collections.Counter()
    for p in pred:
        m = by_mid.get(p["mid"])
        if m is None:
            raise Refused(f"{p['mid']}: not in measurements.csv")
        mk, sk = row_keys(m)
        prob = (m["arch"], int(m["M"]), int(m["N"]), int(m["K"]))
        if mk is None:
            why["no macro key (unresolvable kernel)"] += 1
            continue
        if mk in mac or (sk and sk in sol):
            why["shares a kernel key with an identification set"] += 1
            continue
        if prob in DESIGN_PROBLEMS:
            why["design problem (read before the split was frozen)"] += 1
            continue
        ws, tier = tier_of(m)
        out.append({"mid": m["mid"], "case": m["case"], "edit_id": m["edit_id"],
                    "family": p["family"], "arch": m["arch"], "dtype": m["dtype"],
                    "dtypeB": m["dtypeB"], "problem": p["problem"], "M": m["M"], "N": m["N"],
                    "K": m["K"], "batch": m["batch"] or "1", "MT0": m["MT0"], "MT1": m["MT1"],
                    "DU": m["DU"], "solution": m["solution"], "macro_key": mk,
                    "solution_key": sk, "ws_mib": ws, "tier": tier, "rho_band": m["rho_band"],
                    "token_band": m["token_band"], "k_band": m["k_band"]})
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
    summary = {
        "schema": "polymorphic-tensile/graph-mag2-split/1",
        "rule": "row in E iff its macro key (arch,dtype,MT0,MT1,DU) and solution key "
                "(arch,dtype,solution) match no identification-set kernel, it has a macro key, "
                "and its problem is not a design problem",
        "universe": {"path": "graph/eval/graph-mag-predictions.csv", "sha256": psha,
                     "rows": len(mids)},
        "measurements": {"path": "graph/measurements.csv", "sha256": msha},
        "identification_sources": src,
        "identification_macro_keys": sorted(mac),
        "identification_solution_keys": sorted(sol),
        "design_problems": sorted("|".join(map(str, p)) for p in DESIGN_PROBLEMS),
        "excluded": dict(sorted(why.items())),
        "E_rows": len(out),
        "E_problems": len({r["problem"] for r in out}),
        "E_by_family": dict(sorted(collections.Counter(r["family"] for r in out).items())),
        "E_by_arch_tier": dict(sorted(collections.Counter(
            f"{r['arch']}|{r['tier'] or '-'}" for r in out).items())),
        "E_macro_keys": sorted({r["macro_key"] for r in out}),
        "E_solution_keys": sorted({r["solution_key"] for r in out if r["solution_key"]}),
    }
    return buf.getvalue(), json.dumps(summary, indent=1, sort_keys=True) + "\n"


def load_e(path=OUT):
    """The committed split E, refused unless it is byte-identical to the predeclared file (digest,
    exact column schema, row and problem counts, non-empty keys).  Fail closed: an unreadable,
    empty, header-only, truncated or edited file raises Refused, never answers 'not in E'."""
    try:
        got = sha256(path)
    except OSError as ex:
        raise Refused(f"{path}: unreadable ({ex})")
    if got != E_SHA:
        raise Refused(f"{path}: sha256 {got} != predeclared E {E_SHA}")
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh)
        if rd.fieldnames != COLS:
            raise Refused(f"{path}: columns {rd.fieldnames} != {COLS}")
        rows = list(rd)
    probs = {r["problem"] for r in rows}             # (arch, M, N, K, batch), phase 2's key
    if len(rows) != E_ROWS or len(probs) != E_PROBLEMS:
        raise Refused(f"{path}: {len(rows)} rows/{len(probs)} problems != {E_ROWS}/{E_PROBLEMS}")
    if any(not r["macro_key"] or not r["arch"] for r in rows):
        raise Refused(f"{path}: empty macro key")
    return rows


def e_kernel(arch, dtype, mt0, mt1, du, solution=None, path=OUT):
    """True when a (new identification) kernel shares a key with an E row: such a cell must be
    dropped before its freeze, so that E stays kernel-disjoint from every identification set."""
    rows = load_e(path)
    mk = macro(arch, dtype, mt0, mt1, du)
    sk = f"{arch}|{dtype}|{solution}" if solution not in (None, "") else None
    return any(r["macro_key"] == mk or (sk and r["solution_key"] == sk) for r in rows)


def selftest():
    """The codex-review-4 R5 admission faults, on scratch copies: each must be refused."""
    import shutil
    import tempfile
    global PT
    bad = []
    k12 = ("gfx942", "fp8", 16, 64, 16)
    if not e_kernel(*k12) or not e_kernel("gfx942", "fp8", 1, 1, 1, "ws-cell12"):
        bad.append("known-positive K12 key not found in E")
    if e_kernel("gfx1201", "f16", 7, 7, 3, "999999"):
        bad.append("known-negative key reported in E")
    lines = open(OUT).read().splitlines(keepends=True)
    with tempfile.TemporaryDirectory() as tmp:
        cases = {"empty": "", "header-only": lines[0],
                 "K12 lines deleted": "".join(l for i, l in enumerate(lines, 1)
                                              if i not in (96, 139, 140, 141)),
                 "one byte changed": "".join(lines).replace("gfx942|fp8|ws-cell12", "gfx942|fp8|ws-cell13", 1)}
        for name, text in cases.items():
            fp = os.path.join(tmp, "e.csv")
            open(fp, "w").write(text)
            try:
                e_kernel(*k12, path=fp)
                bad.append(f"E {name}: answered instead of refusing")
            except Refused:
                pass
        try:
            e_kernel(*k12, path=os.path.join(tmp, "missing.csv"))
            bad.append("missing E: answered")
        except Refused:
            pass
        # header-only copies of each pinned input, read through an imported build()
        for rel in PINS:
            root = os.path.join(tmp, "pt")
            shutil.rmtree(root, ignore_errors=True)
            for r2 in PINS:
                os.makedirs(os.path.dirname(os.path.join(root, r2)), exist_ok=True)
                shutil.copy(os.path.join(PT, r2), os.path.join(root, r2))
            head = open(os.path.join(PT, rel)).readline()
            open(os.path.join(root, rel), "w").write(head)
            saved, PT = PT, root
            try:
                build()
                bad.append(f"build() accepted header-only {rel}")
            except Refused:
                pass
            finally:
                PT = saved
    for b in bad:
        print("FAIL:", b)
    print("selftest:", "all checks passed" if not bad else f"{len(bad)} failures")
    return 0 if not bad else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=("build", "check", "kernels", "selftest"))
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    if a.cmd == "selftest":
        return selftest()
    try:
        if a.cmd == "kernels":
            mac, sol, src = id_kernels()
            print(json.dumps({"sources": src, "macro": sorted(mac), "solution": sorted(sol)},
                             indent=1))
            return 0
        text, summ = build()
    except Refused as ex:
        print(f"REFUSED: {ex}", file=sys.stderr)
        return 1
    if a.cmd == "check":
        ok = open(a.out).read() == text and open(SUMMARY).read() == summ
        print(f"{a.out}: {'matches' if ok else 'DIFFERS FROM'} the predeclared split")
        return 0 if ok else 1
    with open(a.out, "w") as fh:
        fh.write(text)
    with open(SUMMARY, "w") as fh:
        fh.write(summ)
    s = json.loads(summ)
    print(f"wrote {a.out}: {s['E_rows']} rows, {s['E_problems']} problems; excluded "
          f"{s['excluded']}; by family {s['E_by_family']}; by arch|tier {s['E_by_arch_tier']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
