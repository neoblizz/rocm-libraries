#!/usr/bin/env python3
# Copyright Advanced Micro Devices, Inc., or its affiliates.
# SPDX-License-Identifier: MIT
"""Usage: fe3_devtime.py --bench BIN --cells cellsNNN.txt --meta RUN/meta.csv --out-dir DIR [--only 2,5] [--arms inc,sk3,sk4,sk4_ws] [--hot 500] [--cold 50] [--rounds 2] [--offline [--legacy]]

Device time vs host time of the same calls (feature-enable phase 3, notes/feature-enable.md
section 12, Task 3). For each cell and arm (solution index, UID and kernel symbol pinned by a
fe2_run.py meta.csv), one hipblaslt-bench call under `rocprofv3 --kernel-trace`, with the timed
run's environment (meta 'env'). The GEMM kernel's dispatches (Kernel_Name == pinned symbol)
give the mean, median and minimum active time over the HOT dispatches; the first `cold` are
dropped. Every other kernel in the call is counted by name, so an extra launch (for example a
workspace or flag reset) is visible. The bench's own `us` (host-timed, per call, under the
profiler) is printed alongside; it is not the unprofiled timing. Arms alternate A B ... B A per
round.

Fail closed (profiler contract v8, reviewer rounds 50 and 65). The whole requested frame (cells x
rounds x positions, in order) is verified before any row is printed. On any problem nothing is
printed on stdout and the exit code is 1. Per call:
  * pins from meta: decimal index, well-formed nonzero 64-bit UID, full kernel symbol,
    validation 'pass';
  * bench log: return code 0 (final '## fe3 rc=N' line), exactly one listing whose index, UID and
    kernel symbol equal the pins, exactly one result row whose problem fields equal the request
    and whose host 'us' is finite and positive, no failure text, no profiler error line other
    than 'Opened result file';
  * kernel trace: exactly one file, well-formed rows, every Dispatch_Id a distinct positive
    integer. Every kernel besides the pin is a known side kernel (runtime copy/fill, operand init,
    swizzle pre-pass) or one PostGSU helper directly after each GEMM dispatch; any other kernel,
    Cijk or not, refuses. The pinned kernel has exactly cold + hot dispatches on one agent, queue
    and stream (shared by its helpers), with integer timestamps 0 < start < end. In Dispatch_Id
    order starts and ends strictly increase and no neighbour overlaps by half a dispatch; small
    real overlaps are counted in the output. They share one one-dimensional grid and workgroup
    (Y = Z = 1); the workgroup is the symbol's _WG product and the workgroup count is the bound
    grid: for a Stream-K arm the timed launch's final grid (meta), otherwise a positive multiple
    (GSU) of the output tiles from the symbol's MacroTile and the request.
--offline re-verifies an existing out dir without running anything. --legacy accepts logs
written before the rc line existed; the return code is then unchecked, everything else is still
checked. CSV on stdout.
"""
import argparse
import csv
import math
import os
import re
import statistics as st
import subprocess
import sys
from collections import Counter
from pathlib import Path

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
CSV_COLS = ("Dispatch_Id", "Agent_Id", "Queue_Id", "Kernel_Name", "Start_Timestamp", "End_Timestamp")
#: one launch lane: the pinned GEMM and its helpers share agent, queue and (when traced) stream
LANE = ("Agent_Id", "Queue_Id", "Stream_Id")
#: kernels besides the pinned GEMM that the bench launches in every recorded frame (all 94 MI300X
#: counter frames, all 160 MI355X traces): runtime copies and fills, operand init, the host swizzle
#: pre-pass, and with GSU > 1 one PostGSU reduction after each GEMM. Any other kernel, Cijk or
#: not, refuses the frame.
SIDE = re.compile(r"__amd_rocclr_(copyBuffer|fillBufferAligned)|(void )?fill_kernel<.*"
                  r"|_Z\d+fill_kernel.*|void swizzle_tensor_kernel<.*")
