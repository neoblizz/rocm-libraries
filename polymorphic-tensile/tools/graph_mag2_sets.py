#!/usr/bin/env python3
"""Publish graph-mag-2's identification groups and its held-out evaluation set E as kernel keys,
so that a later session (pt/codex-struct first) can keep its own identification disjoint from E,
and from these groups if it wants a fresh set.

usage: python3 tools/graph_mag2_sets.py build|check|list|selftest
  build     write graph/eval/graph-mag2-sets.json from the committed, digest-pinned set files
  check     rebuild in memory and require the committed JSON to match it byte for byte
  list      print one line per group: attempts, distinct pins, tile keys, legacy and E exposure
  selftest  damage scratch copies of the inputs; every damage must be refused

Run from polymorphic-tensile/ (any cwd works; paths resolve from this file).  Fails closed: a
missing, edited, empty or inconsistent input is refused, never published as an empty list.

Keys (as in tools/graph_mag2_split.py, which built E):
  macro key     arch|A type|MT0|MT1|DU
  solution key  arch|A type|solution index (gfx1201 only here: a gfx942 index is scoped to the
                library build, so gfx942 cells carry their macro key and UIDs instead)
A cell is "E exposed" when its macro key or solution key is an E key, and "legacy exposed" when it
shares its macro key, solution key or a UID with any phase-2 (graph-mag) identification attempt.
These are exclusion keys, not a ranking: nothing here says which kernels are fast.
"""
import csv
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_mag2_split as sp  # noqa: E402

PT = sp.PT
OUT = os.path.join(PT, "graph", "eval", "graph-mag2-sets.json")
SCHEMA = "polymorphic-tensile/graph-mag2-sets/1"
# Every input as committed on pt/graph-mag-2 (phase-2 files as merged from graph-mag).
PINS = {
    "data/graph_mag_idset_gfx1201.csv":
        "db90561d74c93cafe3d6b7624a8f9c3eb639eca77ecf8d686605567ab37ef3ec",
    "data/graph_mag_probe_gfx1201.csv":
        "5afe98bb640fe6cc5935a24f762e521641600b5f9b5c868d124fc9f40d99c423",
    "data/graph_mag_split_set_gfx1201.csv":
        "4378a248f08a74beb0eb3ffb0dee8af5e648f149f893550260a804ceebdf4c45",
    "data/graph_mag_split_probe_gfx1201.csv":
        "cf935a3342d73a8742a2b790f6ba30693ddb09135196ccd072337958cba33ec2",
    "data/graph_mag_sk_idset_gfx942.csv":
        "e080a4c685a2806dda022bc8312119afb45afc82c95687658eef9b6716a66124",
    "data/graph_mag2_m1_set_gfx1201.csv":
        "0e9f03947601c52d3dfdae94b7a22262059090841dcf2bea3d22a17dfcde5b69",
    "data/graph_mag2_m1_probe_gfx1201.csv":
        "e3cfdfaf7483773c105968f12209c975c4e3fd423f741d3de4deb208cfa6cf0a",
    "data/graph_mag2_m1_cells_gfx1201.csv":
        "75aafe46768eae271cf9cdae23ea67500d10333d2b13ddacd003f7f79c8ae0bd",
    "data/graph_mag2_m2_set_gfx1201.csv":
        "f8fb26acd8b24c1681f3f074ebcfb420f4ca07c05ac002cdaf24b1f5b3e28f50",
    "data/graph_mag2_m2_probe_gfx1201.csv":
        "6048b55f4937305b63c8949ecad40ec463fa27864ea142466a6d6c348f4431a6",
    "data/graph_mag2_m2_cells_gfx1201.csv":
        "1fd251c0af04e2096e7f2320c76f39c1308abd98097ba5e1d697c98b42bbe8a6",
    "data/graph_mag2_sk_idset_gfx942.csv":
        "0035c9433f4c3f2e0e406644a6651089d1b1e411f0af2486d4bb0814aa9ae2da",
    "data/graph_mag2_sk_cells_gfx942.csv":
        "95bce63d123f983d385577af07f0f57a636dfe2c7a4d28bd39530844e0e42978",
    "data/graph_mag2_m4_set_gfx1201.csv":
        "9e560feaf40a0b482d6ad4f6edbf3a7b5f60af55768831f94c230c19c5fd56be",
    "data/graph_mag2_m4_args_gfx1201.csv":
        "e392034bf7cf18a6676e3d77eabe14e29adc52613ba17acc938d96c2a6d6b231",
    "data/graph_mag2_m4_cells_gfx1201.csv":
        "a97383aa8d1c4c8824f6bb53225df96464eeb391f93dfd82e5631f110d535a79",
}
MT_RE = re.compile(r"_MT(\d+)x(\d+)x(\d+)_")
UID_RE = re.compile(r"0u[0-9A-Za-z]{1,12}")


