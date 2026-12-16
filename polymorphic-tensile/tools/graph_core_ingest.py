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
import hashlib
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
            "meas_min_pct", "noise_pct", "noise_kind", "n", "coverage", "base_us", "base_ref",
            "valid", "exclude", "tags", "cell_key", "problem_key", "dtypeB", "bpe_d", "ws_bpe",
            "occupancy", "rho", "token_band", "k_band", "rho_band", "S_base", "D_g_base", "source",
            "note", "mid_a5dd3377f7b"]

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


SOURCES = {}            # source key -> {"sha256", "bytes"}: every byte the ingest read
MANIFEST = os.path.join(gc.GRAPH_DIR, "measurements.sources.json")


def _pin(key, data):
    """Record the exact bytes of a source (codex-review-2 08:42: bind the evidence)."""
    b = data if isinstance(data, bytes) else data.encode()
    SOURCES[key] = {"sha256": hashlib.sha256(b).hexdigest(), "bytes": len(b)}
    return data


def read_text(rel):
    with open(P(rel), "rb") as f:
        return _pin(rel, f.read()).decode()


def read(rel):
    return list(csv.DictReader(read_text(rel).splitlines()))


def verify_sources(repin=False, partial=False):
    """Fail closed when a source's bytes differ from the pinned manifest (unless --repin).
    A partial run (--no-running) checks what it read and never rewrites the manifest."""
    old = {}
    if os.path.exists(MANIFEST):
        with open(MANIFEST) as f:
            old = json.load(f).get("sources", {})
    if not old and not repin:           # absent or empty manifest: never pin silently (09:27)
        raise SystemExit(f"{os.path.relpath(MANIFEST, PT)} is absent or empty: nothing to "
                         f"verify against; inspect the sources, then rerun with --repin")
    changed = sorted(k for k in SOURCES if k in old and old[k]["sha256"] != SOURCES[k]["sha256"])
    new = sorted(k for k in SOURCES if k not in old)
    gone = [] if partial else sorted(k for k in old if k not in SOURCES)
    if (changed or new or gone) and not repin:
        raise SystemExit(f"source bytes differ from {os.path.relpath(MANIFEST, PT)}: "
                         f"changed {changed}, new {new}, missing {gone}; inspect them, then "
                         f"rerun with --repin to accept")
    if partial:
        return changed, new, gone
    with open(MANIFEST, "w") as f:
        json.dump({"schema": "polymorphic-tensile/graph-v2-sources/1",
                   "rule": "sha256 of every byte graph_core_ingest.py read (working-tree files "
                           "by path, git objects as rev:path); a mismatch fails the ingest "
                           "closed unless --repin",
                   "sources": dict(sorted(SOURCES.items()))}, f, indent=1)
        f.write("\n")
    return changed, new, gone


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
    if s in ("d", "dd", "ddd"):
        return "f64", 8
    if s in ("i8ii", "i8i", "i8"):
        return "i8", 4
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
        return {r["solution"]: r for r in csv.DictReader(
            read_text(os.path.relpath(path, PT)).splitlines())}
    names = {}
    if candidates and os.path.exists(candidates):
        for r in csv.DictReader(open(candidates)):     # untracked; only names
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
        self.ids = set()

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
        dt = r["dtype"] + ("/" + r["dtypeB"] if r["dtypeB"] else "")   # typed A/B identity
        r["cell_key"] = "|".join([r["arch"], dt] + [str(r[c]) for c in ("M", "N", "K",
                                                                         "solution")])
        r["problem_key"] = "|".join([r["arch"], dt] + [str(r[c]) for c in (
            "transA", "transB", "M", "N", "K", "batch")])
        # stable id: content hash (source rows + edit + problem + pin), not insertion order
        ident = "|".join(str(r[c]) for c in ("source", "case", "edit_id", "edit", "base_edit",
                                             "arch", "dtype", "M", "N", "K", "batch",
                                             "solution", "shape"))
        mid = "m" + hashlib.sha1(ident.encode()).hexdigest()[:10]
        while mid in self.ids:
            mid = "m" + hashlib.sha1((ident + mid).encode()).hexdigest()[:10]
        self.ids.add(mid)
        r["mid"] = mid
        self.rows.append(r)
        return r


NOISE_KIND_BY_ID = [
    (("v1_su0", "v1b_su0", "e3_", "e3b_", "fairpair_", "v2_su0_"),
     "proxy threshold 0.7% (fixed; not a measured floor)"),
    (("e2_su0",), "proxy: pooled per-shape SD 4.35% (not a per-cell floor)"),
    (("uso1", "uso2_col"), "measured per-cell floor (source 'floor' column)"),
    (("uso_col_",), "measured median |null| over the reps used"),
    (("optb_",), "measured median |null| over the reps used"),
    (("uso_q4",), "measured median of the per-rep noise column"),
    (("env_",), "measured median of the per-rep noise column"),
]


def fill_noise_kind(rows):
    for r in rows:
        if r["noise_kind"]:
            continue
        for prefixes, kind in NOISE_KIND_BY_ID:
            if r["edit_id"].startswith(prefixes):
                r["noise_kind"] = kind
                break
        else:
            r["noise_kind"] = "unknown"


def col_class(base, ops):
    """identity (USO2 leaves the launch unchanged), safe_flip (the mapping changes but the column
    clause already held), axis_repair (the mapping change repairs a broken column clause)."""
    ed, _, _ = gc.apply_edit(base, [o for o in ops if o[0] == "add_node" and o[1][0] == "USO"])
    if ed.get("mapping", 0) == base.get("mapping", 0):
        return "identity"
    return "safe_flip" if gc.correctness(base)["COL_UNIFORM"] else "axis_repair"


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
                ops = gc.parse_edit(r["edit"])
                if any(o[0] == "add_node" and o[1][0] == "USO" and o[2].get("mode") == 2
                       for o in ops):
                    r["tags"] = (r["tags"] + ";" if r["tags"] else "") + \
                        "col_class=" + col_class(base, ops)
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
    if r.get("bpe_d") not in (None, ""):
        c["bpe_d"] = int(float(r["bpe_d"]))
    if r.get("dtypeB"):
        c["dtypeB"] = r["dtypeB"]
    if r.get("ws_bpe") not in (None, ""):
        c["ws_bpe"] = int(float(r["ws_bpe"]))
    if r.get("occupancy") not in (None, ""):
        c["occupancy"] = int(float(r["occupancy"]))
    if r.get("base_us") not in (None, ""):
        c["base_us"] = float(r["base_us"])
    if "GSU_inc" in c:
        c["GSU"] = c["GSU_inc"]
    return c


# ---------------------------------------------------------------------------
# Sources
# ---------------------------------------------------------------------------
def dtypes_ab(s):
    """Stratum token 'a/b->d' -> (A type, B type, bpe_d): 'f8/bf8->f32' is fp8 A with bf8 B,
    so B is not a copy of A (codex-review-2 08:40)."""
    s = (s or "").lower()
    if "/" in s and "->" in s:
        a, rest = s.split("/", 1)
        b = rest.split("->", 1)[0]
        dta, bpe_d = dtype_tok(a + "/")
        dtb, _ = dtype_tok(b + "/")
        return dta, dtb, bpe_d
    dt, bpe_d = dtype_tok(s)
    return dt, dt, bpe_d