HELPER = re.compile(r"Cijk_[0-9A-Za-z_]*?_PostGSU[0-9]+_VW[0-9]+")
WG_OF = re.compile(r"_WG(\d+)_(\d+)_(\d+)(?=_|$)")
#: rocprofv3 kernel traces carry per-axis sizes; counter collections carry the totals
SIZE_FORMS = ((("Grid_Size_X", "Grid_Size_Y", "Grid_Size_Z"), ("Workgroup_Size_X", "Workgroup_Size_Y", "Workgroup_Size_Z")),
              (("Grid_Size",), ("Workgroup_Size",)))
WAVE = 64


def uid_ok(uid):
    if not UID_FORM.fullmatch(uid or ""):
        return False
    v = 0
    for ch in uid[2:]:
        v = v * 62 + BASE62.index(ch)
    return 0 < v < 2 ** 64


def requested(tokens):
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


def load_meta(path):
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        head = next(rd, None)
        body = [r for r in rd if r]
    if not head or len(set(head)) != len(head) or any(len(r) != len(head) for r in body):
        return None, ["meta.csv is malformed (repeated column or ragged row)"]
    rows = [dict(zip(head, r)) for r in body]
    cells = [r.get("cell", "") for r in rows]
    if len(set(cells)) != len(cells) or "" in cells:
        return None, ["meta.csv repeats or omits a cell"]
    return {r["cell"]: r for r in rows}, []


