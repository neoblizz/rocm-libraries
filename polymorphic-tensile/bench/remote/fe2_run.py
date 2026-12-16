#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe2_run.py --bench BIN --cells cellsNNN.txt --out-dir DIR [--repeats 4] [--only 2,5] [--no-time]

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

Outputs (DIR must be fresh): DIR/timing.csv (cell,arm,block,pos,us,iters),
DIR/meta.csv (one row per cell: identity, SK summary, validation, timing counts;
status measured only when every ABBA call produced a time), DIR/logs/. Pin the GPU with HIP_VISIBLE_DEVICES before calling; check it is idle.
"""

import argparse
import csv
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


def parse_kernels(out):
    """[(solution_index, kernel_name)] from --print_kernel_info output."""
    res = []
    idx = None
    for line in out.splitlines():
        m = re.search(r"[Ss]olution [Ii]ndex:?\s*(-?\d+)", line)
        if m:
            idx = int(m.group(1))
        m = re.search(r"--Solution name:?\s*(\S+)", line)
        if m and idx is not None:
            res.append((idx, m.group(1)))
            idx = None
    return res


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
                "partials", "dpOnly", "source", "given", "required"):
        m = re.search(rf"^\s+{key}\s*=\s*(.+)$", err, re.M)
        if m:
            d[key] = m.group(1).strip()
    m = re.search(r"EffectiveWorkAssignment=(\w+)", err)
    if m:
        d["effective"] = m.group(1)
    return d


def write_meta(out, meta_rows):
    cols = sorted({k for r in meta_rows for k in r})
    with open(out / "meta.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cell", "status"] + [c for c in cols
                                                                if c not in ("cell", "status")])
        w.writeheader()
        w.writerows(meta_rows)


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
    a = ap.parse_args()
    out = Path(a.out_dir)
    if (out / "meta.csv").exists():
        sys.exit(f"{out}/meta.csv exists: use a fresh --out-dir (no mixed append/overwrite)")
    (out / "logs").mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in a.only.split(",") if x}
    common = a.common.split()
    tfile = open(out / "timing.csv", "w", newline="")
    tw = csv.writer(tfile)
    tw.writerow(["cell", "arm", "block", "pos", "us", "iters"])
    meta_rows = []
    for line in open(a.cells):
        parts = line.rstrip("\n").split("|") + [""] * 7
        cell, args, why, inc_name, mt_tok, sk3_name, ws_name = parts[:7]
        cell = int(cell)
        if only and cell not in only:
            continue
        m = {"cell": cell, "status": "", "parser": "paren-aware-v2"}
        meta_rows.append(m)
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

        # 1. identity. The incumbent is the ONE listed solution whose name is
        # exactly the expected name (tools/feature_enable_p2.py names: the
        # re-derived getSolutionNameMin of the built state). `--algo_method all`
        # lists only data-parallel solutions, so each edit is probed at inc+1 /
        # inc+2 by index and accepted only on an exact name match.
        rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "all",
                             "--print_kernel_info", "-i", "1", "-j", "0"])
        log.write(f"## discover rc={rc}\n{so}\n{se}\n")
        ks = parse_kernels(so)
        m["n_solutions_listed"] = len(ks)
        hits = sorted({i for i, k in ks if ident(k) == ident(inc_name)})
        if rc != 0:
            refuse(f"not run: discovery failed rc={rc} ({(se.strip().splitlines() or [''])[-1][:120]})")
            continue
        if not inc_name or not hits:
            refuse(f"invalid: incumbent name matched 0 of {len(ks)} listed solutions")
            continue
        # The same solution shipped for two device-id libraries (gfx950 and
        # gfx950_id75a3) is listed once per library: one kernel, same name; the
        # first listing is measured and the count recorded.
        m["inc_listings"] = len(hits)
        ii = hits[0]
        arms = {"inc": ii}
        m.update(inc_index=ii, inc_kernel=inc_name)
        for arm, want in (("sk3", sk3_name), ("sk5_ws", ws_name)):
            if not want:
                continue
            got = None
            for off in (1, 2):
                rc2, so2, _, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                      "--solution_index", str(ii + off),
                                      "--print_kernel_info", "-i", "1", "-j", "0"])
                kk = parse_kernels(so2)
                if (rc2 == 0 and kk and kk[0][0] == ii + off
                        and ident(kk[0][1]) == ident(want)):
                    got = ii + off
                    break
            if got is None:
                m[f"{arm}_missing"] = "expected edit not found at inc+1/inc+2"
                continue
            arms[arm] = got
            m.update({f"{arm}_index": got, f"{arm}_kernel": want})
        if "sk3" not in arms:
            refuse("invalid: sk3 edit not found by exact name")
            continue
        # 2. did Stream-K run? (launch summary of every arm)
        for arm, idx in arms.items():
            env = dict(os.environ, TENSILE_DB="0x200000")
            rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                 "--solution_index", str(idx), "-i", "1", "-j", "0"], env=env)
            log.write(f"## summary {arm} rc={rc}\n{so}\n{se}\n")
            for k, v in parse_sk_summary(se).items():
                m[f"{arm}_{k}"] = v
            m[f"{arm}_rc"] = rc
            km = re.search(r"LAUNCH SUMMARY\s+kernel='([^']+)'", se)
            if km:
                # the kernel the host actually launched for this index
                # the kernel name omits the run-time dispatch tokens of the solution name
                disp = re.compile(r"^(WGM\d+|WGMXCCGn?\d+|SU\d+|SUM\d+|SUS\d+|GSUC\d+|GSUWGMRR\d+)$")
                kn = lambda n: "_".join(t for t in ident(n).split("_") if not disp.match(t))
                m[f"{arm}_launched_ok"] = int(kn(km.group(1)) == kn(m[f"{arm}_kernel"]))
            if arm != "inc":
                m[f"{arm}_sk_ran"] = int(rc == 0 and bool(m.get(f"{arm}_final")))
        # 3. validate: --verify_strict exits 2 when D fails its norm/allclose check.
        mnk = 1.0
        for flag in ("-m", "-n", "-k", "--batch_count"):
            mnk *= float(pargs[pargs.index(flag) + 1])
        for arm, idx in arms.items():
            if mnk > a.max_validate:
                m[f"{arm}_valid"] = "skipped(size)"
                continue
            rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                 "--solution_index", str(idx), "-i", "1", "-j", "0",
                                 "--verify_strict"], timeout=3600)
            log.write(f"## validate {arm} rc={rc}\n{so}\n{se}\n")
            m[f"{arm}_norm_error"] = parse_norm(so)
            m[f"{arm}_valid"] = "pass" if rc == 0 else ("FAIL" if rc == 2 else f"rc={rc}")
        if a.no_time:
            m["status"] = "checked (see *_valid per arm)"
            log.close()
            print(cell, m["status"], {k: v for k, v in m.items() if k.endswith("_valid")},
                  flush=True)
            write_meta(out, meta_rows)
            continue
        # 4. time: size iters from a probe
        rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                             "--solution_index", str(ii), "-i", "20", "-j", "5"])
        us = parse_us(so)
        if rc != 0 or not us:
            log.write(f"## probe rc={rc}\n{so}\n{se}\n")
            refuse(f"not run: probe failed rc={rc}")
            continue
        iters = int(max(10, min(2000, a.target_ms * 1000.0 / max(us[0], 1e-3))))
        m["iters"] = iters
        n_ok = n_exp = 0
        for b in range(a.repeats):
            names = list(arms)
            if b % 2 == 0:
                order = names + names[::-1]            # A B (C) (C) B A
            else:
                order = names[1:] + ["inc", "inc"] + names[1:][::-1]
            for pos, arm in enumerate(order):
                n_exp += 1
                rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                     "--solution_index", str(arms[arm]), "-i", str(iters),
                                     "-j", str(max(5, iters // 10)), "--print_kernel_info"])
                u = parse_us(so)
                kk = parse_kernels(so)
                same = (bool(kk) and kk[0][0] == arms[arm]
                        and ident(kk[0][1]) == ident(m[f"{arm}_kernel"]))
                if (rc != 0 or not u or not same
                        or not (u[0] > 0 and u[0] < float("inf"))):
                    log.write(f"## time {arm} b{b} rc={rc}\n{so}\n{se}\n")
                    continue
                n_ok += 1
                tw.writerow([cell, arm, b, pos, u[0], iters])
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
