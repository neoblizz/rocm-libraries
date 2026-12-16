#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe3_xcc.py --bench BIN --args "BENCH ARGS" --meta RUN/meta.csv [--cell C] --arm NAME:INDEX:UID [--arm ...] --cap G [--cap ...] --out-dir DIR [--counter SQ_INSTS_MFMA] [--cus 304] [--offline [--legacy]]

Device-side count of the work each XCD did in one launch (feature-enable phase 3,
notes/feature-enable.md section 12): rocprofv3 collects one SQ counter selected per
XCC (rocprofiler-sdk derived counters, DIMENSION_XCC) plus SQ_WAVES per XCC, for
each arm and each TENSILE_PERSISTENT_MAX_CUS cap. One bench call (-i 1 -j 0) per (cap, arm).

Fail closed (profiler contract v8, reviewer rounds 50 and 65). The whole requested frame (caps x arms,
in order) is verified before any row is printed. On any problem nothing is printed on stdout and
the exit code is 1. Per call:
  * pins: NAME:INDEX:UID must equal the fe2_run meta row: decimal index, well-formed nonzero 64-bit
    UID, the full kernel symbol, validation 'pass';
  * bench log: return code 0 (recorded as a final '## fe3 rc=N' line), exactly one listing whose
    index, UID and kernel symbol equal the pins, exactly one result row whose problem fields equal
    the request and whose host 'us' is finite and positive, no failure text, no profiler error line
    other than 'Opened result file';
  * counter CSV: exactly one file, well-formed rows, positive integer Dispatch_Ids. Every kernel
    besides the pin is a known side kernel (runtime copy/fill, operand init, swizzle pre-pass) or
    at most one PostGSU helper dispatched after the GEMM; any other kernel, Cijk or not, refuses.
    The GEMM (Kernel_Name == pinned symbol) is exactly one dispatch on one agent and queue (shared
    by its helper) with each of the 16 counters exactly once, finite, non-negative and integral.
    It has one Grid_Size and one Workgroup_Size; the workgroup is the symbol's _WG product and the
    workgroup count equals the bound grid:
      - Stream-K arm at the timed run's cap: the timed launch's final grid (meta);
      - DynamicWorkQueue arm at another cap G <= --cus: min(final, G) for an uncapped timed run,
        or min(totalItems, G) for whole tiles (StreamK.cpp:Dynamic::residentGrid, d.grid);
      - non-persistent arm: a positive multiple (GSU) of the output tiles from the symbol's
        MacroTile and the request.
    SQ_WAVES summed over the XCCs equals workgroups x waves per workgroup.
  * the counter YAML in the out dir is exactly the one this script writes for --counter/--arch.