def src_uso_r2(sink, kt):
    rel, prel = "data/uso_r2_cells_gfx1201.csv", "data/uso_r2_predictions_gfx1201.csv"
    preds = {(r["stratum"], r["shape"], r["tokens"]): r for r in read(prel)}
    for i, r in enumerate(read(rel)):
        p = preds[(r["stratum"], r["shape"], r["tokens"])]
        dt, dtb, bpe_d = dtypes_ab(r["stratum"])
        mt0, mt1, du = gc.parse_mt(p["mt"])
        sink.add(case="su_removal", edit_id="uso1", edit=E_USO1, base_edit="", dtype=dt,
                 dtypeB=dtb if dtb != dt else "",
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
        dt, dtb, _ = dtypes_ab(r["stratum"])
        mt0, mt1, du = gc.parse_mt(p["mt"])
        common = dict(dtype=dt, dtypeB=dtb if dtb != dt else "", shape=r["shape"],
                      M=r["N_out"], N=r["tokens"], K=r["K"],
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
        proxy = {}
        for key, r in _args_table(f"{RES}/uso_col_args_heur_gfx1201.csv").items():
            if key[3] == "base":
                proxy.setdefault((key[0], key[1]), r)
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
            geo_tag = []
            if a:
                p = gc.parse_kernel_name(a["kernel"])
                kc = {"MT0": p["MT0"], "MT1": p["MT1"], "DU": p["DU"], "PGR": p.get("PGR", ""),
                      "WGM": p.get("WGM", ""), "SU": int(a["StaggerU"]),
                      "shift": int(a["strideShift"]), "mapping": int(a["StaggerUMapping"])}
            elif (shape, tok) in proxy:
                # geometry proxy: the heuristic pick recorded by the uso-col run for the same
                # (shape, tokens); the graph-delta run did not log its own base arguments
                a = proxy[(shape, tok)]
                mt0, mt1, du = gc.parse_mt(a["kernel_mt"])
                kc = {"MT0": mt0, "MT1": mt1, "DU": du, "SU": int(a["StaggerU"]),
                      "shift": int(a["strideShift"]), "mapping": int(a["StaggerUMapping"])}
                geo_tag = ["geometry_proxy=uso_col_args_heur_gfx1201.csv"]
            else:
                kc, geo_tag = {}, ["unpriced: no recorded kernel geometry"]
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
                     tags=(["null_edit"] if null_edit else []) + ["env_override"] +
                     (geo_tag if not pinned else []),
                     exclude=("unpriced: no recorded kernel geometry"
                              if not pinned and not kc else ""),
                     noise_kind="measured |nA-nB|/base (null pair)", base_ref="incumbent",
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
                every = [fnum(r[f"{arm}_mean_pct"]) for _, r in grp]
                # SLOT/STRICT sensitivity: the value over every slot rep next to the strict one
                tags = ["strict" if strict else "nonstrict (0 strict reps: slot reps used)",
                        f"strict_reps={len(strict)}", f"all_reps_pct={round(med(every), 3)}"] + \
                    ([extra] if extra else [])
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
    """codex-remap round 1.  The 6-slot rounds (on/off/panel, 96 launches per arm) are the
    primary sample; the 4-slot confirmation repeats (on/panel only, no clamp arm, 384
    launches) are a separate sample and are NOT pooled with the primary."""
    rel = "data/codex_remap_gfx1201.csv"
    rows = read(rel)
    by = collections.defaultdict(list)
    for i, r in enumerate(rows):
        by[r["case"]].append((i, r))
    for case, grp in by.items():
        shape, tok, sol, kc = _remap_kc(kt, case)
        K, nout = LLM[shape]
        for sample, keep in (("primary", lambda o: "off" in o),
                             ("confirm", lambda o: "off" not in o)):
            sub = [(i, r) for i, r in grp if keep(r["order"].split("/"))]
            if not sub:
                continue
            ratios = collections.defaultdict(list)
            nulls = []
            for i, r in sub:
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
                                    enumerate(r["order"].split("/")) if a == "on"])
                           for _, r in sub])
            for arm in ("off", "panel"):
                if not ratios[arm]:
                    continue
                edit, ecase = REMAP_EDITS[arm]
                sfx = "" if sample == "primary" else "c"
                sink.add(case=ecase, edit_id=f"remap_r1{sfx}_{arm}", edit=edit, base_edit="",
                         dtype="f16", shape=shape, M=nout, N=tok, K=K, selection="pinned",
                         solution=sol, meas_pct=round(med(ratios[arm]), 3),
                         noise_pct=round(med(nulls), 3) if nulls else "",
                         noise_kind="measured on/on slot spread (median)" if nulls else "absent",
                         n=len(ratios[arm]), base_us=base_us, base_ref="stagger on",
                         coverage=f"{len(ratios[arm])} {sample} repeats",
                         valid="yes", tags=["remap_round=r1", f"sample={sample}", "prepacked"],
                         source=refs(rel, [i for i, _ in sub]),
                         note="notes/codex-remap.md (timing); reduced here: median over repeats "
                              "of the per-repeat mean-of-two-slots ratio", **kc)


def src_remap_costs(sink, kt):
    """Per-call conversion (pack A on every call) measured against stagger on:
    notes/codex-remap-r2.md 'Strip conversion costs' (+A/on, cost-window null intervals)."""
    path = "notes/codex-remap-r2.md"
    lines = read_text(path).splitlines()
    nulls = {}
    for ln, line in enumerate(lines, 1):
        if line.startswith("Cost-window null intervals"):
            iv = re.findall(r"\[([\-\u2212\d.]+),\+?([\-\u2212\d.]+)\]",
                            line + " " + lines[ln])
            for c, (lo, hi) in zip(("q128", "down128", "gate128", "gate512"), iv):
                nulls[c] = max(abs(float(lo.replace("\u2212", "-"))),
                               abs(float(hi.replace("\u2212", "-"))))
    for ln, line in enumerate(lines, 1):
        m = re.match(r"\|(q128|down128|gate128|gate512)\|[^|]+\|[^|]+\|[^|]+\|"
                     r"([\d.]+) \u00b1[\d.]+\|\+([\d.]+) \[", line)
        if not m:
            continue
        case = m.group(1)
        shape, tok, sol, kc = _remap_kc(kt, case)
        K, nout = LLM[shape]
        sink.add(case="layout_remap", edit_id="remap_strip_percall",
                 edit="add_node(USO,mode=1);add_node(StripA);set(prepacked=0)", base_edit="",
                 dtype="f16", shape=shape, M=nout, N=tok, K=K, selection="pinned", solution=sol,
                 meas_pct=float(m.group(3)), noise_pct=nulls.get(case, ""),
                 noise_kind="cost-window null interval bound", n="12 cost blocks",
                 base_us="", base_ref="stagger on (absolute not used)",
                 coverage="12 cost blocks, six rotations", valid="yes",
                 tags=["remap_round=strip-costs", "per_call_pack(A)"],
                 source=f"{path}:{ln}", note="+A measures pack and strip GEMM per iteration; "
                 "per-call conversion lost to both controls in all 48 blocks", **kc)


