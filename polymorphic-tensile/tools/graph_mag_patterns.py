#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_patterns.py [--consts graph/graph-mag-constants.json] [--window primary]
                              [--out graph/eval/graph-mag-patterns.json] [--exploratory]

Session graph-mag, deliverable 5: the recovery-pattern catalogue re-priced with the camping
constants identified on the disjoint set.  Schema /2 (codex-review-3 R17-R18) replaces /1
(4c85216db80), which priced the pattern's best REPRESENTATIVE on the trigger cell instead of the
action that was measured.  For every graph-v2 pattern (graph_core.load_patterns) and every
archived pair it carries (trigger_mid / compensation_mid rows of graph/measurements.csv), four
things are reported separately:

  1. EXACT REPLAY (the score).  The measured trigger row and the measured compensation row
     (graph_core_eval.prepare), each priced by graph_core_eval.predict_row on its own edit, with
     the structure arm (no base-time anchor), and their latency ratio
     100 * expm1(pred(compensation) - pred(trigger)) against the pair's recovery_vs_trigger_pct.
     A pair with no trigger row (streamk-enable's sk_sk3, measured against the incumbent) is
     priced against level 0.  Two constant vectors: phase 1's calibration
     (graph/constants-v2.json) and the same with kappa_camp, rho0 and I0 replaced by the
     identification fit (--consts, --window).  The ID price is PRICED where the triple does not
     change it (no camping term moves: it equals phase 1's) or where the trigger row's rho band
     is identified by the ID gate; elsewhere it is RANK ONLY (its sign).  Sign agreement counts
     only pairs whose measured |change| exceeds the pair's measured floor, priced and rank-only
     separately.
  2. STRUCTURAL PROPOSAL.  graph_core.pattern_lookup on the trigger row's base cell with the
     measured trigger edit (so a queue grid and parts stay in the trigger), over copies of the
     patterns stripped of their measured outcomes.  Reported: the representative it picks,
     whether it is the measured action (same final_action), its predicted change vs the trigger
     and whether it is proposable.  A proposal is a graph price, not a host match.
  3. HANDOFF GUARD.  The pattern's guard on the same cell (shape clauses only; host-identity
     clauses are unverified) and on the guard's qualified pins.  The constants never change it.
  4. EVIDENCE FLAGS per pair: no solution label on the compensation row, a failed null on either
     row, partial strict coverage on either row.  "Qualified" pairs carry none of the three;
     the exact replay is also scored on them alone.

No row here is a bitwise check: this catalogue makes no determinism or USO claim.  Not a
held-out test: only the camping triple is held out from these rows (it was fitted on the
disjoint ID set); every other constant is phase 1's full-data calibration.  Fails closed on
any pair whose rows are missing, unusable or on different base cells, that repeats another
pair, whose rows are not its block's trigger and compensation edits, whose block count is not
its pair count, or whose stored problem, solution, recovery or floor does not follow from the
rows.  A published run also refuses unless the measurements, the phase-1 calibration, the ten
graph-core patterns (one manifest digest) and the identification fit are the pinned ones and
graph_core.load_patterns loads exactly those ten (codex-review-3 R58).  A custom --consts or
--window is exploratory: it needs --exploratory, its output is labelled so, and it may not
replace the published catalogue.  No fitting, no GPU.
"""
import argparse
import collections
import csv
import glob
import hashlib
import json
import math
import os
import re
import shutil
import statistics as st
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402
import graph_core_eval as ge  # noqa: E402
import graph_mag_eval as gme  # noqa: E402

CONSTS = os.path.join(gc.GRAPH_DIR, "graph-mag-constants.json")
OUT = os.path.join(gc.GRAPH_DIR, "eval", "graph-mag-patterns.json")
MEAS = os.path.join(gc.GRAPH_DIR, "measurements.csv")
CAMP3 = ("kappa_camp", "rho0", "I0")
ARM = "structure"                    # no base-time anchors (R18)
FLOOR_TOL = 6e-4                     # the patterns store floors and recoveries to 3 decimals
REC_TOL = 5.0001e-4
SIGN_EPS = 1e-9
# Published-run pins (codex-review-3 R58).  PATTERNS_SHA is the SHA-256 of the sorted
# "<sha256>  <path relative to polymorphic-tensile/>" lines of graph/patterns/graph-core-*.json.
PATTERNS_SHA = "76f2b8d23c094412b2550c717c7e4bc4d18fcb0cd4b7af55f632f8bf11c967cd"
PRIOR_SHA = "dc3b469b4916b78edb65e606aa04bde34e221b439a43405665e2d7bf4d89272e"
CONSTS_SHA = "bc4df1a6c453af0950875faa41295d8af9bed62b0328b17063e04f64a3a84c80"


class Refused(Exception):
    pass


def sha256(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def pattern_files():
    return sorted(glob.glob(os.path.join(gc.PATTERN_DIR, "graph-core-*.json")))


def manifest_sha(paths):
    return hashlib.sha256("".join(f"{sha256(p)}  {os.path.relpath(p, gc.PT)}\n"
                                  for p in paths).encode()).hexdigest()


def mlog(p, m):
    return abs(math.log((100.0 + p) / (100.0 + m)))


def med(pairs):
    return st.median(mlog(p, m) for p, m in pairs) if pairs else None


def sign(v):
    return 0 if abs(v) < SIGN_EPS else (1 if v > 0 else -1)


def partial(r):
    m = re.match(r"(\d+) strict of (\d+)", r["coverage"])
    return bool(m and int(m[1]) < int(m[2]))


def tag(r, name):
    for tok in r["tags"].split(";"):
        if tok.startswith(name + "="):
            return tok.split("=", 1)[1]
    return None


def stripped_patterns(tmp):
    """Copies of every pattern file without its measured outcomes, for the proposals."""
    for p in glob.glob(os.path.join(gc.PATTERN_DIR, "*.json")):
        d = json.load(open(p))
        d.pop("measured_recovery", None)
        with open(os.path.join(tmp, os.path.basename(p)), "w") as fh:
            json.dump(d, fh)
    return tmp


def lookup(cell, trigger, pat, k, pdir):
    req = (pat.get("requirement") or ["both"])[0]
    req = "both" if req == "any" else req
    got = [r for r in gc.pattern_lookup(cell, trigger, req, k, pdir=pdir)
           if r["pattern"] == pat["id"]]
    if len(got) != 1:
        raise Refused(f"{pat['id']}: {len(got)} lookups for trigger {trigger!r}")
    if got[0]["measured_support"]:
        raise Refused(f"{pat['id']}: the proposal saw measured outcomes")
    return got[0]


def bind(pat, mr, pr, by, raw):
    """The archived pair, checked against graph/measurements.csv and its block (fail closed)."""
    cm, tm = pr.get("compensation_mid"), pr.get("trigger_mid")
    C = by.get(cm)
    if C is None or not C.ok:
        raise Refused(f"{pat['id']}: compensation {cm} missing or unusable")
    if C.r["edit_id"] != mr.get("compensation"):
        raise Refused(f"{pat['id']}: {cm} ({C.r['edit_id']}) is not in its block's "
                      f"compensation {mr.get('compensation')}")
    if tm is None:
        if pat["trigger"].get("edit") != "" or C.r["edit_id"] != "sk_sk3" or \
                mr.get("trigger") is not None:
            raise Refused(f"{pat['id']}: {cm} has no trigger row outside streamk-enable/sk_sk3")
        T = None
    else:
        T = by.get(tm)
        if T is None or not T.ok:
            raise Refused(f"{pat['id']}: trigger {tm} missing or unusable")
        if T.cb != C.cb or T.prob != C.prob:
            raise Refused(f"{pat['id']}: {tm} and {cm} are not on one base cell")
        if T.r["edit_id"] != mr.get("trigger"):
            raise Refused(f"{pat['id']}: {tm} ({T.r['edit_id']}) is not its block's trigger "
                          f"{mr.get('trigger')}")
    if pr.get("problem") != C.prob:
        raise Refused(f"{pat['id']}: {cm} problem {pr.get('problem')} != {C.prob}")
    if "solution" not in pr or (pr["solution"] or "") != raw[cm]["solution"]:
        raise Refused(f"{pat['id']}: {cm} solution {pr.get('solution')!r} != row "
                      f"{raw[cm]['solution']!r}")
    m = pr["recovery_vs_trigger_pct"]
    if C.r["edit_id"] == "ucp_E1":
        derived = float(tag(C.r, "e1_vs_col"))     # the direct paired E1-vs-COL contrast
    else:
        derived = 100 * math.expm1(C.y - (T.y if T else 0.0))
    if abs(m - derived) > REC_TOL:
        raise Refused(f"{pat['id']}: {cm} stored recovery {m} != rows {derived:.6f}")
    rs = [raw[cm]] + ([raw[tm]] if T else [])
    floor = max(float(r["noise_pct"] or 0) for r in rs)
    if abs(floor - pr["floor_pct"]) > FLOOR_TOL:
        raise Refused(f"{pat['id']}: {cm} stored floor {pr['floor_pct']} != rows {floor}")
    flags = {"no_label": not raw[cm]["solution"],
             "failed_null": any("null_failed" in r["tags"] for r in rs),
             "partial_strict": any(partial(r) for r in rs)}
    return T, C, m, pr["floor_pct"], flags


def score_pattern(pat, by, raw, k1, km, identified, pdir):
    priced_pat = pat.get("admissible", True) and not pat.get("unpriced")
    recs, seen = [], set()
    for mr in pat.get("measured_recovery") or []:
        if not isinstance(mr, dict) or not isinstance(mr.get("pairs", []), list):
            raise Refused(f"{pat['id']}: a measured_recovery entry is not a block of pairs")
        if mr.get("n") != len(mr.get("pairs", [])):
            raise Refused(f"{pat['id']}: block {mr.get('compensation')} n={mr.get('n')} but "
                          f"{len(mr.get('pairs', []))} pairs")
        for pr in mr.get("pairs", []):
            key = (pr.get("trigger_mid"), pr.get("compensation_mid"))
            if key in seen:
                raise Refused(f"{pat['id']}: pair {key} repeats")
            seen.add(key)
            T, C, m, floor, flags = bind(pat, mr, pr, by, raw)
            band = (T or C).r["rho_band"]
            rec = {"trigger_mid": T.r["mid"] if T else None, "compensation_mid": C.r["mid"],
                   "trigger_edit": T.r["edit"] if T else "", "compensation_edit": C.r["edit"],
                   "problem": C.prob, "rho_band": band, "measured_vs_trigger_pct": m,
                   "floor_pct": floor, "resolved": abs(m) > floor,
                   "recovery_basis": pr.get("recovery_basis"), "evidence_flags": flags,
                   "qualified": not any(flags.values())}
            if not priced_pat:
                rec["exact"] = rec["proposal"] = None
                rec["unpriced_reason"] = "pattern inadmissible/unpriced (kernel substitution)"
                recs.append(rec)
                continue
            lp1, lid = (ge.predict_row(C, k, ARM) - (ge.predict_row(T, k, ARM) if T else 0.0)
                        for k in (k1, km))
            indep = abs(lid - lp1) < SIGN_EPS
            id_priced = indep or band in identified
            rec["exact"] = {"phase1_vs_trigger_pct": 100 * math.expm1(lp1),
                            "id_vs_trigger_pct": 100 * math.expm1(lid),
                            "triple_independent": indep, "id_priced": id_priced,
                            "id_sign": sign(lid)}
            prop = {}
            cell = dict((T or C).cb)
            trig = T.r["edit"] if T else ""
            for name, k in (("phase1", k1), ("id", km)):
                r = lookup(cell, trig, pat, k, pdir)
                same = (r["final_action"] is not None and
                        tuple(r["final_action"]) == gc.final_action(C.ce))
                prop[name] = {"compensation": r["compensation"], "same_action_as_measured": same,
                              "pred_vs_trigger_pct": (None if r["pred_recovery_ratio_pct"] is None
                                                      else -r["pred_recovery_ratio_pct"]),
                              "proposable": bool(r["proposable"])}
                if name == "phase1":
                    prop["handoff_guard_shape_match"] = r["handoff_guard_shape_match"]
                    prop["handoff_guard_fails"] = r["handoff_guard_fails"]
                    prop["handoff_guard_unknown"] = r["handoff_guard_unknown"]
            rec["proposal"] = prop
            recs.append(rec)
    return recs


def summarize(recs, guard):
    s = {"pairs": len(recs), "has_handoff_guard": guard is not None,
         "evidence_flags": dict(sum((collections.Counter({k: int(v) for k, v in
                                                            r["evidence_flags"].items()})
                                     for r in recs), collections.Counter())),
         "qualified_pairs": sum(r["qualified"] for r in recs)}
    if not recs:
        return s
    s["zero_med_abs_log"] = med([(0.0, r["measured_vs_trigger_pct"]) for r in recs])
    px = [r for r in recs if r["exact"]]
    s["unpriced_pairs"] = len(recs) - len(px)
    if not px:
        return s

    def pm(rs, col):
        return [(r["exact"][col], r["measured_vs_trigger_pct"]) for r in rs]

    def zero(rs):
        return med([(0.0, r["measured_vs_trigger_pct"]) for r in rs])
    idp = [r for r in px if r["exact"]["id_priced"]]
    q = [r for r in px if r["qualified"]]
    s["exact"] = {
        "n": len(px), "zero": zero(px), "phase1": med(pm(px, "phase1_vs_trigger_pct")),
        "id_priced_n": len(idp), "id_priced": med(pm(idp, "id_vs_trigger_pct")),
        "zero_on_id_priced": zero(idp),
        "phase1_on_id_priced": med(pm(idp, "phase1_vs_trigger_pct")),
        "id_priced_triple_independent": sum(r["exact"]["triple_independent"] for r in idp),
        "id_rank_only_n": len(px) - len(idp),
        "qualified_n": len(q), "qualified_zero": zero(q),
        "qualified_phase1": med(pm(q, "phase1_vs_trigger_pct"))}
    for lab, keep in (("priced", True), ("rank_only", False)):
        sg = [r for r in px if r["exact"]["id_priced"] == keep and r["resolved"] and
              r["exact"]["id_sign"]]
        s["exact"][f"sign_{lab}_n"] = len(sg)
        s["exact"][f"sign_{lab}_agree"] = sum(
            (r["exact"]["id_sign"] > 0) == (r["measured_vs_trigger_pct"] > 0) for r in sg)
    pr = [r for r in px if r["proposal"]]
    s["proposal"] = {
        "n": len(pr),
        **{f"same_action_{n}": sum(r["proposal"][n]["same_action_as_measured"] for r in pr)
           for n in ("phase1", "id")},
        **{f"proposable_{n}": sum(r["proposal"][n]["proposable"] for r in pr)
           for n in ("phase1", "id")},
        "representatives": dict(collections.Counter(r["proposal"]["id"]["compensation"]
                                                    for r in pr)),
        "representative_phase1_med_abs_log": med(
            [(r["proposal"]["phase1"]["pred_vs_trigger_pct"], r["measured_vs_trigger_pct"])
             for r in pr if r["proposal"]["phase1"]["pred_vs_trigger_pct"] is not None]),
        "guard_shape_match": dict(collections.Counter(
            str(r["proposal"]["handoff_guard_shape_match"]) for r in pr))}
    return s


def guard_pins(pat, k1, km, identified, pdir):
    """The pattern on the guard's own qualified pins (MK_in x N_in with the pinned fields)."""
    gp = (pat.get("handoff_guard") or {}).get("predicates") or {}
    pins = []
    if not (gp.get("MK_in") and gp.get("N_in")):
        return pins
    for (M, K) in gp["MK_in"]:
        for N in gp["N_in"]:
            cell = {"arch": gp.get("arch_in", ["gfx1201"])[0],
                    "dtype": gp.get("dtype_in", ["f16"])[0], "M": M, "N": N, "K": K,
                    "batch": gp.get("batch_eq", 1), "transA": "T", "transB": "N",
                    "GSU": gp.get("GSU_eq", 1)}
            if gp.get("MT_eq"):
                cell["MT0"], cell["MT1"] = gp["MT_eq"]
            for src, dst in (("DU_eq", "DU"), ("WGM_eq", "WGM"), ("SU_eq", "SU"),
                             ("shift_eq", "shift")):
                if src in gp:
                    cell[dst] = gp[src]
            if gp.get("mapping_in"):
                cell["mapping"] = gp["mapping_in"][0]
            band = gc.rho_band(gc.regime(cell)["rho"])
            r1 = lookup(cell, pat["trigger"]["edit"], pat, k1, pdir)
            rm = lookup(cell, pat["trigger"]["edit"], pat, km, pdir)
            indep = r1["pred_recovery_pp"] == rm["pred_recovery_pp"]
            pins.append({
                "M": M, "N": N, "K": K, "rho_band": band,
                "handoff_guard_shape_match": r1["handoff_guard_shape_match"],
                "handoff_guard_fails": r1["handoff_guard_fails"],
                "handoff_guard_unknown": r1["handoff_guard_unknown"],
                "compensation_phase1": r1["compensation"], "compensation_id": rm["compensation"],
                "pred_recovery_pp_phase1": r1["pred_recovery_pp"],
                "pred_recovery_pp_id": (rm["pred_recovery_pp"]
                                        if band in identified or indep else None),
                "id_rank_only": not (band in identified or indep),
                "proposable_phase1": bool(r1["proposable"]),
                "proposable_id": bool(rm["proposable"])})
    return pins


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--consts", default=CONSTS)
    ap.add_argument("--window", default="primary", choices=("primary", "probe"))
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--exploratory", action="store_true",
                    help="allow a custom --consts/--window; the output is labelled exploratory")
    a = ap.parse_args()
    if sha256(MEAS) != gme.MEAS_SHA:
        raise Refused("graph/measurements.csv is not the pinned evaluation")
    if sha256(gc.CONSTANTS_PATH) != PRIOR_SHA:
        raise Refused("graph/constants-v2.json is not the pinned phase-1 calibration")
    files = pattern_files()
    if manifest_sha(files) != PATTERNS_SHA:
        raise Refused("graph/patterns/graph-core-*.json are not the ten pinned patterns")
    pats = gc.load_patterns()
    if [p["_path"] for p in pats] != [os.path.relpath(p, gc.PT) for p in files]:
        raise Refused("graph_core.load_patterns does not load exactly the pinned patterns")
    published = (os.path.realpath(a.consts) == os.path.realpath(CONSTS) and
                 a.window == "primary")
    if published and sha256(a.consts) != CONSTS_SHA:
        raise Refused("graph/graph-mag-constants.json is not the pinned identification fit")
    if not (published or a.exploratory):
        raise Refused("a custom --consts or --window is exploratory: pass --exploratory")
    if a.exploratory and os.path.realpath(a.out) == os.path.realpath(OUT):
        raise Refused("exploratory output may not replace graph/eval/graph-mag-patterns.json")
    c = json.load(open(a.consts))
    w = c["windows"][a.window]
    identified = {b for b, g in w["gate"].items() if g["identified"]}
    k1 = gc.load_constants(gc.CONSTANTS_PATH)
    km = dict(k1, **{n: float(w["constants"][n]) for n in CAMP3})
    rows, _ = ge.prepare(MEAS)
    by = {x.r["mid"]: x for x in rows}
    raw = {r["mid"]: r for r in csv.DictReader(open(MEAS))}
    res = {"schema": "polymorphic-tensile/graph-mag-patterns/2",
           "supersedes": "4c85216db80 (schema /1: best representative on the trigger cell)",
           "consts": {"path": os.path.relpath(a.consts, gc.PT), "sha256": sha256(a.consts)},
           "measurements": {"path": os.path.relpath(MEAS, gc.PT), "sha256": gme.MEAS_SHA},
           "window": a.window, "arm": ARM, "identified_rho_bands": sorted(identified),
           "camping_triple": {n: km[n] for n in CAMP3},
           "bitwise_evidence": "none: no row of this catalogue is a bitwise check; a structural "
                               "proposal is not a host match, and a column-only rewire is not "
                               "a both-axes USO proof (codex-review-3 R18)",
           "patterns": {}}
    if a.exploratory:
        res = {"exploratory": "custom --consts/--window or --exploratory: not a reproduction "
                              "of the published catalogue", **res}
    tmp = tempfile.mkdtemp(prefix="graph-mag-patterns-")
    try:
        pdir = stripped_patterns(tmp)
        for pat in pats:
            recs = score_pattern(pat, by, raw, k1, km, identified, pdir)
            guard = pat.get("handoff_guard")
            res["patterns"][pat["id"]] = {
                "handoff_status": (pat.get("handoff") or {}).get("status"),
                "summary": summarize(recs, guard), "pairs": recs,
                "guard_pins": guard_pins(pat, k1, km, identified, pdir)}
    finally:
        shutil.rmtree(tmp)
    with open(a.out, "w") as fh:
        json.dump(res, fh, indent=1)
        fh.write("\n")
    report(res)
    print(f"wrote {os.path.relpath(a.out, gc.PT)}")
    return 0


