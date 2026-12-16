#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: uso_col_parity_inproc_test.py

Mutation and arithmetic test of `tools/uso_col_parity.py inproc` (CPU only, synthetic logs).
A clean synthetic dataset (2 cells x 2 libraries x 2 reps x 10 rounds, probes, gates, record) must be
accepted with known ratios and verdicts; every mutation must be REJECTED: exit 1, no output written.
Exit status 1 if any case misbehaves.
"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOOL = HERE / "uso_col_parity.py"
ROUNDS, REPS = 10, 2
KER = {"c-over": "Cijk_KernelA_MT64x64x128", "c-null": "Cijk_KernelB_MT64x128x64"}
SOL = {"c-over": 100, "c-null": 200}
SLOTS = ["OFF", "ON", "COL", "NUL", "NUL", "COL", "ON", "OFF"]
CELLS = [("c-over", "f8_r", "f8_r", "f32_r", 1024, 512, 4096, 100),
         ("c-null", "f16_r", "f16_r", "f16_r", 14336, 128, 4096, -1)]
WORDS = {"c-over": ("0x21200001", "0x01200001", "0x01080001"), "c-null": ("0x01200001",) * 3}


def le(word):
    v = int(word, 16)
    return " ".join(f"{(v >> (8 * i)) & 255:02x}" for i in range(4)) + f" ({v})"


def header(cell, lib, phase, rep=None, rounds=ROUNDS):
    c = next(x for x in CELLS if x[0] == cell)
    r = f" rep={rep}" if rep else ""
    return (f"# cell={cell} M={c[4]} K={c[6]} N={c[5]} a={c[1][:-2]} b={c[2][:-2]} d={c[3][:-2]} "
            f"solution={c[7]} rounds={rounds} lib={lib}{r} phase={phase}")


def common(cell):
    return ["HEUR off=1 on=1 same=1", "SUPPORTED off=0 on=0 pol=0 nul=0",
            f"PIN idx={SOL[cell]} ws=0 name={KER[cell]}",
            "VALID uso=0 maxerr_rel=1.0e-07 pass=1", "VALID uso=1 maxerr_rel=1.0e-07 pass=1",
            "VALID uso=2 maxerr_rel=1.0e-07 pass=1"]


def x_us(cell, lib):
    # c-over: E1 == OFF, COL = OFF + 2%; c-null: the uso-2 arm equals OFF in both libraries.
    return 102.0 if (cell == "c-over" and lib == "col") else 100.0


def build(d, e1_x=None):
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "cells.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["name", "a_type", "b_type", "d_type", "N_out", "tokens", "K", "solution_index"])
        w.writerows(CELLS)
    for cell, *_ in CELLS:
        off, col, e1 = WORDS[cell]
        for lib in ("e1", "col"):
            seg = []
            for arm, word in (("OFF", off), ("ON", "0x00000001"), ("COL", e1 if lib == "e1" else col)):
                seg += [f"PROBE_{arm}", f"Kernel {KER[cell]}", " l(128, 1, 1) x g(64, 1, 1)",
                        f"[4..7] internalArgs: {le(word)}", "[8..11] internalArgs1: 08 00 01 08 (134283272)"]
            (d / f"probe_{cell}_{lib}.txt").write_text(
                "\n".join([header(cell, lib, "probe")] + common(cell) + seg + ["DONE"]) + "\n")
            for rep in range(1, REPS + 1):
                blk = []
                for r in range(ROUNDS):
                    nul = 100.1 if r % 2 else 99.9
                    xv = (e1_x if (e1_x is not None and lib == "e1" and cell == "c-over") else x_us(cell, lib))
                    us = {"OFF": 100.0, "ON": 99.0, "COL": xv, "NUL": nul}
                    blk += [f"BLK {r} {p} {a} {us[a]:.4f} 2.5000" for p, a in enumerate(SLOTS)]
                (d / f"time_{cell}_{lib}_r{rep}.txt").write_text(
                    "\n".join([header(cell, lib, "time", rep)] + common(cell) + ["CAL iters=100 est_us=100.0"]
                              + blk + ["DONE"]) + "\n")
    gd = d / "gate"
    gd.mkdir(exist_ok=True)
    for cell, a, b, dt, m, n, k, si in CELLS:
        for arm, lib, uso in (("OFF", "e1", 0), ("COL", "merged", 2), ("E1", "e1", 2)):
            body = [f"# cell={cell} arm={arm} lib={lib} uso={uso} si={si}"]
            for _ in range(3):
                body += [f"NONFINITE {SOL[cell]} 0",
                         f"ALGO {SOL[cell]} 1 of {n} first_diff=-1 hash=0123456789abcdef name={KER[cell]}"]
            body.append(f"SUMMARY mode=col dtype={a[:-2]}/{b[:-2]}/{dt[:-2]} layout=TN uso={uso} fill=wide M={m} "
                        f"K={k} N={n} ran=1 uniform=1 nonuniform=0 refused=0 alpha=0.0009765625")
            (gd / f"gate_col_{cell}_{arm}.txt").write_text("\n".join(body) + "\n")
    rec = {"predicted": {"cells": [
        {"cell": "c-over", "cls": "over", "solution": 100, "M": 1024, "N": 512, "K": 4096, "dtype": "f8/f8->f32", "word_off": WORDS["c-over"][0],
         "word_col": WORDS["c-over"][1], "word_e1": WORDS["c-over"][2], "pred_e1_vs_off": "within",
         "pred_e1_vs_col_pct": [-2.0, -2.0]},
        {"cell": "c-null", "cls": "null", "solution": "heuristic (200)", "M": 14336, "N": 128, "K": 4096,
         "dtype": "f16/f16->f16", "word_off": WORDS["c-null"][0],
         "word_col": WORDS["c-null"][1], "word_e1": WORDS["c-null"][2], "pred_e1_vs_off": "within",
         "pred_e1_vs_col_pct": "within"}]}}
    (d / "record.json").write_text(json.dumps(rec))