--offline re-verifies an existing out dir without running anything. --legacy accepts logs
written before the rc line existed; the return code is then unchecked, everything else is still
checked. CSV on stdout, one row per (cap, arm): cap, arm, index, uid, dispatch, wgs, symbol,
counter per XCC, waves per XCC. Run on the GPU node with HIP_VISIBLE_DEVICES set.
"""
import argparse
import csv
import math
import os
import re
import subprocess
import sys
from pathlib import Path

XCC = 8
WAVE = 64
UID_FORM = re.compile(r"0u[1-9A-Za-z][0-9A-Za-z]{0,10}")
BASE62 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
FLAGS = {"-m": "m", "-n": "n", "-k": "k", "--batch_count": "batch_count", "--transA": "transA",
         "--transB": "transB", "--a_type": "a_type", "--b_type": "b_type", "--c_type": "c_type",
         "--d_type": "d_type", "--compute_type": "compute_type", "--rotating": "rotating_buffer"}
#: the bench prints its canonical compute type (fe2_run.py COMPUTE_ALIAS)
COMPUTE_ALIAS = {"s": "f32_r", "c": "f32_r", "f32_c": "f32_r", "x": "xf32_r",
                 "d": "f64_r", "z": "f64_r", "f64_c": "f64_r", "i": "i32_r"}
GLOG = re.compile(r"^([IWEF])\d{8} \d\d:\d\d:\d\d\.\d+ +\d+ ([\w.]+):\d+\] (.*)$")
FAILWORD = re.compile(r"(?i)fail|error|invalid|abort|exception|mismatch|unsupported|not supported"
                      r"|segmentation|core dumped|\bnan\b|\binf\b")
TRAILER = re.compile(r"## fe3 rc=(-?\d+)")
CSV_COLS = ("Dispatch_Id", "Agent_Id", "Queue_Id", "Grid_Size", "Workgroup_Size", "Kernel_Name",
            "Counter_Name", "Counter_Value")
#: kernels besides the pinned GEMM that the bench launches in every recorded frame (all 94 MI300X
#: counter frames, all 160 MI355X traces): runtime copies and fills, operand init, the host swizzle
#: pre-pass, and with GSU > 1 one PostGSU reduction after each GEMM. Any other kernel, Cijk or
#: not, refuses the frame.
SIDE = re.compile(r"__amd_rocclr_(copyBuffer|fillBufferAligned)|(void )?fill_kernel<.*"
                  r"|_Z\d+fill_kernel.*|void swizzle_tensor_kernel<.*")
HELPER = re.compile(r"Cijk_[0-9A-Za-z_]*?_PostGSU[0-9]+_VW[0-9]+")
WG_OF = re.compile(r"_WG(\d+)_(\d+)_(\d+)(?=_|$)")


def uid_ok(uid):
    if not UID_FORM.fullmatch(uid or ""):
        return False
    v = 0
    for ch in uid[2:]:
        v = v * 62 + BASE62.index(ch)
    return 0 < v < 2 ** 64


def counters_yaml(counter, arch):
    lines = ["rocprofiler-sdk:", "  counters-schema-version: 1", "  counters:"]
    for base, tag in ((counter, "C"), ("SQ_WAVES", "W")):
        for q in range(XCC):
            lines += [f"  - name: PT_{tag}_X{q}",
                      f"    description: {base} on XCC {q}",
                      "    properties: []",
                      "    definitions:",
                      f"    - architectures: [{arch}]",
                      f"      expression: reduce(select({base},[DIMENSION_XCC=[{q}]]),sum)"]
    return "\n".join(lines) + "\n"


def requested(tokens):
    """Problem fields the result row must echo, from the bench arguments."""
    want, bad = {}, []
    for i, tok in enumerate(tokens):
        if tok in FLAGS:
            if i + 1 >= len(tokens):
                bad.append(f"{tok} has no value")
            elif want.setdefault(FLAGS[tok], tokens[i + 1]) != tokens[i + 1]:
                bad.append(f"{tok} given twice with different values")
    if "compute_type" in want:
        want["compute_type"] = COMPUTE_ALIAS.get(want["compute_type"], want["compute_type"])
    return want, bad


def env_pairs(text):
    out, bad = {}, []
    for tok in (text or "").split():
        if not re.fullmatch(r"[A-Z_][A-Z0-9_]*=\S*", tok):
            bad.append(f"malformed meta env {tok!r}")
        else:
            key, val = tok.split("=", 1)
            out[key] = val
    return out, bad


def clean_env(meta_env):
    """The timed run's knobs only: inherited TENSILE_* / HIPBLASLT_* variables are dropped, then
    the meta row's env (for example TENSILE_PERSISTENT_MAX_CUS) is applied."""
    env = {k: v for k, v in os.environ.items() if not k.startswith(("TENSILE_", "HIPBLASLT_"))}
    env.update(meta_env)
    return env


def load_meta(path, cell):
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        head = next(rd, None)
        body = [r for r in rd if r]
    if not head or len(set(head)) != len(head) or any(len(r) != len(head) for r in body):
        return None, ["meta.csv is malformed (repeated column or ragged row)"]
    rows = [dict(zip(head, r)) for r in body]
    if cell is not None:
        rows = [r for r in rows if r.get("cell") == cell]
    if len(rows) != 1:
        return None, [f"meta.csv has {len(rows)} rows for cell {cell!r}"]
    return rows[0], []


