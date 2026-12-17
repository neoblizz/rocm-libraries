#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag2_camp.py configs [--b] > cfg.txt      (replay configs of the phase-2 ID cells)
       graph_mag2_camp.py summary A.out AB.out [--out data/graph_mag2_camp_replay_gfx1201.csv]
       graph_mag2_camp.py selftest A.out              (damaged copies of a replay output refused)

Session graph-mag-2, M1 design probe (notes/graph-mag-2.md section 3): does a MEMORY-ONLY replay
of the operand read streams (bench/gfx1201/camp_replay.cpp; no hipBLASLt kernel runs) reproduce
the USO-clamp cost of the phase-2 identification cells?  `configs` turns every retained phase-2
ID cell (tools/graph_mag_id.py load_rows; WGM and occupancy from the pinned probe csv) into one
replay line: ON = the incumbent stagger after the device clamp (graph_core.effective_su), OFF =
the USO=1 clamp (SU = shift = mapping = 0), resident window 32 x probed occupancy; --b adds the
B operand.  `summary` joins the two replay outputs with the measured ID costs and reports the
rank correlation.  Identification data only: no E row is read.
EXPLORATORY (codex-review-4 R12): the replay, its parser and the 92-row result were first
published together in 805781784a8 with no earlier committed forecast; it is not used to fit or
confirm anything.
"""
import argparse
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_mag_id as gm  # noqa: E402

PROBE = os.path.join(gc.PT, "data", "graph_mag_probe_gfx1201.csv")


def configs(with_b):
    pr = {r["cell_id"]: r for r in csv.DictReader(open(PROBE))}
    out = []
    for x in gm.load_rows():
        b, p = x.base, pr[x.cid]
        bpe = gc.regime(b)["bpe"]
        pgr = b.get("PGR")
        su = gc.effective_su(b["SU"], b["shift"], b["K"], b["DU"], 1,
                             pgr if isinstance(pgr, int) else None)
        line = (f"{x.cid} {b['M']} {b['K']} {bpe} {b['MT0']} {b['DU']} "
                f"{gc.ceil_div(b['N'], b['MT1'])} {int(p['wgm'])} {32 * int(p['occupancy'])} "
                f"{su} {b['shift']} {b['mapping']} 0 0 0")
        out.append(line + (f" {b['N']} {b['MT1']}" if with_b else ""))
    return out


RES_KEYS = ("on_us", "off_us", "on_gbs", "off_gbs", "bytes", "on_min", "on_max", "off_min",
            "off_max")


def parse(path, expected):
    """Strict replay grammar (codex-review-4 R12): one DEVICE line, then exactly one RES line per
    expected config id in config order with every field once, finite and positive (bytes an
    integer, min <= median <= max), then DONE as the last line. Duplicate, stale, out-of-order,
    truncated, short or nonfinite outputs are refused."""
    lines = open(path).read().split("\n")
    if lines[-1] != "":
        raise SystemExit(f"{path}: no final newline (truncated replay)")
    lines = lines[:-1]
    if not lines or not lines[0].startswith("DEVICE gfx1201 "):
        raise SystemExit(f"{path}: first line is not the gfx1201 DEVICE line")
    if len(lines) != len(expected) + 2 or lines[-1] != "DONE":
        raise SystemExit(f"{path}: {len(lines) - 2} result lines for {len(expected)} configs, or "
                         "DONE is not the last line")
    res = {}
    for i, (line, cid) in enumerate(zip(lines[1:-1], expected)):
        f = line.split(" ")
        if len(f) != 2 + len(RES_KEYS) or f[0] != "RES" or f[1] != cid:
            raise SystemExit(f"{path}:{i + 2}: expected the RES line of {cid}")
        kv = [t.split("=", 1) for t in f[2:]]
        if [k for k, _ in kv] != list(RES_KEYS) or any(len(t) != 2 for t in kv):
            raise SystemExit(f"{path}:{i + 2}: fields are not {RES_KEYS}")
        try:
            v = {k: float(x) for k, x in kv}
        except ValueError:
            raise SystemExit(f"{path}:{i + 2}: a field is not a number")
        if not all(math.isfinite(x) and x > 0 for x in v.values()) \
                or not v["bytes"].is_integer() \
                or not v["on_min"] <= v["on_us"] <= v["on_max"] \
                or not v["off_min"] <= v["off_us"] <= v["off_max"]:
            raise SystemExit(f"{path}:{i + 2}: nonfinite, nonpositive or inconsistent values")
        res[cid] = v
    return res


def selftest(a_out):
    """Damaged copies of a replay output are refused (R12); the clean copy parses."""
    import tempfile
    ids = [x.cid for x in gm.load_rows()]
    good = open(a_out).read()
    parse(a_out, ids)
    ln = good.split("\n")
    faults = {
        "duplicate row": "\n".join(ln[:2] + [ln[1]] + ln[2:]),
        "row after DONE": good + ln[1] + "\n",
        "wrong order": "\n".join([ln[0], ln[2], ln[1]] + ln[3:]),
        "truncated (no DONE)": "\n".join(ln[:-2]) + "\n",
        "missing final newline": good[:-1],
        "short row": good.replace(ln[1], ln[1].rsplit(" ", 1)[0], 1),
        "nonfinite value": good.replace(ln[1], " ".join(
            t if not t.startswith("off_us=") else "off_us=inf" for t in ln[1].split(" ")), 1),
        "stale id": good.replace(ln[1], ln[1].replace(ids[0], ids[0] + "x", 1), 1),
        "missing row": "\n".join(ln[:1] + ln[2:]),
        "median outside min/max": good.replace(ln[1], " ".join(
            t if not t.startswith("on_max=") else "on_max=0.001" for t in ln[1].split(" ")), 1),
        "no DEVICE line": "\n".join(ln[1:]),
    }
    bad = []
    with tempfile.TemporaryDirectory() as d:
        for what, text in faults.items():
            if text == good:
                bad.append(what + " (not injected)")
                continue
            p = os.path.join(d, "out")
            with open(p, "w") as fh:
                fh.write(text)
            try:
                parse(p, ids)
                bad.append(what)
            except SystemExit:
                pass
    if bad:
        print("SELFTEST FAILED: admitted " + ", ".join(bad))
        return 1
    print(f"camp parse selftest: all {len(faults)} damaged replay outputs refused")
    return 0


def spearman(a, b):
    def rank(v):
        o = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and v[o[j + 1]] == v[o[i]]:
                j += 1
            for t in range(i, j + 1):
                r[o[t]] = (i + j) / 2.0
            i = j + 1
        return r
    ra, rb = rank(a), rank(b)
    ma, mb = sum(ra) / len(ra), sum(rb) / len(rb)
    cov = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    va = math.sqrt(sum((x - ma) ** 2 for x in ra))
    vb = math.sqrt(sum((y - mb) ** 2 for y in rb))
    return cov / (va * vb)


def summary(a_out, ab_out, out):
    ids = [x.cid for x in gm.load_rows()]
    A, AB = parse(a_out, ids), parse(ab_out, ids)
    rows = []
    for x in gm.load_rows():
        if x.cid not in A or x.cid not in AB:
            raise SystemExit(f"{x.cid}: missing from a replay output")
        b = x.base
        rows.append({"cell_id": x.cid, "N": b["N"], "MT": f"{b['MT0']}x{b['MT1']}x{b['DU']}",
                     "ws_mib": round(gc.regime(b)["bytes"] / 2 ** 20, 1),
                     "measured_pct": round(100 * math.expm1(x.y), 2),
                     "replay_A_pct": round(100 * (A[x.cid]["off_us"] / A[x.cid]["on_us"] - 1), 2),
                     "replay_AB_pct": round(100 * (AB[x.cid]["off_us"] / AB[x.cid]["on_us"] - 1), 2),
                     "replay_A_on_gbs": A[x.cid]["on_gbs"]})
    with open(out, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for lab, sel in (("all", rows), ("N<=224", [r for r in rows if r["N"] <= 224])):
        m = [r["measured_pct"] for r in sel]
        print(f"{lab}: {len(sel)} cells; Spearman(measured, replay A) "
              f"{spearman(m, [r['replay_A_pct'] for r in sel]):.3f}, (measured, replay A+B) "
              f"{spearman(m, [r['replay_AB_pct'] for r in sel]):.3f}")
    print(f"wrote {out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("configs")
    c.add_argument("--b", action="store_true")
    s = sub.add_parser("summary")
    s.add_argument("a_out")
    s.add_argument("ab_out")
    s.add_argument("--out", default=os.path.join(gc.PT, "data", "graph_mag2_camp_replay_gfx1201.csv"))
    t = sub.add_parser("selftest")
    t.add_argument("a_out")
    a = ap.parse_args()
    if a.cmd == "configs":
        print("\n".join(configs(a.b)))
    elif a.cmd == "selftest":
        return selftest(a.a_out)
    else:
        summary(a.a_out, a.ab_out, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