class Refused(Exception):
    pass


def rows_of(rel):
    path = os.path.join(PT, rel)
    try:
        with open(path, "rb") as fh:
            got = hashlib.sha256(fh.read()).hexdigest()
    except OSError as ex:
        raise Refused(f"{rel}: unreadable ({ex})")
    if got != PINS[rel]:
        raise Refused(f"{rel}: sha256 {got} != pinned {PINS[rel]}")
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    if not rows:
        raise Refused(f"{rel}: no data rows")
    return rows


def index(rows, key, rel):
    out = {}
    for r in rows:
        if r[key] in out:
            raise Refused(f"{rel}: duplicate {key} {r[key]}")
        out[r[key]] = r
    return out


def num(v, what):
    if not str(v).strip().isdigit():
        raise Refused(f"{what}: not a non-negative integer: {v!r}")
    return int(v)


def uid(v, what):
    if not UID_RE.fullmatch(v or ""):
        raise Refused(f"{what}: not an encoded solution UID: {v!r}")
    return v


VALID = ("pass", "skipped(size)")


def validation(r):
    """Stream-K launch validation of both arms: fit-eligible only when both passed (the M3
    primary fit used those only, codex-review-4 R21/R51). Timing retention is not validation."""
    v = {"inc": r["inc_valid"], "sk3": r["sk3_valid"]}
    if any(x not in VALID for x in v.values()):
        raise Refused(f"Stream-K {r['cell']}: validation {v} not in {VALID}")
    return {"validation": v, "fit_eligible": v == {"inc": "pass", "sk3": "pass"}}


def rec(cell, arch, dtype, m, n, k, mt, pin=None, uids=(), **extra):
    mt0, mt1, du = (num(x, f"{cell} tile") for x in mt)
    r = {"cell": cell, "arch": arch, "dtype": dtype, "problem": f"{m}x{n}x{k}",
         "MT0": mt0, "MT1": mt1, "DU": du, "macro_key": sp.macro(arch, dtype, mt0, mt1, du),
         "pin": pin, "solution_key": f"{arch}|{dtype}|{pin}" if pin is not None else None,
         "uids": sorted(set(uids))}
    r.update(extra)
    return r


def joined(set_rel, probe_rel, set_key, probe_key):
    sets, probes = rows_of(set_rel), rows_of(probe_rel)
    sidx = index(sets, set_key, set_rel)
    pidx = index(probes, probe_key, probe_rel)
    if set(sidx) != set(pidx):
        raise Refused(f"{probe_rel}: cells {sorted(set(pidx) ^ set(sidx))[:4]} not in both files")
    return [(sidx[c], pidx[c]) for c in (r[set_key] for r in sets)]


def retained_by_cell(rel, key):
    out = {}
    for r in rows_of(rel):
        if r["retained"] not in ("0", "1"):
            raise Refused(f"{rel}: retained {r['retained']!r}")
        out.setdefault(r[key], []).append((r.get("arm", ""), r["retained"] == "1"))
    return out


