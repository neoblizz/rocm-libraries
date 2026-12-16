#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe2_run.py --bench BIN --cells benchNNN.txt --out-dir DIR [--repeats 4] [--only 2,5]

Guarded short checks for feature-enable phase 2 (notes/feature-enable.md section 11),
run ON the remote GPU node against a scoped hipBLASLt build (fe2_build.sh). For each
cell (one line `cell|<hipblaslt-bench problem args>|<skip reason>` from
tools/feature_enable_p2.py benchargs):

  1. discover   --algo_method all --print_kernel_info: the solution indices of the
                incumbent (no TPSSK token) and its Stream-K edit (TPSSK + WASG),
                matched by kernel-name tokens: the edit must differ from the
                incumbent ONLY in policy/GSU tokens, else the cell is refused.
  2. ran?       one launch per arm with TENSILE_DB=0x200000: the Stream-K launch
                summary (selected/final grid, skTiles, partials, dpOnly). A Stream-K
                arm with dpOnly or final grid == tiles is recorded as such, so a
                silent fallback can never pass for a measured Stream-K result.
  3. validate   each arm once with -v (CPU reference) when M*N*K*B <= --max-validate.
  4. time       ABBA / BAAB blocks, --repeats blocks, each call a hipblaslt-bench
                run of `iters` launches sized to ~--target-ms. One us per call.

