#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe2_run.py --bench BIN --cells cellsNNN.txt --out-dir DIR [--repeats 4] [--only 2,5] [--no-time] [--env K=V ...]

Guarded short checks for feature-enable phase 2 (notes/feature-enable.md section 11),
run ON the remote GPU node against a scoped hipBLASLt build (fe2_build.sh). For each
cell (one line `cell|args|skip reason|inc name|MT|sk3 name|sk5_ws name` from
tools/feature_enable_p2.py benchargs --names):

  1. identity   the incumbent is the single listed solution whose name equals the
                expected built name EXACTLY; each edit is probed at inc+1/inc+2
                and accepted only on an exact name match. Otherwise the cell is
                refused as invalid (never substituted).
  2. ran?       one launch per arm with TENSILE_DB=0x200000: the Stream-K launch
                summary (selected/final grid, skTiles, partials, dpOnly). A Stream-K
                arm with dpOnly or final grid == tiles is recorded as such, so a
                silent fallback can never pass for a measured Stream-K result.
  3. validate   each arm once with --verify_strict (CPU reference; exit 2 on a
                failed check) when M*N*K*B <= --max-validate, else skipped(size).
  4. time       ABBA / BAAB blocks, --repeats blocks, each call a hipblaslt-bench
                run of `iters` launches sized to ~--target-ms. One us per call.

Outputs (DIR must be fresh): DIR/timing.csv (cell,arm,block,pos,us,iters,index,uid),
DIR/meta.csv (one row per cell: identity, SK summary, validation, timing counts;
status measured only when every ABBA call produced a time), DIR/logs/. Pin the GPU with HIP_VISIBLE_DEVICES before calling; check it is idle.