def groups():
    g = []
    # phase 2 (graph-mag): the identification sets E was built to avoid
    cells = []
    for s, p in joined("data/graph_mag_idset_gfx1201.csv", "data/graph_mag_probe_gfx1201.csv",
                       "cell_id", "cell_id"):
        pin = num(p["pin"], p["cell_id"])
        cells.append(rec(p["cell_id"], "gfx1201", s["dtype"], s["M"], s["N"], s["K"],
                         (p["MT0"], p["MT1"], p["DU"]), pin, complete=p["complete"] == "1"))
    g.append(("phase2-id", "graph-mag ID set: camping identification (phase 2)", True, cells))
    cells = []
    for s, p in joined("data/graph_mag_split_set_gfx1201.csv",
                       "data/graph_mag_split_probe_gfx1201.csv", "cell_id", "cell_id"):
        cells.append(rec(p["cell_id"], "gfx1201", s["dtype"], s["M"], s["N"], s["K"],
                         (p["MT0"], p["MT1"], p["DU"]), num(p["pin"], p["cell_id"]),
                         complete=p["complete"] == "1"))
    g.append(("phase2-split", "graph-mag split set: GSU split identification (phase 2)", True,
              cells))
    cells = []
    for r in rows_of("data/graph_mag_sk_idset_gfx942.csv"):
        cells.append(rec(r["cell"], "gfx942", r["dtype"], r["M"], r["N"], r["K"],
                         (r["MT0"], r["MT1"], r["DU"]),
                         uids=(uid(r["inc_uid"], r["cell"]), uid(r["sk3_uid"], r["cell"])),
                         kernel=r["kernel"], complete=r["probe_complete"] == "1",
                         **validation(r)))
    g.append(("phase2-streamk", "graph-mag Stream-K set (phase 2); all 30 attempted, "
              "fit_eligible marks pass/pass validation", True, cells))
    # graph-mag-2 (this session)
    ret = retained_by_cell("data/graph_mag2_m1_cells_gfx1201.csv", "cell_id")
    cells = []
    for s, p in joined("data/graph_mag2_m1_set_gfx1201.csv", "data/graph_mag2_m1_probe_gfx1201.csv",
                       "cell_id", "cell_id"):
        if p["admitted"] != "1" or p["cell_id"] not in ret:
            raise Refused(f"M1 {p['cell_id']}: not admitted or not measured")
        cells.append(rec(p["cell_id"], "gfx1201", s["dtype"], s["M"], s["N"], s["K"],
                         (p["MT0"], p["MT1"], p["DU"]), num(p["pin"], p["cell_id"]),
                         retained=ret[p["cell_id"]][0][1]))
    g.append(("m1", "M1 MALL-tier camping identification", False, cells))
    ret = retained_by_cell("data/graph_mag2_m2_cells_gfx1201.csv", "cell_id")
    adm, probe_only = [], []
    for s, p in joined("data/graph_mag2_m2_set_gfx1201.csv", "data/graph_mag2_m2_probe_gfx1201.csv",
                       "cell_id", "cell_id"):
        c = rec(p["cell_id"], "gfx1201", s["dtype"], s["M"], s["N"], s["K"],
                (p["MT0"], p["MT1"], p["DU"]), num(p["pin"], p["cell_id"]),
                uids=(uid(p["uid"], p["cell_id"]),))
        if p["admitted"] == "1" and p["e_kernel"] == "0":
            if p["cell_id"] not in ret:
                raise Refused(f"M2 {p['cell_id']}: admitted but not measured")
            c["retained_arms"] = sorted(a for a, keep in ret[p["cell_id"]] if keep)
            adm.append(c)
        elif p["admitted"] == "0" and p["e_kernel"] == "1":
            if p["cell_id"] in ret:
                raise Refused(f"M2 {p['cell_id']}: refused at admission but measured")
            probe_only.append(c)
        else:
            raise Refused(f"M2 {p['cell_id']}: admitted={p['admitted']} e_kernel={p['e_kernel']}")
    g.append(("m2", "M2 GRID_FILL identification (admitted cells)", False, adm))
    g.append(("m2-probe-only", "M2 probes refused at admission (E kernels; never timed, trained "
              "nothing)", False, probe_only))
    ret = retained_by_cell("data/graph_mag2_sk_cells_gfx942.csv", "cell")
    cells = []
    for r in rows_of("data/graph_mag2_sk_idset_gfx942.csv"):
        if r["cell"] not in ret:
            raise Refused(f"M3 {r['cell']}: not measured")
        cells.append(rec(r["cell"], "gfx942", r["dtype"], r["M"], r["N"], r["K"],
                         (r["MT0"], r["MT1"], r["DU"]),
                         uids=(uid(r["inc_uid"], r["cell"]), uid(r["sk3_uid"], r["cell"])),
                         kernel=r["kernel"], retained=ret[r["cell"]][0][1], **validation(r)))
    g.append(("m3", "M3 Stream-K attempts; fit_eligible marks pass/pass validation (the primary "
              "fit used only those; retained is timing retention, not validation)", False, cells))
    args = rows_of("data/graph_mag2_m4_args_gfx1201.csv")
    m4c = index(rows_of("data/graph_mag2_m4_cells_gfx1201.csv"), "cell",
                "data/graph_mag2_m4_cells_gfx1201.csv")
    cells = []
    for s in rows_of("data/graph_mag2_m4_set_gfx1201.csv"):
        names = {a["kernel"] for a in args if a["cell"] == s["name"]}
        tiles = {MT_RE.search(n).groups() if MT_RE.search(n) else None for n in names}
        if len(tiles) != 1 or None in tiles or s["name"] not in m4c:
            raise Refused(f"M4 {s['name']}: kernel tile {tiles} or cell row missing")
        dtype = s["a_type"].removesuffix("_r")
        cells.append(rec(s["name"], "gfx1201", dtype, s["N_out"], s["tokens"], s["K"],
                         tiles.pop(), num(s["solution_index"], s["name"]),
                         uids=(uid(m4c[s["name"]]["uid"], s["name"]),),
                         scored=m4c[s["name"]]["scored"] == "1"))
    g.append(("m4", "M4 cap test on an E kernel: pre-read design exposure of E, not "
              "identification", False, cells))
    return g