def src_remap_combined(sink, kt):
    """notes/codex-remap-r2.md:355-363: pitch with per-call B (+B) and A+B (+AB) conversion AND
    GEMM in one stream vs stagger on.  Five of seven rotations and no separate A/A: the primary
    parity intervals do not apply, so the eight rows are LEDGERED, never scored."""
    path = "notes/codex-remap-r2.md"
    for ln, line in enumerate(read_text(path).splitlines(), 1):
        m = re.match(r"\|(q128|down128|gate128|gate512)\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|[^|]+\|"
                     r"[^|]+\|([+\-\u2212][\d.]+) / ([+\-\u2212][\d.]+)\|$", line.strip())
        if not m:
            continue
        case = m.group(1)
        shape, tok, sol, kc = _remap_kc(kt, case)
        K, nout = LLM[shape]
        for arm, val, extra in (("B", m.group(2), ""), ("AB", m.group(3), ";set(prepacked=0)")):
            sink.add(case="layout_remap", edit_id=f"remap_pitch_percall{arm}",
                     edit=f"add_node(USO,mode=1);add_node(PanelPitchA);add_node(PanelPitchB)"
                          f"{extra}", base_edit="", dtype="f16", shape=shape, M=nout, N=tok,
                     K=K, selection="pinned", solution=sol,
                     meas_pct=float(val.replace("\u2212", "-")), noise_pct="",
                     noise_kind="none (no A/A for the combined path)", n="5 of 7 rotations",
                     base_us="", base_ref="stagger on", coverage="5 of 7 rotations, no A/A",
                     valid="unvalidated",
                     exclude="combined per-call conversion + GEMM path without A/A "
                             "(notes/codex-remap-r2.md:355-356); per-call B conversion is not "
                             "modeled: ledgered, unscored",
                     tags=["remap_round=pitch-costs", f"per_call_pack({arm})"],
                     source=f"{path}:{ln}", note="+B/+AB paired median vs on", **kc)


REMAP_INDEX = {"q128": "739", "down128": "739", "gate128": "601", "gate512": "784"}
# scoped library index per case (notes/codex-remap-r2.md:89-92, "full -> scoped")


def remap_gate_faults(rel, rows, arms):
    """Bind each remap round to its CPU gate sidecar (codex-review-2 09:27).  The sidecar is
    pinned like every other source; each bench row's `gate` must equal the first 20 hex digits
    of sha256(json.dumps(record, sort_keys=True)) of its case's record; the `on` arm must run
    the scoped index of REMAP_INDEX; every scored arm must exist, run USO (uso=1) on the SAME
    kernel (uid and index of `on`) and pass bitwise (all four mismatch counts zero).  Returns
    {(case, arm or None): [faults]}; a faulted row is ingested invalid, never scored."""
    grel = rel[:-4] + "_gates.json"
    gates = json.loads(read_text(grel))
    faults = collections.defaultdict(list)
    cited = collections.defaultdict(set)
    for r in rows:
        if r["stage"] == "bench":
            cited[r["case"]].add(r.get("gate", ""))
    for case in sorted(cited):
        g = gates.get(case)
        if not isinstance(g, dict) or not isinstance(g.get("arms"), dict):
            faults[(case, None)].append(f"{grel}: no gate record for {case}")
            continue
        h = hashlib.sha256(json.dumps(g, sort_keys=True).encode()).hexdigest()[:20]
        if cited[case] != {h}:
            faults[(case, None)].append(f"bench rows cite gate {sorted(cited[case])}, the "
                                        f"{grel} record hashes to {h}")
        on = (g["arms"].get("on") or {}).get("config", {})
        if on.get("solution") != REMAP_INDEX.get(case):
            faults[(case, None)].append(f"on arm index {on.get('solution')} != scoped "
                                        f"{REMAP_INDEX.get(case)}")
        for arm in arms:
            a = g["arms"].get(arm)
            if not isinstance(a, dict):
                faults[(case, arm)].append(f"no gate for arm {arm}")
                continue
            c = a.get("config", {})
            if str(c.get("uso")) != "1":
                faults[(case, arm)].append(f"uso={c.get('uso')} (USO arm needs 1)")
            if (c.get("uid"), c.get("solution")) != (on.get("uid"), on.get("solution")):
                faults[(case, arm)].append(f"kernel {c.get('uid')}/{c.get('solution')} != on "
                                           f"{on.get('uid')}/{on.get('solution')}")
            mm = a.get("mismatches") or {}
            if set(mm) != {"integer", "row", "col", "general"} or \
                    any(any(v) for v in mm.values()):
                faults[(case, arm)].append(f"not a bitwise pass: mismatches {mm}")
    return faults


def src_remap_blocks(sink, kt, rel, arms, round_tag, note):
    """codex-remap r2/strip: median over blocks of 100*(test/ref-1), arm value per block =
    mean of its two slot medians, slot median = median of the seven sub-means
    (notes/codex-remap-r2.md lines 125-136)."""
    rows = read(rel)
    gate_faults = remap_gate_faults(rel, rows, arms)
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
            gf = gate_faults.get((case, None), []) + gate_faults.get((case, arm), [])
            sink.add(case=ecase, edit_id=f"remap_{round_tag}_{arm}", edit=edit, base_edit="",
                     dtype="f16", shape=shape, M=nout, N=tok, K=K, selection="pinned",
                     solution=sol, meas_pct=round(med(d), 3),
                     noise_pct=round(med([abs(x) for x in nulls]), 3),
                     noise_kind="median |null/on| over blocks", n=len(d), base_us=base_us,
                     base_ref="stagger on", coverage=f"{len(d)} blocks",
                     valid="no" if gf else "yes",
                     exclude=("CPU gate not bound: " + "; ".join(gf)) if gf else "",
                     tags=[f"remap_round={round_tag}", "prepacked",
                           f"null_median={med(nulls):+.3f}"] +
                     (["null_failed: no parity credit (notes/codex-remap-r2.md:14,628)"]
                      if round_tag == "strip" and case == "q128" else []) +
                     (["null_failed: no parity credit (null/on [-1.37,+0.49], "
                       "notes/codex-remap-r2.md:307)"]
                      if round_tag == "r2" and case == "q128" else []),
                     source=refs(rel, idx[case]), note=note, **kc)


# TensileLite DataType enum (rocisa/rocisa/include/enum.hpp:36-65) -> (graph dtype, bytes)
DT_ENUM = {0: ("f32", 4), 1: ("f64", 8), 2: ("c64", 8), 3: ("c128", 16), 4: ("f16", 2),
           5: ("i8x4", 4), 6: ("i32", 4), 7: ("bf16", 2), 8: ("i8", 1), 9: ("i64", 8),
           10: ("xf32", 4), 11: ("fp8", 1), 12: ("bf8", 1), 13: ("fp8", 1), 14: ("bf8", 1),
           15: ("fp8", 1), 16: ("bf8", 1), 17: ("fp8", 1), 18: ("bf8", 1)}


