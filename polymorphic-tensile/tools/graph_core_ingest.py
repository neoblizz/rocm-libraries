#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_core_ingest.py [--out graph/measurements.csv] [--kernels graph/kernels_gfx1201.csv]
                               [--candidates ~/pt-data/su0-retune/task3/candidates.csv] [--summary]

Ingest every measured graph edit of the case studies into ONE table, graph/measurements.csv:
one row per (edit x regime cell), with the edit in graph_core.py edit syntax, the base arm,
the kernel's runtime configuration, the measured delta (positive = edit slower), its noise
floor, coverage tags, and the source file:line it was reduced from.

Reduction rules (stated once, applied everywhere):
  * a cell's value is the MEDIAN over its repeats/blocks of the per-repeat paired delta
    (arm vs that repeat's own base), never a ratio of medians across sessions;
  * noise_pct is the source's own null/floor statistic (median |null| or median floor);
  * rows with cv > 20% are excluded where raw repeats exist (graph_edit_v1/v1b, fairpair);
    coverage records how many repeats survived ("4+4" = intact), never imputed;
  * deltas are copied, not re-derived, where the source only ships a summary (marked).
No GPU.  Kernel parameters come from graph/kernels_gfx1201.csv (written from the task-3
candidate dump on first run) or from the args probes when the host rewrote runtime args.
"""
import argparse
import collections
import csv
import json
import math
import os
import re
import statistics as st
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

PT = gc.PT
RES = "bench/gfx1201/results"
OUT_COLS = ["mid", "case", "edit_id", "edit", "base_edit", "arch", "dtype", "transA", "transB",
            "shape", "M", "N", "K", "batch", "selection", "solution", "MT0", "MT1", "DU", "PGR",
            "WGM", "SU", "shift", "mapping", "GSU_inc", "SU_eff_override", "layoutA", "meas_pct",
            "meas_min_pct", "noise_pct", "n", "coverage", "base_us", "valid", "tags", "cell_key",
            "rho", "token_band", "k_band", "rho_band", "S_base", "D_g_base", "source", "note"]

LLM = {"llama3-8b-q": (4096, 4096), "llama3-8b-kv": (4096, 1024), "llama3-8b-o": (4096, 4096),
       "llama3-8b-gateup": (4096, 14336), "llama3-8b-down": (14336, 4096),
       "llama3-70b-q": (8192, 8192), "llama3-70b-kv": (8192, 1024),
       "llama3-70b-o": (8192, 8192), "llama3-70b-gateup": (8192, 28672),
       "llama3-70b-down": (28672, 8192), "qwen2.5-7b-gateup": (3584, 18944),
       "qwen2.5-7b-down": (18944, 3584)}          # name: (K, N_out); bench/gfx1201/shapes.sh:21-32

E_USO1 = "add_node(USO,mode=1)"
E_USO2 = "add_node(USO,mode=2)"
E_SU0 = "remove_node(StaggerU)"
E_MAP0 = "rewire_edge(StaggerUMapping,wg0)"
E_MAP1 = "rewire_edge(StaggerUMapping,wg1)"


def P(rel):
    return os.path.join(PT, rel)


def read(rel):
    with open(P(rel)) as f:
        return list(csv.DictReader(f))


def ref(rel, i):
    """file:line of the i-th data row (0-based) of a CSV with one header line."""
    return f"{rel}:{i + 2}"


def refs(rel, idx):
    idx = sorted(idx)
    if not idx:
        return rel
    runs, a, b = [], idx[0], idx[0]
    for x in idx[1:]:
        if x == b + 1:
            b = x
        else:
            runs.append((a, b))
            a = b = x
    runs.append((a, b))
    return rel + ":" + ",".join(f"{x + 2}" if x == y else f"{x + 2}-{y + 2}" for x, y in runs)


def med(xs):
    xs = [x for x in xs if x is not None and not (isinstance(x, float) and math.isnan(x))]
    return st.median(xs) if xs else None


def fnum(x):
    try:
        if x in (None, ""):
            return None
        return float(x)
    except ValueError:
        return None


def dtype_tok(s):
    """Map stratum/dtype tokens to graph_core dtype names; returns (dtype, bpe_d)."""
    s = (s or "").lower()
    if s.startswith("f16/") or s in ("hhs", "f16_r", "f16"):
        return "f16", 2
    if s.startswith("bf8/"):
        return "bf8", 4
    if s.startswith("f8/"):
        return "fp8", 4
    if s in ("bbs", "bf16_r", "bf16"):
        return "bf16", 2
    if s in ("bss",):
        return "bf16", 4
    if s in ("hss",):
        return "f16", 4
    if s in ("ss", "s", "sss"):
        return "f32", 4
    if s.startswith("b8") or s.startswith("bf8"):
        return "bf8", 4
    if s.startswith("f8"):
        return "fp8", 4
    return "f16", 2


# ---------------------------------------------------------------------------
# Kernel table (solution index -> parameters)
# ---------------------------------------------------------------------------
def kernel_table(path, candidates):
    if os.path.exists(path):
        return {r["solution"]: r for r in csv.DictReader(open(path))}
    names = {}
    if candidates and os.path.exists(candidates):
        for r in csv.DictReader(open(candidates)):
            names.setdefault(r["solution_index"], (r["dtype"], r["solution_name"]))
    for rel in (f"{RES}/graph_edit_v1_gfx1201.csv", f"{RES}/graph_edit_v1b_gfx1201.csv",
                f"{RES}/graph_edit_v2_raw_gfx1201.csv", f"{RES}/e3_raw_gfx1201.csv"):
        for r in read(rel):
            n = r.get("solution_name") or ""
            if "..." not in n and r.get("solution_index_used"):
                names.setdefault(r["solution_index_used"], (r.get("dtype"), n))
    rows = {}
    for idx, (dt, n) in names.items():
        p = gc.parse_kernel_name(n)
        if "MT0" not in p:
            continue
        rows[idx] = {"solution": idx, "dtype": dt, "MT0": p["MT0"], "MT1": p["MT1"], "DU": p["DU"],
                     "SU": p.get("SU", ""), "SUM": p.get("SUM", ""), "SUS": p.get("SUS", ""),
                     "GSU": p.get("GSU", ""), "PGR": p.get("PGR", ""), "WGM": p.get("WGM", "")}
    return rows


def kernel_cfg(kt, idx, bpe):
    k = kt.get(str(idx))
    if not k:
        return {}
    du = int(k["DU"])
    sus = int(k["SUS"]) if str(k.get("SUS", "")).isdigit() else None
    return {"MT0": int(k["MT0"]), "MT1": int(k["MT1"]), "DU": du,
            "PGR": int(k["PGR"]) if str(k.get("PGR", "")).isdigit() else "",
            "WGM": int(k["WGM"]) if str(k.get("WGM", "")).lstrip("-").isdigit() else "",
            "SU": int(k["SU"]) if str(k.get("SU", "")).isdigit() else 0,
            "mapping": int(k["SUM"]) if str(k.get("SUM", "")).isdigit() else 0,
            "shift": gc.stride_shift(sus, du, bpe)}


# ---------------------------------------------------------------------------
# Row builder
# ---------------------------------------------------------------------------
class Sink:
    def __init__(self):
        self.rows = []

    def add(self, **kw):
        r = {c: "" for c in OUT_COLS}
        r.update({k: v for k, v in kw.items() if k in r})
        r.setdefault("arch", "gfx1201")
        if not r["arch"]:
            r["arch"] = "gfx1201"
        if not r["batch"]:
            r["batch"] = 1
        if not r["transA"]:
            r["transA"] = "T"
        if not r["transB"]:
            r["transB"] = "N"
        if r["layoutA"] == "":
            r["layoutA"] = "natural"
        extra = kw.get("tags") or []
        r["tags"] = ";".join(extra) if isinstance(extra, (list, tuple)) else extra
        r["mid"] = f"m{len(self.rows) + 1:04d}"
        r["cell_key"] = "|".join(str(r[c]) for c in ("arch", "dtype", "M", "N", "K", "solution"))
        self.rows.append(r)
        return r


def enrich(rows):
    k = gc.load_constants(None)
    for r in rows:
        try:
            cell = row_cell(r)
            if cell.get("MT0") in (None, "") or not cell.get("K"):
                continue
            rg = gc.regime(cell)
            r["rho"] = round(rg["rho"], 4)
            r["token_band"] = rg["token_band"]
            r["k_band"] = rg["k_band"]
            r["rho_band"] = gc.rho_band(rg["rho"])
            if r["arch"] == "gfx1201":
                base, _, _ = gc.apply_edit(cell, gc.parse_edit(r["base_edit"]))
                stt = gc.mechanism_state(base, k)
                r["S_base"] = stt["S"]
                r["D_g_base"] = stt["D_g"]
        except Exception as ex:  # keep the row; mark it
            r["tags"] = (r["tags"] + ";" if r["tags"] else "") + f"enrich_error:{type(ex).__name__}"


INT_FIELDS = ("M", "N", "K", "batch", "MT0", "MT1", "DU", "PGR", "WGM", "SU", "shift", "mapping",
              "GSU_inc", "SU_eff_override")


def row_cell(r):
    """measurements.csv row -> graph_core cell (base configuration of the incumbent)."""
    c = {"arch": r["arch"], "dtype": r["dtype"], "transA": r["transA"] or "T",
         "transB": r["transB"] or "N", "layoutA": r.get("layoutA") or "natural"}
    for f in INT_FIELDS:
        v = r.get(f)
        if v in (None, ""):
            continue
        try:
            c[f] = int(float(v))
        except ValueError:
            pass
    if c.get("dtype") in ("bf8", "fp8"):
        c["bpe_d"] = 4
    if r.get("base_us") not in (None, ""):
        c["base_us"] = float(r["base_us"])
    if "GSU_inc" in c:
        c["GSU"] = c["GSU_inc"]
    return c


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
def src_uso_r2(sink, kt):
    rel, prel = "data/uso_r2_cells_gfx1201.csv", "data/uso_r2_predictions_gfx1201.csv"
    preds = {(r["stratum"], r["shape"], r["tokens"]): r for r in read(prel)}
    for i, r in enumerate(read(rel)):
        p = preds[(r["stratum"], r["shape"], r["tokens"])]
        dt, bpe_d = dtype_tok(r["stratum"])
        mt0, mt1, du = gc.parse_mt(p["mt"])
        sink.add(case="su_removal", edit_id="uso1", edit=E_USO1, base_edit="", dtype=dt,
                 shape=r["shape"], M=r["N_out"], N=r["tokens"], K=r["K"], selection="pinned",
                 solution=r["pin"], MT0=mt0, MT1=mt1, DU=du, SU=p["su_OFF"], shift=p["shift_OFF"],
                 mapping=p["map_OFF"], meas_pct=r["delta_on"], noise_pct=r["floor"],
                 base_us=r["off_us"], coverage="retained", valid="yes",
                 tags=["stratum=" + r["stratum"]], source=ref(rel, i),
                 note="notes/uso-fp8-r2.md section 5 (USO cost, 168/168 retained)")


def src_uso_r2_col(sink, kt):
    rel, prel = "data/uso_r2_colmode_cells_gfx1201.csv", "data/uso_r2_predictions_gfx1201.csv"
    preds = {(r["stratum"], r["shape"], r["tokens"]): r for r in read(prel)}
    for i, r in enumerate(read(rel)):
        p = preds[(r["stratum"], r["shape"], r["tokens"])]
        dt, _ = dtype_tok(r["stratum"])
        mt0, mt1, du = gc.parse_mt(p["mt"])
        common = dict(dtype=dt, shape=r["shape"], M=r["N_out"], N=r["tokens"], K=r["K"],
                      selection="pinned", solution=r["pin"], MT0=mt0, MT1=mt1, DU=du,
                      SU=p["su_OFF"], shift=p["shift_OFF"], mapping=p["map_OFF"],
                      noise_pct=r["floor"], base_us=r["off_us"], coverage="retained 23/24",
                      valid="yes", source=ref(rel, i))
        sink.add(case="column_mode", edit_id="uso2_col", edit=E_USO2, base_edit="",
                 meas_pct=r["delta_pol"], tags=["stratum=" + r["stratum"], "arm=COL"],
                 note="notes/uso-fp8-r2.md section 6 (column mode)", **common)
        sink.add(case="su_removal", edit_id="uso1", edit=E_USO1, base_edit="",
                 meas_pct=r["delta_on"], tags=["stratum=" + r["stratum"], "replicate_run=colmode"],
                 note="notes/uso-fp8-r2.md section 6 (ON arm of the column-mode run)", **common)


def _args_table(rel):
    t = {}
    for r in read(rel):
        key = (r["shape"], str(r["tokens"]), r.get("solution_index", "-1"), r["arm"])
        t[key] = r
    return t


def src_graph_delta(sink, kt, pinned):
    rel = f"{RES}/graph_delta_pin_summary_gfx1201.csv" if pinned else \
        f"{RES}/graph_delta_ab_summary_gfx1201.csv"
    rows = read(rel)
    if pinned:
        pins = {(r["name"], r["tokens"]): r["solution_index"]
                for r in read(f"{RES}/graph_delta_pins_gfx1201.csv")}
        args = _args_table(f"{RES}/uso_col_args_pin_gfx1201.csv")
    else:
        args = {}
        for r in read(f"{RES}/graph_delta_args_gfx1201.csv"):
            args[(r["shape"], str(r["tokens"]), "-1", r["arm"])] = r
    groups = collections.defaultdict(list)
    for i, r in enumerate(rows):
        groups[(r["shape"], r["tokens"])].append((i, r))
    for (shape, tok), grp in sorted(groups.items()):
        K, nout = LLM[shape]
        if pinned:
            sol = pins[(shape, tok)]
            a = args.get((shape, tok, sol, "base"))
            kc = kernel_cfg(kt, sol, 2)
            if a:
                kc.update(SU=int(a["StaggerU"]), shift=int(a["strideShift"]),
                          mapping=int(a["StaggerUMapping"]))
        else:
            sol = ""
            a = args.get((shape, tok, "-1", "base"))
            if not a:
                continue
            p = gc.parse_kernel_name(a["kernel"])
            kc = {"MT0": p["MT0"], "MT1": p["MT1"], "DU": p["DU"], "PGR": p.get("PGR", ""),
                  "WGM": p.get("WGM", ""), "SU": int(a["StaggerU"]),
                  "shift": int(a["strideShift"]), "mapping": int(a["StaggerUMapping"])}
        idx = [i for i, _ in grp]
        noise = med([fnum(r["noise_pct"]) for _, r in grp])
        base_us = med([fnum(r["base_mean_us"]) for _, r in grp])
        for arm, edit, case in (("su0", E_SU0, "su_removal"), ("map0", E_MAP0, "column_mode"),
                                ("map1", E_MAP1, "column_mode")):
            vals = [fnum(r[f"{arm}_mean_pct"]) for _, r in grp]
            mins = [fnum(r[f"{arm}_min_pct"]) for _, r in grp]
            agree = sum(int(r[f"{arm}_agree"]) for _, r in grp)
            null_edit = (arm == "map0" and kc.get("mapping") == 0) or \
                        (arm == "map1" and kc.get("mapping") == 1)
            sink.add(case=case, edit_id=f"env_{arm}", edit=edit, base_edit="", dtype="f16",
                     shape=shape, M=nout, N=tok, K=K,
                     selection="pinned" if pinned else "heuristic", solution=sol,
                     meas_pct=round(med(vals), 3), meas_min_pct=round(med(mins), 3),
                     noise_pct=noise, n=len(vals), base_us=base_us,
                     coverage=f"{len(vals)} reps; sign-agree {agree}/{len(vals)}", valid="yes",
                     tags=(["null_edit"] if null_edit else []) + ["env_override"],
                     source=refs(rel, idx),
                     note="notes/graph-delta.md section 6.%s" % ("3" if pinned else "2"), **kc)


def src_uso_col(sink, kt):
    for rel, pinned, extra in ((f"{RES}/uso_col_ab_heur_summary_gfx1201.csv", False, ""),
                               (f"{RES}/uso_col_ab_heur_kv_retest_summary_gfx1201.csv", False,
                                "kv_retest"),
                               (f"{RES}/uso_col_ab_pin_summary_gfx1201.csv", True, "")):
        rows = read(rel)
        args = _args_table(f"{RES}/uso_col_args_pin_gfx1201.csv" if pinned
                           else f"{RES}/uso_col_args_heur_gfx1201.csv")
        groups = collections.defaultdict(list)
        for i, r in enumerate(rows):
            groups[(r["shape"], r["tokens"], r["solution_index"])].append((i, r))
        for (shape, tok, sol), grp in sorted(groups.items()):
            K, nout = LLM[shape]
            a = args.get((shape, tok, sol, "base"))
            if not a:
                continue
            if pinned:
                kc = kernel_cfg(kt, sol, 2)
            else:
                mt0, mt1, du = gc.parse_mt(a["kernel_mt"])
                kc = {"MT0": mt0, "MT1": mt1, "DU": du}
            kc.update(SU=int(a["StaggerU"]), shift=int(a["strideShift"]),
                      mapping=int(a["StaggerUMapping"]))
            strict = [(i, r) for i, r in grp if r["strict"] == "1"]
            use = strict if strict else grp
            cov = f"{len(strict)} strict of {len(grp)} reps" if strict else \
                f"0 strict of {len(grp)} reps (all used)"
            noise = med([abs(fnum(r["null_pct"])) for _, r in use if fnum(r["null_pct"]) is not None])
            base_us = med([fnum(r["base_mean_us"]) for _, r in use])
            arms = [("col", E_USO2, "column_mode"), ("uso1", E_USO1, "su_removal")]
            if pinned:
                arms.insert(1, ("map0", E_MAP0, "column_mode"))
            for arm, edit, case in arms:
                vals = [fnum(r[f"{arm}_mean_pct"]) for _, r in use]
                mins = [fnum(r[f"{arm}_min_pct"]) for _, r in use]
                tags = ["strict" if strict else "nonstrict"] + ([extra] if extra else [])
                if arm in ("col", "map0") and kc.get("mapping") == 0:
                    tags.append("null_edit")
                sink.add(case=case, edit_id=f"uso_col_{arm}", edit=edit, base_edit="",
                         dtype="f16", shape=shape, M=nout, N=tok, K=K,
                         selection="pinned" if pinned else "heuristic",
                         solution="" if sol == "-1" else sol, meas_pct=round(med(vals), 3),
                         meas_min_pct=round(med(mins), 3), noise_pct=noise, n=len(vals),
                         base_us=base_us, coverage=cov, valid="yes", tags=tags,
                         source=refs(rel, [i for i, _ in use]),
                         note="notes/uso-column-mode.md section 4", **kc)


def src_optb(sink, kt):
    kc0 = kernel_cfg(kt, "10613", 2)            # file index 729 = full-library 10613
    kc0.update(SU=32, shift=1, mapping=0)       # data/uso_r2_predictions_gfx1201.csv f16 down 128
    for rel, arms in ((f"{RES}/uso_col_optb_ab_summary_gfx1201.csv",
                       ("uso1", "b4", "b8", "b16", "b8rt")),
                      (f"{RES}/uso_col_optb4c_ab_summary_gfx1201.csv", ("uso1", "b4", "b4c"))):
        rows = read(rel)
        groups = collections.defaultdict(list)
        for i, r in enumerate(rows):
            groups[(r["shape"], r["tokens"])].append((i, r))
        for (shape, tok), grp in sorted(groups.items()):
            K, nout = LLM[shape]
            strict = [(i, r) for i, r in grp if r["strict"] == "1"]
            use = strict if strict else grp
            noise = med([abs(fnum(r["null_pct"])) for _, r in use if fnum(r["null_pct"]) is not None])
            base_us = med([fnum(r["base_mean_us"]) for _, r in use])
            for arm in arms:
                if arm == "uso1":
                    edit, case, eid = E_USO1, "su_removal", "optb_run_uso1"
                else:
                    g = int(re.sub(r"\D", "", arm[:3]) or 4) if arm != "b8rt" else 8
                    g = {"b4": 4, "b8": 8, "b16": 16, "b8rt": 8, "b4c": 4}[arm]
                    gsuc = 1 if arm == "b4c" else 0
                    edit = f"{E_USO1};add_node(SummationSplit,g={g},GSUC={gsuc},GA=2)"
                    case, eid = "option_b", f"optb_{arm}"
                vals = [fnum(r[f"{arm}_mean_pct"]) for _, r in use]
                mins = [fnum(r[f"{arm}_min_pct"]) for _, r in use]
                sink.add(case=case, edit_id=eid, edit=edit, base_edit="", dtype="f16",
                         shape=shape, M=nout, N=tok, K=K, selection="pinned", solution="10613",
                         meas_pct=round(med(vals), 3), meas_min_pct=round(med(mins), 3),
                         noise_pct=noise, n=len(vals), base_us=base_us,
                         coverage=(f"{len(strict)} strict of {len(grp)}" if strict else
                                   f"0 strict of {len(grp)} (all used)"), valid="yes",
                         tags=["strict" if strict else "nonstrict",
                               "runtime_gsu" if arm == "b8rt" else ""],
                         source=refs(rel, [i for i, _ in use]),
                         note="notes/uso-column-mode.md section 5 (option B; base = stagger on)",
                         **kc0)


REMAP_CASES = {   # notes/codex-remap.md: case -> (shape, tokens, solution)
    "q128": ("llama3-8b-q", 128, "10613"), "down128": ("llama3-8b-down", 128, "10613"),
    "gate128": ("llama3-8b-gateup", 128, "10475"), "gate512": ("llama3-8b-gateup", 512, "10658")}
REMAP_EDITS = {"off": (E_USO1, "su_removal"),
               "panel": (f"{E_USO1};add_node(PanelPitchA)", "layout_remap"),
               "strip": (f"{E_USO1};add_node(StripA)", "layout_remap"),
               "pitch": (f"{E_USO1};add_node(PanelPitchA);add_node(PanelPitchB)", "layout_remap")}


def _remap_kc(kt, case):
    shape, tok, sol = REMAP_CASES[case]
    kc = kernel_cfg(kt, sol, 2)
    # runtime args on these incumbents: SU 32, shift from SUS, mapping 0 (packets in
    # data/codex_remap_strip_gfx1201_gates.json show the stagger byte set in `on`, clear in `off`)
    return shape, tok, sol, kc


def src_remap_r1(sink, kt):
    rel = "data/codex_remap_gfx1201.csv"
    rows = read(rel)
    by = collections.defaultdict(list)
    for i, r in enumerate(rows):
        by[r["case"]].append((i, r))
    for case, grp in by.items():
        shape, tok, sol, kc = _remap_kc(kt, case)
        K, nout = LLM[shape]
        ratios = collections.defaultdict(list)
        nulls = []
        for i, r in grp:
            order = r["order"].split("/")
            vals = collections.defaultdict(list)
            for j, arm in enumerate(order):
                vals[arm].append(float(r[f"slot{j + 1}_us"]))
            on = st.mean(vals["on"])
            for arm in ("off", "panel"):
                if vals.get(arm):
                    ratios[arm].append(100.0 * (st.mean(vals[arm]) / on - 1))
            if len(vals["on"]) == 2:
                nulls.append(100.0 * abs(vals["on"][0] / vals["on"][1] - 1))
        base_us = med([st.mean([float(r[f"slot{j + 1}_us"]) for j, a in
                                enumerate(r["order"].split("/")) if a == "on"]) for _, r in grp])
        for arm in ("off", "panel"):
            if not ratios[arm]:
                continue
            edit, ecase = REMAP_EDITS[arm]
            sink.add(case=ecase, edit_id=f"remap_r1_{arm}", edit=edit, base_edit="", dtype="f16",
                     shape=shape, M=nout, N=tok, K=K, selection="pinned", solution=sol,
                     meas_pct=round(med(ratios[arm]), 3), noise_pct=round(med(nulls), 3),
                     n=len(ratios[arm]), base_us=base_us, coverage=f"{len(ratios[arm])} of {len(grp)} repeats (6-slot rounds + 4-slot confirm)",
                     valid="yes", tags=["remap_round=r1", "prepacked"],
                     source=refs(rel, [i for i, _ in grp]),
                     note="notes/codex-remap.md (timing); reduced here: median over repeats of "
                          "the per-repeat mean-of-two-slots ratio", **kc)


def src_remap_blocks(sink, kt, rel, arms, round_tag, note):
    """codex-remap r2/strip: median over blocks of 100*(test/ref-1), arm value per block =
    mean of its two slot medians, slot median = median of the seven sub-means
    (notes/codex-remap-r2.md lines 125-136)."""
    rows = read(rel)
    slots = collections.defaultdict(lambda: collections.defaultdict(list))
    idx = collections.defaultdict(list)
    for i, r in enumerate(rows):
        if r["stage"] != "bench":
            continue
        subs = [float(r[f"us{j}"]) for j in range(1, 8) if r.get(f"us{j}")]
        slots[(r["case"], r["repeat"])][r["arm"]].append(st.median(subs))
        idx[r["case"]].append(i)
    cases = sorted({c for c, _ in slots})
    for case in cases:
        shape, tok, sol, kc = _remap_kc(kt, case)
        K, nout = LLM[shape]
        blocks = [v for (c, _), v in slots.items() if c == case]
        def arm_val(b, a):
            return st.mean(b[a]) if b.get(a) else None
        nulls = [100.0 * (arm_val(b, "null") / arm_val(b, "on") - 1) for b in blocks
                 if arm_val(b, "null") and arm_val(b, "on")]
        base_us = med([arm_val(b, "on") for b in blocks])
        for arm in arms:
            d = [100.0 * (arm_val(b, arm) / arm_val(b, "on") - 1) for b in blocks
                 if arm_val(b, arm) and arm_val(b, "on")]
            if not d:
                continue
            edit, ecase = REMAP_EDITS[arm]
            sink.add(case=ecase, edit_id=f"remap_{round_tag}_{arm}", edit=edit, base_edit="",
                     dtype="f16", shape=shape, M=nout, N=tok, K=K, selection="pinned",
                     solution=sol, meas_pct=round(med(d), 3),
                     noise_pct=round(med([abs(x) for x in nulls]), 3), n=len(d), base_us=base_us,
                     coverage=f"{len(d)} blocks", valid="yes",
                     tags=[f"remap_round={round_tag}", "prepacked",
                           f"null_median={med(nulls):+.3f}"],
                     source=refs(rel, idx[case]), note=note, **kc)


def src_streamk(sink):
    for arch in ("gfx942", "gfx950"):
        rel = f"data/feature_enable_p2_measured_{arch}.csv"
        for i, r in enumerate(read(rel)):
            if not r.get("arm") or r.get("meas_delta_mean") in ("", None):
                continue
            p = gc.parse_kernel_name(r["inc_kernel"])
            if "MT0" not in p:
                continue
            fn = r.get("file", "")
            ta = "N" if "_Ailk_" in r["inc_kernel"] else "T"
            tb = "T" if "_Bjlk_" in r["inc_kernel"] else "N"
            dt = "bf16" if "_BBS_" in r["inc_kernel"] or "BBS" in fn else \
                ("f16" if "_HHS_" in r["inc_kernel"] else
                 ("fp8" if "F8" in r["inc_kernel"] else "f32"))
            valid = "yes" if r["edit_valid"] == "pass" and r["inc_valid"] == "pass" else \
                ("FAIL" if "FAIL" in (r["edit_valid"], r["inc_valid"]) else "unvalidated")
            edit = "add_node(StreamK)" if r["arm"] == "sk3" else "add_node(StreamK,WA=hybrid)"
            tags = ["stratum=" + r["stratum"].split(":")[0], f"tiles={r['tiles']}",
                    f"iters={r['iters']}", f"sk_grid={r['sk_grid']}", f"gsu_eff={r['gsu_eff']}"]
            if r["arm"] == "sk5_ws":
                tags.append("ran_static_grid (host ran StaticGrid, not Hybrid)")
            sink.add(case="streamk", edit_id=f"sk_{r['arm']}", edit=edit, base_edit="",
                     arch=arch, dtype=dt, transA=ta, transB=tb, shape=f"{arch}-cell{r['cell']}",
                     M=r["M"], N=r["N"], K=r["K"], batch=r["B"] or 1, selection="pinned",
                     solution=r["solution"], MT0=p["MT0"], MT1=p["MT1"], DU=p["DU"],
                     GSU_inc=r["gsu_eff"], meas_pct=round(100 * float(r["meas_delta_mean"]), 3),
                     meas_min_pct=round(100 * float(r["meas_delta_mincall"]), 3)
                     if r["meas_delta_mincall"] else "",
                     noise_pct=round(100 * float(r["floor_used"]), 3) if r["floor_used"] else "",
                     n=r.get("n_edit", ""), base_us=r["inc_mean_us"], coverage=r["blocks"],
                     valid=valid, tags=tags, source=ref(rel, i),
                     note=f"notes/feature-enable.md section 11; frozen prediction "
                          f"{float(r['predicted_delta']) * 100:+.1f}% (pre-registered)")


def src_ws(sink):
    rel = "data/codex_ws_measured.csv"
    plan = json.load(open(P("data/codex_ws_plan.json")))
    for i, r in enumerate(read(rel)):
        cell = plan[r["cell"]]
        args = cell["args"]
        if isinstance(args, str):
            args = eval(args, {}, {})            # list repr written by tools/codex_ws
        av = dict(zip(args[0::2], args[1::2])) if isinstance(args, list) else {}
        M, N, K = av.get("-m"), av.get("-n"), av.get("-k")
        arms = cell["arms"]
        if isinstance(arms, str):
            arms = eval(arms, {}, {})
        kname = arms["A"]["kernel"]
        p = gc.parse_kernel_name(kname)
        ta = "N" if "_Ailk_" in kname else "T"
        tb = "T" if "_Bjlk_" in kname else "N"
        pair = r["pair"]
        if pair == "QA":
            edit, base = "add_node(StreamK,WA=queue)", ""
        elif pair == "SA":
            edit, base = "add_node(StreamK,WA=queue);add_node(WorkQueueStealing)", ""
        else:
            edit, base = "add_node(WorkQueueStealing)", "add_node(StreamK,WA=queue)"
        sink.add(case="work_stealing" if pair != "QA" else "streamk", edit_id=f"ws_{pair}",
                 edit=edit, base_edit=base, arch="gfx942", dtype="fp8", transA=ta, transB=tb,
                 shape=f"gfx942-ws-cell{r['cell']}", M=M, N=N, K=K, selection="pinned",
                 solution=f"ws-cell{r['cell']}", MT0=p.get("MT0"), MT1=p.get("MT1"),
                 DU=p.get("DU"), GSU_inc=1, meas_pct=r["mean_pct"], meas_min_pct=r["min_pct"],
                 noise_pct=r["floor_pct"], n="6 blocks x 12 calls", base_us=r["base_us"],
                 coverage="6 balanced blocks", valid="yes",
                 tags=[f"result={r['result']}", f"frozen_pred={r['predicted_pct']}",
                       f"grid_A={arms['A'].get('grid')}"],
                 source=ref(rel, i), note="notes/codex-ws.md (pairs Q/A, S/A, S/Q)")


def _raw_groups(rel, keep_arms):
    """graph_edit_v1/v1b/v2_raw/fairpair: (group, arm) -> list of (row, mean_us, min_us)."""
    g = collections.defaultdict(list)
    drop = collections.Counter()
    for i, r in enumerate(read(rel)):
        if r["arm"] not in keep_arms:
            continue
        cv = fnum(r.get("cv"))
        if not r.get("mean_us") or cv is None or cv > 0.20 or \
                r.get("status") not in ("converged", "stable"):
            drop[(r["group"], r["arm"])] += 1
            continue
        g[(r["group"], r["arm"])].append((i, float(r["mean_us"]), fnum(r["min_us"]), r))
    return g, drop


def src_graph_edit_v1(sink, kt):
    for rel, tag in ((f"{RES}/graph_edit_v1_gfx1201.csv", "V1"),
                     (f"{RES}/graph_edit_v1b_gfx1201.csv", "V1b")):
        g, drop = _raw_groups(rel, ("stagger", "su0"))
        groups = sorted({k[0] for k in g} | {k[0] for k in drop})
        for grp in groups:
            a, b = g.get((grp, "stagger"), []), g.get((grp, "su0"), [])
            if not a or not b:
                continue
            r0 = a[0][3]
            sol = r0["solution_index_used"]
            dt, _ = dtype_tok(r0["dtype"])
            bpe = gc.BPE[dt]
            kc = kernel_cfg(kt, sol, bpe)
            dm = 100.0 * (med([x[1] for x in b]) / med([x[1] for x in a]) - 1)
            dn = 100.0 * (med([x[2] for x in b]) / med([x[2] for x in a]) - 1)
            na, nb = len(a), len(b)
            cov = f"{na}+{nb}" + (" intact" if na >= 4 and nb >= 4 else " incomplete")
            tags = [tag, "pinned_N_sweep" if tag == "V1" else "pinned_K_sweep"]
            if (dm > 0) != (dn > 0):
                tags.append("sign_conflict(mean,min)")
            if r0["M"] == "4096" and r0["K"] == "14336" and r0["N"] == "2048":
                tags.append("dup_cell_V1_V1b(K14336,N2048): same fold")
            sink.add(case="su_removal", edit_id=f"{tag.lower()}_su0", edit=E_SU0, base_edit="",
                     dtype=dt, shape=grp, M=r0["M"], N=r0["N"], K=r0["K"], selection="pinned",
                     solution=sol, meas_pct=round(dm, 3), meas_min_pct=round(dn, 3),
                     noise_pct=0.7, n=f"{na}+{nb}", base_us=round(med([x[1] for x in a]), 3),
                     coverage=cov, valid="yes", tags=tags,
                     source=refs(rel, [x[0] for x in a + b]),
                     note="notes/graph-edit-procedure.md V1/V1b (cv>20% repeats dropped; noise = "
                          "gfx1201 ABBA floor 0.7%, notes/su0-retune.md)", **kc)


def src_e3(sink, kt):
    rel = f"{RES}/e3_summary_gfx1201.csv"
    rows = read(rel)
    kc = kernel_cfg(kt, "10421", 2)
    by = collections.defaultdict(dict)
    for i, r in enumerate(rows):
        by[r["group"]][r["arm"]] = (i, r)
    for grp, arms in by.items():
        if grp == "shift":
            ref_i, ref_r = arms["shift1"]          # shipped SUS 256 at DU 64 f16 -> shift 1
            for arm in ("shift0", "shift2", "shift3"):
                i, r = arms[arm]
                d = 100.0 * (float(r["median_mean_us"]) / float(ref_r["median_mean_us"]) - 1)
                s = int(arm[-1])
                sink.add(case="stride_shift", edit_id=f"e3b_{arm}", edit=f"set(strideShift={s})",
                         base_edit="set(StaggerU=32)", dtype="f16", shape="e3_4096x4096",
                         M=r["M"], N=r["N"], K=r["K"], selection="pinned", solution="10421",
                         meas_pct=round(d, 3), noise_pct=0.7, n=r["n"],
                         base_us=ref_r["median_mean_us"], coverage="7+7 medians", valid="yes",
                         tags=["E3b", "vs_shift1_same_session"], source=refs(rel, [i, ref_i]),
                         note="notes/su0-retune.md E3b", **dict(kc, SU=32, shift=1))
            continue
        if "su0" not in arms:
            continue
        i0, r0 = arms["su0"]
        for arm in ("su2", "su8", "su32"):
            if arm not in arms:
                continue
            i, r = arms[arm]
            v = int(arm[2:])
            tags = ["E3a" if grp.startswith("kcurve") else "E3c_null"]
            sink.add(case="su_removal", edit_id=f"e3_{arm}", edit=f"set(StaggerU={v})",
                     base_edit=E_SU0, dtype="f16", shape=f"e3_{grp}", M=r["M"], N=r["N"],
                     K=r["K"], selection="pinned", solution="10421",
                     meas_pct=r["delta_pct_vs_su0"], noise_pct=0.7, n=r["n"],
                     base_us=r0["median_mean_us"], coverage="7+7 medians", valid="yes",
                     tags=tags + ["direction=add_stagger_on_su0_base"],
                     source=refs(rel, [i, i0]), note="notes/su0-retune.md E3a/E3c", **kc)


def src_e2(sink, kt):
    rel = f"{RES}/e2_shapes_gfx1201.csv"
    for i, r in enumerate(read(rel)):
        dt, bpe_d = dtype_tok(r["dtype"])
        mt0, mt1, du = gc.parse_mt(r["MT"])
        parts = r["stratum"].split("|")
        mapping = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else 0
        tr = r["transpose"]
        sink.add(case="su_removal", edit_id="e2_su0", edit=E_SU0, base_edit="", dtype=dt,
                 transA=tr[0], transB=tr[1], shape=r["group"], M=r["M"], N=r["N"], K=r["K"],
                 selection="heuristic", solution="", MT0=mt0, MT1=mt1, DU=du,
                 SU=r["effective_SU"], SU_eff_override=r["effective_SU"], shift=0,
                 mapping=mapping, meas_pct=r["delta_pct"], noise_pct=4.35,
                 n=f"{r['n_base']}+{r['n_su0']}", base_us=r["base_us"],
                 coverage=f"{r['n_base']}+{r['n_su0']}", valid="yes",
                 tags=["E2", "stratum=" + r["stratum"], "noise=per-shape sd 4.35%"],
                 source=ref(rel, i), note="notes/su0-retune.md E2 (111 shapes)")


def src_fairpair(sink, kt):
    for rel, arm, tag in ((f"{RES}/fairpair_llm_gfx1201.csv", "su0lib", "fairpair_lib"),
                          (f"{RES}/fairpair_llm_envctl_gfx1201.csv", "su0env", "fairpair_env")):
        g, drop = _raw_groups(rel, ("base", arm))
        for grp in sorted({k[0] for k in g}):
            a, b = g.get((grp, "base"), []), g.get((grp, arm), [])
            if not a or not b:
                continue
            r0 = a[0][3]
            sol = r0["solution_index_used"]
            if sol != b[0][3]["solution_index_used"]:
                continue
            dt, _ = dtype_tok(r0["dtype"])
            kc = kernel_cfg(kt, sol, gc.BPE[dt])
            if not kc:
                kc = {"MT0": 1, "MT1": 1, "DU": 1, "SU": 0}       # wvSplitK (no stagger)
            dm = 100.0 * (med([x[1] for x in b]) / med([x[1] for x in a]) - 1)
            dn = 100.0 * (med([x[2] for x in b]) / med([x[2] for x in a]) - 1)
            m = re.match(r"llm_(.+)_M(\d+)_", grp)
            shape = m.group(1) if m else grp
            tags = [tag] + (["sign_conflict(mean,min)"] if (dm > 0) != (dn > 0) else [])
            if not kt.get(sol):
                tags.append("non_tensile_kernel(wvSplitK): stagger absent")
            na, nb = len(a), len(b)
            sink.add(case="su_removal", edit_id=tag, edit=E_SU0, base_edit="", dtype=dt,
                     shape=shape, M=r0["M"], N=r0["N"], K=r0["K"], selection="heuristic",
                     solution=sol, meas_pct=round(dm, 3), meas_min_pct=round(dn, 3),
                     noise_pct=0.7, n=f"{na}+{nb}", base_us=round(med([x[1] for x in a]), 3),
                     coverage=f"{na}+{nb}" + (" intact" if min(na, nb) >= 4 else " incomplete"),
                     valid="yes", tags=tags, source=refs(rel, [x[0] for x in a + b]),
                     note="notes/su0-retune.md Task 4(b) (same solution index both arms)", **kc)


def src_uso_perf(sink, kt):
    rel = f"{RES}/uso_perf_cells.csv"
    summ = {}
    for r in csv.DictReader(open(P("bench/gfx1201/solution_summary_gfx1201.csv"))):
        if r["dtype"] == "f16_r":
            summ[(r["shape"], r["M"])] = r["solution_index"]
    groups = collections.defaultdict(list)
    for i, r in enumerate(read(rel)):
        groups[(r["shape"], r["tokens"])].append((i, r))
    for (shape, tok), grp in sorted(groups.items()):
        if shape not in LLM:
            continue
        K, nout = LLM[shape]
        sol = summ.get((shape, tok), "")
        kc = kernel_cfg(kt, sol, 2) if sol else {}
        tags = ["Q4"]
        if not kc:
            kc = {"MT0": 1, "MT1": 1, "DU": 1, "SU": 0}
            tags.append("non_tensile_kernel(wvSplitK): stagger absent")
        vals = [fnum(r["delta_pct"]) for _, r in grp]
        sink.add(case="su_removal", edit_id="uso_q4", edit=E_USO1, base_edit="", dtype="f16",
                 shape=shape, M=nout, N=tok, K=K, selection="heuristic", solution=sol,
                 meas_pct=round(med(vals), 3),
                 noise_pct=round(med([fnum(r["noise_pct"]) for _, r in grp]), 3), n=len(vals),
                 base_us=round(med([fnum(r["off_us"]) for _, r in grp]), 3),
                 coverage=f"{len(vals)} reps", valid="yes", tags=tags,
                 source=refs(rel, [i for i, _ in grp]),
                 note="notes/uniform-summation-order.md Q4 (heuristic pick from "
                      "bench/gfx1201/solution_summary_gfx1201.csv)", **kc)


def src_graph_edit_v2(sink, kt):
    rel = f"{RES}/graph_edit_v2_raw_gfx1201.csv"
    g = collections.defaultdict(list)
    for i, r in enumerate(read(rel)):
        cv = fnum(r.get("cv"))
        if not r.get("mean_us") or cv is None or cv > 0.2:
            continue
        g[(r["group"], r["arm"])].append((i, float(r["mean_us"]), r))
    for grp in sorted({k[0] for k in g}):
        base = g.get((grp, "shipped"))
        if not base:
            continue
        r0 = base[0][2]
        dt, _ = dtype_tok(r0["dtype"])
        bpe = gc.BPE[dt]
        sol = r0["solution_index_used"]
        kc = kernel_cfg(kt, sol, bpe)
        if not kc:
            kc = {k: v for k, v in gc.parse_kernel_name(r0["solution_name"]).items()
                  if k in ("MT0", "MT1", "DU", "SU", "PGR", "WGM")}
        tb = med([x[1] for x in base])
        m = re.match(r"llm_(.+)_M(\d+)_", grp)
        shape = m.group(1) if m else grp
        for arm in sorted({k[1] for k in g if k[0] == grp}):
            if arm == "shipped":
                continue
            rows = g[(grp, arm)]
            d = 100.0 * (med([x[1] for x in rows]) / tb - 1)
            rr = rows[0][2]
            if arm == "su0_incumbent":
                edit, case = E_SU0, "su_removal"
                extra = {}
            else:
                pk = gc.parse_kernel_name(rr["solution_name"])
                edit = (f"{E_SU0};add_node(KernelSubstitution,MT0={pk.get('MT0')},"
                        f"MT1={pk.get('MT1')},DU={pk.get('DU')})")
                case = "kernel_substitution"
            sink.add(case=case, edit_id=f"v2_{arm}", edit=edit, base_edit="", dtype=dt,
                     shape=shape, M=r0["M"], N=r0["N"], K=r0["K"], selection="pinned",
                     solution=sol, meas_pct=round(d, 3), noise_pct=0.7,
                     n=f"{len(base)}+{len(rows)}", base_us=round(tb, 3),
                     coverage=f"{len(base)}+{len(rows)}", valid="yes",
                     tags=["V2", f"pick_solution={rr['solution_index_used']}",
                           "kernel_substitution_INADMISSIBLE" if case == "kernel_substitution"
                           else "within_kernel"],
                     source=refs(rel, [x[0] for x in base + rows]),
                     note="notes/graph-edit-procedure.md V2; notes/su0-retune.md Task 3", **kc)


CCP_CELLS = {   # origin/pt/codex-col-parity notes/codex-col-parity.md:45-50,113-124 (read-only)
    "bb512": ("bf8", "llama3-8b-kv", 1024, 512, 4096, "1514", (64, 64, 128), 16, 1, 1),
    "fb512": ("fp8", "llama3-8b-kv", 1024, 512, 4096, "7886", (64, 64, 128), 16, 1, 1),
    "ff512": ("fp8", "llama3-8b-kv", 1024, 512, 4096, "9468", (64, 64, 128), 16, 1, 1),
    "kv2048": ("f16", "llama3-8b-kv", 1024, 2048, 4096, "10132", (128, 128, 32), 32, 2, 1),
    "kv8192": ("f16", "llama3-8b-kv", 1024, 8192, 4096, "10132", (128, 128, 32), 32, 2, 1),
    "q512": ("f16", "llama3-8b-q", 4096, 512, 4096, "10555", (128, 256, 32), 32, 2, 1),
    "gate512": ("f16", "llama3-8b-gateup", 14336, 512, 4096, "10555", (128, 256, 32), 32, 2, 1),
    "bigq512": ("f16", "llama3-70b-q", 8192, 512, 8192, "10555", (128, 256, 32), 32, 2, 1),
    "biggate512": ("f16", "llama3-70b-gateup", 28672, 512, 8192, "10555", (128, 256, 32), 32, 2,
                   1),
    "gate128": ("f16", "llama3-8b-gateup", 14336, 128, 4096, "10475", (64, 128, 64), 32, 1, 0),
}


def src_codex_col_parity(sink, kt):
    """Running session pt/codex-col-parity, read-only: its fresh C/A (column mode vs stagger on)
    and R/C (K-ring on top of column mode) table, copied from the note (paired block medians)."""
    path = "polymorphic-tensile/notes/codex-col-parity.md"
    try:
        rev = subprocess.run(["git", "rev-parse", "--short=11", "origin/pt/codex-col-parity"],
                             capture_output=True, text=True, cwd=PT, check=True).stdout.strip()
        txt = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, text=True,
                             cwd=PT, check=True).stdout
    except Exception:
        return
    lines = txt.splitlines()
    for ln, line in enumerate(lines, 1):
        m = re.match(r"\|(\w+)\|([\d.]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|$",
                     line.strip())
        if not m or m.group(1) not in CCP_CELLS:
            continue
        cell = m.group(1)
        dt, shape, M, N, K, pin, mt, su, sh, mp = CCP_CELLS[cell]
        def num(x):
            x = x.replace("\u2212", "-").replace("+", "").strip()
            return float(re.findall(r"-?[\d.]+", x)[0])
        a_us = float(m.group(2))
        null_abs = num(m.group(3).split(";")[1])
        ca = num(m.group(4))
        rc = num(m.group(5).split("\u2192")[1])
        ra = num(m.group(6).split("\u2192")[1].split("[")[0])
        rc_pred = num(m.group(5).split("\u2192")[0])
        ra_pred = num(m.group(6).split("\u2192")[0])
        kc = {"MT0": mt[0], "MT1": mt[1], "DU": mt[2], "SU": su, "shift": sh, "mapping": mp}
        src = f"origin/pt/codex-col-parity@{rev}:{path}:{ln}"
        base = dict(dtype=dt, shape=shape, M=M, N=N, K=K, selection="pinned", solution=pin,
                    noise_pct=null_abs, n="24 blocks" if cell != "gate128" else "40 blocks",
                    base_us=a_us, coverage="running session (paired block medians)", valid="yes",
                    source=src, note="origin/pt/codex-col-parity notes/codex-col-parity.md "
                                     "(read-only; copied values)", **kc)
        sink.add(case="column_mode", edit_id="ccp_CA", edit=E_USO2, base_edit="", meas_pct=ca,
                 tags=["running_session=pt/codex-col-parity", f"cell={cell}"] +
                 (["null_edit"] if mp == 0 else []), **base)
        sink.add(case="codegen_kring", edit_id="ccp_RC", edit="add_node(KRing)", base_edit=E_USO2,
                 meas_pct=rc, tags=["running_session=pt/codex-col-parity", f"cell={cell}",
                                    f"frozen_pred={rc_pred}"], **base)
        sink.add(case="codegen_kring", edit_id="ccp_RA", edit=f"{E_USO2};add_node(KRing)",
                 base_edit="", meas_pct=ra, tags=["running_session=pt/codex-col-parity",
                                                  f"cell={cell}", f"frozen_pred={ra_pred}"],
                 **base)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--kernels", default=os.path.join(gc.GRAPH_DIR, "kernels_gfx1201.csv"))
    ap.add_argument("--candidates", default=os.path.expanduser(
        "~/pt-data/su0-retune/task3/candidates.csv"))
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--no-running", action="store_true",
                    help="skip read-only ingestion of running sessions' branches")
    a = ap.parse_args()
    kt = kernel_table(a.kernels, a.candidates)
    sink = Sink()
    src_uso_r2(sink, kt)
    src_uso_r2_col(sink, kt)
    src_graph_delta(sink, kt, pinned=False)
    src_graph_delta(sink, kt, pinned=True)
    src_uso_col(sink, kt)
    src_optb(sink, kt)
    src_remap_r1(sink, kt)
    src_remap_blocks(sink, kt, "data/codex_remap_r2_gfx1201.csv", ("off", "panel", "pitch"), "r2",
                     "notes/codex-remap-r2.md (pitch/panel round; block-median reduction)")
    src_remap_blocks(sink, kt, "data/codex_remap_strip_gfx1201.csv", ("off", "panel", "strip"),
                     "strip", "notes/codex-remap-r2.md (strip round; block-median reduction)")
    src_streamk(sink)
    src_ws(sink)
    src_graph_edit_v1(sink, kt)
    src_e3(sink, kt)
    src_e2(sink, kt)
    src_fairpair(sink, kt)
    src_uso_perf(sink, kt)
    src_graph_edit_v2(sink, kt)
    if not a.no_running:
        src_codex_col_parity(sink, kt)
    enrich(sink.rows)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=OUT_COLS)
        w.writeheader()
        w.writerows(sink.rows)
    used = {r["solution"] for r in sink.rows if r["solution"]}
    if not os.path.exists(a.kernels):
        with open(a.kernels, "w", newline="") as f:
            cols = ["solution", "dtype", "MT0", "MT1", "DU", "SU", "SUM", "SUS", "GSU", "PGR", "WGM"]
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            for idx in sorted(used, key=lambda x: (len(x), x)):
                if idx in kt:
                    w.writerow({c: kt[idx].get(c, "") for c in cols})
    c = collections.Counter((r["case"], r["edit_id"]) for r in sink.rows)
    print(f"wrote {os.path.relpath(a.out, PT)}: {len(sink.rows)} rows")
    if a.summary:
        for (case, eid), n in sorted(c.items()):
            print(f"  {case:<20} {eid:<22} {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