Fail closed (feature-enable phase 3; codex-review round 33's eight accepted mocks):
  * every call whose output is used must print exactly ONE result row and exactly
    ONE solution listing whose index, name and UID equal the ones the identity
    step recorded for that arm; a UID is required (hipblaslt-bench prints it);
  * the Stream-K launch summary must be the only one in the call and report an
    explicit dpOnly (yes/no) and integer grids; sk_ran needs final > 0;
  * a timing slot failing any check is dropped (logged), so the cell is
    'incomplete', never 'measured'.
Cells file: `cell|args|skip reason|inc name|MT|sk3 name|sk5_ws name[|arm=name ...]`;
extra edits (e.g. sk4=..., sk4_ws=...) are probed at inc+1 .. inc+N by exact name.
--env K=V (repeatable) is set for every bench call and recorded in meta.csv.
"""

import argparse
import csv
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

def ident(name):
    """Solution name for identity comparison. Drops the K<n> token: create-library
    sets a transient state["Kernel"]=True (CompactSolution.getKernels) that leaks
    into some solution names as K1, so a stored or re-derived name and the run-time
    name can differ by that token alone. It encodes no kernel parameter."""
    return "_".join(t for t in name.split("_") if not re.fullmatch(r"K\d", t))


def run(cmd, env=None, timeout=900):
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout)
    return p.returncode, p.stdout, p.stderr, time.time() - t0


def parse_listings(out):
    """[{index, uid, name, kernel}] for every solution listing of --print_kernel_info
    output (argument_model.hpp prints index, UID when nonzero, name, kernel name)."""
    res, cur = [], None
    for line in out.splitlines():
        m = re.search(r"[Ss]olution [Ii]ndex:?\s*(-?\d+)", line)
        if m:
            cur = {"index": int(m.group(1)), "uid": "", "name": "", "kernel": ""}
            res.append(cur)
            continue
        if cur is None:
            continue
        for key, pat in (("uid", r"--Solution UID:?\s*(\S+)"),
                         ("name", r"--Solution name:?\s*(\S+)"),
                         ("kernel", r"--kernel name:?\s*(\S+)")):
            m = re.search(pat, line)
            if m and not cur[key]:
                cur[key] = m.group(1)
    return res


def parse_kernels(out):
    """[(solution_index, solution_name)] from --print_kernel_info output."""
    return [(r["index"], r["name"]) for r in parse_listings(out) if r["name"]]


def check_listing(rc, out, want):
    """'' when the call exited 0 and printed exactly one solution listing equal to
    want = {index, name, uid} (a UID is required); else the reason."""
    if rc != 0:
        return f"rc={rc}"
    ls = parse_listings(out)
    if len(ls) != 1:
        return f"{len(ls)} solution listings"
    got = ls[0]
    if got["index"] != want["index"]:
        return f"index {got['index']} != {want['index']}"
    if ident(got["name"]) != ident(want["name"]):
        return "solution name differs"
    if not want.get("uid") or got["uid"] != want["uid"]:
        return f"UID {got['uid'] or 'missing'} != {want.get('uid') or 'missing'}"
    return ""


def check_call(rc, out, want):
    """(us, '') when the call printed exactly one result row with a positive finite
    `us` and exactly one listing equal to want = {index, name, uid}; else
    (None, reason). Fail closed: a missing UID, a second row or listing, another
    index, name or UID all reject the call."""
    if rc != 0:
        return None, f"rc={rc}"
    rows = parse_rows(out)
    if len(rows) != 1:
        return None, f"{len(rows)} result rows"
    try:
        us = float(rows[0]["us"])
    except (KeyError, ValueError):
        return None, "unparsed us"
    if not (0 < us < float("inf")):
        return None, f"us={us}"
    why = check_listing(rc, out, want)
    return (None, why) if why else (us, "")


def _int(v):
    try:
        return int(str(v).split()[0])
    except (TypeError, ValueError, IndexError):
        return None


def split_csv(line):
    """Split a hipblaslt-bench result row on commas OUTSIDE parentheses: complex
    scalars print as `(1,0)`, and a plain split shifts every later column (the
    `us` column then reads hipblaslt-Gflops)."""
    cols, depth, cur = [], 0, []
    for ch in line:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            cols.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    cols.append("".join(cur).strip())
    return cols


def parse_rows(out):
    """[{column: value}] for every result row; a row must have exactly as many
    fields as its header, else it is dropped."""
    hdr, rows = None, []
    for line in out.splitlines():
        s = line.strip()
        if "hipblaslt-Gflops" in s:
            h = split_csv(s.split("]:")[-1])
            hdr = h if "us" in h else None
            continue
        if hdr and s and not s.startswith("["):
            cols = split_csv(s)
            if len(cols) == len(hdr):
                rows.append(dict(zip(hdr, cols)))
            hdr = None
    return rows


def parse_us(out):
    """The `us` column of the hipblaslt-bench result row(s)."""
    vals = []
    for r in parse_rows(out):
        try:
            vals.append(float(r["us"]))
        except (KeyError, ValueError):
            pass
    return vals


def parse_norm(out):
    for r in parse_rows(out):
        if "norm_error" in r:
            return r["norm_error"]
    return "?"


def parse_sk_summary(err):
    d = {}
    for key in ("selected", "final", "changedBy", "tiles", "skTiles", "skSplit",
                "partials", "dpOnly", "source", "given", "required", "reduction",
                "isDynamic", "totalItems", "numQueues", "workQueues", "stealing"):
        m = re.search(rf"^\s+{key}\s*=\s*(.+)$", err, re.M)
        if m:
            d[key] = m.group(1).strip()
    m = re.search(r"EffectiveWorkAssignment=(\w+)", err)
    if m:
        d["effective"] = m.group(1)
    m = re.search(r"\bWorkAssignment=(\w+)", err)
    if m:
        d["requested"] = m.group(1)
    d["n_summaries"] = len(re.findall(r"LAUNCH SUMMARY", err))
    return d


def write_meta(out, meta_rows):
    cols = sorted({k for r in meta_rows for k in r})
    with open(out / "meta.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cell", "status"] + [c for c in cols
                                                                if c not in ("cell", "status")])
        w.writeheader()
        w.writerows(meta_rows)


ARM_LABEL = re.compile(r"^[a-z][a-z0-9_]*$")


def parse_cell_line(line):
    """(cell, args, why, inc_name, mt, [(arm, name)], error)."""
    raw = line.rstrip("\n").split("|")
    fixed = (raw + [""] * 7)[:7]
    cell, args, why, inc_name, mt_tok, sk3_name, ws_name = fixed
    edits = [("sk3", sk3_name), ("sk5_ws", ws_name)]
    err = ""
    for x in raw[7:]:
        if not x.strip():
            continue
        arm, eq, name = x.partition("=")
        if not eq or not ARM_LABEL.match(arm) or not name:
            err = f"malformed edit column {x[:40]!r}"
            continue
        edits.append((arm, name))
    edits = [(a_, n_) for a_, n_ in edits if n_]
    labels = [a_ for a_, _ in edits]
    if len(set(labels)) != len(labels) or "inc" in labels:
        err = "duplicate or reserved arm label"
    return int(cell), args, why, inc_name, mt_tok, edits, err


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--cells", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--repeats", type=int, default=4)
    ap.add_argument("--target-ms", type=float, default=60.0)
    ap.add_argument("--max-validate", type=float, default=2e12,
                    help="largest M*N*K*B validated against the CPU reference")
    ap.add_argument("--only", default="")
    ap.add_argument("--no-time", action="store_true",
                    help="discover, summarize and validate only (no timing blocks)")
    ap.add_argument("--common", default="--rotating 512 --workspace 134217728",
                    help="extra hipblaslt-bench args for every call")
    ap.add_argument("--env", action="append", default=[],
                    help="K=V set for every bench call (recorded in meta.csv)")
    a = ap.parse_args()
    out = Path(a.out_dir)
    if (out / "meta.csv").exists():
        sys.exit(f"{out}/meta.csv exists: use a fresh --out-dir (no mixed append/overwrite)")
    extra_env = {}
    for kv in a.env:
        k, eq, v = kv.partition("=")
        if not eq or not k:
            sys.exit(f"--env {kv!r}: expected K=V")
        extra_env[k] = v
    # None (inherit) unless --env asks for more: the same environment either way
    base_env = dict(os.environ, **extra_env) if extra_env else None
    (out / "logs").mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in a.only.split(",") if x}
    common = a.common.split()
    tfile = open(out / "timing.csv", "w", newline="")
    tw = csv.writer(tfile)
    tw.writerow(["cell", "arm", "block", "pos", "us", "iters", "index", "uid"])
    meta_rows = []
    for line in open(a.cells):
        if not line.strip():
            continue
        cell, args, why, inc_name, mt_tok, edits, perr = parse_cell_line(line)
        if only and cell not in only:
            continue
        m = {"cell": cell, "status": "", "parser": "paren-aware-v2", "guard": "fail-closed-v3",
             "env": " ".join(f"{k}={v}" for k, v in sorted(extra_env.items())),
             "common": a.common}
        meta_rows.append(m)
        if perr:
            m["status"] = "invalid: " + perr
            write_meta(out, meta_rows)
            continue
        if not args:
            m["status"] = "not run: " + why
            write_meta(out, meta_rows)
            continue
        pargs = args.split()
        log = open(out / "logs" / f"cell{cell}.log", "w")

        def refuse(msg):
            m["status"] = msg
            log.write(f"## {msg}\n")
            log.close()
            print(cell, msg, flush=True)
            write_meta(out, meta_rows)

        def bench(idx, *extra, env=None, timeout=900):
            return run([a.bench, *pargs, *common, "--algo_method", "index",
                        "--solution_index", str(idx), *extra],
                       env=env if env is not None else base_env, timeout=timeout)

        # 1. identity. The incumbent is the ONE listed solution whose name is
        # exactly the expected name (tools/feature_enable_p2.py names: the
        # re-derived getSolutionNameMin of the built state); its UID is recorded.
        # `--algo_method all` lists only data-parallel solutions, so each edit is
        # probed at inc+1 .. inc+N by index and accepted only on an exact name
        # match in a single listing that carries a UID.
        rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "all",
                             "--print_kernel_info", "-i", "1", "-j", "0"], env=base_env)
        log.write(f"## discover rc={rc}\n{so}\n{se}\n")
        ls = parse_listings(so)
        m["n_solutions_listed"] = len(ls)
        if rc != 0:
            refuse(f"not run: discovery failed rc={rc} ({(se.strip().splitlines() or [''])[-1][:120]})")
            continue
        hits = [x for x in ls if ident(x["name"]) == ident(inc_name)]
        if not inc_name or not hits:
            refuse(f"invalid: incumbent name matched 0 of {len(ls)} listed solutions")
            continue
        # The same solution shipped for two device-id libraries (gfx950 and
        # gfx950_id75a3) is listed once per library: one kernel, same name; the
        # first listing is measured and the count recorded.
        m["inc_listings"] = len(hits)
        ii = min(x["index"] for x in hits)
        uids = {x["uid"] for x in hits if x["index"] == ii}
        if len(uids) != 1 or "" in uids:
            refuse("invalid: incumbent UID missing or inconsistent")
            continue
        arms = {"inc": {"index": ii, "name": inc_name, "uid": uids.pop()}}
        m.update(inc_index=ii, inc_kernel=inc_name, inc_uid=arms["inc"]["uid"])
        used = {ii}
        for arm, want in edits:
            got = None
            for off in range(1, max(2, len(edits)) + 1):
                if ii + off in used:
                    continue
                rc2, so2, _, _ = bench(ii + off, "--print_kernel_info", "-i", "1", "-j", "0")
                kk = parse_listings(so2)
                if (rc2 == 0 and len(kk) == 1 and kk[0]["index"] == ii + off
                        and ident(kk[0]["name"]) == ident(want) and kk[0]["uid"]):
                    got = {"index": ii + off, "name": want, "uid": kk[0]["uid"]}
                    break
            if got is None:
                m[f"{arm}_missing"] = f"expected edit not found at inc+1..inc+{max(2, len(edits))}"
                continue
            used.add(got["index"])
            arms[arm] = got
            m.update({f"{arm}_index": got["index"], f"{arm}_kernel": want,
                      f"{arm}_uid": got["uid"]})
        if len(arms) == 1 or (any(e == "sk3" for e, _ in edits) and "sk3" not in arms):
            refuse("invalid: an edit was not found by exact name")
            continue
        if len({r["uid"] for r in arms.values()}) != len(arms):
            refuse("invalid: two arms share a UID")
            continue
        # 2. did Stream-K run? (launch summary of every arm, in a call whose
        # single listing is the arm's index, name and UID)
        for arm, rec in arms.items():
            env = dict(base_env or os.environ, TENSILE_DB="0x200000")
            rc, so, se, _ = bench(rec["index"], "--print_kernel_info", "-i", "1", "-j", "0", env=env)
            log.write(f"## summary {arm} rc={rc}\n{so}\n{se}\n")
            why = check_listing(rc, so, rec)
            m[f"{arm}_probe_ok"] = int(not why)
            if why:
                m[f"{arm}_probe_why"] = why
            for k, v in parse_sk_summary(se).items():
                m[f"{arm}_{k}"] = v
            m[f"{arm}_rc"] = rc
            km = re.findall(r"LAUNCH SUMMARY\s+kernel='([^']+)'", se)
            if len(km) == 1:
                # the kernel the host actually launched for this index
                # the kernel name omits the run-time dispatch tokens of the solution name
                disp = re.compile(r"^(WGM\d+|WGMXCCGn?\d+|SU\d+|SUM\d+|SUS\d+|GSUC\d+|GSUWGMRR\d+)$")
                kn = lambda n: "_".join(t for t in ident(n).split("_") if not disp.match(t))
                m[f"{arm}_launched_ok"] = int(kn(km[0]) == kn(rec["name"]))
            if arm != "inc":
                fin = _int(m.get(f"{arm}_final"))
                m[f"{arm}_sk_ran"] = int(rc == 0 and not why and len(km) == 1
                                         and m.get(f"{arm}_n_summaries") == 1
                                         and fin is not None and fin > 0
                                         and m.get(f"{arm}_dpOnly") in ("yes", "no"))
        # 3. validate: --verify_strict exits 2 when D fails its norm/allclose check.
        mnk = 1.0
        for flag in ("-m", "-n", "-k", "--batch_count"):
            mnk *= float(pargs[pargs.index(flag) + 1])
        for arm, rec in arms.items():
            if mnk > a.max_validate:
                m[f"{arm}_valid"] = "skipped(size)"
                continue
            rc, so, se, _ = bench(rec["index"], "-i", "1", "-j", "0", "--verify_strict",
                                  "--print_kernel_info", timeout=3600)
            log.write(f"## validate {arm} rc={rc}\n{so}\n{se}\n")
            m[f"{arm}_norm_error"] = parse_norm(so)
            us, why = check_call(0 if rc in (0, 2) else rc, so, rec)
            try:
                finite = math.isfinite(float(m[f"{arm}_norm_error"]))
            except ValueError:
                finite = False
            if rc == 2:
                m[f"{arm}_valid"] = "FAIL"
            elif rc == 0 and us is not None and finite:
                m[f"{arm}_valid"] = "pass"
            else:
                m[f"{arm}_valid"] = f"rc={rc}" if rc else f"invalid output ({why or 'norm'})"
        if a.no_time:
            m["status"] = "checked (see *_valid per arm)"
            log.close()
            print(cell, m["status"], {k: v for k, v in m.items() if k.endswith("_valid")},
                  flush=True)
            write_meta(out, meta_rows)
            continue
        # 4. time: size iters from a probe
        rc, so, se, _ = bench(ii, "-i", "20", "-j", "5", "--print_kernel_info")
        us, why = check_call(rc, so, arms["inc"])
        if us is None:
            log.write(f"## probe rc={rc} ({why})\n{so}\n{se}\n")
            refuse(f"not run: probe failed ({why})")
            continue
        iters = int(max(10, min(2000, a.target_ms * 1000.0 / max(us, 1e-3))))
        m["iters"] = iters
        n_ok = n_exp = 0
        names = list(arms)
        for b in range(a.repeats):
            if b % 2 == 0:
                order = names + names[::-1]            # A B (C) (C) B A
            else:
                order = names[1:] + ["inc", "inc"] + names[1:][::-1]
            for pos, arm in enumerate(order):
                n_exp += 1
                rc, so, se, _ = bench(arms[arm]["index"], "-i", str(iters),
                                      "-j", str(max(5, iters // 10)), "--print_kernel_info")
                u, why = check_call(rc, so, arms[arm])
                if u is None:
                    log.write(f"## time {arm} b{b} p{pos} rejected: {why}\n{so}\n{se}\n")
                    continue
                n_ok += 1
                tw.writerow([cell, arm, b, pos, u, iters, arms[arm]["index"], arms[arm]["uid"]])
                tfile.flush()
                time.sleep(0.2)
        m.update(n_timings=n_ok, n_timings_expected=n_exp, repeats=a.repeats,
                 arms=" ".join(arms))
        m["status"] = "measured" if n_ok == n_exp else f"incomplete {n_ok}/{n_exp}"
        log.close()
        print(cell, m["status"], m.get("sk3_final"), m.get("sk3_dpOnly"), flush=True)
        write_meta(out, meta_rows)
    write_meta(out, meta_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