def _dt(code):
    try:
        return DT_ENUM[int(code)]
    except (ValueError, KeyError, TypeError):
        return None


DTYPE_MIXED = {13: (11, 12), 14: (12, 11), 17: (15, 16), 18: (16, 15)}   # code -> (A, B)


def _dt_abd(f):
    """(A, B, D) types of a frozen-plan row as feature_enable_p2.py:1703-1715 resolves them:
    blank A/B fall back to pt_DataType and a mixed 8-bit code names BOTH inputs (13 = fp8 A
    with bf8 B), so B is not a copy of A."""
    def code(x):
        try:
            return int(x)
        except (TypeError, ValueError):
            return None
    dt = code(f.get("pt_DataType"))
    ca = code(f.get("pt_DataTypeA"))
    cb = code(f.get("pt_DataTypeB"))
    ca = dt if ca is None else ca
    cb = dt if cb is None else cb
    if ca in DTYPE_MIXED:
        ca, cb = DTYPE_MIXED[ca]
    da, db = _dt(ca), _dt(cb)
    dd = _dt(f.get("pt_DestDataType")) or da
    return da, db or da, dd


P2_ARMS = ("sk3", "sk5_ws")


def p2_semantic_faults(r):
    """Cheap semantic checks of a P2 measured row (codex-review-2 08:42 controls): the edit
    launched, a known arm, both kernels named, finite positive timings and a finite delta."""
    bad = []
    if str(r.get("edit_launched_ok", "")).strip() not in ("1", "True", "true"):
        bad.append("edit_launched_ok!=1")
    if r.get("arm") not in P2_ARMS:
        bad.append(f"unknown arm {r.get('arm')!r}")
    if not r.get("inc_kernel") or not r.get("edit_kernel"):
        bad.append("kernel missing")
    for f in ("inc_mean_us", "edit_mean_us", "meas_delta_mean"):
        v = fnum(r.get(f))
        if v is None or not math.isfinite(v) or (f.endswith("_us") and v <= 0):
            bad.append(f"{f} not finite/positive")
    return bad


def src_streamk(sink):
    """feature-enable phase 2, joined to the frozen tables by (arch, cell) with identity checks:
    dtypes from pt_DataTypeA/B/Dest (not the kernel name), ws_bpe, occupancy, planned grid."""
    for arch in ("gfx942", "gfx950"):
        rel = f"data/feature_enable_p2_measured_{arch}.csv"
        frel = f"data/feature_enable_p2_frozen_{arch}.csv"
        frozen = {r["cell"]: (i, r) for i, r in enumerate(read(frel))}
        for i, r in enumerate(read(rel)):
            if not r.get("arm") or r.get("meas_delta_mean") in ("", None):
                continue
            p = gc.parse_kernel_name(r["inc_kernel"])
            if "MT0" not in p:
                continue
            fi, f = frozen[r["cell"]]
            mism = [k for k in ("M", "N", "B", "K", "file", "solution") if f[k] != r[k]]
            if mism:
                raise ValueError(f"{rel}:{i + 2} does not match {frel}:{fi + 2} on {mism}")
            da, db, dd = _dt_abd(f)
            ta = "N" if "_Ailk_" in r["inc_kernel"] else "T"
            tb = "T" if "_Bjlk_" in r["inc_kernel"] else "N"
            valid = "yes" if r["edit_valid"] == "pass" and r["inc_valid"] == "pass" else \
                ("FAIL" if "FAIL" in (r["edit_valid"], r["inc_valid"]) else "unvalidated")
            bad = p2_semantic_faults(r)
            if bad and valid == "yes":
                valid = "no"
            tags = ["stratum=" + r["stratum"].split(":")[0], f"tiles={r['tiles']}",
                    f"iters={r['iters']}", f"planned_grid={f['sk_grid']}",
                    f"final_grid={r['edit_final']}", f"gsu_eff={r['gsu_eff']}",
                    f"dtypes={da[0]}/{db[0]}/{dd[0]}"]
            exclude = ""
            if r["edit_final"] and r["edit_final"] != f["sk_grid"]:
                tags.append("dispatch_mismatch")
                exclude = (f"intent only: planned grid {f['sk_grid']} but the host ran "
                           f"{r['edit_final']} (notes/feature-enable.md 11.4)")
            if r["arm"] == "sk5_ws":
                tags.append("requested=Hybrid+WorkQueueStealing;ran=StaticGrid")
            if bad:
                tags.append("semantic_faults=" + ",".join(bad))
                exclude = exclude or "semantic check failed: " + ", ".join(bad)
            occ = int(f["occupancy"]) if f["occupancy"].lstrip("-").isdigit() and \
                int(f["occupancy"]) > 0 else ""
            sink.add(case="streamk", edit_id=f"sk_{r['arm']}",
                     edit="add_node(StreamK)",                 # what ran: StaticGrid for both arms
                     base_edit="", arch=arch, dtype=da[0], dtypeB=db[0] if db != da else "",
                     bpe_d=dd[1], ws_bpe=f["ws_bpe"], occupancy=occ, transA=ta, transB=tb,
                     shape=f"{arch}-cell{r['cell']}", M=r["M"], N=r["N"], K=r["K"],
                     batch=r["B"] or 1, selection="pinned", solution=r["solution"],
                     MT0=p["MT0"], MT1=p["MT1"], DU=p["DU"], GSU_inc=r["gsu_eff"],
                     meas_pct=round(100 * float(r["meas_delta_mean"]), 3),
                     meas_min_pct=round(100 * float(r["meas_delta_mincall"]), 3)
                     if r["meas_delta_mincall"] else "",
                     noise_pct=round(100 * float(r["floor_used"]), 3) if r["floor_used"] else "",
                     noise_kind="measured A/A floor (max of 1% and the A/A spread)",
                     n=r.get("n_edit", ""), base_us=r["inc_mean_us"], base_ref="incumbent",
                     coverage=r["blocks"], valid=valid, exclude=exclude, tags=tags,
                     source=ref(rel, i) + "; " + ref(frel, fi),
                     note=f"notes/feature-enable.md section 11; frozen prediction "
                          f"{float(r['predicted_delta']) * 100:+.1f}% (pre-registered)")