def run(d, extra=()):
    out, runs = d / "out.csv", d / "runs.csv"
    for p in (out, runs):
        p.unlink(missing_ok=True)
    cp = subprocess.run([sys.executable, str(TOOL), "inproc", "--dir", str(d), "--gate-dir", str(d / "gate"),
                         "--record", str(d / "record.json"), "--rounds", str(ROUNDS), "--reps", str(REPS),
                         "--out", str(out), "--runs-out", str(runs), *extra], capture_output=True, text=True)
    return cp, out, runs


def edit(path, fn):
    lines = path.read_text().splitlines()
    path.write_text("\n".join(fn(lines)) + "\n")


def sub(old, new, count=1):
    def f(lines):
        txt = "\n".join(lines).replace(old, new, count)
        return txt.split("\n")
    return f


T = "time_c-over_e1_r1.txt"
PE, PC = "probe_c-over_e1.txt", "probe_c-over_col.txt"
G = "gate/gate_col_c-over_E1.txt"
MUTATIONS = [
    ("time log missing", lambda d: (d / T).unlink()),
    ("probe log missing", lambda d: (d / PC).unlink()),
    ("time log without DONE", lambda d: edit(d / T, lambda ls: ls[:-1])),
    ("two DONE lines", lambda d: edit(d / T, lambda ls: ls + ["DONE"])),
    ("ABORT line", lambda d: edit(d / T, lambda ls: ls[:1] + ["ABORT validation"] + ls[1:])),
    ("slot label swapped", lambda d: edit(d / T, sub("BLK 3 2 COL", "BLK 3 2 ON"))),
    ("duplicate slot", lambda d: edit(d / T, lambda ls: ls[:-1] + [ls[-2], "DONE"])),
    ("missing slot", lambda d: edit(d / T, lambda ls: [x for x in ls if not x.startswith("BLK 4 5 ")])),
    ("missing round", lambda d: edit(d / T, lambda ls: [x for x in ls if not x.startswith("BLK 9 ")])),
    ("extra round", lambda d: edit(d / T, lambda ls: ls[:-1] + [x.replace("BLK 0 ", "BLK 10 ") for x in ls
                                                                 if x.startswith("BLK 0 ")] + ["DONE"])),
    ("NaN time", lambda d: edit(d / T, sub("BLK 2 0 OFF 100.0000", "BLK 2 0 OFF nan"))),
    ("zero time", lambda d: edit(d / T, sub("BLK 2 7 OFF 100.0000", "BLK 2 7 OFF 0.0000"))),
    ("malformed BLK", lambda d: edit(d / T, sub("BLK 2 1 ON", "BLK x 1 ON"))),
    ("short BLK", lambda d: edit(d / T, sub("BLK 2 1 ON 99.0000 2.5000", "BLK 2 1 ON 99.0000"))),
    ("host-bound block", lambda d: edit(d / T, sub("BLK 5 3 NUL 100.1000 2.5000", "BLK 5 3 NUL 100.1000 90.0000"))),
    ("VALID pass=0", lambda d: edit(d / T, sub("VALID uso=2 maxerr_rel=1.0e-07 pass=1",
                                               "VALID uso=2 maxerr_rel=1.0e-07 pass=0"))),
    ("VALID uso=2 missing", lambda d: edit(d / T, lambda ls: [x for x in ls if not x.startswith("VALID uso=2")])),
    ("unsupported arm", lambda d: edit(d / T, sub("pol=0", "pol=1"))),
    ("PIN solution differs", lambda d: edit(d / T, sub("PIN idx=100", "PIN idx=101"))),
    ("PIN kernel differs", lambda d: edit(d / "time_c-over_col_r2.txt", sub("name=Cijk_KernelA", "name=Cijk_KernelZ"))),
    ("heuristic cell pins another solution", lambda d: edit(d / "time_c-null_col_r1.txt",
                                                            sub("PIN idx=200", "PIN idx=201"))),
    ("probe OFF word differs", lambda d: edit(d / PE, sub(le("0x21200001"), le("0x21200002")))),
    ("E1 did not fire (e1 probe launches the COL word)", lambda d: edit(d / PE, sub(le("0x01080001"),
                                                                                   le("0x01200001")))),
    ("col library launches the E1 word", lambda d: edit(d / PC, sub(le("0x01200001"), le("0x01080001")))),
    ("uso 1 word differs across libraries", lambda d: edit(d / PC, sub(le("0x00000001"), le("0x00000101")))),
    ("probe marker missing", lambda d: edit(d / PE, sub("PROBE_ON", "PROBE_XX"))),
    ("probe segment with two words", lambda d: edit(d / PE, sub("PROBE_ON", f"[4..7] internalArgs: {le('0x21200003')}\nPROBE_ON"))),
    ("probe segment kernel differs", lambda d: edit(d / PE, sub("Kernel Cijk_KernelA", "Kernel Cijk_KernelZ"))),
    ("probe segment without a launch", lambda d: edit(d / PE, lambda ls: [x for x in ls if "internalArgs:" not in x]
                                                      )),
    ("header library mismatch", lambda d: edit(d / T, sub("lib=e1", "lib=col"))),
    ("header dimensions mismatch", lambda d: edit(d / T, sub("M=1024", "M=2048"))),
    ("header rounds mismatch", lambda d: edit(d / T, sub("rounds=10", "rounds=12"))),
    ("gate E1 column clause fails (consistent nonuniform record)", lambda d: edit(d / G, lambda ls: [
        x.replace("1 of 512 first_diff=-1", "2 of 512 first_diff=256").replace("uniform=1 nonuniform=0",
                                                                              "uniform=0 nonuniform=1") for x in ls])),
    ("gate non-finite output", lambda d: edit(d / "gate/gate_col_c-over_COL.txt", sub("NONFINITE 100 0",
                                                                                       "NONFINITE 100 3"))),
    ("gate on another solution", lambda d: edit(d / G, lambda ls: [x.replace("ALGO 100 ", "ALGO 101 ") for x in ls])),
    ("gate missing", lambda d: (d / "gate/gate_col_c-null_OFF.txt").unlink()),
    ("gate digest changes between repeats", lambda d: edit(d / G, sub("hash=0123456789abcdef", "hash=fedcba9876543210"))),
    ("gate one of three repeats", lambda d: edit(d / G, lambda ls: ls[:3] + ls[-1:])),
    ("gate missing NONFINITE", lambda d: edit(d / G, lambda ls: ls[:1] + ls[2:])),
    ("gate duplicate pair", lambda d: edit(d / G, lambda ls: ls[:3] + ls[1:])),
    ("gate mode uso=0 for E1", lambda d: edit(d / G, lambda ls: [x.replace("uso=2", "uso=0") for x in ls])),
    ("gate N differs", lambda d: edit(d / G, lambda ls: [x.replace("N=512 ", "N=513 ") for x in ls])),
    ("gate width differs", lambda d: edit(d / G, lambda ls: [x.replace("of 512 ", "of 128 ") for x in ls])),
    ("gate first_diff contradicts one distinct", lambda d: edit(d / G, lambda ls: [x.replace("first_diff=-1", "first_diff=256")
                                                                                   for x in ls])),
    ("gate kernel differs", lambda d: edit(d / G, lambda ls: [x.replace("name=Cijk", "name=other") for x in ls])),
    ("gate failed suffix", lambda d: edit(d / G, lambda ls: ls + ["FAIL validation"])),
    ("gate malformed digest", lambda d: edit(d / G, lambda ls: [x.replace(" hash=", " hash=xyz") for x in ls])),
    ("gate header from another library", lambda d: edit(d / G, sub("lib=e1", "lib=merged"))),
    ("gate dtype differs", lambda d: edit(d / G, sub("dtype=f8/f8/f32", "dtype=f8/f8/f16"))),
    ("gate SUMMARY uniform contradicts repeats", lambda d: edit(d / G, sub("uniform=1 nonuniform=0", "uniform=0 nonuniform=1"
                                                                          ))),
    ("record missing a cell", lambda d: (d / "record.json").write_text(json.dumps(
        {"predicted": {"cells": [c for c in json.loads((d / "record.json").read_text())["predicted"]["cells"]
                                 if c["cell"] != "c-null"]}}))),
    ("cells.csv solution differs from the record", lambda d: edit(d / "cells.csv", sub(",4096,100", ",4096,101"))),
]