Outputs: DIR/timing.csv (cell,arm,block,pos,us), DIR/meta.csv (one row per cell),
DIR/logs/. Pin the GPU with HIP_VISIBLE_DEVICES before calling; check it is idle.
"""

import argparse
import csv
import os
import re
import subprocess
import sys
import time
from pathlib import Path

POLICY_TOKENS = re.compile(r"^(GSU\d+|GSUn\d+|GSUAMB|GSUASB|GSUAMBSK|GSUAMBSKC|GSUC\d+|"
                           r"GSUWGMRR\d+|TPS\w+|WASG|WAH|WAD\w*|WQS\d|PXCCM\d+|"
                           r"SKFTR\d+|SKXCCM\d+)$")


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


def parse_us(out):
    """The `us` column of the hipblaslt-bench CSV result line(s)."""
    hdr = None
    vals = []
    for line in out.splitlines():
        s = line.strip()
        if "hipblaslt-Gflops" in s and "us" in s:
            hdr = [h.strip() for h in s.split("]:")[-1].split(",")]
            continue
        if hdr and s and not s.startswith("[") and s.count(",") >= len(hdr) - 1:
            cols = [c.strip() for c in s.split(",")]
            try:
                vals.append(float(cols[hdr.index("us")]))
            except (ValueError, IndexError):
                pass
            hdr = None
    return vals


def parse_norm(out):
    m = re.findall(r"norm_error[^\n]*\n([^\n]+)", out)
    hdr = None
    for line in out.splitlines():
        s = line.strip()
        if "norm_error" in s:
            hdr = [h.strip() for h in s.split("]:")[-1].split(",")]
            continue
        if hdr and s:
            cols = [c.strip() for c in s.split(",")]
            if len(cols) == len(hdr):
                return cols[hdr.index("norm_error")]
    return "?" if not m else m[0]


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--cells", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--repeats", type=int, default=4)
    ap.add_argument("--target-ms", type=float, default=60.0)
    ap.add_argument("--max-validate", type=float, default=4e11)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-time", action="store_true",
                    help="discover, summarize and validate only (no timing blocks)")
    ap.add_argument("--common", default="--rotating 512 --workspace 134217728",
                    help="extra hipblaslt-bench args for every call")
    a = ap.parse_args()
    out = Path(a.out_dir)
    (out / "logs").mkdir(parents=True, exist_ok=True)
    only = {int(x) for x in a.only.split(",") if x}
    common = a.common.split()
    tfile = open(out / "timing.csv", "a", newline="")
    tw = csv.writer(tfile)
    if tfile.tell() == 0:
        tw.writerow(["cell", "arm", "block", "pos", "us", "iters"])
    meta_rows = []
    for line in open(a.cells):
        parts = line.rstrip("\n").split("|")
        cell, args, why = parts[0], parts[1], parts[2]
        expected = parts[3] if len(parts) > 3 else ""
        mt_tok = parts[4] if len(parts) > 4 else ""
        cell = int(cell)
        if only and cell not in only:
            continue
        m = {"cell": cell, "status": ""}
        meta_rows.append(m)
        if not args:
            m["status"] = "not run: " + why
            continue
        pargs = args.split()
        log = open(out / "logs" / f"cell{cell}.log", "w")
        # 1. discover. `--algo_method all` lists only the data-parallel
        # solutions of the problem type; the scoped YAML places each edit right
        # after its incumbent, so the edits are probed at inc+1 (sk3) and inc+2
        # (sk5_ws) by index and accepted only if their name differs from the
        # incumbent's by policy/GSU tokens alone and contains the edit's tokens.
        rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "all",
                             "--print_kernel_info", "-i", "1", "-j", "0"])
        log.write(f"## discover rc={rc}\n{so}\n{se}\n")
        ks = list(dict(parse_kernels(so)).items())
        m["n_solutions_listed"] = len(ks)
        want = set(expected.split("_")) if expected else set()
        cands = [(i, k) for i, k in ks if mt_tok and f"_{mt_tok}_" in f"_{k}_"]
        cands.sort(key=lambda ik: -len(want & set(ik[1].split("_"))))
        arms = None
        for ii, ik in cands:
            found = {}
            for arm, off, need in (("sk3", 1, ("TPSSK", "WASG")),
                                   ("sk5_ws", 2, ("TPSSK", "WAH", "WQS1"))):
                rc2, so2, se2, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                        "--solution_index", str(ii + off),
                                        "--print_kernel_info", "-i", "1", "-j", "0"])
                kk = parse_kernels(so2)
                if rc2 != 0 or not kk:
                    continue
                sk_ = kk[0][1]
                diff = set(ik.split("_")) ^ set(sk_.split("_"))
                if (diff and all(POLICY_TOKENS.match(t) for t in diff)
                        and all(t in sk_.split("_") for t in need)):
                    found[arm] = (ii + off, sk_, " ".join(sorted(diff)))
            if "sk3" in found:
                arms = {"inc": ii}
                m.update(inc_index=ii, inc_kernel=ik)
                for arm, (si, sk_, diff) in found.items():
                    arms[arm] = si
                    m.update({f"{arm}_index": si, f"{arm}_kernel": sk_,
                              f"{arm}_name_diff": diff})
                break
        if not arms:
            m["status"] = (f"not run: incumbent/edit pair not found among {len(ks)} "
                           f"listed solutions ({len(cands)} with {mt_tok})")
            log.close()
            print(cell, m["status"], flush=True)
            continue
        ii = arms["inc"]
        # 2. did Stream-K run?
        for arm, idx in arms.items():
            env = dict(os.environ, TENSILE_DB="0x200000")
            rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                 "--solution_index", str(idx), "-i", "1", "-j", "0"], env=env)
            log.write(f"## summary {arm} rc={rc}\n{so}\n{se}\n")
            d = parse_sk_summary(se)
            for k, v in d.items():
                m[f"{arm}_{k}"] = v
            m[f"{arm}_rc"] = rc
        # 3. validate
        mnk = 1.0
        for flag in ("-m", "-n", "-k", "--batch_count"):
            mnk *= float(pargs[pargs.index(flag) + 1])
        for arm, idx in arms.items():
            if mnk > a.max_validate:
                m[f"{arm}_norm_error"] = "skipped(size)"
                continue
            rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                 "--solution_index", str(idx), "-i", "1", "-j", "0",
                                 "-v"], timeout=3600)
            log.write(f"## validate {arm} rc={rc}\n{so}\n{se}\n")
            m[f"{arm}_norm_error"] = parse_norm(so) if rc == 0 else f"rc={rc}"
        if a.no_time:
            m["status"] = "validated"
            log.close()
            print(cell, m["status"], m.get("inc_norm_error"), m.get("sk3_norm_error"), flush=True)
            continue
        # 4. time: size iters from a probe
        rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                             "--solution_index", str(ii), "-i", "20", "-j", "5"])
        us = parse_us(so)
        if rc != 0 or not us:
            m["status"] = f"not run: probe failed rc={rc}"
            log.write(f"## probe rc={rc}\n{so}\n{se}\n")
            log.close()
            print(cell, m["status"], flush=True)
            continue
        iters = int(max(10, min(2000, a.target_ms * 1000.0 / max(us[0], 1e-3))))
        m["iters"] = iters
        for b in range(a.repeats):
            names = list(arms)
            if b % 2 == 0:
                order = names + names[::-1]            # A B (C) (C) B A
            else:
                order = names[1:] + ["inc", "inc"] + names[1:][::-1]
            for pos, arm in enumerate(order):
                rc, so, se, _ = run([a.bench, *pargs, *common, "--algo_method", "index",
                                     "--solution_index", str(arms[arm]), "-i", str(iters),
                                     "-j", str(max(5, iters // 10))])
                u = parse_us(so)
                if rc != 0 or not u:
                    log.write(f"## time {arm} b{b} rc={rc}\n{so}\n{se}\n")
                    continue
                tw.writerow([cell, arm, b, pos, u[0], iters])
                tfile.flush()
                time.sleep(0.2)
        m["status"] = "measured"
        log.close()
        print(cell, m["status"], m.get("sk3_final"), m.get("sk3_dpOnly"), flush=True)
        cols = sorted({k for r in meta_rows for k in r})
        with open(out / "meta.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["cell", "status"] + [c for c in cols
                                                                    if c not in ("cell", "status")])
            w.writeheader()
            w.writerows(meta_rows)
    cols = sorted({k for r in meta_rows for k in r})
    with open(out / "meta.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["cell", "status"] + [c for c in cols
                                                                if c not in ("cell", "status")])
        w.writeheader()
        w.writerows(meta_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