def src_streamk_p3(sink):
    """feature-enable phase 3 (merged at 8f4c2e40182): sk3 / sk4 (dynamic work queue) / sk4_ws and
    S/Q per cell, joined to the frozen plan table with identity checks.  HELD-OUT ONLY
    (orchestrator 07:53): every row carries an exclude reason, so no calibration ever reads it;
    the graph's frozen predictions are scored in graph/eval/p3_heldout.json."""
    hold = ("held-out only (orchestrator 2026-12-16 07:53): never calibrate; scored against "
            "graph/edits/graph-core-p3-frozen.json in graph/eval/p3_heldout.json")
    for arch in ("gfx942", "gfx950"):
        rel = f"data/feature_enable_p3_measured_{arch}.csv"
        frel = f"data/feature_enable_p3_frozen_{arch}.csv"
        if not os.path.exists(P(rel)):
            continue
        frozen = {r["cell"]: (i, r) for i, r in enumerate(read(frel))}
        mrows = read(rel)
        q_row = {r["cell"]: (i, r) for i, r in enumerate(mrows) if r.get("arm") == "sk4"}
        for i, r in enumerate(mrows):
            if not r.get("arm") or r.get("meas_delta_mean") in ("", None):
                continue
            fi, f = frozen[r["cell"]]
            mism = [k for k in ("M", "N", "B", "K", "file", "solution") if f[k] != r[k]]
            if mism:
                raise ValueError(f"{rel}:{i + 2} does not match {frel}:{fi + 2} on {mism}")
            pk = gc.parse_kernel_name(r["inc_kernel"])
            da, db, dd = _dt_abd(f)
            T = int(f["tiles"])
            if r["arm"] == "sk3":
                edit = "add_node(StreamK)"
            else:
                items = int(f["sk4_dyn_items"] if r["arm"] == "sk4" else f["sk4_ws_dyn_items"])
                edit = (f"add_node(StreamK,WA=queue,grid={r['edit_final']},"
                        f"parts={max(1, items // T)})")
                if r["arm"] == "sk4_ws":
                    edit += ";add_node(WorkQueueStealing)"
            valid = "yes" if r["edit_valid"] == "pass" and r["inc_valid"] == "pass" else \
                ("FAIL" if "FAIL" in (r["edit_valid"], r["inc_valid"]) else "unvalidated")
            occ = int(f["occupancy"]) if f["occupancy"].lstrip("-").isdigit() and \
                int(f["occupancy"]) > 0 else ""
            common = dict(arch=arch, dtype=da[0], dtypeB=db[0] if db != da else "",
                          bpe_d=dd[1], ws_bpe=f["ws_bpe"], occupancy=occ,
                          transA="T" if f["pt_TransposeA"] == "True" else "N",
                          transB="T" if f["pt_TransposeB"] == "True" else "N",
                          shape=f"{arch}-cell{r['cell']}", M=r["M"], N=r["N"], K=r["K"],
                          batch=r["B"] or 1, selection="pinned", solution=r["solution"],
                          MT0=pk.get("MT0"), MT1=pk.get("MT1"), DU=pk.get("DU"),
                          GSU_inc=r["gsu_eff"], valid=valid, exclude=hold,
                          base_us=r["inc_mean_us"], coverage=r["blocks"],
                          source=ref(rel, i) + "; " + ref(frel, fi))
            planned = {"sk3": f["sk_grid"], "sk4": f["sk4_dyn_grid"],
                       "sk4_ws": f["sk4_ws_dyn_grid"]}[r["arm"]]
            tags = ["phase=P3", f"arm={r['arm']}", f"verdict={r['verdict']}",
                    f"planned_grid={planned}", f"final_grid={r['edit_final']}",
                    f"guard_floor_pct={round(100 * float(r['guard_floor']), 3)}"
                    if r.get("guard_floor") else "guard_floor_pct="]
            if str(planned) != str(r["edit_final"]):
                tags.append("intent_miss: launched grid differs from the plan")
            sink.add(case="streamk", edit_id=f"p3_{r['arm']}", edit=edit, base_edit="",
                     meas_pct=round(100 * float(r["meas_delta_mean"]), 3),
                     meas_min_pct=round(100 * float(r["meas_delta_mincall"]), 3)
                     if r.get("meas_delta_mincall") else "",
                     noise_pct=round(100 * float(r["floor_used"]), 3),
                     noise_kind="measured A/A floor (max of 1% and the A/A spread)",
                     n=r.get("n_edit", ""), base_ref="incumbent", tags=tags,
                     note="notes/feature-enable.md section 12 (phase 3); noise = floor_used, "
                          "the verdict floor; guard_floor tagged separately", **common)
            if r["arm"] == "sk4_ws" and r.get("ws_vs_q_mean"):
                qi, q = q_row.get(r["cell"], (None, None))
                q_ok = (q is not None and q["edit_final"] == r["edit_final"]
                        and q["edit_valid"] == "pass")
                q_items = int(f["sk4_dyn_items"])
                sq = dict(common, base_us=q["edit_mean_us"] if q_ok else "",
                          source=f"{ref(rel, qi) if q is not None else 'Q row missing'} (Q); "
                                 f"{ref(rel, i)} (S); {ref(frel, fi)}")
                sink.add(case="work_stealing", edit_id="p3_SQ",
                         edit="add_node(WorkQueueStealing)",
                         base_edit=(f"add_node(StreamK,WA=queue,grid={r['edit_final']},"
                                    f"parts={max(1, q_items // T)})"),
                         meas_pct=round(100 * float(r["ws_vs_q_mean"]), 3),
                         meas_min_pct=round(100 * float(r["ws_vs_q_mincall"]), 3)
                         if r.get("ws_vs_q_mincall") else "",
                         noise_pct=round(100 * float(r["ws_vs_q_floor"]), 3),
                         noise_kind="measured S/Q floor", n=r.get("n_edit", ""),
                         base_ref="queue arm Q (sk4, same grid) -- ledger only",
                         tags=tags + [f"sq_verdict={r['ws_vs_q_verdict']}",
                                      f"anchor_A_us={r['inc_mean_us']}"] +
                         ([] if q_ok else ["Q_unmatched: no valid sk4 row at this grid"]),
                         note="notes/feature-enable.md section 12 (S/Q); base_us = measured Q "
                              "(ledger); a forecast composes S/Q from A, never from observed Q",
                         **{k: v for k, v in sq.items()})


WS_TYPES = {"f8_fnuz_r": "fp8", "bf8_fnuz_r": "bf8", "f8_r": "fp8", "bf8_r": "bf8",
            "f16_r": "f16", "bf16_r": "bf16", "f32_r": "f32"}