def check_bindings(gs):
    """Identity keys must bind one way (codex-review-4 R51): a UID names one kernel (one arch,
    tile and pin), and a pin carries the same UIDs wherever it appears."""
    u2k, p2u = {}, {}
    for gid, _, _, cells in gs:
        for c in cells:
            k = (c["arch"], c["macro_key"], c["pin"])
            for u in c["uids"]:
                if u2k.setdefault(u, k) != k:
                    raise Refused(f"{gid} {c['cell']}: UID {u} bound to {u2k[u]} and {k}")
            if c["pin"] is not None and c["uids"]:
                pk = (c["arch"], c["dtype"], c["pin"])
                if p2u.setdefault(pk, c["uids"]) != c["uids"]:
                    raise Refused(f"{gid} {c['cell']}: pin {pk} bound to {p2u[pk]} and "
                                  f"{c['uids']}")


def build():
    e = sp.load_e()                                  # refuses unless byte-identical to E_SHA
    e_mac = {r["macro_key"] for r in e}
    e_sol = {r["solution_key"] for r in e if r["solution_key"]}
    legacy_mac, legacy_sol, legacy_uid = set(), set(), set()
    gs = groups()
    check_bindings(gs)
    for gid, _, legacy, cells in gs:
        if legacy:
            for c in cells:
                legacy_mac.add(c["macro_key"])
                if c["solution_key"]:
                    legacy_sol.add(c["solution_key"])
                legacy_uid.update(c["uids"])
    out = []
    for gid, role, legacy, cells in gs:
        if not cells:
            raise Refused(f"{gid}: no cells")
        for c in cells:
            c["e_exposed"] = c["macro_key"] in e_mac or (c["solution_key"] or "") in e_sol
            c["legacy_exposed"] = None if legacy else bool(
                c["macro_key"] in legacy_mac or (c["solution_key"] or "") in legacy_sol
                or set(c["uids"]) & legacy_uid)
        mac = sorted({c["macro_key"] for c in cells})
        sol = sorted({c["solution_key"] for c in cells if c["solution_key"]})
        uids = sorted({u for c in cells for u in c["uids"]})
        out.append({
            "id": gid, "role": role, "session": "graph-mag" if legacy else "graph-mag-2",
            "attempts": len(cells), "pins": len({c["pin"] for c in cells if c["pin"] is not None}),
            "tile_keys": len(mac),
            "legacy_exposed": None if legacy else sum(c["legacy_exposed"] for c in cells),
            "e_exposed": sum(c["e_exposed"] for c in cells),
            "fit_eligible": (sum(c["fit_eligible"] for c in cells)
                             if all("fit_eligible" in c for c in cells) else None),
            "e_rows_sharing_a_key": sum(1 for r in e if r["macro_key"] in mac
                                        or r["solution_key"] in sol),
            "macro_keys": mac, "solution_keys": sol, "uids": uids, "cells": cells})
    ids = [g for g in out if g["id"] not in ("m4", "m2-probe-only")]
    doc = {
        "schema": SCHEMA,
        "about": "graph-mag-2 identification groups and the held-out set E as kernel keys, for "
                 "sessions that must keep their identification disjoint from E (exclusion keys, "
                 "not a ranking)",
        "inputs": {rel: PINS[rel] for rel in sorted(PINS)},
        "fields": {"retained": "kept by the timing reduction (the group's cells file); not launch "
                             "validation",
                   "fit_eligible": "Stream-K groups only: both arms passed launch validation "
                                   "(pass/pass); null where the group has no such check",
                   "uids": "encoded solution UIDs where the probe recorded them; the phase-2 "
                           "ID and split groups and M1 recorded none, so UID lists are not "
                           "exhaustive"},
        "keys": {"macro_key": "arch|A type|MT0|MT1|DU",
                 "solution_key": "arch|A type|solution index (gfx1201; a gfx942 index is "
                                 "build-scoped, compare the macro key and the UIDs there)"},
        "rule": "A new identification cell keeps E held out only if neither its macro key nor its "
                "solution key is in e.macro_keys / e.solution_keys "
                "(tools/graph_mag2_split.py e_kernel answers this fail-closed). An index miss "
                "alone is not enough: check the macro key and the reference UID too, and the "
                "pins and tile keys where no UID was published. To be "
                "disjoint from graph-mag-2's identification as well, also avoid "
                "identification_union. m2-probe-only and m4 are E kernels: they are listed as "
                "exposure, not as identification.",
        "e": {"path": os.path.relpath(sp.OUT, PT), "sha256": sp.E_SHA, "rows": len(e),
              "problems": len({r["problem"] for r in e}),
              "problem_keys": sorted({r["problem"] for r in e}),
              "macro_keys": sorted(e_mac), "solution_keys": sorted(e_sol)},
        "identification_union": {
            "macro_keys": sorted({k for g in ids for k in g["macro_keys"]}),
            "solution_keys": sorted({k for g in ids for k in g["solution_keys"]}),
            "uids": sorted({u for g in ids for u in g["uids"]})},
        "groups": out,
    }
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