def report(res):
    def f(v):
        return "-" if v is None else f"{v:.4f}"
    print(f"identified rho bands: {res['identified_rho_bands']}; triple "
          f"{ {n: round(v, 4) for n, v in res['camping_triple'].items()} }")
    print("| pattern | pairs | zero | exact phase 1 | exact ID, priced (n) | zero on those | "
          "ID sign, priced | ID sign, rank only | qualified: zero / phase 1 (n) | "
          "representative = measured | proposable p1/ID | guard shape |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for pid, d in res["patterns"].items():
        s = d["summary"]
        if not s["pairs"]:
            print(f"| {pid} | 0 | | | | | | | | | | |")
            continue
        e, p = s.get("exact"), s.get("proposal")
        if not e:
            print(f"| {pid} | {s['pairs']} | {f(s['zero_med_abs_log'])} | unpriced | | | | | | "
                  f"| | |")
            continue
        print(f"| {pid} | {s['pairs']} | {f(e['zero'])} | {f(e['phase1'])} | "
              f"{f(e['id_priced'])} ({e['id_priced_n']}) | {f(e['zero_on_id_priced'])} | "
              f"{e['sign_priced_agree']}/{e['sign_priced_n']} | "
              f"{e['sign_rank_only_agree']}/{e['sign_rank_only_n']} | "
              f"{f(e['qualified_zero'])} / {f(e['qualified_phase1'])} ({e['qualified_n']}) | "
              f"{p['same_action_phase1']}/{p['n']} | {p['proposable_phase1']}/{p['proposable_id']}"
              f" | {p['guard_shape_match']} |")
    for pid, d in res["patterns"].items():
        s = d["summary"]
        if s["pairs"]:
            print(f"  {pid}: flags {s['evidence_flags']} qualified {s['qualified_pairs']}"
                  + (f"; representatives {s['proposal']['representatives']}; representative "
                     f"phase-1 |log| {f(s['proposal']['representative_phase1_med_abs_log'])}"
                     if s.get("proposal") else ""))
        for pin in d["guard_pins"]:
            print(f"  guard pin {pid} M{pin['M']} N{pin['N']} K{pin['K']} ({pin['rho_band']}): "
                  f"shape {pin['handoff_guard_shape_match']}; phase 1 "
                  f"{pin['compensation_phase1']} {pin['pred_recovery_pp_phase1']} pp proposable "
                  f"{pin['proposable_phase1']}; ID {pin['compensation_id']} "
                  f"{'rank only' if pin['id_rank_only'] else pin['pred_recovery_pp_id']} "
                  f"proposable {pin['proposable_id']}")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Refused as ex:
        print("REFUSED:", ex, file=sys.stderr)
        sys.exit(1)