def src_ws(sink):
    """codex-ws pairs Q/A, S/A, S/Q on gfx942.  A = data-parallel incumbent (TPSN), Q = Stream-K
    dynamic work queue (TPSSK, WADWQ), S = Q + stealing.  The REALIZED queue geometry (workers G,
    parts s, generated occupancy) is carried in the edit from data/codex_ws_plan.json, so cell 3
    is priced at G = 912 (occupancy 3), not at the 1240-tile DP grid."""
    rel = "data/codex_ws_measured.csv"
    prel = "data/codex_ws_plan.json"
    plan = json.loads(read_text(prel))
    a_time = {r["cell"]: r["base_us"] for r in read(rel) if r["pair"] == "QA"}
    for i, r in enumerate(read(rel)):
        cell = plan[r["cell"]]
        args, arms = cell["args"], cell["arms"]            # JSON lists/dicts (no eval)
        av = dict(zip(args[0::2], args[1::2]))
        M, N, K = av.get("-m"), av.get("-n"), av.get("-k")
        da = WS_TYPES[av["--a_type"]]
        db = WS_TYPES[av["--b_type"]]
        dd = WS_TYPES[av["--d_type"]]
        kname = arms["A"]["kernel"]
        p = gc.parse_kernel_name(kname)
        ta = "N" if "_Ailk_" in kname else "T"
        tb = "T" if "_Bjlk_" in kname else "N"
        q = arms["Q"]
        queue = f"add_node(StreamK,WA=queue,grid={q['grid']},parts={q.get('parts', 1)})"
        pair = r["pair"]
        if pair == "QA":
            edit, base = queue, ""
        elif pair == "SA":
            edit, base = queue + ";add_node(WorkQueueStealing)", ""
        else:                                              # S/Q: stealing on top of the queue
            edit, base = "add_node(WorkQueueStealing)", queue
        tags = [f"result={r['result']}", f"grid_A={arms['A'].get('grid')}",
                f"grid_Q={q.get('grid')}", f"parts_Q={q.get('parts')}",
                f"occupancy_AQS={arms['A'].get('occupancy')}/{q.get('occupancy')}/"
                f"{arms['S'].get('occupancy')}", f"dtypes={da}/{db}/{dd}"]
        if r["cell"] == "3" and pair != "SQ":
            # pre-registered with G = min(U, 304) at occupancy 1 (notes/codex-ws.md:72-74);
            # the generated kernels have occupancy 3 and ran G = 912 (notes/codex-ws.md:159-160,
            # :254-255): the measurement is valid, the frozen forecast is intent only.
            tags.append("frozen_forecast_intent_only: planned G=304 at occupancy 1, ran G=912")
        else:
            tags.append(f"frozen_pred={r['predicted_pct']}")
        if pair == "SQ":
            tags.append(f"anchor_A_us={a_time.get(r['cell'], '')}")
        sink.add(case="work_stealing" if pair != "QA" else "streamk", edit_id=f"ws_{pair}",
                 edit=edit, base_edit=base, arch="gfx942", dtype=da,
                 dtypeB=db if db != da else "", bpe_d=gc.BPE[dd], transA=ta, transB=tb,
                 shape=f"gfx942-ws-cell{r['cell']}", M=M, N=N, K=K, selection="pinned",
                 solution=f"ws-cell{r['cell']}", MT0=p.get("MT0"), MT1=p.get("MT1"),
                 DU=p.get("DU"), GSU_inc=1, occupancy=arms["A"].get("occupancy") or "",
                 meas_pct=r["mean_pct"], meas_min_pct=r["min_pct"],
                 noise_pct=r["floor_pct"], noise_kind="measured floor (null and paired SD)",
                 n="6 blocks x 12 calls", base_us=r["base_us"],
                 base_ref="queue arm Q" if pair == "SQ" else "incumbent A (data-parallel)",
                 coverage="6 balanced blocks", valid="yes", exclude="", tags=tags,
                 source=ref(rel, i) + f"; {prel}#{r['cell']}",
                 note="notes/codex-ws.md (pairs Q/A, S/A, S/Q); same four triads as the "
                      "Stream-K Q/A rows: hold Stream-K and WS out jointly")


def coverage_label(na, nb, design):
    """Repeats that survived the cv filter against the campaign's design count per arm
    (V1/V1b: 4; fairpair: 3 repeats, notes/su0-retune.md:474; codex-review-2 08:57)."""
    return f"{na}+{nb} of {design}+{design}" + (" intact" if min(na, nb) >= design
                                                else " incomplete")


def singleton_exclude(na, nb):
    """An arm left with one repeat has no replicate: kept in the ledger, not fitted or scored."""
    return ("singleton arm after the cv>20% filter (no replicate)"
            if min(na, nb) <= 1 else "")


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
            cov = coverage_label(na, nb, 4)
            tags = [tag, "pinned_N_sweep" if tag == "V1" else "pinned_K_sweep"]
            if (dm > 0) != (dn > 0):
                tags.append("sign_conflict(mean,min)")
            if r0["M"] == "4096" and r0["K"] == "14336" and r0["N"] == "2048":
                tags.append("dup_cell_V1_V1b(K14336,N2048): same fold")
            sink.add(case="su_removal", edit_id=f"{tag.lower()}_su0", edit=E_SU0, base_edit="",
                     dtype=dt, shape=grp, M=r0["M"], N=r0["N"], K=r0["K"], selection="pinned",
                     solution=sol, meas_pct=round(dm, 3), meas_min_pct=round(dn, 3),
                     noise_pct=0.7, n=f"{na}+{nb}", base_us=round(med([x[1] for x in a]), 3),
                     coverage=cov, valid="yes", tags=tags, exclude=singleton_exclude(na, nb),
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
                 selection="heuristic", solution="", MT0=mt0, MT1=mt1, DU=du, bpe_d=bpe_d,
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
                     coverage=coverage_label(na, nb, 3), exclude=singleton_exclude(na, nb),
                     valid="yes", tags=tags, source=refs(rel, [x[0] for x in a + b]),
                     note="notes/su0-retune.md Task 4(b) (same solution index both arms)", **kc)


def src_uso_perf(sink, kt):
    rel = f"{RES}/uso_perf_cells.csv"
    summ = {}
    for r in read("bench/gfx1201/solution_summary_gfx1201.csv"):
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
            same_kernel = rr.get("solution_name") == r0.get("solution_name")
            if arm == "su0_incumbent" or same_kernel:
                edit, case = E_SU0, "su_removal"   # same kernel name: env disables SU only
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
                           else ("pick_is_incumbent" if arm != "su0_incumbent"
                                 else "within_kernel")],
                     source=refs(rel, [x[0] for x in base + rows]),
                     note="notes/graph-edit-procedure.md V2; notes/su0-retune.md Task 3", **kc)


CCP_REV = "c6ed3a616b3"     # origin/pt/codex-col-parity tip read 2026-12-16 07:39 (read-only)
UCP_REV = "dd1c03e7ec3"     # origin/pt/uso-col-parity, Phase DONE (read-only)


def _git_show(rev, path):
    out = subprocess.run(["git", "show", f"{rev}:{path}"], capture_output=True, cwd=PT,
                         check=True).stdout
    return _pin(f"{rev}:{path}", out).decode()


def decode_word(w):
    """internalArg0 launch word -> (StaggerU, stride shift, mapping): the stagger field is packed
    at bit 16 (ContractionSolution.cpp:2085-2100, ContractionSolution.hpp:904-905) as
    [7:0] StaggerU, [12:8] shift, [15:13] mapping."""
    v = int(w, 16) >> 16
    return v & 0xFF, (v >> 8) & 0x1F, (v >> 13) & 0x7