def selftest():
    """Each damaged scratch copy must be refused: with its old digest (the pin catches it) and,
    re-pinned, by the structural checks behind the pin."""
    import shutil
    import tempfile
    global PT
    m1p, m2p = "data/graph_mag2_m1_probe_gfx1201.csv", "data/graph_mag2_m2_probe_gfx1201.csv"
    m4a = "data/graph_mag2_m4_args_gfx1201.csv"

    def line_edit(i, old, new):
        def f(t):
            ls = t.splitlines(True)
            if old not in ls[i]:
                raise AssertionError(f"fault not injected: {old!r} absent from line {i}")
            ls[i] = ls[i].replace(old, new, 1)
            return "".join(ls)
        return f
    cases = {                                        # name: (file, damage, refusal when re-pinned)
        "header only": (m2p, lambda t: t.splitlines(True)[0], "no data rows"),
        "probe cell dropped": (m1p, lambda t: "".join(t.splitlines(True)[:-1]), "not in both"),
        "probe cell duplicated": (m1p, lambda t: t + t.splitlines(True)[1], "duplicate cell_id"),
        "non-integer tile": (m1p, line_edit(1, ",64,128,64,", ",64,x,64,"), "non-negative integer"),
        "bad uid": (m2p, line_edit(1, "0uR2wNK59ct9", "zz"), "encoded solution UID"),
        "UID of another pin": (m2p, line_edit(1, "0uR2wNK59ct9", "0uR2wNK9c4eW"), "bound to"),
        "pin with two UIDs": (m2p, line_edit(6, "0uR2wNK59ct9", "0uR2wNK59ctA"), "bound to"),
        "E kernel admitted": (m2p, line_edit(1, ",1,0\n", ",1,1\n"), "admitted=1 e_kernel=1"),
        "foreign tile in one M4 arm": (m4a, line_edit(2, "_MT128x256x32_", "_MT128x128x32_"),
                                       "kernel tile"),
        "unknown Stream-K validation": ("data/graph_mag2_sk_idset_gfx942.csv",
                                        line_edit(10, ",skipped(size),skipped(size),",
                                                  ",skipped(size),ok,"), "validation"),
        "M4 cell row dropped": ("data/graph_mag2_m4_cells_gfx1201.csv",
                                lambda t: "".join(t.splitlines(True)[:-1]), "cell row missing"),
    }
    real_pt, real_pins = PT, dict(PINS)
    bad = []
    try:
        for name, (rel, damage, expect) in cases.items():
            for repin in (False, True):
                with tempfile.TemporaryDirectory() as tmp:
                    for r in PINS:
                        os.makedirs(os.path.join(tmp, os.path.dirname(r)), exist_ok=True)
                        shutil.copy(os.path.join(real_pt, r), os.path.join(tmp, r))
                    path = os.path.join(tmp, rel)
                    text = damage(open(path).read())
                    with open(path, "w") as fh:
                        fh.write(text)
                    PT = tmp
                    if repin:
                        PINS[rel] = hashlib.sha256(text.encode()).hexdigest()
                    try:
                        build()
                        bad.append(f"{name} ({'re-pinned' if repin else 'old pin'})")
                    except Refused as ex:
                        want = expect if repin else "!= pinned"
                        if want not in str(ex):
                            bad.append(f"{name}: refused for another reason ({ex})")
                    finally:
                        PT = real_pt
                        PINS.clear()
                        PINS.update(real_pins)
        build()                                      # the committed inputs still pass
    finally:
        PT = real_pt
        PINS.clear()
        PINS.update(real_pins)
    if bad:
        sys.exit("SELFTEST FAILED: " + "; ".join(bad))
    print(f"sets selftest: {2 * len(cases)} damaged inputs refused; the committed inputs pass")