def main():
    bad = 0
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp) / "base"
        build(base)
        cp, out, runs = run(base)
        rows = {r["cell"]: r for r in csv.DictReader(open(out))} if cp.returncode == 0 and out.exists() else {}
        ok = (cp.returncode == 0 and runs.exists() and set(rows) == {"c-over", "c-null"}
              and abs(float(rows["c-over"]["e1_vs_off_pct"])) < 1e-6
              and abs(float(rows["c-over"]["col_vs_off_pct"]) - 2.0) < 1e-6
              and abs(float(rows["c-over"]["e1_vs_col_pct"]) - 100 * (1 / 1.02 - 1)) < 1e-3
              and abs(float(rows["c-over"]["on_vs_off_pct"]) + 1.0) < 1e-6
              and abs(float(rows["c-over"]["f_in_pct"]) - 0.1) < 1e-3
              and float(rows["c-over"]["tol_pct"]) == 0.3
              and rows["c-over"]["verdict_e1_vs_off"] == "HELD" and rows["c-over"]["verdict_e1_vs_col"] == "HELD"
              and rows["c-null"]["verdict_e1_vs_off"] == "HELD" and rows["c-null"]["verdict_e1_vs_col"] == "HELD")
        print(f"{'ok ' if ok else 'BAD'} clean dataset accepted with the expected ratios and verdicts")
        if not ok:
            print(cp.stdout, cp.stderr)
        bad += not ok
        # Verdict flip: E1 1% slower than OFF (> tol 0.3%) must be FALSIFIED on both comparisons.
        flip = Path(tmp) / "flip"
        build(flip, e1_x=101.0)
        cp, out, _ = run(flip)
        rows = {r["cell"]: r for r in csv.DictReader(open(out))} if cp.returncode == 0 and out.exists() else {}
        ok = (cp.returncode == 0 and rows and rows["c-over"]["verdict_e1_vs_off"] == "FALSIFIED"
              and rows["c-over"]["verdict_e1_vs_col"] == "FALSIFIED"
              and abs(float(rows["c-over"]["e1_vs_off_pct"]) - 1.0) < 1e-6)
        print(f"{'ok ' if ok else 'BAD'} E1 +1% vs OFF is scored FALSIFIED")
        bad += not ok
        cp, out, runs = run(base, ("--rounds", "5"))
        ok = cp.returncode == 1 and not out.exists() and not runs.exists()
        print(f"{'ok ' if ok else 'BAD'} --rounds below the minimum is rejected")
        bad += not ok
        for i, (label, mutate) in enumerate(MUTATIONS):
            d = Path(tmp) / f"m{i}"
            shutil.copytree(base, d)
            mutate(d)
            cp, out, runs = run(d)
            ok = cp.returncode == 1 and not out.exists() and not runs.exists() and "REJECTED" in cp.stderr
            print(f"{'ok ' if ok else 'BAD'} {label}")
            if not ok:
                print("   rc", cp.returncode, cp.stdout[-300:], cp.stderr[-300:])
            bad += not ok
    print(f"{len(MUTATIONS) + 3} cases, {bad} failed")
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(main())