def pin_of(meta, arm):
    pin = {k: meta.get(f"{arm}_{k}", "") for k in ("index", "uid", "symbol", "valid", "final", "effective",
                                                  "totalItems", "skTiles", "tiles")}
    bad = []
    if not re.fullmatch(r"0|[1-9][0-9]*", pin["index"]):
        bad.append(f"{arm}: meta index {pin['index']!r}")
    if not uid_ok(pin["uid"]):
        bad.append(f"{arm}: meta UID {pin['uid']!r}")
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", pin["symbol"]):
        bad.append(f"{arm}: no pinned symbol in meta")
    if pin["valid"] != "pass":
        bad.append(f"{arm}: validation {pin['valid']!r} in meta, not pass")
    return pin, bad


def wg_of(symbol):
    """Threads per workgroup the symbol was generated for: the product of its one _WG triple
    (equal to the launched Workgroup_Size in every recorded frame)."""
    found = WG_OF.findall(symbol)
    return math.prod(int(v) for v in found[0]) if len(found) == 1 else None


def tiles_of(symbol, want):
    mt = re.findall(r"_MT(\d+)x(\d+)x\d+_", symbol)
    try:
        m, n, b = int(want["m"]), int(want["n"]), int(want.get("batch_count", "1"))
    except (KeyError, ValueError):
        return None
    if len(mt) != 1 or min(m, n, b) <= 0:
        return None
    mt0, mt1 = int(mt[0][0]), int(mt[0][1])
    return -(-m // mt0) * -(-n // mt1) * b


def bound_grid(pin, cap, meta_cap, cus, tiles):
    """(exact WGs, tiles for a GSU multiple, problem)."""
    if pin["final"]:
        if not re.fullmatch(r"[1-9][0-9]*", pin["final"]):
            return None, None, f"meta final grid {pin['final']!r}"
        final = int(pin["final"])
        if pin["tiles"] and tiles is not None and pin["tiles"] != str(tiles):
            return None, None, f"meta tiles {pin['tiles']} != {tiles} from symbol and request"
        if cap == meta_cap:
            return final, None, None
        if pin["effective"] != "DynamicWorkQueue":
            return None, None, f"{pin['effective']} launch at cap {cap} differs from the timed cap {meta_cap}"
        if cap is None or cus is None or cap > cus:
            return None, None, f"cap {cap} differs from the timed cap {meta_cap}: need --cus >= cap"
        if meta_cap is None:
            return min(final, cap), None, None
        if pin["skTiles"] == "0" and re.fullmatch(r"[1-9][0-9]*", pin["totalItems"]):
            return min(int(pin["totalItems"]), cap), None, None
        return None, None, "split tiles at a different cap: grid not derivable"
    if tiles is None:
        return None, None, "no MacroTile in the symbol or no m/n in the request"
    return None, tiles, None


def split_row(line):
    """Split a result row on commas outside parentheses (complex scalars print as `(1,0)`);
    None when the parentheses do not balance."""
    cols, depth, cur = [], 0, []
    for ch in line:
        depth += (ch == "(") - (ch == ")")
        if depth < 0:
            return None
        if ch == "," and depth == 0:
            cols.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    cols.append("".join(cur).strip())
    return cols if depth == 0 else None


def check_log(text, pin, want, legacy):
    bad = []
    lines = text.splitlines()
    while lines and not lines[-1].strip():
        lines.pop()
    marks = [i for i, ln in enumerate(lines) if ln.startswith("## fe3 rc=")]
    rc = None
    if marks:
        m = TRAILER.fullmatch(lines[-1])
        if len(marks) != 1 or marks[0] != len(lines) - 1 or not m:
            bad.append("malformed rc line")
        else:
            rc = int(m.group(1))
        lines = [ln for i, ln in enumerate(lines) if i not in marks]
    elif not legacy:
        bad.append("no rc line (pass --legacy only for logs written before it existed)")
    if rc is not None and rc != 0:
        bad.append(f"return code {rc}")
    for ln in lines:
        g = GLOG.match(ln)
        if g and g.group(1) in "EF" and not (g.group(2) == "output_stream.cpp"
                                              and g.group(3).startswith("Opened result file: ")):
            bad.append("profiler error line: " + ln[:100])
        if FAILWORD.search(ln):
            bad.append("failure text: " + ln.strip()[:100])
    body = "\n".join(lines)
    got = {}
    for key, pat in (("index", r"--Solution index:[ \t]*(\S+)"), ("uid", r"--Solution UID:[ \t]*(\S+)"),
                     ("name", r"--Solution name:[ \t]*(\S+)"), ("kernel", r"--kernel name:[ \t]*(\S+)")):
        found = re.findall(pat, body)
        if len(found) != 1:
            bad.append(f"{len(found)} '{key}' listing lines")
        else:
            got[key] = found[0]
    if got.get("index") != pin["index"]:
        bad.append(f"listed index {got.get('index')!r}, pinned {pin['index']}")
    if got.get("uid") != pin["uid"] or not uid_ok(got.get("uid")):
        bad.append(f"listed UID {got.get('uid')!r}, pinned {pin['uid']}")
    if got.get("kernel") != pin["symbol"]:
        bad.append("listed kernel symbol differs from the pinned symbol")
    heads = [i for i, ln in enumerate(lines) if re.match(r"\s*\[\d+\]:", ln)]
    row = {}
    if len(heads) != 1 or not lines[heads[0]].lstrip().startswith("[0]:") or heads[0] + 1 >= len(lines):
        bad.append(f"{len(heads)} result headers")
    else:
        keys = lines[heads[0]].split(":", 1)[1].split(",")
        vals = split_row(lines[heads[0] + 1].strip())
        if vals is None or len(keys) != len(vals) or len(set(keys)) != len(keys):
            bad.append("malformed result row")
        else:
            row = dict(zip(keys, vals))
    for key, val in want.items():
        if row.get(key) != val:
            bad.append(f"result {key}={row.get(key)!r}, requested {val!r}")
    try:
        us = float(row.get("us", "nan"))
    except ValueError:
        us = float("nan")
    if not (math.isfinite(us) and us > 0):
        bad.append(f"host us {row.get('us')!r} is not finite and positive")
    return bad, us


def read_csv_strict(path, cols):
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        head = next(rd, None)
        body = list(rd)
    if not head or len(set(head)) != len(head) or any(c not in head for c in cols):
        return None, ["profiler CSV header is missing columns or repeats one"]
    if any(len(r) != len(head) for r in body):
        return None, ["ragged profiler CSV row"]
    return [dict(zip(head, r)) for r in body], []


def check_counters(path, pin, names, exact, tiles):
    rows, bad = read_csv_strict(path, CSV_COLS)
    if bad:
        return bad, None
    sym = pin["symbol"]
    for r in rows:
        if not re.fullmatch(r"[1-9][0-9]*", r["Dispatch_Id"]):
            return [f"Dispatch_Id {r['Dispatch_Id']!r} is not a positive integer"], None
        k = r["Kernel_Name"]
        if k != sym and not HELPER.fullmatch(k) and not SIDE.fullmatch(k):
            return [f"unexpected kernel {k[:60]!r} in the frame"], None
    gemm = [r for r in rows if r["Kernel_Name"] == sym]
    helper = [r for r in rows if HELPER.fullmatch(r["Kernel_Name"])]
    disp = sorted({r["Dispatch_Id"] for r in gemm})
    if len(disp) != 1:
        return [f"{len(disp)} dispatches of the pinned kernel (want 1)"], None
    extra = {int(r["Dispatch_Id"]) for r in helper}
    if len(extra) > 1 or any(d <= int(disp[0]) for d in extra):
        return ["PostGSU helpers are not one dispatch after the GEMM"], None
    if len({(r["Agent_Id"], r["Queue_Id"]) for r in gemm + helper}) != 1:
        return ["the GEMM dispatch and its helper span several agents or queues"], None
    if sorted(r["Counter_Name"] for r in gemm) != sorted(names):
        return ["counter set is not each of the 16 counters exactly once"], None
    vals = {}
    for r in gemm:
        try:
            v = float(r["Counter_Value"])
        except ValueError:
            v = float("nan")
        if not (math.isfinite(v) and v >= 0 and v == int(v)):
            bad.append(f"{r['Counter_Name']}={r['Counter_Value']!r} is not a finite count")
        else:
            vals[r["Counter_Name"]] = int(v)
    shapes = {(r["Grid_Size"], r["Workgroup_Size"]) for r in gemm}
    if len(shapes) != 1:
        return bad + ["Grid_Size/Workgroup_Size differ between counter rows"], None
    grid, wg = shapes.pop()
    if not (re.fullmatch(r"[1-9][0-9]*", grid) and re.fullmatch(r"[1-9][0-9]*", wg)) \
            or int(grid) % int(wg) or int(wg) % WAVE:
        return bad + [f"grid {grid} / workgroup {wg} is not a whole number of wave64 workgroups"], None
    if int(wg) != wg_of(sym):
        return bad + [f"workgroup of {wg} threads; the pinned symbol is generated for {wg_of(sym)}"], None
    wgs = int(grid) // int(wg)
    if exact is not None and wgs != exact:
        bad.append(f"{wgs} workgroups, bound grid is {exact}")
    if exact is None and (tiles is None or wgs % tiles):
        bad.append(f"{wgs} workgroups is not a multiple of {tiles} output tiles")
    if not bad and sum(vals[f"PT_W_X{q}"] for q in range(XCC)) != wgs * (int(wg) // WAVE):
        bad.append("SQ_WAVES over the XCCs != workgroups x waves per workgroup")
    return bad, (disp[0], wgs, vals)


def conservation(rows):
    """Same problem, same kernel family: every arm at a cap issues the same total counter count
    (no lost or duplicated work); a difference refuses the frame."""
    totals = {}
    for row in rows:
        totals.setdefault(row[0], set()).add(sum(row[7:7 + XCC]))
    return [f"G{cap}: counter totals differ between arms {sorted(t)}" for cap, t in totals.items() if len(t) != 1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--args", required=True)
    ap.add_argument("--meta", required=True, help="fe2_run meta.csv of the timed run (pins)")
    ap.add_argument("--cell", default=None, help="meta row (required when meta has several)")
    ap.add_argument("--arm", action="append", required=True, help="NAME:INDEX:UID")
    ap.add_argument("--cap", action="append", required=True, type=int)
    ap.add_argument("--cus", type=int, default=None, help="compute units of the device (caps != timed cap)")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--counter", default="SQ_INSTS_VALU_MFMA_MOPS_F8")
    ap.add_argument("--arch", default="gfx942")
    ap.add_argument("--common", default="--rotating 512 --workspace 134217728")
    ap.add_argument("--offline", action="store_true", help="re-verify an existing out dir; run nothing")
    ap.add_argument("--legacy", action="store_true", help="with --offline: logs predate the rc line")
    a = ap.parse_args()
    problems = []
    meta, bad = load_meta(a.meta, a.cell)
    problems += bad
    env, bad = env_pairs(meta.get("env", "") if meta else "")
    problems += bad
    cap_txt = env.get("TENSILE_PERSISTENT_MAX_CUS", env.get("TENSILE_STREAMK_MAX_CUS"))
    meta_cap = int(cap_txt) if cap_txt and cap_txt.isdigit() else None
    if cap_txt and meta_cap is None:
        problems.append(f"meta cap {cap_txt!r}")
    tokens = a.args.split() + a.common.split()
    want, bad = requested(tokens)
    problems += bad
    arms = []
    for spec in a.arm:
        parts = spec.split(":")
        if len(parts) != 3 or not all(parts):
            problems.append(f"--arm {spec!r} is not NAME:INDEX:UID")
            continue
        arm, idx, uid = parts
        pin, bad = pin_of(meta or {}, arm)
        problems += bad
        if (idx, uid) != (pin["index"], pin["uid"]):
            problems.append(f"--arm {spec} disagrees with meta ({pin['index']}:{pin['uid']})")
        arms.append((arm, pin))
    if len({x[0] for x in arms}) != len(arms) or len({x[1]["index"] for x in arms}) != len(arms):
        problems.append("repeated arm name or index")
    if len(set(a.cap)) != len(a.cap) or min(a.cap) <= 0:
        problems.append("repeated or non-positive cap")
    if a.legacy and not a.offline:
        problems.append("--legacy applies to --offline only")
    names = [f"PT_{t}_X{q}" for t in ("C", "W") for q in range(XCC)]
    out = Path(a.out_dir)
    ypath = out / "xcc_counters.yaml"
    if problems:
        print("\n".join("# refused: " + p for p in problems), file=sys.stderr)
        return 1
    if a.offline:
        if not ypath.is_file() or ypath.read_text() != counters_yaml(a.counter, a.arch):
            print("# refused: counter YAML differs from --counter/--arch", file=sys.stderr)
            return 1
    else:
        if out.exists():
            print(f"# refused: {out} exists: use a fresh --out-dir", file=sys.stderr)
            return 1
        out.mkdir(parents=True)
        ypath.write_text(counters_yaml(a.counter, a.arch))
    rows = []
    for cap in a.cap:
        for arm, pin in arms:
            d = out / f"G{cap}_{arm}"
            log = d.parent / f"G{cap}_{arm}.log"
            if not a.offline:
                call_env = clean_env(env)
                call_env["TENSILE_PERSISTENT_MAX_CUS"] = str(cap)
                cmd = ["/opt/rocm/bin/rocprofv3", "-E", str(ypath), "--pmc", *names,
                       "--output-format", "csv", "-d", str(d), "-o", "run", "--",
                       a.bench, *tokens, "--algo_method", "index",
                       "--solution_index", pin["index"], "-i", "1", "-j", "0", "--print_kernel_info"]
                p = subprocess.run(cmd, capture_output=True, text=True, env=call_env, timeout=900)
                log.write_text(p.stdout + "\n" + p.stderr + f"\n## fe3 rc={p.returncode}\n")
            tag = f"G{cap} {arm}"
            if not log.is_file():
                problems.append(f"{tag}: no log")
                continue
            bad, _ = check_log(log.read_text(), pin, want, a.legacy)
            exact, tiles, why = bound_grid(pin, cap, meta_cap, a.cus, tiles_of(pin["symbol"], want))
            if why:
                bad.append(why)
            files = sorted(d.rglob("*counter_collection.csv")) if d.is_dir() else []
            if len(files) != 1:
                bad.append(f"{len(files)} counter files")
            elif not why:
                more, got = check_counters(files[0], pin, names, exact, tiles)
                bad += more
                if not more:
                    disp, wgs, vals = got
                    rows.append([cap, arm, pin["index"], pin["uid"], disp, wgs, pin["symbol"]]
                                + [vals[n] for n in names])
            problems += [f"{tag}: {b}" for b in bad]
    if not problems:
        problems += conservation(rows)
    if problems:
        print("\n".join("# refused: " + p for p in problems), file=sys.stderr)
        return 1
    w = csv.writer(sys.stdout)
    w.writerow(["cap", "arm", "index", "uid", "dispatch", "wgs", "symbol"] + names)
    w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
