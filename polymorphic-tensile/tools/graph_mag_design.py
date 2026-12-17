#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: graph_mag_design.py [--out data/graph_mag_idset_gfx1201.csv] [--check] [--selftest]

Predeclare the DISJOINT identification set of session graph-mag (spec deliverable 1;
notes/graph-core.md section 11, step 5): gfx1201 problems that no evaluation menu (and no other
measurement in this project) uses, spread over the memory, transition and compute roofline
bands and the t16 and t128 token bands, on which stagger removal (add_node(USO,mode=1), the
su_removal family's edit) is measured and the three camping constants kappa_camp, rho0 and I0
are fitted, and nothing else.

Disjointness (fails closed, exit 1, on any overlap or any unclassified input):
  * inputs are PINNED: every csv under polymorphic-tensile/ in BASE_REF (the session's base
    commit), read with git, never the working tree; MANIFEST_SHA pins the file list and blobs;
  * every csv is classified: TRIPLE (M/N/K, m/n/k, N_out/tokens/K or rows/cols/depth columns;
    every row must parse, except the explicitly listed AGGREGATE_ROWS), PROBLEM ("arch|M|N|K|b"),
    DERIVED (keyed rows of a pinned TRIPLE file; every key must resolve), SHAPE (every shape
    name, or its listed alias form, must resolve to dimensions recorded with that name), or
    NO-IDENTITY (no column that can carry a weight shape); anything else is refused;
  * no ID problem (M, N, K) equals a recorded problem in either axis order; no ID weight (M, K)
    equals the (M, K) or the (N, K) of any recorded problem (an ID cell never shares a weight
    matrix with a recorded cell, whichever axis carried it); no ID shape name was used;
  * cells listed in data/graph_mag_idset_amendments.csv (each removed by a mechanical rule
    before any timing file was parsed) are reported and excluded from every ID statistic.
    That file is pinned (AMEND_SHA; a missing or changed file is refused, never read as
    empty) and must list EXACTLY the cells the rule removes, with the A1 text: an extra valid
    ID, a dropped row or a changed reason is refused (codex-review-3 R8).
Bands use the graph's own regime() (tools/graph_core.py): public-peak roofline rho, the token
band of N and the K band; nothing measured is read.

--check re-derives the list and fails if the committed file differs (bytes).
"""
import argparse
import collections
import csv
import hashlib
import io
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import graph_core as gc  # noqa: E402

PT = gc.PT
OUT = os.path.join(PT, "data", "graph_mag_idset_gfx1201.csv")

# Weight shapes (M = out_features, K = in_features; TN = PyTorch nn.Linear, notes/baseline-gfx1201.md
# "Layout mapping"), chosen from public model configs NOT used anywhere in this project, plus
# one synthetic square.  K*bpe mod 4096 B (the 16 x 256 B channel period of graph_core.ARCH)
# takes 1, 2, 4 and 8 row phases across the list, and K spans 1536..27648.
WEIGHTS = [
    ("qwen2.5-1.5b-gate", 8960, 1536),
    ("phi-2-up", 10240, 2560),
    ("llama3.2-3b-gate", 8192, 3072),
    ("gemma2-9b-gate", 14336, 3584),
    ("llama2-7b-gate", 11008, 4096),
    ("qwen2.5-14b-qo", 5120, 5120),
    ("qwen2.5-14b-gate", 13824, 5120),
    ("mistral-nemo-gate", 14336, 5120),
    ("synthetic-6144", 6144, 6144),
    ("starcoder2-15b-up", 24576, 6144),
    ("yi-34b-gate", 20480, 7168),
    ("llama3.2-3b-down", 3072, 8192),
    ("qwen2.5-1.5b-down", 1536, 8960),
    ("llama2-7b-down", 4096, 11008),
    ("qwen2.5-14b-down", 5120, 13824),
    ("qwen2.5-32b-down", 5120, 27648),
]
# (harness a:b:d types, graph dtype, graph dtypeB, bpe_d)
STRATA = {
    "f16": ("f16", "f16", "f16", "f16", "", 2),
    "bf16": ("bf16", "bf16", "bf16", "bf16", "", 2),
    "fp8": ("f8", "f8", "f32", "fp8", "", 4),
    "bf8": ("bf8", "bf8", "f32", "bf8", "", 4),
}
# The design (fixed before any measurement): f16 on every weight shape at four token counts
# (t16 memory, t128 memory, t128 transition, t512 transition), plus t2048 (compute) on every
# second shape and t64 (memory) on every fourth; fp8, bf16 and bf8 on subsets at the
# memory-band token counts (fp8 also at a transition one), so the low-bpe kernels the
# evaluation holds (fp8/bf8 rows) are represented.  K spans every k_band (1536..27648).
DESIGN = []
for i, (name, M, K) in enumerate(WEIGHTS):
    toks = [16, 128, 224, 448] + ([2048] if i % 2 == 0 else []) + ([64] if i % 4 == 1 else [])
    DESIGN += [(name, M, K, n, "f16") for n in toks]
for name, M, K in [WEIGHTS[i] for i in (0, 3, 6, 9, 12, 15)]:
    DESIGN += [(name, M, K, n, "fp8") for n in (16, 128, 448)]
for name, M, K in [WEIGHTS[i] for i in (2, 7, 10, 13)]:
    DESIGN += [(name, M, K, n, "bf16") for n in (16, 128)]
for name, M, K in [WEIGHTS[i] for i in (4, 8, 14)]:
    DESIGN += [(name, M, K, n, "bf8") for n in (16, 128)]

AMEND = os.path.join(PT, "data", "graph_mag_idset_amendments.csv")
# The amendment file is PINNED (codex-review-3 R8): its full sha256 at commit 00eec6548bf.  Any
# change (an extra valid ID, a dropped row, a changed reason) is refused by the reader itself.
AMEND_SHA = "3d63734870fb2ac89497bbae51de754bfcb01c2c94d207d359ad84d7c4cded6e"
AMEND_COLS = ["cell_id", "amendment", "decided", "reason"]
# A1 is mechanical: exactly the design cells that fail the pinned both-orientation weight check
# (used_problems), each with this reason.  verified_amendments() recomputes that set.
A1_REASON = ("weight (3072,8192) is the (N,K) pair of gfx950 feature-enable cell 1024x3072x8192 "
             "(data/feature_enable_*_gfx950.csv; not an evaluation row): fails the pinned "
             "both-orientation weight check of codex-review-3 R4")
A1_DECIDED = "2026-12-16 before any timing file was parsed"


class AmendmentRefused(ValueError):
    pass


def amendments():
    """cell_id -> (amendment, reason): cells removed from every ID statistic after the
    predeclaration, each by a mechanical rule decided before any timing file was parsed.
    Fails closed: a missing file, a digest other than AMEND_SHA, a header other than
    AMEND_COLS, a duplicate or an empty field is refused (AmendmentRefused), never {}."""
    if not os.path.exists(AMEND):
        raise AmendmentRefused(f"{AMEND}: amendment file missing (it is pinned, not optional)")
    with open(AMEND, "rb") as fh:
        raw = fh.read()
    got = hashlib.sha256(raw).hexdigest()
    if got != AMEND_SHA:
        raise AmendmentRefused(f"amendment file sha256 {got[:16]} is not the pinned "
                               f"{AMEND_SHA[:16]}")
    rd = csv.DictReader(io.StringIO(raw.decode()), strict=True)
    if rd.fieldnames != AMEND_COLS:
        raise AmendmentRefused(f"amendment header {rd.fieldnames} != {AMEND_COLS}")
    out = {}
    for r in rd:
        if None in r or None in r.values() or r["cell_id"] in out or \
                not all(r[c] for c in AMEND_COLS):
            raise AmendmentRefused(f"malformed amendment row {r}")
        out[r["cell_id"]] = (r["amendment"], r["reason"])
    return out


def mechanical_amendments(rs=None, used=None):
    """The cells the pinned disjointness rule removes (A1), recomputed: the design cells whose
    problem, weight pair or shape name occurs in the pinned history."""
    probs, weights, names, *_ = used if used is not None else used_problems()
    return {r["cell_id"] for r in (rs if rs is not None else rows())
            if (r["M"], r["N"], r["K"]) in probs or (r["M"], r["K"]) in weights or
            r["shape"] in names}


def verified_amendments(rs=None, used=None):
    """amendments() (pinned digest) AND equality with the recomputed mechanical set: the
    amended IDs must be exactly the cells the rule removes (not a superset, not a subset), each
    with amendment A1, the A1 decision note and the exact A1 reason."""
    amend = amendments()
    mech = mechanical_amendments(rs, used)
    if set(amend) != mech:
        raise AmendmentRefused(f"amended cells {sorted(set(amend) ^ mech)} differ from the "
                               f"mechanical set ({len(amend)} amended vs {len(mech)} removed)")
    bad = [c for c, (am, why) in amend.items() if am != "A1" or why != A1_REASON]
    if bad:
        raise AmendmentRefused(f"amendment or reason differs from A1 for {bad}")
    with open(AMEND) as fh:
        if any(r["decided"] != A1_DECIDED for r in csv.DictReader(fh)):
            raise AmendmentRefused("amendment decision note differs from A1")
    return amend


COLS = ["cell_id", "shape", "M", "N", "K", "batch", "a_type", "b_type", "d_type", "dtype",
        "dtypeB", "bpe_d", "layout", "rho", "rho_band", "token_band", "k_band"]


# ---- the historical inputs, pinned (codex-review-3 R4) ----------------------------------------
# Every csv under polymorphic-tensile/ in the pinned base, read with `git show`, never from the
# working tree.  The session's original base 6b6fb711d5e was rewritten to faae7cef967 and no
# longer exists on origin; it is repinned (session graph-mag-2, codex-review-3 R71-72) to
# d41ad64c59a, a commit on origin/polymorphic-tensile whose 185 csv files give the SAME
# manifest digest below (verified: `graph_mag_design.py --check`), so no frozen receipt changes.
BASE_REF = "d41ad64c59a8bee7b943154f76d23727a62d035e"
MANIFEST_SHA = "53a310956a8a906631e5b21690451c69332dccb5de296f2944231bfc259c4d77"
# (sha256 of the sorted "<path> <blob>" lines of those csvs: the pinned input list)
TRIPLES = (("M", "N", "K"), ("m", "n", "k"), ("N_out", "tokens", "K"), ("rows", "cols", "depth"))
# The ONLY rows allowed to carry no problem dimensions: file -> (marker column, marker value,
# placeholder that all three dimensions must hold).
AGGREGATE_ROWS = {
    "polymorphic-tensile/data/graph_edit_uso_gfx1201.csv": ("row_kind", {"POPULATION"}, ""),
    "polymorphic-tensile/data/su0_decisions_gfx1201.csv":
        ("scope", {"REGIME", "CLASS0", "COMPENSATION"}, "*"),        # decision rules, not problems
}
# Files keyed by another pinned file's rows: file -> (parent, key column, parent key columns).
_CODEX_KEYED = ("footprint-plan", "interval-plan", "overlap-plan", "paired-priors",
                "paired-regimes", "predictions", "recovery-bounds", "v3-prices")
DERIVED = {f"polymorphic-tensile/graph/codex/{n}.csv":
           ("polymorphic-tensile/graph/codex/measurements.csv", "key", ("study", "cell", "edit"))
           for n in _CODEX_KEYED}
# shape names that carry a token suffix or a run label around a base shape name
SHAPE_ALIAS = (re.compile(r"^(.+)-t\d+$"), re.compile(r"^llm_(.+)_M\d+_[A-Z0-9]+$"))
# Columns that can identify a weight shape; a file holding one must be classified or is refused.
IDENTITY = {"M", "K", "m", "k", "N_out", "rows", "cols", "depth", "shape", "problem", "key"}


class NotDisjoint(Exception):
    pass


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True,
                          cwd=os.path.dirname(PT)).stdout       # repo root: full paths


def pinned_csvs():
    """[(path, blob, rows, columns)] of the pinned tree; refuses an unreadable or empty file."""
    out = []
    for line in _git("ls-tree", "-r", BASE_REF, "--", "polymorphic-tensile").splitlines():
        meta, path = line.split("\t", 1)
        if not path.endswith(".csv"):
            continue
        blob = meta.split()[2]
        text = _git("cat-file", "blob", blob)
        rd = csv.DictReader(io.StringIO(text))
        if not rd.fieldnames:
            raise NotDisjoint(f"{path}: no header")
        out.append((path, blob, list(rd), list(rd.fieldnames)))
    if not out:
        raise NotDisjoint(f"no csv files at {BASE_REF}")
    return out


def manifest_sha(files):
    return hashlib.sha256("".join(f"{p} {b}\n" for p, b, _, _ in sorted(files)).encode()
                          ).hexdigest()


def _dims(row, cols):
    vals = [str(row.get(c, "")).strip() for c in cols]
    if all(re.fullmatch(r"[1-9]\d*", v) for v in vals):
        return tuple(int(v) for v in vals)
    return None


def used_problems():
    """Problems (M, N, K) and weight pairs used anywhere in the pinned tree, both axis
    orientations: a used (M, N, K) contributes (M, K) and (N, K) as weight pairs, so a weight
    reused with M and N swapped (e.g. hipblaslt-bench NN layout, tokens on M) is caught.
    Every csv is classified (TRIPLE, PROBLEM, DERIVED, SHAPE, or NO-IDENTITY) and every row of
    a classified file must resolve; anything else is refused (exit 1), never skipped."""
    files = pinned_csvs()
    probs, weights, names, cls = set(), set(), set(), collections.Counter()
    by_path = {p: (rows_, cols) for p, _, rows_, cols in files}
    shape_pairs = collections.defaultdict(set)

    orig = set()

    def add(t, where):
        if t is None:
            raise NotDisjoint(f"{where}: unparseable problem dimensions")
        M, N, K = t
        orig.add(t)
        probs.update({(M, N, K), (N, M, K)})
        weights.update({(M, K), (N, K)})
        return t
    pending = []
    for path, _, rows_, cols in files:
        trip = next((t for t in TRIPLES if all(c in cols for c in t)), None)
        if trip:
            cls["TRIPLE"] += 1
            agg = AGGREGATE_ROWS.get(path)
            for i, r in enumerate(rows_, start=2):
                d = _dims(r, trip)
                if d is None and agg and r.get(agg[0]) in agg[1] and \
                        all(str(r.get(c, "")).strip() == agg[2] for c in trip):
                    continue                            # an explicitly exempt aggregate row
                add(d, f"{path}:{i}")
                if "shape" in cols and r.get("shape"):
                    shape_pairs[r["shape"]].update({(d[0], d[2]), (d[1], d[2])})
                    names.add(r["shape"])
        else:
            pending.append((path, rows_, cols))
    for path, rows_, cols in pending:
        if path in DERIVED:
            parent, kcol, pcols = DERIVED[path]
            prow, pc = by_path[parent]
            trip = next(t for t in TRIPLES if all(c in pc for c in t))
            index = {"/".join(r[c] for c in pcols): r for r in prow}
            for i, r in enumerate(rows_, start=2):
                if r.get(kcol) not in index:
                    raise NotDisjoint(f"{path}:{i}: key {r.get(kcol)!r} not in {parent}")
                add(_dims(index[r[kcol]], trip), f"{path}:{i}")
            cls["DERIVED"] += 1
        elif "problem" in cols:
            for i, r in enumerate(rows_, start=2):
                f = str(r["problem"]).split("|")
                add(_dims(dict(zip("MNK", f[1:4])), "MNK") if len(f) == 5 else None,
                    f"{path}:{i}")
            cls["PROBLEM"] += 1
        elif "shape" in cols:
            cls["SHAPE"] += 1
        elif not IDENTITY & set(cols):
            cls["NO-IDENTITY"] += 1
            continue
        else:
            raise NotDisjoint(f"{path}: identity columns "
                              f"{sorted(IDENTITY & set(cols))} but no known convention")
        if "shape" in cols and path not in DERIVED and "problem" not in cols:
            for i, r in enumerate(rows_, start=2):
                name = r["shape"]
                base = name
                for rx in SHAPE_ALIAS:
                    m = rx.match(base)
                    if m and m[1] in shape_pairs:
                        base = m[1]
                if base not in shape_pairs:
                    raise NotDisjoint(f"{path}:{i}: shape {name!r} does not resolve to dimensions")
                weights.update(shape_pairs[base])
                names.update({name, base})
    cls["problems_as_recorded"] = len(orig)
    return probs, weights, names, cls, manifest_sha(files), len(files)


def rows():
    out = []
    for name, M, K, N, st in DESIGN:
        a, b, d, dt, dtb, bpe_d = STRATA[st]
        cell = {"arch": "gfx1201", "dtype": dt, "M": M, "N": N, "K": K, "batch": 1,
                "bpe_d": bpe_d}
        rg = gc.regime(cell)
        out.append({"cell_id": f"id-{st}-{M}x{N}x{K}", "shape": name, "M": M, "N": N, "K": K,
                    "batch": 1, "a_type": a, "b_type": b, "d_type": d, "dtype": dt,
                    "dtypeB": dtb, "bpe_d": bpe_d, "layout": "TN",
                    "rho": f"{rg['rho']:.4f}", "rho_band": gc.rho_band(rg["rho"]),
                    "token_band": rg["token_band"], "k_band": rg["k_band"]})
    return out


def render(rs):
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLS, lineterminator="\n")
    w.writeheader()
    for r in rs:
        w.writerow(r)
    return buf.getvalue()


def selftest():
    """used_problems() on synthetic pinned trees: each malformed input must be refused."""
    global pinned_csvs
    real = pinned_csvs
    T = "polymorphic-tensile/x/t.csv"
    good = [(T, "b", [{"M": "8", "N": "16", "K": "32", "shape": "s1"}], ["M", "N", "K", "shape"])]
    cases = [
        ("well-formed", good, None),
        ("bad dims", [(T, "b", [{"M": "8", "N": "", "K": "32"}], ["M", "N", "K"])], "unparseable"),
        ("wildcard dims", [(T, "b", [{"M": "*", "N": "*", "K": "*"}], ["M", "N", "K"])],
         "unparseable"),
        ("rows/cols/depth", [(T, "b", [{"rows": "8", "cols": "x", "depth": "32"}],
                              ["rows", "cols", "depth"])], "unparseable"),
        ("unknown identity", [(T, "b", [{"M": "8", "K": "3"}], ["M", "K"])], "no known convention"),
        ("unresolved shape", good + [("polymorphic-tensile/x/s.csv", "b", [{"shape": "zz"}],
                                      ["shape"])], "does not resolve"),
        ("bad problem key", [(T, "b", [{"problem": "gfx1201|8|16"}], ["problem"])],
         "unparseable"),
    ]
    bad = 0
    try:
        for name, files, expect in cases:
            pinned_csvs = (lambda f=files: f)
            try:
                probs, weights, *_ = used_problems()
                got = None
                if name == "well-formed" and not ((16, 8, 32) in probs and (16, 32) in weights):
                    got = "swapped orientation not recorded"
            except NotDisjoint as ex:
                got = str(ex)
            ok = (got is None) if expect is None else (got is not None and expect in got)
            bad += not ok
            print(f"  {'ok ' if ok else 'BAD'} {name}: {got or 'accepted (both orientations)'}")
    finally:
        pinned_csvs = real
    bad += selftest_amendments()
    print("selftest:", "all checks passed" if not bad else f"{bad} FAILED")
    sys.exit(1 if bad else 0)


def selftest_amendments():
    """amendments() and verified_amendments() on temporary copies of the pinned amendment file
    (codex-review-3 R8): only the pinned original passes; the real file is never written."""
    import shutil
    import tempfile
    global AMEND
    real = AMEND
    with open(real) as fh:
        original = fh.read()
    lines = original.splitlines(keepends=True)
    extra_valid = rows()[0]["cell_id"]
    cases = [
        ("original", original, None),
        ("missing file", None, "missing"),
        ("extra valid ID", original + f"{extra_valid},A1,{A1_DECIDED},\"{A1_REASON}\"\n", "pinned"),
        ("dropped row", "".join(lines[:-1]), "pinned"),
        ("duplicate row", original + lines[1], "pinned"),
        ("changed reason", original.replace("weight", "noise", 1), "pinned"),
        ("changed amendment", original.replace(",A1,", ",A2,", 1), "pinned"),
    ]
    used = used_problems()
    tmp = tempfile.mkdtemp(prefix="graph_mag_amend_selftest_")
    bad = 0
    try:
        AMEND = os.path.join(tmp, "graph_mag_idset_amendments.csv")
        for name, body, expect in cases:
            if os.path.exists(AMEND):
                os.remove(AMEND)
            if body is not None:
                with open(AMEND, "w") as fh:
                    fh.write(body)
            for fn in (amendments, lambda: verified_amendments(used=used)):
                try:
                    got = None if len(fn()) == 4 else "wrong count"
                except AmendmentRefused as ex:
                    got = str(ex)
                ok = (got is None) if expect is None else (got is not None and expect in got)
                bad += not ok
                print(f"  {'ok ' if ok else 'BAD'} amendments {name}: "
                      f"{got or 'accepted (4 cells, exact mechanical set)'}")
        # the structural layer alone (digest pin lifted): a superset, a subset or another
        # reason is still refused against the recomputed mechanical set
        global AMEND_SHA
        real_sha = AMEND_SHA
        try:
            for name, body, expect in cases[2:4] + cases[5:6]:
                with open(AMEND, "w") as fh:
                    fh.write(body)
                AMEND_SHA = hashlib.sha256(body.encode()).hexdigest()
                try:
                    verified_amendments(used=used)
                    got = None
                except AmendmentRefused as ex:
                    got = str(ex)
                ok = got is not None and ("mechanical" in got or "differs from A1" in got)
                bad += not ok
                print(f"  {'ok ' if ok else 'BAD'} amendments {name} (pin lifted): "
                      f"{got or 'ACCEPTED'}")
        finally:
            AMEND_SHA = real_sha
    finally:
        AMEND = real
        shutil.rmtree(tmp)
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        selftest()
    rs = rows()
    ids = [r["cell_id"] for r in rs]
    if len(set(ids)) != len(ids):
        sys.exit("duplicate cell ids")
    try:
        probs, weights, names, cls, man, n_files = used_problems()
        if MANIFEST_SHA is not None and man != MANIFEST_SHA:
            raise NotDisjoint(f"pinned inputs changed: manifest {man} != {MANIFEST_SHA}")
    except (NotDisjoint, subprocess.CalledProcessError) as ex:
        sys.exit(f"REFUSED: {ex}")
    bad = sorted(mechanical_amendments(rs, (probs, weights, names)), key=ids.index)
    try:
        amend = amendments()
    except AmendmentRefused as ex:
        sys.exit(f"REFUSED: {ex}")
    if set(amend) - set(ids):
        sys.exit(f"REFUSED: amendments name cells outside the design: {sorted(set(amend) - set(ids))}")
    if set(bad) - set(amend):
        sys.exit(f"NOT DISJOINT: {sorted(set(bad) - set(amend))}")
    try:                    # exact mechanical set and exact A1 text, not containment (R8)
        verified_amendments(rs, (probs, weights, names))
    except AmendmentRefused as ex:
        sys.exit(f"REFUSED: {ex}")
    for cid in bad:
        print(f"amended out ({amend[cid][0]}): {cid}")
    n_probs = len({tuple(sorted(p[:2])) + (p[2],) for p in probs})
    src = (f"{n_probs} problems (either axis order) / {len(weights)} weight pairs / {len(names)} "
           f"shape names in {n_files} csv files at {BASE_REF[:11]} ({dict(cls)}; manifest {man[:16]})")
    text = render(rs)
    if a.check:
        with open(a.out) as fh:
            if fh.read() != text:
                sys.exit(f"{a.out} differs from the predeclared design")
        print(f"{a.out}: matches the design; disjoint from {src}")
        return
    with open(a.out, "w") as fh:
        fh.write(text)
    print(f"wrote {a.out}: {len(rs)} cells, {len({(r['M'], r['N'], r['K']) for r in rs})} "
          f"problems; disjoint from {src}")
    for key in ("rho_band", "token_band", "k_band", "dtype"):
        print(key, dict(sorted(collections.Counter(r[key] for r in rs).items())))
    print("rho_band x token_band", dict(sorted(collections.Counter(
        (r["rho_band"], r["token_band"]) for r in rs).items())))


if __name__ == "__main__":
    main()