# cell: (dtypeA, dtypeB, shape, M, N, K, pin, (MT0, MT1, DU, PGR)); SU/shift/mapping come from
# the RUNTIME launch words (uso-col-parity data/uso_col_parity_inproc_summary_gfx1201.csv), and
# geometry from codex-col-parity graph/edits/codex-col-parity-band.json / graph/kernels_gfx1201.csv
CCP_CELLS = {
    "bb512": ("bf8", "", "llama3-8b-kv", 1024, 512, 4096, "1514", (64, 64, 128, 2), "0x21200001"),
    "fb512": ("fp8", "bf8", "llama3-8b-kv", 1024, 512, 4096, "7886", (64, 64, 128, 2),
              "0x21200001"),
    "ff512": ("fp8", "", "llama3-8b-kv", 1024, 512, 4096, "9468", (64, 64, 128, 2), "0x21200001"),
    "kv2048": ("f16", "", "llama3-8b-kv", 1024, 2048, 4096, "10132", (128, 128, 32, 2),
               "0x22200001"),
    "kv8192": ("f16", "", "llama3-8b-kv", 1024, 8192, 4096, "10132", (128, 128, 32, 2),
               "0x22200001"),
    "q512": ("f16", "", "llama3-8b-q", 4096, 512, 4096, "10555", (128, 256, 32, 1), "0x22200001"),
    "gate512": ("f16", "", "llama3-8b-gateup", 14336, 512, 4096, "10555", (128, 256, 32, 1),
                "0x22200001"),
    "bigq512": ("f16", "", "llama3-70b-q", 8192, 512, 8192, "10555", (128, 256, 32, 1),
                "0x22200001"),
    "biggate512": ("f16", "", "llama3-70b-gateup", 28672, 512, 8192, "10555", (128, 256, 32, 1),
                   "0x22200001"),
    "gate128": ("f16", "", "llama3-8b-gateup", 14336, 128, 4096, "10475", (64, 128, 64, 2),
                "0x01200001"),
}
UCP_CELLS = {"fp8-kv512-f8f8": "ff512", "fp8-kv512-bf8bf8": "bb512", "fp8-kv512-f8bf8": "fb512",
             "h10132-kv2048": "kv2048", "h10132-kv8192": "kv8192", "gate128": "gate128",
             "pin10555-70b-gateup-512": "biggate512", "pin10555-70b-q-512": "bigq512",
             "pin10555-8b-q-512": "q512", "pin10614-kv512": "kv512_10614"}
CCP_CELLS["kv512_10614"] = ("f16", "", "llama3-8b-kv", 1024, 512, 4096, "10614",
                            (64, 256, 32, 2), "0x22200001")


def _ccp_cell(cell, word=None):
    dt, dtb, shape, M, N, K, pin, (mt0, mt1, du, pgr), w = CCP_CELLS[cell]
    su, sh, mp = decode_word(word or w)
    return dict(dtype=dt, dtypeB=dtb, shape=shape, M=M, N=N, K=K, selection="pinned",
                solution=pin, MT0=mt0, MT1=mt1, DU=du, PGR=pgr, WGM=8, SU=su, shift=sh,
                mapping=mp)


def src_codex_col_parity(sink, kt):
    """pt/codex-col-parity (read-only, pinned rev): fresh C/A (column mode vs stagger on), R/C and
    R/A (K-ring) from notes/codex-col-parity.md:262-273.  Noise = the source's SD of N/A block
    deltas (its qualification statistic), not the median |N/A|.  R/C is referenced to C: its
    base_us is A x (1 + C/A) (base_ref says so).  Runtime SU/shift/mapping from the launch words."""
    path = "polymorphic-tensile/notes/codex-col-parity.md"
    try:
        lines = _git_show(CCP_REV, path).splitlines()
    except Exception:
        return
    def num(x):
        x = x.replace("\u2212", "-").replace("+", "").strip()
        return float(re.findall(r"-?[\d.]+", x)[0])
    for ln, line in enumerate(lines, 1):
        m = re.match(r"\|(\w+)\|([\d.]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|([^|]+)\|$",
                     line.strip())
        if not m or m.group(1) not in CCP_CELLS:
            continue
        cell = m.group(1)
        a_us = float(m.group(2))
        na = [num(x) for x in m.group(3).split(";")]          # signed; median abs; SD
        ca = num(m.group(4))
        rc_pred, rc = (num(x) for x in m.group(5).split("\u2192"))
        ra_pred = num(m.group(6).split("\u2192")[0])
        ra = num(m.group(6).split("\u2192")[1].split("[")[0])
        ra_sd = num(m.group(7))
        verdict = m.group(8).strip()
        kc = _ccp_cell(cell)
        src = f"origin/pt/codex-col-parity@{CCP_REV}:{path}:{ln}"
        common = dict(n="24 blocks" if cell != "gate128" else "40 blocks",
                      coverage="paired block medians (copied)", valid="yes", source=src,
                      noise_kind="source SD of N/A block deltas (qualification statistic)",
                      note="notes/codex-col-parity.md:262-273 (read-only; copied values); "
                           "metric = median of mirrored block ratios", **kc)
        tg = ["running_session=pt/codex-col-parity", f"cell={cell}", f"verdict={verdict}",
              f"null_median_abs={na[1]}"]
        sink.add(case="column_mode", edit_id="ccp_CA", edit=E_USO2, base_edit="", meas_pct=ca,
                 noise_pct=na[2], base_us=a_us, base_ref="A (incumbent, stagger on)",
                 tags=tg + (["null_edit"] if kc["mapping"] == 0 else []), **common)
        sink.add(case="codegen_kring", edit_id="ccp_RC", edit="add_node(KRing)", base_edit=E_USO2,
                 meas_pct=rc, noise_pct=na[2], base_us=round(a_us * (1 + ca / 100.0), 4),
                 base_ref="C = A x (1 + C/A) (column mode)", exclude="",
                 tags=tg + [f"frozen_pred={rc_pred}"], **common)
        sink.add(case="codegen_kring", edit_id="ccp_RA", edit=f"{E_USO2};add_node(KRing)",
                 base_edit="", meas_pct=ra, noise_pct=ra_sd, base_us=a_us,
                 base_ref="A (incumbent, stagger on)",
                 tags=tg + [f"frozen_pred={ra_pred}", f"na_sd_gate_pp={na[2]}"],
                 **dict(common, noise_kind="treatment SD: R/A paired block SD (not the N/A "
                                           "qualification SD, tagged na_sd_gate_pp)"))


def src_codex_col_band(sink, kt):
    """pt/codex-col-parity band cap F/A (read-only, pinned rev): F = uso=2 (mapping 0) with the
    StaggerU band capped at b = min(8, Y) (graph/edits/codex-col-parity-band.json)."""
    path = "polymorphic-tensile/graph/edits/codex-col-parity-band.json"
    try:
        d = json.loads(_git_show(CCP_REV, path))
    except Exception:
        return
    for j, m in enumerate(d["measurements"]):
        cell = m["cell"]
        kc = _ccp_cell(cell)
        b = int(m["b"])
        sink.add(case="col_stagger_cap", edit_id="ccp_band_FA",
                 edit=f"{E_USO2};set(StaggerU={b})", base_edit="",
                 meas_pct=round(float(m["measured_delta_pct"]), 4),
                 noise_pct=round(float(m["paired_sd_pp"]), 4),
                 noise_kind="treatment SD: F/A paired SD of block deltas (pp), not the N/A "
                            "qualification SD", n=f"{m['blocks']} blocks",
                 coverage="paired module replay", valid="yes", base_ref="A (incumbent uso=0)",
                 tags=["running_session=pt/codex-col-parity", f"cell={cell}",
                       f"verdict={m['verdict']}", f"band_b={b}", f"D={m['D']}",
                       f"frozen_pred={round(float(m['predicted_delta_pct']), 4)}",
                       f"noise_floor_pp={m['noise_floor_pp']}"],
                 source=f"origin/pt/codex-col-parity@{CCP_REV}:{path}#measurements[{j}] "
                        f"({m['evidence']})",
                 note="F/A, median of mirrored block latency ratios; prediction frozen at "
                      f"{d['prediction']['commit']} ({d['prediction']['source']})", **kc)