def main(argv):
    if len(argv) == 2 and argv[1] == "selftest":
        return selftest()
    if len(argv) != 2 or argv[1] not in ("build", "check", "list"):
        sys.exit(__doc__.split("\n\n")[1])
    try:
        text = build()
    except (Refused, sp.Refused) as ex:
        sys.exit(f"REFUSED: {ex}")
    if argv[1] == "build":
        with open(OUT, "w") as fh:
            fh.write(text)
        print(f"wrote {os.path.relpath(OUT, PT)} ({len(text)} bytes)")
    elif argv[1] == "check":
        try:
            have = open(OUT).read()
        except OSError as ex:
            sys.exit(f"REFUSED: {ex}")
        if have != text:
            sys.exit(f"REFUSED: {os.path.relpath(OUT, PT)} does not reproduce from the pinned "
                     "inputs")
        print("sets check: graph/eval/graph-mag2-sets.json reproduces from the pinned inputs")
    else:
        doc = json.loads(text)
        e = doc["e"]
        print(f"E: {e['rows']} rows, {e['problems']} problems, {len(e['macro_keys'])} macro keys, "
              f"{len(e['solution_keys'])} solution keys")
        for g in doc["groups"]:
            print(f"{g['id']:15s} attempts={g['attempts']:3d} pins={g['pins']:3d} "
                  f"tile_keys={g['tile_keys']:3d} legacy_exposed={g['legacy_exposed']} "
                  f"e_exposed={g['e_exposed']} e_rows_sharing_a_key={g['e_rows_sharing_a_key']} "
                  f"fit_eligible={g['fit_eligible']}")


if __name__ == "__main__":
    main(sys.argv)