def pin_of(meta, arm):
    pin = {k: meta.get(f"{arm}_{k}", "") for k in ("index", "uid", "symbol", "valid", "final", "tiles")}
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
    (equal to the launched workgroup in every recorded frame)."""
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
    return -(-m // int(mt[0][0])) * -(-n // int(mt[0][1])) * b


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


def check_trace(path, pin, cold, hot, exact, tiles):
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        head = next(rd, None)
        body = list(rd)
    if not head or len(set(head)) != len(head) or any(c not in head for c in CSV_COLS):
        return ["trace header is missing columns or repeats one"], None
    if any(len(r) != len(head) for r in body):
        return ["ragged trace row"], None
    forms = [f for f in SIZE_FORMS if all(c in head for c in f[0] + f[1])]
    if len(forms) != 1:
        return ["trace has no unambiguous grid and workgroup size columns"], None
    grid_cols, wg_cols = forms[0]
    rows = [dict(zip(head, r)) for r in body]
    ids = [r["Dispatch_Id"] for r in rows]
    if not all(re.fullmatch(r"[1-9][0-9]*", d) for d in ids) or len(set(ids)) != len(ids):
        return ["a Dispatch_Id is blank, not a positive integer, or repeated"], None
    rows.sort(key=lambda r: int(r["Dispatch_Id"]))
    sym = pin["symbol"]
    gemm, helper, other = [], [], Counter()
    for r in rows:
        k = r["Kernel_Name"]
        if k == sym:
            gemm.append(r)
            continue
        if HELPER.fullmatch(k):
            helper.append(r)
        elif not SIDE.fullmatch(k):
            return [f"unexpected kernel {k[:60]!r} in the trace"], None
        other[k.split("(")[0].strip()[:60]] += 1
    if len(gemm) != cold + hot:
        return [f"{len(gemm)} dispatches of the pinned kernel, want cold+hot={cold + hot}"], None
    if len({tuple(r.get(c, "") for c in LANE) for r in gemm + helper}) != 1:
        return ["GEMM dispatches and their helpers span several agents, queues or streams"], None
    if helper:
        order = sorted(gemm + helper, key=lambda r: int(r["Dispatch_Id"]))
        if len({r["Kernel_Name"] for r in helper}) != 1 \
                or [r["Kernel_Name"] == sym for r in order] != [True, False] * len(gemm):
            return ["PostGSU helpers are not one directly after each GEMM dispatch"], None
    spans = []
    for r in gemm:
        s, e = r["Start_Timestamp"], r["End_Timestamp"]
        if not (re.fullmatch(r"[1-9][0-9]*", s) and re.fullmatch(r"[1-9][0-9]*", e)) or int(e) <= int(s):
            return [f"dispatch {r['Dispatch_Id']}: timestamps {s!r}..{e!r} are not 0 < start < end"], None
        spans.append((int(s), int(e)))
    # In Dispatch_Id order, starts and ends must strictly increase. Back-to-back dispatches may
    # overlap a little: on the MI355X frame 13,023 of 87,840 adjacent pairs (0-31.9% per trace),
    # by at most 848 ns and at most 10.4% of the shorter dispatch (no barrier between same-stream
    # launches, or end-timestamp latency). A repeated start or an overlap of half a dispatch is a
    # duplicated or corrupted record.
    over = []
    for (s0, e0), (s1, e1) in zip(spans, spans[1:]):
        if s1 <= s0 or e1 <= e0 or 2 * (e0 - s1) > min(e0 - s0, e1 - s1):
            return [f"dispatches at {s0} and {s1} are out of order, repeat or overlap by half a dispatch"], None
        over.append(max(0, e0 - s1))
    shapes = {tuple(r[c] for c in grid_cols + wg_cols) for r in gemm}
    if len(shapes) != 1:
        return ["grid or workgroup size differs between dispatches"], None
    shape = shapes.pop()
    if not all(re.fullmatch(r"[1-9][0-9]*", v) for v in shape):
        return [f"grid/workgroup sizes {shape} are not positive integers"], None
    if len(grid_cols) == 3 and (shape[1:3] != ("1", "1") or shape[4:6] != ("1", "1")):
        return [f"grid {shape[:3]} / workgroup {shape[3:]} is not a one-dimensional launch"], None
    grid = math.prod(int(v) for v in shape[:len(grid_cols)])
    wg = math.prod(int(v) for v in shape[len(grid_cols):])
    if wg != wg_of(sym):
        return [f"workgroup of {wg} threads; the pinned symbol is generated for {wg_of(sym)}"], None
    if grid % wg or wg % WAVE:
        return [f"grid {grid} / workgroup {wg} is not a whole number of wave64 workgroups"], None
    wgs = grid // wg
    if exact is not None and wgs != exact:
        return [f"{wgs} workgroups, bound grid is {exact}"], None
    if exact is None and (tiles is None or wgs % tiles):
        return [f"{wgs} workgroups is not a multiple of {tiles} output tiles"], None
    hot_ns = [e - s for s, e in spans[cold:]]
    return [], (wgs, hot_ns, other, sum(1 for x in over if x), max(over, default=0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", required=True)
    ap.add_argument("--cells", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--arms", default="inc,sk3,sk4,sk4_ws")
    ap.add_argument("--hot", type=int, default=500)
    ap.add_argument("--cold", type=int, default=50)
    ap.add_argument("--rounds", type=int, default=2)
    ap.add_argument("--common", default="--rotating 512 --workspace 134217728")
    ap.add_argument("--offline", action="store_true", help="re-verify an existing out dir; run nothing")
    ap.add_argument("--legacy", action="store_true", help="with --offline: logs predate the rc line")
    a = ap.parse_args()
    problems = []
    meta, bad = load_meta(a.meta)
    problems += bad
    arms = a.arms.split(",")
    if not all(arms) or len(set(arms)) != len(arms):
        problems.append("empty or repeated arm")
    if a.hot <= 0 or a.cold < 0 or a.rounds <= 0:
        problems.append("need --hot > 0, --cold >= 0, --rounds > 0")
    if a.legacy and not a.offline:
        problems.append("--legacy applies to --offline only")
    cells = []
    with open(a.cells) as fh:
        for line in fh:
            f = line.rstrip("\n").split("|")
            if len(f) >= 2 and f[0]:
                cells.append((f[0], f[1]))
    if len({c for c, _ in cells}) != len(cells):
        problems.append("cells file repeats a cell")
    only = [x for x in a.only.split(",") if x]
    meta = meta or {}
    if only:
        frame = []
        for c in only:
            hit = [args for cell, args in cells if cell == c]
            if not hit or not hit[0] or c not in meta:
                problems.append(f"cell {c}: not in the cells file with arguments, or not in meta")
            else:
                frame.append((c, hit[0]))
    else:
        frame = [(c, args) for c, args in cells if args and c in meta]
    if not frame:
        problems.append("empty frame")
    plan = []
    for cell, args in frame:
        m = meta.get(cell, {})
        env, bad = env_pairs(m.get("env", ""))
        problems += [f"cell {cell}: {b}" for b in bad]
        tokens = args.split() + a.common.split()
        want, bad = requested(tokens)
        problems += [f"cell {cell}: {b}" for b in bad]
        pins = {}
        for arm in arms:
            pin, bad = pin_of(m, arm)
            problems += [f"cell {cell}: {b}" for b in bad]
            tiles = tiles_of(pin["symbol"], want)
            if pin["final"]:
                if not re.fullmatch(r"[1-9][0-9]*", pin["final"]):
                    problems.append(f"cell {cell} {arm}: meta final grid {pin['final']!r}")
                elif pin["tiles"] and tiles is not None and pin["tiles"] != str(tiles):
                    problems.append(f"cell {cell} {arm}: meta tiles {pin['tiles']} != {tiles}")
            elif tiles is None:
                problems.append(f"cell {cell} {arm}: no MacroTile in the symbol or no m/n in the request")
            pins[arm] = (pin, tiles)
        if len({p["index"] for p, _ in pins.values()}) != len(pins):
            problems.append(f"cell {cell}: two arms share an index")
        for rnd in range(a.rounds):
            order = arms + arms[::-1] if rnd % 2 == 0 else arms[::-1] + arms
            for pos, arm in enumerate(order):
                plan.append((cell, rnd, pos, arm, tokens, want, env, pins[arm]))
    out = Path(a.out_dir)
    if problems:
        print("\n".join("# refused: " + p for p in problems), file=sys.stderr)
        return 1
    if a.offline:
        if not out.is_dir():
            print(f"# refused: {out} does not exist", file=sys.stderr)
            return 1
    else:
        if out.exists():
            print(f"# refused: {out} exists: use a fresh --out-dir", file=sys.stderr)
            return 1
        out.mkdir(parents=True)
    rows = []
    for cell, rnd, pos, arm, tokens, want, env, (pin, tiles) in plan:
        stem = f"c{cell}_{arm}_r{rnd}_p{pos}"
        d, log = out / stem, out / f"{stem}.log"
        if not a.offline:
            cmd = ["/opt/rocm/bin/rocprofv3", "--kernel-trace", "--output-format", "csv",
                   "-d", str(d), "-o", "run", "--", a.bench, *tokens,
                   "--algo_method", "index", "--solution_index", pin["index"], "-i", str(a.hot),
                   "-j", str(a.cold), "--print_kernel_info"]
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=1800, env=clean_env(env))
            log.write_text(p.stdout + "\n" + p.stderr + f"\n## fe3 rc={p.returncode}\n")
        tag = f"cell {cell} {arm} r{rnd} p{pos}"
        if not log.is_file():
            problems.append(f"{tag}: no log")
            continue
        bad, host = check_log(log.read_text(), pin, want, a.legacy)
        exact = int(pin["final"]) if pin["final"] else None
        files = sorted(d.rglob("*kernel_trace.csv")) if d.is_dir() else []
        if len(files) != 1:
            bad.append(f"{len(files)} trace files")
        else:
            more, got = check_trace(files[0], pin, a.cold, a.hot, exact, tiles)
            bad += more
            if not bad:
                wgs, hot, other, n_over, max_over = got
                rows.append([cell, arm, rnd, pos, pin["index"], pin["uid"], wgs, a.cold + a.hot, len(hot),
                             round(sum(hot) / len(hot) / 1000.0, 4), round(st.median(hot) / 1000.0, 4),
                             round(min(hot) / 1000.0, 4), host, n_over, max_over,
                             ";".join(f"{k}x{v}" for k, v in sorted(other.items()))])
        problems += [f"{tag}: {b}" for b in bad]
    if problems:
        print("\n".join("# refused: " + p for p in problems), file=sys.stderr)
        return 1
    w = csv.writer(sys.stdout)
    w.writerow(["cell", "arm", "round", "pos", "index", "uid", "wgs", "n_gemm", "n_hot", "dev_mean_us",
                "dev_median_us", "dev_min_us", "host_us", "overlap_pairs", "overlap_max_ns", "other_kernels"])
    w.writerows(rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