def src_uso_col_parity(sink, kt):
    """pt/uso-col-parity (DONE, read-only): in-process COL/OFF, E1/OFF, ON/OFF on ten pins, with
    the launch words of every arm (data/uso_col_parity_inproc_summary_gfx1201.csv).  E1 keeps the
    count of K starts: SU drops to the word's value (8 on the fp8 pins, 2 on 10555/10614); on
    10132/10475 the E1 word equals the COL word, so E1/OFF is a replicate of COL/OFF (ledgered)."""
    path = "polymorphic-tensile/data/uso_col_parity_inproc_summary_gfx1201.csv"
    try:
        rows = list(csv.DictReader(_git_show(UCP_REV, path).splitlines()))
    except Exception:
        return
    for i, r in enumerate(rows):
        cell = UCP_CELLS[r["cell"]]
        kc = _ccp_cell(cell, r["word_off"])
        su_e1, sh_e1, mp_e1 = decode_word(r["word_e1"])
        su_c, sh_c, mp_c = decode_word(r["word_col"])
        src = f"origin/pt/uso-col-parity@{UCP_REV}:{path}:{i + 2}"
        common = dict(noise_pct=float(r["tol_pct"]), base_us=float(r["off_us"]),
                      base_ref="OFF (incumbent, uso=0)", valid="yes", source=src,
                      noise_kind="measured in-process A/A floor (max of in-run, repeat, cross)",
                      coverage=f"{r['runs_col']} in-process runs",
                      note="notes/uso-col-parity.md (read-only)", **kc)
        tg = ["running_session=pt/uso-col-parity", f"cell={r['cell']}", f"class={r['cls']}",
              f"words={r['word_off']}/{r['word_col']}/{r['word_e1']}",
              f"shared_off_base=ucp:{r['cell']} (ON, COL and E1 share one pooled OFF)"]
        sink.add(case="column_mode", edit_id="ucp_COL", edit=E_USO2, base_edit="",
                 meas_pct=float(r["col_vs_off_pct"]), n=r["runs_col"],
                 tags=tg + [f"reps={r['col_vs_off_reps']}"] +
                 (["null_edit"] if kc["mapping"] == 0 else []), **common)
        if (su_e1, sh_e1, mp_e1) == (su_c, sh_c, mp_c):
            sink.add(case="col_stagger_cap", edit_id="ucp_E1_identity", edit=E_USO2,
                     base_edit="", meas_pct=float(r["e1_vs_off_pct"]), n=r["runs_e1"],
                     exclude="replicate of the COL arm: identical launch word (E1 did not fire)",
                     tags=tg + [f"reps={r['e1_vs_off_reps']}",
                                f"pred={r['pred_e1_vs_off']}",
                                f"verdict={r['verdict_e1_vs_off']}"], **common)
        else:
            sink.add(case="col_stagger_cap", edit_id="ucp_E1",
                     edit=f"{E_USO2};set(StaggerU={su_e1})", base_edit="",
                     meas_pct=float(r["e1_vs_off_pct"]), n=r["runs_e1"],
                     tags=tg + [f"reps={r['e1_vs_off_reps']}",
                                f"pred={r['pred_e1_vs_off']}",
                                f"verdict={r['verdict_e1_vs_off']}",
                                f"e1_vs_col={r['e1_vs_col_pct']}",
                                f"verdict_e1_vs_col={r['verdict_e1_vs_col']}"], **common)
        n_on = int(r["runs_e1"]) + int(r["runs_col"])
        sink.add(case="su_removal", edit_id="ucp_ON", edit=E_USO1, base_edit="",
                 meas_pct=float(r["on_vs_off_pct"]), n=n_on,
                 tags=tg + [f"pooled_processes={n_on} (E1 + COL runs; not independent pairs, "
                            f"{UCP_REV}:tools/uso_col_parity.py:934)"],
                 **dict(common, coverage=f"{n_on} in-process runs pooled from the E1 and COL "
                                         f"arms"))


LEGACY_REV = "a5dd3377f7b"   # positional mids m0001.. used by the reviews of a5dd3377f7b/a5287ab0774


def legacy_mids(rows):
    """mid_a5dd3377f7b: the positional id the same measurement had at LEGACY_REV (matched on
    edit_id, arch, problem, pin and the copied delta), so review citations (m0445 ...) resolve."""
    try:
        old = list(csv.DictReader(_git_show(LEGACY_REV,
                                            "polymorphic-tensile/graph/measurements.csv")
                                  .splitlines()))
    except Exception:
        return
    def key(r):
        try:
            d = round(float(r["meas_pct"]), 3)
        except (TypeError, ValueError):
            d = r["meas_pct"]
        return (r["edit_id"], r["arch"], str(r["M"]), str(r["N"]), str(r["K"]),
                str(r["solution"]), d)
    pool = collections.defaultdict(list)
    for r in old:
        pool[key(r)].append(r["mid"])
    for r in rows:
        ids = pool.get(key(r))
        if ids:
            r["mid_a5dd3377f7b"] = ids.pop(0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(gc.GRAPH_DIR, "measurements.csv"))
    ap.add_argument("--kernels", default=os.path.join(gc.GRAPH_DIR, "kernels_gfx1201.csv"))
    ap.add_argument("--candidates", default=os.path.expanduser(
        "~/pt-data/su0-retune/task3/candidates.csv"))
    ap.add_argument("--summary", action="store_true")
    ap.add_argument("--no-running", action="store_true",
                    help="skip read-only ingestion of running sessions' branches")
    ap.add_argument("--repin", action="store_true",
                    help="accept changed source bytes and rewrite the source manifest")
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
    src_remap_costs(sink, kt)
    src_remap_combined(sink, kt)
    src_remap_blocks(sink, kt, "data/codex_remap_r2_gfx1201.csv", ("off", "panel", "pitch"), "r2",
                     "notes/codex-remap-r2.md (pitch/panel round; block-median reduction)")
    src_remap_blocks(sink, kt, "data/codex_remap_strip_gfx1201.csv", ("off", "panel", "strip"),
                     "strip", "notes/codex-remap-r2.md (strip round; block-median reduction)")
    src_streamk(sink)
    src_ws(sink)
    src_streamk_p3(sink)
    src_graph_edit_v1(sink, kt)
    src_e3(sink, kt)
    src_e2(sink, kt)
    src_fairpair(sink, kt)
    src_uso_perf(sink, kt)
    src_graph_edit_v2(sink, kt)
    if not a.no_running:
        src_codex_col_parity(sink, kt)
        src_codex_col_band(sink, kt)
        src_uso_col_parity(sink, kt)
    enrich(sink.rows)
    fill_noise_kind(sink.rows)
    legacy_mids(sink.rows)
    changed, new, gone = verify_sources(a.repin, partial=a.no_running)
    if changed or new or gone:
        print(f"source manifest: {len(changed)} changed, {len(new)} new, {len(gone)} missing "
              f"(repinned)")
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
